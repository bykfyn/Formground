"""
Formground link checker.

WHAT THIS DOES:
  A lightweight, separate pass over the existing database - not a
  re-scrape. For every product already saved, sends a quick HEAD
  request to its product_url and flags it "link_dead" if the page
  truly 404s. The frontend then links a flagged card to the brand's
  homepage instead of the dead product page, so browsing never ends
  in a 404 - without needing to wait for that brand's next full
  scrape (which only runs weekly) to clear it.

  Only a confirmed 404 sets link_dead=1. A confirmed 200 clears it
  (a brand can un-discontinue or fix a broken link). Anything
  ambiguous - timeout, connection error, 5xx, redirects, etc. -
  leaves the existing flag untouched rather than guessing, since a
  transient hiccup shouldn't get treated the same as a genuine 404.

GOING EASY ON THE MAKERS' SITES (the rule here, 2026-12-01):
  A site gets one request at a time, with a pause after each
  (PAUSE_SECONDS). Many different sites are checked side by side, so
  the whole run stays short enough, but no maker ever has more than one
  of our requests to answer. Until this date 20 requests ran at once
  over rows stored brand by brand, so all 20 usually went to the same
  site. A bigger catalogue or more visitors must never change this: the
  run may take longer, a site must not get more.

  We also back off. "Too many requests" (429) or "unavailable" (503):
  wait as long as the site asks, try that link once more, and if the
  answer is the same leave the rest of that site for another day.
  "Forbidden" (403): leave that site at once, no retry. The same after
  several requests in a row get no answer at all, since the site may be
  struggling. If a run reaches its time limit, each day starts at a
  different place in a site's list, so the same links are not always
  the ones left out.

  A brand marked "link_check_from": "local" in brands.json is skipped in
  GitHub Actions: its site answers GitHub's servers "not found" for pages
  that load from a normal connection (Petite Friture: all 39 flagged in one
  run, 2026-11-28, while they loaded elsewhere). Run this script on your
  own computer to check those.

WHO RUNS THIS:
  The GitHub Action at .github/workflows/check_links.yml, on its own
  daily schedule - deliberately more frequent than the weekly full
  scrape (.github/workflows/scrape.yml), since its whole purpose is
  to catch a broken link in the gap between full scrapes. You can
  also run it yourself with:

    python scraper/check_links.py
"""

import collections
import concurrent.futures
import datetime
import json
import os
import time
from pathlib import Path
from urllib.parse import urlsplit

import requests

from scrape import HEADERS, setup_database

MAX_TOTAL_RUNTIME_SECONDS = 90 * 60  # safety ceiling, as in scrape.py. The largest site sets the length of a run:
                                     # its links go one after another, a pause between each
REQUEST_TIMEOUT = 10
MAX_SITES_AT_ONCE = 20       # different sites checked side by side - never two requests to the same one
PAUSE_SECONDS = 1.0          # the rest a site gets between two of our requests
BACK_OFF_STATUSES = (429, 503)
DEFAULT_WAIT_SECONDS = 30    # when a site says "too many requests" without saying for how long
MAX_WAIT_SECONDS = 60
MAX_FAILURES_IN_A_ROW = 5    # requests with no answer at all before we leave the site alone
ROTATE_STEP = 500            # how far each day's starting place moves along a site's list


def brands_not_checked_here():
    """The brands to leave alone in this run: in GitHub Actions, those whose links can only be checked locally."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return set()
    brands = json.loads((Path(__file__).parent / "brands.json").read_text())
    return {b["name"] for b in brands if b.get("link_check_from") == "local"}


def _check_one_link(product_id, product_url, currently_dead):
    """Runs in a worker thread - a single HEAD request, no shared state
    touched. The actual database UPDATE happens back on the main thread
    (see check_all_links) since SQLite isn't safe for concurrent writers.
    The last value is the wait the site asked for, if it asked for one."""
    try:
        resp = requests.head(
            product_url, headers=HEADERS, timeout=REQUEST_TIMEOUT, allow_redirects=True
        )
        return product_id, currently_dead, resp.status_code, None, resp.headers.get("Retry-After")
    except requests.RequestException as e:
        return product_id, currently_dead, None, str(e), None


def site_of(url):
    """The site that has to answer for this address ("www." or not, it is the same one)."""
    host = urlsplit(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def group_by_site(rows, day):
    """One list of (id, url, link_dead) per site, the longest first so it has the whole run to get through.
    Each list starts at a different place from one day to the next."""
    sites = collections.defaultdict(list)
    for row in rows:
        sites[site_of(row[1])].append(row)
    grouped = []
    for site, links in sorted(sites.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        start = (day.toordinal() * ROTATE_STEP) % len(links)
        grouped.append((site, links[start:] + links[:start]))
    return grouped


def _wait_asked_for(retry_after):
    try:
        return min(max(float(retry_after), 0), MAX_WAIT_SECONDS)
    except (TypeError, ValueError):
        return DEFAULT_WAIT_SECONDS


def check_site(links, deadline, check=None, sleep=time.sleep, clock=time.monotonic):
    """Runs in a worker thread: one site's links, one after another. Returns (results, why_it_stopped), where
    why_it_stopped is None when every link was asked for."""
    check = check or _check_one_link
    results = []
    failures = 0
    for product_id, product_url, currently_dead in links:
        if clock() > deadline:
            return results, "time limit"
        answer = check(product_id, product_url, currently_dead)
        sleep(PAUSE_SECONDS)
        if answer[2] in BACK_OFF_STATUSES:
            sleep(_wait_asked_for(answer[4]))
            answer = check(product_id, product_url, currently_dead)
            sleep(PAUSE_SECONDS)
            if answer[2] in BACK_OFF_STATUSES:
                return results, f"answered {answer[2]} twice"
        if answer[2] == 403:
            return results, "answered 403"
        results.append(answer)
        failures = failures + 1 if answer[3] else 0
        if failures >= MAX_FAILURES_IN_A_ROW:
            return results, "no answer"
    return results, None


def check_all_links():
    conn = setup_database()
    skipped = brands_not_checked_here()
    rows = [row[:3] for row in conn.execute("SELECT id, product_url, link_dead, brand FROM products")
            if row[3] not in skipped]
    if skipped:
        print(f"Not checked from here (link_check_from: local): {', '.join(sorted(skipped))}.")

    sites = group_by_site(rows, datetime.date.today())
    start_time = time.monotonic()
    deadline = start_time + MAX_TOTAL_RUNTIME_SECONDS
    checked = 0
    newly_dead = 0
    newly_revived = 0
    left_early = {}  # site -> (why, links not asked for)

    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_SITES_AT_ONCE) as pool:
        futures = {pool.submit(check_site, links, deadline): (site, len(links)) for site, links in sites}

        for future in concurrent.futures.as_completed(futures):
            site, total = futures[future]
            results, why = future.result()
            if why:
                left_early[site] = (why, total - len(results))
            for product_id, currently_dead, status, error, _ in results:
                checked += 1
                if error:
                    # Ambiguous (network hiccup, timeout, DNS blip) - don't touch
                    # the existing flag either way.
                    continue

                if status == 404 and not currently_dead:
                    conn.execute("UPDATE products SET link_dead = 1 WHERE id = ?", (product_id,))
                    newly_dead += 1
                elif status == 200 and currently_dead:
                    conn.execute("UPDATE products SET link_dead = 0 WHERE id = ?", (product_id,))
                    newly_revived += 1
            conn.commit()

    conn.close()
    total_seconds = round(time.monotonic() - start_time, 1)
    summary = (f"Checked {checked}/{len(rows)} links on {len(sites)} sites in {total_seconds}s. "
               f"{newly_dead} newly flagged dead, {newly_revived} revived. {len(left_early)} site(s) left early.")
    print(summary)
    reasons = collections.Counter(why for why, _ in left_early.values())
    detail = "; ".join(f"{site} ({why}, {count} not checked)" for site, (why, count)
                       in sorted(left_early.items(), key=lambda kv: -kv[1][1]))
    if left_early:
        print(f"Left early: {detail}")
    if os.environ.get("GITHUB_ACTIONS"):
        # shows on the run's page, so the outcome can be read without opening the log
        why_text = ", ".join(f"{why}: {n}" for why, n in reasons.most_common())
        print(f"::notice title=Link check::{summary} {why_text} {detail[:3000]}".rstrip())


if __name__ == "__main__":
    check_all_links()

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

  Checks run concurrently (see MAX_CONCURRENT_CHECKS) - each one is a
  single HEAD request to a different product's own site, almost
  entirely spent waiting on that response, so running many at once
  doesn't load any single target harder than a sequential pass would;
  it just stops one slow/unresponsive site from delaying every check
  queued after it. Added 2026-09-13 alongside the same fix in
  scrape.py's run(), once the catalog's growth trajectory (a few
  hundred brands, thousands more products) made a fully sequential
  pass over every product every night a real scaling problem.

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

import concurrent.futures
import json
import os
import time
from pathlib import Path

import requests

from scrape import HEADERS, setup_database

MAX_TOTAL_RUNTIME_SECONDS = 25 * 60  # same safety-ceiling principle as scrape.py - just a
                                      # bigger budget since this is only lightweight HEAD
                                      # requests, not full page fetches/pagination
REQUEST_TIMEOUT = 10
MAX_CONCURRENT_CHECKS = 20  # a HEAD request is much lighter than a full brand scrape, and each
                            # one hits a different product's own site - higher concurrency than
                            # scrape.py's MAX_CONCURRENT_BRANDS is reasonable here


def brands_not_checked_here():
    """The brands to leave alone in this run: in GitHub Actions, those whose links can only be checked locally."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return set()
    brands = json.loads((Path(__file__).parent / "brands.json").read_text())
    return {b["name"] for b in brands if b.get("link_check_from") == "local"}


def _check_one_link(product_id, product_url, currently_dead):
    """Runs in a worker thread - a single HEAD request, no shared state
    touched. The actual database UPDATE happens back on the main thread
    (see check_all_links) since SQLite isn't safe for concurrent writers."""
    try:
        resp = requests.head(
            product_url, headers=HEADERS, timeout=REQUEST_TIMEOUT, allow_redirects=True
        )
        return product_id, currently_dead, resp.status_code, None
    except requests.RequestException as e:
        return product_id, currently_dead, None, str(e)


def check_all_links():
    conn = setup_database()
    skipped = brands_not_checked_here()
    rows = [row[:3] for row in conn.execute("SELECT id, product_url, link_dead, brand FROM products")
            if row[3] not in skipped]
    if skipped:
        print(f"Not checked from here (link_check_from: local): {', '.join(sorted(skipped))}.")

    start_time = time.monotonic()
    checked = 0
    newly_dead = 0
    newly_revived = 0
    stopped_early = False

    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_CONCURRENT_CHECKS) as pool:
        futures = []
        for product_id, product_url, currently_dead in rows:
            if time.monotonic() - start_time > MAX_TOTAL_RUNTIME_SECONDS:
                print(f"Hit the {MAX_TOTAL_RUNTIME_SECONDS // 60}-minute safety limit before "
                      f"queuing every link - stopping here, remaining links get checked next run.")
                stopped_early = True
                break
            futures.append(pool.submit(_check_one_link, product_id, product_url, currently_dead))

        for future in concurrent.futures.as_completed(futures):
            product_id, currently_dead, status, error = future.result()
            checked += 1
            if error:
                # Ambiguous (network hiccup, timeout, DNS blip) - don't touch
                # the existing flag either way.
                continue

            if status == 404 and not currently_dead:
                conn.execute("UPDATE products SET link_dead = 1 WHERE id = ?", (product_id,))
                conn.commit()
                newly_dead += 1
            elif status == 200 and currently_dead:
                conn.execute("UPDATE products SET link_dead = 0 WHERE id = ?", (product_id,))
                conn.commit()
                newly_revived += 1

    conn.close()
    total_seconds = round(time.monotonic() - start_time, 1)
    print(f"Checked {checked}/{len(rows)} links in {total_seconds}s. "
          f"{newly_dead} newly flagged dead, {newly_revived} revived."
          + (" (stopped early)" if stopped_early else ""))


if __name__ == "__main__":
    check_all_links()

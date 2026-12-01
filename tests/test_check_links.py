"""The daily link check must stay gentle on the makers' sites however large the catalogue gets (scraper/check_links.py).
No request leaves the computer here: every answer is made up."""

import collections
import contextlib
import datetime
import io
import sqlite3
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent.parent / "scraper"))
import check_links  # noqa: E402

DAY = datetime.date(2026, 12, 1)


def links(n, site="maker.example"):
    return [(i, f"https://{site}/piece-{i}", 0) for i in range(n)]


def answers(*statuses, retry_after=None):
    """A stand-in for one HEAD request after another; None is a request that got no answer. Keeps what was asked."""
    queue = list(statuses)
    asked = []

    def check(product_id, url, dead):
        asked.append(url)
        status = queue.pop(0) if queue else 200
        return product_id, dead, status, None if status else "timed out", retry_after

    return check, asked


def run(rows, check, deadline=100.0, clock=lambda: 0.0):
    waits = []
    results, why = check_links.check_site(rows, deadline, check=check, sleep=waits.append, clock=clock)
    return results, why, waits


class GroupingTests(unittest.TestCase):
    def test_one_list_per_site_with_or_without_www_and_the_largest_first(self):
        rows = links(2, "small.example") + links(3, "big.example") + links(2, "www.big.example")
        grouped = check_links.group_by_site(rows, DAY)
        self.assertEqual([(site, len(found)) for site, found in grouped], [("big.example", 5), ("small.example", 2)])

    def test_each_day_starts_elsewhere_and_still_has_every_link(self):
        rows = links(1300)
        today = check_links.group_by_site(rows, DAY)[0][1]
        tomorrow = check_links.group_by_site(rows, DAY + datetime.timedelta(days=1))[0][1]
        self.assertNotEqual(today[0], tomorrow[0])
        self.assertEqual(sorted(today), rows)
        self.assertEqual(sorted(tomorrow), rows)


class OneSiteTests(unittest.TestCase):
    def test_a_pause_follows_every_request(self):
        check, _ = answers(200, 404, 200)
        results, why, waits = run(links(3), check)
        self.assertEqual((len(results), why), (3, None))
        self.assertEqual(waits, [check_links.PAUSE_SECONDS] * 3)
        self.assertGreaterEqual(check_links.PAUSE_SECONDS, 1)

    def test_too_many_requests_waits_as_asked_and_tries_once_more(self):
        check, asked = answers(429, 200, 200, retry_after="12")
        results, why, waits = run(links(2), check)
        self.assertEqual((len(results), why, len(asked)), (2, None, 3))
        self.assertIn(12, waits)

    def test_a_second_refusal_leaves_the_rest_of_the_site(self):
        for status in check_links.BACK_OFF_STATUSES:
            check, asked = answers(status, status)
            results, why, _ = run(links(10), check)
            self.assertEqual((results, why, len(asked)), ([], f"answered {status} twice", 2))

    def test_a_forbidden_answer_leaves_the_site_at_once(self):
        check, asked = answers(200, 403)
        results, why, _ = run(links(10), check)
        self.assertEqual((len(results), why, len(asked)), (1, "answered 403", 2))

    def test_a_site_that_stops_answering_is_left_alone(self):
        check, asked = answers(*[None] * 20)
        _, why, _ = run(links(20), check)
        self.assertEqual((why, len(asked)), ("no answer", check_links.MAX_FAILURES_IN_A_ROW))

    def test_the_wait_a_site_asks_for_has_a_default_and_a_ceiling(self):
        self.assertEqual(check_links._wait_asked_for(None), check_links.DEFAULT_WAIT_SECONDS)
        self.assertEqual(check_links._wait_asked_for("Wed, 02 Dec 2026 07:00:00 GMT"), check_links.DEFAULT_WAIT_SECONDS)
        self.assertEqual(check_links._wait_asked_for("86400"), check_links.MAX_WAIT_SECONDS)

    def test_nothing_is_asked_after_the_time_limit(self):
        check, asked = answers()
        results, why, _ = run(links(5), check, deadline=1.0, clock=lambda: 2.0)
        self.assertEqual((results, why, asked), ([], "time limit", []))


class WholeRunTests(unittest.TestCase):
    def test_a_site_never_has_two_requests_at_once_while_other_sites_are_checked_beside_it(self):
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE products (id INTEGER PRIMARY KEY, product_url TEXT, link_dead INTEGER, brand TEXT)")
        for site in range(6):
            for piece in range(8):
                conn.execute("INSERT INTO products (product_url, link_dead, brand) VALUES (?, 0, ?)",
                             (f"https://maker{site}.example/{piece}", f"Maker {site}"))
        lock = threading.Lock()
        open_now, most_at_once, most_sites = collections.Counter(), collections.Counter(), [0]

        def check(product_id, url, dead):
            site = check_links.site_of(url)
            with lock:
                open_now[site] += 1
                most_at_once[site] = max(most_at_once[site], open_now[site])
                most_sites[0] = max(most_sites[0], len(+open_now))
            time.sleep(0.005)
            with lock:
                open_now[site] -= 1
            return product_id, dead, 404 if url.endswith("/0") else 200, None, None

        class KeptOpen:                       # the run closes its database; the test still has to read it
            def __getattr__(self, name):
                return (lambda: None) if name == "close" else getattr(conn, name)

        with mock.patch.object(check_links, "setup_database", KeptOpen), \
                mock.patch.object(check_links, "_check_one_link", check), \
                mock.patch.object(check_links, "PAUSE_SECONDS", 0), \
                mock.patch.dict(check_links.os.environ, {}, clear=True), \
                contextlib.redirect_stdout(io.StringIO()):
            check_links.check_all_links()

        self.assertEqual(dict(most_at_once), {f"maker{n}.example": 1 for n in range(6)})
        self.assertGreater(most_sites[0], 1)
        self.assertEqual(conn.execute("SELECT SUM(link_dead) FROM products").fetchone()[0], 6)


if __name__ == "__main__":
    unittest.main()

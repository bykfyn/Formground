import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent.parent / "scraper"))
import scrape  # noqa: E402


def listing(handle, title):
    return {"handle": handle, "title": title, "product_type": "", "tags": [], "variants": [{"price": "100.00"}],
            "images": [{"src": "https://example.com/a.jpg"}], "body_html": "", "vendor": "TIPTOE"}


class TiptoeSecondsTest(unittest.TestCase):
    def test_seconds_listings_are_not_stored(self):
        pages = [{"products": [listing("tabouret-lou", "Tabouret LOU"),
                               listing("tabouret-lou-les-imparfaits", "Tabouret LOU"),
                               listing("tabouret-ssd-imparfait", "Tabouret SSD")]}, {"products": []}]
        with mock.patch.object(scrape, "_fetch_json", side_effect=pages), mock.patch.object(scrape.time, "sleep"):
            found = scrape.extract_shopify({"name": "Tiptoe", "url": "https://www.tiptoe.fr"})
        self.assertEqual([p["product_url"].rsplit("/", 1)[1] for p in found], ["tabouret-lou"])


if __name__ == "__main__":
    unittest.main()

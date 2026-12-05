"""The Makers filter finds makers by studio or showroom city, kept on the card but not shown."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scraper"))
import generate_brand_pages as pages  # noqa: E402


class MakerPlacesTest(unittest.TestCase):
    def test_studio_and_showroom_cities_are_loaded(self):
        places = pages.load_maker_places()
        self.assertIn("Odense", places["Le Klint"])
        self.assertIn("Copenhagen", places["Le Klint"])

    def test_card_carries_places_without_showing_them(self):
        data = [("Le Klint", "le-klint", ["Lighting"], 1, "Denmark", None, "independent"),
                ("Nowhere", "nowhere", ["Lighting"], 1, "Denmark", None, "independent")]
        page = pages.render_makers_index(data, {"Le Klint": "Odense Copenhagen"})
        self.assertIn('data-tier="independent" data-places="Odense Copenhagen">', page)
        self.assertIn('href="/brands/nowhere.html" data-tier="independent">', page)
        self.assertNotIn('<span class="maker-country">Odense', page)
        self.assertIn("card.dataset.places", page)


if __name__ == "__main__":
    unittest.main()

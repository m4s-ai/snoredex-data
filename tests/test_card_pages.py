#!/usr/bin/env python3
"""The static card pages (#1748, #1752, #1753): whole, distinct, true to the catalogue, and only live ones indexable."""
from html import unescape
from pathlib import Path
import json
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import ASSET_BASE_URL, catalogue_text  # noqa: E402
from card_pages import distinct_titles, render_pages  # noqa: E402
from image_size import image_size  # noqa: E402
from labels import display_date, display_value, site_links  # noqa: E402
from page_titles import TITLE_LENGTH, short_titles  # noqa: E402


def found(pattern: str, page: str) -> str:
    match = re.search(pattern, page, re.S)
    return unescape(match[1]) if match else ""


def page_facts(page: str) -> dict:
    return {unescape(label): unescape(value) 
            for label, value in re.findall(r"<dt>(.*?)</dt><dd>(?:<a [^>]*>)?(.*?)(?:</a>)?</dd>", page)}


class CardPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        document = json.loads(catalogue_text())
        cls.pages = render_pages()
        cls.languages = {row["localizationId"]: row["displayName"] for row in document["localizations"]}
        cls.artists = {row["artworkGroupId"]: row["artist"] for row in document["artworks"]}
        cls.active = {row["itemId"]: row for row in document["items"] if row["active"]}
        cls.retired = {row["itemId"] for row in document["items"] if not row["active"]}

    def page(self, item_id):
        return self.pages[f"cards/{item_id}/index.html"]

    def test_every_printing_has_exactly_one_page(self):
        self.assertEqual(self.pages.keys(), {f"cards/{key}/index.html" for key in self.active.keys() | self.retired})

    def test_facts_match_the_catalogue(self):
        for item_id, item in self.active.items():
            facts = page_facts(self.page(item_id))
            number = "/".join(filter(None, (item["collectorNumber"], item["collectorNumberDenominator"])))
            expected = {
                "Set": item["localSetName"], "Language": self.languages[item["localizationId"]],
                "Edition": item["edition"], "Finish": display_value(item["finish"]),
                "Foil pattern": display_value(item["foilPattern"]), "Rarity": (item["rarity"] or {}).get("display"),
                "Artist": self.artists[item["artworkGroupId"]],
                "Release": display_date(item["releaseDate"], item["releaseDatePrecision"], item["releaseApproximate"]),
                "Stamp / marking": ", ".join(mark["text"] for mark in item["markings"] if mark.get("text"))}
            for label, value in expected.items():
                self.assertEqual(facts.get(label), value if value and value != "unknown" else None, (item_id, label))
            self.assertTrue(facts["Set code / number"].endswith(number), item_id)
            for url in filter(lambda url: url.startswith("http"), item["sourceLinks"]):
                self.assertIn(f'href="{url.replace("&", "&amp;")}"', self.page(item_id).replace("&#x27;", "'"))

    def test_active_pages_are_canonical_and_indexable(self):
        for item_id in self.active:
            page = self.page(item_id)
            self.assertEqual(found(r'rel="canonical" href="(.*?)"', page), f"{ASSET_BASE_URL}cards/{item_id}/")
            self.assertNotIn("noindex", page)
            self.assertNotIn("location.replace", page)
            self.assertNotIn("http-equiv", page)

    def test_retired_pages_say_so_and_stay_out_of_the_index(self):
        self.assertTrue(self.retired)
        for item_id in self.retired:
            self.assertIn('<meta name="robots" content="noindex">', self.page(item_id))
            self.assertIn("no longer in the active collection", self.page(item_id))

    def test_titles_are_distinct_and_name_the_card_in_english(self):
        titles = [found("<title>(.*?)</title>", self.page(item_id)) for item_id in self.active]
        self.assertEqual(len(titles), len(set(titles)), [t for t in titles if titles.count(t) > 1][:5])
        for item_id, item in self.active.items():
            self.assertIn(item["cardName"], found("<title>(.*?)</title>", self.page(item_id)))
            self.assertIn(item["localSetName"] or "", found('name="description" content="(.*?)"', self.page(item_id)))

    def test_titles_fit_search_results(self):
        titles = [unescape(found("<title>(.*?)</title>", page)) for page in self.pages.values()]
        self.assertEqual([title for title in titles if len(title) > TITLE_LENGTH], [])

    def test_a_title_names_only_what_the_printing_needs(self):
        base = {"name": "Relaxo (Snorlax)", "english": "Snorlax", "number": "1/2", "set": "Jungle", "code": "JU 1/2",
                "language": "German", "edition": None, "finish": "Non-Holo", "pattern": "", "marks": "",
                "extra": "", "year": "2020"}
        reverse = dict(base, finish="Reverse Holo", pattern="Star", marks="Staff")
        ball = dict(reverse, pattern="Master Ball")
        long_set = dict(ball, set="A set with a rather long name")
        head = "Relaxo (Snorlax) 1/2 · Jungle · German"
        for parts, titles in (([base], [head]), ([reverse], [f"{head} · Reverse Holo"]),
                              ([base, dict(base, finish="Holo")], [f"{head} · Non-Holo", f"{head} · Holo"]),
                              ([reverse, ball], [f"{head} · Reverse Holo · Star", f"{head} · Reverse Holo · Master Ball"]),
                              ([long_set, dict(long_set, pattern="Poké Ball")],
                               ["Relaxo (Snorlax) JU 1/2 · German · Reverse Holo · Master Ball",
                                "Relaxo (Snorlax) JU 1/2 · German · Reverse Holo · Poké Ball"])):
            self.assertEqual(list(short_titles(dict(enumerate(parts))).values()), titles)
        endless = short_titles({"a": dict(base, english="Snorlax " * 20, name="Snorlax " * 20)})["a"]
        self.assertTrue(endless.endswith("…") and len(endless) <= TITLE_LENGTH, endless)

    def test_alike_titles_add_what_differs(self):
        base = {"cardName": "Snorlax", "localCardName": None, "collectorNumber": "1", "collectorNumberDenominator": None,
                "edition": None, "finish": "holo", "foilPattern": None, "markings": []}
        items = [dict(base, itemId=key) for key in ("a", "b")]
        facts = {"a": {"Language": "English", "Card size": "Standard"}, "b": {"Language": "English", "Card size": "Jumbo"}}
        self.assertEqual(distinct_titles(facts, items), {"a": "Snorlax 1 · English · Holo · Standard",
                                                         "b": "Snorlax 1 · English · Holo · Jumbo"})

    def test_images_state_their_real_size(self):
        for item_id in list(self.active)[::50]:
            image = re.search(r'<img id="card-photo" src="../../(.*?)".*?width="(\d+)" height="(\d+)"', self.page(item_id))
            if image:
                self.assertEqual(image_size(ROOT / image[1]), (int(image[2]), int(image[3])), item_id)


class Words(unittest.TestCase):
    def test_dates(self):
        self.assertEqual([display_date("1997-03-05", "day", False), display_date("2000-02-01", "month", True),
                          display_date("1999", "year", False), display_date(None, None, False)],
                         ["5 Mar 1997", "≈ Feb 2000", "1999", "Undated"])

    def test_source_links_name_the_site_and_number_repeats(self):
        links = site_links(["https://www.ebay.de/itm/1", "https://www.ebay.co.uk/itm/2", "https://i.ebayimg.com/x.jpg",
                            "https://shop.example.org/card"])
        self.assertEqual([label for label, _ in links], ["eBay listing", "eBay listing (2)", "eBay image", "example.org"])


if __name__ == "__main__":
    unittest.main()

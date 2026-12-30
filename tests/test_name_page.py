#!/usr/bin/env python3
"""The names page and the search terms (#1794): printed names only, each from a documented printing of its language."""
from html import unescape
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import ASSET_BASE_URL  # noqa: E402
from card_pages import language_of, page_tables, search_term  # noqa: E402
from check import documented, load  # noqa: E402
from name_page import documented_names, render_name_page, without_level  # noqa: E402
from publish import rendered_pages  # noqa: E402

ROW = re.compile(r'<tr><th scope="row"><a href="\.\./languages/[a-z-]+/">(.*?)</a></th><td>(.*?)</td></tr>')
NAME = re.compile(r'<span lang="([\w-]+)" translate="no">(.*?)</span><button [^>]*data-copy-text="(.*?)"')


class NamePage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = load()
        cls.tables = page_tables(cls.model)
        cls.page = render_name_page(ROOT, cls.model)["names/index.html"]
        cls.printed = {}
        for item in filter(documented, cls.model["printings"]["printings"]):
            if item["localCardName"]:
                language = language_of(item, cls.tables)
                cls.printed.setdefault((language["displayName"], language["languageCode"]), set()).add(
                    (without_level(item["cardName"]), without_level(item["localCardName"])))

    def shown(self) -> set:
        """(card, language, code, name) of every line, with the copied text checked against the name."""
        found = set()
        for section in re.findall(r"<section>(.*?)</section>", self.page):
            card = unescape(re.search(r"<h2[^>]*>(.*?)</h2>", section)[1])
            for language, cell in ROW.findall(section):
                for code, name, copied in NAME.findall(cell):
                    self.assertEqual(name, copied)
                    found.add((card, unescape(language), code, unescape(name)))
        return found

    def test_every_name_is_printed_on_a_documented_card_of_its_language(self):
        shown = self.shown()
        self.assertEqual(len(shown), self.page.count("data-copy-text="))
        for card, language, code, name in shown:
            self.assertIn((card, name), self.printed[language, code], (card, language))

    def test_no_plain_name_is_missing_and_no_language_is_guessed(self):
        expected = {(*language, name) for language, names in self.printed.items() for card, name in names if card == "Snorlax"}
        self.assertEqual({(language, code, name) for card, language, code, name in self.shown() if card == "Snorlax"}, expected)

    def test_the_most_frequent_spelling_comes_first(self):
        item = next(filter(documented, self.model["printings"]["printings"]))
        rows = [dict(item, cardName="Snorlax", localCardName=name) for name in ("Rare", "Often GX", "Often GX", "OftenGX", None)]
        [(_, names)] = documented_names({"printings": {"printings": rows}}, self.tables)["Snorlax"]
        self.assertEqual(names, ["Often GX", "Rare"])

    def test_search_terms(self):
        card = {"cardName": "Snorlax", "localCardName": "Relaxo", "collectorNumber": "117", "collectorNumberDenominator": "159"}
        self.assertEqual(search_term(card, {"Set": "Journey Together"}), "Relaxo 117/159")
        self.assertEqual(search_term(dict(card, collectorNumber=None), {"Set": "Jungle"}), "Relaxo Jungle")
        self.assertEqual(search_term(dict(card, cardName="Ghetsis", localCardName="G-Cis"), {}), "G-Cis 117/159")
        self.assertEqual(search_term(dict(card, localCardName=None), {}), "Snorlax 117/159")

    def test_published_and_linked(self):
        published = rendered_pages()
        self.assertIn(f"<loc>{ASSET_BASE_URL}names/</loc>", published["sitemap.xml"])
        self.assertIn('<a href="names/">', (ROOT / "index.html").read_text(encoding="utf-8"))
        for path, page in published.items():
            if path.startswith("languages/"):
                self.assertIn(f'<a href="{"../" * path.count("/")}names/">', page, path)
            if path.startswith("cards/") and 'content="noindex"' not in page:
                self.assertEqual(page.count("data-copy-text="), 1, path)


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""The overview pages (#1760): one per language, each listing exactly that language's printings."""
from html import unescape
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import ASSET_BASE_URL  # noqa: E402
from check import load  # noqa: E402
from discovery import language_path  # noqa: E402
from language_pages import render_language_pages  # noqa: E402
from page_rows import TranslatableText, read_rows  # noqa: E402
from publish import rendered_pages  # noqa: E402


class LanguagePages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        model = load()
        cls.pages = render_language_pages(ROOT, model)
        languages = {row["localizationId"]: row["displayName"] for row in model["sets"]["localizations"]}
        editions = {row["setEditionId"]: languages[row["localizationId"]] for row in model["sets"]["setEditions"]}
        cls.printings = {}
        for row in model["printings"]["printings"]:
            if row["active"] and row["itemKind"] == "verified-printing":
                cls.printings.setdefault(editions[row["setEditionId"]], []).append(row["itemId"])

    def test_every_language_has_one_page(self):
        self.assertEqual(self.pages.keys(), {"languages/index.html"} | {language_path(name) + "index.html" for name in self.printings})
        self.assertEqual(len(self.pages), len(self.printings) + 1, "two languages share an address")

    def test_the_index_links_every_language_with_its_count(self):
        listed = re.findall(r'<li><a href="\.\./(languages/[a-z-]+/)">(.*?)</a> (\d+)</li>', self.pages["languages/index.html"])
        self.assertEqual({(path, unescape(name), int(number)) for path, name, number in listed},
                         {(language_path(name), name, len(items)) for name, items in self.printings.items()})
        self.assertIn(f"<loc>{ASSET_BASE_URL}languages/</loc>", rendered_pages()["sitemap.xml"])
        for name in self.printings:
            self.assertIn('<a href="../../languages/">', self.pages[language_path(name) + "index.html"])

    def test_a_page_lists_exactly_its_languages_printings(self):
        for name, items in self.printings.items():
            page = self.pages[language_path(name) + "index.html"]
            listed = re.findall(r'<li><a href="../../cards/([^"/]+)/">', page)
            self.assertEqual(sorted(listed), sorted(items), name)
            summary = unescape(re.search(r'<p id="overview-summary">(.*?)</p>', page)[1])
            self.assertTrue(summary.startswith(f"{len(items)} documented printing"), summary)
            finishes = re.search(r"Finishes: (.*?)\.", summary)[1]
            self.assertEqual(sum(map(int, re.findall(r" (\d+)(?:,|$)", finishes))), len(items), summary)

    def test_a_translation_leaves_the_printed_names_alone(self):
        rows = read_rows(ROOT)
        for name in self.printings:
            text = TranslatableText(self.pages[language_path(name) + "index.html"]).parts
            names = {value for row in rows if row["languageLabel"] == name
                     for value in (row["name"], row["setName"], row["artist"], *row["markings"])}
            self.assertFalse(names & set(text), name)
            self.assertFalse([part for part in text if "Holo" in part], name)  # finishes, the counts in the introduction included
            self.assertIn("Other languages", text)

    def test_pages_are_distinct_canonical_and_reachable(self):
        self.assertEqual(len({re.search("<title>(.*?)</title>", page)[1] for page in self.pages.values()}), len(self.pages))
        published = rendered_pages()
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        for name in self.printings:
            address = ASSET_BASE_URL + language_path(name)
            self.assertIn(f'<link rel="canonical" href="{address}">', self.pages[language_path(name) + "index.html"])
            self.assertIn(f"<loc>{address}</loc>", published["sitemap.xml"])
            self.assertIn(f'<a href="{language_path(name)}">', home)
            card = published[f"cards/{self.printings[name][0]}/index.html"]
            self.assertIn(f'<a href="../../{language_path(name)}">', card)

    def test_addresses(self):
        self.assertEqual([language_path("Spanish (Latin America)"), language_path("Japanese")],
                         ["languages/spanish-latin-america/", "languages/japanese/"])


if __name__ == "__main__":
    unittest.main()

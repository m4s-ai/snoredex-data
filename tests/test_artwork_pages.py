#!/usr/bin/env python3
"""The overview by artwork (#1795): every printing belongs to one artwork, and its page lists them by release."""
from html import unescape
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from artwork_pages import pictured, picture_note, render_artwork_pages  # noqa: E402
from build import ASSET_BASE_URL, UNDATED, release_sort  # noqa: E402
from card_pages import dated_by, page_tables  # noqa: E402
from check import documented, load  # noqa: E402
from discovery import artwork_path  # noqa: E402
from page_rows import TranslatableText, read_rows  # noqa: E402
from page_titles import TITLE_LENGTH  # noqa: E402
from publish import rendered_pages  # noqa: E402

CARD = re.compile(r'<a href="(?:\.\./)+cards/([^"/]+)/"><span class="picture">')
SUMMARY = re.compile(r'<p id="artwork-summary">([\d,]+) documented printings show (\d+) different artworks')


class ArtworkPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = load()
        cls.tables = page_tables(cls.model)
        cls.pages = render_artwork_pages(ROOT, cls.model)
        cls.overview = cls.pages["artworks/index.html"]
        cls.groups = {}
        for row in cls.model["printings"]["printings"]:
            if documented(row):
                cls.groups.setdefault(row["artworkGroupId"], []).append(row)

    def test_the_overview_shows_every_artwork_once(self):
        shared = {group for group, rows in self.groups.items() if len(rows) > 1}
        self.assertEqual(sorted(re.findall(r'<li><a href="\.\./artworks/([^"/]+)/">', self.overview)), sorted(shared))
        single = [rows[0]["itemId"] for rows in self.groups.values() if len(rows) == 1]
        self.assertEqual(sorted(CARD.findall(self.overview)), sorted(single), "a lone printing is linked directly")
        self.assertEqual(self.pages.keys(), {artwork_path(group) + "index.html" for group in shared} | {"artworks/index.html"})
        printings, artworks = SUMMARY.search(self.overview).groups()
        self.assertEqual((int(printings.replace(",", "")), int(artworks)), (sum(map(len, self.groups.values())), len(self.groups)))

    def test_cameos_have_their_own_section(self):
        own, cameos = self.overview.split('<section id="cameos">')
        for group, rows in self.groups.items():
            address = f'/artworks/{group}/"' if len(rows) > 1 else f'/cards/{rows[0]["itemId"]}/"'
            self.assertIn(address, cameos if self.tables["artworks"][group]["cameo"] else own)

    def test_a_page_lists_exactly_its_printings_by_release(self):
        for group, rows in self.groups.items():
            if len(rows) == 1:
                continue
            listed = CARD.findall(self.pages[artwork_path(group) + "index.html"])
            self.assertEqual(sorted(listed), sorted(row["itemId"] for row in rows), group)
            dates = {row["itemId"]: dated_by(row, self.tables).get("releaseDate") for row in rows}
            order = [release_sort(dates[item]) if dates[item] else UNDATED for item in listed]
            self.assertEqual(order, sorted(order), group)

    def test_only_representative_pictures_are_marked(self):
        exact, other = {"exact": True}, {"exact": False}
        self.assertEqual([picture_note(image) for image in (exact, other, None)], ["", "Representative picture", ""])
        for group, rows in self.groups.items():
            image = pictured(rows, {}, self.tables, ROOT)
            page = self.pages.get(artwork_path(group) + "index.html")
            if page and image and image["exact"]:
                self.assertIn('<figcaption id="image-caption"></figcaption>', page, group)

    def test_a_translation_leaves_the_printed_names_alone(self):
        rows = read_rows(ROOT)
        names = {value for row in rows for value in (row["name"], row["setName"], row["artist"], *row["markings"]) if value}
        for name, page in self.pages.items():
            text = TranslatableText(page.partition('<main class="printing-detail">')[2]).parts
            self.assertFalse(names & set(text) - {"Unknown"}, name)
            self.assertNotIn('<span translate="no"></span>', page, name)
        page = self.pages["artworks/jungle-snorlax/index.html"]
        self.assertIn('by <span translate="no">Ken Sugimori</span>, first in <span translate="no">Pokémon Jungle</span>', page)

    def test_pages_are_distinct_canonical_and_reachable(self):
        titles = [unescape(re.search("<title>(.*?)</title>", page)[1]) for page in self.pages.values()]
        self.assertEqual(len(set(titles)), len(titles))
        self.assertLessEqual(max(map(len, titles)), TITLE_LENGTH)
        published = rendered_pages()
        for name, page in self.pages.items():
            address = ASSET_BASE_URL + name.removesuffix("index.html")
            self.assertIn(f'<link rel="canonical" href="{address}">', page)
            self.assertIn(f"<loc>{address}</loc>", published["sitemap.xml"])
        self.assertIn('<a href="artworks/">', (ROOT / "index.html").read_text(encoding="utf-8"))
        linked = [page for name, page in published.items() if name.startswith("cards/") and '<section id="card-artwork">' in page]
        self.assertTrue(linked)
        for page in linked:
            self.assertRegex(page, r'<p class="artwork-link"><a href="\.\./\.\./artworks/[^"/]+/">All \d+ printings')


if __name__ == "__main__":
    unittest.main()

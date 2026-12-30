#!/usr/bin/env python3
"""The overview by artwork (#1795): every printing belongs to one artwork, and its page lists them by release."""
from html import unescape
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from artwork_pages import ONE_LANGUAGE, latest_day, pictured, render_artwork_pages  # noqa: E402
from build import ASSET_BASE_URL  # noqa: E402
from card_pages import card_image, dated_by, language_of, page_tables, read_social  # noqa: E402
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
            dates = {row["itemId"]: latest_day(dated_by(row, self.tables)) for row in rows}
            order = [dates[item] for item in listed]
            self.assertEqual(order, sorted(order), group)

    def test_an_imprecise_date_is_not_called_the_first(self):
        def day(date, precision):
            return latest_day({"releaseDate": date, "releaseDatePrecision": precision})
        self.assertEqual([day("2006-06-29", "day"), day("2006-06-01", "month"), day("2006-06-01", "period"), day("2006", "year"), latest_day({})],
                         ["2006-06-29", "2006-06-31", "2006-06-31", "2006-12-31", "9999-99-99"])
        page = self.pages["artworks/snorlax-delta/index.html"]  # an Italian printing is dated "2006" only
        self.assertRegex(page, r"<dt>First printing</dt><dd><a [^>]+>29 Jun 2006 · Japanese</a>")
        page = self.pages["artworks/hop-snorlax-cheering/index.html"]  # Portuguese ones are dated "≈ Mar 2025" only
        self.assertRegex(page, r"<dt>First printing</dt><dd><a [^>]+>15 Mar 2025 · English</a>")

    def test_an_undated_printing_does_not_hide_the_latest_release(self):
        for group, rows in self.groups.items():
            dates = {dated_by(row, self.tables).get("releaseDate") for row in rows} - {None}
            if len(rows) > 1:
                page = self.pages[artwork_path(group) + "index.html"]
                self.assertEqual("<dt>Latest release</dt>" in page, len(dates) > 1, group)

    def test_one_language_is_named_as_the_state_of_the_evidence(self):
        single = [group for group, rows in self.groups.items()
                  if len({language_of(row, self.tables)["displayName"] for row in rows}) == 1]
        self.assertTrue(single)
        self.assertEqual(self.overview.count(ONE_LANGUAGE), len(single))

    def test_only_representative_pictures_are_marked(self):
        shares, seen = read_social(ROOT), set()
        for group, rows in self.groups.items():
            if len(rows) == 1:
                continue
            page = self.pages[artwork_path(group) + "index.html"]
            for row in rows:
                image = card_image(row, shares.get(row["itemId"]), self.tables, ROOT)
                tile = page.split('id="printings"')[1].split(f'/cards/{row["itemId"]}/">')[1].split("</a>")[0]
                marked = bool(image and not image["exact"])
                self.assertEqual("Representative picture" in tile, marked, row["itemId"])
                seen.add(marked)
        self.assertEqual(seen, {True, False})

    def test_an_exact_card_shaped_picture_stands_for_the_artwork(self):
        def image(exact, height):
            return {"exact": exact, "stamp": None, "sizes": [{"path": f"{exact}{height}", "width": 100, "height": height}]}
        items = [{"itemId": str(number)} for number in range(4)]
        images = dict(zip("0123", [image(False, 140), image(True, 100), image(True, 140), image(True, 139)]))
        with patch("artwork_pages.card_image", lambda item, *_: images[item["itemId"]]):
            self.assertIs(pictured(items, {}, {}, ROOT), images["2"])
            self.assertIs(pictured(items[:2], {}, {}, ROOT), images["1"])
            self.assertIs(pictured(items[:1], {}, {}, ROOT), images["0"])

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
        for group, rows in self.groups.items():
            for row in rows:
                way = f'<p class="artwork-link"><a href="../../artworks/{group}/">All {len(rows)} printings'
                self.assertEqual(way in published[f"cards/{row['itemId']}/index.html"], len(rows) > 1, row["itemId"])


if __name__ == "__main__":
    unittest.main()

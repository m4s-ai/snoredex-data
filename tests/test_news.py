#!/usr/bin/env python3
"""What's new (#1790): new printings and owner photographs on their day, as a page and as an Atom feed."""
from html import unescape
from pathlib import Path
import re
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import ASSET_BASE_URL  # noqa: E402
from card_pages import page_tables, read_social  # noqa: E402
from check import documented, load  # noqa: E402
from news import ATOM, SHOWN, photographed_on, render_news  # noqa: E402
from publish import rendered_pages  # noqa: E402

DAY, NEXT = "2099-03-05", "2099-03-06"


def sections(page: str) -> dict[str, str]:
    return dict(re.findall(r'<section id="([\d-]+)" class="news-day">(.*?)</section>', page))


def groups(section: str) -> dict[str, list[str]]:
    parts = re.split(r"<h3>(.*?)</h3>", section)[1:]
    return {title: re.findall(r'href="../cards/([^"/]+)/"', body) for title, body in zip(parts[::2], parts[1::2])}


class News(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = load()
        tables, shares = page_tables(cls.model), read_social(ROOT)
        cls.active = [row for row in cls.model["printings"]["printings"] if documented(row)]
        cls.photos = {row["itemId"]: day for row in cls.active
                      if (day := photographed_on(row, shares.get(row["itemId"]), cls.model, tables))}
        cls.plain = [row["itemId"] for row in cls.active if row["itemId"] not in cls.photos]

    def staged(self, added: dict[str, str], photographed: dict[str, str] | None = None, as_of: str = NEXT) -> dict:
        """The news of the real catalogue with other days: `added` by item, `photographed` by item."""
        printings = [dict({key: value for key, value in row.items() if key != "addedAt"},
                          **({"addedAt": added[row["itemId"]]} if row["itemId"] in added else {}))
                     for row in self.model["printings"]["printings"]]
        cited = {row["sourcePrintingId"]: row["itemId"] for row in self.active if row["sourcePrintingId"]}
        specimens = {key: dict(row, recordedAt=next((day for ref in row["citedBy"] if (
            day := (photographed or {}).get(cited.get(ref)))), row["recordedAt"]))
            for key, row in self.model["specimens"].items()}
        return render_news(ROOT, dict(self.model, specimens=specimens, printings=dict(
            self.model["printings"], meta={"dataAsOf": as_of}, printings=printings)))

    def entries(self, pages: dict) -> dict[str, ET.Element]:
        return {entry.findtext(f"{{{ATOM}}}id"): entry for entry in ET.fromstring(pages["feed.xml"]).iter(f"{{{ATOM}}}entry")}

    def photographed(self) -> str:
        """A printing whose own photograph cites it by its printing id."""
        printing = {row["sourcePrintingId"] for row in self.active if row["itemId"] in self.photos}
        cited = {ref for row in self.model["specimens"].values() if row.get("photographedBy") for ref in row["citedBy"]}
        return next(row["itemId"] for row in self.active if row["sourcePrintingId"] in printing & cited)

    def test_a_printing_and_a_photo_stand_on_their_day(self):
        new, photo = self.plain[0], self.photographed()
        shown = {day: groups(html) for day, html in sections(self.staged({new: DAY}, {photo: NEXT})["new/index.html"]).items()}
        self.assertEqual(shown, {NEXT: {"New owner photos": [photo]}, DAY: {"New printings": [new]}})
        self.assertEqual(list(shown), [NEXT, DAY], "newest first")

    def test_a_printing_photographed_on_its_first_day_is_listed_once(self):
        item = self.photographed()
        self.assertEqual({day: groups(html) for day, html in sections(self.staged({item: DAY}, {item: DAY})["new/index.html"]).items()},
                         {DAY: {"New printings": [item]}})

    def test_the_window_is_ninety_days_and_ends_with_the_data(self):
        first, second = self.plain[:2]
        days = sections(self.staged({first: "2099-01-01", second: "2098-12-31"}, as_of="2099-03-31")["new/index.html"])
        self.assertEqual(list(days), ["2099-01-01"])

    def test_a_long_group_folds_its_rest(self):
        for count in (SHOWN, SHOWN + 1):
            page = self.staged(dict.fromkeys(self.plain[:count], DAY))["new/index.html"]
            self.assertEqual(sorted(groups(sections(page)[DAY])["New printings"]), sorted(self.plain[:count]))
            self.assertEqual(page.count("<details"), count - SHOWN)

    def test_an_addition_changes_the_days_entry_and_adds_none(self):
        before = self.entries(self.staged({self.plain[0]: DAY}))
        after = self.entries(self.staged(dict.fromkeys(self.plain[:2], DAY)))
        self.assertEqual(before.keys(), after.keys())
        [(old, new)] = [(before[key], after[key]) for key in before]
        for field in ("updated", "title", "content"):
            self.assertNotEqual(old.findtext(f"{{{ATOM}}}{field}"), new.findtext(f"{{{ATOM}}}{field}"))
        self.assertLess(old.findtext(f"{{{ATOM}}}updated"), new.findtext(f"{{{ATOM}}}updated"))

    def test_the_feed_is_atom_and_says_what_the_page_says(self):
        """RFC 4287: id, title and updated on the feed and each entry, one author, a self link, absolute addresses."""
        pages = render_news(ROOT, self.model)
        feed, shown = ET.fromstring(pages["feed.xml"]), sections(pages["new/index.html"])
        self.assertEqual(feed.tag, f"{{{ATOM}}}feed")
        self.assertTrue(feed.findtext(f"{{{ATOM}}}author/{{{ATOM}}}name"))
        links = {link.get("rel"): link.get("href") for link in feed.findall(f"{{{ATOM}}}link")}
        self.assertEqual(links, {"self": ASSET_BASE_URL + "feed.xml", "alternate": ASSET_BASE_URL + "new/"})
        entries = feed.findall(f"{{{ATOM}}}entry")
        for node in (feed, *entries):
            for field in ("id", "title", "updated"):
                self.assertEqual(len(node.findall(f"{{{ATOM}}}{field}")), 1)
            self.assertRegex(node.findtext(f"{{{ATOM}}}updated"), r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual([entry.findtext(f"{{{ATOM}}}id").rsplit("/", 1)[1] for entry in entries], list(shown))
        for entry, section in zip(entries, shown.values()):
            content = entry.find(f"{{{ATOM}}}content")
            self.assertEqual(content.get("type"), "html")
            linked = re.findall(rf'href="{re.escape(ASSET_BASE_URL)}cards/([^"/]+)/"', content.text)
            self.assertEqual(linked, [item for items in groups(section).values() for item in items])

    def test_nothing_new_is_still_a_valid_page_and_feed(self):
        pages = self.staged({}, as_of="2199-01-01")
        self.assertIn("Nothing new", pages["new/index.html"])
        self.assertEqual(ET.fromstring(pages["feed.xml"]).findtext(f"{{{ATOM}}}updated"), "2199-01-01T00:00:00Z")

    def test_two_builds_agree(self):
        self.assertEqual(render_news(ROOT, self.model), render_news(ROOT, load()))

    def test_it_is_published_and_found(self):
        published, home = rendered_pages(), (ROOT / "index.html").read_text(encoding="utf-8")
        page = published["new/index.html"]
        self.assertIn(f"<loc>{ASSET_BASE_URL}new/</loc>", published["sitemap.xml"])
        self.assertIn(f'<link rel="canonical" href="{ASSET_BASE_URL}new/">', page)
        self.assertNotIn("../../", page)
        self.assertRegex(home, r'<link rel="alternate" type="application/atom\+xml"[^>]* href="feed.xml">')
        self.assertRegex(page, r'<link rel="alternate" type="application/atom\+xml"[^>]* href="../feed.xml">')
        self.assertIn('<a class="news-link" href="new/">', home)
        self.assertIn('<a href="../feed.xml">', page)
        self.assertEqual(unescape(re.search("<h1>(.*?)</h1>", page)[1]), "What's new")


if __name__ == "__main__":
    unittest.main()

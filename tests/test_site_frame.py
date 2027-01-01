#!/usr/bin/env python3
"""One menu on every page: the built pages and the two hand-written ones name the same entries."""
from html import unescape
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import ASSET_BASE_URL  # noqa: E402
from publish import rendered_pages  # noqa: E402
from site_frame import MENU, menu  # noqa: E402

LINK = re.compile(r'<a[^>]* href="([^"]*)"[^>]*>([^<]*)</a>')


def links(up: str, page: str) -> list[tuple[str, str]]:
    return [(href.removeprefix(up), unescape(label)) for href, label in LINK.findall(page)]


class SiteFrame(unittest.TestCase):
    def test_every_page_has_the_menu_once(self):
        pages = {path: page for path, page in rendered_pages().items() if path.endswith(".html")}
        pages["index.html"] = (ROOT / "index.html").read_text(encoding="utf-8")
        for path, page in pages.items():
            up = "../" * path.count("/")
            [found] = re.findall(r'<nav class="site-menu".*?</nav>', page)
            self.assertEqual(links(up, found), list(MENU), path)
            self.assertEqual(found.count("aria-current"), 1, path)

    def test_the_hand_written_pages_keep_up(self):
        old = (ROOT / "card.html").read_text(encoding="utf-8")
        self.assertIn(menu("", MENU[0][0]).replace('"#collection"', '"index.html#collection"'), old)
        missing = (ROOT / "404.html").read_text(encoding="utf-8")
        self.assertEqual(links(ASSET_BASE_URL, re.search("<nav.*?</nav>", missing, re.S)[0]), list(MENU))


if __name__ == "__main__":
    unittest.main()

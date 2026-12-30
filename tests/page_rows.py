"""The homepage's table rows for tests: read them from a build, or give a page its own (#1749)."""
from html.parser import HTMLParser
from pathlib import Path
import json
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import ROW_FILES, row_part  # noqa: E402

PAGE_ROWS = "Object.values(self.SNOREDEX_ROWS).flat()"  # the same rows inside the browser
ROW_SCRIPTS = re.compile(r'<script src="collection-rows-1.*collection-rows-\d+\.js[^>]*></script>', re.S)


class TranslatableText(HTMLParser):
    """The parts of a page's body that a browser may translate: all text outside translate="no" (#1797)."""
    VOID = {"area", "br", "img", "input", "link", "meta", "hr", "source", "wbr", "path", "rect"}

    def __init__(self, page: str):
        super().__init__()
        self.open, self.parts = [], []
        self.feed(page.partition("<body")[2].partition(">")[2])

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            kept = dict(attrs).get("translate") == "no" or tag in ("script", "style")
            self.open.append((tag, kept or bool(self.open and self.open[-1][1])))

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        while self.open and tag not in self.VOID and self.open.pop()[0] != tag:
            pass

    def handle_data(self, data):
        if not (self.open and self.open[-1][1]):
            self.parts += filter(None, (part.strip() for part in data.split(" · ")))


def read_rows(folder: Path) -> list[dict]:
    texts = [(folder / name).read_text(encoding="utf-8") for name in ROW_FILES]
    return [row for text in texts for row in json.loads(text.split("] = ", 1)[1].rstrip(";\n"))]


def page_with_rows(index: str, rows: list[dict]) -> str:
    """index.html with exactly `rows` inline instead of its row files."""
    script = "<script>" + row_part("fixture", rows).replace("</", "<\\/") + "</script>"
    page, replaced = ROW_SCRIPTS.subn(lambda _: script, index)
    page, named = re.subn(r'"rowParts":\[[^]]*\]', '"rowParts":["fixture"]', page)
    assert (replaced, named) == (1, 1), "index.html no longer names its row files as expected"
    return page

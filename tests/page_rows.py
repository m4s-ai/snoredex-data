"""The homepage's table rows for tests: read them from a build, or give a page its own (#1749)."""
from pathlib import Path
import json
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import ROW_FILES, row_part  # noqa: E402

PAGE_ROWS = "Object.values(self.SNOREDEX_ROWS).flat()"  # the same rows inside the browser
ROW_SCRIPTS = re.compile(r'<script src="collection-rows-1.*collection-rows-\d+\.js[^>]*></script>', re.S)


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

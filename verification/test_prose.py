#!/usr/bin/env python3
"""The house writing rules in the active documents and page templates.

Same files as test_links.py. Fenced and inline code is skipped. Exit 1 lists every finding.
R1: documents assert no catalogue counts; the page and the database compute them (AGENTS.md).
R2: link text names the site, never the full URL.
"""
from __future__ import annotations

import re
import sys

from test_links import EXEMPT, PAGES, tracked

# Verbatim licence texts are not ours to restyle; dated history records keep their figures.
PROSE_EXEMPT = EXEMPT + ("LICENSES/", "verification/history/")
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.S)
RULES = (
    ("R1 count", re.compile(r"\b\d{2,}\s+(?:printings|specimens|claims|records|languages|sets|cards)\b", re.I)),
    ("R2 URL as link text", re.compile(r"\[\s*https?://[^\]]*\]\(|>\s*https?://[^<]*</a>")),
)


def problems(files: dict[str, str]) -> list[str]:
    """`file:line: rule: match` for every rule hit in `files` (path -> text)."""
    found = []
    for name, text in sorted(files.items()):
        prose = CODE.sub(lambda m: "\n" * m.group().count("\n"), text)
        for number, line in enumerate(prose.splitlines(), 1):
            for rule, pattern in RULES:
                found += [f"{name}:{number}: {rule}: {hit.group()}" for hit in pattern.finditer(line)]
    return found


def main() -> int:
    seeded = problems({"a.md": "We hold 123 printings.\nSee [https://x.example](https://x.example)."})
    assert seeded == ["a.md:1: R1 count: 123 printings", "a.md:2: R2 URL as link text: [https://x.example]("], seeded
    assert problems({"p.html": '<a href="https://x.example">https://x.example</a>'}) == [
        "p.html:1: R2 URL as link text: >https://x.example</a>"]
    assert problems({"a.md": "Up to 20 images; see [x.example](https://x.example).\n```\n123 printings\n```\n"
                             "`45 cards`"}) == []
    checked = {name: text for name, text in tracked().items()
               if (name.endswith(".md") and not name.startswith(PROSE_EXEMPT)) or name in PAGES}
    found = problems(checked)
    for problem in found:
        print(problem)
    print(f"prose: {len(checked)} documents checked, {len(found)} findings")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Every relative link (and every repository blob link) in the documents and page templates resolves to a file in the repository.

Markdown outside verification/archive and evidence and the dated readiness audit, plus
templates/index.html and site/gallery.html (both rendered at the repository root). A `#fragment` on
a Markdown target must name a heading there. Exit 1 lists every broken link.
"""
from __future__ import annotations

import posixpath
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
# PUBLIC-READINESS-AUDIT.md is a dated record kept unchanged for publication check P3.
EXEMPT = ("verification/archive/", "verification/evidence/", "verification/history/PUBLIC-READINESS-AUDIT.md")
# What scripts/build.py writes beside the pages, and the overviews scripts/publish.py adds; Git ignores it, so only a page may link it.
BUILT = {"index.html", "collector_catalogue.json", "snoredex.sqlite", "snoredex-tracker-template.sqlite", "artworks", "names", "about", "."}
ROOT_PAGES = ("templates/index.html", "site/gallery.html")  # rendered at the repository root
PAGES = (*ROOT_PAGES, "templates/about.html")  # about/ lies one level deep, as its template does
MARKDOWN_LINK = re.compile(r"\]\(([^)\s]+)\)")
HTML_LINK = re.compile(r'(?:href|src)="([^"]+)"')
# The site links documentation to its rendered GitHub view (Pages serves Markdown raw); those
# links still name repository files and headings, so they are checked as repository paths.
REPO_BLOB = "https://github.com/m4s-ai/snoredex-data/blob/main/"


def anchors(text: str) -> set[str]:
    """GitHub heading slugs: lower case, punctuation dropped, spaces to hyphens."""
    headings = re.findall(r"^#+\s+(.+?)\s*$", re.sub(r"```.*?```", "", text, flags=re.S), re.M)
    return {re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-") for heading in headings}


def targets(name: str, text: str) -> list[str]:
    if name.endswith(".md"):
        return MARKDOWN_LINK.findall(re.sub(r"```.*?```", "", text, flags=re.S))
    return HTML_LINK.findall(text)


def problems(files: dict[str, str]) -> list[str]:
    """Broken relative links in `files` (path -> text); targets resolve against the same dict."""
    found = []
    for name, text in sorted(files.items()):
        for target in targets(name, text):
            base = PurePosixPath("." if name in ROOT_PAGES else PurePosixPath(name).parent)
            if target.startswith(REPO_BLOB):
                base, target = PurePosixPath("."), target[len(REPO_BLOB):]
            elif re.match(r"[a-z]+:|//|\{\{", target):
                continue
            path, _, fragment = target.partition("#")
            path = path.split("?", 1)[0]
            resolved = posixpath.normpath(str(base / path)) if path else name
            if name in PAGES and resolved in BUILT:
                continue
            if resolved not in files:
                found.append(f"{name}: {target} -> missing {resolved}")
            elif fragment and resolved.endswith(".md") and fragment not in anchors(files[resolved]):
                found.append(f"{name}: {target} -> no heading #{fragment}")
    return found


def tracked() -> dict[str, str]:
    names = subprocess.check_output(["git", "-c", "core.quotepath=off", "ls-files", "-co", "--exclude-standard"],
                                    cwd=ROOT, text=True, encoding="utf-8").splitlines()
    return {name: (ROOT / name).read_text(encoding="utf-8", errors="replace")
            if name.endswith((".md", ".html")) else "" for name in names if (ROOT / name).is_file()}


def main() -> int:
    seeded = problems({"a.md": "[x](missing.md) [y](b.md#nowhere) [z](b.md#real-heading)", "b.md": "# Real heading\n"})
    assert seeded == ["a.md: missing.md -> missing missing.md", "a.md: b.md#nowhere -> no heading #nowhere"], seeded
    assert problems({"templates/index.html": f'<a href="{REPO_BLOB}b.md#gone">x</a>', "b.md": "# Real\n"}) == [
        "templates/index.html: b.md#gone -> no heading #gone"]
    assert problems({"nested/template.html": '<a href="../../outside.html">example</a>'}) == [
        "nested/template.html: ../../outside.html -> missing ../outside.html"]
    assert problems({"site/gallery.html": '<a href="index.html?view=grid#collection">grid</a>', "index.html": ""}) == []
    assert problems({"a.md": "[x](missing.html?view=grid)", "index.html": ""}) == [
        "a.md: missing.html?view=grid -> missing missing.html"]
    assert problems({"a.md": "[x](b.md?raw=1#gone)", "b.md": "# Real\n"}) == [
        "a.md: b.md?raw=1#gone -> no heading #gone"]
    files = tracked()
    checked = {name: text for name, text in files.items()
               if (name.endswith(".md") and not name.startswith(EXEMPT)) or name in PAGES}
    broken = [problem for problem in problems(files) if problem.split(":", 1)[0] in checked]
    for problem in broken:
        print(problem)
    print(f"links: {len(checked)} documents checked, {len(broken)} broken")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())

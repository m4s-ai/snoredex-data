#!/usr/bin/env python3
"""Assemble the public Pages artifact from an explicit allowlist (#11).

Copying the repository and excluding a few things is the wrong default: anything added later is
published unless someone remembers to exclude it. This inverts that — nothing is published unless
it is named here, so a new cache directory, a downloaded scan, or a scratch file cannot reach the
public site by omission.

    python scripts/publish.py --out _site            # build the artifact
    python scripts/publish.py --out _site --verify   # assert it holds only allowlisted files, as this checkout makes them
"""

from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import re
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from about_page import render_about_page
from artwork_pages import render_artwork_pages
from build import ASSET_BASE_URL, ROW_FILES, write_outputs
from card_pages import SOCIAL_FILE, render_pages
from collection import read_only
from discovery import SHARE_IMAGE, robots, sitemap
from language_pages import render_language_pages
from name_page import render_name_page
from news import render_news

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PREFIX = "_site"
REPO_BLOB = "https://github.com/m4s-ai/snoredex-data/blob/main/"
GALLERY_DIR = "images/gallery/"
PREVIEW_DIR = "images/previews/"
# The asset register lists every specimen's preview, shown or not; it alone does not publish one.
PREVIEW_REGISTER = "data/images.json"

# Markdown links resolve against the repository, but the artifact is a strict subset of it, so a
# link to something deliberately left out (a script, the handover notes) silently breaks on the
# published site. Rather than publishing more than the allowlist intends, repoint those links at
# the repository itself. Anything present in the artifact keeps its relative link and stays
# browsable offline.
MARKDOWN_LINK = re.compile(r'(\]\()([^)\s]+)(\))')
# Pages lets browsers keep a file for ten minutes. Without a per-content name a browser pairs a
# freshly deployed page with the previous deploy's stylesheet or script (seen after #1309), so each
# site/ asset link carries the first characters of its file's SHA-256.
ASSET_LINK = re.compile(r'((?:href|src)="(?:\.\./)*)(site/[\w.-]+\.(?:css|js))(?:\?v=[0-9a-f]+)?(")')
ASSET_DIGEST = 10

# Exact files. Each is here because the site links to it or a reader needs it.
FILES = [
    "index.html",
    *ROW_FILES,
    "gallery.html",
    "wanted.html",  # the wanted list: published, linked from nowhere (owner, #1455)
    "card.html",
    "404.html",
    "favicon.svg",
    SHARE_IMAGE,
    SOCIAL_FILE,
    "README.md",
    "DATA-GUIDE.md",
    "METHODOLOGY.md",
    "DATABASE.md",
    "LICENSE.md",
    "THIRD_PARTY_NOTICES.md",
    "AI-DECLARATION.md",
    "CONTRIBUTING.md",
    "legacy-cardmarket-baseline.json",
    "snoredex.sqlite",
    "snoredex-tracker-template.sqlite",
    "collector_catalogue.json",
    "collector_catalogue.schema.json",
    "collector_catalogue.fixture.json",
    "publication-decisions.json",
    "data/printings.json",
    "data/sets.json",
    "data/images.json",
    "data/evidence.json",
    "data/claims.json",
    "data/sources.json",
    "data/schemas/vocabularies.schema.json",
    "data/schemas/printings.schema.json",
    "data/schemas/sets.schema.json",
    "data/schemas/images.schema.json",
    "data/schemas/evidence.schema.json",
    "data/schemas/claims.schema.json",
    "data/schemas/sources.schema.json",
    "data/schemas/social.schema.json",
    "data/schemas/owner-adjudications.schema.json",
    "data/owner_adjudications.json",
]

# Created only after the containing commit exists. It is deliberately not a
# committed/regen artifact, but the deploy job may add it to the staged site.
RUNTIME_FILES = {"collector_deployment.json"}

# Whole directories, restricted by extension so a stray file cannot ride along.
# The specimen originals are not in this repository and never on Pages: they live in the photo
# repository m4s-ai/snoredex-photos under the same path. build.py embeds their previews and
# links each original there.
TREES = [
    ("site", {".css", ".js"}),
    # images/ includes the preview and thumbnail derivatives of every specimen photograph.
    ("images", {".jpg", ".jpeg", ".png", ".webp"}),
    ("LICENSES", {".md", ".txt"}),
]

# GitHub Pages rejects a site over 1 GB, and deploy-pages only says so by timing out after ten
# minutes. Fail the verified artifact first, with headroom.
MAX_ARTIFACT_BYTES = 900 * 1024 * 1024

# Googlebot reads the first 2 MB of each uncompressed file (#1749): what the homepage needs stays well below.
MAX_PAGE_FILE_BYTES = 1500 * 1000

# The CardCorpus comparison is a local maintainer tool, not public site content (owner decision,
# 2026-12-01): its page, scripts and snapshot are skipped by the tree walk and forbidden below.
# Exact paths, so an image that merely carries "cardcorpus-" in its name is still published.
UNPUBLISHED_FILES = {
    "comparison.html",
    "site/comparison.css",
    "site/comparison.js",
    "site/cardcorpus-match.js",
    "site/cardcorpus-snorlax.json",
}
UNPUBLISHED = re.compile("^(" + "|".join(map(re.escape, sorted(UNPUBLISHED_FILES))) + ")$")

# Anything matching these must never appear in the artifact, even if a rule above would admit it.
FORBIDDEN = [
    re.compile(r"(^|/)cache(/|$)"),
    re.compile(r"(^|/)zoom(/|$)"),
    re.compile(r"(^|/)__pycache__(/|$)"),
    re.compile(r"(^|/)\.git(/|$)"),
    re.compile(r"(^|/)\.github(/|$)"),
    re.compile(r"_evidence_audit"),
    UNPUBLISHED,
    re.compile(r"\.(ps1|py|pyc|env|key|pem)$"),
]


def forbidden(relative: str) -> str | None:
    for pattern in FORBIDDEN:
        if pattern.search(relative):
            return pattern.pattern
    return None


def collect(pages: dict[str, str]) -> list[str]:
    """Every path the artifact should contain, relative to the repository root."""
    missing = [name for name in FILES if not (ROOT / name).is_file()] + [
        f"{directory}/" for directory, _ in TREES if not (ROOT / directory).is_dir()]
    if missing:  # a silent gap would take a published address down
        raise SystemExit(f"publish: allowlisted files are missing: {', '.join(missing)}")
    wanted = list(FILES)
    for directory, extensions in TREES:
        base = ROOT / directory
        for path in sorted(base.rglob("*")):
            relative = str(path.relative_to(ROOT)).replace("\\", "/")
            if path.is_file() and path.suffix.lower() in extensions and relative not in UNPUBLISHED_FILES:
                wanted.append(relative)
    refuse_links(wanted)
    return filter_previews(filter_gallery_outputs(wanted), pages)


def refuse_links(paths: list[str]) -> None:
    """A symbolic link would publish whatever it points at under an allowlisted name."""
    root = ROOT.resolve()
    linked = [path for path in paths if (ROOT / path).resolve() != root / path]
    if linked:
        raise SystemExit(f"publish: symbolic links are never published: {linked[:5]}")


def filter_previews(paths: list[str], pages: dict[str, str]) -> list[str]:
    """Publish only the previews a published page or the catalogue names.

    Every specimen keeps a preview in the repository, but hundreds are shown nowhere; shipping
    them grew the Pages artifact past 500 MB, where deploys began to stall."""
    texts = list(pages.values()) + [
        (ROOT / path).read_text(encoding="utf-8") for path in paths
        if path.endswith((".html", ".json", ".md")) and path != PREVIEW_REGISTER or path in ROW_FILES]
    named = set(re.findall(re.escape(PREVIEW_DIR) + r"[\w.-]+", "\n".join(texts)))
    return [path for path in paths if not path.startswith(PREVIEW_DIR) or path in named]


def filter_gallery_outputs(paths: list[str]) -> list[str]:
    """Publish only the prepared gallery derivatives data/images.json selects, not every file on disk."""
    selected = json.loads((ROOT / "data" / "images.json").read_text(encoding="utf-8"))["galleryImages"]
    gallery = {image["path"] for record in selected for image in record["images"]}
    return [path for path in paths if not path.startswith(GALLERY_DIR) or path in gallery]


def validate_output(out: Path) -> Path:
    """Restrict destructive rebuilds to a dedicated staging directory.

    The publisher intentionally replaces its output. Without this guard, a typo such as
    ``--out .`` targets the checkout itself, while an absolute path can target unrelated data.
    Requiring a direct child named ``_site*`` keeps the operation explicit and recoverable.
    """
    resolved = out.resolve()
    if resolved.parent != ROOT or not resolved.name.startswith(OUTPUT_PREFIX):
        raise ValueError(
            f"output must be a direct child of {ROOT} named {OUTPUT_PREFIX}*; got {resolved}"
        )
    return resolved


def relink_markdown(text: str, source: str, published: set[str]) -> str:
    """Repoint links that leave the artifact at the repository, leaving internal links alone."""
    base = Path(source).parent

    def replace(match: re.Match[str]) -> str:
        target = match.group(2)
        if target.startswith(("http://", "https://", "#", "mailto:", "data:", "//")):
            return match.group(0)
        path, _, fragment = target.partition("#")
        if not path:
            return match.group(0)
        # Normalize textually: the target need not exist on disk, and `..` must collapse the
        # same way on every platform.
        resolved = posixpath.normpath(posixpath.join(base.as_posix(), path)).lstrip("/")
        if resolved in published:
            return match.group(0)
        return f"{match.group(1)}{REPO_BLOB}{resolved}{'#' + fragment if fragment else ''}{match.group(3)}"

    return MARKDOWN_LINK.sub(replace, text)


def asset_version(out: Path, asset: str) -> str:
    return hashlib.sha256((out / asset).read_bytes()).hexdigest()[:ASSET_DIGEST]


def versioned_asset_links(text: str, out: Path) -> str:
    return ASSET_LINK.sub(lambda m: f"{m.group(1)}{m.group(2)}?v={asset_version(out, m.group(2))}{m.group(3)}", text)


def published_bytes(relative: str, pages: dict[str, str], published: set[str]) -> bytes:
    """What the artifact holds under one path, made from this checkout alone."""
    data = pages[relative].encode("utf-8") if relative in pages else (ROOT / relative).read_bytes()
    if relative.endswith(".md"):
        return relink_markdown(data.decode("utf-8"), relative, published).encode("utf-8")
    if relative.endswith(".html"):
        return versioned_asset_links(data.decode("utf-8"), ROOT).encode("utf-8")
    return data


def rendered_pages() -> dict[str, str]:
    """The files that exist only in the artifact: the static pages, the feed, the sitemap, robots.txt."""
    pages = (render_pages(ROOT) | render_language_pages(ROOT) | render_artwork_pages(ROOT) | render_news(ROOT)
             | render_name_page(ROOT) | render_about_page(ROOT))
    texts = [(ROOT / "index.html").read_text(encoding="utf-8"), *pages.values()]
    return pages | {"sitemap.xml": sitemap(texts), "robots.txt": robots(ASSET_BASE_URL)}


def build(out: Path) -> None:
    out = validate_output(out)
    write_outputs(ROOT)
    pages = rendered_pages()
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    published = set(collect(pages)) | pages.keys()
    for relative in sorted(published):
        target = out / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(published_bytes(relative, pages, published))
    # Pages serves Jekyll by default, which would skip files beginning with an underscore.
    (out / ".nojekyll").write_text("", encoding="utf-8", newline="\n")


def size_problems(size: int) -> list[str]:
    if size <= MAX_ARTIFACT_BYTES:
        return []
    return [f"artifact is {size // 2**20} MiB, over the {MAX_ARTIFACT_BYTES // 2**20} MiB "
            "ceiling below the 1 GB GitHub Pages site limit"]


def page_file_problems(out: Path) -> list[str]:
    """Every page and each file the homepage loads that a crawler would cut off."""
    loaded = {*(path.relative_to(out).as_posix() for path in out.rglob("index.html")),
              *re.findall(r'<(?:script|link)[^>]+(?:src|href)="([^"?:]+\.(?:js|css))', (out / "index.html").read_text(encoding="utf-8"))}
    return [f"{name} is over {MAX_PAGE_FILE_BYTES} bytes: crawlers read only the first 2 MB (raise build.ROW_PARTS for rows)"
            for name in sorted(loaded) if (out / name).is_file() and (out / name).stat().st_size > MAX_PAGE_FILE_BYTES]


def row_image_problems(out: Path) -> list[str]:
    """Every image the table's rows name must be in the artifact; no page links these paths (#1749)."""
    named = {path for name in ROW_FILES if (out / name).is_file()
             for path in re.findall(r'"(images/[^"]+)"', (out / name).read_text(encoding="utf-8"))}
    return [f"the table names a missing image: {path}" for path in sorted(named) if not (out / path).is_file()]


def sqlite_dump(path: Path) -> list[str]:
    """A logical dump: page layouts differ across SQLite builds even when every row is the same."""
    with closing(read_only(path)) as db:
        header = [str(db.execute(f"PRAGMA {name}").fetchone()[0]) for name in ("application_id", "user_version")]
        return header + list(db.iterdump())


def same_file(relative: str, out: Path, pages: dict[str, str], published: set[str]) -> bool:
    if relative.endswith(".sqlite"):
        return sqlite_dump(out / relative) == sqlite_dump(ROOT / relative)
    return (out / relative).read_bytes() == published_bytes(relative, pages, published)


def changed_files(out: Path, pages: dict[str, str], published: set[str]) -> list[str]:
    """Files that differ from what this checkout publishes. The gate installs a browser suite from PyPI
    before it builds the artifact; the deploy's own job installs nothing, so its check is independent."""
    return [f"{relative}: not what this commit publishes" for relative in sorted(published)
            if (out / relative).is_file() and not same_file(relative, out, pages, published)]


def allowlist_problems(out: Path, allowed: set[str]) -> tuple[list[str], list[str]]:
    """The artifact's files, and a problem for each one forbidden or off the allowlist, or allowlisted but absent."""
    present = sorted(path.relative_to(out).as_posix() for path in out.rglob("*") if path.is_file())
    problems = []
    for relative in present:
        reason = forbidden(relative)
        if reason:
            problems.append(f"forbidden pattern {reason}: {relative}")
        elif relative not in allowed:
            problems.append(f"not on the allowlist: {relative}")
    problems += [f"allowlisted but absent from the artifact: {name}"
                 for name in sorted(allowed - set(present)) if name != ".nojekyll"]
    return present, problems


def local_targets(page: Path) -> list[str]:
    """The local link and source targets of one published page, without fragment or query."""
    text = page.read_text(encoding="utf-8", errors="replace")
    targets = re.findall(r'(?:href|src)="([^"]+)"', text)
    if page.suffix == ".md":
        targets += [match.group(2) for match in MARKDOWN_LINK.finditer(text)]
    # "${" marks a client-side template placeholder, resolved only in the browser.
    local = {target.split("#", 1)[0].split("?", 1)[0] for target in targets
             if not target.startswith(("http://", "https://", "//", "mailto:", "data:", "#")) and "${" not in target}
    return sorted(local - {""})


def link_problems(out: Path) -> list[str]:
    """Every local reference in every published page must resolve inside the artifact.

    Checking only index.html let the published Markdown accumulate links to files the allowlist
    deliberately excludes, which read as broken pages to the very reviewers the site invites."""
    problems = []
    for page in sorted(path for path in out.rglob("*") if path.is_file() and path.suffix in (".html", ".md")):
        for target in local_targets(page):
            path = page.parent / target
            runtime = path.is_relative_to(out) and path.relative_to(out).as_posix() in RUNTIME_FILES
            if not path.exists() and not runtime:
                problems.append(f"{page.relative_to(out).as_posix()} references a missing local target: {target}")
    return problems


def verify(out: Path) -> int:
    out = validate_output(out)
    if not out.is_dir():
        print(f"{out} does not exist; run without --verify first", file=sys.stderr)
        return 1
    write_outputs(ROOT)
    pages = rendered_pages()
    published = set(collect(pages)) | pages.keys()
    allowed = published | {".nojekyll"}
    allowed.update(name for name in RUNTIME_FILES if (out / name).is_file())
    present, problems = allowlist_problems(out, allowed)
    problems += link_problems(out) + changed_files(out, pages, published)
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    problems += size_problems(size) + page_file_problems(out) + row_image_problems(out)

    if problems:
        print(f"artifact verification failed ({len(problems)} problems):", file=sys.stderr)
        for problem in problems[:25]:
            print(f"  {problem}", file=sys.stderr)
        return 1

    print(f"artifact verified: {len(present)} files, {size // 1024} KB, allowlist only")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="_site", help="output directory")
    parser.add_argument("--verify", action="store_true", help="verify instead of rebuilding")
    args = parser.parse_args()
    try:
        out = validate_output(ROOT / args.out)  # an absolute --out replaces ROOT
    except ValueError as error:
        print(f"refusing unsafe output path: {error}", file=sys.stderr)
        return 2

    try:
        if args.verify:
            return verify(out)
        build(out)
    except (OSError, ValueError, KeyError, TypeError, sqlite3.DatabaseError) as error:
        print(f"artifact build failed: {error}", file=sys.stderr)
        return 1
    # Count what is on disk, not what the allowlist asked for: build() also writes .nojekyll, so
    # the two lines disagreed by one and read as a discrepancy in an artifact whose whole point is
    # that its contents are known exactly (#68).
    present = [p for p in out.rglob("*") if p.is_file()]
    size = sum(p.stat().st_size for p in present)
    print(f"assembled {len(present)} files into {out.relative_to(ROOT)} ({size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

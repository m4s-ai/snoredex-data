#!/usr/bin/env python3
"""The photo inbox and the error page wear the site's colours (STYLEGUIDE.md, #1776).

Neither can load site/app.css: the inbox is served on its own, 404.html at any depth. So they repeat the
values they use. Every variable they share with the site must agree in light and dark mode, and the inbox's
favicon must be the site's file.

    python tests/test_shared_colours.py
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
INBOX = ROOT / "apps" / "photo_inbox" / "static"
VALUE = re.compile(r"--([\w-]+):\s*(#[0-9a-f]{6})\s*;")
PAIR = re.compile(r"--([\w-]+):\s*light-dark\((#[0-9a-f]{6}),\s*(#[0-9a-f]{6})\)\s*;")
IDENTITY = {"bg", "fg", "accent", "focus", "brand", "brand-ink", "cream"}


def site_colours(css: str) -> dict[str, tuple[str, str]]:
    """Name -> (light, dark) from the first :root block and the first dark-mode block."""
    light, dark = css.split("@media (prefers-color-scheme: dark)", 1)
    light, dark = dict(VALUE.findall(light)), dict(VALUE.findall(dark.split("\n}", 1)[0]))
    return {name: (value, dark.get(name, value)) for name, value in light.items()}


def inbox_colours(css: str) -> dict[str, tuple[str, str]]:
    root = css.split("\n}", 1)[0]
    pairs = {name: (light, dark) for name, light, dark in PAIR.findall(root)}
    return pairs | {name: (value, value) for name, value in VALUE.findall(root)}


def differences(site: dict, page: dict) -> list[str]:
    missing = [f"--{name}: missing" for name in sorted(IDENTITY - page.keys())]
    return missing + [f"--{name}: site {site[name]}, page {page[name]}"
                      for name in sorted(site.keys() & page.keys()) if site[name] != page[name]]


def main() -> None:
    site = site_colours((ROOT / "site" / "app.css").read_text(encoding="utf-8"))
    inbox = inbox_colours((INBOX / "inbox.css").read_text(encoding="utf-8"))
    seeded = differences(site, inbox | {"brand": ("#1f5fbf", "#8ab4f8")})
    assert len(seeded) == 1 and seeded[0].startswith("--brand: "), seeded
    assert differences(site, {}), "a page without the identity colours must fail"
    missing = site_colours((ROOT / "404.html").read_text(encoding="utf-8"))
    found = [f"{name} {line}" for name, page in (("inbox.css", inbox), ("404.html", missing)) for line in differences(site, page)]
    assert not found, "\n".join(found)
    assert (INBOX / "favicon.svg").read_bytes() == (ROOT / "favicon.svg").read_bytes(), "the inbox's favicon differs"
    print(f"shared colours: {len(inbox.keys() & site.keys())} in the inbox and {len(missing)} in 404.html agree with the site")


if __name__ == "__main__":
    main()

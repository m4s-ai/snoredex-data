#!/usr/bin/env python3
"""The photo inbox wears the site's colours and mark (STYLEGUIDE.md, #1776).

The inbox is served on its own and cannot load site/app.css, so it repeats the values it uses. Every
variable both define must agree in light and dark mode, and the favicon must be the site's file.

    python tests/test_inbox_design.py
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
INBOX = ROOT / "apps" / "photo_inbox" / "static"
VALUE = re.compile(r"--([\w-]+):\s*(#[0-9a-f]{6})\s*;")
PAIR = re.compile(r"--([\w-]+):\s*light-dark\((#[0-9a-f]{6}),\s*(#[0-9a-f]{6})\)\s*;")
IDENTITY = {"bg", "fg", "accent", "control-line", "focus", "brand", "brand-ink", "cream"}


def site_colours(css: str) -> dict[str, tuple[str, str]]:
    """Name -> (light, dark) from the first :root block and the first dark-mode block."""
    light, dark = css.split("@media (prefers-color-scheme: dark)", 1)
    light, dark = dict(VALUE.findall(light)), dict(VALUE.findall(dark.split("\n}", 1)[0]))
    return {name: (value, dark.get(name, value)) for name, value in light.items()}


def inbox_colours(css: str) -> dict[str, tuple[str, str]]:
    root = css.split("\n}", 1)[0]
    pairs = {name: (light, dark) for name, light, dark in PAIR.findall(root)}
    return pairs | {name: (value, value) for name, value in VALUE.findall(root)}


def differences(site: dict, inbox: dict) -> list[str]:
    missing = [f"--{name}: missing in the inbox" for name in sorted(IDENTITY - inbox.keys())]
    return missing + [f"--{name}: site {site[name]}, inbox {inbox[name]}"
                      for name in sorted(site.keys() & inbox.keys()) if site[name] != inbox[name]]


def main() -> None:
    site = site_colours((ROOT / "site" / "app.css").read_text(encoding="utf-8"))
    inbox = inbox_colours((INBOX / "inbox.css").read_text(encoding="utf-8"))
    seeded = differences(site, inbox | {"brand": ("#1f5fbf", "#8ab4f8")})
    assert len(seeded) == 1 and seeded[0].startswith("--brand: "), seeded
    assert differences(site, {}), "an inbox without the identity colours must fail"
    found = differences(site, inbox)
    assert not found, "\n".join(found)
    assert (INBOX / "favicon.svg").read_bytes() == (ROOT / "favicon.svg").read_bytes(), "the inbox's favicon differs"
    print(f"inbox design: {len(site.keys() & inbox.keys())} colours agree with the site")


if __name__ == "__main__":
    main()

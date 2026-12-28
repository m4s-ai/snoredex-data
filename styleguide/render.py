#!/usr/bin/env python3
"""Take the pictures made from the site's own styles: the two STYLEGUIDE.md embeds, in light and dark mode,
and share-preview.png, which a shared link shows.

Run after a change to the colours or building blocks in site/app.css. Needs requirements.txt (Playwright).

    python styleguide/render.py
"""
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent


def main() -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for scheme in ("light", "dark"):
            page = browser.new_page(viewport={"width": 640, "height": 900}, device_scale_factor=2, color_scheme=scheme)
            page.goto((HERE / "overview.html").as_uri())
            page.screenshot(path=HERE / f"overview-{scheme}.png", full_page=True)
        page = browser.new_page(viewport={"width": 1200, "height": 630}, color_scheme="light")
        page.goto((HERE / "share-preview.html").as_uri())
        page.screenshot(path=HERE.parent / "share-preview.png")
        browser.close()


if __name__ == "__main__":
    main()

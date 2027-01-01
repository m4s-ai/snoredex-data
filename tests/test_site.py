#!/usr/bin/env python3
"""Browser tests for the public site (#7, #9, #10).

These drive the real page in Chromium rather than asserting on the generator's output, because
the behaviours the epic asks for — filtering, sorting, URL round-trip, year headings, print and
export — only exist at runtime. The embedded table data is checked without a browser by
scripts/check.py and scripts/build.py, which every pull request runs.

Run against a temporary local HTTP server, as for a served checkout:

    python tests/test_site.py                # both halves, side by side
    python tests/test_site.py --part table   # one half, on the outputs already built

Requires the pinned `playwright` dependency and its Chromium build. Missing prerequisites are a
test failure: a release gate that silently skips its browser contract is not a release gate.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from threading import Thread

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "verification")]
import build  # noqa: E402
from derived import dated_editions  # noqa: E402
from page_rows import page_with_rows, read_rows  # noqa: E402

PARTS = ("table", "features")  # two halves that share nothing but the built pages
if "--part" not in sys.argv:
    build.write_outputs(ROOT)  # the pages under test, as this checkout builds them
INDEX = ROOT / "index.html"
CANONICAL_ITEMS = [item for item in json.loads((ROOT / "collector_catalogue.json").read_text(encoding="utf-8"))["items"]
                   if item["active"] and item["itemKind"] == "verified-printing"]
EXPECTED_ROWS = len(CANONICAL_ITEMS)

# Every surface #43 enumerates, measured in both themes: (label, selector, property, mode,
# threshold). "text" measures the property against the element's own composited backdrop;
# "boundary" measures it against the backdrop behind the element, which is what a border or a
# focus ring actually sits on.
#
# Thresholds follow WCAG 2.2 AA: 4.5:1 for text (nothing here is large text — the biggest is the
# 26px masthead heading, asserted at the stricter figure anyway), 3:1 for the boundaries and state
# indicators of user interface components. Decorative separators — panel edges, row rules, chip and
# treatment borders, the masthead and footer lines — are deliberately absent: 1.4.11 covers what
# identifies a component or a state, and raising every divider to 3:1 would draw a heavy grid over a
# long table. A chip is identified by its text and fill, a row by its content.
#
# Floating previews and pinned columns need visible boundaries against the content beneath them.
THEME_SURFACES = [
    ("masthead heading", ".site-bar h1", "color", "text", 4.5),
    ("masthead tagline", ".masthead .tagline", "color", "text", 4.5),
    ("navigation link", ".site-menu a", "color", "text", 4.5),
    ("section heading", "#collection h2", "color", "text", 4.5),
    ("body text", "#collection > p", "color", "text", 4.5),
    ("body link", "#collection > p a", "color", "text", 4.5),
    ("statistic value", ".stat .n", "color", "text", 4.5),
    ("statistic label", ".stat .k", "color", "text", 4.5),
    ("filter label", ".field label", "color", "text", 4.5),
    ("filter input text", "#f-q", "color", "text", 4.5),
    ("filter input border", "#f-q", "borderTopColor", "boundary", 3.0),
    ("filter menu text", ".facet-menu > summary", "color", "text", 4.5),
    ("filter menu edge", ".facet-menu > summary", "borderTopColor", "boundary", 3.0),
    ("disclosure summary", "details.morefilters > summary", "color", "text", 4.5),
    ("active filter chip", ".chip", "color", "text", 4.5),
    ("ghost button text", "button.ghost", "color", "text", 4.5),
    ("ghost button edge", "button.ghost", "borderTopColor", "boundary", 3.0),
    ("result count", "#count", "color", "text", 4.5),
    ("column heading", "#collection-table thead th button.sort", "color", "text", 4.5),
    ("table cell", "#rows tr td:nth-child(3)", "color", "text", 4.5),
    ("clipped cell", "#rows .cell-clip", "color", "text", 4.5),
    ("year separator", "tr.yearsep td", "color", "text", 4.5),
    ("row details button", "#rows .rowmore", "color", "text", 4.5),
    ("row details button edge", "#rows .rowmore", "borderTopColor", "boundary", 3.0),
    ("card preview edge", ".card-preview", "borderTopColor", "boundary", 3.0),
    ("confirmed pill", ".pill.confirmed", "color", "text", 4.5),
    ("not-applicable pill", ".pill.not-applicable", "color", "text", 4.5),
    ("treatment badge", "#rows .treatment", "color", "text", 4.5),
    ("language present", "td.col-language", "color", "text", 4.5),
    ("legend text", ".language-legend", "color", "text", 4.5),
    ("footer link", "footer.sitefoot a", "color", "text", 4.5),
    ("footer text", "footer.sitefoot", "color", "text", 4.5),
]

# Composite transparent backgrounds before measuring contrast.
ABOUT_SURFACES = [  # these stand on the About page only
    ("callout text", ".callout", "color", "text", 4.5),
    ("callout rule", ".callout", "borderLeftColor", "boundary", 3.0),
]
MEASURE_SURFACES = """(surfaces) => {
  const parse = (value) => {
    const parts = (value.match(/[\\d.]+/g) || []).map(Number);
    if (value.startsWith('color(')) {
      return {r: parts[0] * 255, g: parts[1] * 255, b: parts[2] * 255,
              a: parts.length > 3 ? parts[3] : 1};
    }
    return {r: parts[0], g: parts[1], b: parts[2], a: parts.length > 3 ? parts[3] : 1};
  };
  const over = (top, bottom) => ({
    r: top.r * top.a + bottom.r * (1 - top.a),
    g: top.g * top.a + bottom.g * (1 - top.a),
    b: top.b * top.a + bottom.b * (1 - top.a),
    a: 1,
  });
  const rgb = (c) => 'rgb(' + [c.r, c.g, c.b].map((v) => Math.round(v)).join(', ') + ')';
  const backdrop = (element) => {
    let colour = {r: 255, g: 255, b: 255, a: 0};
    const stack = [];
    for (let node = element; node; node = node.parentElement) {
      stack.push(parse(getComputedStyle(node).backgroundColor));
    }
    stack.push(parse(getComputedStyle(document.documentElement).backgroundColor));
    stack.push({r: 255, g: 255, b: 255, a: 1});
    for (let index = stack.length - 1; index >= 0; index -= 1) colour = over(stack[index], colour);
    return rgb(colour);
  };
  return surfaces.map(([label, selector, property, mode]) => {
    const element = document.querySelector(selector);
    if (!element) return {label, missing: true};
    const behind = mode === 'boundary' ? element.parentElement || document.body : element;
    return {label, value: rgb(parse(getComputedStyle(element)[property])), against: backdrop(behind)};
  });
}"""

results: list[tuple[str, bool, str]] = []


# Documentation renders on GitHub; Pages would serve the Markdown as raw text (UI audit D5).
BLOB = "https://github.com/m4s-ai/snoredex-data/blob/main/"


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))


# The owner's language order (#565), kept here as an independent oracle for sets.json displayOrder.
OWNER_LANGUAGES = ["Japanese", "English", "German", "Italian", "French", "Spanish (Europe)",
                   "Spanish (Latin America)", "Portuguese", "Korean", "Chinese (Traditional)",
                   "Chinese (Simplified)", "Thai", "Indonesian", "Russian", "Polish", "Dutch"]
SHOWN_ROWS = """(key) => {
  const rows = new Map(Object.values(self.SNOREDEX_ROWS).flat().map(r => [r.rowId, r]));
  return [...document.querySelectorAll('#rows .rowmore')].map(b => rows.get(b.dataset.rowId))
    .map(r => [r[key], r.order]);
}"""


def in_owner_order(labels) -> bool:
    ranks = [OWNER_LANGUAGES.index(label) for label in labels]
    return ranks == sorted(ranks)


def ties_keep_default_order(shown) -> bool:
    """Rows equal in the sorted column stay in ascending default order."""
    return all(a[1] < b[1] for a, b in zip(shown, shown[1:]) if a[0] == b[0])


def settle(page):
    """Wait until the page has drawn what the last action changed (#1483). The app renders a search on
    the next animation frame and places clipped cells, evidence and previews on the frame after; every
    other change renders synchronously. Two frames therefore cover each, without a fixed delay."""
    page.evaluate("() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))")


def choose(page, field, values):
    """Tick exactly `values` in a checkbox facet and let the page re-render, as a click would."""
    page.evaluate("""([field, values]) => {
      const boxes = [...document.querySelectorAll('#f-' + field + ' input[type="checkbox"]')];
      boxes.forEach((box) => { box.checked = values.includes(box.value); });
      boxes[0].dispatchEvent(new Event('change', {bubbles: true}));
    }""", [field, values])


def facet_values(page, field):
    return page.eval_on_selector_all(f"#f-{field} input[type=checkbox]", "els => els.map(e => e.value)")


def check_default_order(page):
    shown = page.evaluate(SHOWN_ROWS, "setCode")
    orders = [order for _, order in shown]
    check("default view follows the row order", len(orders) == EXPECTED_ROWS and orders == sorted(orders))
    options = facet_values(page, "language")
    check("language filter options follow the owner order", in_owner_order(options), str(options))
    for direction in ("ascending", "descending"):
        page.click('th[data-key="setCode"] button.sort')
        shown = page.evaluate(SHOWN_ROWS, "setCode")
        check(f"set code {direction} keeps the default order among equal values",
              page.get_attribute('th[data-key="setCode"]', "aria-sort") == direction
              and ties_keep_default_order(shown))


def gallery_date(card) -> str:
    return (card["date"] + "-01-01"[len(card["date"]) - 4:])[:10] if card["date"] else "9999-99-99"


def check_card_order():
    """Inside an artwork the date never falls, and one variant's languages follow the owner order."""
    from gallery_workflow import gallery_cards
    cards = gallery_cards(ROOT)
    pairs = list(zip(cards, cards[1:]))
    falling = [b["id"] for a, b in pairs
               if a["artworkNumber"] == b["artworkNumber"] and gallery_date(a) > gallery_date(b)]
    check("artwork dates never fall inside an artwork", not falling, str(falling[:3]))
    variants = {}
    for card in cards:
        signature = tuple(card[key] for key in ("artworkNumber", "date", "setCode", "number", "finish", "edition",
                                                 "foilPattern", "distribution", "cardSize", "kind"))
        signature += tuple(card["markings"])
        variants.setdefault(signature, []).append(card["language"])
    scrambled = [key for key, labels in variants.items() if not in_owner_order(labels)]
    check("artwork languages of one variant follow the owner order", not scrambled, str(scrambled[:3]))
    viv = [n for n, card in enumerate(cards)
           if card["number"] == "131/185" and card["finish"] == "holo" and not card["markings"]]
    languages = [cards[n]["language"] for n in viv]
    check("VIV 131/185 holo languages stay together, English first (#565)",
          languages == ["English", "German", "Italian", "French", "Spanish (Europe)", "Portuguese"]
          and viv == list(range(viv[0], viv[0] + 6)), str(languages))


def check_desktop_sources(page):
    for width in (1280, 2560):
        page.set_viewport_size({"width": width, "height": 900})
        button = page.locator("#rows .rowmore").first
        button.click()
        open_label = button.inner_text()
        open_overflow = page.locator("#collection-table-scroll").evaluate("e => e.scrollWidth - e.clientWidth")
        panel = page.locator("#" + button.get_attribute("aria-controls"))
        check(f"row sources are reachable on desktop at {width}px",
              panel.is_visible() and panel.locator("dt", has_text="Sources").count() == 1
              and panel.locator("a[href]").count() > 0)
        check(f"row sources name their site, not the URL, at {width}px", not panel.locator("a[href]").evaluate_all(
            "links => links.some((link) => /^https?:/.test(link.textContent))"))
        button.click()
        check(f"row disclosure retains its compact label after toggling at {width}px",
              button.inner_text() == open_label == "Info")
        if width == 2560:
            closed_overflow = page.locator("#collection-table-scroll").evaluate("e => e.scrollWidth - e.clientWidth")
            check("desktop source disclosure fits before and after closing",
                  open_overflow <= 1 and closed_overflow <= 1,
                  f"open={open_overflow}, closed={closed_overflow}")
    page.set_viewport_size({"width": 1280, "height": 900})


def contrast_ratio(foreground: str, background: str) -> float:
    """Return the WCAG contrast ratio for computed rgb()/rgba() colors."""
    def luminance(color: str) -> float:
        channels = [int(value) / 255 for value in re.findall(r"\d+", color)[:3]]
        linear = [
            value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
            for value in channels
        ]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    first, second = luminance(foreground), luminance(background)
    return (max(first, second) + 0.05) / (min(first, second) + 0.05)


@contextmanager
def serve_site(directory: Path = ROOT):
    """The repository with the pages publish.py adds, or a built artifact as it is."""
    from publish import rendered_pages
    pages = {} if (directory / "cards").is_dir() else rendered_pages()

    class Handler(SimpleHTTPRequestHandler):
        def do_GET(self):
            name = urlsplit(self.path).path.removeprefix("/preview").lstrip("/")
            body = pages.get(name + "index.html" if name.endswith("/") else name)
            if body is None:
                return super().do_GET()
            data = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def translate_path(self, path):
            # Serve a Pages-style prefix directly, including images and lazy requests.
            if path.startswith("/preview/"):
                path = path.removeprefix("/preview")
            return super().translate_path(path)

        def log_message(self, format, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(directory))) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


def check_collection_navigation(browser, origin):
    page = browser.new_page()
    page.set_default_timeout(5000)
    for view, selector in [("list", ".card-link"), ("grid", ".view-tile"), ("binder", "a.binder-slot")]:
        page.goto(origin + f"/index.html?q=jungle&view={view}&sort=name:d#collection")
        page.locator(selector).first.wait_for()
        source = page.url
        page.locator(selector + '[href*="item-b1542cca-9f6c-5862-be65-b18d4e791919"]').click()
        page.wait_for_selector("#card-content")
        back = page.get_by_role("link", name="Back to collection")
        assert back.get_attribute("href") == source
        sibling = page.locator("#card-siblings a").first
        sibling.click()
        page.wait_for_selector("#card-content")
        assert back.get_attribute("href") == source
        page.reload()
        page.wait_for_selector("#card-content")
        back.click()
        page.locator(selector).first.wait_for()
        assert page.url == source
        assert page.locator('.view-switch [aria-pressed="true"]').inner_text().lower() == view
    check("detail and sibling pages return to the same filtered, sorted collection view", True)
    page.goto(origin + "/index.html?q=jungle&view=matrix")
    page.locator(".matrix-hit").first.click()
    page.locator(".card-link").first.wait_for()
    source = page.url
    page.locator(".card-link").first.click()
    page.get_by_role("link", name="Back to collection").click()
    page.wait_for_selector(".card-link")
    assert page.url == source and "card=" in source and "language=" in source
    check("a matrix drill-down retains its card and language on return", True)
    # Exercise the same URLs under a Pages-style prefix.
    page.goto(origin + "/preview/index.html?q=jungle&view=grid#collection")
    page.locator(".view-tile").first.wait_for()
    source = page.url
    page.locator(".view-tile").first.click()
    page.wait_for_selector("#card-content")
    actual = page.get_by_role("link", name="Back to collection").get_attribute("href")
    assert actual == source, (actual, source)
    page.goto(origin + "/preview/card.html?item=unknown&return=" + origin + "/index.html")
    page.get_by_text("Printing not found.", exact=True).wait_for()
    assert page.get_by_role("link", name="Back to collection").get_attribute("href") == "index.html#collection"
    check("return links stay inside the deployed subdirectory", True)
    item = CANONICAL_ITEMS[0]["itemId"]
    back = page.locator("#back-to-collection")
    saved = origin + "/index.html?q=jungle&view=grid#collection"
    page.goto(origin + "/card.html?" + urlencode({"item": item, "return": saved}))
    page.wait_for_url(f"**/cards/{item}/")
    page.wait_for_function("saved => document.querySelector('#back-to-collection').href === saved", arg=saved)
    check("a link saved in the old card.html form opens the card's page and keeps its way back", True)
    for value in ("", "https://example.com/", "javascript:alert(1)", "//example.com/", "card.html?item=bad",
                  "../outside/index.html", origin + "/index.html/extra", "http://[invalid",
                  origin.replace("://", "://reader:demo@") + "/index.html"):
        page.goto(origin + "/card.html?" + urlencode({"item": item, "return": value}))
        page.wait_for_url(f"**/cards/{item}/")
        page.wait_for_load_state()
        assert back.get_attribute("href") == "../../#collection", value
    page.goto(f"{origin}/cards/{item}/")
    assert back.get_attribute("href") == "../../#collection"
    check("direct card links and invalid return targets fall back to the collection", True)
    # A card opened in a new tab has no session memory; its referrer still names the filtered view.
    page.goto(origin + "/index.html?q=jungle&view=grid#collection")
    page.locator(".view-tile").first.wait_for()
    with page.context.expect_page() as opened:
        page.locator(".view-tile").first.click(modifiers=["ControlOrMeta"])
    tab = opened.value
    tab.wait_for_load_state()
    assert tab.locator("#back-to-collection").get_attribute("href") == page.url, tab.url
    tab.close()
    check("a card opened in a new tab returns to the filtered view", True)
    page.goto(origin + "/gallery.html")
    page.wait_for_url("**/index.html?view=grid#collection")
    page.wait_for_selector(".view-tile")
    assert page.get_by_role("link", name="Artwork gallery", exact=True).count() == 0
    page.close()
    plain = browser.new_page(java_script_enabled=False)
    plain.goto(origin + "/gallery.html")
    assert plain.get_by_role("link", name="Open collection grid").get_attribute("href") == "index.html?view=grid#collection"
    plain.close()
    check("old gallery URLs open the collection grid and retain a link without JavaScript", True)


def shown_facts(page) -> dict:
    return page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('#card-facts dt')]
      .map((term) => [term.textContent, term.nextElementSibling.textContent]))""")


def check_card_pages(browser, origin):
    """#1748: the card's page is whole as served. Everything here is read with JavaScript off."""
    from card_pages import read_social

    shares = read_social(ROOT)
    poke = "item-b26a638d-ed89-538b-ab49-a5c879572f60"
    master = "item-a2f8335e-94ff-54d2-8b10-5bdf55349451"
    posted = next(item_id for item_id, row in shares.items() if row.get("facebookPosts") and row.get("threadsPosts"))
    plain = browser.new_page(java_script_enabled=False, viewport={"width": 393, "height": 852})
    previews = []
    # Share previews and headings name the pattern in words (UI audit phase 4, #1304).
    for item, name in [(poke, "Poké Ball"), (master, "Master Ball")]:
        plain.goto(f"{origin}/cards/{item}/")
        assert name in plain.title() and name in plain.locator("h1").inner_text()
        facts = shown_facts(plain)
        assert {"Set", "Code / number", "Language", "Finish", "Release", "Evidence status"} <= facts.keys()
        assert plain.locator("#card-siblings a").count() > 0
        sources = plain.locator("#card-evidence a")
        assert sources.count() > 0 and not sources.evaluate_all(  # a source link names its site, not its URL
            "(links) => links.some((link) => /^https?:/.test(link.textContent))")
        assert plain.locator("#card-photo").evaluate("img => img.decode().then(() => img.naturalWidth > 0)")
        assert plain.locator("#card-content").evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').length") == 1
        assert plain.evaluate("document.documentElement.scrollWidth === innerWidth")
        image = plain.locator('meta[property="og:image"]').get_attribute("content")
        response = plain.request.get(origin + urlsplit(image).path)
        assert response.ok and response.headers["content-type"].startswith("image/")
        previews.append(image)
    assert previews[0] != previews[1]
    plain.goto(f"{origin}/cards/{posted}/")
    for field, platform in (("instagramPosts", "Instagram"), ("facebookPosts", "Facebook"), ("threadsPosts", "Threads")):
        links = plain.get_by_role("link", name=re.compile(f"^{platform} post "))
        assert links.evaluate_all("(links) => links.map((link) => link.href)") == shares[posted].get(field, [])
        assert links.evaluate_all(  # a post shows its platform glyph, not its label as text
            "(links) => links.every((link) => link.querySelector('svg path[d]') && !link.textContent.trim())")
    plain.close()
    check("a card page shows its facts, image, siblings, posts and sources without JavaScript", True)
    page = browser.new_page()
    assert page.goto(f"{origin}/cards/item-00000000-0000-0000-0000-000000000000/").status == 404
    page.goto(f"{origin}/card.html?item=unknown")
    page.get_by_text("Printing not found.", exact=True).wait_for()
    page.close()
    check("an unknown card address is a real 404 and a malformed old link says so", True)


def check_correction_ways(browser, origin):
    """#1792: a report without a GitHub account: one press copies the card's details, or selects them."""
    path = f"{origin}/cards/item-b26a638d-ed89-538b-ab49-a5c879572f60/#card-correction"
    plain = browser.new_page(java_script_enabled=False)
    plain.goto(path)
    details = plain.locator("#correction-text").text_content()
    assert plain.locator("#correction-text").is_visible() and not plain.locator("[data-copy]").is_visible()
    assert plain.get_by_role("link", name="Report on GitHub").is_visible()
    assert plain.get_by_role("link", name="@SnoreDex on Instagram").is_visible()
    plain.close()
    stub = "Object.defineProperty(navigator, 'clipboard', {value: %s})"
    for clipboard, said in (("{writeText: async (text) => { window.copied = text; }}", "Copied."),
                            ("undefined", "The text is selected.")):
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.add_init_script(stub % clipboard)
        page.goto(path)
        page.get_by_role("button", name="Copy card details").press("Enter")
        page.locator('#card-correction [role="status"]').filter(has_text=said).wait_for()
        copied = page.evaluate("window.copied ?? getSelection().toString()")
        assert copied.strip() == details.strip(), copied
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        page.close()
    page = browser.new_page()
    page.goto(f"{origin}/index.html")
    page.locator("#rows .rowmore").first.click()
    page.locator("#rows .rowdetail").get_by_role("link", name="Report without a GitHub account").click()
    page.wait_for_url("**/cards/*/#card-correction")
    page.goto(f"{origin}/index.html#contribute")
    assert page.get_by_role("button", name="Copy text").is_visible()
    page.close()
    check("a correction can be reported without a GitHub account, by keyboard and without JavaScript", True)


def check_card_labels(browser, origin):
    """The labels under a card's name open the collection filtered to that language, finish or pattern."""
    rows = {row["rowId"]: row for row in read_rows(ROOT)}
    mirror = next(item for item in CANONICAL_ITEMS if item["finish"] == "mirror-holo")["itemId"]
    cosmos = next(item for item in CANONICAL_ITEMS if item["foilPattern"] == "cosmos")["itemId"]
    page = browser.new_page(viewport={"width": 390, "height": 844})
    for item, wanted in [(cosmos, [lambda row: row["languageLabel"] == rows[cosmos]["languageLabel"],
                                   lambda row: row["finishes"] == rows[cosmos]["finishes"],
                                   lambda row: row["patterns"] == ["cosmos"]]),
                         (mirror, [None, lambda row: row["variant"] == "mirror-holo"])]:
        for index, matches in enumerate(wanted):
            page.goto(f"{origin}/cards/{item}/")
            label = page.locator("h1 a.label").nth(index)
            assert label.bounding_box()["height"] >= 44
            if matches is None:
                continue
            name = label.inner_text()
            label.click()
            page.wait_for_url("**/?*#collection")
            page.locator("#rows .card-link").first.wait_for()
            expected = sum(map(matches, rows.values()))
            shown = int(re.search(r"\d+", page.locator("#count").inner_text().replace(",", ""))[0])
            assert shown == expected, (name, shown, expected)
    page.close()
    check("each label on a card page opens the collection filtered to it", True)


# What a browser's translation does to a page: every text outside translate="no" is replaced inside <font> elements,
# also when a script adds it later. "‹…›" stands for the translated words.
TRANSLATE = """() => {
  const translate = (root) => {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    nodes.filter((node) => node.data.trim() && !node.data.startsWith('‹')
        && !node.parentElement?.closest('[translate="no"], script, style')).forEach((node) => {
      const outer = document.createElement('font');
      outer.append(document.createElement('font'));
      outer.firstChild.textContent = '‹' + node.data + '›';
      node.replaceWith(outer);
    });
  };
  translate(document.body);
  new MutationObserver((changes) => changes.forEach((change) => change.addedNodes.forEach((node) => {
    if (node.isConnected) translate(node.nodeType === Node.TEXT_NODE ? node.parentElement : node);
  }))).observe(document.body, {childList: true, subtree: true});
}"""
# Translated text parts that are a name of any printing, or hold a card name.
TRANSLATED_NAMES = """(root) => {
  const rows = Object.values(self.SNOREDEX_ROWS).flat();
  const names = new Set(rows.flatMap((row) => [row.name, row.setName, row.artist, ...row.markings, row.rarity,
    row.edition, ...row.finishDisplay.map((finish) => finish.label), ...row.patterns.map((value) => LABELS.patterns[value]),
    row.setName + ' ' + row.number, (row.printedSetCode || row.setCode) + ' ' + row.number]).filter(Boolean));
  names.delete('Unknown');  // the missing set name; other fields use the word too
  ['none', 'unknown', 'no printed rarity symbol'].forEach((word) => names.delete(word));  // words, not terms
  rows.forEach((row) => names.delete(displayValue(row.errorClass)));  // an error's kind, shown in words
  return [...document.querySelectorAll(root)].flatMap((box) => [...box.querySelectorAll('font > font')])
    .flatMap((font) => font.textContent.replace(/[‹›]/g, '').split(' · ').map((part) => part.trim()))
    .filter((part) => names.has(part) || /snorlax/i.test(part));
}"""


def check_translation(browser, origin):
    """#1797: a browser's translation reaches the words of the collection and none of its names, and the page
    still filters, sorts and switches views afterwards."""
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(origin + "/index.html")
    page.evaluate(TRANSLATE)
    shown = "#rows, #collection-view, #chips, .facet-options, .card-preview, .latest"
    found = {}

    def look(state):
        settle(page)
        found[state] = page.evaluate(TRANSLATED_NAMES, shown)

    page.locator("#rows .rowmore").first.click()
    page.locator("#rows .card-preview-trigger").first.hover()
    look("list")
    marked = page.evaluate("""() => ['.card-preview figcaption', '#rows .rowdetail dd', '#collection-table thead button',
      '.facet-menu summary', '#rows .col-language'].map((s) => document.querySelector(s + ' font') !== null)""")
    check("a translated collection translates its words and leaves the preview's card name",
          marked == [False, True, True, True, True], str(marked))
    choose(page, "finish", ["holo"])
    settle(page)
    wrong = page.evaluate("""() => [...document.querySelectorAll('#collection font > font')].map((font) => font.textContent)
      .filter((text) => /^‹(Finish›|Set›|Set code|[~]?\\d{4}-)/.test(text))""")
    check("words a translation gets wrong stay as they are or read clearly",
          not wrong and page.locator("#chips .chip").inner_text().startswith("Finish"), str(wrong))
    choose(page, "finish", [])
    for view in ("grid", "binder", "matrix", "proxies"):
        page.click(f'button[data-view="{view}"]')
        look(view)
        if view in ("matrix", "proxies"):
            terms = page.evaluate("""() => [...document.querySelectorAll('.matrix-legend font > font, .proxy-choice font > font')]
              .map((font) => font.textContent).filter((text) => /Holo|1st Edition|Unlimited/.test(text))""")
            check(f"the {view} view keeps finish and edition terms inside its sentences", not terms, str(terms[:5]))
    page.click('button[data-view="list"]')
    row = next(row for row in read_rows(ROOT) if row["markings"] and row["artist"])
    for field, value in (("setName", row["setName"]), ("artist", row["artist"]), ("marking", row["markings"][0]),
                         ("setCode", row["setGroup"])):
        choose(page, field, [value])
        look(field)
    check("filters work on a translated page",
          0 < page.locator("#rows .rowmore").count() < EXPECTED_ROWS and page.locator("#chips .chip").count() == 4)
    page.click('#collection-table button.sort[data-key="artist"]')
    settle(page)
    check("sorting works on a translated page",
          page.locator('th[data-key="artist"]').get_attribute("aria-sort") == "ascending" and not errors, str(errors))
    page.goto(origin + "/index.html?" + urlencode({"q": "Snorlax", "card": "|".join(
        (row["setGroup"], row["number"], row["name"], row["edition"].replace("none", "")))}))
    page.evaluate(TRANSLATE)
    look("search and card chips")
    page.close()
    check("a translated collection keeps every card, set and artist name and stamp text", not any(found.values()),
          str({state: names[:5] for state, names in found.items() if names}))


def check_language_pages(browser, origin):
    """#1760: a language's overview works without JavaScript, fits a phone and leads to its cards."""
    page = browser.new_page(java_script_enabled=False, viewport={"width": 320, "height": 844})
    page.goto(f"{origin}/languages/")
    addresses = page.locator("#languages .tiles a").evaluate_all("(links) => links.map((link) => link.href)")
    fits, first_card = [], ""
    for address in addresses:
        page.goto(address)
        fits.append(page.evaluate("document.documentElement.scrollWidth === innerWidth"))
        assert page.locator(".overview-card a[href*='/cards/']").count(), address
    page.goto(addresses[0])
    page.locator(".overview-card li a").first.click()
    assert page.locator("#card-facts").count() == 1
    first_card = page.locator("#card-facts a").first.get_attribute("href")
    page.close()
    check("every language has an overview page that fits a phone and links its cards both ways",
          len(addresses) == len({item["localizationId"] for item in CANONICAL_ITEMS}) and all(fits)
          and first_card == "../../" + urlsplit(addresses[0]).path.lstrip("/"), f"{len(addresses)} pages, {fits.count(False)} too wide")


def check_copy_buttons(browser, origin):
    """#1794: the names page is complete without JavaScript, fits a phone, and copying works by keyboard and is announced."""
    page = browser.new_page(java_script_enabled=False, viewport={"width": 390, "height": 844})
    page.goto(f"{origin}/languages/")
    page.locator('.page-intro a[href="../names/"]').click()
    fits = page.evaluate("document.documentElement.scrollWidth === innerWidth")
    assert page.locator(".names td span").count() and not page.locator(".copy:visible").count()
    page.close()
    context = browser.new_context(viewport={"width": 390, "height": 844}, permissions=["clipboard-read", "clipboard-write"])
    page, copied = context.new_page(), []
    item = next(item["itemId"] for item in CANONICAL_ITEMS if item["localCardName"] == "Relaxo" and item["collectorNumber"])
    for address in ("names/", f"cards/{item}/"):
        page.goto(f"{origin}/{address}")
        button = page.locator(".copy").first
        assert button.bounding_box()["height"] >= 44
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        button.press("Enter")
        page.locator("[role=status]", has_text="Copied: ").wait_for(state="attached")
        assert button.inner_text() == "Copied"
        copied.append(page.evaluate("navigator.clipboard.readText()") == button.get_attribute("data-copy-text"))
    context.close()
    check("names and search terms copy by keyboard and say so, and the names page works without JavaScript",
          fits and all(copied), str(copied))


def check_menu(browser, origin):
    """Every kind of page has the same menu in the same place, says where the reader is and shows every entry on a
    phone. Links saved to the sections that once stood below the table still find them."""
    item = CANONICAL_ITEMS[0]["itemId"]
    places = {"index.html": ("Collection", "page"), "artworks/": ("Artworks", "page"), "languages/": ("Languages", "page"),
              "new/": ("What's new", "page"), "about/": ("About", "page"), "languages/japanese/": ("Languages", "true"),
              "names/": ("Languages", "true"), f"cards/{item}/": ("Collection", "true"), "card.html": ("Collection", "true")}
    page = browser.new_page()
    for width in (1280, 390, 320):
        page.set_viewport_size({"width": width, "height": 844})
        seen = {}
        for path in places:
            page.goto(f"{origin}/{path}")
            seen[path] = page.evaluate("""() => {
              const links = [...document.querySelectorAll('.site-menu a')], boxes = links.map((link) => link.getBoundingClientRect());
              const here = links.filter((link) => link.hasAttribute('aria-current'));
              return {names: links.map((link) => link.textContent), here: here.map((link) => [link.textContent, link.getAttribute('aria-current')]),
                      top: Math.round(boxes[0].top), lefts: boxes.map((box) => Math.round(box.left)), inside: boxes.every((box) => box.left >= 0 && box.right <= innerWidth && box.height >= 44)};
            }""")
        first = seen["index.html"]
        check(f"every page has the same menu, all of it in view and marked with the reader's place, at {width}px",
              all(found["names"] == ["Collection", "Artworks", "Languages", "What's new", "About"] and found["inside"]
                  and found["top"] == first["top"] and found["lefts"] == first["lefts"] and found["here"] == [list(places[path])] for path, found in seen.items()), str(seen))
    page.goto(f"{origin}/languages/")
    page.keyboard.press("Tab")
    page.keyboard.press("Tab")
    ring = page.evaluate("""() => { const style = getComputedStyle(document.activeElement);
      return [style.outlineColor, getComputedStyle(document.querySelector('.page-intro')).backgroundColor, style.outlineOffset]; }""")
    check("the keyboard focus in the menu stands out and is not cut off on every page (WCAG 2.2 non-text contrast 3:1)",
          contrast_ratio(ring[0], ring[1]) >= 3 and ring[2] == "-2px", str(ring))
    for anchor, target in (("languages", "languages/"), ("about", "about/#about"), ("license", "about/#license")):
        page.goto(f"{origin}/index.html#{anchor}")
        page.wait_for_url(f"{origin}/{target}")
    check("links saved to the former sections of the collection page open their new pages", True)
    page.goto(f"{origin}/index.html?q=jungle#collection")
    page.locator("#rows a[href^='cards/']").first.click()
    page.locator("#card-facts").wait_for()
    page.wait_for_function("() => document.querySelector('#menu-collection').href.includes('q=jungle')")
    check("the menu's Collection leads back to the filtered view", True)
    page.close()


def check_artwork_pages(browser, origin):
    """#1795: the artworks open from the menu without JavaScript, fit a phone and lead to their cards and back."""
    page = browser.new_page(java_script_enabled=False, viewport={"width": 390, "height": 844})
    page.goto(f"{origin}/index.html")
    page.locator(".site-menu a[href='artworks/']").click()
    fits = [page.evaluate("document.documentElement.scrollWidth === innerWidth")]
    columns = page.locator(".tiles").first.evaluate("(list) => getComputedStyle(list).gridTemplateColumns.split(' ').length")
    addresses = page.locator(".tiles a[href*='/artworks/']").evaluate_all("(links) => links.map((link) => link.href)")
    page.locator(".tiles a[href*='/artworks/']").first.click()
    page.set_viewport_size({"width": 320, "height": 844})
    fits.append(page.evaluate("document.documentElement.scrollWidth === innerWidth"))
    page.locator("#printings .tiles a").first.click()
    assert page.locator("#card-photo").count() == 1 and "/cards/" in page.url
    page.locator("#card-artwork .artwork-link a").click()
    returned = page.url
    page.close()
    check("the artworks open from the menu, stand side by side on a phone and link their cards both ways",
          all(fits) and columns >= 2 and returned == addresses[0], f"{fits}, {columns} columns, {returned}")


def check_news_page(browser, origin):
    """#1790: what's new works without JavaScript, fits a phone, unfolds a long day and leads to its cards."""
    page = browser.new_page(java_script_enabled=False, viewport={"width": 390, "height": 844})
    page.goto(f"{origin}/index.html")
    page.locator(".site-menu a[href='new/']").click()
    fits = page.evaluate("document.documentElement.scrollWidth === innerWidth")
    folded = page.locator(".more-tiles").first
    if folded.count():
        folded.locator("summary").click()
        assert folded.locator(".tiles a").first.is_visible()
        fits = fits and page.evaluate("document.documentElement.scrollWidth === innerWidth")
    address = page.url
    if page.locator(".news-day .tiles a").count():
        page.locator(".news-day .tiles a").first.click()
        assert page.locator("#card-facts").count() == 1
    page.close()
    check("what's new opens from the menu, fits a phone and links its cards", address == f"{origin}/new/" and fits, address)


def check_card_image_loading(browser, origin):
    """#1756: a phone loads a small rendition, and the facts keep their place while the picture arrives."""
    gallery = json.loads((ROOT / "data/images.json").read_text(encoding="utf-8"))["galleryImages"]
    active = {item["itemId"] for item in CANONICAL_ITEMS}
    row = next(row for row in gallery if row["itemId"] in active and len(row["images"]) == 3)
    page = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
    page.add_init_script("""window.shift = 0; new PerformanceObserver((list) => list.getEntries()
      .forEach((entry) => { window.shift += entry.value; })).observe({type: 'layout-shift', buffered: true});""")
    page.route("**/images/gallery/*", lambda route: (page.wait_for_timeout(300), route.continue_()))
    page.goto(f"{origin}/cards/{row['itemId']}/")
    loaded = page.locator("#card-photo").evaluate("img => img.decode().then(() => new URL(img.currentSrc).pathname.slice(1))")
    page.wait_for_timeout(100)
    shift = page.evaluate("window.shift")
    page.close()
    check("a phone loads a smaller card image and nothing jumps when it arrives",
          loaded in {size["path"] for size in row["images"][:2]} and shift < 0.1, f"{loaded}, shift {shift}")


def check_tile_badges(browser, origin):
    """A badge keeps its place on the picture however many lines the captions in its row take."""
    page = browser.new_page(viewport={"width": 1400, "height": 900})
    page.goto(origin + "/index.html?view=grid&q=call+of+legends")
    page.locator(".view-badge").first.wait_for()
    measured = page.evaluate("""() => {
      const tiles = [...document.querySelectorAll('.view-tile')].filter((tile) => tile.querySelector('.view-badge'));
      return {captions: new Set(tiles.map((t) => t.querySelector('.view-caption').offsetHeight)).size,
        gaps: [...new Set(tiles.map((t) => Math.round(t.querySelector('.view-picture > :first-child').getBoundingClientRect().bottom
          - t.querySelector('.view-badge').getBoundingClientRect().bottom)))]};
    }""")
    page.close()
    check("picture badges sit at one height, whatever the caption's length",
          measured["captions"] > 1 and measured["gaps"] == [6], str(measured))


def check_image_load_failures(browser, origin):
    """A page left open across a site update names removed pictures: it says so and offers a reload."""
    page = browser.new_page(viewport={"width": 1400, "height": 900})
    pictures = re.compile(r"/images/")
    page.route(pictures, lambda route: route.fulfill(status=404))
    page.goto(origin + "/index.html?view=grid&q=jungle")
    page.locator(".view-tile [data-load-error]").first.wait_for()
    tile = page.locator(".view-tile:has([data-load-error])").first
    words = tile.locator(".view-placeholder").inner_text()
    left_over = tile.locator("img, .view-badge, .image-stamp").count()
    page.goto(origin + "/index.html?view=binder&q=jungle")
    page.locator(".binder-slot [data-load-error]").first.wait_for()
    page.goto(origin + "/index.html?q=jungle")
    reload_button = page.locator("#rows .image-reload").first
    reload_button.wait_for()
    page.unroute(pictures)
    with page.expect_navigation():
        reload_button.click()
    page.locator("#rows .card-preview-trigger img").first.wait_for()
    recovered, address = page.locator("#rows .image-reload").count() == 0, page.url
    page.close()
    check("a picture that does not load asks for a reload in every view, and the reload keeps the filters",
          "Reload the page" in words and not left_over and recovered and "q=jungle" in address, f"{words!r}, {left_over}, {address}")


def proxy_image_cases():
    images = json.loads((ROOT / "data/images.json").read_text(encoding="utf-8"))
    gallery = {row["itemId"]: row for row in images["galleryImages"]}
    assets = {row["assetId"]: row for row in images["assets"]}
    cases = {}
    for item in CANONICAL_ITEMS:
        if item["cardSize"] != "standard":
            continue
        prepared = gallery.get(item["itemId"], {})
        asset = assets.get(item["imageAssetId"], {})
        if prepared.get("scope") == "exact-printing":
            cases.setdefault("gallery", (item["itemId"], prepared["images"][-1]["path"]))
        elif prepared.get("scope") == "representative":
            if asset.get("imageScope") == "exact-printing" and asset.get("preview"):
                cases.setdefault("preview", (item["itemId"], asset["preview"]))
            elif prepared.get("mediaKind") == "render" and prepared["source"] == asset.get("path"):
                key = "stamped" if prepared.get("stamp") else "render"
                cases.setdefault(key, (item["itemId"], prepared["images"][-1]["path"]))
            else:
                cases.setdefault("placeholder", (item["itemId"], None))
    return cases


def imageless_edition_item():
    """A printing with a printed edition and no picture of its own, chosen from the data: photographs keep
    arriving, so a fixed example would stop being one. None once every such printing has its picture."""
    images = json.loads((ROOT / "data/images.json").read_text(encoding="utf-8"))
    pictured = {row["itemId"] for row in images["galleryImages"]}
    exact = {row["assetId"] for row in images["assets"] if row.get("imageScope") == "exact-printing"}
    return next((item for item in CANONICAL_ITEMS if item["edition"] and item["itemId"] not in pictured
                 and item["imageAssetId"] not in exact), None)


def check_imageless_edition(page):
    item = imageless_edition_item()
    if item is None:
        return
    page.check(f'.proxy-choice input[value="{item["itemId"]}"]')
    page.click("#proxy-print")
    page.wait_for_function("document.body.classList.contains('proxy-printing')")
    label = page.locator(".proxy-card")
    check("a printed card without its own image still names its edition",
          "NO OWN IMAGE" in label.text_content() and item["edition"] in label.locator(".proxy-info").text_content(),
          item["itemId"])
    page.evaluate("window.dispatchEvent(new Event('afterprint'))")
    page.click("#proxy-clear")


def proxy_card_geometry(card):
    return card.evaluate("""(card) => {
      const rect = card.getBoundingClientRect();
      const sheet = card.parentElement.getBoundingClientRect();
      return [rect.width, rect.height, rect.left - sheet.left, rect.top - sheet.top].map(v => v * 25.4 / 96);
    }""")


# Jumbo sheet sizes in mm by print format: the German SM05 and PRE 076 cards measured for #1369, the
# Fan Club postcards scaled from a collector's scans (#1508) and the provisional size of the families
# still unmeasured.
JUMBO_SIZES = {"jumbo-sm05": (144, 201, "measured"), "jumbo-pre076": (134, 188, "measured"),
               "jumbo-postcard": (97, 147, "measured"), "jumbo": (134, 188, "provisional")}
JUMBO_SAMPLES = ["item-3d044199-4ab7-5152-b440-a816c2c8d6a1",  # SM05, German
                 "item-103c5d1c-2b05-51c3-92e6-848d45f96b86",  # PRE 076/131, German
                 "item-41edc6c4-9b45-4f6d-8485-03745603738c",  # Tropical Present 1999 postcard
                 "item-ee36f0fc-4af7-46d5-98ba-82d8182e5b1a"]  # SSH 141/202, English, unmeasured


def check_proxy_pdf(page, paper):
    page.select_option("#proxy-paper", paper)
    page.click("#proxy-print")
    page.wait_for_function("document.body.classList.contains('proxy-printing')")
    title = page.title()
    check(f"proxy {paper} print proposes a dated file name",
          re.fullmatch(rf"Snoredex proxies {'A4' if paper == 'a4' else 'letter'} \d{{4}}-\d{{2}}-\d{{2}}", title), title)
    page.emulate_media(media="print")
    geometry = proxy_card_geometry(page.locator('[data-format="standard"] .proxy-card').first)
    if paper == "a4":
        wanted = (63, 88, 7.5, 13.5)
        sheet, size = (210, 297), (595.28, 841.89)
    else:
        wanted = (63, 88, 10.45, 6.35)
        sheet, size = (215.9, 279.4), (612, 792)
    check(f"proxy {paper} print geometry in mm",
          all(abs(a - b) < 0.02 for a, b in zip(geometry, wanted)), str(geometry))
    for fmt, (width, height, kind) in JUMBO_SIZES.items():
        jumbo = proxy_card_geometry(page.locator(f'[data-format="{fmt}"] .proxy-card').first)
        jumbo_wanted = (width, height, (sheet[0] - width) / 2, (sheet[1] - height) / 2)
        check(f"proxy {paper} {fmt} geometry in mm ({kind})",
              all(abs(a - b) < 0.02 for a, b in zip(jumbo, jumbo_wanted)), str(jumbo))
    notes = [f"Jumbo · {w} × {h} mm ({kind})" for w, h, kind in JUMBO_SIZES.values()]
    check(f"proxy {paper} jumbo sheets name their size",
          page.locator(".proxy-size-note").all_text_contents() == notes,
          str(page.locator(".proxy-size-note").all_text_contents()))
    sheets = page.locator(".proxy-sheet").evaluate_all(
        """sheets => sheets.map(sheet => [sheet.dataset.format, sheet.querySelectorAll('.proxy-card').length])""")
    check(f"proxy {paper} has a separate series per jumbo size with one card per sheet",
          sheets == [["standard", 9], ["standard", 1]] + [[fmt, 1] for fmt in JUMBO_SIZES], str(sheets))
    calibration = page.locator(".proxy-marks g line").first.evaluate(
        """line => line.getBoundingClientRect().width + line.getBoundingClientRect().height""")
    check(f"proxy {paper} calibration measures 50 mm", abs(calibration * 25.4 / 96 - 50) < 0.02)
    pdf = page.pdf(prefer_css_page_size=True, print_background=False)
    pages = len(re.findall(rb"/Type /Page\b", pdf))
    boxes = re.findall(rb"/MediaBox\s*\[0 0 ([\d.]+) ([\d.]+)\]", pdf)
    check(f"proxy {paper} PDF format and page count",
          pages == len(boxes) == 2 + len(JUMBO_SIZES) and all(abs(float(w) - size[0]) < 1 and abs(float(h) - size[1]) < 1
                                              for w, h in boxes), f"{pages} pages, {boxes}")
    page.evaluate("window.dispatchEvent(new Event('afterprint'))")
    page.emulate_media(media="screen")
    check(f"proxy {paper} print restores the page title", not page.title().startswith("Snoredex proxies"), page.title())


def check_proxies(browser, origin):
    page = browser.new_page()
    url = origin + "/index.html"
    page.goto(url + "?view=proxies&paper=a3")
    check("invalid proxy paper URL returns to the list", "paper" not in page.url)
    page.goto(origin + "/preview/index.html?view=proxies&paper=letter")
    check("proxy link loads Letter with no selection",
          page.input_value("#proxy-paper") == "letter" and page.is_disabled("#proxy-print"))
    page.click("#proxy-select-all")
    summary = page.inner_text(".proxy-summary")
    notes = ("Jumbo · 144 × 201 mm, measured on a German card", "Jumbo · 134 × 188 mm, measured on a German card",
             "Jumbo · 97 × 147 mm, measured on a collector's scan", "Jumbo · provisional 134 × 188 mm")
    noted = [page.get_by_text(note, exact=False).count() for note in notes]
    check("proxy select all includes jumbo and labels measured and provisional sizes",
          page.locator(".proxy-choice :checked").count() == EXPECTED_ROWS
          and all(f"{label} sheets" in summary for label in ("jumbo SM05", "jumbo PRE 076", "Fan Club postcard", "jumbo"))
          and page.is_enabled("#proxy-print")
          and all(noted) and sum(noted) == sum(item["cardSize"] == "jumbo" for item in CANONICAL_ITEMS), f"{noted} {summary}")
    page.click("#proxy-clear")
    cases = proxy_image_cases()
    for item_id, _ in cases.values():
        page.check(f'.proxy-choice input[value="{item_id}"]')
    page.fill("#f-q", "unmatchable-proxy-search")
    page.wait_for_selector(".proxy-choices .empty")
    check("proxy filters remove hidden selections from print", page.is_disabled("#proxy-print"))
    page.fill("#f-q", "")
    page.wait_for_selector(".proxy-choice")
    check("clearing a filter restores checked proxy choices", page.locator(".proxy-choice :checked").count() == len(cases))
    page.evaluate("window.print = () => {}")
    page.click("#proxy-print")
    page.wait_for_function("document.body.classList.contains('proxy-printing')")
    by_id = {card["id"]: card for card in page.locator(".proxy-card").evaluate_all("""cards => cards.map(card => ({
      id: card.dataset.printing, image: card.querySelector('img')?.getAttribute('src') ?? null,
      placeholder: !card.querySelector('.proxy-placeholder').hidden, text: card.textContent,
    }))""")}
    check("proxy image scope uses canonical exact gallery, own preview and a marked fallback",
          len(by_id) == len(cases) and "gallery" in cases
          and all(by_id[item_id]["image"] == path for item_id, path in cases.values())
          and all(by_id[cases[kind][0]]["placeholder"] == (kind == "placeholder") for kind in cases)
          and ("preview" not in cases or "LOW RES" in by_id[cases["preview"][0]]["text"]), str(cases))
    if "stamped" in cases:  # like the other kinds, gone once every printing shows its own photo
        stamp = next(row["stamp"] for row in json.loads((ROOT / "data/images.json").read_text(encoding="utf-8"))
                     ["galleryImages"] if row["itemId"] == cases["stamped"][0])
        check("a stamped render prints its stamp in the info box", stamp in by_id[cases["stamped"][0]]["text"])
    page.evaluate("window.dispatchEvent(new Event('afterprint'))")
    page.click("#proxy-clear")
    check_imageless_edition(page)
    promo_id = "item-b6fdf806-2265-5097-b3c1-2614e7bf805a"  # PRE 076, German, stamped render beside its set logo
    page.check(f'.proxy-choice input[value="{promo_id}"]')
    page.click("#proxy-print")
    page.wait_for_function("document.body.classList.contains('proxy-printing')")
    note = page.locator(".proxy-card .proxy-info small").text_content()
    check("a render stamp already named by a marking prints once", note.strip() == "Prismatic Evolutions", note)
    page.evaluate("window.dispatchEvent(new Event('afterprint'))")
    page.close()


def check_proxy_output(browser, origin):
    page = browser.new_page()
    page.goto(origin + "/index.html?view=proxies")
    page.evaluate("window.print = () => {}")
    for choice in page.locator(".proxy-choice").filter(has_not_text="Jumbo · ").locator("input").all()[:10]:
        choice.check()
    for item_id in JUMBO_SAMPLES:
        page.check(f'.proxy-choice input[value="{item_id}"]')
    check_proxy_pdf(page, "a4")
    check_proxy_pdf(page, "letter")
    page.click('button[data-view="list"]')
    page.emulate_media(media="print")
    check("leaving proxies restores normal print styling",
          page.is_visible("#collection-table-frame") and not page.locator("#proxy-page").text_content())
    page.close()


def check_proxy_recovery(browser, origin):
    page = browser.new_page()
    item_id, path = proxy_image_cases()["gallery"]
    page.route("**/" + path, lambda route: route.abort())
    page.goto(origin + "/index.html?view=proxies")
    page.check(f'.proxy-choice input[value="{item_id}"]')
    page.evaluate("window.print = () => {}")
    page.click("#proxy-print")
    page.wait_for_function("document.body.classList.contains('proxy-printing')")
    check("a broken proxy image is replaced before the print dialog",
          page.locator(".proxy-placeholder[data-load-error]:not([hidden])").count() == 1
          and "could not load" in page.inner_text(".proxy-message"))
    page.evaluate("window.dispatchEvent(new Event('afterprint'))")
    page.route("**/images/**", lambda route: route.fulfill(
        body=b'<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>', content_type="image/svg+xml"))
    page.click("#proxy-select-all")
    page.click("#proxy-print")
    page.wait_for_function("document.body.classList.contains('proxy-printing')", timeout=60_000)
    standard = sum(item["cardSize"] == "standard" for item in CANONICAL_ITEMS)
    jumbo = sum(item["cardSize"] == "jumbo" for item in CANONICAL_ITEMS)
    check("a full catalogue selection builds every standard and jumbo sheet",
          page.locator(".proxy-card").count() == EXPECTED_ROWS
          and page.locator('[data-format="standard"]').count() == (standard + 8) // 9
          and page.locator('.proxy-sheet:not([data-format="standard"])').count() == jumbo
          and page.locator(".proxy-placeholder[data-load-error]:not([hidden])").count() == 0)
    page.emulate_media(media="print")
    # Every proxy prints its info box, whatever the card's image, size or text (owner, 2026-12-11).
    missing = page.locator(".proxy-card").evaluate_all("""cards => cards.filter(card => {
      const box = card.querySelector('.proxy-info');
      if (!box || getComputedStyle(box).display === 'none' || getComputedStyle(box).visibility !== 'visible') return true;
      const outer = card.getBoundingClientRect(), inner = box.getBoundingClientRect();
      return inner.height < 5 || inner.top < outer.top || inner.bottom > outer.bottom
        || inner.left < outer.left || inner.right > outer.right;
    }).map(card => card.dataset.printing)""")
    check("every proxy across the catalogue prints its info box inside the card", not missing, str(missing))
    overflow = page.locator(".proxy-info").evaluate_all("""boxes => boxes.filter(box => {
      const edge = box.getBoundingClientRect().bottom + 1;
      return [...box.children].slice(1, 3).some(block => block.getBoundingClientRect().bottom > edge);
    }).map(box => box.closest('.proxy-card').dataset.printing)""")
    check("required proxy text fits the info box across the catalogue", not overflow, str(overflow))
    page.evaluate("window.dispatchEvent(new Event('afterprint'))")
    page.close()


def check_release_dates(browser, origin):
    raw = json.loads((ROOT / "data/printings.json").read_text(encoding="utf-8"))["printings"]
    editions = {row["setEditionId"]: row for row in
                dated_editions(json.loads((ROOT / "data/sets.json").read_text(encoding="utf-8")))}
    items = {row["itemId"]: row for row in CANONICAL_ITEMS}
    index = INDEX.read_text(encoding="utf-8")
    rows = {row["rowId"]: row for row in read_rows(ROOT)}
    cases = {}
    for item in raw:
        if item["itemId"] not in items:
            continue
        edition = editions[item["setEditionId"]]
        dated_by = item if "releaseDate" in item else edition
        state = "inherited" if "releaseDate" not in item else "overridden" if item["releaseDate"] else "unknown"
        if not edition["releaseDate"] or (state != "unknown" and
            (dated_by["releaseDatePrecision"] != "day" or dated_by["releaseApproximate"])):
            continue
        cases.setdefault(state, (item["itemId"], dated_by["releaseDate"]))
    assert {"inherited", "overridden"} <= cases.keys()
    # Keep the explicit-null regression even if the live data no longer has such a row.
    from build import date_view
    from card_pages import render_pages
    from check import load

    item_id = cases["inherited"][0]
    cases["unknown"] = (item_id, None)
    unknown_item = dict(items[item_id], releaseDate=None, releaseDatePrecision=None, releaseApproximate=False)
    date_sort, date_display, date_status = date_view(unknown_item)
    page = browser.new_page()
    for state, (item_id, iso) in cases.items():
        expected = iso or "Undated"
        value = date.fromisoformat(iso) if iso else None
        shown = f"{value.day} {value:%b %Y}" if value else expected
        row = rows[item_id]
        if state == "unknown":
            row = dict(row, dateSort=date_sort, dateDisplay=date_display, dateStatus=date_status)
            altered = [dict(entry, releaseDate=None, releaseDatePrecision=None, releaseApproximate=False)
                       if entry["itemId"] == item_id else entry for entry in raw]
            body = render_pages(ROOT, dict(load(), printings={"printings": altered}))[f"cards/{item_id}/index.html"]
            page.route(f"**/cards/{item_id}/", lambda route: route.fulfill(content_type="text/html", body=body))
        single = page_with_rows(index, [row])
        page.route("**/index.html?view=*", lambda route: route.fulfill(content_type="text/html", body=single))
        for view, selector in (("list", "#rows .col-release"), ("grid", ".view-group-head > span"),
                               ("matrix", ".matrix tbody th small")):
            page.goto(f"{origin}/index.html?view={view}")
            # The views fill their headers after load; reading at once raced the grid's ('unknown', 'grid', '').
            page.wait_for_function("s => document.querySelector(s)?.innerText.trim()", arg=selector)
            text = page.locator(selector).first.inner_text()
            assert expected in text and "9999" not in text, (state, view, text)
        page.unroute("**/index.html?view=*")
        page.goto(f"{origin}/cards/{item_id}/")
        term = page.locator("#card-facts dt", has_text=re.compile("^Release$"))
        assert term.locator("xpath=following-sibling::dd[1]").inner_text() == shown, state
    page.close()


def check_table_breakpoint(page):
    measure = """() => {
      const row = document.querySelector('#rows tr:not(.yearsep)');
      const scroll = document.querySelector('#collection-table-scroll');
      const original = scroll.scrollLeft;
      const overflow = scroll.scrollWidth - scroll.clientWidth;
      scroll.scrollLeft = overflow;
      const reachable = scroll.scrollLeft;
      scroll.scrollLeft = original;
      return {row: getComputedStyle(row).display,
        sort: getComputedStyle(document.querySelector('#collection-mobile-sort')).display,
        body: document.documentElement.scrollWidth - innerWidth, overflow, reachable, tab: scroll.tabIndex};
    }"""
    for font in ("site stack", "sans-serif", "monospace"):
        override = None if font == "site stack" else page.add_style_tag(
            content=f"body, button, input, select {{font-family: SnoredexMissingFont, {font} !important}}")
        for width in (479, 480, 481, 482, 500):
            page.set_viewport_size({"width": width, "height": 800})
            edge = page.evaluate(measure)
            table = width > 480
            layout = edge["row"] == ("table-row" if table else "grid") and (edge["sort"] == "none") == table
            scroll = edge["overflow"] <= 1 or (table and edge["reachable"] == edge["overflow"] and edge["tab"] >= 0)
            check(f"table breakpoint at {width}px with {font}", layout and edge["body"] <= 1 and scroll, str(edge))
        if override:
            override.evaluate("node => node.remove()")


def check_localized_search(browser, origin):
    page = browser.new_page(viewport={"width": 393, "height": 852})
    cases = (
        ("Relaxo 33/95", "CL", "German", "Relaxo", "33/95"),
        ("カビゴン", "sv2a", "Japanese", "カビゴン", None),
        ("Snorlax", "CL", "English", None, None),
    )
    for query, set_code, language, local_name, number in cases:
        for view, selector in (("list", "#rows .rowmore"), ("grid", ".view-tile"),
                               ("matrix", ".matrix .matrix-hit")):
            url = urlencode({"q": query, "view": view, "setCode": set_code, "language": language})
            page.goto(f"{origin}/index.html?{url}")
            assert page.locator(selector).count(), (query, view)
            rows = page.evaluate("""(selector) => {
              const data = new Map(Object.values(self.SNOREDEX_ROWS).flat()
                .map(row => [row.rowId, row]));
              return [...document.querySelectorAll(selector)].map(result => {
                const id = result.dataset.rowId || result.dataset.row || new URL(result.href).pathname.split('/').at(-2);
                return data.get(id);
              });
            }""", selector)
            assert rows and all(row["languageLabel"] == language and row["setGroup"] == set_code
                                and (not number or row["number"] == number) for row in rows), (query, view)
            if local_name:
                assert all(local_name.lower() in row["search"] for row in rows), (query, view)
    page.close()


CAMEO_VIEWS = (("list", "#rows [data-row-id]"), ("grid", ".view-tile"), ("binder", ".binder-slot[href]"),
               ("matrix", ".matrix-hit"), ("proxies", ".proxy-choice input"))


def shown_ids(page, selector):
    return page.evaluate("""(selector) => [...document.querySelectorAll(selector)].map((el) =>
      el.dataset.rowId || el.dataset.row || el.value || new URL(el.href).pathname.split('/').at(-2))""", selector)


def check_set_number_search(browser, origin):
    page = browser.new_page(viewport={"width": 1440, "height": 900}, accept_downloads=True)
    base = f"{origin}/index.html"
    page.goto(base)
    rows = page.evaluate("() => Object.values(self.SNOREDEX_ROWS).flat()")
    fixture = [row for row in rows if row["setGroup"] == "PGO" and row["number"] == "055/078"]
    expected = {row["rowId"] for row in fixture}
    assert fixture
    for query in ("PGO 055", "PGO 055/078", "055/078 PGO", "  pGo    055  ", "Jungle 055/078", "PGO 999/078"):
        page.goto(f"{base}?{urlencode({'q': query})}")
        want = expected if query not in ("Jungle 055/078", "PGO 999/078") else set()
        assert set(shown_ids(page, "#rows [data-row-id]")) == want, query

    page.goto(base)
    page.fill("#f-q", "PGO 055/078")
    page.wait_for_function("() => new URLSearchParams(location.search).get('q') === 'PGO 055/078'")
    assert set(shown_ids(page, "#rows [data-row-id]")) == expected
    with page.expect_download() as downloaded:
        page.click("#export-tsv")
    body = Path(downloaded.value.path()).read_text(encoding="utf-8-sig").splitlines()[1:]
    exported = sorted(tuple(line.split("\t")[2:5]) for line in body)
    assert exported == sorted((row["printedSetCode"] or row["setCode"], row["number"], row["languageLabel"])
                              for row in fixture)

    page.click('.view-switch button[data-view="grid"]')
    assert set(shown_ids(page, ".view-tile")) == expected
    page.locator(".view-tile").first.click()
    page.wait_for_function("""() => new URL(document.querySelector('#back-to-collection').href)
        .searchParams.get('q') === 'PGO 055/078'""")
    page.click("#back-to-collection")
    page.wait_for_selector(".view-tile")
    assert set(shown_ids(page, ".view-tile")) == expected
    assert page.input_value("#f-q") == "PGO 055/078"

    page.click('.view-switch button[data-view="matrix"]')
    cell = page.locator('.matrix-hit[data-language="English"]').first
    hits = int(cell.inner_text())
    cell.click()
    shown = set(shown_ids(page, "#rows [data-row-id]"))
    assert shown and shown <= expected and len(shown) == hits
    assert all(row["languageLabel"] == "English" for row in fixture if row["rowId"] in shown)
    assert page.input_value("#f-q") == "PGO 055/078"
    page.close()


def check_retained_search_rows(browser, origin):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.goto(f"{origin}/index.html?q=PGO+055%2F078")
    more = page.locator("#rows .rowmore").first
    more.click()
    panel = page.locator("#" + more.get_attribute("aria-controls"))
    ids = shown_ids(page, "#rows .rowmore")
    assert len(ids) > 1 and panel.is_visible()
    more.focus()

    # Dispatch an input without focusing the field to see whether render removes row focus.
    page.evaluate("""() => {
      const field = document.querySelector('#f-q');
      field.value = '055 pgo';
      field.dispatchEvent(new Event('input', {bubbles: true}));
    }""")
    page.wait_for_function("() => new URLSearchParams(location.search).get('q') === '055 pgo'")
    assert more.evaluate("button => document.activeElement === button")
    assert panel.is_visible() and shown_ids(page, "#rows .rowmore") == ids
    # The kept rows still lead back to the current query, from the card's name and from its details.
    for link in (page.locator(".card-link").first, panel.get_by_role("link", name="Card detail page")):
        assert link.get_attribute("href") == f"cards/{ids[0]}/"
        with page.context.expect_page() as opened:
            link.click(modifiers=["ControlOrMeta"])
        opened.value.wait_for_load_state()
        assert "q=055+pgo" in opened.value.locator("#back-to-collection").get_attribute("href")
        opened.value.close()
    assert page.get_by_text('search "055 pgo"', exact=False).is_visible()

    page.locator(".phone-tools > details > summary", has_text="Filters").click()
    page.locator(".facet-menu", has=page.locator("#f-language")).locator("summary").click()
    english = page.locator("#f-language .facet-option", has=page.locator('input[value="English"]'))
    count = page.locator("#rows .col-language").filter(has_text="English").count()
    page.wait_for_function("""expected => Number(document.querySelector(
      '#f-language input[value="English"]').closest('label').querySelector('.facet-count').textContent) === expected""",
                           arg=count)
    assert count > 0
    english.locator("input").check()
    assert len(shown_ids(page, "#rows .rowmore")) == count
    assert int(english.locator(".facet-count").inner_text()) == count
    # More filters holds several fieldsets: opening it fills the counts of each, not only the first.
    page.locator(".facet-menu.morefilters > summary").click()
    page.wait_for_function("""() => [...document.querySelectorAll('.morefilters .facet-count')]
      .some((label) => label.textContent)""")  # the toggle event that fills them follows the click
    blank = page.evaluate("""() => [...document.querySelectorAll('.morefilters .facet')]
      .filter((set) => set.querySelector('.facet-option')
        && [...set.querySelectorAll('.facet-count')].every((label) => label.textContent === ''))
      .map((set) => set.id)""")
    assert blank == [], blank
    page.close()


def check_menus_fit(browser, origin):
    """Every filter menu and the Columns menu show all of themselves, however far right or left their button stands."""
    page = browser.new_page()
    page.goto(f"{origin}/index.html")
    for width in (500, 768, 1024, 1280, 1366, 1440):
        page.set_viewport_size({"width": width, "height": 900})
        beyond = page.evaluate("""async () => {
          const found = [];
          for (const menu of document.querySelectorAll('.facet-menu, .columns-menu')) {
            if (!menu.checkVisibility()) continue;
            menu.open = true;
            await new Promise((done) => setTimeout(done, 60));
            const box = menu.querySelector(':scope > :not(summary)').getBoundingClientRect();
            const page = document.documentElement;
            if (box.left < 0 || box.right > page.clientWidth || page.scrollWidth > page.clientWidth)
              found.push([menu.querySelector('summary').textContent, Math.round(box.left), Math.round(box.right)]);
            menu.open = false;
          }
          return found;
        }""")
        check(f"every open menu fits the window at {width}px", not beyond, str(beyond))
    moved = []
    for width in range(740, 821, 4):  # ticking a filter widens the button, which can wrap to the next line
        page.goto(f"{origin}/index.html")
        page.set_viewport_size({"width": width, "height": 900})
        page.locator(".morefilters > summary").click()
        page.locator(".morefilters input[type=checkbox]").first.check()
        settle(page)
        box = page.locator(".morefilters > .facets").bounding_box()
        if box["x"] < 0 or box["x"] + box["width"] > width:
            moved.append((width, box["x"]))
    check("an open menu stays in the window when a filter is ticked", not moved, str(moved))
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(f"{origin}/index.html")
    page.locator(".morefilters > summary").click()
    page.set_viewport_size({"width": 1024, "height": 900})
    page.wait_for_timeout(200)
    check("an open menu follows a narrower window", page.locator(".morefilters > .facets").evaluate(
        "panel => panel.getBoundingClientRect().right <= document.documentElement.clientWidth"))
    page.close()


def check_cameo_filter(browser, origin):
    """Cameo cards: No hides and Only keeps exactly the cameo rows, in every view and its count (#1452)."""
    page = browser.new_page()
    page.goto(origin + "/index.html")
    rows = page.evaluate("() => Object.values(self.SNOREDEX_ROWS).flat()")
    cameo = {row["rowId"] for row in rows if row["cameo"]}
    assert cameo, "no cameo row in the catalogue"
    for value, keep in (("only", True), ("no", False)):
        for view, selector in CAMEO_VIEWS:
            page.goto(f"{origin}/index.html?cameo={value}&view={view}")
            page.wait_for_selector(selector, state="attached")
            ids = set(shown_ids(page, selector))
            expected = len(cameo) if keep else len(rows) - len(cameo)
            check(f"show cameo {value} in the {view} view", ids and all((i in cameo) == keep for i in ids)
                  and page.locator("#count").inner_text() == f"Showing {expected} of {len(rows)} rows"
                  and page.locator("#f-cameo").input_value() == value, f"{len(ids)} {page.locator('#count').inner_text()}")
    page.goto(f"{origin}/index.html?cameo=yes")
    page.wait_for_selector("#rows [data-row-id]")
    check("an unknown cameo value resets the link", "?" not in page.url)
    page.goto(f"{origin}/index.html?q=cameo")
    page.wait_for_selector("#rows [data-row-id]")
    check("the search finds cameo cards", set(shown_ids(page, "#rows [data-row-id]")) == cameo)
    page.select_option("#f-cameo", "only")
    page.click("#reset")
    check("reset shows cameo cards again", page.locator("#f-cameo").input_value() == "" and "cameo" not in page.url)
    page.close()


def check_deployment_footer(browser, origin):
    """#1488: the footer takes the publication time from the deployment record, says so when the
    record is missing or belongs to other data, and never shows a hand-set build date; the heading
    fits a phone."""
    local = browser.new_page()
    local.goto(origin + "/index.html")
    check("a local preview says it has no publication time",
          "not known here" in local.text_content("#deployed") and "Generated" not in local.text_content("footer"),
          local.text_content("#site-version"))
    own = local.evaluate("() => JSON.parse(document.querySelector('#data-meta').textContent).catalogueFingerprint")
    local.close()
    record = {"publishedAt": "2026-12-14T08:36:08Z", "artifactCommit": "ec0bf91d5a0409688611403bd66a9bd10e93fc8c"}
    for case, body, wanted in (
            ("matching", {**record, "catalogueFingerprint": own}, "published 2026-12-14 08:36 UTC from commit ec0bf91"),
            ("stale", {**record, "catalogueFingerprint": "sha256:other"}, "is for other data than this page"),
            ("missing", None, "not known here")):
        page = browser.new_page()

        def published(route, _request, body=body):  # Playwright passes the request second
            path = urlsplit(route.request.url).path
            if path == "/collector_deployment.json":
                route.fulfill(status=404) if body is None else route.fulfill(json=body)
            elif path.startswith("/images/"):  # the footer needs no card images
                route.abort()
            else:
                route.fulfill(response=route.fetch(url=origin + path))
        page.route("https://www.snoredex.app/**", published)
        page.goto("https://www.snoredex.app/index.html")
        page.wait_for_function("(text) => document.querySelector('#deployed').textContent.includes(text)",
                               arg=wanted, timeout=5000)
        check(f"the footer handles a {case} deployment record", wanted in page.text_content("#deployed"),
              page.text_content("#deployed"))
        page.close()
    phone = browser.new_page(viewport={"width": 320, "height": 700})
    phone.goto(origin + "/index.html")
    fits = phone.evaluate("""() => {
      const tagline = document.querySelector('.masthead .tagline').getBoundingClientRect();
      return document.documentElement.scrollWidth <= innerWidth && tagline.right <= innerWidth && tagline.height > 0;
    }""")
    check("the heading and its coverage line fit a 320 px phone", fits)
    phone.close()


def check_goals(browser, origin):
    """#1791: a goal sets exactly its filters, shows as many printings as it says and keeps the rest of the view."""
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto(origin + "/index.html")
    goals = page.locator("#goals a")
    shown = "() => document.querySelector('#count').textContent.split(' ')[1]"
    current = "() => [...document.querySelectorAll('#goals [aria-current]')].map((goal) => goal.firstChild.data.trim())"
    ids = "() => [...document.querySelectorAll('.view-tile[data-row-id], #rows [data-row-id]')].map((row) => row.dataset.rowId)"
    check("the plain collection is the goal All printings", page.evaluate(current) == ["All printings"])
    for index in range(goals.count()):
        goal = goals.nth(index)
        name, count = goal.evaluate("(goal) => [goal.firstChild.data.trim(), goal.querySelector('.goal-count').textContent]")
        page.goto(origin + "/index.html?q=jungle&yearFrom=1999&language=German&sort=name:d&cols=artist")
        check(f"other filters mark no goal before {name}", page.evaluate(current) == [])
        goal.click()
        clicked = page.evaluate(ids)
        params = parse_qs(urlsplit(page.url).query)
        view = {key: params.pop(key, None) for key in ("sort", "cols")}
        address = goal.evaluate("(goal) => goal.href")
        check(f"{name} replaces the filters and keeps sorting and columns",
              params == parse_qs(urlsplit(address).query) and view == {"sort": ["name:d"], "cols": ["artist"]}
              and page.locator("#f-q").input_value() == "", page.url)
        check(f"{name} shows the {count} printings it names and is marked",
              page.evaluate(shown) == count and page.evaluate(current) == [name], page.evaluate(shown))
        page.goto(address)
        check(f"the address of {name} opens the same printings",
              sorted(page.evaluate(ids)) == sorted(clicked) and page.evaluate(current) == [name])
    page.goto(origin + "/index.html?view=grid")
    page.locator("#goals a", has_text="1st Edition").focus()
    page.keyboard.press("Enter")
    check("a goal works from the keyboard and keeps the view",
          "view=grid" in page.url and page.evaluate(current) == ["1st Edition"], page.url)
    page.select_option("#f-cameo", "no")
    check("one more filter unmarks the goal", page.evaluate(current) == [])
    page.locator("#chips button", has_text="×").last.click()
    check("removing it marks the goal again", page.evaluate(current) == ["1st Edition"])
    page.locator("#chips button").click()
    check("without the goal's filter all printings are current", page.evaluate(current) == ["All printings"])
    page.close()
    check_goal_row(browser, origin)


def check_goal_row(browser, origin):
    """The language goal opens the language menu, and on a phone the goals keep to one line that scrolls (#1791)."""
    page = browser.new_page()
    for width, height in ((1366, 600), (844, 390)):
        page.set_viewport_size({"width": width, "height": height})
        page.goto(origin + "/index.html")
        page.locator("#goal-language").click()
        check(f"the whole language menu is on a low screen of {width}x{height}", page.locator("#f-language").evaluate(
            "(menu) => menu.getBoundingClientRect().top >= 0 && menu.getBoundingClientRect().bottom <= innerHeight + 1"))
    page.close()
    for width in (1440, 390, 320):
        page = browser.new_page(viewport={"width": width, "height": 844})
        page.goto(origin + "/index.html?size=jumbo&language=French")
        page.locator("#goal-language").click()
        language = page.locator("#f-language")
        check(f"One language opens the language menu at {width}px", language.is_visible()
              and page.evaluate("() => document.activeElement === document.querySelector('.facet-menu[open] > summary')"))
        check(f"the languages are on the screen at {width}px", language.locator(".facet-option").first.evaluate(
            "(option) => option.getBoundingClientRect().top >= 0 && option.getBoundingClientRect().bottom <= innerHeight"))
        language.locator("input[value=German]").check()
        check(f"a single language marks its goal at {width}px",
              page.locator("#goals [aria-current]").get_attribute("id") == "goal-language"
              and parse_qs(urlsplit(page.url).query) == {"language": ["German"]}, page.url)
        page.locator("#goals a", has_text="Cameos").click()
        check(f"another goal closes the filters it no longer needs at {width}px", not language.is_visible())
        page.locator("#goals a").first.focus()
        cut = []
        for _ in range(page.locator("#goals > *").count()):
            cut += page.evaluate("""() => { const box = document.activeElement.getBoundingClientRect();
              return box.left < 0 || box.right > innerWidth ? [document.activeElement.textContent] : []; }""")
            page.keyboard.press("Tab")
        check(f"a goal reached by keyboard is never cut off at {width}px", cut == [], str(cut))
        page.goto(origin + "/index.html?size=jumbo")
        row = page.evaluate("""() => {
          const box = (node) => node.getBoundingClientRect();
          const row = document.querySelector("#goals"), current = row.querySelector("[aria-current]");
          return {lines: new Set([...row.children].map((goal) => box(goal).top)).size, height: box(row).height,
                  inView: box(current).left >= 0 && box(current).right <= innerWidth, scrolled: scrollY};
        }""")
        check(f"the goals take one line at {width}px and show the marked one",
              row["lines"] == 1 and row["height"] <= 60 and row["inView"] and row["scrolled"] == 0, str(row))
        page.close()


def table_complete(page):
    """The first render adds the table's rows in steps (#1757); aria-busy marks the time until all are there."""
    page.wait_for_function("() => !document.querySelector('#collection-table[aria-busy]')")


def goto_complete(goto):
    def wrapped(page, url, **options):
        response = goto(page, url, **options)
        if "wait_until" not in options:
            table_complete(page)
        return response
    return wrapped


def check_stepped_start(browser, origin):
    """#1757: the table starts with its first rows and fills up; whatever needs all rows gets them at once."""
    page = browser.new_page(viewport={"width": 390, "height": 844})
    # hold every step back, so each way to the full table is seen on its own
    page.add_init_script("const later = setTimeout; self.setTimeout = (f, ms, ...rest) => ms ? later(f, ms, ...rest) : 0;")
    count = "() => document.querySelectorAll('#rows .rowmore').length"

    def start(path="/index.html"):
        page.goto(origin + "/404.html")
        page.goto(origin + path, wait_until="load")
        return page.evaluate(count)

    first = start()
    check("the first render shows only the start of the table and says it is busy",
          0 < first < 100 and page.locator("#collection-table").get_attribute("aria-busy") == "true"
          and page.locator("#count").inner_text() == f"Showing {EXPECTED_ROWS} of {EXPECTED_ROWS} rows", str(first))
    page.set_viewport_size({"width": 1280, "height": 900})
    start()
    frame = """() => [getComputedStyle(document.querySelector('#collection-table-scroll')).overflowX,
        getComputedStyle(document.querySelector('#rows td.img')).position]"""
    busy = page.evaluate(frame)
    page.evaluate("() => window.dispatchEvent(new Event('beforeprint'))")
    check("the frame scrolls and pins its first columns only once the table is whole",
          busy == ["clip", "static"] and page.evaluate(frame) == ["auto", "sticky"], str(busy))
    page.set_viewport_size({"width": 390, "height": 844})
    for name, act in {
            "printing": "() => window.dispatchEvent(new Event('beforeprint'))",
            "the browser's find": "() => document.body.dispatchEvent(new KeyboardEvent('keydown', {key: 'f', ctrlKey: true, bubbles: true}))",
            "a jump within the page": "() => document.querySelector('#menu-collection').click()",
            "the same view again": "() => document.querySelector('.view-switch [data-view=list]').click()"}.items():
        start()
        page.evaluate(act)
        check(f"{name} gets the whole table", page.evaluate(count) == EXPECTED_ROWS
              and page.locator("#collection-table[aria-busy]").count() == 0, str(page.evaluate(count)))
    check("a link further down the page gets the whole table", start("/index.html#count") == EXPECTED_ROWS)
    start()
    page.fill("#f-q", "jungle")
    settle(page)
    matching = page.evaluate(count)
    check("a filter during the start replaces the pending rows",
          0 < matching < EXPECTED_ROWS and page.locator("#collection-table[aria-busy]").count() == 0)
    page.close()


def check_foreign_rows(browser, origin):
    """#1749: rows that are missing or come from another deploy never fill the table."""
    page = browser.new_page()
    foreign = build.row_part("2-other", [{"rowId": "foreign"}])
    for name, answer in {"missing": {"status": 404, "body": ""},
                         "from another deploy": {"content_type": "text/javascript", "body": foreign}}.items():
        page.route("**/collection-rows-2.js*", lambda route, _request, answer=answer: route.fulfill(**answer))
        page.goto(origin + "/index.html")
        links = page.locator('#loading a[href^="cards/"]').count()
        check(f"a row file that is {name} leaves a notice and the plain list",
              "could not load" in page.locator("#loading").inner_text() and links == EXPECTED_ROWS
              and page.locator("#rows tr").count() == 0 and not page.locator(".controls").is_visible(), str(links))
        page.unroute("**/collection-rows-2.js*")
    page.locator("#loading button").click()
    page.wait_for_selector("#rows .rowmore")
    check("reloading brings the table back", page.locator("#loading").count() == 0)
    page.close()


def check_loading_hint(browser, origin):
    """#1739: until the script has filled the table the page says so; without JavaScript it says why."""
    page = browser.new_page(viewport={"width": 390, "height": 844})
    held = []
    page.route("**/site/app.js*", lambda route: held.append(route))  # the connection is still busy with the script
    page.goto(origin + "/index.html", wait_until="commit")
    hint = page.locator("#loading")
    hint.wait_for()
    check("a loading hint stands in the first screen before the table is there",
          "Loading" in hint.inner_text() and hint.bounding_box()["y"] < 844 and not page.locator("#rows tr").count())
    page.wait_for_timeout(200)
    held[0].continue_()
    page.wait_for_selector("#rows tr")
    check("the first render removes the loading hint", hint.count() == 0)
    check("the hint leaves the intro in the phone's About panel",
          "Every confirmed physical" in page.locator(".phone-tools .phone-panel > p").first.text_content())
    page.close()
    # Playwright's switched-off JavaScript does not render <noscript>, so the markup is checked
    fallback = "".join(re.findall(r"<noscript[^>]*>(.*?)</noscript>", INDEX.read_text(encoding="utf-8"), re.S))
    check("without JavaScript the page says the table needs it",
          "#loading{display:none}" in fallback and "needs JavaScript" in fallback)
    check("without JavaScript the page links every printing",
          sorted(re.findall(r'<a href="cards/([^"/]+)/">', fallback)) == sorted(row["rowId"] for row in read_rows(ROOT)))


def check_enlarged_text(browser, origin):
    """#1740: at 200 % text the menu stays clear of the wordmark and nothing scrolls sideways."""
    page = browser.new_page()
    for width in (320, 390, 480):
        page.set_viewport_size({"width": width, "height": 844})
        page.goto(origin + "/index.html")
        page.wait_for_selector("#rows tr")
        for size in (1, 2):
            found = page.evaluate("""(size) => {
              [...document.querySelectorAll('body, body *')]
                .map(node => [node, parseFloat(getComputedStyle(node).fontSize)])
                .forEach(([node, was]) => { node.style.fontSize = was * size + 'px'; });
              const [a, b] = ['.brand', '.site-menu'].map(s => document.querySelector(s).getBoundingClientRect());
              return {overlap: a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom,
                      beyond: document.documentElement.scrollWidth - innerWidth};
            }""", size)
            check(f"wordmark and menu stay apart at {width}px and {size * 100} % text",
                  not found["overlap"] and found["beyond"] <= 0, str(found))
    page.close()


def check_wanted_list(browser, origin):
    """The wanted list (#1455): every point is a row, sorting and the kind filter work, it is noindex."""
    page = browser.new_page()
    page.goto(origin + "/wanted.html")
    page.wait_for_selector("#w-rows tr")
    points = page.evaluate("() => JSON.parse(document.querySelector('#wanted').textContent)")
    check("wanted list shows one row per point", page.locator("#w-rows tr").count() == len(points) > 0
          and len({p["id"] for p in points}) == len(points))
    check("wanted list is noindex", page.locator('meta[name="robots"]').get_attribute("content") == "noindex, nofollow")
    check("wanted list carries the agent playbook, closed by default",
          page.locator("#playbook li").count() >= 8 and page.locator("#playbook").get_attribute("open") is None)
    page.click('button.sort[data-key="kind"]')
    kinds = page.locator("#w-rows tr td:first-child").all_inner_texts()
    check("wanted list sorts by kind", kinds == sorted(kinds, key=str.casefold), kinds[:3])
    first = page.locator("#w-kinds input").first
    label = first.get_attribute("value")
    first.uncheck()
    left = page.locator("#w-rows tr td:first-child").all_inner_texts()
    check("wanted list filters by kind", label not in left
          and len(left) == sum(p["kind"] != label for p in points))
    page.fill("#w-q", "zzzz-no-such-point")
    check("wanted list search narrows", page.locator("#w-rows tr").count() == 0
          and page.locator("#w-count").inner_text().startswith("Showing 0 of"))
    page.fill("#w-q", "")
    page.locator("#w-kinds input").first.check()
    check_wanted_cards(browser, origin, points)
    check_wanted_status(page, points)
    check_wanted_phone(page, len(points))
    page.close()


def check_wanted_cards(browser, origin, points):
    """A set-level point names its affected cards in its row, each linked to its card page and picture. The rows are
    added to the page here, so the check does not depend on such a point being open in the data."""
    cards = [{"card": f"Test {n}", "number": f"{n}/9", "language": "German", "finish": "holo",
              "link": f"cards/item-{n}/", "image": image} for n, image in ((1, "https://example.org/1.webp"), (2, ""))]
    added = [dict(points[0], id=f"set-rule-unassigned:TEST-{n}", kind="Set rule unassigned", card="Test 1, Test 2", link="",
                  missing=missing, cards=cards)
             for n, missing in enumerate(("Compatible with observed classes · FR-TEST", "No rule fits"))]
    page = browser.new_page()

    def with_rows(route):
        reply = route.fetch()
        head, rest = reply.text().split('id="wanted">', 1)
        old, tail = rest.split("</script>", 1)
        route.fulfill(response=reply, body=head + 'id="wanted">' + json.dumps(json.loads(old) + added) + "</script>" + tail)

    page.route("**/wanted.html", with_rows)
    page.goto(origin + "/wanted.html")
    page.wait_for_selector("#w-rows tr")
    row = page.locator(f'#w-rows tr[data-point="{added[0]["id"]}"] td.card')
    links = row.locator("a").evaluate_all("(links) => links.map((a) => a.getAttribute('href'))")
    check("wanted list links the cards and pictures of a set-level point",
          links == [cards[0]["link"], cards[0]["image"], cards[1]["link"]] and "no image" in row.inner_text(), str(links))
    check_unassigned_rule_filter(page, [p for p in points if p["kind"] == added[0]["kind"]] + added)
    page.close()


def check_wanted_status(page, points):
    """Status and date of the last round: shown with the note, linked to the record, filterable and sortable."""
    logged = next(p for p in points if p["log"])
    row = page.locator(f'#w-rows tr[data-point="{logged["id"]}"]')
    check("wanted list shows status, note and date of the last round",
          logged["status"] in row.locator("td.status").inner_text() and logged["note"] in row.locator("td.status").inner_text()
          and row.locator("td.worked a").get_attribute("href") == logged["log"]
          and row.locator("td.worked").inner_text() == logged["worked"])
    page.select_option("#w-status", logged["status"])
    check("wanted list filters by status",
          page.locator("#w-rows tr").count() == sum(p["status"] == logged["status"] for p in points))
    page.select_option("#w-status", "")
    page.click('button.sort[data-key="worked"]')
    dates = page.locator("#w-rows tr td.worked").all_inner_texts()
    check("wanted list sorts by the last round", dates == sorted(dates) and len(dates) == len(points), dates[:3])


def check_unassigned_rule_filter(page, points):
    kind = "Set rule unassigned"
    coverage = [row for row in points if row["kind"] == kind]
    page.click("#w-none")
    page.locator(f'#w-kinds input[value="{kind}"]').check()
    rows = page.locator("#w-rows tr")
    candidates = [row for row in coverage if row["missing"].startswith("Compatible with observed classes")]
    check("wanted list filters to unassigned sets and shows candidate rules",
          rows.count() == len(coverage) > 0 and bool(candidates)
          and all(label == kind for label in rows.locator("td.kind").all_inner_texts())
          and candidates[0]["missing"] in rows.locator("td.missing").all_inner_texts())
    page.click("#w-all")


def check_wanted_phone(page, total):
    """#1480: on a phone each point shows its card and question together, with no sideways scroll;
    how to settle it opens on demand by keyboard; the desktop keeps the full table."""
    for width in (320, 390):
        page.set_viewport_size({"width": width, "height": 844})
        box = page.evaluate("""() => {
          const row = document.querySelector('#w-rows tr'), box = (s) => row.querySelector(s).getBoundingClientRect();
          return {wide: document.documentElement.scrollWidth, card: box('td.card').toJSON(), missing: box('td.missing').toJSON(),
                  settle: getComputedStyle(row.querySelector('td.settle')).display};
        }""")
        check(f"wanted list fits {width} px without sideways scroll", box["wide"] <= width, str(box["wide"]))
        check(f"wanted list shows card and question together at {width} px",
              box["card"]["right"] <= width and box["missing"]["right"] <= width
              and 0 < box["missing"]["top"] - box["card"]["top"] < 200 and box["settle"] == "none", str(box))
        check(f"wanted list keeps every point at {width} px", page.locator("#w-rows tr").count() == total)
    summary = page.locator("#w-rows tr").first.locator("td.more summary")
    summary.focus()
    page.keyboard.press("Enter")
    check("wanted list opens how to settle a point by keyboard",
          page.locator("#w-rows tr").first.locator("td.more details").get_attribute("open") is not None
          and page.locator("#w-rows tr").first.locator("td.more").inner_text().count("Point ") == 1)
    page.click('button.sort[data-key="card"]')
    # by the card's name; a set-level row shows more than the name in that cell
    cards = page.evaluate("""() => {
      const name = Object.fromEntries(JSON.parse(document.querySelector('#wanted').textContent).map((p) => [p.id, p.card]));
      return [...document.querySelectorAll('#w-rows tr')].map((row) => name[row.dataset.point]);
    }""")
    order = page.evaluate("(c) => c.slice().sort(new Intl.Collator(undefined, {numeric: true, sensitivity: 'base'}).compare)", cards)
    check("wanted list sorts on a phone", cards == order, cards[:3])
    page.fill("#w-q", "zzzz-no-such-point")
    check("wanted list shows a zero-result filter on a phone", page.locator("#w-rows tr").count() == 0
          and page.locator("#w-count").is_visible())
    page.fill("#w-q", "")
    page.set_viewport_size({"width": 1440, "height": 900})
    check("wanted list keeps the full table on a desktop",
          page.locator("#w-rows tr").first.locator("td.settle").is_visible()
          and not page.locator("#w-rows tr").first.locator("td.more").is_visible())



PHONE_CONTROLS = (".goals a, button:not(.lang-evidence-trigger), summary, select, .facet-option, .kinds label, "
                  "input:not([type=checkbox], [type=radio])")


def check_phone_sizes(browser, origin):
    """STYLEGUIDE.md: on a phone main controls are at least 44px high and no text is below 11px (#1776)."""
    page = browser.new_page(viewport={"width": 390, "height": 844})
    for path, rows in (("/index.html", "#rows .rowmore"), ("/index.html?view=grid", ".view-tile"),
                       ("/index.html?view=binder", ".binder-slot"), ("/index.html?view=matrix", ".matrix-hit"),
                       ("/index.html?q=jungle&language=German", "#rows .rowmore"), ("/wanted.html", "#w-rows tr")):
        page.goto(origin + path)
        page.wait_for_selector(rows)
        for panel in ("", "Filters", "Sort", "Actions"):
            opener = page.locator(".phone-tools > details > summary", has_text=panel) if panel else None
            if opener and not opener.count():
                continue
            if opener:
                opener.click()
            found = page.evaluate("""(selector) => {
              const box = (node) => node.getBoundingClientRect();
              const shown = (node) => node.checkVisibility() && box(node).width > 3 && box(node).height > 3;
              const name = (node) => node.id || node.className || node.textContent.trim().slice(0, 20) || node.tagName;
              const low = [...document.querySelectorAll(selector)].filter(shown)
                .filter((node) => box(node).height < 43.5)
                .map((node) => `${name(node)} ${Math.round(box(node).height)}px`);
              const small = [...document.querySelectorAll("body *")].filter((node) => shown(node)
                && [...node.childNodes].some((child) => child.nodeType === 3 && child.data.trim())
                && parseFloat(getComputedStyle(node).fontSize) < 11).map(name);
              return {low: [...new Set(low)], small: [...new Set(small)]};
            }""", PHONE_CONTROLS)
            check(f"phone controls and text keep their least size on {path} {panel}".rstrip(),
                  not found["low"] and not found["small"], str(found))
    page.close()


def check_phone_matrix(page, url):
    page.goto(url + "?view=matrix#collection")
    matrix = page.get_by_role("region", name="Language matrix")
    matrix.wait_for()
    for width in (320, 390):
        page.set_viewport_size({"width": width, "height": 844})
        layout = matrix.evaluate("""scroller => {
          scroller.scrollIntoView({block: "start"});
          scroller.scrollLeft = 0;
          const { left } = scroller.getBoundingClientRect();
          const right = left + scroller.clientLeft + scroller.clientWidth;
          const [identity, ...values] = scroller.querySelector('tbody tr').cells;
          const initial = identity.getBoundingClientRect();
          const visible = values.filter(cell => cell.getBoundingClientRect().right <= right + 1).length;
          scroller.scrollLeft = scroller.scrollWidth;
          const pinned = identity.getBoundingClientRect().left;
          const scrolled = scroller.scrollLeft > 0;
          const header = scroller.querySelector('thead th');
          const corner = header.getBoundingClientRect();
          const onTop = document.elementFromPoint(corner.right - 4, corner.top + corner.height / 2) === header;
          scroller.scrollLeft = 0;
          return { visible, scrolled, pinned: Math.abs(pinned - initial.left) <= 1, onTop };
        }""")
        check(f"matrix keeps the card and at least two languages in view at {width}px",
              layout["visible"] >= 2 and layout["scrolled"] and layout["pinned"], str(layout))
        check(f"the pinned matrix header covers scrolling language headers at {width}px",
              layout["onTop"], str(layout))
    matrix.focus()
    page.keyboard.press("Tab")
    check("matrix language headers have full names and counts can receive keyboard focus",
          matrix.get_by_role("columnheader", name="Japanese", exact=True).count() == 1
          and matrix.locator(".matrix-hit:focus").count() == 1)


def check_features(browser, origin):
    """Every check that opens its own pages; main() holds the ones that share the table page."""
    from test_comparison import check_comparison
    check_comparison(browser, origin)
    check_proxies(browser, origin)
    check_proxy_output(browser, origin)
    check_proxy_recovery(browser, origin)
    from test_cross_surface import check_cross_surface
    check_cross_surface(browser, origin)
    print("[ok ] evidence fixture agrees across collector JSON, SQLite and public views")
    check_card_order()
    check_collection_navigation(browser, origin)
    print("[ok ] collection return navigation and legacy gallery redirect")
    check_card_pages(browser, origin)
    check_card_labels(browser, origin)
    check_correction_ways(browser, origin)
    check_card_image_loading(browser, origin)
    check_tile_badges(browser, origin)
    check_image_load_failures(browser, origin)
    print("[ok ] card detail pages, own previews and per-print social links")
    check_release_dates(browser, origin)
    print("[ok ] inherited, explicit unknown and overridden release dates across list, grid, matrix and detail")
    check_localized_search(browser, origin)
    check_set_number_search(browser, origin)
    check_retained_search_rows(browser, origin)
    check_menus_fit(browser, origin)
    check_cameo_filter(browser, origin)
    check_goals(browser, origin)
    check_wanted_list(browser, origin)
    check_deployment_footer(browser, origin)
    check_loading_hint(browser, origin)
    check_translation(browser, origin)
    check_language_pages(browser, origin)
    check_copy_buttons(browser, origin)
    check_menu(browser, origin)
    check_artwork_pages(browser, origin)
    check_news_page(browser, origin)
    check_stepped_start(browser, origin)
    check_foreign_rows(browser, origin)
    check_enlarged_text(browser, origin)
    check_phone_sizes(browser, origin)
    print("[ok ] Western and Japanese names, canonical name, set/language/number in list, grid and matrix")


def report() -> int:
    failures = [r for r in results if not r[1]]
    for name, ok, detail in results:
        print(f"[{'ok ' if ok else 'FAIL'}] {name}" + (f"\n       {detail}" if not ok and detail else ""))
    print(f"\n{len(results) - len(failures)}/{len(results)} browser checks passed.")
    return 1 if failures else 0


def run_parts() -> int:
    """Run both halves of the suite side by side and print them one after the other."""
    runs = [subprocess.Popen([sys.executable, __file__, "--part", part], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"}) for part in PARTS]
    with ThreadPoolExecutor() as pool:  # drain both pipes at once, or a full one would stop its half
        outputs = list(pool.map(lambda run: run.communicate()[0], runs))
    for part, run, output in zip(PARTS, runs, outputs):
        print(f"=== {part}: exit code {run.returncode}\n{output}")
    return max(run.returncode != 0 for run in runs)


def main(part: str) -> int:
    try:
        from playwright.sync_api import Page, sync_playwright
    except ImportError:
        print("playwright is not installed; run: pip install -r requirements.txt", file=sys.stderr)
        return 1

    Page.goto = goto_complete(Page.goto)
    with serve_site() as origin, sync_playwright() as p:
        url = origin + "/index.html"
        try:
            # Playwright resolves both its default cache and PLAYWRIGHT_BROWSERS_PATH itself.
            # Contributors may instead select an installed Playwright channel (for example
            # ``chrome``) without baking a machine-specific executable path into the suite.
            channel = os.environ.get("SNOREDEX_BROWSER_CHANNEL") or None
            browser = p.chromium.launch(channel=channel)
        except Exception as error:  # pragma: no cover - environment dependent
            print(f"chromium unavailable: {error}", file=sys.stderr)
            return 1

        if part == "features":
            check_features(browser, origin)
            browser.close()
            return report()
        page = browser.new_page()
        console_errors: list[str] = []
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: console_errors.append(str(e)))
        page.goto(url)
        page.wait_for_selector("#rows tr")
        # Column and language filters live in collapsed <details>; open them as a user would.
        page.eval_on_selector_all("details.morefilters", "els => els.forEach(d => d.open = true)")

        check("page loads with no console errors", not console_errors, "; ".join(console_errors[:3]))

        # --- UI audit phases 1-2 (#1304): collection first, collector wording ---
        layout = page.evaluate("""() => ({
          headline: [...document.querySelectorAll('.masthead .stats.headline .k')].map((k) => k.textContent),
          collectionFirst: document.querySelector('main').firstElementChild.id === 'collection',
          links: siteLinks(['https://www.ebay.de/itm/1', 'https://www.ebay.com/itm/2',
                            'https://i.ebayimg.com/x.jpg']).map(([label]) => label).join(' | '),
          edition: document.querySelector('#rows td.col-edition[title="No edition mark"]')?.textContent,
        })""")
        check("the header distinguishes registered custody from documented photos, and the collection comes first",
              layout["headline"] == ["documented printings", "languages", "registered owner-held specimens",
                                     "documented owner photos shown"] and layout["collectionFirst"],
              str(layout))
        version_line = page.text_content("#site-version") or ""
        check("the footer names the site, contract and data versions",
              version_line.startswith("Snoredex site v") and "catalogue contract" in version_line
              and "data as of" in version_line, version_line)
        from labels import display_value, site_links
        tokens = sorted({row["foilPattern"] or "holo" for row in CANONICAL_ITEMS} | {"owner-adjudicated", "jumbo", "none"})
        links = sorted({url for row in CANONICAL_ITEMS for url in row["sourceLinks"] if url.startswith("http")})
        check("the table and the static card pages use the same words for tokens and source links",
              page.evaluate("tokens => tokens.map(displayValue)", tokens) == [display_value(token) for token in tokens]
              and page.evaluate("links => siteLinks(links)", links) == [list(pair) for pair in site_links(links)])
        check("source links and editions read as words, not data tokens",
              layout["links"] == "eBay listing | eBay listing (2) | eBay image"
              and layout["edition"] == "—", str(layout))

        # --- UI audit phase 3 (#1304): checkbox facets with counts, column menu ---
        page.locator(".facet-menu", has=page.locator("#f-language")).locator("summary").click()
        page.wait_for_function("""() => document.querySelector(
          '#f-language input[value="German"]').closest('label').querySelector('.facet-count').textContent""")
        facets = page.evaluate("""() => {
          const rows = Object.values(self.SNOREDEX_ROWS).flat();
          const german = document.querySelector('#f-language input[value="German"]').closest('.facet-option');
          const ju = document.querySelector('#f-setCode input[value="JU"]').closest('.facet-option');
          return {count: Number(german.querySelector('.facet-count').textContent),
                  expected: rows.filter((row) => row.languageLabel === 'German').length,
                  setLabel: ju.querySelector('.facet-label').textContent,
                  sizeHidden: getComputedStyle(document.querySelector('#rows td.col-size')).display === 'none'};
        }""")
        check("facet options count their rows and name a set beside its code",
              facets["count"] == facets["expected"] > 0 and facets["setLabel"] == "Jungle · JU", str(facets))
        page.locator("#columns-menu > summary").click()
        page.locator('#column-choices input[value="size"]').check()
        settle(page)
        shown_size = page.evaluate("getComputedStyle(document.querySelector('#rows td.col-size')).display")
        check("the Columns menu shows a hidden column and keeps the choice in the URL",
              facets["sizeHidden"] and shown_size != "none" and "cols=" in page.url, page.url[-90:])
        page.click("#reset")
        settle(page)
        check("reset restores the default columns", "cols=" not in page.url, page.url[-90:])

        # --- UI audit phase 5 (#1304): list, grid, binder and matrix share one filtered row set ---
        views = browser.new_page(viewport={"width": 1440, "height": 900})
        base = url.split("?", 1)[0].split("#", 1)[0]
        views.goto(base + "?q=jungle&view=grid")
        views.wait_for_selector(".view-group")
        grid = views.evaluate("""() => {
          const rows = new Map(Object.values(self.SNOREDEX_ROWS).flat().map((r) => [r.rowId, r]));
          return [...document.querySelectorAll('.view-group')].map((group) => ({
            title: group.querySelector('h3').textContent,
            languages: [...group.querySelectorAll('.view-tile')].map((tile) =>
              rows.get(new URL(tile.href).pathname.split('/').at(-2)).languageLabel),
          }));
        }""")
        titles = [group["title"] for group in grid]
        jungle = [t for t in titles if "Jungle 11/64" in t]
        check("the grid groups each card by 1st Edition, Unlimited and Error, in that order",
              jungle == ["Snorlax · Jungle 11/64 · 1st Edition", "Snorlax · Jungle 11/64 · Unlimited",
                         "Snorlax · Jungle 11/64 · Error"], str(titles))
        # Codex finding on #1309: printings sharing image and finish must still read apart (sv2a 143 ZH-T).
        views.goto(base + "?q=143%2F165&view=grid")
        views.wait_for_selector(".view-tile")
        twins = views.evaluate("""() => [...document.querySelectorAll('.view-tile')]
          .filter((tile) => tile.getAttribute('aria-label').includes('Chinese (Traditional)'))
          .map((tile) => [tile.getAttribute('aria-label'), tile.querySelector('.view-caption').textContent])""")
        check("grid tiles of one card and language read apart by pattern and marking",
              len(twins) >= 2 and len({label for label, _ in twins}) == len(twins)
              and len({caption for _, caption in twins}) == len(twins), str(twins))
        views.goto(base + "?q=jungle&view=grid")
        views.wait_for_selector(".view-group")
        check("every grid group lists its languages in the owner order",
              all(in_owner_order(group["languages"]) for group in grid), str(grid[:3]))
        views.click('.view-switch button[data-view="matrix"]')
        header = views.locator(".matrix thead th").all_inner_texts()[1:]
        # Codex finding on #1309: SM-P 1 also matched no. 297 by substring; a cell lists exactly its own count.
        views.goto(base + "?q=sm-p&view=matrix")
        views.wait_for_selector(".matrix-hit")
        hit = views.locator(".matrix-hit").first
        hit_language = hit.get_attribute("data-language")
        hit_count = int(hit.inner_text())
        hit.click()
        settle(views)
        listed = views.evaluate("""() => [...document.querySelectorAll('#rows tr:not(.yearsep) .col-language')]
          .map((cell) => cell.textContent)""")
        code_order = ["JA", "EN", "DE", "IT", "FR", "ES", "ES-LA", "PT", "KO", "ZH-T", "ZH-S", "TH", "ID", "RU", "PL", "NL"]
        check("matrix columns follow the owner language order and a number lists exactly its printings",
              [c for c in code_order if c in header] == header and "view=" not in views.url
              and len(listed) == hit_count and set(listed) == {hit_language}, f"{header} {listed} {views.url[-80:]}")
        # Codex finding on #1309: other active filters stay; LC 64/110 EN non-holo counts 1, not 2.
        check_phone_matrix(views, base)
        views.goto(base + "?setCode=LC&finish=non-holo&view=matrix")
        views.wait_for_selector(".matrix-hit")
        kept_hit = views.locator('.matrix-hit[data-language="English"]').first
        kept_count = int(kept_hit.inner_text())
        kept_hit.click()
        settle(views)
        kept_rows = views.locator("#rows tr:not(.yearsep) .col-language").count()
        check("a matrix drill-down keeps the other active filters",
              kept_rows == kept_count < sum(item["localSetCode"] == "LC" and item["localizationId"] == "LOCALIZATION:WEST:en"
                                            for item in CANONICAL_ITEMS) and "finish=non-holo" in views.url, f"{kept_rows} vs {kept_count}")
        views.set_viewport_size({"width": 1440, "height": 900})
        views.goto(base + "?view=binder")
        views.wait_for_selector(".binder-page")
        views.click('button[data-preset="4"]')
        slots = views.evaluate("document.querySelectorAll('.binder-page')[0].children.length")
        views.fill("#binder-rows", "2")
        views.fill("#binder-cols", "6")
        views.select_option("#binder-fill", "row")
        settle(views)
        free = views.evaluate("document.querySelectorAll('.binder-page')[0].children.length")
        check("the binder offers 3×3 to 5×5 presets, free rows and columns and a fill order",
              slots == 16 and free == 12 and "view=binder" in views.url, f"preset={slots} free={free}")
        # Codex finding on #1309: a spread with empty slots must keep its controls while they are edited.
        views.goto(base + "?q=hungry&view=binder")
        views.wait_for_selector(".binder-page")
        views.fill("#binder-rows", "2")
        views.locator("#binder-cols").focus()
        kept = views.evaluate("document.activeElement && document.activeElement.id")
        check("editing a sparse binder keeps keyboard focus in its controls", kept == "binder-cols", str(kept))
        views.goto(base + "?view=grid")
        views.wait_for_selector(".view-group")
        # Codex finding on #1309: without table headers the views keep a sort control at every width.
        views.select_option("#mobile-sort-key", "name")
        settle(views)
        check("grid, binder and matrix keep a sort control above the phone breakpoint",
              views.locator("#collection-mobile-sort").is_visible() and "sort=name" in views.url, views.url[-60:])
        check("another collection view does not build an inactive list",
              views.locator("#rows .rowmore").count() == 0)
        views.emulate_media(media="print")
        views.evaluate("window.dispatchEvent(new Event('beforeprint'))")
        printed = views.evaluate("getComputedStyle(document.querySelector('#collection-table-frame')).display")
        printed_rows = views.locator("#rows .rowmore").count()
        views.evaluate("window.dispatchEvent(new Event('afterprint'))")
        views.emulate_media(media="screen")
        check("printing another view builds and then clears the filtered list",
              printed != "none" and printed_rows > 0 and views.locator("#rows .rowmore").count() == 0,
              f"{printed}, {printed_rows} rows in print")
        views.close()

        # --- UI audit phase 6 (#1304): identity, latest owner photo, designed placeholders ---
        identity = page.evaluate("""() => ({
          word: document.querySelector('.site-bar h1.wordmark')?.textContent.replace(/ +/g, ' ').trim(),
          latest: document.querySelector('.masthead a.latest')?.getAttribute('href'),
          photo: document.querySelector('.masthead a.latest img')?.getAttribute('src'),
        })""")
        page.locator('.site-menu a[href="about/"]').focus()
        page.keyboard.press("Shift+Tab")  # keyboard modality, so :focus-visible applies as for a reader
        focus_ring = page.evaluate("""() => ({
          visible: document.activeElement.matches(':focus-visible'),
          ring: getComputedStyle(document.activeElement).outlineColor,
          band: getComputedStyle(document.querySelector('.site-bar')).backgroundColor,
        })""")
        page.evaluate("document.activeElement.blur()")
        check("keyboard focus in the petrol bar stands out (WCAG 2.2 non-text contrast 3:1)",
              focus_ring["visible"] and contrast_ratio(focus_ring["ring"], focus_ring["band"]) >= 3, str(focus_ring))
        check("the page head carries the wordmark and links the newest owner photo to its card page",
              (identity["word"] or "").startswith("ZzSnoredex") and (identity["latest"] or "").startswith("cards/item-")
              and (identity["photo"] or "").startswith(("images/previews/SPEC-", "images/gallery/")), str(identity))
        gallery_view = browser.new_page()
        bare = page_with_rows(INDEX.read_text(encoding="utf-8"), [dict(read_rows(ROOT)[0], image=None)])
        gallery_view.route("**/index.html?view=grid", lambda route: route.fulfill(content_type="text/html", body=bare))
        gallery_view.goto(origin + "/index.html?view=grid")
        gallery_view.wait_for_selector(".view-tile")
        stand_in = gallery_view.evaluate("""() => {
          const box = document.querySelector('.view-tile .view-placeholder');
          return box ? [...box.children].map((child) => child.textContent) : null;
        }""")
        gallery_view.close()
        check("a collection card without an image names its code, number and language",
              bool(stand_in) and len(stand_in) == 3 and stand_in[0] and stand_in[2] == "No image yet", str(stand_in))

        # --- UI audit phase 4 (#1304): one card detail view ---
        card_href = page.locator("#rows tr:not(.yearsep) .col-card a.card-link").first.get_attribute("href")
        detail = browser.new_page()
        detail.goto(url.split("?", 1)[0].split("#", 1)[0].rsplit("/", 1)[0]
                    + "/cards/item-b1542cca-9f6c-5862-be65-b18d4e791919/")
        card_view = detail.evaluate("""() => ({
          title: document.querySelector('main h1').textContent, tab: document.title,
          terms: [...document.querySelectorAll('#card-facts dt')].map((dt) => dt.textContent),
          siblings: [...document.querySelectorAll('#card-siblings li')].map((li) => li.textContent),
          current: document.querySelector('#card-siblings li[aria-current="page"]')?.textContent,
          links: document.querySelectorAll('#card-siblings a[href^="../../cards/item-"]').length,
        })""")
        # #1517: a local name that differs from the English one carries the English name with it.
        detail.goto(detail.url.replace("item-b1542cca-9f6c-5862-be65-b18d4e791919",
                                       "item-304c80bb-14b9-49e2-8c07-9c36ccccd426"))
        local_view = detail.evaluate("""() => ({title: document.querySelector('main h1').textContent,
          tab: document.title, alt: document.querySelector('#card-photo').alt})""")
        check("a Japanese printing's card page also names the card in English",
              local_view["title"].startswith("ハリマロン (Chespin) · ")
              and local_view["tab"].startswith("Chespin 148 · ")
              and local_view["alt"] == "Card front: ハリマロン (Chespin)", str(local_view))
        check("an English printing's card page names the card once",
              card_view["title"].startswith("Snorlax · ") and card_view["title"].count("Snorlax") == 1
              and card_view["tab"] == "Snorlax 11/64 · Jungle · English · Unlimited · Holo", str(card_view["title"]))
        detail.close()
        order = ["Set", "Code / number", "Language", "Release", "Edition", "Finish", "Foil pattern",
                 "Rarity", "Artist", "Stamp / marking", "Distribution", "Card size", "Evidence status"]
        check("the table's card name opens the card page",
              (card_href or "").startswith("cards/item-"), str(card_href))
        check("the card page lists its facts in the shared order and links the other printings of the card",
              card_view["terms"] == [t for t in order if t in card_view["terms"]]
              and {"Release", "Rarity", "Evidence status"} <= set(card_view["terms"])
              and card_view["current"] == "English · Unlimited · Holo"
              and any(label.startswith("German") for label in card_view["siblings"])
              and card_view["links"] == len(card_view["siblings"]) - 1, str(card_view))
        for scheme in ("light", "dark"):
            theme_context = browser.new_context(color_scheme=scheme)
            theme_context.add_init_script("""
              window.__snoredexThemeAtFirstFrame = new Promise((resolve) => {
                requestAnimationFrame(() => resolve(getComputedStyle(document.documentElement).colorScheme));
              });
            """)
            theme_page = theme_context.new_page()
            theme_page.goto(url)
            theme_page.wait_for_selector("#rows tr")
            first_frame_theme = theme_page.evaluate("window.__snoredexThemeAtFirstFrame")
            # Chips and treatment badges exist only once a filter narrows the table, and the
            # language filters live in a collapsed disclosure.
            theme_page.eval_on_selector_all("details", "els => els.forEach(d => d.open = true)")
            theme_page.fill("#f-q", "holo")
            settle(theme_page)
            theme_metrics = theme_page.evaluate("""() => {
              const primary = getComputedStyle(document.querySelector('button.ghost'));
              const control = getComputedStyle(document.querySelector('.field select'));
              const panel = getComputedStyle(document.querySelector('.controls'));
              const language = getComputedStyle(document.querySelector('td.col-language'));
              const body = getComputedStyle(document.body);
              return {
                colorScheme: getComputedStyle(document.documentElement).colorScheme,
                primaryForeground: primary.color,
                primaryBackground: primary.backgroundColor,
                controlBorder: control.borderTopColor,
                panelBackground: panel.backgroundColor,
                languageForeground: language.color,
                bodyBackground: body.backgroundColor,
              };
            }""")
            check(f"{scheme} mode follows the initial system preference before first paint",
                  first_frame_theme == scheme
                  and theme_metrics["colorScheme"] == scheme,
                  f"firstFrame={first_frame_theme} metrics={theme_metrics}")
            check(f"{scheme} mode meets representative WCAG contrast thresholds",
                  contrast_ratio(theme_metrics["primaryForeground"],
                                 theme_metrics["primaryBackground"]) >= 4.5
                  and contrast_ratio(theme_metrics["controlBorder"],
                                     theme_metrics["panelBackground"]) >= 3
                  and contrast_ratio(theme_metrics["languageForeground"],
                                     theme_metrics["bodyBackground"]) >= 4.5,
                  str(theme_metrics))
            # The representative sample above is a smoke test; #43 asks for the whole interface.
            # Exercise the reserved treatment style even when no active item uses it.
            theme_page.evaluate("""() => {
              if (!document.querySelector('.pill.not-applicable')) {
                document.querySelector('#rows .col-finish').insertAdjacentHTML(
                  'beforeend', '<span class="pill not-applicable">not applicable</span>');
              }
            }""")
            about_page = theme_context.new_page()
            about_page.goto(origin + "/about/")
            surfaces = theme_page.evaluate(MEASURE_SURFACES, THEME_SURFACES) + about_page.evaluate(MEASURE_SURFACES, ABOUT_SURFACES)
            about_page.close()
            surface_failures = []
            for surface, (label, _selector, _property, _mode, threshold) in zip(
                    surfaces, THEME_SURFACES + ABOUT_SURFACES):
                if surface.get("missing"):
                    surface_failures.append(f"{label}: not rendered")
                    continue
                ratio = contrast_ratio(surface["value"], surface["against"])
                if ratio < threshold:
                    surface_failures.append(
                        f"{label}: {ratio:.2f}:1 needs {threshold}:1 "
                        f"({surface['value']} on {surface['against']})")
            check(f"every {scheme}-mode surface meets its WCAG 2.2 AA contrast threshold",
                  not surface_failures,
                  f"{len(surface_failures)}/{len(surfaces)} failing: "
                  f"{'; '.join(surface_failures[:6])}")

            theme_page.fill("#f-q", "")
            settle(theme_page)
            focus_target = theme_page.locator("#rows .rowmore").nth(20)
            focus_target.focus()
            focus_geometry = focus_target.evaluate("""element => {
              const box = element.getBoundingClientRect();
              return {focused: document.activeElement === element,
                      visible: box.top >= 0 && box.bottom <= innerHeight};
            }""")
            check(f"keyboard focus in the table is visible in {scheme} mode",
                  focus_geometry["focused"] and focus_geometry["visible"], str(focus_geometry))
            theme_page.emulate_media(color_scheme="dark" if scheme == "light" else "light")
            check("system preference changes apply to an open page",
                  theme_page.evaluate("getComputedStyle(document.documentElement).colorScheme") != scheme)
            theme_context.close()

        # Sort affordances must render as glyphs, not as the literal CSS escape text. A
        # double-escaped content string printed "\\2195" in every heading and passed every
        # functional assertion, so this is checked explicitly.
        indicator = page.evaluate(
            "() => getComputedStyle(document.querySelector('th[data-key=\"name\"] button.sort'),"
            "'::after').content")
        check("sort indicators render as arrow glyphs, not literal escapes",
              "2195" not in indicator and "2191" not in indicator, f"content={indicator}")

        # Rows must not blow up from text wrapping. With every column squeezed into the page
        # shell, cells wrapped to six lines and rows reached 173px; nowrap plus a scrolling
        # wrapper fixed it. The budget allows a 64px thumbnail plus a two-line variant cell.
        max_row = page.evaluate(
            "() => Math.max(...[...document.querySelectorAll('#rows tr:not(.yearsep)')]"
            ".map(r => r.getBoundingClientRect().height))")
        check("table rows do not blow up from text wrapping", max_row <= 120,
              f"tallest row {max_row}px")

        # The site used to clamp every monitor to a 1,200px content shell while the table itself
        # needed 3,711px. A wide display must now be used, and the compact column treatment should
        # fit the complete matrix at 2560px without manufacturing a horizontal-scroll problem.
        page.set_viewport_size({"width": 2560, "height": 1000})
        wide_layout = page.evaluate("""() => {
          const wrap = document.querySelector('.wrap');
          const scroller = document.querySelector('#collection-table-scroll');
          return {
            wrap: Math.round(wrap.getBoundingClientRect().width),
            overflow: scroller.scrollWidth - scroller.clientWidth,
          };
        }""")
        check("wide monitors use the available viewport width", wide_layout["wrap"] >= 2500,
              f"content shell is only {wide_layout['wrap']}px at a 2560px viewport")
        check("the complete collection matrix fits a 2560px viewport",
              wide_layout["overflow"] <= 1,
              f"overflow={wide_layout['overflow']}")
        spare = page.evaluate("""() => {
          const cells = [...document.querySelectorAll('#rows .cell-clip')].filter((cell) => cell.clientWidth);
          return {
            short: ['edition', 'finish'].map((name) =>
              Math.round(document.querySelector('#collection-table th.col-' + name).getBoundingClientRect().width)),
            cut: cells.filter((cell) => cell.scrollWidth > cell.clientWidth + 1).length / cells.length,
          };
        }""")
        check("a wide table gives its spare width to the columns that would cut their text",
              max(spare["short"]) <= 130 and spare["cut"] < .01, str(spare))

        page.set_viewport_size({"width": 3072, "height": 1200})
        settle(page)
        clipping = page.evaluate("""() => {
          const cells = [...document.querySelectorAll('.cell-clip')].map((cell) => {
            const parent = cell.parentElement;
            const style = getComputedStyle(parent);
            const available = parent.clientWidth - parseFloat(style.paddingLeft)
              - parseFloat(style.paddingRight);
            const clipped = cell.scrollWidth > cell.clientWidth + 1;
            return {
              clipped,
              avoidable: clipped && available >= cell.scrollWidth - 1,
              ratio: cell.scrollWidth ? cell.clientWidth / cell.scrollWidth : 1,
              disclosed: cell.dataset.clipped === 'true'
                && cell.getAttribute('role') === 'button'
                && cell.tabIndex === 0,
            };
          });
          return {
            clipped: cells.filter((cell) => cell.clipped).length,
            avoidable: cells.filter((cell) => cell.avoidable).length,
            underHalf: cells.filter((cell) => cell.clipped && cell.ratio < .5).length,
            undisclosed: cells.filter((cell) => cell.clipped && !cell.disclosed).length,
          };
        }""")
        # Bound clipping density rather than a tally tied to the retired 204-row table.
        check("wide cells use allocated table width instead of avoidably clipping",
              clipping["avoidable"] == 0 and clipping["clipped"] / EXPECTED_ROWS < 1.25,
              str(clipping))
        check("severely clipped values are reduced and expose a disclosure control",
              clipping["underHalf"] < 60 and clipping["undisclosed"] == 0,
              str(clipping))

        disclosure = page.locator('.cell-clip[data-clipped="true"]').first
        collapsed_height = disclosure.evaluate("element => element.getBoundingClientRect().height")
        disclosure.focus()
        disclosure.press("Enter")
        expanded_state = disclosure.evaluate("""element => ({
          expanded: element.getAttribute('aria-expanded'),
          whiteSpace: getComputedStyle(element).whiteSpace,
          height: element.getBoundingClientRect().height,
          label: element.getAttribute('aria-label'),
        })""")
        disclosure.press("Escape")
        check("clipped values expand and collapse from the keyboard",
              expanded_state["expanded"] == "true"
              and expanded_state["whiteSpace"] == "normal"
              and expanded_state["height"] > collapsed_height
              and "Hide full value" in expanded_state["label"]
              and disclosure.get_attribute("aria-expanded") == "false",
              f"collapsed={collapsed_height} expanded={expanded_state}")

        page.set_viewport_size({"width": 1280, "height": 900})
        scroller = page.locator("#collection-table-scroll")
        scroller.focus()
        scroller.press("ArrowRight")
        page.wait_for_function("() => document.querySelector('#collection-table-scroll').scrollLeft > 0", timeout=2000)
        check("native table overflow is keyboard-scrollable",
              scroller.evaluate("element => element.scrollLeft") > 0)
        gaps = scroller.evaluate("""element => {
          element.scrollLeft = element.scrollWidth;
          const cells = [...element.querySelector("#rows tr:not(.yearsep)").cells].slice(0, 5).map(cell => cell.getBoundingClientRect());
          return cells.slice(1).map((cell, index) => Math.round(cell.left - cells[index].right));
        }""")
        check("pinned columns stand side by side when the table is scrolled sideways", gaps == [0, 0, 0, 0], str(gaps))
        scroller.evaluate("element => { element.scrollLeft = 0; }")

        # A responsive thumbnail uses a smaller rendition without reducing the enlarged preview.
        image_trigger = page.locator(".card-preview-trigger:has(img[srcset])").first
        image_trigger.scroll_into_view_if_needed()
        image_trigger.locator("img").evaluate("img => img.decode()")
        image_trigger.hover()
        image_sizes = image_trigger.evaluate("""trigger => {
          const image = trigger.querySelector("img");
          const preview = document.querySelector(".card-preview img");
          return {
            thumbnail: image.currentSrc,
            first: new URL(image.srcset.split(" ")[0], location.href).href,
            preview: preview.src,
            full: new URL(trigger.dataset.previewSrc, location.href).href
          };
        }""")
        check("a desktop thumbnail selects its small rendition and opens the full preview",
              image_sizes["thumbnail"] == image_sizes["first"]
              and image_sizes["preview"] == image_sizes["full"]
              and image_sizes["thumbnail"] != image_sizes["preview"], str(image_sizes))
        reserved = page.locator("#rows td.img img").evaluate_all(
            "images => images.every(image => image.getAttribute('width') > 0 && image.getAttribute('height') > 0)")
        check("table thumbnails reserve their space before they load", reserved)
        settle(page)
        preview_geometry = page.evaluate("""() => {
          const trigger = document.querySelector('.card-preview-trigger[aria-expanded="true"]').getBoundingClientRect();
          const preview = document.querySelector('.card-preview');
          const box = preview.getBoundingClientRect();
          return {hidden: preview.hidden, triggerWidth: trigger.width, previewWidth: box.width};
        }""")
        check("hovering a card thumbnail opens a substantially larger preview",
              not preview_geometry["hidden"]
              and preview_geometry["previewWidth"] >= preview_geometry["triggerWidth"] * 4,
              str(preview_geometry))
        page.keyboard.press("Escape")
        check("the enlarged card preview closes with Escape",
              page.locator(".card-preview").evaluate("element => element.hidden"),
              "preview remained open")
        image_trigger.click()  # pins the preview; fill() below types without clicking
        pinned_open = not page.locator(".card-preview").evaluate("element => element.hidden")
        page.fill("#f-q", "no-such-card-zzz")
        settle(page)
        check("a pinned card preview closes when filtering removes its row",
              pinned_open and page.locator(".card-preview").evaluate("element => element.hidden"),
              "preview stayed open over a row that no longer exists")
        page.fill("#f-q", "")
        settle(page)

        count_text = page.text_content("#count")
        check("shown/total count is displayed", str(EXPECTED_ROWS) in (count_text or ""), count_text or "")
        count_status = page.evaluate("""() => {
          const count = document.querySelector('#count');
          return {role: count.getAttribute('role'), live: count.getAttribute('aria-live'),
                  atomic: count.getAttribute('aria-atomic')};
        }""")
        check("filter result count is announced to assistive technology",
              count_status == {"role": "status", "live": "polite", "atomic": "true"},
              str(count_status))

        # The expected values come from the catalogue: a corrected date or a new photo is no page fault.
        shown = {row["rowId"]: row for row in read_rows(ROOT)}
        check("every documented printing is one table row with its own release date",
              shown.keys() == {item["itemId"] for item in CANONICAL_ITEMS}
              and all((shown[item["itemId"]]["dateSort"] if item["releaseDate"] else None) == item["releaseDate"]
                      for item in CANONICAL_ITEMS if len(item["releaseDate"] or "") in (0, 10)))
        dated = next(row for row in shown.values() if row["dateStatus"] == "exact" and row["dateSource"])
        page.fill("#f-q", f"{dated['setCode']} {dated['number'] or ''} {dated['languageLabel']}")
        settle(page)
        dated_row = page.locator("#rows tr:not(.yearsep)", has=page.locator(f'.rowmore[data-row-id="{dated["rowId"]}"]'))
        date_cell = dated_row.locator(".col-release").text_content()
        dated_row.locator("button.rowmore").click()
        release_link = page.locator("#rows .rowdetail .release-source")
        check("sourced release dates link to the reviewed source page from the row details",
              date_cell == dated["dateDisplay"] and release_link.first.get_attribute("href") == dated["dateSource"]["url"],
              f"{dated['rowId']}: date={date_cell} links={release_link.count()}")
        dated_row.locator("button.rowmore").click()
        page.fill("#f-q", "")
        settle(page)

        # --- filtering ---
        page.fill("#f-q", "jungle")
        settle(page)
        filtered = page.eval_on_selector_all("#rows tr:not(.yearsep)", "els => els.length")
        check("global search filters rows", 0 < filtered < EXPECTED_ROWS, f"{filtered} rows for 'jungle'")

        page.fill("#f-q", "")
        settle(page)

        # --- Set column: the printed code; the Set filter groups one set across languages (#577) ---
        coded = next(row for row in shown.values() if row["baseSetCode"] and row["cardmarketSetCodes"]
                     and len({row["printedSetCode"], row["baseSetCode"], *row["cardmarketSetCodes"]}) == 3)
        groups = {}
        for row in shown.values():
            groups.setdefault(row["setGroup"], []).append(row)
        group, members = next((key, rows) for key, rows in groups.items() if key and all(
            key != row["setCode"] for row in rows) and len({row["setCode"] for row in rows}) > 1)
        options = page.eval_on_selector_all("#f-setCode input", "els => els.map((e) => e.value)")
        check("the Set filter offers the cross-language base code instead of each legacy code",
              group in options and not {row["setCode"] for row in members} & set(options), f"{group} {options}")
        page.fill("#f-q", f"{coded['setCode']} {coded['number'] or ''}")
        settle(page)
        coded_row = page.locator("#rows tr:not(.yearsep)", has=page.locator(f'.rowmore[data-row-id="{coded["rowId"]}"]'))
        cell = coded_row.locator("td.col-set")
        check("the Set cell shows the printed code; the set name stays in the Expansion column only",
              cell.text_content() == coded["printedSetCode"], cell.inner_html())
        coded_row.locator("button.rowmore").click()
        detail = page.locator("#rows .rowdetail").first.text_content() or ""
        check("the row details name the printed, base and Cardmarket codes",
              f"{coded['printedSetCode']} (printed)" in detail and coded["baseSetCode"] in detail
              and all(code in detail for code in coded["cardmarketSetCodes"]), detail[:300])
        coded_row.locator("button.rowmore").click()
        page.fill("#f-q", "")
        settle(page)

        # --- UI audit 2026-12-01 (D1): Info sits past the right edge, so the reader has scrolled
        # sideways to reach it; the opened details must still start inside the visible table. ---
        check("a wide table tells the reader more columns are off to the side",
              page.evaluate("() => !document.querySelector('#scroll-hint').hidden"), "scroll hint hidden")
        page.evaluate("document.querySelector('#collection-table-scroll').scrollLeft = 99999")
        page.locator("#rows tr:not(.yearsep) button.rowmore").nth(4).click()
        settle(page)
        placed = page.evaluate("""() => {
          const wrap = document.querySelector('#collection-table-scroll').getBoundingClientRect();
          const list = document.querySelector('#rows tr.rowdetail:not([hidden]) .rowdetail-list').getBoundingClientRect();
          return {wrapLeft: wrap.left, wrapRight: wrap.right, listLeft: list.left};
        }""")
        check("row details opened from a sideways-scrolled table start in view",
              placed["wrapLeft"] - 1 <= placed["listLeft"] < placed["wrapRight"] - 100, str(placed))
        page.locator("#rows tr:not(.yearsep) button.rowmore").nth(4).click()
        page.evaluate("document.querySelector('#collection-table-scroll').scrollLeft = 0")

        required_filters = [
            "dateStatus", "setCode", "setName", "edition", "language", "rarity", "artist", "finish", "pattern", "marking",
            "markingRole", "size", "distribution", "evidence",
        ]
        missing_filters = [
            field for field in required_filters if page.locator("#f-" + field).count() != 1
        ]
        check("every semantic field has a dedicated filter", not missing_filters,
              f"missing controls: {missing_filters}")

        finish_options = page.eval_on_selector_all(
            "#f-finish .facet-option",
            "els => els.map(e => [e.querySelector('input').value, e.querySelector('.facet-label').textContent])")
        check("public finish filter exposes one Reverse Holo family",
              ["reverse-holo", "Reverse Holo"] in finish_options
              and not any(value == "mirror-holo" or label == "Mirror Holo"
                          for value, label in finish_options),
              f"finish options: {finish_options}")
        technical_mirror_rows = page.evaluate("""() => Object.values(self.SNOREDEX_ROWS).flat().filter(r => r.technicalFinishes.includes('mirror-holo'))""")
        # The property, not the tally. This asserted `== 4` and broke the moment TCGdex began
        # reporting a mirror finish for SV-P/ID 117 Indonesian — genuine new evidence, arriving at a
        # check that treated the then-current count as the specification. Nothing about the
        # behaviour had moved: all six rows kept the technical value and presented Reverse Holo.
        # The named sets stay pinned, because losing *those* would be the real regression.
        mirror_row_ids = {row["rowId"] for row in technical_mirror_rows}
        known_mirror_rows = {item["itemId"] for item in CANONICAL_ITEMS
                             if item["finish"] == "mirror-holo"}
        check("technical mirror-holo evidence remains in the embedded audit projection",
              known_mirror_rows <= mirror_row_ids
              and all("reverse-holo" in row["finishes"] and "mirror-holo" not in row["finishes"]
                      for row in technical_mirror_rows),
              f"missing={sorted(known_mirror_rows - mirror_row_ids)}; "
              f"technical mirror rows: {[(r['rowId'], r['finishes']) for r in technical_mirror_rows]}")

        choose(page, "finish", ["reverse-holo"])
        settle(page)
        visible_mirrors = page.eval_on_selector_all(
            "#rows .rowmore", "els => els.map(e => e.dataset.rowId)")
        check("Reverse Holo filter includes every canonical mirror printing",
              known_mirror_rows <= set(visible_mirrors),
              f"missing={sorted(known_mirror_rows - set(visible_mirrors))}")
        choose(page, "finish", [])
        settle(page)

        # Research closes approximate and month dates one by one, so a status may be gone from the data.
        by_status = {}
        for row in shown.values():
            by_status.setdefault(row["dateStatus"], set()).add(row["rowId"])
        wrong = []
        for status, expected in by_status.items():
            choose(page, "dateStatus", [status])
            settle(page)
            if set(page.eval_on_selector_all("#rows .rowmore", "els => els.map((e) => e.dataset.rowId)")) != expected:
                wrong.append(status)
        check("the release status filter lists exactly the rows of each status", not wrong, str(wrong))
        choose(page, "dateStatus", [])
        settle(page)

        page.fill("#f-q", "hungry snorlax")
        settle(page)
        named = page.eval_on_selector_all("#rows tr:not(.yearsep)", "els => els.length")
        check("card names are found by search; Card and Collector number have no facet",
              0 < named < EXPECTED_ROWS and page.locator("#f-name, #f-number").count() == 0,
              f"{named} rows for 'hungry snorlax'")
        page.fill("#f-q", "")
        settle(page)

        choose(page, "language", ["Japanese"])
        settle(page)
        check("language filter selects exact language", page.locator("#rows .col-language").count() > 0
              and all(t == "Japanese" for t in page.locator("#rows .col-language").all_text_contents()))
        choose(page, "language", [])
        for query in ("lang=JA:1", "langMin=1", "variantName=WEST", "unknown=1", "language=Unknown",
                      "sort=language:wrong", "language=Japanese&unknown=1", "yearFrom=0000", "view=carousel"):
            page.goto(url.split("?", 1)[0].split("#", 1)[0] + "?" + query)
            page.wait_for_selector("#rows .col-language")
            check("invalid link resets: " + query, "?" not in page.url
                  and page.locator("#rows .rowmore").count() == EXPECTED_ROWS)
        page.goto(url.split("?", 1)[0].split("#", 1)[0] + "?language=Japanese~German&sort=language:d")
        page.wait_for_selector("#rows .col-language")
        check("valid multi-language link restores selection",
              set(page.locator("#rows .col-language").all_text_contents()) == {"Japanese", "German"})
        page.goto(url.split("?", 1)[0].split("#", 1)[0] + "?language=Japanese&q=zzzznotacard")
        page.wait_for_selector("#rows .empty")
        check("valid empty filter retains URL", "language=Japanese" in page.url)
        page.goto(url.split("?", 1)[0].split("#", 1)[0])
        page.wait_for_selector("#rows .col-language")
        page.locator("#collection-table").scroll_into_view_if_needed()
        evidence_trigger = page.locator(".lang-evidence-trigger").first
        evidence_label = evidence_trigger.get_attribute("aria-label") or ""
        evidence_trigger.focus()
        evidence_trigger.press("Enter")
        settle(page)
        evidence_popover = page.evaluate("""() => {
          const popover = document.querySelector('#collection-language-evidence');
          const trigger = document.querySelector('.lang-evidence-trigger[aria-expanded="true"]');
          return {hidden: popover.hidden, text: popover.textContent,
                  describedBy: trigger && trigger.getAttribute('aria-describedby')};
        }""")
        check("language evidence opens from a keyboard/touch-capable control",
              not evidence_popover["hidden"]
              and evidence_label.split(" — ", 1)[-1] in evidence_popover["text"]
              and evidence_popover["describedBy"] == "collection-language-evidence",
              str(evidence_popover))
        page.keyboard.press("Escape")
        check("language evidence detail closes with Escape",
              page.locator("#collection-language-evidence").evaluate("element => element.hidden"),
              "language evidence popover remained open")

        # --- no-results state ---
        page.fill("#f-q", "zzzzzznotacard")
        settle(page)
        check("no-results state appears", page.locator("#rows .empty").count() == 1,
              "expected a single empty-state cell")
        page.fill("#f-q", "")
        settle(page)

        # --- sorting ---
        check_default_order(page)
        page.click('th[data-key="number"] button.sort')
        settle(page)
        aria = page.get_attribute('th[data-key="number"]', "aria-sort")
        check("sorting sets aria-sort", aria == "ascending", f"aria-sort={aria}")

        numbers = page.eval_on_selector_all(
            "#rows tr:not(.yearsep) .col-number", "els => els.map(e => e.textContent)")
        numeric = [n for n in numbers if n.isdigit()]
        check("collector numbers sort naturally, not lexicographically",
              numeric == sorted(numeric, key=int),
              f"first 12: {numeric[:12]}")

        # Year separators must not survive a non-chronological sort.
        seps = page.eval_on_selector_all("#rows tr.yearsep", "els => els.length")
        check("year headings are hidden outside chronological order", seps == 0,
              f"{seps} year separator rows while sorted by collector number")

        page.click('th[data-key="language"] button.sort')
        language_values = page.locator("#rows .col-language").all_text_contents()
        check("language sorts in the owner order", in_owner_order(language_values))

        page.click('th[data-key="release"] button.sort')
        settle(page)
        seps = page.eval_on_selector_all("#rows tr.yearsep", "els => els.length")
        check("year headings return under release sort", seps > 0, f"{seps} separators")

        page.eval_on_selector_all("details", "els => els.forEach(d => d.open = true)")
        # --- URL round-trip ---
        choose(page, "edition", ["1st Edition"])
        page.click('th[data-key="name"] button.sort')
        settle(page)
        identity_mismatches = page.evaluate("""() => {
          const rows = new Map(Object.values(self.SNOREDEX_ROWS).flat()
            .map(row => [row.rowId, row]));
          return [...document.querySelectorAll('#rows tr:not(.yearsep)')].filter(element => {
            const row = rows.get(element.querySelector('.rowmore').dataset.rowId);
            return !row || element.querySelector('.col-card').textContent !== row.name
              || element.querySelector('.col-number').textContent !== (row.number || '—')
              || element.querySelector('.col-language').textContent !== row.languageLabel;
          }).length;
        }""")
        check("filtered and sorted rows keep their correction and language evidence identity",
              identity_mismatches == 0 and page.locator('#rows .rowmore').count() > 0,
              f"{identity_mismatches} mismatched rows")
        before = page.eval_on_selector_all("#rows tr:not(.yearsep)", "els => els.length")
        shared_url = page.url
        check("filter state is written to the URL", "edition=" in shared_url, shared_url[-80:])

        page2 = browser.new_page()
        page2.goto(shared_url)
        page2.wait_for_selector("#rows tr")
        page2.eval_on_selector_all("details.morefilters", "els => els.forEach(d => d.open = true)")
        after = page2.eval_on_selector_all("#rows tr:not(.yearsep)", "els => els.length")
        check("URL state restores the same filtered view", before == after,
              f"{before} rows before, {after} after reload")
        page2.close()

        # --- reset ---
        page.click("#reset")
        settle(page)
        reset_rows = page.eval_on_selector_all("#rows tr:not(.yearsep)", "els => els.length")
        check("reset restores the unfiltered chronological view", reset_rows == EXPECTED_ROWS,
              f"{reset_rows} rows after reset")

        # --- correction links are stable, one per row ---
        links = page.evaluate("""() => Object.values(self.SNOREDEX_ROWS).flat()
          .map((row) => row.correctionUrl).filter(Boolean)""")
        check("exactly one correction link per row", len(links) == EXPECTED_ROWS, f"{len(links)} links")
        page.locator("#rows tr:not(.yearsep) button.rowmore").first.click()
        detail_link = page.evaluate("""() => {
          const button = document.querySelector('#rows .rowmore');
          const row = Object.values(self.SNOREDEX_ROWS).flat()
            .find((entry) => entry.rowId === button.dataset.rowId);
          const link = document.querySelector('#rows .rowdetail .correction-link');
          return link && link.getAttribute('href') === row.correctionUrl;
        }""")
        page.locator("#rows tr:not(.yearsep) button.rowmore").first.click()
        check("the row details carry that row's correction link", detail_link, "missing or mismatched")
        # Links now deep-link into the generated issue form (#20) with the row identity in
        # query parameters, rather than pasting a prose body. Identity must still be the stable
        # rowId, never the rendered position.
        check("every correction link targets the correction issue form",
              all("template=printing-correction.yml" in href for href in links),
              "correction links must open the generated form")
        check("every correction link prefills the stable row id",
              all("row-id=" in href for href in links),
              "correction links must carry rowId, not the generated row number")

        # Short guidance links the authoritative contracts instead of duplicating them.
        about = browser.new_page()
        about.goto(origin + "/about/#contribute")
        contribute_text = " ".join((about.text_content("#contribute") or "").lower().split())
        contribute_links = about.eval_on_selector_all(
            "#contribute a", "els => els.map(e => e.getAttribute('href'))")
        check("correction guidance retains the positive-evidence boundary and domain links",
              "positive evidence" in contribute_text and "not proof of absence" in contribute_text
              and "never unavailable" in contribute_text
              and {BLOB + "CONTRIBUTING.md", BLOB + "METHODOLOGY.md#how-a-claim-becomes-a-fact",
                   "https://github.com/m4s-ai/snoredex-data/issues"} <= set(contribute_links), contribute_text)
        check("entries outside the confirmed table have a visible general correction route",
              about.locator('#contribute a[href="https://github.com/m4s-ai/snoredex-data/issues/new/choose"]').is_visible()
              and "blank_issues_enabled: true" in (ROOT / ".github/ISSUE_TEMPLATE/config.yml").read_text(encoding="utf-8"))
        about.close()

        # Native printing uses the current filter without building another document.
        page.fill("#f-q", "EXS")
        settle(page)
        page.evaluate("window.print = () => { window.__printRequested = true; }")
        page.get_by_role("button", name="Print filtered view").click()
        check("print action uses the browser on the current filtered view",
              page.evaluate("window.__printRequested === true")
              and page.locator("#rows tr:not(.yearsep)").count() == 2)

        # --- print smoke tests on both paper sizes ---
        # A4 is 794 CSS px at 96dpi, US Letter 816. Emulating print media and clamping the
        # viewport to the paper width is what catches a table that silently truncates on paper.
        PAPER = {"A4": 794, "Letter": 816}
        for paper, width in PAPER.items():
            page.emulate_media(media="print", color_scheme="dark")
            page.set_viewport_size({"width": width, "height": 1000})
            settle(page)
            overflow = page.evaluate(
                "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            check(f"collection page prints without horizontal overflow ({paper})",
                  overflow <= 1, f"overflow {overflow}px at {width}px")
            print_geometry = page.evaluate("""() => {
              const table = document.querySelector('#collection-table');
              const row = [...table.tBodies[0].rows].find((candidate) =>
                !candidate.classList.contains('yearsep'));
              const cells = [...row.cells].filter((cell) => getComputedStyle(cell).display !== 'none');
              const tableBox = table.getBoundingClientRect();
              const usedRight = Math.max(...cells.map((cell) => cell.getBoundingClientRect().right));
              const body = getComputedStyle(document.body);
              return {
                visibleColumns: cells.length,
                usedPercent: (usedRight - tableBox.left) / tableBox.width * 100,
                widths: cells.map((cell) => cell.getBoundingClientRect().width),
                rowHeight: row.getBoundingClientRect().height,
                bodyBackground: body.backgroundColor,
                bodyColor: body.color,
              };
            }""")
            check(f"collection print columns use the printable width ({paper})",
                  print_geometry["visibleColumns"] == 7
                  and print_geometry["usedPercent"] >= 98
                  and min(print_geometry["widths"]) >= 50
                  and print_geometry["rowHeight"] <= 80,
                  str(print_geometry))
            check(f"collection print remains light when screen theme is dark ({paper})",
                  print_geometry["bodyBackground"] == "rgb(255, 255, 255)"
                  and print_geometry["bodyColor"] == "rgb(0, 0, 0)",
                  str(print_geometry))

        # Adversarial fixture: future source text must remain text, never active markup or an
        # attribute breakout. This drives the generated page with the production JavaScript.
        scratch = Path(tempfile.mkdtemp(prefix="snoredex-site-test-"))
        hostile_root = scratch / "hostile"
        hostile_root.mkdir()
        shutil.copytree(ROOT / "site", hostile_root / "site")
        hostile_html = INDEX.read_text(encoding="utf-8")
        hostile_rows = read_rows(ROOT)
        payload = '<img id="xss-probe" src=x onerror="window.__snoredexXss=1">'
        hostile_rows[0]["name"] = payload
        hostile_rows[0]["image"] = 'x" onerror="window.__snoredexXss=1'
        hostile_html = page_with_rows(hostile_html, hostile_rows)
        (hostile_root / "index.html").write_text(hostile_html, encoding="utf-8", newline="\n")
        hostile_page = browser.new_page()
        hostile_page.goto((hostile_root / "index.html").as_uri())
        hostile_page.wait_for_selector("#rows tr")
        hostile_executed = hostile_page.evaluate("window.__snoredexXss === 1")
        hostile_markup = hostile_page.locator("#xss-probe").count()
        check("source-derived row values cannot inject DOM markup",
              not hostile_executed and hostile_markup == 0,
              f"executed={hostile_executed} injected_nodes={hostile_markup}")

        hostile_page.close()

        page.emulate_media(media="screen", color_scheme="light")
        page.click("#reset")
        settle(page)
        page.set_viewport_size({"width": 1280, "height": 900})

        # --- mobile layout ---
        check_table_breakpoint(page)

        page.set_viewport_size({"width": 320, "height": 700})
        settle(page)
        narrow_mobile = page.evaluate("""() => ({
          bodyOverflow: document.documentElement.scrollWidth
            - document.documentElement.clientWidth,
          tableOverflow: document.querySelector('#collection-table-scroll').scrollWidth
            - document.querySelector('#collection-table-scroll').clientWidth,
          cardDisplay: getComputedStyle(document.querySelector('#rows tr:not(.yearsep)')).display,
          sortDisplay: getComputedStyle(document.querySelector('#collection-mobile-sort')).display,
        })""")
        check("320px layout replaces the table with cards without horizontal overflow",
              narrow_mobile["bodyOverflow"] <= 1
              and narrow_mobile["tableOverflow"] <= 1
              and narrow_mobile["cardDisplay"] == "grid"
              and narrow_mobile["sortDisplay"] == "flex",
              str(narrow_mobile))

        page.set_viewport_size({"width": 390, "height": 844})
        page.evaluate("() => { document.querySelector('#collection-table-scroll').scrollLeft = 0; }")
        settle(page)
        body_overflow = page.evaluate(
            "() => document.body.scrollWidth - document.body.clientWidth")
        mobile_offenders = page.evaluate("""() => [...document.querySelectorAll('body *')]
          .map((element) => {
            const box = element.getBoundingClientRect();
            return {
              selector: element.tagName.toLowerCase()
                + (element.id ? '#' + element.id : '')
                + (element.className && typeof element.className === 'string'
                  ? '.' + element.className.trim().replace(/\\s+/g, '.') : ''),
              right: Math.round(box.right), width: Math.round(box.width),
              scrollWidth: element.scrollWidth, clientWidth: element.clientWidth,
            };
          })
          .filter((item) => item.right > document.body.clientWidth + 1
            && item.right <= document.body.scrollWidth + 1)
          .sort((a, b) => b.right - a.right)
          .slice(0, 10)""")
        check("mobile layout does not scroll the page body horizontally", body_overflow <= 1,
              f"body overflow {body_overflow}px at 390px wide; offenders={mobile_offenders}")

        mobile_cards = page.evaluate("""() => {
          // A card whose evidence departs from the usual case; usual evidence carries no label.
          const card = document.querySelector('#rows tr:not(.yearsep):has(.col-evidence:not(.is-usual))');
          const image = card.querySelector('td.img').getBoundingClientRect();
          const name = card.querySelector('.col-card').getBoundingClientRect();
          const finish = card.querySelector('.col-finish').getBoundingClientRect();
          const evidence = card.querySelector('.col-evidence').getBoundingClientRect();
          return {
            cardRight: card.getBoundingClientRect().right,
            viewportRight: document.documentElement.clientWidth,
            imageLeftOfName: image.right <= name.left + 1,
            finishBelowIdentity: finish.top >= name.bottom,
            evidenceBelowFinish: evidence.top >= finish.bottom,
          };
        }""")
        check("mobile cards place image, identity, finish and evidence in reading order",
              mobile_cards["cardRight"] <= mobile_cards["viewportRight"] + 1
              and mobile_cards["imageLeftOfName"]
              and mobile_cards["finishBelowIdentity"]
              and mobile_cards["evidenceBelowFinish"], str(mobile_cards))

        page.evaluate("window.scrollTo(0, 0)")
        first_card = page.locator("#rows tr:not(.yearsep):not(.rowdetail)").first
        check("a complete first card fits below phone search and tools",
              first_card.evaluate("row => row.getBoundingClientRect().bottom <= innerHeight"))
        page.locator(".phone-tools > details > summary", has_text="Sort").click()
        page.select_option("#mobile-sort-key", "name")
        mobile_names = page.locator("#rows tr:not(.yearsep):not(.rowdetail) .col-card").all_text_contents()
        check("the mobile sort control replaces sortable column headings",
              mobile_names == sorted(mobile_names, key=str.lower)
              and page.locator("#mobile-sort-direction").get_attribute("aria-label") == "Sort ascending",
              str(mobile_names[:5]))
        page.click("#mobile-sort-direction")
        mobile_names_desc = page.locator(
            "#rows tr:not(.yearsep):not(.rowdetail) .col-card").all_text_contents()
        check("the mobile sort control changes direction",
              mobile_names_desc == sorted(mobile_names_desc, key=str.lower, reverse=True)
              and page.locator("#mobile-sort-direction").get_attribute("aria-label") == "Sort descending",
              str(mobile_names_desc[:5]))
        page.select_option("#mobile-sort-key", "release")

        mobile_trigger = page.locator(".card-preview-trigger").first
        mobile_trigger.click()
        settle(page)
        mobile_preview = page.evaluate("""() => {
          const preview = document.querySelector('.card-preview');
          const box = preview.getBoundingClientRect();
          return {hidden: preview.hidden, left: box.left, right: box.right, width: box.width};
        }""")
        check("tapping a card opens a preview that fits the mobile viewport",
              not mobile_preview["hidden"] and mobile_preview["left"] >= 0
              and mobile_preview["right"] <= 390,
              str(mobile_preview))
        mobile_trigger.click()
        check("tapping the active card closes its preview",
              page.locator(".card-preview").evaluate("element => element.hidden"),
              "preview remained open after the second tap")

        # --- #121/#128: the card keeps the core cells and restates the rest per row ---
        narrow_columns = page.evaluate("""() => {
          const shown = (sel) => {
            const cell = document.querySelector('#rows tr:not(.rowdetail) ' + sel);
            return cell ? getComputedStyle(cell).display !== 'none' : null;
          };
          return {
            // Phase 6 (#1304): the card names its expansion and edition beside the code.
            core: ['td.img', '.col-card', '.col-set', '.col-number', '.col-language', '.col-expansion',
                   '.col-edition', '.col-finish', '.col-evidence:not(.is-usual)'].map(shown),
            // Owner, 2026-12-02: evidence shows only where it departs from the usual case.
            usualHidden: [...document.querySelectorAll('#rows td.col-evidence.is-usual')]
              .every((cell) => getComputedStyle(cell).display === 'none'),
            withdrawn: ['.col-release', '.col-rarity', '.col-artist',
                        '.col-pattern', '.col-marking', '.col-marking-role',
                        '.col-size', '.col-distribution'].map(shown),
            more: shown('.col-more'),
            detailRows: document.querySelectorAll('#rows tr.rowdetail').length,
          };
        }""")
        tap_target = page.evaluate("""() => {
          const card = document.querySelector('#rows tr:not(.yearsep):not(.rowdetail)');
          card.scrollIntoView({block: 'center'});  // only a point on the screen can be hit
          const box = card.getBoundingClientRect();
          const hit = document.elementFromPoint(box.right - 12, box.top + box.height / 2);
          return hit && hit.closest('a.card-link') ? hit.closest('a.card-link').getAttribute('href') : null;
        }""")
        check("a mobile card opens its card page from anywhere on the card",
              (tap_target or "").startswith("cards/item-"), str(tap_target))
        check("mobile cards keep only the core identity and evidence cells",
              all(narrow_columns["core"]) and narrow_columns["usualHidden"] and not any(narrow_columns["withdrawn"])
              and narrow_columns["more"], str(narrow_columns))
        edition = page.evaluate("""() => Math.max(...[...document.querySelectorAll('#rows td.col-edition')]
          .map((cell) => cell.clientHeight))""")
        check("a mobile card keeps the edition on one line", 0 < edition <= 30, f"{edition}px high")
        # Built on demand: a panel per row would double the table's rows for every reader.
        check("row detail panels are not rendered until they are opened",
              narrow_columns["detailRows"] == 0,
              f"{narrow_columns['detailRows']} detail rows existed before any disclosure was used")

        first_more = page.locator("#rows .rowmore").first
        first_more.click()
        settle(page)
        detail_open = page.evaluate("""() => {
          const button = document.querySelector('#rows .rowmore');
          const panel = document.getElementById(button.getAttribute('aria-controls'));
          const terms = panel ? [...panel.querySelectorAll('dt')].map((dt) => dt.textContent) : [];
          return {
            expanded: button.getAttribute('aria-expanded'),
            visible: panel ? !panel.hidden && getComputedStyle(panel).display !== 'none' : false,
            terms: terms,
            hasLanguages: terms.includes('Language'),
            rowAfter: panel ? panel.previousElementSibling.contains(button) : false,
          };
        }""")
        check("opening a row disclosure reveals the withdrawn values beneath that row",
              detail_open["expanded"] == "true" and detail_open["visible"]
              and detail_open["hasLanguages"] and detail_open["rowAfter"]
              and len(detail_open["terms"]) >= 10, str(detail_open))

        first_more.click()
        settle(page)
        check("closing a row disclosure hides it again",
              page.evaluate("""() => {
                const button = document.querySelector('#rows .rowmore');
                return button.getAttribute('aria-expanded') === 'false'
                  && document.getElementById(button.getAttribute('aria-controls')).hidden;
              }"""),
              "the panel stayed open after the second press")

        # --- #122/#128: filters stack on a phone ---
        page.evaluate("scrollTo(0, 0)")
        settle(page)
        filters = page.locator(".phone-tools > details > summary", has_text="Filters")
        filters.press("Enter")
        narrow_controls = page.evaluate("""() => {
          const fields = [...document.querySelectorAll('.phone-tools > details[open] > .field')];
          const boxes = fields.map((field) => field.getBoundingClientRect());
          return {
            fields: boxes.length,
            // Stacked means every field starts at the same x and none share a line.
            sameLeft: boxes.every((box) => Math.abs(box.left - boxes[0].left) <= 1),
            distinctRows: new Set(boxes.map((box) => Math.round(box.top))).size === boxes.length,
          };
        }""")
        check("narrow viewport stacks the collection filter fields",
              narrow_controls["fields"] > 1 and narrow_controls["sameLeft"]
              and narrow_controls["distinctRows"], str(narrow_controls))
        page.fill("#f-yearFrom", "2019")
        page.locator("#f-yearFrom").press("Escape")
        check("Escape returns focus to the phone filter disclosure",
              filters.evaluate("el => !el.parentElement.open && document.activeElement === el"))
        year_chip = page.locator("#chips .chip", has_text="2019")
        year_chip.wait_for()
        check("the year constraint stays visible outside the closed filters", year_chip.is_visible())
        year_chip.locator("button").click()
        # UI audit 2026-12-01 (D2): a flex-basis meant as width became a 260px height once stacked.
        search_height = page.evaluate("document.querySelector('#f-q').closest('.field').getBoundingClientRect().height")
        check("the stacked search field keeps its natural height", search_height < 90, f"{search_height}px")
        check_desktop_sources(page)
        page.set_viewport_size({"width": 1280, "height": 900})
        settle(page)

        # --- #1304 phase 7: keystrokes inside one frame render once, with the last value ---
        coalesced = page.evaluate("""async () => {
          const box = document.querySelector('#rows');
          let renders = 0;
          const observer = new MutationObserver(() => { renders += 1; });
          observer.observe(box, {childList: true});
          const input = document.querySelector('#f-q');
          for (const value of ['j', 'ju', 'jun', 'jung', 'jungle']) {
            input.value = value;
            input.dispatchEvent(new Event('input', {bubbles: true}));
          }
          await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));
          observer.disconnect();
          const rows = box.querySelectorAll('tr:not(.yearsep):not(.rowdetail)').length;
          input.value = '';
          input.dispatchEvent(new Event('input', {bubbles: true}));
          return {renders, rows};
        }""")
        settle(page)
        check("search keystrokes within one frame coalesce into a single render of the last value",
              coalesced["renders"] == 1 and 0 < coalesced["rows"] < EXPECTED_ROWS, str(coalesced))

        # --- #125: raw export of the current view ---
        page.evaluate("""() => {
          document.querySelector('#f-q').value = 'Jungle';
          document.querySelector('#f-q').dispatchEvent(new Event('input', {bubbles: true}));
        }""")
        settle(page)
        with page.expect_download() as download_info:
            page.locator("#export-tsv").click()
        download = download_info.value
        export_path = scratch / "export.tsv"
        download.save_as(export_path)
        exported = export_path.read_text(encoding="utf-8-sig")
        export_lines = [line for line in exported.splitlines() if line.strip()]
        export_header = export_lines[0].split("\t") if export_lines else []
        visible_after_filter = page.evaluate(
            "() => document.querySelectorAll('#rows tr:not(.yearsep):not(.rowdetail)').length")
        check("the export downloads a dated TSV of the filtered view",
              download.suggested_filename.startswith("snoredex-collection-")
              and download.suggested_filename.endswith(".tsv")
              and len(export_lines) - 1 == visible_after_filter,
              f"{download.suggested_filename}, {len(export_lines) - 1} data lines "
              f"for {visible_after_filter} visible rows")
        # Tabs are the whole reason this is TSV rather than CSV; a value containing one would
        # silently shift every later column of that row.
        check("the export is tab-separated with one Language column and no ragged rows",
              export_header[:4] == ["Release", "Card", "Set", "No."]
              and "Language" in export_header and "Language count" not in export_header
              and all(len(line.split("\t")) == len(export_header) for line in export_lines[1:]),
              f"header={export_header[:6]}… width={len(export_header)}")
        check("the export starts with a UTF-8 BOM so spreadsheets read the accents",
              export_path.read_bytes().startswith(b"\xef\xbb\xbf"),
              "no BOM; a double-clicked file falls back to the local codepage")

        browser.close()
        shutil.rmtree(scratch, ignore_errors=True)

    return report()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--part", choices=PARTS, help="one half only, on the outputs as they are built")
    chosen = parser.parse_args().part
    sys.exit(main(chosen) if chosen else run_parts())

"""Browser checks and contact sheets for the gallery workflow."""
from __future__ import annotations

from collections import defaultdict
from html import escape
import sys
from urllib.parse import unquote, urlencode, urlsplit

from gallery_workflow import ROOT, local_path, read, require, save, write
sys.path.insert(0, str(ROOT / "tests"))
from test_site import serve_site

VIEWPORTS = {
    "desktop": {"viewport": {"width": 1440, "height": 1000}},
    "mobile-dpr2": {"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2,
                    "is_mobile": True, "has_touch": True},
}


def key_selector(key):
    require(all(c.isalnum() or c in "-_" for c in key), f"Invalid card ID: {key}")
    return f'[href="cards/{key}/"]'


def check_image(node, expected, artifact):
    from PIL import Image

    if not expected:
        require(node.locator("img:visible").count() == 0, "Unexpected image instead of an image gap.")
        return
    image = node.locator("img")
    image.scroll_into_view_if_needed()
    # the largest rendition is the image's src; the browser may show a smaller one from srcset
    source, natural = image.evaluate(
        "async img => { const full = new Image(); full.src = img.src; await Promise.all([img.decode(), full.decode()]); "
        "return [full.src, full.naturalWidth]; }")
    path = unquote(urlsplit(source).path).lstrip("/")
    require(path == expected, f"Wrong image shown: {path}, expected {expected}")
    with Image.open(local_path(artifact, path, "images/")) as decoded:
        require(natural == decoded.width, f"Browser decoded the wrong image size: {path}")


def owner_preview(images, posts, prepared):
    owners = {asset["path"].rsplit("/", 1)[-1].split(".")[0]: asset for asset in images["assets"]
              if asset["path"].startswith("verification/specimens/") and asset["imageScope"] == "exact-printing"}
    owner = owners.get((posts or {}).get("specimenId"))
    if owner and owner.get("preview") and (prepared.get("source"), prepared.get("scope")) != (
            owner["path"], "exact-printing"):
        return owner["preview"]
    return None


def detail_image(key, artifact):
    images = read(artifact / "data/images.json")
    item = next(row for row in read(artifact / "data/printings.json")["printings"] if row["itemId"] == key)
    prepared = next((row for row in images["galleryImages"] if row["itemId"] == key), {})
    posts = next((row for row in read(artifact / "data/social.json")["shares"] if row["itemId"] == key), None)
    owner = owner_preview(images, posts, prepared)
    if owner:
        return owner, True
    if prepared.get("images"):
        return prepared["images"][-1]["path"], prepared["scope"] == "exact-printing"
    asset = next((row for row in images["assets"] if row["assetId"] == item["imageAssetId"]), {})
    path = asset.get("preview") or asset.get("path", "")
    return path if path.startswith("images/") else None, asset.get("imageScope") == "exact-printing"


def check_grid(page, origin, cards, rows, keys, artifact):
    for key in keys:
        page.goto(origin + "/index.html?view=grid")
        node = page.locator(".view-tile" + key_selector(key))
        check_image(node, rows[key]["image"], artifact)
        if not rows[key]["image"]:
            require(node.locator(".view-placeholder").count() == 1, f"Missing placeholder: {key}")
        node.click()
        page.wait_for_selector("#card-content")
        expected, exact = detail_image(key, artifact)
        check_image(page.locator("#card-content figure"), expected, artifact)
        require(cards[key]["number"] in page.locator("#card-facts").inner_text(), f"Wrong details for {key}")
        require(page.get_by_text("Representative card image", exact=True).count() == int(bool(expected) and not exact),
                f"Wrong scope label for {key}")


def check_binder(page, origin, rows, keys, artifact):
    for key in keys:
        row = rows[key]
        category = "Error" if row["errorClass"] else ("" if row["edition"] == "none" else row["edition"])
        card = "|".join((row["setGroup"], row["number"], row["name"], category))
        page.goto(origin + "/index.html?" + urlencode({"view": "binder", "card": card, "language": row["languageLabel"]}))
        for size in (2, 3, 4, 5):
            for order in ("page", "row"):
                page.locator("#binder-rows").fill(str(size))
                page.locator("#binder-cols").fill(str(size))
                page.locator("#binder-fill").select_option(order)
                node = page.locator(".binder-slot" + key_selector(key))
                while not node.count() and page.locator('[data-spread="1"]').is_enabled():
                    page.locator('[data-spread="1"]').click()
                check_image(node, row["image"], artifact)
                require(page.evaluate("document.documentElement.scrollWidth === innerWidth"), "Binder page overflows.")


def by_group(cards):
    groups = defaultdict(list)
    for card in cards.values():
        groups[card["group"]].append(card)
    return groups


def group_samples(cards):
    for group in by_group(cards).values():
        for scope in (None, "exact-printing", "representative"):
            found = next((card["id"] for card in group if card["imageScope"] == scope), None)
            if found:
                yield found


def check_page(page, origin, cards, keys, artifact, all_groups):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("response", lambda response: errors.append(f"{response.status}: {response.url}")
            if response.url.startswith(origin + "/") and response.status >= 400 else None)
    page.goto(origin + "/index.html?view=grid")
    page.wait_for_selector(".view-tile")
    rows = {row["rowId"]: row for row in page.locator("#data-rows").evaluate("node => JSON.parse(node.textContent)")}
    expected = {key for key, card in cards.items() if card["kind"] == "verified-printing"}
    require(set(rows) == expected, "Collection inventory differs from the verified printings.")
    if all_groups:
        shown = page.locator(".view-tile").evaluate_all("nodes => nodes.map(n => new URL(n.href).pathname.split('/').at(-2))")
        require(set(shown) == expected and len(shown) == len(expected), "Grid omits or repeats printings.")
    visible = [key for key in keys if key in rows]
    check_grid(page, origin, cards, rows, visible, artifact)
    check_binder(page, origin, rows, visible, artifact)
    require(not errors, "Browser errors: " + ", ".join(errors[:5]))
    return visible


def run(artifact, cards, targets, all_groups=False):
    from playwright.sync_api import sync_playwright

    keys = list(group_samples(cards)) if all_groups else list(targets)
    with serve_site(artifact) as origin, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for viewport in VIEWPORTS.values():
            page = browser.new_page(**viewport, reduced_motion="reduce")
            visible = check_page(page, origin, cards, keys, artifact, all_groups)
            page.close()
        browser.close()
    return {"viewports": list(VIEWPORTS), "cardsCheckedInGridDetailAndBinder": visible,
            "internalOnlyIds": [key for key in keys if key not in visible],
            "binderLayoutsPerViewport": 8, "fullGridMembershipChecked": all_groups}


def card_tile(card, artifact):
    name = escape(" · ".join(str(card.get(key) or "") for key in ("name", "number", "language", "finish")))
    label = escape(card["imageScope"] or "Image needed")
    image = ""
    if card["preview"]:
        uri = local_path(artifact, card["preview"], "images/gallery/").as_uri()
        image = f'<img src="{escape(uri, quote=True)}" alt="{name}" loading="lazy">'
    identifier = escape(card["id"])
    return f"<figure>{image}<figcaption>{name}<br>{label}<br><small>{identifier}</small></figcaption></figure>"


def review_packet(folder, cards, artifact):
    sections = []
    inventory = []
    for group, entries in by_group(cards).items():
        tiles = "".join(card_tile(card, artifact) for card in entries)
        sections.append(f'<section><h2>{escape(group)}</h2><div class="cards">{tiles}</div></section>')
        inventory.append({"group": group, "items": [card["id"] for card in entries]})
    html = ('<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Gallery contact sheets</title>'
            '<style>body{font:16px sans-serif;margin:2rem}.cards{display:grid;'
            'grid-template-columns:repeat(auto-fill,minmax(145px,1fr));gap:1rem}'
            'figure{margin:0;overflow-wrap:anywhere}img{width:100%;height:auto}</style>'
            '<h1>Gallery contact sheets</h1><p>Inspect every group for full faces, correct edition, framing, '
            'color, legibility and image scope. Record remaining needs and any corrections before sign-off.</p>'
            + "".join(sections) + "</html>")
    save(folder / "contact-sheets.html", html.encode("utf-8"))
    write(folder / "group-inventory.json", inventory)

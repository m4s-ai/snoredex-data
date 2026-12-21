"""Exercise one evidence fixture through the built JSON, SQLite and real web views."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build

OWNED_ITEM = "item-bbea2621-c8f4-5647-b576-e309aa29d24a"
SPECIMEN = "SPEC-0774"
# One work, two illustrations (#1452): only OKACHEKE's cheering art is marked as a cameo in this fixture.
CAMEO_WORK, CAMEO_ART = "WORK:Hops-Snorlax-Extra-Helpings-Dynamic-Press", "hop-snorlax-cheering"


def fixture(out):
    docs = {name: build.read(name) for name in ("printings.json", "sets.json", "images.json",
                                             "evidence.json", "claims.json")}
    specimens = json.loads(build.SPECIMENS.read_text(encoding="utf-8"))
    owner = next(row for row in specimens["specimens"] if row["specimenId"] == SPECIMEN)
    assert owner["heldBy"] == "collection owner"
    # every photo of the owned card loses its photographer, so a later owner photo of the same
    # printing (SPEC-1788, #1674) cannot give the tile its owner badge back
    for row in specimens["specimens"]:
        if set(row.get("citedBy", ())) & set(owner["citedBy"]):
            for key in ("photographedBy", "photographedByBasis"):
                row.pop(key, None)
    register = out / "specimens.json"
    register.write_text(json.dumps(specimens), encoding="utf-8", newline="\n")

    printings = {row["itemId"]: row for row in docs["printings.json"]["printings"]}
    editions = {row["setEditionId"]: row for row in docs["sets.json"]["setEditions"]}
    dated = next(row for row in printings.values() if row["active"] and row["itemKind"] == "verified-printing"
                 and "releaseDate" not in row and editions[row["setEditionId"]]["releaseDate"])
    dated.update(releaseDate=None, releaseDatePrecision=None, releaseApproximate=False)
    images = docs["images.json"]
    assets = {asset["assetId"]: asset for asset in images["assets"]}
    representative = next(row["itemId"] for row in images["galleryImages"] if row["scope"] != "exact-printing"
                          and printings[row["itemId"]]["active"]
                          and printings[row["itemId"]]["itemKind"] == "verified-printing"
                          and assets[printings[row["itemId"]]["imageAssetId"]]["imageScope"] == "card-release")
    retired = next(row for row in printings.values() if row["active"] and row["itemKind"] == "verified-printing"
                   and row["itemId"] not in (OWNED_ITEM, representative, dated["itemId"]))
    retired["active"] = False
    next(row for row in images["artworks"] if row["group"] == CAMEO_ART)["cameo"] = True
    with patch.object(build, "read", side_effect=lambda name: docs[name]), patch.object(build, "SPECIMENS", register):
        build.write_outputs(out)
    return docs["printings.json"], dated["itemId"], representative, retired["itemId"]


def sql_facts(db, dated, representative, retired):
    return (
        db.execute("SELECT active, release_date FROM app_checklist WHERE item_id=?", (dated,)).fetchone(),
        db.execute("SELECT active FROM app_checklist WHERE item_id=?", (retired,)).fetchone(),
        db.execute("SELECT image_scope FROM printings WHERE item_id=?", (representative,)).fetchone(),
    )


def check_exports(out, dated, representative, retired):
    document = json.loads((out / "collector_catalogue.json").read_text(encoding="utf-8"))
    items = {item["itemId"]: item for item in document["items"]}
    assert items[dated]["active"] is True and items[dated]["releaseDate"] is None
    assert items[retired]["active"] is False
    assert items[representative]["imageScope"] == "card-release"

    with closing(sqlite3.connect(out / "snoredex.sqlite")) as db:
        expected = ((1, None), (0,), ("card-release",))
        assert sql_facts(db, dated, representative, retired) == expected
        stored = db.execute("SELECT specimen_json FROM specimens WHERE specimen_id=?", (SPECIMEN,)).fetchone()
        specimen = json.loads(stored[0])
        assert specimen["heldBy"] == "collection owner" and not specimen.get("photographedBy")
        db.execute("UPDATE printings SET release_date='2000-01-01' WHERE item_id=?", (dated,))
        assert sql_facts(db, dated, representative, retired) != expected, "detect a stale SQL date"
        db.rollback()
    check_cameo_release(out, document)


def check_cameo_release(out, document):
    """A cameo follows the illustration, never the shared work: site, JSON and SQLite agree."""
    cameo = {row["artworkGroup"] for row in document["artworks"] if row["cameo"]}
    work = [item for item in document["items"] if item["workId"] == CAMEO_WORK and item["active"]]
    flagged = {item["itemId"] for item in work if item["artworkGroup"] in cameo}
    assert flagged and len(flagged) < len(work), "the fixture work needs both illustrations"
    assert {item["artworkGroup"] for item in work if item["itemId"] in flagged} == {CAMEO_ART}
    with closing(sqlite3.connect(out / "snoredex.sqlite")) as db:
        stored = {row[0] for row in db.execute(
            "SELECT c.item_id FROM app_checklist c JOIN printings p USING (item_id) WHERE p.work_id=? AND c.cameo=1 AND c.active=1",
            (CAMEO_WORK,))}
    assert stored == flagged, (stored ^ flagged)
    page = (out / "index.html").read_text(encoding="utf-8")
    rows = json.loads(page.split('<script type="application/json" id="data-rows">', 1)[1].split("</script>", 1)[0])
    shown = {row["rowId"] for row in rows if row["cameo"] and row["rowId"] in {item["itemId"] for item in work}}
    verified = {item["itemId"] for item in work if item["itemKind"] == "verified-printing"}
    assert shown == flagged & verified and shown, (shown ^ (flagged & verified))


def check_views(browser, origin, out, raw, dated, representative, retired):
    page = browser.new_page()
    page.route("**/index.html?view=grid", lambda route: route.fulfill(path=out / "index.html"))
    page.route("**/data/printings.json", lambda route: route.fulfill(json=raw))
    # card pages read their facts.json (#1479): cut it from the same fixture
    from card_pages import card_facts, read_social
    data = {name: json.loads((ROOT / f"data/{name}.json").read_text(encoding="utf-8"))
            for name in ("sets", "images", "evidence")} | {"printings": raw}
    social = read_social(ROOT)
    page.route("**/cards/*/facts.json", lambda route: route.fulfill(
        json=card_facts(urlsplit(route.request.url).path.split("/")[-2], data, social)))
    page.goto(origin + "/index.html?view=grid")
    def tile(item):
        return page.locator(f'.view-tile[href*="{item}"]')

    tile(OWNED_ITEM).wait_for()
    assert tile(OWNED_ITEM).locator(".view-badge.owner").count() == 0
    assert tile(representative).locator(".view-badge.reference").text_content() == "Reference image"
    assert tile(retired).count() == 0

    page.goto(origin + f"/card.html?item={dated}")
    page.locator("#card-content").wait_for()
    assert page.locator("#card-facts dt", has_text="Release").locator("xpath=following-sibling::dd[1]").inner_text() == "Undated"
    page.goto(origin + f"/card.html?item={representative}")
    page.locator("#card-content").wait_for()
    assert "Representative card image" in page.locator("#image-caption").inner_text()
    page.goto(origin + f"/card.html?item={retired}")
    page.get_by_text("This printing is no longer in the active collection.", exact=True).wait_for()
    page.close()


def check_cross_surface(browser, origin):
    with TemporaryDirectory() as temporary:
        out = Path(temporary)
        raw, dated, representative, retired = fixture(out)
        check_exports(out, dated, representative, retired)
        check_views(browser, origin, out, raw, dated, representative, retired)


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright
    from test_site import serve_site

    with serve_site() as origin, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        check_cross_surface(browser, origin)
        browser.close()
    print("cross-surface evidence fixture passed")

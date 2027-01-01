"""The wanted list (#1455): each kind adds exactly one row per open point and drops it once settled,
points are never combined, and nothing the site publishes links to the page."""
from collections import Counter
import copy
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build  # noqa: E402
from expect import as_legacy_profiles  # noqa: E402
from wanted import KINDS, STATUSES, unassigned_rule_points, wanted_points, with_work, work_log  # noqa: E402
import publish  # noqa: E402


def model():
    docs = {name: build.read(name) for name in ("printings.json", "sets.json", "images.json", "evidence.json",
                                                "claims.json")}
    return docs


def points(docs):
    document = build.catalogue(*(docs[n] for n in ("printings.json", "sets.json", "images.json", "evidence.json",
                                                    "claims.json")))
    _, ranks = build.card_records(document, docs["images.json"])
    rows = build.table_rows(document, docs["images.json"], docs["evidence.json"], ranks)
    return {row["id"]: row for row in wanted_points(document, docs["claims.json"], docs["images.json"],
                                                    docs["sets.json"], rows)}


def verified(docs, test=lambda row: True):
    return next(row for row in docs["printings.json"]["printings"]
                if row["active"] and row["itemKind"] == "verified-printing" and test(row))


def open_unit(docs):
    return next(u for u in docs["claims.json"]["finishUnits"] if u["applicabilityStatus"] == "applicable"
                and u["completenessStatus"] == "positive-evidence-only" and "confirmed" in u["finishStatus"].values())


def settle_unit(docs):
    unit = open_unit(docs)
    finish = next(f for f, s in unit["finishStatus"].items() if s == "confirmed")
    unit["finishStatus"][finish] = "pending"
    return f"finish-open:{unit['finishUnitId']}:{finish}"


def marketplace_claim(docs):
    unit = open_unit(docs)
    finish = next(f for f, s in unit["finishStatus"].items() if s == "confirmed")
    unit["finishStatus"][finish] = "marketplace-claimed"
    return f"finish-marketplace:{unit['finishUnitId']}:{finish}"


def unresolved_note(docs):
    unit = open_unit(docs)
    unit.setdefault("unresolved", []).append("test note")
    return f"finish-unresolved:{unit['finishUnitId']}:{len(unit['unresolved'])}"


def item_change(kind, **values):
    def mutate(docs):
        item = verified(docs, lambda r: r["finish"] != "unknown" and r["finishVerificationStatus"] == "confirmed"
                        and r["rarity"]["evidenceStatus"] != "unknown")
        if "rarity" in values:
            item["rarity"] = dict(item["rarity"], evidenceStatus="unknown")
        else:
            item.update(values)
        return f"{kind}:{item['itemId']}"
    return mutate


def undated_edition(docs):
    edition = next(e for e in docs["sets.json"]["setEditions"] if e["releaseEventId"])
    edition["releaseEventId"] = None
    return f"edition-date:{edition['setEditionId']}"


def uncoded_edition(docs):
    codes = docs["sets.json"]["setEditionCodes"]
    return f"edition-code:{codes.pop(0)['setEditionId']}"


def no_artist(docs):
    shown = Counter(r["artworkGroupId"] for r in docs["printings.json"]["printings"])
    item = verified(docs, lambda r: shown[r["artworkGroupId"]] == 1)
    next(r for r in docs["images.json"]["artworks"] if r["artworkGroupId"] == item["artworkGroupId"])["artist"] = None
    return f"artist:{item['itemId']}"


def open_claim(docs):
    claim = next(c for c in docs["claims.json"]["languageClaims"] if c["applicationStatus"] == "exists")
    claim["applicationStatus"] = "needs-evidence"
    return f"language-claim:{claim['unitId']}"


def hypothesis(docs):
    item = verified(docs, lambda r: r["finish"] == "non-holo")
    docs["images.json"]["placeholders"].append({
        "id": "research-test", "baseItemId": item["itemId"], "finish": "holo", "foilPattern": None,
        "distribution": "Test prerelease", "status": "needs-evidence", "note": None, "sources": []})
    return "hypothesis:research-test"


def imprecise_date(docs):
    item = verified(docs, lambda r: r.get("releaseDate") and r.get("releaseDatePrecision") == "day"
                    and not r.get("releaseApproximate"))
    item["releaseApproximate"] = True
    return f"date:{item['itemId']}"


# One mutation per kind that opens exactly one new point; image needs a new asset, so it is checked on the
# data as it stands.
OPENERS = {
    "finish-open": settle_unit, "finish-marketplace": marketplace_claim, "finish-unresolved": unresolved_note,
    "finish-unknown": item_change("finish-unknown", finish="unknown"),
    "finish-candidate": item_change("finish-candidate", itemKind="finish-candidate"),
    "owner-attested": item_change("owner-attested", finishVerificationStatus="owner-attested"),
    "rarity": item_change("rarity", rarity=True), "edition-date": undated_edition,
    "edition-code": uncoded_edition, "artist": no_artist, "language-claim": open_claim,
    "hypothesis": hypothesis, "date": imprecise_date,
}


def check_unassigned_rules() -> None:
    west, japan, korea = "LOCALSET:WEST:X", "LOCALSET:JP:X", "LOCALSET:KR:X"
    local_sets = [{"localSetId": key, "localSetCode": "X", "localSetName": key, "productKind": "physical-card-set-or-product"}
                  for key in (west, japan, korea)]
    local_sets[1]["finishRule"] = {"ruleId": "FR-fit"}
    rule = {"ruleId": "FR-fit", "name": "Low non-holo",
            "byRarity": {"low": {"expects": ["non-holo"], "excludes": ["holo"]}}}
    bad = {"ruleId": "FR-contradiction", "name": "Low holo",
           "byRarity": {"low": {"expects": ["holo"], "excludes": ["non-holo"]}}}
    item = {"itemId": "item-zero", "itemKind": "verified-printing", "localSetId": west,
            "localizationId": "en", "localSetCode": "X", "cardName": "Snorlax", "localCardName": None,
            "collectorNumber": "1", "collectorNumberDenominator": "9",
            "finishUnitId": "F1", "rarity": {"display": "Common"}, "finish": "non-holo", "distribution": None}
    items = [item, dict(item, itemId="item-stamp", finish="holo", distribution={"name": "test distribution"}),
             dict(item, itemId="item-jp", finishUnitId="F2", localSetId=japan)]
    model = {"sets": {"localSets": local_sets, "finishRules": [rule, bad]}, "items": items,
             "byId": {row["itemId"]: row for row in items}, "languages": {"en": "English", "ko": "Korean"},
             "rowById": {"item-zero": {"image": None, "sourceLinks": ["https://example.org/card", "https://example.org/1.webp"]}},
             "editions": [{"localSetId": korea, "localSetCode": "X", "localizationId": "ko"}]}
    open_points = [{"id": point, "set": "X", "language": language} for point, language in (
        ("finish-open:F1:mirror-holo", "English"), ("finish-open:F1:reverse-holo", "English"),
        ("finish-open:F2:reverse-holo", "Japanese"), ("finish-open:F3:holo", "Korean"))]
    result = {row["id"]: row for row in unassigned_rule_points(model, open_points)}
    assert set(result) == {f"set-rule-unassigned:{west}", f"set-rule-unassigned:{korea}"}
    assert result[f"set-rule-unassigned:{west}"]["missing"].endswith("FR-fit Low non-holo")
    assert result[f"set-rule-unassigned:{korea}"]["missing"] == "No rule fits the available finish evidence"
    promo = copy.deepcopy(model)
    promo["sets"]["localSets"][0]["productKind"] = "promo-series"
    assert [row["id"] for row in unassigned_rule_points(promo, open_points)] == [
        f"set-rule-unassigned:{korea}"], "a promo series gets no set rule"
    # the affected cards come with their card page and picture (a source's image file where the table has none)
    named = result[f"set-rule-unassigned:{west}"]
    assert (named["card"], named["number"]) == ("Snorlax", "1/9")
    assert ("cards/item-zero/", "https://example.org/1.webp") in {(c["link"], c["image"]) for c in named["cards"]}
    assert (result[f"set-rule-unassigned:{korea}"]["card"], result[f"set-rule-unassigned:{korea}"]["cards"]) == (korea, [])


def check_edition_cards(docs: dict) -> None:
    """An edition's point lists every verified printing of that edition, and no other card."""
    docs = copy.deepcopy(docs)
    printings = [r for r in docs["printings.json"]["printings"] if r["active"] and r["itemKind"] == "verified-printing"]
    edition = printings[0]["setEditionId"]
    codes = docs["sets.json"]["setEditionCodes"]
    codes[:] = [row for row in codes if row["setEditionId"] != edition]
    row = points(docs)[f"edition-code:{edition}"]
    assert row["card"] and row["number"]
    assert sorted(c["link"] for c in row["cards"]) == sorted(
        f"cards/{r['itemId']}/" for r in printings if r["setEditionId"] == edition)


def check_language_rule(docs: dict, base: dict) -> None:
    """A finish confirmed in one Western language settles the owner-attested one in another, for plain set cards of
    sets first released from Sun & Moon on; Asia, older sets, promos and stamped cards keep their point."""
    def opened(match, **values) -> bool:
        changed = copy.deepcopy(docs)
        item = verified(changed, match)
        item.update(values, finishVerificationStatus="owner-attested")
        return f"owner-attested:{item['itemId']}" in points(changed)

    def card(edition: str, number: str, finish: str):
        return lambda r: (r["setEditionId"], r["collectorNumber"], r["finish"], r["distribution"]) == (
            f"EDITION:{edition}", number, finish, None)
    assert not any(key.startswith("owner-attested:") and row["set"] == "TEU" for key, row in base.items())
    german = card("WEST:de:TEU", "120", "holo")
    assert not opened(german)
    assert opened(german, markings=[{"kind": "staff", "role": "distribution-promo", "text": "Staff"}])
    assert opened(german, distribution={"kind": "prerelease", "name": "Test Prerelease"})
    assert opened(card("WEST:de:BKT", "9", "non-holo")), "an older set stays open"
    assert opened(lambda r: r["setEditionId"] == "EDITION:WEST:de:SWSH" and r["collectorNumber"] == "119"), "a promo"
    assert opened(lambda r: r["setEditionId"].startswith("EDITION:TW:") and not r["distribution"]), "Asia stays open"
    alone = copy.deepcopy(docs)
    team_up = [r for r in alone["printings.json"]["printings"] if r["active"] and r["collectorNumber"] == "120"
               and r["setEditionId"].endswith(":TEU")]
    for row in team_up:
        row["finishVerificationStatus"] = "owner-attested"
    assert {f"owner-attested:{r['itemId']}" for r in team_up} <= set(points(alone)), "no language confirms it"


def existing_points(rows: dict) -> dict:
    return {key: row for key, row in rows.items() if not key.startswith("set-rule-unassigned:")}


def check_promo_series_dates(docs: dict, base: dict) -> None:
    docs = copy.deepcopy(docs)
    sets = docs["sets.json"]
    promo = next(local for local in sets["localSets"] if local["productKind"] == "promo-series")
    editions = {edition["setEditionId"] for edition in sets["setEditions"]
                if edition["localSetId"] == promo["localSetId"] and edition["releaseEventId"] is None}
    assert editions
    promo["productKind"] = "physical-card-set-or-product"
    restored = points(docs)
    assert set(restored) - set(base) == {f"edition-date:{edition}" for edition in editions}
    assert all(restored[key] == row for key, row in base.items())


def check_distribution_period(docs: dict, base: dict) -> None:
    """A promo's distribution month and its first day at the latest are complete; the same date known only to
    its month is open."""
    for precision in ("period", "by-day"):
        changed = copy.deepcopy(docs)
        item = verified(changed, lambda r: r.get("releaseDatePrecision") == precision)
        key = f"date:{item['itemId']}"
        assert key not in base
        item["releaseDatePrecision"] = "month"
        assert set(points(changed)) - set(base) == {key}


def refused(entry: dict) -> bool:
    try:
        work_log([entry], {"item-a"})
    except (AssertionError, ValueError):
        return True
    return False


def check_work_log(base: dict) -> None:
    """The newest entry of a point is shown, a point without one is open, and a malformed entry stops the build."""
    entry = {"date": "2026-12-02", "status": "searched", "note": "nothing found", "ref": "https://example.org/1",
             "points": ["date:item-a", "image:item-a"]}
    older = dict(entry, date="2026-12-01", status="narrowed", points=["date:item-a"])
    same_day = dict(entry, status="lead", points=["image:item-a"])
    log = work_log([entry, older, same_day], {"item-a"})
    assert log["date:item-a"]["status"] == "searched" and log["image:item-a"]["status"] == "lead"
    row = with_work({"id": "date:item-a"}, log["date:item-a"])
    assert (row["status"], row["worked"], row["log"]) == (STATUSES["searched"], "2026-12-02", entry["ref"])
    assert with_work({"id": "x"}, None)["status"] == STATUSES["open"]
    for bad in ({"status": "done"}, {"status": "open"}, {"date": "2026-13-01"}, {"note": " "}, {"ref": ""},
                {"points": ["date:item-b"]}, {"points": ["nonsense:item-a"]}):
        assert refused(dict(entry, **bad)), bad
    assert all(row["status"] in STATUSES.values() and bool(row["worked"]) == (row["status"] != STATUSES["open"])
               for row in base.values())


def main() -> int:
    base_docs = model()
    base = points(base_docs)
    legacy = as_legacy_profiles(base_docs["sets.json"])
    assert existing_points(points({**base_docs, "sets.json": legacy})) == existing_points(base)
    check_unassigned_rules()
    check_work_log(base)
    check_edition_cards(base_docs)
    check_language_rule(base_docs, base)
    check_promo_series_dates(base_docs, base)
    check_distribution_period(base_docs, base)
    for kind, opener in OPENERS.items():
        docs = copy.deepcopy(base_docs)
        point = opener(docs)
        after = points(docs)
        new = set(after) - set(base)
        # other kinds may follow (an undated edition undates its printings); this kind opens exactly one
        assert point in new, (kind, point, sorted(new)[:5])
        assert sum(p.startswith(kind + ":") for p in new) == 1, (kind, sorted(new))
    kinds = {p.split(":")[0] for p in base}
    assert "image" in kinds, kinds
    assert set(KINDS) >= kinds
    from expect import KNOWN_DEVIATIONS
    assert {f"deviation:{text}" for text in KNOWN_DEVIATIONS} <= set(base), "a baseline deviation is missing"
    # settled: an owner decision closes a unit, and its open finishes leave the list
    docs = copy.deepcopy(base_docs)
    unit = open_unit(docs)
    unit["completenessStatus"] = "owner-adjudicated"
    unit.setdefault("unresolved", []).append("test mapping note")
    closed = points(docs)
    assert not any(p.startswith("finish-open:" + unit["finishUnitId"] + ":") for p in closed)
    # ...but its unresolved notes (a product mapping) stay open
    assert f"finish-unresolved:{unit['finishUnitId']}:{len(unit['unresolved'])}" in closed
    # a finish unit shows its printing's localized identity, not the legacy code (KR sv4K 059 is 060)
    docs = copy.deepcopy(base_docs)  # its set rule settles the unit, so drop the rule to open it again
    next(s for s in docs["sets.json"]["localSets"] if s["localSetId"] == "LOCALSET:KR:sv4K").pop("finishRule")
    korean = next(p for p in points(docs).values() if p["id"].startswith("finish-") and p["language"] == "Korean"
                  and p["link"] and p["set"] == "sv4K" and p["number"].startswith("060"))
    assert korean, "sv4K 060 not shown by its printed number"
    # never combined: one printing with several open points has one row for each
    per_target = {}
    for point_id in base:
        per_target.setdefault(point_id.split(":", 1)[1], []).append(point_id)
    assert any(len(ids) > 1 for ids in per_target.values()), "no printing shows several points"
    # linked from nowhere: no published page, script or document names it
    pages = [p for p in publish.FILES if p.endswith((".html", ".md")) and p != "wanted.html"]
    texts = pages + [f"site/{f.name}" for f in (ROOT / "site").iterdir() if f.suffix in (".js", ".css", ".html")
                     and f.name != "wanted.js"] + ["templates/index.html", "templates/about.html", "templates/card.html",
                                                   "scripts/card_pages.py"]
    linking = [path for path in texts if "wanted.html" in (ROOT / path).read_text(encoding="utf-8")]
    assert not linking, linking
    print(f"wanted list ok: {len(OPENERS)} kinds open exactly one point; {len(base)} points; unlinked")
    return 0


if __name__ == "__main__":
    sys.exit(main())

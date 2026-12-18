"""The wanted list (#1455): each kind adds exactly one row per open point and drops it once settled,
points are never combined, and nothing the site publishes links to the page."""
import copy
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build  # noqa: E402
from expect import with_inventory_assignments  # noqa: E402
from wanted import KINDS, wanted_points  # noqa: E402
import publish  # noqa: E402


def model():
    docs = {name: build.read(name) for name in ("printings.json", "sets.json", "images.json", "evidence.json",
                                                "claims.json")}
    return docs


def points(docs):
    printings = {row["itemId"]: row for row in docs["printings.json"]["printings"]}
    document = build.catalogue(*(docs[n] for n in ("printings.json", "sets.json", "images.json", "evidence.json",
                                                    "claims.json")))
    _, ranks = build.card_records(document, printings, docs["images.json"])
    rows = build.table_rows(document, printings, docs["images.json"], docs["evidence.json"], ranks)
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
    edition = next(e for e in docs["sets.json"]["setEditions"] if e.get("releaseDate"))
    edition.update(releaseDate=None, releaseDatePrecision=None, releaseEventId=None)
    return f"edition-date:{edition['setEditionId']}"


def uncoded_edition(docs):
    codes = docs["sets.json"]["setEditionCodes"]
    return f"edition-code:{codes.pop(0)['setEditionId']}"


def no_artist(docs):
    item = verified(docs, lambda r: r.get("artist"))
    item["artist"] = None
    return f"artist:{item['itemId']}"


def open_claim(docs):
    claim = next(c for c in docs["claims.json"]["languageClaims"] if c["applicationStatus"] == "exists")
    claim["applicationStatus"] = "needs-evidence"
    return f"language-claim:{claim['unitId']}"


def hypothesis(docs):
    placeholders = docs["images.json"]["placeholders"]
    placeholders.append(dict(placeholders[0], id="research-test"))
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


def main() -> int:
    base_docs = model()
    base = points(base_docs)
    assigned = with_inventory_assignments(base_docs["sets.json"])
    assert points({**base_docs, "sets.json": assigned}) == base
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
    korean = next(p for p in base.values() if p["id"].startswith("finish-") and p["language"] == "Korean"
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
                     and f.name != "wanted.js"] + ["templates/index.html", "templates/card.html",
                                                   "scripts/card_pages.py"]
    linking = [path for path in texts if "wanted.html" in (ROOT / path).read_text(encoding="utf-8")]
    assert not linking, linking
    print(f"wanted list ok: {len(OPENERS)} kinds open exactly one point; {len(base)} points; unlinked")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""One-shot migration (owner, 2026-12-16): every printing gets a finish unit.

Source-first printings had only a finish on the item. Each now joins the finish unit of its card release
when the legacy store has one, else a new unit per card release on the model of F0637: no Cardmarket
product, its finish statuses taken from its printings, every other finish pending. Owner finish decisions
that closed such a printing name their unit by finishUnitId. Run once from the repository root with
--apply; without it, it reports what it would do.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from check import dump  # noqa: E402

FINISHES = ("holo", "mirror-holo", "non-holo", "reverse-holo")
RANK = {"confirmed": 2, "owner-attested": 1}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def write(path, text):
    (ROOT / path).write_text(text, encoding="utf-8", newline="\n")


def unit_status(members):
    """Per finish the strongest status a printing of the unit carries; the rest stay pending."""
    status = dict.fromkeys(FINISHES, "pending")
    for item in members:
        found = item["finishVerificationStatus"]
        if item["finish"] in status and found in RANK and RANK[found] > RANK.get(status[item["finish"]], 0):
            status[item["finish"]] = found
    return status


# Pure promo lists: the owner's rule of 2026-12-16 (#1548) closes a promo at the finishes its evidence shows.
PROMOS = {"S-P", "M-P", "SM-P", "SV-P", "XY-P", "DP-P", "UNP", "WP", "MEP", "SVP", "SWSH", "XYPR", "30th-P"}


def close_promos(created, items, owner, names, links):
    closed = 0
    for unit in created:
        if unit["setCode"] not in PROMOS or unit["completenessStatus"] != "positive-evidence-only":
            continue
        decision_id = f"OAF-20261216-{unit['finishUnitId']}"
        label = f"{unit['setCode']} {unit['collectorNumber']}".strip()
        language = names[unit["languageCode"]]
        found = unit["availableFinishes"]
        owner["finishDecisions"].append({
            "adjudicationId": decision_id, "setCode": unit["setCode"], "number": unit["collectorNumber"],
            "language": language, "finishUnitId": unit["finishUnitId"], "decision": "finish-complete",
            "availableFinishes": found, "rejectedFinishes": [f for f in FINISHES if f not in found],
            "authority": "collection-owner", "basis": "owner-adjudication", "decidedAt": "2026-12-16",
            "rationale": ("The collection owner ruled on 2026-12-16 that promo cards are not sets: a promo exists in "
                          "the finish its evidence shows, and no source ever stated that this promo comes in further "
                          f"variants like a set card. {label} ({language}) is therefore closed as {' and '.join(found)}. "
                          "Recorded as an owner decision, never attributed to a provider."),
            "evidenceRefs": sorted({link for i in items if i["finishUnitId"] == unit["finishUnitId"]
                                    for link in links[i["itemId"]]})})
        unit["completenessStatus"] = "owner-adjudicated"
        for item in items:
            if item["finishUnitId"] == unit["finishUnitId"]:
                item["completenessStatus"] = "owner-adjudicated"
                rebuilt = {}
                for key, value in item.items():
                    if key != "completenessEvidence":
                        rebuilt[key] = value
                    if key == "completenessStatus":
                        rebuilt["completenessEvidence"] = {"adjudicationId": decision_id,
                                                           "evidenceRefs": links[item["itemId"]]}
                item.clear()
                item.update(rebuilt)
        closed += 1
    return closed


def main(apply):
    printings, claims, sets = read("data/printings.json"), read("data/claims.json"), read("data/sets.json")
    owner = read("verification/owner_adjudications.json")
    editions = {e["setEditionId"]: e for e in sets["setEditions"]}
    local = {s["localSetId"]: s for s in sets["localSets"]}
    tags = {l["localizationId"]: l["languageTag"] for l in sets["localizations"]}
    if "es-419" not in {l["languageCode"] for l in sets["languages"]}:
        sets["languages"].append({"languageCode": "es-419", "sourceName": "Spanish (Latin America)",
                                  "displayName": "Latin American Spanish", "region": "Western",
                                  "displayOrder": max(l["displayOrder"] for l in sets["languages"]) + 10})
    units = {u["finishUnitId"]: u for u in claims["finishUnits"]}
    items = printings["printings"]
    by_release = defaultdict(list)
    for item in items:
        by_release[item["cardReleaseId"]].append(item)
    next_id = max(int(u[1:]) for u in units) + 1
    joined, created = 0, []
    for release, members in by_release.items():
        loose = [i for i in members if not i["finishUnitId"]]
        if not loose:
            continue
        existing = {i["finishUnitId"] for i in members if i["finishUnitId"]}
        assert len(existing) <= 1, release
        if existing:
            unit = units[existing.pop()]
            for finish, status in unit_status(loose).items():
                assert status == "pending" or finish in unit["availableFinishes"], (release, finish)
            joined += len(loose)
        else:
            first = loose[0]
            edition = editions[first["setEditionId"]]
            status = unit_status(loose)
            found = [f for f in FINISHES if status[f] != "pending"]
            unit = {"finishUnitId": f"F{next_id:04d}", "cardName": first["cardName"],
                    "setCode": local[edition["localSetId"]]["localSetCode"] or "",
                    "collectorNumber": first["collectorNumber"] or "",
                    "languageCode": tags[edition["localizationId"]], "applicabilityStatus": "applicable",
                    "availabilityStatus": ("confirmed" if "confirmed" in status.values()
                                           else "owner-attested" if found else "pending"),
                    "completenessStatus": ("owner-adjudicated" if any(i["completenessStatus"] == "owner-adjudicated"
                                                                      for i in loose)
                                           else "positive-evidence-only" if found else "pending"),
                    "productMappingStatus": "not-applicable", "patternStatus": "not-applicable",
                    "availableFinishes": found, "finishStatus": status, "unresolved": [], "products": []}
            next_id += 1
            units[unit["finishUnitId"]] = unit
            created.append(unit)
        for item in loose:
            item["finishUnitId"] = unit["finishUnitId"]
            decision = (item.get("completenessEvidence") or {}).get("adjudicationId")
            for row in owner["finishDecisions"]:
                if row["adjudicationId"] == decision:
                    row.pop("itemId", None)
                    row["finishUnitId"] = unit["finishUnitId"]
    links = {row["itemId"]: row["sourceLinks"] for row in read("data/evidence.json")["printings"]}
    closed = close_promos(created, items, owner, {l["languageCode"]: l["sourceName"] for l in sets["languages"]}, links)
    print(f"joined {joined} printings to existing units, created {len(created)} units, closed {closed} promo units")
    if apply:
        claims["finishUnits"] = sorted(units.values(), key=lambda u: u["finishUnitId"])
        write("data/claims.json", dump(claims))
        write("data/printings.json", dump(printings))
        write("data/sets.json", dump(sets))
        write("verification/owner_adjudications.json", json.dumps(owner, ensure_ascii=False, indent=2) + "\n")
    return created


if __name__ == "__main__":
    made = main("--apply" in sys.argv)
    for unit in made:
        print(unit["finishUnitId"], unit["setCode"], unit["collectorNumber"], unit["languageCode"],
              unit["completenessStatus"], unit["availableFinishes"])

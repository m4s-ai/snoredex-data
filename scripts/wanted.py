"""The wanted list: every open point of the catalogue as its own row (#1455).

One row per point, never combined: a card with five open points has five rows. Each kind of point
is one selector over the model `build.py` already holds; a resolved record drops out on the next
build. The page is published but linked from nowhere (owner decision, 2026-12-12).
"""
from __future__ import annotations

import datetime
import json
import re
from collections import defaultdict
from pathlib import Path

from expect import FAMILY, KNOWN_DEVIATIONS, finish_profiles, rarity_class, rule_holds, scope_holds

OWNER = Path(__file__).resolve().parents[1] / "data" / "owner_adjudications.json"
WORK_LOG = OWNER.with_name("wanted_log.json")
IMAGE_URL = re.compile(r"\.(?:avif|gif|jpe?g|png|webp)(?:\?|$)", re.IGNORECASE)

# kind -> (label, what would settle it); the evidence types follow METHODOLOGY's ladder.
KINDS = {
    "finish-open": ("Finish open",
                    "an exact card photo or a checklist with finish columns; only the owner closes the list"),
    "finish-marketplace": ("Finish only marketplace-claimed", "a photo of the exact printing or an official source"),
    "finish-unresolved": ("Finish unit unresolved", "the source or mapping the note names"),
    "finish-unknown": ("Finish unknown", "a photo of the exact printing showing its surface"),
    "finish-candidate": ("Printing not verified", "positive evidence of the exact printing"),
    "owner-attested": ("Finish rests on owner attestation", "an independent source or an owner photo record"),
    "language-claim": ("Language claim open", "an exact-card source in that language"),
    "hypothesis": ("Research hypothesis", "positive evidence of the hypothesised printing"),
    "rarity": ("Rarity unknown", "the printed rarity symbol or an official card page"),
    "date": ("Release date imprecise", "a source naming the day"),
    "edition-date": ("Set edition undated", "a release source for this edition"),
    "edition-code": ("Printed set code unrecorded", "a card image showing the set code"),
    "image": ("No exact image", "a photo or scan of this exact printing"),
    "artist": ("Artist missing", "the credit printed on the card"),
    "deviation": ("Finish outside pattern and set rule", "an owner decision, a set rule assignment or a data correction"),
    "set-rule-unassigned": ("Set rule unassigned", "an approved finish-rule assignment with evidence for this local set"),
}
# What the last research round on a point came to; a point without a log entry is "open".
STATUSES = {
    "open": "Not worked yet",
    "searched": "Searched, not found",
    "narrowed": "Narrowed down, still open",
    "lead": "Lead to check",
    "owner": "Waits for the owner",
}
UNIT_FINISH_POINTS = {"finish-open", "finish-marketplace", "finish-unresolved"}
ITEM_FINISH_POINTS = {"finish-unknown", "finish-candidate", "owner-attested"}
# A stated day, a promo's first day at the latest, or the month it was handed out in (owner decisions, 2026-12-28)
SETTLED_DATES = {"exact", "by-day", "period"}
DATE_GAPS = {"approximate": "only an approximate date", "month": "only the month", "year": "only the year",
             "unknown": "no date"}


def point(kind: str, target: str, card: dict, missing: str, ref: str = "") -> dict:
    label, settle = KINDS[kind]
    return {"id": f"{kind}:{target}", "kind": label, **card, "missing": missing, "settle": settle, "ref": ref}


def item_card(item: dict, languages: dict) -> dict:
    """Who a point is about; a published printing links to its card page."""
    number = "/".join(filter(None, (item["collectorNumber"], item["collectorNumberDenominator"])))
    linked = item["itemKind"] == "verified-printing"
    return {"card": item["localCardName"] or item["cardName"], "set": item["localSetCode"] or "",
            "number": number, "language": languages[item["localizationId"]], "finish": item["finish"] or "",
            "link": f"cards/{item['itemId']}/" if linked else ""}


def card_image(row: dict | None) -> str:
    """The picture to work from: the one the table shows, else a source's own image file."""
    if not row:
        return ""
    return row["image"] or next(filter(IMAGE_URL.search, row["sourceLinks"]), "")


def set_card(local: dict, items: list, model: dict) -> dict:
    """Who a set-level point is about: the set's affected cards, each with its card page and picture, so the
    point can be worked from its row. Without a catalogued card the set's name stands in."""
    code, name = local["localSetCode"] or "", local["localSetName"] or ""
    cards = [dict(item_card(item, model["languages"]), image=card_image(model["rowById"].get(item["itemId"])))
             for item in items]
    cards.sort(key=lambda card: (card["number"], card["language"], card["finish"], card["link"]))
    return {"card": ", ".join(dict.fromkeys(card["card"] for card in cards)) or name, "set": code or name,
            "number": ", ".join(dict.fromkeys(card["number"] for card in cards if card["number"])),
            "finish": "", "link": "", "cards": cards}


def unit_set_code(unit: dict, model: dict) -> str:
    """The Cardmarket set code of the unit's product, or the set code of its printing where it has none."""
    products = {row["productId"] for row in unit["products"]}
    codes = [row["cardmarketSetCode"] for row in model["claims"]["legacyProducts"] if row["productId"] in products]
    codes += [row["localSetCode"] for row in model["byId"].values() if row["finishUnitId"] == unit["finishUnitId"]]
    return codes[0]


def unit_card(unit: dict, model: dict) -> dict:
    """A finish unit's card: the printed identity of one of its printings, else the unit's own number and the
    Cardmarket code of its product (both can differ from the localized printing, e.g. sv4K 059 for KR 060)."""
    linked = next((i for i in model["items"] if i["finishUnitId"] == unit["finishUnitId"]
                   and i["itemKind"] == "verified-printing"), None)
    if linked:
        return dict(item_card(linked, model["languages"]), finish="")
    languages = model["unitLanguages"]
    return {"card": unit["cardName"], "set": unit_set_code(unit, model), "number": unit["collectorNumber"] or "",
            "language": languages.get(unit["languageCode"], unit["languageCode"]), "finish": "",
            "link": ""}


def excluded(unit: dict, model: dict) -> set:
    """The finishes a set rule or exception excludes for every printing of the unit (FP2: a stated, retained
    set rule or a set-wide owner decision) or an owner rarity rule rejects (O1), so none of them is open."""
    items = [i for i in model["items"] if i["finishUnitId"] == unit["finishUnitId"]]
    found = [model["excludes"].get((i["localSetId"], rarity_class(i["rarity"]["display"])), set()) for i in items]
    return (set.intersection(*found) if found else set()) | ruled(
        items, model["rarityRules"], model["localities"])


def ruled(items: list, rules: list, localities: dict) -> set:
    """The finishes an owner rarity rule rejects for a unit whose printings are all set cards it covers."""
    plain = items and not any(i["distribution"] for i in items)
    return {f for rule in rules if plain and all(
        rule_holds(rule, i["rarity"]["display"], localities[i["localizationId"]], i["releaseDate"], i["localSetCode"])
        for i in items) for f in rule["rejectedFinishes"]}


def unit_points(model: dict) -> list[dict]:
    """Open finish units: each pending or marketplace-claimed finish of a list the owner has not closed and
    no set rule or exception excludes, and each unresolved note, which a closed finish list does not settle (a product
    mapping)."""
    found = []
    for unit in model["claims"]["finishUnits"]:
        if unit["applicabilityStatus"] != "applicable":
            continue
        card = unit_card(unit, model)
        closed = unit["completenessStatus"] == "owner-adjudicated"
        ruled_out = excluded(unit, model)
        for finish, status in sorted(unit["finishStatus"].items()):
            if closed or finish in ruled_out:
                continue
            kind = {"pending": "finish-open", "marketplace-claimed": "finish-marketplace"}.get(status)
            if kind:
                found.append(point(kind, f"{unit['finishUnitId']}:{finish}", dict(card, finish=finish),
                                   f"{finish}: {status}, neither confirmed nor ruled out"))
        found += [point("finish-unresolved", f"{unit['finishUnitId']}:{n}", card, note)
                  for n, note in enumerate(unit.get("unresolved", []), start=1)]
    return found


def first_releases(editions: list) -> dict:
    """Local set -> the earliest release of any of its editions."""
    first = {}
    for edition in editions:
        if edition["releaseDate"]:
            first[edition["localSetId"]] = min(edition["releaseDate"], first.get(edition["localSetId"], "9999"))
    return first


def make_of(item: dict) -> tuple:
    """What two languages of one set card share when they are built the same."""
    return tuple(item[key] for key in ("localSetId", "collectorNumber", "finish", "foilPattern", "edition", "cardSize"))


def plain_card(item: dict) -> bool:
    """A set card as the booster holds it: no promo, no stamp, no other distribution."""
    return (item["itemKind"] == "verified-printing" and not item["distribution"] and not item["markings"]
            and rarity_class(item["rarity"]["display"] or "") != "promo")


def carried_finishes(model: dict) -> set:
    """The owner-attested printings whose finish an owner language rule carries over: the same plain card is
    confirmed in another language of its set. The rule's release bound reads the set's first release, so a late
    translation of an older set stays outside."""
    first = first_releases(model["editions"])
    by_status = defaultdict(list)
    for item in filter(plain_card, model["items"]):
        by_status[item["finishVerificationStatus"]].append(item)
    confirmed = set(map(make_of, by_status["confirmed"]))
    return {i["itemId"] for i in by_status["owner-attested"] if make_of(i) in confirmed
            and any(scope_holds(rule, model["localities"][i["localizationId"]], first.get(i["localSetId"]),
                                i["localSetCode"]) for rule in model["languageRules"])}


ITEM_TESTS = (  # (kind, test, what is missing)
    ("finish-unknown", lambda i: i["finish"] == "unknown", lambda i: "the finish of this printing"),
    ("finish-candidate", lambda i: i["itemKind"] == "finish-candidate",
     lambda i: f"{i['finish']}: {i['finishVerificationStatus']}"),
    ("owner-attested", lambda i: i["finishVerificationStatus"] == "owner-attested",
     lambda i: f"{i['finish']}: owner attestation only"),
    ("rarity", lambda i: i["rarity"]["evidenceStatus"] == "unknown", lambda i: "the rarity"),
)


def item_points(model: dict) -> list[dict]:
    """Open points of single printings; a finish an owner language rule carries over needs no source of its own."""
    found, carried = [], carried_finishes(model)
    for item in model["items"]:
        card = item_card(item, model["languages"])
        found += [point(kind, item["itemId"], card, missing(item))
                  for kind, test, missing in ITEM_TESTS
                  if test(item) and not (kind == "owner-attested" and item["itemId"] in carried)]
    return found


def row_points(model: dict) -> list[dict]:
    """Published rows: an imprecise date, no exact image, no artist."""
    found = []
    for row in model["rows"]:
        card = item_card(model["byId"][row["rowId"]], model["languages"])
        if row["dateStatus"] not in SETTLED_DATES:
            found.append(point("date", row["rowId"], card, f"release date: {DATE_GAPS[row['dateStatus']]}"))
        if row["imageKind"] in ("reference", "none"):
            found.append(point("image", row["rowId"], card, "a reference picture only" if row["image"] else "no image"))
        if not row["artist"]:
            found.append(point("artist", row["rowId"], card, "the illustrator credit"))
    return found


def claim_points(model: dict) -> list[dict]:
    """Language claims awaiting evidence or disputed, and the gallery's research hypotheses."""
    products = {row["productId"]: row for row in model["claims"]["legacyProducts"]}
    found = []
    for claim in model["claims"]["languageClaims"]:
        if claim["applicationStatus"] in ("needs-evidence", "disputed"):
            product = products[claim["productId"]]
            card = {"card": product["cardName"], "set": product["cardmarketSetCode"], "number": product["collectorNumber"] or "",
                    "language": model["unitLanguages"].get(claim["languageCode"], claim["languageCode"]),
                    "finish": product["variantName"] or product["variantToken"] or "", "link": ""}
            found.append(point("language-claim", claim["unitId"], card,
                               f"language: {claim['applicationStatus']}", claim["unitId"]))
    for row in model["images"]["placeholders"]:
        card = dict(item_card(model["byId"][row["baseItemId"]], model["languages"]), finish=row["finish"])
        missing = ", ".join(filter(None, (row["finish"], row["distribution"], row["foilPattern"])))
        found.append(point("hypothesis", row["id"], card, missing, " ".join(row["sources"])))
    return found


def edition_points(model: dict) -> list[dict]:
    coded = {row["setEditionId"] for row in model["sets"]["setEditionCodes"]}
    promo_series = {row["localSetId"] for row in model["sets"]["localSets"] if row["productKind"] == "promo-series"}
    printings = defaultdict(list)
    for item in model["items"]:
        if item["itemKind"] == "verified-printing":
            printings[item["setEditionId"]].append(item)
    found = []
    for edition in model["editions"]:
        card = dict(set_card(edition, printings[edition["setEditionId"]], model),
                    language=model["languages"][edition["localizationId"]])
        if not edition["releaseDate"] and edition["localSetId"] not in promo_series:
            found.append(point("edition-date", edition["setEditionId"], card, "the release date of this edition"))
        if edition["setEditionId"] not in coded:
            found.append(point("edition-code", edition["setEditionId"], card, "the set code as printed"))
    return found


def deviation_points() -> list[dict]:
    """The catalogue baseline's unexplained deviations (expect.py, #1452)."""
    return [point("deviation", text, {"card": "", "set": text.split(" ")[0], "number": "", "language": "",
                                      "finish": text.rsplit(": ", 1)[1], "link": ""}, text)
            for text in sorted(KNOWN_DEVIATIONS)]


def finish_sets(model: dict, points: list[dict]) -> set:
    """Find the exact local sets behind finish points, including identifiable legacy units without items."""
    linked = defaultdict(set)
    for item in model["items"]:
        linked[item["finishUnitId"]].add(item["localSetId"])
    by_edition = defaultdict(set)
    for edition in model["editions"]:
        if edition["localSetCode"]:
            key = edition["localSetCode"].casefold(), model["languages"][edition["localizationId"]]
            by_edition[key].add(edition["localSetId"])
    found = set()
    for row in points:
        kind, _, target = row["id"].partition(":")
        if kind in ITEM_FINISH_POINTS:
            found.add(model["byId"][target]["localSetId"])
        elif kind in UNIT_FINISH_POINTS:
            unit = target.partition(":")[0]
            choices = by_edition[row["set"].casefold(), row["language"]]
            found.update(linked[unit] or (choices if len(choices) == 1 else ()))
    return found


def finish_items(model: dict, points: list[dict]) -> dict:
    """Local set -> the printings its open finish points are about."""
    units, targets = set(), set()
    for row in points:
        kind, _, target = row["id"].partition(":")
        if kind in UNIT_FINISH_POINTS:
            units.add(target.partition(":")[0])
        elif kind in ITEM_FINISH_POINTS:
            targets.add(target)
    found = defaultdict(list)
    for item in model["items"]:
        if item["itemId"] in targets or item["finishUnitId"] in units:
            found[item["localSetId"]].append(item)
    return found


def observed_finishes(items: list) -> dict:
    observed = defaultdict(lambda: defaultdict(set))
    for item in items:
        if item["itemKind"] == "verified-printing" and not item["distribution"] and item["finish"] not in (None, "unknown"):
            observed[item["localSetId"]][rarity_class(item["rarity"]["display"] or "")].add(item["finish"])
    return observed


def rule_fits(rule: dict, observed: dict) -> bool:
    """A proposal needs a covered, observed class and must fit every observed class it covers."""
    classes = rule["byRarity"].keys() & observed.keys()
    return bool(classes) and all(
        not observed[rarity].intersection(rule["byRarity"][rarity]["excludes"])
        and set(rule["byRarity"][rarity]["expects"]) <= {FAMILY.get(finish, finish) for finish in observed[rarity]}
        for rarity in classes)


def set_rule_point(local: dict, card: dict, languages: set, observed: dict, rules: list) -> dict:
    candidates = [f"{rule['ruleId']} {rule['name']}" for rule in rules if rule_fits(rule, observed)]
    missing = ("Compatible with observed classes · " + ", ".join(candidates)
               if candidates else "No rule fits the available finish evidence")
    return point("set-rule-unassigned", local["localSetId"], dict(card, language=", ".join(sorted(languages))), missing)


def unassigned_rule_points(model: dict, points: list[dict]) -> list[dict]:
    """Sets with an open finish point and no set rule. A promo series is no set and never gets one (owner)."""
    sets = model["sets"]
    open_sets = finish_sets(model, points)
    affected = finish_items(model, points)
    observed = observed_finishes(model["items"])
    names = defaultdict(set)
    for edition in model["editions"]:
        names[edition["localSetId"]].add(model["languages"][edition["localizationId"]])
    found = []
    for local in sets["localSets"]:
        key = local["localSetId"]
        if key not in open_sets or local.get("finishRule") or local["productKind"] == "promo-series":
            continue
        found.append(set_rule_point(local, set_card(local, affected[key], model), names[key], observed[key],
                                    sets.get("finishRules", [])))
    return found


def check_entry(entry: dict, item_ids: set) -> None:
    """One work-log entry: a known status, a real date, a result in words, its record, and well-formed point ids.
    A point that has left the list may stay in the log, but an item id must exist, so a typo cannot pass unseen."""
    assert entry["status"] in STATUSES.keys() - {"open"}, f"wanted log: unknown status {entry['status']}"
    datetime.date.fromisoformat(entry["date"])
    assert entry["note"].strip() and entry["ref"].startswith("https://"), f"wanted log: note or ref missing in {entry}"
    for key in entry["points"]:
        kind, _, target = key.partition(":")
        assert kind in KINDS and target, f"wanted log: malformed point {key}"
        assert not target.startswith("item-") or target in item_ids, f"wanted log: unknown item in {key}"


def work_log(entries: list[dict], item_ids: set) -> dict:
    """Point id -> its newest log entry; of two entries of one day the later one in the file counts."""
    latest = {}
    for entry in entries:
        check_entry(entry, item_ids)
        for key in entry["points"]:
            if key not in latest or entry["date"] >= latest[key]["date"]:
                latest[key] = entry
    return latest


def with_work(row: dict, entry: dict | None) -> dict:
    entry = entry or {"status": "open", "date": "", "note": "", "ref": ""}
    return {**row, "status": STATUSES[entry["status"]], "worked": entry["date"], "note": entry["note"],
            "log": entry["ref"]}


def localization_field(document: dict, field: str) -> dict:
    """One field of each localization, by its id."""
    return {row["localizationId"]: row[field] for row in document["localizations"]}


def coded_editions(document: dict) -> list[dict]:
    """The set editions, each with the code and name of its local set."""
    local = {row["localSetId"]: row for row in document["localSets"]}
    return [{**row, **{key: local[row["localSetId"]][key] for key in ("localSetCode", "localSetName")}}
            for row in document["setEditions"]]


def wanted_points(document: dict, claims: dict, images: dict, sets: dict, rows: list) -> list[dict]:
    """Every open point, sorted by kind, set, number and language; ids are unique and stable."""
    items = [item for item in document["items"] if item["active"]]
    owner = json.loads(OWNER.read_text(encoding="utf-8"))
    model = {"items": items, "byId": {item["itemId"]: item for item in document["items"]}, "rows": rows,
             "rowById": {row["rowId"]: row for row in rows},
             "claims": claims, "images": images, "sets": sets,
             "editions": coded_editions(document),
             "excludes": {key: set(row["excludes"]) for key, row in finish_profiles(sets).items()},
             "rarityRules": owner.get("rarityFinishRules", []), "languageRules": owner.get("languageFinishRules", []),
             "languages": localization_field(document, "displayName"),
             "localities": localization_field(document, "locality"),
             "unitLanguages": {row["languageCode"]: row["displayName"] for row in sets["languages"]}}
    found = [*unit_points(model), *item_points(model), *row_points(model), *claim_points(model),
             *edition_points(model), *deviation_points()]
    found.extend(unassigned_rule_points(model, found))
    ids = [row["id"] for row in found]
    assert len(ids) == len(set(ids)), "wanted list: a point id repeats"
    log = work_log(json.loads(WORK_LOG.read_text(encoding="utf-8"))["entries"], set(model["byId"]))
    found = [with_work(row, log.get(row["id"])) for row in found]
    return sorted(found, key=lambda row: (row["kind"], row["set"], row["number"], row["language"], row["id"]))

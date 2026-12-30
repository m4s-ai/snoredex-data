#!/usr/bin/env python3
"""Build the end product from the canonical model in data/.

Reads data/, the collection template and legacy gallery redirect (site/gallery.html) and, in place,
the owner's publication-decisions.json, owner adjudications and specimens. Writes
collector_catalogue.json, index.html, gallery.html, snoredex.sqlite (its contract is
templates/schema.sql) and snoredex-tracker-template.sqlite. Git ignores these files: every check,
the publisher and the photo inbox build them from data/.

    python scripts/build.py                   # write the outputs into the repository root
    python scripts/build.py --out DIR         # write them elsewhere
    python scripts/build.py --catalogue FILE  # write only the catalogue
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sqlite3
import sys
import tempfile
from collections import Counter
from pathlib import Path
from urllib.parse import quote, urlencode

sys.dont_write_bytecode = True  # the build leaves no __pycache__ in the checkout
import collection  # noqa: E402
from derived import DATE_FIELDS, available_finishes, completeness, dated_editions  # noqa: E402
from discovery import NEWS_PATH, SHARE_IMAGE, SHARE_IMAGE_ALT, dataset, feed_link, language_path  # noqa: E402
from json_schema import vocabulary  # noqa: E402
from labels import PAGE_LABELS, kept_names  # noqa: E402
from image_size import image_size  # noqa: E402
from owner_photo import owner_specimen  # noqa: E402
from table_images import SPECIMEN_DIR, row_image, shows_face, thumb_path  # noqa: E402
from wanted import wanted_points  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

REPOSITORY = "https://github.com/m4s-ai/snoredex-data"
ASSET_BASE_URL = "https://www.snoredex.app/"
# Specimen originals live in the photo repository under the same path (verification/specimens/...).
SPECIMEN_ASSET_BASE_URL = "https://raw.githubusercontent.com/m4s-ai/snoredex-photos/main/"
SPECIMEN_BLOB = "https://github.com/m4s-ai/snoredex-photos/blob/main/"
RESOLVED = ("confirmed", "contradicted")
UNDATED = "9999-99-99"
MIME = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}
ATTRIBUTION = {"rightsStatus": "third-party-rights-excluded-from-project-grants",
               "licenceRef": "LICENSE.md", "noticeRef": "THIRD_PARTY_NOTICES.md"}
# Catalogue contract 3.0.0 constants.
CATALOGUE_META = {"schema": "snoredex-collector-catalogue", "schemaVersion": "3.0.0",
                  "datasetId": "snoredex-data/snorlax-current-known", "sourceRepository": REPOSITORY}
CATALOGUE_SCOPE = {"policy": "positive-evidence/current-known", "allLocalitiesComplete": False,
                   "absenceIsNotEvidence": True}
# The frozen legacy Cardmarket baseline (legacy-cardmarket-baseline.json is immutable).
COVERAGE = {"candidateUniverseId": "cardmarket-search-2026-07-21",
            "candidateUniverseType": "historical-marketplace-search",
            "manifest": "legacy-cardmarket-baseline.json",
            "scopeStatus": "legacy-not-all-locality-complete",
            "sourceCommit": "32d43304a9b87ceacd73f08119d312ae3003580c"}
CORRECTION_URL_MAX_LENGTH = 6000
CORRECTION_CONTACT = "https://www.instagram.com/snoredex/"  # for readers without a GitHub account (#1792)

ITEM_FIELDS = (
    "itemId", "legacyChecklistIds", "active", "itemKind", "progressClass", "workId", "workMappingState",
    "setEditionId", "localSetId", "artworkGroupId", "sourcePrintingId", "finishUnitId",
    "sourceClaimRefs", "localizationId", "cardName", "localCardName", "localSetCode", "localSetName",
    "collectorNumber", "collectorNumberDenominator", "collectorNumberSortKey", "edition",
    "editionAssignmentStatus", "finishVerificationStatus", "finish", "finishFamily",
    "foilPattern", "markings", "distribution", "cardSize", "errorClass", "rarity", "completenessStatus",
    "completenessEvidence", *DATE_FIELDS, "releaseSortKey", "imageAssetId", "imageScope", "sourceLinks",
)
CATALOGUE_FAMILY = {"non-holo": "non-holo", "holo": "holo", "reverse-holo": "reverse-holo",
                    "mirror-holo": "reverse-holo", "unknown": "unknown"}
TABLE_FAMILY = {key: value for key, value in CATALOGUE_FAMILY.items() if key != "unknown"}
FINISH_LABEL = {"non-holo": "Non-Holo", "holo": "Holo", "reverse-holo": "Reverse Holo"}
SHORT_LANGUAGE = {"es-ES": "ES", "es-419": "ES-LA", "zh-Hant": "ZH-T", "zh-Hans": "ZH-S"}  # else the code in capitals


def read(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def natural_key(value) -> str:
    return re.sub(r"\d+", lambda match: match.group(0).zfill(12), str(value or "").casefold())


def release_sort(value: str) -> str:
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return value
    if re.fullmatch(r"\d{4}-\d{2}", value):
        return value + "-01"
    return value[:4] + "-01-01"


def number_key(number: str):
    match = re.match(r"\D*(\d+)", number or "")
    return int(match.group(1)) if match else float("inf")


def printed_number(item: dict) -> str:
    number = item["collectorNumber"] or ""
    return number + "/" + item["collectorNumberDenominator"] if number and item["collectorNumberDenominator"] else number


# Variant rank inside one release (#565); a value outside a tuple sorts after it.
FINISH_ORDER = ("holo", "non-holo", "reverse-holo", "mirror-holo")
EDITION_ORDER = (None, "1st Edition", "Unlimited")
SIZE_ORDER = ("standard", "jumbo")
KIND_ORDER = ("verified-printing", "finish-candidate", "research-placeholder")


def rank(order: tuple, value) -> int:
    return order.index(value) if value in order else len(order)


def variant_order(item: dict) -> tuple:
    """Unstamped before a distribution-promo stamp, then finish, edition, pattern, size and kind:
    only what every language of one variant shares, so its languages stay together."""
    stamped = any(mark["role"] == "distribution-promo" for mark in item["markings"])
    return (stamped, rank(FINISH_ORDER, item["finish"]), rank(EDITION_ORDER, item["edition"]),
            natural_key(item["foilPattern"]), rank(SIZE_ORDER, item["cardSize"]),
            rank(KIND_ORDER, item["itemKind"]))


def detail_order(item: dict) -> tuple:
    """Details recorded for only some languages: distribution, markings, the printed number."""
    distribution = item["distribution"] or {}
    return (natural_key(distribution.get("name")), natural_key(distribution.get("kind")),
            sorted(mark_values(item, "kind")), sorted(mark_values(item, "text")),
            natural_key(printed_number(item)))


def print_order(item: dict, language_order: dict) -> tuple:
    """The default order of both views: date (undated last), collector number without its
    denominator, variant, language, the per-language details, and the itemId last."""
    date = release_sort(item["releaseDate"]) if item["releaseDate"] else UNDATED
    return (date, natural_key(item["collectorNumber"]), variant_order(item),
            language_order.get(item["localizationId"], float("inf")), detail_order(item), item["itemId"])


def published_link(path):
    return SPECIMEN_BLOB + path if path and path.startswith(SPECIMEN_DIR) else path


# --- correction link: the producer-owned prefilled issue form (contract 1.0.0) ---

def public_text(value, limit: int = 180) -> str:
    text = " ".join(str(value).split()) if value is not None else ""
    if not text:
        return "unknown"
    return text if len(text) <= limit else text[: max(1, limit - 1)] + "…"


def public_markings(markings) -> str:
    values = ["/".join(public_text(mark.get(key), 80) for key in ("kind", "role", "text")) for mark in markings]
    return public_text("; ".join(sorted(values)) if values else None)


def public_distribution(distribution) -> str:
    if not isinstance(distribution, dict):
        return "unknown"
    values = [f"{key}={public_text(distribution.get(key), 80)}" for key in ("kind", "name", "region", "date", "text")
              if distribution.get(key) is not None and str(distribution.get(key)).strip()]
    return public_text(", ".join(values) if values else None)


def correction_link(item: dict) -> str:
    state = "\n".join([
        f"Item kind: {public_text(item['itemKind'])}", f"Progress: {public_text(item['progressClass'])}",
        f"Evidence state: {public_text(item['finishVerificationStatus'])}",
        f"Completeness: {public_text(item['completenessStatus'])}",
        f"Edition status: {public_text(item['editionAssignmentStatus'])}",
        f"Edition: {public_text(item['edition'])}", f"Finish: {public_text(item['finish'])}",
        f"Finish family: {public_text(item['finishFamily'])}", f"Foil pattern: {public_text(item['foilPattern'])}",
        f"Markings: {public_markings(item['markings'])}",
        f"Distribution: {public_distribution(item['distribution'])}", f"Card size: {public_text(item['cardSize'])}",
    ])
    name, code, set_name = (public_text(item[key]) for key in ("cardName", "localSetCode", "localSetName"))
    context = code if set_name == "unknown" else f"{code} — {set_name}"
    number = public_text(item["collectorNumber"])
    params = {"template": "printing-correction.yml",
              "title": public_text(f"[Correction] {name} — {context} {number} ({public_text(item['itemKind'])})"),
              "row-id": item["itemId"], "card-name": name, "set-code": public_text(context),
              "card-number": number, "current-state": public_text(state, 1200)}
    link = REPOSITORY + "/issues/new?" + urlencode(params)
    shrinkable = ("current-state", "title", "card-name", "set-code", "card-number")
    while len(link) > CORRECTION_URL_MAX_LENGTH:  # shrink display context, never the item id
        key = max(shrinkable, key=lambda k: (len(params[k]), -shrinkable.index(k)))
        value = params[key]
        shorter = "unknown" if value == "unknown" or len(value) <= 8 else value[: max(7, len(value) // 2 - 1)] + "…"
        if shorter == value:
            raise ValueError(f"correction link too long: {item['itemId']}")
        params[key] = shorter
        link = REPOSITORY + "/issues/new?" + urlencode(params)
    return link


# --- collector_catalogue.json ---

def cited_claims(sets: dict, printings: list) -> list:
    """(localSetId, claim reference) for every reference a set's printings, or the set itself, cite."""
    set_of = {e["setEditionId"]: e["localSetId"] for e in sets["setEditions"]}
    cited = [(set_of[p["setEditionId"]], ref) for p in printings for ref in p["sourceClaimRefs"]]
    return cited + [(s["localSetId"], ref) for s in sets["localSets"] for ref in s["sourceRefs"]]


def cardmarket_codes(sets: dict, printings: list, claims: dict) -> dict:
    """Cardmarket set codes per local set: the legacy products behind the claims its printings (or, for a
    placeholder, its own source references) cite. Marketplace bookkeeping, never evidence."""
    product = {u["unitId"]: u["productId"] for u in claims["languageClaims"]}
    code = {p["productId"]: p["cardmarketSetCode"] for p in claims["legacyProducts"]}
    found = {s["localSetId"]: set() for s in sets["localSets"]}
    for local_set, ref in cited_claims(sets, printings):
        if ref.startswith("CLAIM:legacy:"):
            found[local_set].add(code[product[ref.removeprefix("CLAIM:legacy:")]])
    return {key: sorted(value) for key, value in found.items()}


def availability_groups(sets: dict) -> dict:
    """Each local set's group: the sets joined to it by availability-merging relations, itself included."""
    merging = {t["relationTypeId"] for t in sets["setRelationTypes"] if t["mergesAvailability"]}
    group = {s["localSetId"]: {s["localSetId"]} for s in sets["localSets"]}
    for relation in sets["setRelations"]:
        if relation["relationType"] in merging:
            joined = group[relation["fromLocalSetId"]] | group[relation["toLocalSetId"]]
            for member in joined:
                group[member] = joined
    return group


def local_set_record(row: dict, derived: dict) -> dict:
    group = derived["groups"][row["localSetId"]]
    # Finish-rule assignments are source evidence used by the build, outside the public set record.
    return dict(without_keys(row, "baseSetCode", "finishRule", "identityState"),
                baseSetCode=row.get("baseSetCode"),
                cardmarketSetCodes=derived["codes"][row["localSetId"]],
                availabilityGroupId=min(group),
                knownLocalizationIds=sorted({loc for member in group for loc in derived["spoken"].get(member, ())}),
                sortKey="|".join((row["locality"], natural_key(row["localSetCode"]),
                                  natural_key(row["localSetName"]), row["localSetId"])))


def release_source(event: dict | None) -> dict | None:
    return None if event is None else {key: event[key] for key in ("providerId", "sourceUrl", "sourceRef", "checkedAt")}


def edition_record(row: dict, local_set: dict, code: dict, events: dict) -> dict:
    return {
        "setEditionId": row["setEditionId"], "localSetId": row["localSetId"],
        "localizationId": row["localizationId"],
        **without_keys(row, "setEditionId", "localSetId", "localizationId", "identityState"),
        "printedSetCode": code.get("printedSetCode"), "localityMarker": code.get("localityMarker"),
        # not-printed belongs to an owner adjudication of a claim, which never names an edition
        "availability": "unresolved-placeholder" if row["identityState"] == "needs-local-identifier"
        else "established",
        "releaseSource": release_source(events.get(row["releaseEventId"])),
        "sortKey": "|".join((row["releaseDate"] or "9999", local_set["locality"],
                             natural_key(local_set["localSetCode"]), row["setEditionId"]))}


def set_tables(sets: dict, printings: list, claims: dict) -> tuple[dict, dict]:
    spoken = {}
    for row in sets["setEditions"]:
        spoken.setdefault(row["localSetId"], set()).add(row["localizationId"])
    derived = {"groups": availability_groups(sets), "codes": cardmarket_codes(sets, printings, claims),
               "spoken": spoken}
    local_sets = {row["localSetId"]: local_set_record(row, derived) for row in sets["localSets"]}
    codes = {row["setEditionId"]: row for row in sets["setEditionCodes"]}
    events = {row["releaseEventId"]: row for row in sets["releaseEvents"]}
    editions = {row["setEditionId"]: edition_record(row, local_sets[row["localSetId"]],
                                                    codes.get(row["setEditionId"], {}), events)
                for row in dated_editions(sets)}
    return local_sets, editions


def catalogue_asset(row: dict) -> dict:
    base = SPECIMEN_ASSET_BASE_URL if row["path"].startswith(SPECIMEN_DIR) else ASSET_BASE_URL
    return {"assetId": row["assetId"], "path": row["path"], "url": base + quote(row["path"], safe="/"),
            "sha256": row["sha256"], "mimeType": MIME[row["path"].rsplit(".", 1)[-1].lower()],
            "imageScope": row["imageScope"], "altTextBasis": row["altTextBasis"]}


def catalogue_item(printing: dict, edition: dict, local_set: dict, assets: dict, links: list) -> dict:
    finish, asset = printing["finish"], assets.get(printing["imageAssetId"]) or {}
    derived: dict = {
        "localSetId": edition["localSetId"], "localizationId": edition["localizationId"],
        "localSetCode": local_set["localSetCode"], "localSetName": local_set["localSetName"],
        "collectorNumberSortKey": natural_key(printing["collectorNumber"]),
        "finishFamily": None if finish is None else CATALOGUE_FAMILY.get(finish),
        **{key: printing.get(key, edition[key]) for key in DATE_FIELDS},
        "completenessStatus": completeness(printing),
        "imageScope": asset.get("imageScope", "unknown"),
        "sourceLinks": links,
    }
    derived["releaseSortKey"] = "|".join((
        derived["releaseDate"] or "9999", edition["localizationId"], natural_key(local_set["localSetCode"]),
        derived["collectorNumberSortKey"], printing["itemId"]))
    return {key: derived.get(key, printing.get(key)) for key in ITEM_FIELDS if key in derived or key in printing}


def item_counts(document: dict) -> dict:
    """What the catalogue holds. Kind and progress totals cover active items; `items` counts the inactive ones too."""
    items = document["items"]
    active = [item for item in items if item["active"]]
    kinds = Counter(value for item in active for value in (item["itemKind"], item["progressClass"]))
    return {
        **{name: len(document[name]) for name in ("localizations", "localSets", "setEditions", "works", "artworks",
                                                  "assets", "items")},
        "activeItems": len(active), "inactiveItems": len(items) - len(active),
        "verifiedPrintings": kinds["verified-printing"], "finishCandidates": kinds["finish-candidate"],
        "researchPlaceholders": kinds["research-placeholder"], "currentKnown": kinds["current-known"],
        "research": kinds["research"]}


def fingerprint(document: dict) -> str:
    """The catalogue hashed without its own fingerprint field."""
    hashed = dict(document, meta={k: v for k, v in document["meta"].items() if k != "catalogueFingerprint"})
    canonical = json.dumps(hashed, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(canonical).hexdigest()


def catalogue(printings_doc: dict, sets: dict, images: dict, evidence: dict, claims: dict) -> dict:
    local_sets, editions = set_tables(sets, printings_doc["printings"], claims)
    assets = {row["assetId"]: catalogue_asset(row) for row in images["assets"]}
    links = {row["itemId"]: row["sourceLinks"] for row in evidence["printingEvidence"]}
    items = sorted((catalogue_item(row, editions[row["setEditionId"]], local_sets[editions[row["setEditionId"]]["localSetId"]],
                                   assets, links[row["itemId"]])
                    for row in printings_doc["printings"]), key=lambda row: row["releaseSortKey"])
    names = {}
    for item in filter(lambda row: row["workId"], items):
        names.setdefault(item["workId"], item["cardName"])
    meta = printings_doc["meta"]
    document = {
        "meta": {**CATALOGUE_META, "dataAsOf": meta["dataAsOf"], "catalogueFingerprint": "",
                 "assetBaseUrl": ASSET_BASE_URL, "assetAttribution": ATTRIBUTION,
                 "scope": CATALOGUE_SCOPE, "licenceRefs": ["LICENSE.md", "THIRD_PARTY_NOTICES.md"]},
        "localizations": sorted(sets["localizations"], key=lambda row: (row["displayOrder"], row["localizationId"])),
        "localSets": sorted(local_sets.values(), key=lambda row: row["sortKey"]),
        "setEditions": sorted(editions.values(), key=lambda row: row["sortKey"]),
        "works": [dict(row, displayName=names.get(row["workId"]))
                  for row in sorted(sets["works"], key=lambda row: row["workId"])],
        "artworks": images["artworks"],
        "setRelationTypes": sorted(sets["setRelationTypes"], key=lambda row: row["relationTypeId"]),
        "setRelations": sorted(sets["setRelations"], key=lambda row: row["relationId"]),
        "items": items,
        "assets": sorted(assets.values(), key=lambda row: row["assetId"]),
    }
    document["counts"] = item_counts(document)
    document["meta"]["catalogueFingerprint"] = fingerprint(document)
    return document


# --- index.html table rows ---

def mark_values(item: dict, key: str) -> list:
    return [mark[key] for mark in item["markings"] if mark.get(key)]


def date_view(item: dict) -> tuple[str, str, str]:
    """dateSort, dateDisplay and dateStatus of a table row."""
    date = item["releaseDate"] or "9999"
    date_sort = release_sort(date)
    if date_sort.startswith("9999"):
        return date_sort, "Undated", "unknown"
    # a month date is stored and shown on the 1st (owner decision #581); a year date is the bare year
    if item["releaseApproximate"]:
        return date_sort, "~" + date, "approximate"
    # "by-day" is a day the promo was already out; "exact" is a source-stated day, "period" the 1st of the month a promo was handed out in;
    # a month or year date carries a placeholder day or none
    precision = item["releaseDatePrecision"]
    if precision == "by-day":
        return date_sort, "by " + date, precision
    return date_sort, date, precision if precision in ("period", "month", "year") else "exact"


def finish_view(item: dict) -> tuple[dict, list, list]:
    """The status of a table row's finish family (none while pending), its families and technical finishes."""
    status, finish = item["finishVerificationStatus"], item["finish"]
    shown = {} if status == "pending" else {TABLE_FAMILY.get(finish, finish): status}
    technical = {finish} & TABLE_FAMILY.keys()
    return shown, sorted({TABLE_FAMILY[f] for f in technical} | set(shown)), sorted(technical)


def edition_label(item: dict) -> str:
    return item["edition"] or {"not-applicable": "none"}.get(item["editionAssignmentStatus"], "unknown")


def language_evidence(grade: dict, provider: dict) -> dict:
    return {"tier": provider["authorityTier"], "provider": provider["displayName"],
            "corroborated": grade["corroborated"], "checkable": grade["checkable"]}


def related_sets(document: dict) -> dict:
    """Per local set, one pair for each set relation it takes part in: the relation in words, and the other set."""
    labels = {row["relationTypeId"]: row["label"] for row in document["setRelationTypes"]}
    local_sets = {row["localSetId"]: row for row in document["localSets"]}
    related = {}
    for relation in document["setRelations"]:
        ends = (relation["fromLocalSetId"], relation["toLocalSetId"])
        for own, other in (ends, ends[::-1]):
            other = local_sets[other]
            related.setdefault(own, []).append([" ".join(filter(None, parts)) for parts in (
                (labels[relation["relationType"]] + ":", other["locality"]),
                (other["localSetCode"], other["localSetName"]))])
    return related


def set_fields(item: dict, edition: dict, local_set: dict, related: dict) -> dict:
    """The set as the table shows it: the printed code where one is recorded, the cross-language group
    (baseSetCode, else the legacy code) for filtering, and the Cardmarket bookkeeping for the details."""
    return {"printedSetCode": edition["printedSetCode"], "baseSetCode": local_set["baseSetCode"],
            "setGroup": local_set["baseSetCode"] or item["localSetCode"] or "Unknown",
            "cardmarketSetCodes": local_set["cardmarketSetCodes"],
            "relatedSets": related.get(item["localSetId"], [])}


def image_kind(item: dict, asset: dict) -> str:
    """What a row's image shows, for the grid's badges: the exact printing or only a reference picture.
    owner_marked() upgrades an owner's own photograph to "owner"."""
    if item["imageScope"] == "exact-printing":
        return "exact"
    return "reference" if row_image(asset) else "none"


def table_row(item: dict, localization: dict, artwork: dict, asset: dict, grades: dict, providers: dict,
              order: int, sets: dict) -> dict:
    code = SHORT_LANGUAGE.get(localization["languageCode"], localization["languageCode"].upper())
    date_sort, display, date_status = date_view(item)
    shown, finishes, technical = finish_view(item)
    patterns = list(filter(None, [item["foilPattern"]]))
    markings = sorted(set(mark_values(item, "text")))
    grade = grades["languageEvidence"]
    row = {
        "rowId": item["itemId"], "sourceRowId": item["itemId"], "order": order,
        "itemKind": item["itemKind"], "localizationId": item["localizationId"],
        "languageLabel": localization["displayName"],
        "languageOrder": localization["displayOrder"], "sourceLinks": item["sourceLinks"],
        "name": item["cardName"], "setCode": item["localSetCode"] or "Unknown",
        "setName": item["localSetName"] or "Unknown", "number": printed_number(item),
        "variant": item["finish"] or "unresolved", "variantName": f'{localization["locality"]} · {localization["displayName"]}',
        "rarity": item["rarity"]["display"], "artist": artwork["artist"],
        "edition": edition_label(item),
        "dateSort": date_sort, "dateDisplay": display, "dateStatus": date_status,
        "dateSource": date_source(grades, providers), "image": row_image(asset),
        "imageKind": image_kind(item, asset),
        # An error or test print is its own collecting category beside 1st Edition and Unlimited (owner, 2026-12-02).
        "errorClass": item.get("errorClass"),
        # Snorlax appears on a card that does not name it; it belongs to the illustration (#1452).
        "cameo": artwork["cameo"],
        "finishes": finishes, "technicalFinishes": technical,
        "finishDisplay": [{"label": FINISH_LABEL[f], "status": shown.get(f, "pending")}
                          for f in ("non-holo", "holo", "reverse-holo") if f in finishes],
        "patterns": patterns, "markings": markings, "markingRoles": sorted(set(mark_values(item, "role"))),
        "sizes": [item["cardSize"] or "standard"],
        "distributions": list(filter(None, [(item["distribution"] or {}).get("kind")])),
        "evidence": sorted(filter(None, {item["finishVerificationStatus"] or "pending",
                                         item["completenessStatus"], item["itemKind"]})),
        "langCodes": [code],
        "langEvidence": {code: language_evidence(grade, providers[grade["providerId"]])},
        "correctionUrl": correction_link(item), **sets,
    }
    row["search"] = row_search(row, item.get("localCardName"))
    return row


def row_search(row: dict, local_name: str | None) -> str:
    words = [row[key] or "" for key in ("name", "setCode", "printedSetCode", "baseSetCode", "setName", "number",
                                         "variant", "languageLabel", "variantName")]
    # Keep the existing search text and allow name + collector number as one query.
    words += [f"{name} {row['number'] or ''}" for name in dict.fromkeys((row["name"], local_name)) if name]
    words += [row["rarity"] or "", row["artist"] or "", row["edition"], *map(" ".join, (
        row["finishes"], row["technicalFinishes"], row["patterns"], row["markings"], row["langCodes"])),
        row["dateDisplay"], "cameo" if row["cameo"] else ""]
    return " ".join(str(value).lower() for value in words)


def date_source(grade: dict, providers: dict) -> dict | None:
    """Where an item's release date comes from, with the provider by its display name."""
    source = grade.get("dateSource")
    return source and {"provider": providers[source["providerId"]]["displayName"], **without_keys(source, "providerId")}


def artwork_index(document: dict) -> dict:
    return {row["artworkGroupId"]: row for row in document["artworks"]}


def table_rows(document: dict, images: dict, evidence: dict, ranks: dict) -> list[dict]:
    localizations = {row["localizationId"]: row for row in document["localizations"]}
    assets = {row["assetId"]: row for row in images["assets"]}
    grades = {row["itemId"]: row for row in evidence["printingEvidence"]}
    providers = {row["providerId"]: row for row in evidence["providers"]}
    editions = {row["setEditionId"]: row for row in document["setEditions"]}
    local_sets = {row["localSetId"]: row for row in document["localSets"]}
    related = related_sets(document)
    artworks = artwork_index(document)
    return with_stamps(images, [table_row(item, localizations[item["localizationId"]], artworks[item["artworkGroupId"]],
                      assets.get(item["imageAssetId"]) or {}, grades[item["itemId"]], providers,
                      ranks[item["itemId"]], set_fields(item, editions[item["setEditionId"]],
                                                        local_sets[item["localSetId"]], related))
            for item in document["items"] if item["active"] and item["itemKind"] == "verified-printing"])


def with_stamps(images: dict, rows: list[dict]) -> list[dict]:
    """A representative render says on its face what it does not show (owner, #1368). A row whose prepared
    gallery face comes from the same original shows that face instead of the uncropped preview (2026-12-10)."""
    stamps = {row["itemId"]: row["stamp"] for row in images["galleryImages"] if "stamp" in row}
    faces = {row["itemId"]: row for row in images["galleryImages"]}
    for row in rows:
        face = faces.get(row["rowId"])
        if face and shows_face(row["image"], face):
            row["image"] = face["images"][1]["path"]
            row["imageRenditions"] = [[size["path"], size["width"]] for size in face["images"]]
            if face["scope"] != "exact-printing":
                row["imageKind"] = "reference"
        if row["rowId"] in stamps:
            row["imageStamp"] = stamps[row["rowId"]]
    return rows


def add_thumbs(rows: list[dict]) -> None:
    """The table's own small picture with its size, so a row keeps its height while the picture loads."""
    for row in rows:
        if row["image"]:
            renditions = row.setdefault("imageRenditions", [[row["image"], image_size(ROOT / row["image"])[0]]])
            thumb = thumb_path(renditions[0][0])
            row["thumb"] = [thumb, *image_size(ROOT / thumb)]


def proxy_image(gallery: dict, asset: dict) -> dict | None:
    """A proxy's picture by the owner's ranking (#1367, #1368): the exact gallery image, the own exact
    preview, then the official render the item shows as its preview, with the stamp saying what it lacks."""
    if gallery.get("scope") == "exact-printing":
        return {"path": gallery["images"][-1]["path"], "source": "gallery"}
    if asset.get("imageScope") == "exact-printing" and asset.get("preview"):
        return {"path": asset["preview"], "source": "preview"}
    if gallery.get("mediaKind") == "render" and gallery.get("source") == asset.get("path"):
        return {"path": gallery["images"][-1]["path"], "source": "render", "stamp": gallery.get("stamp")}
    return None


def add_proxy_images(rows: list, printings: dict, images: dict) -> None:
    galleries = {image["itemId"]: image for image in images["galleryImages"]}
    assets = {asset["assetId"]: asset for asset in images["assets"]}
    for row in rows:
        item_id = row["rowId"]
        row["proxyImage"] = proxy_image(galleries.get(item_id, {}),
                                        assets.get(printings[item_id]["imageAssetId"], {}))


# --- Shared card records: collection order, share pages and image review ---

def card_record(item: dict, language: str, artwork: dict, image: dict | None, printed: str | None) -> dict:
    card = {
        "id": item["itemId"], "group": artwork["artworkGroupId"], "name": item["localCardName"] or item["cardName"],
        "set": item["localSetName"], "setCode": item["localSetCode"], "printedSetCode": printed,
        "number": printed_number(item),
        "artist": artwork["artist"], "language": language, "edition": item["edition"], "finish": item["finish"],
        "foilPattern": item["foilPattern"], "markings": mark_values(item, "text"),
        "rarity": (item.get("rarity") or {}).get("display"),
        "distribution": (item["distribution"] or {}).get("name"), "cardSize": item["cardSize"],
        "date": item["releaseDate"], "datePrecision": item["releaseDatePrecision"],
        "approximate": item["releaseApproximate"], "kind": item["itemKind"],
        "status": item["finishVerificationStatus"], "note": item.get("researchNote"),
        "thumbnail": None, "preview": None, "imageSource": None, "imageScope": None,
        "sources": sorted(item["sourceLinks"]),
    }
    if image:
        sizes = image["images"]
        card.update(thumbnail=sizes[0]["path"], preview=sizes[-1]["path"],
                    imageSource=published_link(image["source"]), imageScope=image["scope"])
        card["_prepared"] = {"imageSizes": sizes, "imageWidth": sizes[-1]["width"], "imageHeight": sizes[-1]["height"],
                             "imageRecipe": image["recipe"], "mediaKind": image["mediaKind"]}
    return card


def placeholder_item(base: dict, row: dict) -> dict:
    """An open research hypothesis, shown beside the printing it varies."""
    return dict(base, itemId=row["id"], itemKind="research-placeholder", finish=row["finish"],
                foilPattern=row["foilPattern"], finishVerificationStatus=row["status"], researchNote=row["note"],
                distribution={"name": row["distribution"]} if row["distribution"] else None, markings=[],
                sourceLinks=row["sources"], releaseDate=None, releaseDatePrecision=None, releaseApproximate=False)


def chronological(cards: list) -> tuple[list, dict]:
    """A group sorts by its earliest verified printing, then set code and number; inside it the
    cards follow their `_order`. Also returns the table rank: date, artwork, then the rest of `_order`."""
    unplaced = (UNDATED, "", float("inf"))
    dates = {c["id"]: release_sort(c["date"]) if c["date"] else UNDATED for c in cards}
    group_keys = {}
    for c in filter(lambda c: c["kind"] == "verified-printing", cards):
        key = (dates[c["id"]], (c["setCode"] or "").casefold(), number_key(c["number"]))
        group_keys[c["group"]] = min(group_keys.get(c["group"], unplaced), key)
    cards.sort(key=lambda c: (group_keys.get(c["group"], unplaced), c["group"], c["_order"]))
    numbers = {group: n for n, group in enumerate(dict.fromkeys(c["group"] for c in cards), start=1)}
    for c in cards:
        c["artworkNumber"] = numbers[c["group"]]
        c.update(c.pop("_prepared", {}))
    table = sorted(cards, key=lambda c: (c["_order"][0], c["artworkNumber"], c["_order"][1:]))
    ranks = {c["id"]: n for n, c in enumerate(table)}
    for c in cards:
        del c["_order"]
    return cards, ranks


def card_records(document: dict, images: dict) -> tuple[list[dict], dict]:
    languages = {row["localizationId"]: row["displayName"] for row in document["localizations"]}
    language_order = {row["localizationId"]: row["displayOrder"] for row in document["localizations"]}
    artworks = artwork_index(images)
    prepared = {row["itemId"]: row for row in images["galleryImages"]}
    items = [row for row in document["items"] if row["active"]]
    by_id = {row["itemId"]: row for row in items}
    printed = {row["setEditionId"]: row["printedSetCode"] for row in document["setEditions"]}

    def card(item, image=None):
        made = card_record(item, languages[item["localizationId"]], artworks[item["artworkGroupId"]], image,
                           printed[item["setEditionId"]])
        made["_order"] = print_order(item, language_order)
        return made

    cards = [card(item, prepared.get(item["itemId"])) for item in items]
    cards += [card(placeholder_item(by_id[row["baseItemId"]], row)) for row in images["placeholders"]]
    return chronological(cards)


# --- pages ---

# Googlebot reads the first 2 MB of each file, so the table's rows are separate files beside the page (#1749).
ROW_PARTS = 3
ROW_FILES = tuple(f"collection-rows-{number + 1}.js" for number in range(ROW_PARTS))
INDEX_TEMPLATE = ROOT / "templates" / "index.html"
GALLERY_TEMPLATE = ROOT / "site" / "gallery.html"  # legacy gallery redirect, used in place
WANTED_TEMPLATE = ROOT / "templates" / "wanted.html"  # the unlinked wanted list (#1455)
# Owner-only decision record, read in place: the published licence wording must come from the record
# the publication gate enforces, never from a copy (AGENTS.md: owner files move unchanged).
DECISIONS = ROOT / "publication-decisions.json"
# The first line of each generated page names its generator and the file to edit instead.
INDEX_HEADER = "<!-- Generated by scripts/build.py. Do not edit index.html directly. -->"
# The site's own major version, shown in the footer. Raise it by hand for a redesign of the public
# site and tag that publish "v<N>" (owner, 2026-12-02); data and contract keep their own versions.
SITE_VERSION = "2"
SITE_DESCRIPTION = ("Physical Snorlax Pokemon TCG printings documented by language, edition and finish, each backed by "
                    "evidence. A printing without evidence stays an open question.")
GALLERY_HEADER = "<!-- Generated by scripts/build.py. Edit site/gallery.html instead. -->"
STAT_LABELS = (
    ("establishedLanguageClaims", "language claims confirmed"),
    ("languageClaimsNeedingEvidence", "language claims awaiting evidence"),
    ("adjudicatedNotPrinted", "ruled not printed"), ("disputedClaims", "disputed claims"),
    ("finishUnits", "finishes researched"), ("confirmedFinishUnits", "finishes confirmed"),
    ("activeItems", "catalogue entries"), ("evidenceRecords", "distinct sources"),
)


def json_block(element_id: str, payload) -> str:
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f'<script type="application/json" id="{element_id}">{text}</script>'


def row_part(name: str, rows: list) -> str:
    """One file of table rows, registered under a name that carries its content (#1749)."""
    return (f"(self.SNOREDEX_ROWS ??= {{}})[{json.dumps(name)}] = "
            + json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + ";\n")


def row_parts(rows: list) -> dict[str, list]:
    """The rows cut into ROW_PARTS even files, in order. A name changes with its rows: a page paired with
    another deploy's file finds no rows under the name it expects and says so instead of mixing two versions."""
    size = -(-len(rows) // ROW_PARTS)
    parts = {}
    for number in range(ROW_PARTS):
        part = rows[number * size:(number + 1) * size]
        digest = hashlib.sha256(json.dumps(part, sort_keys=True).encode()).hexdigest()[:10]
        parts[f"{number + 1}-{digest}"] = part
    return parts


def row_scripts(names) -> str:
    return "\n".join(f'<script src="{file}?v={name.split("-")[1]}"></script>'
                     for file, name in zip(ROW_FILES, names))


def static_cards(rows: list) -> str:
    """Every printing's page as a plain link, for readers and crawlers without JavaScript (#1749)."""
    def words(row):
        card = " ".join(filter(None, (row["name"], row["number"])))
        parts = [card, row["setName"], row["languageLabel"],
                 "" if row["edition"] == "none" else row["edition"],
                 " / ".join(finish["label"] for finish in row["finishDisplay"]), *row["patterns"], *row["markings"]]
        return kept_names(" · ".join(filter(None, parts)), {card, row["setName"], *row["markings"], row["edition"], *row["patterns"],
                                                               " / ".join(finish["label"] for finish in row["finishDisplay"])})
    return "<ul>\n" + "\n".join(f'<li><a href="cards/{row["rowId"]}/">{words(row)}</a></li>' for row in rows) + "\n</ul>"


# The collecting goals: a label and the collection filters it sets, one value each (#1791).
GOALS = (("All printings", {}), ("Snorlax cards", {"cameo": "no"}), ("Cameos", {"cameo": "only"}),
         ("1st Edition", {"edition": "1st Edition"}), ("Jumbo cards", {"size": "jumbo"}))
# What a row holds for a goal's filter; the same reading as matchesFilters in site/app.js.
GOAL_VALUES = {"cameo": lambda row: ["only" if row["cameo"] else "no"],
               "edition": lambda row: ["Error" if row["errorClass"] else row["edition"]],
               "size": lambda row: row["sizes"]}


def goal_links(rows: list) -> str:
    """The collecting goals above the filters (#1791), each with its number of printings. site/app.js reads a goal's
    filters from its address, so this list is the only place that names them."""
    links = []
    for label, filters in GOALS:
        count = sum(all(value in GOAL_VALUES[field](row) for field, value in filters.items()) for row in rows)
        assert count, f"the collecting goal {label!r} matches no printing"
        term = ' translate="no"' if "edition" in filters else ""  # as in the filter it sets (#1797)
        links.append(f'<a{term} href="?{html.escape(urlencode(filters))}#collection">{html.escape(label)} '
                     f'<span class="goal-count">{count}</span></a>')
    return "\n      ".join(links)


def language_links(rows: list) -> str:
    """The overview page of every language with a printing (#1760), in the owner's order."""
    names = dict.fromkeys(row["languageLabel"] for row in sorted(rows, key=lambda row: row["languageOrder"]))
    return " · ".join(f'<a href="{language_path(name)}">{html.escape(name)}</a>' for name in names)


def render(template: str, slots: dict) -> str:
    """Fill every {{name}} slot exactly; an unfilled or unknown slot is an error."""
    pattern = r"\{\{([a-z_:-]+)\}\}"
    assert set(re.findall(pattern, template)) == set(slots), "template slots differ from the values"
    return re.sub(pattern, lambda match: str(slots[match.group(1)]), template)




def cited_sources(claims: dict, evidence: dict) -> tuple[list, list, list, set]:
    """Attributing records (resolved provider-naming claims, finish sources, sourced release rows), all URLs."""
    resolved = [c for c in claims["languageClaims"] if c["repositoryVerdict"] in RESOLVED and c["providerId"]]
    sources = [s for p in claims["sourcePrintings"] for s in p["sources"]]
    releases = [r for r in claims["releaseRows"] if r["providerId"]]
    return resolved, sources, releases, cited_urls(claims, evidence, sources)


def cited_urls(claims: dict, evidence: dict, sources: list) -> set:
    urls = {c["sourceUrl"] for c in claims["languageClaims"]} | {r["sourceUrl"] for r in claims["releaseRows"]}
    urls |= {s["source"].get(key) for s in sources for key in ("url", "identityUrl")}
    urls |= {url for row in evidence["printingEvidence"] for url in row["sourceLinks"]}
    return urls - {None}


def source_counts(claims: dict, evidence: dict) -> dict:
    """The "N claims are attributed across M distinct sources" sentence, over the model:
    attributions = resolved language claims that name a provider + source-printing source records + release rows
    that name a source provider; unique URLs = distinct URLs across language-claim sourceUrl, finish-source url and
    identityUrl, release-row sourceUrl and item sourceLinks; non-URL evidence classes = the providers of category
    non-url-evidence that are actually cited; distinct sources = unique URLs + non-URL classes."""
    resolved, sources, releases, urls = cited_sources(claims, evidence)
    cited = {row["providerId"] for row in resolved + sources + releases}
    cited |= {row["languageEvidence"]["providerId"] for row in evidence["printingEvidence"] if "languageEvidence" in row}
    non_url = {p["providerId"] for p in evidence["providers"] if p["category"] == "non-url-evidence"} & cited
    return {"claimsAttributed": len(resolved) + len(sources) + len(releases), "uniqueUrls": len(urls),
            "nonUrlEvidenceClasses": len(non_url), "evidenceRecords": len(urls) + len(non_url)}


def page_counts(document: dict, claims: dict, evidence: dict) -> dict:
    """The index page's counts, over the language claims, finish units and items."""
    rows = claims["languageClaims"]
    status = Counter(row["applicationStatus"] for row in rows)
    units = claims["finishUnits"]
    return {
        "establishedLanguageClaims": status["exists"], "languageClaimsNeedingEvidence": status["needs-evidence"],
        "adjudicatedNotPrinted": status["not-printed"], "disputedClaims": status["disputed"],
        "finishUnits": sum(u["availabilityStatus"] != "not-applicable" for u in units),
        "confirmedFinishUnits": sum(u["availabilityStatus"] == "confirmed" for u in units),
        "activeItems": document["counts"]["activeItems"],
        "openLegacyClaims": sum(row["repositoryVerdict"] in ("pending", "needs-manual-review") for row in rows),
        **source_counts(claims, evidence),
    }


def stats_html(stats: list) -> str:
    return "".join(f'<div class="stat"><span class="n">{n}</span><span class="k">{html.escape(k)}</span></div>'
                   for n, k in stats)


def owner_photo_items(rows: list, printings: dict, images: dict, specimens: dict) -> dict:
    """Map displayed exact owner photos to their item, recording date, specimen ID and archive hash."""
    model = {"printings": printings, "specimens": specimens}
    assets = {asset["assetId"]: asset for asset in images["assets"]}
    items = {item["itemId"]: item for item in printings["printings"]}
    by_path = {SPECIMEN_DIR + specimen["photograph"]: specimen for specimen in specimens.values()
               if specimen.get("photograph") and specimen.get("photographedBy") == "collection owner"}
    shown = {}
    for row in rows:
        item_id = row["rowId"]
        if row["imageKind"] == "exact" and row["image"]:
            asset = assets.get(items[item_id]["imageAssetId"], {})
            if photo := credited_photo(model, by_path.get(asset.get("path")), asset, item_id):
                shown[item_id] = photo
    return shown


def credited_photo(model: dict, specimen: dict | None, asset: dict, item_id: str) -> tuple | None:
    if not specimen or asset["sha256"] != specimen.get("photographSha256"):
        return None
    try:
        _, printing = owner_specimen(model, specimen["specimenId"])
    except ValueError:
        return None
    if printing["itemId"] == item_id:
        return specimen["recordedAt"], specimen["specimenId"], asset["sha256"]
    return None


def latest_photo_html(rows: list, owner_items: dict) -> str:
    """The newest owner photograph among the table's printings, linked to its card page, and the way to all that is new."""
    news = f'<a class="news-link" href="{NEWS_PATH}">What\'s new</a>'
    photographed = [row for row in rows if row["rowId"] in owner_items and row.get("image")]
    if not photographed:
        return f'<div class="news">{news}</div>'
    row = max(photographed, key=lambda row: owner_items[row["rowId"]])
    where = " · ".join(filter(None, (row["setName"], row["number"], row["languageLabel"])))
    renditions = ", ".join(f"{path} {width}w" for path, width in row.get("imageRenditions", ())[:2])
    responsive = f' srcset="{html.escape(renditions)}" sizes="84px"' if renditions else ""
    return (f'<div class="news"><a class="latest" href="cards/{html.escape(row["rowId"])}/">'
            f'<img src="{html.escape(row["image"])}"{responsive} alt="{html.escape("Owner photo: " + row["name"] + ", " + where)}">'
            f'<span><small>Latest owner photo</small><strong translate="no">{html.escape(row["name"])}</strong>'
            f'{kept_names(where, {row["setName"], row["number"]})}</span></a>{news}</div>')


def headline_stats(rows: list, owner_items: dict, specimens: dict) -> list:
    """Count registered custody and distinct credited photos shown on exact printings."""
    return [(len(rows), "documented printings"), (len({row["languageLabel"] for row in rows}), "languages"),
            (sum(specimen["heldBy"] == "collection owner" for specimen in specimens.values()),
             "registered owner-held specimens"),
            (len({photo[2] for photo in owner_items.values()}), "documented owner photos shown")]


def licensor_contact(licensor: str) -> str:
    return "https://www.instagram.com/" + licensor.lower() + "/"


def licence_slots() -> dict:
    decisions = json.loads(DECISIONS.read_text(encoding="utf-8"))
    licensor = str(decisions.get("licensor") or "undecided")
    granted = decisions.get("licenseGrantsApproved") is True
    return {"licensor": html.escape(licensor),
            "licensor_contact": html.escape(licensor_contact(licensor)), "correction_contact": CORRECTION_CONTACT,
            "grants_state": f"<strong>in force</strong>, granted by {html.escape(licensor)}" if granted
            else "<strong>not yet operative</strong> until the owner records approval"}


def open_claims_note(count: int) -> str:
    """A scope warning that appears only while language claims are open (#68)."""
    return (f"<li><strong>{count} language claims are still open.</strong> They stay listed as "
            f"unresolved, not dropped.</li>" if count else "")


def discovery_slots(as_of: str) -> dict:
    """The homepage's head for search engines and shared links (#1754, #1755)."""
    licensor = str(json.loads(DECISIONS.read_text(encoding="utf-8")).get("licensor") or "undecided")
    return {"description": html.escape(SITE_DESCRIPTION), "site_url": ASSET_BASE_URL, "feed_link": feed_link(),
            "share_image": ASSET_BASE_URL + SHARE_IMAGE, "share_image_alt": html.escape(SHARE_IMAGE_ALT),
            "dataset": dataset(ASSET_BASE_URL, REPOSITORY, SITE_DESCRIPTION, as_of, licensor,
                               licensor_contact(licensor))}


def owner_marked(rows: list, owner_items: dict) -> list:
    """The rows with the owner's own photos marked as such."""
    return [row | {"imageKind": "owner"} if row["rowId"] in owner_items else row for row in rows]


def index_page(rows: list, parts: dict, meta: dict, counts: dict, owner_items: dict, specimens: dict,
               fingerprint: str) -> str:
    research = [(len(rows), "confirmed printings")] + [(counts[key], label) for key, label in STAT_LABELS]
    return render(INDEX_TEMPLATE.read_text(encoding="utf-8"), {
        "header": INDEX_HEADER, "headline": stats_html(headline_stats(rows, owner_items, specimens)),
        "latest": latest_photo_html(rows, owner_items), "goals": goal_links(rows),
        "site_version": SITE_VERSION, "contract_version": CATALOGUE_META["schemaVersion"],
        "data_as_of": html.escape(meta["dataAsOf"]),
        "stats": stats_html(research),
        "needs_evidence": counts["languageClaimsNeedingEvidence"],
        "open_claims_note": open_claims_note(counts["openLegacyClaims"]),
        "claims_attributed": counts["claimsAttributed"], "evidence_records": counts["evidenceRecords"],
        "unique_urls": counts["uniqueUrls"], "non_url_classes": counts["nonUrlEvidenceClasses"],
        **licence_slots(), **discovery_slots(meta["dataAsOf"]),
        "language_links": language_links(rows), "static_cards": static_cards(rows), "row_scripts": row_scripts(parts), "block:data-coverage": json_block("data-coverage", COVERAGE),
        "block:data-meta": json_block("data-meta", {"catalogueFingerprint": fingerprint, "rowParts": list(parts)}),
        "block:data-labels": json_block("data-labels", PAGE_LABELS),
    })


def wanted_page(points: list, meta: dict) -> str:
    return render(WANTED_TEMPLATE.read_text(encoding="utf-8"), {
        "header": "<!-- Generated by scripts/build.py. Do not edit wanted.html directly. -->",
        "data_as_of": html.escape(meta["dataAsOf"]), "block:wanted": json_block("wanted", points)})


def gallery_page() -> str:
    text = GALLERY_TEMPLATE.read_text(encoding="utf-8")
    assert text.count("<!-- GALLERY_HEADER -->") == 1
    return text.replace("<!-- GALLERY_HEADER -->", GALLERY_HEADER)


# --- snoredex.sqlite ---

SCHEMA_SQL = ROOT / "templates" / "schema.sql"
DATABASE_SCHEMA = ("snoredex-database", "6.0.0")
APPLICATION_ID = 0x534E4F52  # "SNOR", so `file` and readers can tell the file from other SQLite files
OWNER_ADJUDICATIONS = ROOT / "data" / "owner_adjudications.json"  # owner file, read in place
SPECIMENS = ROOT / "data" / "specimens.json"  # curated specimen store, read in place


def snake(key: str) -> str:
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", key).lower()


def sql_value(value):
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return int(value) if isinstance(value, bool) else value


def sql_row(record: dict, columns: list) -> list:
    """A model record as a row: snake_case names, JSON for nested values; every field must land."""
    row = {}
    for key, value in record.items():
        name = snake(key)
        row[name + "_json" if name + "_json" in columns else name] = value
    assert set(row) <= set(columns), sorted(set(row) - set(columns))
    return [sql_value(row.get(column)) for column in columns]


def insert(db, table: str, records) -> None:
    columns = [row[1] for row in db.execute(f'PRAGMA table_info("{table}")')]
    db.executemany(f'INSERT INTO "{table}" VALUES ({", ".join("?" * len(columns))})',
                   [sql_row(record, columns) for record in records])


def without_keys(record: dict, *keys: str) -> dict:
    return {key: value for key, value in record.items() if key not in keys}


def source_printing_rows(items: list, assets: dict, source_printings: list) -> list[dict]:
    """Source printings resolved: the item that carries one supplies the facts they share."""
    carried = {row["sourcePrintingId"]: row for row in items if row["sourcePrintingId"]}
    rows = []
    for rec in source_printings:
        item = carried.get(rec["sourcePrintingId"])
        base = rec if item is None else {
            "finishUnitId": item["finishUnitId"], "finish": item["finish"], "foilPattern": item["foilPattern"],
            "cardSize": item["cardSize"], "finishVerificationStatus": item["finishVerificationStatus"],
            "distribution": item["distribution"], "markings": item["markings"]}
        rows.append({"sourcePrintingId": rec["sourcePrintingId"], "itemId": (item or {}).get("itemId"),
                     **without_keys(base, "sourcePrintingId", "productId", "releaseDate", "image", "sources"),
                     "finishFamily": CATALOGUE_FAMILY.get(base["finish"]), "productId": rec.get("productId"),
                     "releaseDate": rec.get("releaseDate"),
                     "imagePath": rec.get("image", assets.get((item or {}).get("imageAssetId"))),
                     "samePrintingAs": rec.get("samePrintingAs")})
    return rows


def printing_records(document: dict, evidence: dict) -> list[dict]:
    providers = {row["providerId"]: row for row in evidence["providers"]}
    grades = {row["itemId"]: row for row in evidence["printingEvidence"]}
    records = []
    for item in sorted(document["items"], key=lambda row: row["itemId"]):
        grade = grades[item["itemId"]]
        language = grade.get("languageEvidence") or {}
        records.append({**without_keys(item, "legacyChecklistIds", "markings", "sourceLinks"),
                        "languageProviderId": language.get("providerId"),
                        "languageCorroborated": language.get("corroborated"),
                        "languageCheckable": language.get("checkable"), "dateSource": date_source(grade, providers)})
    return records


def printing_children(items: list) -> list[tuple]:
    items = sorted(items, key=lambda row: row["itemId"])
    return [
        ("printing_legacy_ids", ({"itemId": i["itemId"], "legacyChecklistId": legacy}
                                 for i in items for legacy in i["legacyChecklistIds"])),
        ("printing_markings", ({"itemId": i["itemId"], "markingOrder": n, **mark}
                               for i in items for n, mark in enumerate(i["markings"]))),
        ("printing_source_links", ({"itemId": i["itemId"], "url": url}
                                   for i in items for url in i["sourceLinks"])),
    ]


def source_records(source_printings: list):
    for rec in source_printings:
        for order, entry in enumerate(rec["sources"]):
            source = entry["source"]
            yield {"source_printing_id": rec["sourcePrintingId"], "source_order": order, "provider_id": entry["providerId"],
                   "url": source.get("url"), "identity_url": source.get("identityUrl"),
                   "source_type": source["sourceType"], "evidence": source["evidence"],
                   "source_authority": source.get("sourceAuthority"), "coverage": source.get("coverage"),
                   "checked_at": source.get("checkedAt"), "source_json": source}


def public_specimen(specimen: dict) -> dict:
    """Keep provenance, but not a local filing location, in the downloadable SQLite."""
    source = specimen.get("photographSource")
    if isinstance(source, str) and re.match(r"^(?:[A-Za-z]:|[/\\]|~[/\\]|file:)", source.strip(), re.IGNORECASE):
        return without_keys(specimen, "photographSource")
    return specimen


def specimen_row(specimen: dict) -> dict:
    """A specimen as a row; the two photograph and projection switches only steer the checks here."""
    same = specimen.get("sameCardAs") or {}
    return {**without_keys(public_specimen(specimen), "citedBy", "sameCardAs", "photographAllowSmall", "allowUnprojected"),
            "sameCardAsSpecimenId": same.get("specimenId"), "sameCardAsBasis": same.get("basis")}


def specimen_citations(specimens: list, items: list, claims: list):
    """What each specimen backs. Only a reference that names one item is resolved to it, never a set and number."""
    named = {ref: item["itemId"] for item in items
             for ref in (item["itemId"], item["sourcePrintingId"], *item["sourceClaimRefs"]) if ref}
    units = {claim["unitId"] for claim in claims}
    for specimen in specimens:
        for ref in sorted(set(specimen["citedBy"])):
            yield {"specimenId": specimen["specimenId"], "citedRef": ref, "itemId": named.get(ref),
                   "unitId": ref if ref in units else None}


def renamed(record: dict, names: dict) -> dict:
    return {names.get(key, key): value for key, value in record.items()}


def by_adjudication(records: list) -> list:
    return sorted(records, key=lambda row: row["adjudicationId"])


def claim_tables(model: dict) -> list[tuple]:
    claims = model["claims"]
    units = claims["finishUnits"]
    owner = json.loads(OWNER_ADJUDICATIONS.read_text(encoding="utf-8"))
    specimens = sorted(json.loads(SPECIMENS.read_text(encoding="utf-8"))["specimens"], key=lambda row: row["specimenId"])
    return [
        ("legacy_products", claims["legacyProducts"]),
        ("owner_adjudications", by_adjudication(owner["decisions"])),
        ("language_claims", claims["languageClaims"]),
        ("release_rows", (dict(row, dateSort=release_sort(row["releaseDate"])) for row in claims["releaseRows"])),
        ("finish_units", ({**without_keys(unit, "products"), "availableFinishes": available_finishes(unit)} for unit in units)),
        ("finish_unit_products", ({"finishUnitId": u["finishUnitId"], **p} for u in units for p in u["products"])),
        ("source_printings", model["sourcePrintings"]),
        ("source_printing_sources", source_records(claims["sourcePrintings"])),
        ("finish_adjudications", by_adjudication(owner["finishDecisions"])),
        ("rarity_finish_rules", (renamed(row, {"from": "releasedFrom", "before": "releasedBefore"})
                                 for row in by_adjudication(owner["rarityFinishRules"]))),
        ("specimens", map(specimen_row, specimens)),
        ("specimen_citations", specimen_citations(specimens, model["document"]["items"], claims["languageClaims"])),
    ]


def model_tables(model: dict) -> list[tuple]:
    document, images, sets = model["document"], model["images"], model["sets"]
    previews = {row["assetId"]: row.get("preview") for row in images["assets"]}
    return [
        ("metadata", ({"key": k, "value": v} for k, v in sorted(model["metadata"].items()))),
        ("languages", sets["languages"]),
        ("localizations", document["localizations"]),
        ("release_events", sets["releaseEvents"]),
        ("local_sets", document["localSets"]),
        ("set_editions", (without_keys(row, "releaseSource") for row in document["setEditions"])),
        ("set_edition_codes", sets["setEditionCodes"]),
        ("cardmarket_variant_sets", sets["cardmarketVariantSets"]),
        ("locality_markers", sets["localityMarkers"]),
        ("set_relation_types", sets["setRelationTypes"]),
        ("set_relations", sets["setRelations"]),
        ("works", document["works"]),
        ("assets", (dict(row, preview=previews[row["assetId"]]) for row in document["assets"])),
        ("providers", model["evidence"]["providers"]),
        ("printings", printing_records(document, model["evidence"])),
        *printing_children(document["items"]),
        ("gallery_images", images["galleryImages"]),
        ("artworks", images["artworks"]),
        ("gallery_placeholders", images["placeholders"]),
    ]


def database_metadata(document: dict) -> dict:
    return {"schema": DATABASE_SCHEMA[0], "schema_version": DATABASE_SCHEMA[1],
            "data_as_of": document["meta"]["dataAsOf"],
            "catalogue_fingerprint": document["meta"]["catalogueFingerprint"],
            "catalogue_schema_version": document["meta"]["schemaVersion"],
            "candidate_universe_id": COVERAGE["candidateUniverseId"],
            "legacy_source_commit": COVERAGE["sourceCommit"], "asset_attribution_json": sql_value(ATTRIBUTION)}


def schema_sql() -> str:
    """The schema with every `{list}` filled in from the closed lists, so each list stands in one place."""
    return re.sub(r"\{([a-z-]+)\}", lambda m: ", ".join(f"'{term}'" for term in sorted(vocabulary(m[1]))),
                  re.sub(r"^--.*\n", "", SCHEMA_SQL.read_text(encoding="utf-8"), flags=re.MULTILINE))


def unindexed_foreign_keys(db) -> list:
    """Foreign key columns that no index leads with; SQLite would read the whole table to follow one back."""
    return db.execute("""SELECT t.name, f."from" FROM sqlite_master t, pragma_foreign_key_list(t.name) f
        WHERE t.type = 'table' AND NOT EXISTS (
            SELECT 1 FROM pragma_index_list(t.name) i, pragma_index_info(i.name) c
            WHERE c.seqno = 0 AND c.name = f."from")""").fetchall()


def write_database(path: Path, model: dict) -> dict:
    """Build the database from the model; the schema file is the contract. Returns rows per table."""
    path.unlink(missing_ok=True)
    db = sqlite3.connect(path)
    major, minor, patch = map(int, DATABASE_SCHEMA[1].split("."))
    db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
    db.execute(f"PRAGMA user_version = {major * 10000 + minor * 100 + patch}")
    db.executescript(schema_sql())
    for table, records in model_tables(model) + claim_tables(model):
        insert(db, table, records)
    db.commit()
    db.execute("VACUUM")
    integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
    broken = db.execute("PRAGMA foreign_key_check").fetchall()
    tables = [row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY rowid")]
    counts = {name: db.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0] for name in tables}
    unindexed = unindexed_foreign_keys(db)
    db.close()
    assert integrity == "ok" and not broken and not unindexed, (integrity, broken[:5], unindexed)
    return counts


def read_model() -> list[dict]:
    return [read(name) for name in ("printings.json", "sets.json", "images.json", "evidence.json", "claims.json")]


def catalogue_text(document: dict | None = None) -> str:
    """collector_catalogue.json as this checkout builds it."""
    return json.dumps(document or catalogue(*read_model()), ensure_ascii=False, indent=2) + "\n"


def write_outputs(out: Path) -> str:
    """Build everything from data/ into `out`; returns a one-line summary. Every file replaces the old one
    whole, so a build beside a running test or server leaves neither with half a file."""
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".build-", dir=out) as folder:
        summary = build_into(Path(folder))
        for path in Path(folder).iterdir():
            path.replace(out / path.name)
    return f"{out}: {summary}"


def build_into(out: Path) -> str:
    printings_doc, sets, images, evidence, claims = read_model()
    printings = {row["itemId"]: row for row in printings_doc["printings"]}
    document = catalogue(printings_doc, sets, images, evidence, claims)
    cards, ranks = card_records(document, images)
    rows = table_rows(document, images, evidence, ranks)
    add_proxy_images(rows, printings, images)
    add_thumbs(rows)
    specimens = {row["specimenId"]: row for row in json.loads(SPECIMENS.read_text(encoding="utf-8"))["specimens"]}
    owner_items = owner_photo_items(rows, printings_doc, images, specimens)
    rows = owner_marked(rows, owner_items)
    parts = row_parts(rows)
    # dataAsOf, the data cutoff, is stored in data/printings.json meta and bumped by hand with a data change.
    # The pages state no build time; the published site reads its publication time from the deployment record.
    texts = {
        "collector_catalogue.json": catalogue_text(document),
        "index.html": index_page(rows, parts, printings_doc["meta"],
                                 page_counts(document, claims, evidence), owner_items, specimens,
                                 document["meta"]["catalogueFingerprint"]),
        "gallery.html": gallery_page(),
        "wanted.html": wanted_page(wanted_points(document, claims, images, sets, rows), printings_doc["meta"]),
    }
    texts |= {file: row_part(name, part) for file, (name, part) in zip(ROW_FILES, parts.items())}
    for name, text in texts.items():
        (out / name).write_text(text, encoding="utf-8", newline="\n")
    counts = write_database(out / "snoredex.sqlite", {
        "document": document, "images": images, "sets": sets, "evidence": evidence,
        "claims": claims, "metadata": database_metadata(document),
        "sourcePrintings": source_printing_rows(document["items"], {a["assetId"]: a["path"] for a in images["assets"]},
                                           claims["sourcePrintings"])})
    seeded = collection.init(out / "snoredex-tracker-template.sqlite", out / "snoredex.sqlite", force=True)
    return (f"{len(document['items'])} items, {len(rows)} rows, {len(cards)} image-review cards; "
            f"{document['meta']['catalogueFingerprint']}; snoredex.sqlite {sum(counts.values())} rows in "
            f"{len(counts)} tables; tracker template {seeded} items")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--out", type=Path, default=ROOT, help="directory to write into (default: the repository)")
    mode.add_argument("--catalogue", type=Path, metavar="FILE", help="write only the catalogue, to FILE")
    args = parser.parse_args()
    if args.catalogue:
        args.catalogue.write_text(catalogue_text(), encoding="utf-8", newline="\n")
        return 0
    print(write_outputs(args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())

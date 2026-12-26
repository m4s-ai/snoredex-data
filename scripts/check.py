#!/usr/bin/env python3
"""Validate the canonical model in data/: format, schema, references and domain rules.

Observational: reads data/ and, in place, the owner adjudications, the specimen register and the
retained evidence JSON; writes nothing.

    python scripts/check.py              # exit 0 when every rule holds, 1 otherwise
    python scripts/check.py --selftest   # each rule fires on exactly its own mutation
    python scripts/check.py --photos DIR # also verify the originals in a photo-repository checkout

The specimen originals live in the photo repository m4s-ai/snoredex-photos under the same path
(verification/specimens/...). The offline rules prove that every specimen path in data/ is a
photograph the register names, with the register's SHA-256 on its asset; --photos proves that each
registered photograph exists in the checkout with those bytes and carries no GPS metadata (the photo
repository is public). --photos is run at intake and after changing photographs, not in regen.py or
CI. A photograph no record names yet is only noted: an intake pushes it first.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

from expect import FAMILY, RARITY_CLASSES, assigned_profiles, rarity_class, rule_holds
from owner_photo import photographer_problem

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
FILES = ("printings", "sets", "images", "evidence", "claims", "sources")
OWNER = ROOT / "verification" / "owner_adjudications.json"
SPECIMENS = ROOT / "verification" / "specimens.json"
PHOTO_DIR = "verification/specimens/"  # the originals' path, in the photo repository
TEXTS = frozenset((".json", ".html", ".md", ".txt", ".py", ".tsv", ".sha256"))  # retained evidence that is no image

NONE = type(None)
S, OS, I, B, OB, L, D, OD = (str,), (str, NONE), (int,), (bool,), (bool, NONE), (list,), (dict,), (dict, NONE)
RESOLVED = ("confirmed", "contradicted")  # the verdicts that resolve a claim
GRANULARITIES = frozenset(("specimen-or-card", "product-or-set", "market-or-era", "sibling-derived",
                           "unclassified"))  # how far a claim's evidence reaches
FINISHES = frozenset(("non-holo", "holo", "reverse-holo", "mirror-holo", "unknown"))  # technical finishes
COMPLETENESS = frozenset(("owner-adjudicated", "positive-evidence-only", "pending", "not-applicable"))
# a set or edition is identified, or a placeholder awaiting its local code (build.py edition_record)
IDENTITY = frozenset(("identified", "needs-local-identifier"))
MARKING_ROLES = frozenset(("print-identity", "reverse-holo-treatment", "distribution-promo"))
MAPPED, UNMAPPED = ("mapped", "mapped-by-explicit-equivalence"), ("needs-explicit-equivalence", "unmapped")
SPECIMEN_PROVIDERS = ("inspected-specimen", "cardmarket-listing-photo", "seller-listing-photo")  # cite a SPEC (S14)


def enum(*values) -> frozenset:
    return frozenset(values)


PRECISION = enum("day", "month", "year", None)
# collection -> (id field, sort field, fields); a field ending in "?" may be absent.
COLLECTIONS = {
    "printings.printings": ("itemId", "itemId", {
        "itemId": S, "identityAnchor": S, "legacyChecklistIds": L, "active": B,
        "itemKind": enum("verified-printing", "finish-candidate", "research-placeholder"),
        "progressClass": enum("current-known", "research"), "workId": OS,
        "workMappingState": enum(*MAPPED, *UNMAPPED), "setEditionId": S, "cardReleaseId": S,
        "physicalPrintingId": OS, "sourcePrintingId": OS, "finishUnitId": S, "sourceClaimRefs": L,
        "cardName": S, "localCardName": OS, "collectorNumber": OS, "collectorNumberDenominator": OS,
        "edition": enum("1st Edition", "Unlimited", None),
        "editionAssignmentStatus": enum("assigned", "not-applicable", "unresolved"),
        # the finish-status vocabulary; the table shows a status pill for every value but pending (build.py finish_view)
        "finishVerificationStatus": enum("pending", "other-product", "unmapped", "marketplace-claimed",
                                         "owner-attested", "observed", "confirmed"),
        "finish": FINISHES | {None}, "finishGroupId": S, "foilPattern": OS, "markings": L, "distribution": OD,
        "cardSize": S, "errorClass": OS, "rarity": D, "completenessStatus": COMPLETENESS,
        "completenessEvidence?": D, "imageAssetId": OS, "releaseDate?": OS, "releaseDatePrecision?": PRECISION,
        "releaseApproximate?": B, "artist?": S}),
    "printings.meta": (None, None, {"dataAsOf": S, "previousFingerprint": OS,
                                    "legacyQuality": D}),
    "sets.meta": (None, None, {"schemaVersion": enum("1.1.0")}),
    "sets.localizations": ("localizationId", "localizationId", {
        "localizationId": S, "locality": S, "languageId": S, "language": S, "languageTag": S, "script": OS,
        "displayName": S, "displayOrder": I}),
    "sets.languages": ("languageCode", "displayOrder", {
        "languageCode": S, "sourceName": S, "displayName": S, "region": S, "displayOrder": I}),
    "sets.localSets": ("localSetId", "localSetId", {
        "localSetId": S, "locality": S, "localSetCode": OS, "baseSetCode?": S, "localSetName": OS, "productKind": S,
        "identityState": IDENTITY, "sourceRefs": L, "finishRule?": D}),
    "sets.setEditions": ("setEditionId", "setEditionId", {
        "setEditionId": S, "localSetId": S, "localizationId": S, "identityState": IDENTITY, "releaseDate": OS,
        "releaseDatePrecision": PRECISION, "releaseApproximate": B, "releaseEventId": OS}),
    "sets.releaseEvents": ("releaseEventId", "releaseEventId", {  # an edition's date and its source
        "releaseEventId": S, "releaseDate": S, "releaseDatePrecision": PRECISION - {None}, "releaseApproximate": B,
        "providerId": S, "sourceUrl": OS, "sourceRef": OS, "evidence": S, "checkedAt": OS}),
    "sets.setEditionCodes": ("setEditionId", "setEditionId", {  # the set code an edition prints, and its proof
        "setEditionId": S, "printedSetCode": S, "printedBaseCode": OS, "localityMarker": OS, "providerId": S,
        "sourceRef": OS, "sourceUrl": OS, "evidence": OS, "corroborated": B, "checkedAt": S}),
    "sets.works": ("workId", "workId", {"workId": S, "cardKey": S}),
    # Cardmarket bookkeeping: the x-prefixed Cardmarket code of a base set, never a local set of its own
    "sets.cardmarketVariantSets": ("variantOfLocalSetId", "variantOfLocalSetId", {
        "variantOfLocalSetId": S, "cardmarketSetCode": S, "variantPrefix": S, "checkedAt": S}),
    "sets.localityMarkers": ("localizationId", "localizationId", {  # one printed marker per localization
        "localizationId": S, "marker": S, "status": enum("active", "retired"), "sourceRef": S}),
    "sets.setRelationTypes": ("relationTypeId", "relationTypeId", {  # rules read these properties, not names
        "relationTypeId": S, "label": S, "description": S, "symmetric": B, "mergesAvailability": B,
        "requiresCoverage": B, "status": enum("active", "retired"), "addedAt": S}),
    "sets.finishProfiles": ("profileId", "profileId", {  # a set's finishes per rarity class (expect.py, #1452)
        "profileId": S, "localSetId": S, "rarityClass": RARITY_CLASSES,
        "expects": L, "excludes": L, "itemIds": L, "basis": enum("owner-adjudication", "source-stated", None),
        "adjudicationId": OS, "providerId": OS, "sourceUrl": OS, "sourceRef": OS, "evidence": OS, "note": S}),
    "sets.finishRules": ("ruleId", "ruleId", {
        "ruleId": S, "name": S, "byRarity": D, "basis": enum("owner-approved-inventory"), "sourceRef": S}),
    "sets.setRelations": ("relationId", "relationId", {
        "relationId": S, "fromLocalSetId": S, "toLocalSetId": S, "relationType": S,
        "coverage": enum("full", "partial", None), "cardRange": OS, "note": OS, "differences": L,
        "basis": enum("source-stated", "owner-attested"), "providerId": S, "sourceUrl": OS, "sourceRef": OS,
        "evidence": S, "checkedAt": S, "decidedBy": S}),
    "images.assets": ("assetId", "assetId", {
        "assetId": S, "path": S, "sha256": S, "imageScope": enum("exact-printing", "card-release", "legacy-product"),
        "altTextBasis": S, "preview?": S}),
    "images.galleryImages": ("itemId", "itemId", {
        "itemId": S, "recipe": S, "mediaKind": enum("photo", "render"),
        "scope": enum("exact-printing", "representative"), "source": S, "images": L,
        "stamp?": S}),  # what a representative image does not show, written onto it (owner, #1368)
    "images.artworkGroups": ("cardReleaseId", "cardReleaseId", {"cardReleaseId": S, "group": S}),
    # one illustration; a cameo shows Snorlax on a card that does not name it (#1452)
    "images.artworks": ("group", "group", {"group": S, "cameo": B}),
    "images.placeholders": ("id", "id", {
        "id": S, "baseItemId": S, "finish": FINISHES, "foilPattern": OS, "distribution": OS, "status": S,
        "note": OS, "sources": L}),
    "evidence.providers": ("providerId", "providerId", {
        "providerId": S, "displayName": S, "organization": OS, "homepage": OS, "category": S, "authorityTier": I,
        "coverage": S, "usedFor": L, "attribution": S, "notes": S, "hosts": L,
        "supportsAbsence?": B, "absenceScopes?": L}),  # declared so that E9, not the schema, owns them
    "evidence.printings": ("itemId", "itemId", {
        "itemId": S, "sourceLinks": L, "languageEvidence?": D, "dateSource?": OD}),
    "sources.meta": (None, None, {"schema": enum("snoredex-sources"), "schemaVersion": enum("1.0.0")}),
    "sources.sources": ("sourceId", "sourceId", {  # what a rarity, a local set or a finish rests on
        "sourceId": S, "kind": enum("rarity", "local-set", "finish"), "providerIds": L, "urls": L,
        "evidencePath": OS, "specimenIds": L, "statedValue": OS, "checkedAt": OS, "note": OS}),
    "claims.meta": (None, None, {"legacyDatabase": D}),
    "claims.legacyProducts": ("productId", "productId", {
        "productId": I, "cardName": S, "setCode": S, "collectorNumber": OS, "setName": S, "rarity": OS,
        "variantToken": S, "variantName": OS, "variantNameSource": OS, "cardKey": OS, "market": S,
        "isCodeCard": B, "artist": OS, "artistSource": OS, "artistSourceUrl": OS, "imagePath": S,
        "imageUrl": S, "cardmarketUrl": S, "axes": L}),
    "claims.languageClaims": ("unitId", "unitId", {
        "unitId": S, "productId": I, "languageCode": S,
        "repositoryVerdict": enum("confirmed", "contradicted", "needs-manual-review", "pending", "out-of-scope"),
        "applicationStatus": enum("exists", "needs-evidence", "not-printed", "disputed", "unresolved",
                                  "out-of-scope"),
        "adjudicationId": OS, "providerId": OS, "corroborated": OB, "sourceUrl": OS, "sourceRef": OS,
        "sourceType": OS, "evidence": OS, "evidenceGranularity": GRANULARITIES | {None},
        "evidenceInference": OS, "checkedAt": OS, "editions": L}),
    "claims.releaseRows": ("rowId", "rowId", {
        "rowId": S, "productId": I, "edition": S, "releaseDate": S, "datePrecision": PRECISION - {None},
        "dateApproximate": B, "sourceProviderId": OS, "sourceUrl": OS, "sourcePage": OS, "sourceField": OS}),
    "claims.finishUnits": ("finishUnitId", "finishUnitId", {
        "finishUnitId": S, "cardName": S, "setCode": S, "collectorNumber": OS, "languageCode": S,
        "applicabilityStatus": enum("applicable", "not-applicable"),  # the finish-unit state vocabularies
        "availabilityStatus": enum("confirmed", "owner-attested", "marketplace-claimed", "pending", "not-applicable"),
        "completenessStatus": COMPLETENESS,
        "productMappingStatus": enum("confirmed", "partial", "pending", "not-applicable"),
        "patternStatus": enum("confirmed", "partial", "pending", "not-applicable"),
        "availableFinishes": L, "finishStatus": D, "unresolved": L, "products": L}),
    "claims.finishPrintings": ("printingId", "printingId", {
        "printingId": S, "productId?": I, "releaseDate?": S, "image?": OS, "sources": L, "finishUnitId?": S,
        "finish?": FINISHES, "foilPattern?": OS, "cardSize?": S,
        "verificationStatus?": enum("confirmed", "owner-attested", "marketplace-claimed", "pending"),
        "distribution?": OD, "markings?": L, "physicalPrintingId?": S}),
}


def dump(document: dict) -> str:
    """The data/ format: top-level keys in order, one record (or header object) per line."""
    line = lambda value: json.dumps(value, ensure_ascii=False)
    parts = []
    for key, value in document.items():
        if isinstance(value, list) and value:
            parts.append(f"{line(key)}: [\n" + ",\n".join(map(line, value)) + "\n]")
        else:
            parts.append(f"{line(key)}: {line(value)}")
    return "{\n" + ",\n".join(parts) + "\n}\n"


def load(root: Path = ROOT) -> dict:
    raw = {name: (root / "data" / f"{name}.json").read_bytes() for name in FILES}
    model = {}
    for name in FILES:  # a BOM is tolerated here and reported by the format rule
        try:
            model[name] = json.loads(raw[name].decode("utf-8-sig"))
        except ValueError as error:  # UnicodeDecodeError and JSONDecodeError
            raise SystemExit(f"check: data/{name}.json is not UTF-8 JSON: {error}")
    owner = json.loads((root / "verification/owner_adjudications.json").read_text(encoding="utf-8"))
    specimens = json.loads((root / "verification/specimens.json").read_text(encoding="utf-8"))["specimens"]
    photographs = {PHOTO_DIR + row["photograph"]: row.get("photographSha256") for row in specimens if row.get("photograph")}
    evidence = {path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
                for path in sorted((root / "verification/evidence").rglob("*.json"))}
    located = {path.relative_to(root).as_posix(): carries_location(path.read_bytes())
               for path in sorted((root / "verification/evidence").rglob("*"))
               if path.is_file() and path.suffix.lower() not in TEXTS}
    folder = root / "verification/evidence"
    retained = {path.relative_to(root).as_posix() for path in (folder, *folder.rglob("*"))}
    return dict(model, raw=raw, owner=owner, evidence_paths=retained, specimens={row["specimenId"]: row for row in specimens},
                photographs=photographs, evidence_files=evidence, evidence_images=located)


def rows(model: dict, name: str) -> list:
    file, collection = name.split(".")
    value = model[file].get(collection, [])
    return [value] if collection == "meta" else value


def ids(model: dict, name: str, key: str | None = None) -> set:
    return {row[key or COLLECTIONS[name][0]] for row in rows(model, name)}


def missing(pairs, targets: set) -> tuple[int, list]:
    """References that do not resolve; None means "no reference"."""
    pairs = list(pairs)
    return len(pairs), [f"{label} -> {value}" for label, value in pairs if value is not None and value not in targets]


def failing(records, test, label) -> tuple[int, list]:
    records = list(records)
    return len(records), [label(row) for row in records if test(row)]


# --- format and schema ---

def file_format(model: dict) -> tuple[int, list]:
    errors = [f"{name}.json is not in canonical form (UTF-8, LF, no BOM, one record per line)"
              for name in FILES if model["raw"][name] != dump(model[name]).encode("utf-8")]
    return len(FILES), errors


def id_order(model: dict) -> tuple[int, list]:
    errors, total = [], 0
    for name, (key, sort, _) in COLLECTIONS.items():
        if key is None:
            continue
        records = rows(model, name)
        total += len(records)
        dupes = [value for value, n in Counter(row.get(key) for row in records).items() if n > 1]
        order = [row.get(sort) for row in records]
        errors += [f"{name}: duplicate {key} {value}" for value in dupes]
        if order != sorted(order, key=lambda value: (type(value).__name__, value)):
            errors.append(f"{name}: records are not sorted by {sort}")
    return total, errors


def bad_value(value, spec) -> bool:
    if isinstance(spec, frozenset):  # a bool is not the integer it compares equal to
        return isinstance(value, bool) or not isinstance(value, (str, int, NONE)) or value not in spec
    return type(value) not in spec


def record_errors(name: str, record: dict, fields: dict) -> list:
    declared = {field.rstrip("?"): spec for field, spec in fields.items()}
    label = f"{name}:{record.get(COLLECTIONS[name][0]) if COLLECTIONS[name][0] else 'meta'}"
    errors = [f"{label}: unknown field {field}" for field in record if field not in declared]
    errors += [f"{label}: missing {field}" for field in fields if not field.endswith("?") and field not in record]
    errors += [f"{label}: {field}={record[field]!r} has the wrong type or value"
               for field, spec in declared.items() if field in record and bad_value(record[field], spec)]
    return errors


def schema(model: dict) -> tuple[int, list]:
    errors, total = [], 0
    for file in FILES:
        known = {name.split(".")[1] for name in COLLECTIONS if name.startswith(file + ".")}
        errors += [f"{file}.json: unknown collection {key}" for key in set(model[file]) - known]
        errors += [f"{file}.json: missing collection {key}" for key in known - set(model[file])]
    for name, (_, _, fields) in COLLECTIONS.items():
        for record in rows(model, name):
            total += 1
            errors += record_errors(name, record, fields)
    return total, errors + finish_rule_schema(model)


ASSIGNMENT_FIELDS = {"ruleId": S, "basis": enum("owner-adjudication", "source-stated", None),
                     "adjudicationId": OS, "providerId": OS, "sourceUrl": OS, "sourceRef": OS, "evidence": OS,
                     "itemIdsByRarity": D}


def valid_finish_clause(clause: object) -> bool:
    allowed = FINISHES - {"unknown"}
    return (isinstance(clause, dict) and clause.keys() == {"expects", "excludes"} and all(
        isinstance(values, list) and all(not bad_value(value, allowed) for value in values)
        and len(values) == len(set(values)) for values in clause.values())
        and set(clause["expects"]).isdisjoint(clause["excludes"]))


def rule_definition_errors(rule: dict) -> list:
    clauses = rule.get("byRarity")
    if not isinstance(clauses, dict):
        return []  # the top-level record check reports this
    if not clauses or clauses.keys() - RARITY_CLASSES or not all(map(valid_finish_clause, clauses.values())):
        return [f"{rule.get('ruleId')}: invalid rarity clauses"]
    return []


def assignment_errors(row: dict) -> list:
    assignment = row.get("finishRule")
    if not isinstance(assignment, dict):
        return []  # absent, or already reported by the top-level record check
    local_id = row["localSetId"]
    if assignment.keys() != ASSIGNMENT_FIELDS.keys() or any(
        bad_value(assignment[key], spec) for key, spec in ASSIGNMENT_FIELDS.items()
    ):
        return [f"{local_id}: invalid finishRule fields"]
    return [f"{local_id}: invalid finishRule item IDs for {rarity}"
            for rarity, values in assignment["itemIdsByRarity"].items()
            if rarity not in RARITY_CLASSES or not valid_item_ids(values)]


def valid_item_ids(values: object) -> bool:
    return isinstance(values, list) and all(isinstance(value, str) for value in values)


def finish_rule_schema(model: dict) -> list:
    definitions = rows(model, "sets.finishRules")
    return ([error for row in definitions for error in rule_definition_errors(row)]
            + [error for row in rows(model, "sets.localSets") for error in assignment_errors(row)])


# --- mutations for --selftest (copy-on-write, so the loaded base model stays intact) ---

P, C, FP, FU = "printings.printings", "claims.languageClaims", "claims.finishPrintings", "claims.finishUnits"
SRC = "sources.sources"
RESOLVED_CLAIM = lambda c: c["repositoryVerdict"] in RESOLVED
SPECIMEN = lambda c: RESOLVED_CLAIM(c) and c["providerId"] in SPECIMEN_PROVIDERS


def image_locations(model: dict) -> tuple[int, list]:
    images = model["evidence_images"]
    return len(images), [path for path, located in images.items() if located]


LINK_KEY = re.compile(r"(urls?|links|homepage|decidedby)$", re.IGNORECASE)
WEB_ADDRESS = re.compile(r"https?://[^\s\x00-\x20\x7f]+")


def published_links(value, key: str = ""):
    """Every string the catalogue publishes under a key that names a link."""
    if isinstance(value, dict):
        for name, child in value.items():
            yield from published_links(child, name)
    elif isinstance(value, list):
        for child in value:
            yield from published_links(child, key)
    elif isinstance(value, str) and LINK_KEY.search(key):
        yield value


def link_schemes(model: dict) -> tuple[int, list]:
    """A colon or a leading // makes a string an address; browsers drop control characters inside a
    scheme, so such a string is a plain web address as a whole or it fails."""
    links = [link for name in FILES for link in published_links(model[name])]
    return len(links), sorted({link for link in links if (":" in link or link.lstrip().startswith("//"))
                               and not WEB_ADDRESS.fullmatch(link)})


def edit(model: dict, name: str, pick=lambda row: True) -> dict:
    """The first record matching `pick`, copied into `model` so it can be changed."""
    file, collection = name.split(".")
    model[file] = dict(model[file])
    records = model[file][collection] = list(model[file][collection])
    index = next(i for i, row in enumerate(records) if pick(row))
    records[index] = copy.deepcopy(records[index])
    return records[index]


def change(name: str, pick=lambda row: True, **values):
    return lambda m: edit(m, name, pick).update(values)


def break_ref(source: str, field: str, pick=None):
    def mutate(m: dict) -> None:
        record = edit(m, source, pick(m) if pick else lambda row: row.get(field) is not None)
        record[field] = -1 if isinstance(record[field], int) else record[field] + "-none"  # keeps the id order
    return mutate


def add_claim(**values):
    """Append a copy of an unadjudicated claim: no finish unit or owner decision is disturbed."""
    def mutate(m: dict) -> None:
        claims = list(m["claims"][C.split(".")[1]])
        claims.append(dict(next(c for c in claims if not c["adjudicationId"]), unitId="U~", **values))
        m["claims"] = dict(m["claims"], languageClaims=claims)
    return mutate


def lone_release(m: dict):
    counts = Counter(r["cardReleaseId"] for r in rows(m, P))
    return lambda r: counts[r["cardReleaseId"]] == 1


def uncoded(m: dict):
    """An edition without a printed set code: breaking a coded one would also strip its set's carrier (PC6)
    and its marker's localization (PC2), so the mutation would not fire its own rule alone."""
    coded = {r["setEditionId"] for r in rows(m, "sets.setEditionCodes")}
    return lambda r: r["setEditionId"] not in coded


def foreign_language(m: dict) -> None:
    unit = edit(m, FU, lambda u: u["products"] and u["completenessStatus"] != "owner-adjudicated")
    spoken = {c["languageCode"] for c in rows(m, C) if c["productId"] == unit["products"][0]["productId"]}
    unit["languageCode"] = min(ids(m, "sets.languages") - spoken)


def unverifiable_claim(m: dict) -> None:
    tier3 = next(p["providerId"] for p in rows(m, "evidence.providers") if p["authorityTier"] == 3)
    edit(m, C, lambda c: RESOLVED_CLAIM(c) and not c["corroborated"] and not SPECIMEN(c)).update(
        providerId=tier3, sourceUrl=None)


def owner_unit(m: dict) -> None:
    m["owner"] = copy.deepcopy(m["owner"])
    m["owner"]["decisions"][0]["unitId"] = "U9999"


def replace(file: str, **collections):
    return lambda m: m.update({file: dict(m[file], **{k: v(m[file][k]) for k, v in collections.items()})})


REL, VAR, MARK = "sets.setRelations", "sets.cardmarketVariantSets", "sets.localityMarkers"
RTYPE, LS, ED, EV = "sets.setRelationTypes", "sets.localSets", "sets.setEditions", "sets.releaseEvents"
CODE = "sets.setEditionCodes"
PROF = "sets.finishProfiles"
PROFILE_FINISHES = frozenset(("non-holo", "holo", "reverse-holo"))
DIFFERENCES = frozenset(("finish", "card-list", "features"))  # what a relation may name as differing


def add_row(name: str, make):
    """Append the synthetic records `make(model)` builds; their ids sort last, so the id order holds.
    A rule over a collection that may be empty still gets a negative case."""
    def mutate(m: dict) -> None:
        file, collection = name.split(".")
        m[file] = dict(m[file], **{collection: [*m[file][collection], *make(m)]})
    return mutate


def add_rows(*mutations):
    """Several mutations as one negative case."""
    def mutate(m: dict) -> None:
        for mutation in mutations:
            mutation(m)
    return mutate


def edition_of(m: dict, local_set: str) -> list:
    """An undated copy of a set edition, for a synthetic local set."""
    row = next(e for e in rows(m, ED) if e["releaseEventId"] is None)
    return [dict(row, setEditionId="EDITION:~", localSetId=local_set)]


def undecided(_: dict):
    """A finish unit no owner decision names, so breaking it disturbs no decision."""
    return lambda unit: unit["completenessStatus"] == "positive-evidence-only"


def plain_sets(m: dict) -> list:
    return sorted(s["localSetId"] for s in rows(m, LS) if s["identityState"] == "identified")


def first_provider(m: dict, tier: int) -> str:
    return next(p["providerId"] for p in rows(m, "evidence.providers") if p["authorityTier"] == tier)


def relation(m: dict, **values) -> dict:
    """A valid relation: two identified sets, the first type requiring coverage, a tier-2 URL."""
    first, second = plain_sets(m)[:2]
    kind = next(t["relationTypeId"] for t in rows(m, RTYPE) if t["requiresCoverage"])
    row = {"relationId": "SETREL-9999", "fromLocalSetId": first, "toLocalSetId": second, "relationType": kind,
           "coverage": "full", "cardRange": None, "note": None, "differences": [], "basis": "source-stated",
           "providerId": first_provider(m, 2), "sourceUrl": "https://example.org/setlists", "sourceRef": None,
           "evidence": "The source lists both card lists side by side.", "checkedAt": "2026-11-13",
           "decidedBy": "https://example.org/decision"}
    return dict(row, **values)


def merging_pair(m: dict) -> list:
    """One set joined by an availability-merging type to two sets of one locality."""
    kind = next(t["relationTypeId"] for t in rows(m, RTYPE) if t["mergesAvailability"])
    plain, locality = plain_sets(m), {s["localSetId"]: s["locality"] for s in rows(m, LS)}
    second, third = next((x, y) for x in plain[1:] for y in plain[1:] if x < y and locality[x] == locality[y])
    return [relation(m, relationId=f"SETREL-999{n}", toLocalSetId=to, relationType=kind, coverage=None,
                     fromLocalSetId=plain[0]) for n, to in ((8, second), (9, third))]


def dated_edition(m: dict, **values) -> list:
    """A copy of the first dated edition under an id that sorts last."""
    return [dict(next(e for e in rows(m, ED) if e["releaseEventId"]), setEditionId="EDITION:~", **values)]


def foreign_marker(m: dict) -> None:
    """Cite, for the first marker, the specimen another localization's marker cites in another language."""
    language = {loc["localizationId"]: loc["language"] for loc in rows(m, "sets.localizations")}
    first = rows(m, MARK)[0]
    other = next(r for r in rows(m, MARK) if language[r["localizationId"]] != language[first["localizationId"]])
    edit(m, MARK).update(sourceRef=other["sourceRef"])


# --- references: (check, negative case); an unresolved id is reported by its own reference only ---

def pairs(model: dict, name: str, field: str):
    return ((row[COLLECTIONS[name][0]], row.get(field)) for row in rows(model, name))


# (source collection, field, target collection, target field or None for its id, negative case or None)
SIMPLE_REFS = (
    (P, "workId", "sets.works", None, lambda: break_ref(P, "workId", lone_release)),
    (P, "setEditionId", "sets.setEditions", None, None),
    (P, "imageAssetId", "images.assets", None, None),
    (P, "finishUnitId", FU, None, None),
    (P, "sourcePrintingId", FP, None, None),
    ("sets.setEditions", "localSetId", "sets.localSets", None, lambda: add_row(  # a copy: break_ref would leave a set
        ED, lambda m: edition_of(m, "LOCALSET:~none"))),  # without its edition (LS2)
    ("sets.setEditions", "localizationId", "sets.localizations", None,
     lambda: break_ref(ED, "localizationId", uncoded)),
    (C, "productId", "claims.legacyProducts", None, lambda: add_claim(productId=-1)),
    (C, "languageCode", "sets.languages", None, lambda: add_claim(languageCode="xx")),
    (FU, "languageCode", "sets.languages", None, lambda: break_ref(FU, "languageCode", undecided)),
    (FP, "productId", "claims.legacyProducts", None, None),
    (FP, "finishUnitId", FU, None, None),
    (FP, "physicalPrintingId", P, "physicalPrintingId", None),
    ("claims.releaseRows", "productId", "claims.legacyProducts", None, None),
    ("images.galleryImages", "itemId", P, None, None),
    ("images.artworkGroups", "cardReleaseId", P, "cardReleaseId", lambda: add_row(  # breaking a row would also
        "images.artworkGroups", lambda m: [{"cardReleaseId": "RELEASE:~none", "group": "snorlax-doll"}])),  # fire A1
    ("images.artworkGroups", "group", "images.artworks", None, None),
    ("images.placeholders", "baseItemId", P, None, None),
    (REL, "fromLocalSetId", LS, None, lambda: add_row(REL, lambda m: [relation(m, fromLocalSetId="LOCALSET:~none")])),
    (REL, "toLocalSetId", LS, None, lambda: add_row(REL, lambda m: [relation(m, toLocalSetId="LOCALSET:~none")])),
    (REL, "relationType", RTYPE, None, lambda: add_row(REL, lambda m: [relation(m, relationType="~none")])),
    (ED, "releaseEventId", EV, None, lambda: add_row(ED, lambda m: dated_edition(m, releaseEventId="EVENT:~none"))),
    (CODE, "setEditionId", ED, None, lambda: add_row(  # a copy: break_ref would strip a set of its carrier (PC6)
        CODE, lambda m: [dict(rows(m, CODE)[0], setEditionId="EDITION:~none")])),
    (VAR, "variantOfLocalSetId", LS, None, None),
    (PROF, "localSetId", LS, None, lambda: add_row(PROF, lambda m: [dict(
        rows(m, PROF)[0], profileId="FINPROF-~", localSetId="LOCALSET:~none", expects=[], excludes=[], itemIds=[])])),
    (MARK, "localizationId", "sets.localizations", None, lambda: add_row(
        MARK, lambda m: [dict(rows(m, MARK)[0], localizationId="LOCALIZATION:~none")])),
)


def simple_ref(source: str, field: str, target: str, key: str | None):
    return lambda m: missing(pairs(m, source, field), ids(m, target, key))


def provider_refs(model: dict) -> tuple[int, list]:
    found = [(r["itemId"], r["languageEvidence"]["providerId"])
             for r in rows(model, "evidence.printings") if "languageEvidence" in r]
    found += [*pairs(model, C, "providerId"), *pairs(model, "claims.releaseRows", "sourceProviderId")]
    found += [*pairs(model, REL, "providerId"), *pairs(model, EV, "providerId"), *pairs(model, CODE, "providerId")]
    found += [(r["printingId"], s["providerId"]) for r in rows(model, FP) for s in r["sources"]]
    return missing(found, ids(model, "evidence.providers"))


def unit_products(model: dict):
    return ((f"{u['finishUnitId']}/{p['productId']}", p["productId"], u["languageCode"])
            for u in rows(model, FU) for p in u["products"])


def product_claims(model: dict) -> tuple[int, list]:
    claims = {(c["productId"], c["languageCode"]) for c in rows(model, C)}
    known = ids(model, "claims.legacyProducts"), ids(model, "sets.languages")
    return missing(((label, (pid, code)) for label, pid, code in unit_products(model)
                    if pid in known[0] and code in known[1]), claims)


def printing_units(model: dict) -> tuple[int, list]:
    units = ids(model, FU)
    found = [(r["itemId"], r["sourcePrintingId"], r["finishUnitId"]) for r in rows(model, P)
             if r["sourcePrintingId"] and r["finishUnitId"] in units]
    found += [(r["printingId"], r["printingId"], r["finishUnitId"]) for r in rows(model, FP)
              if r.get("finishUnitId") in units]
    return len(found), [label for label, printing, unit in found if not printing.startswith(unit + "-")]


def image_paths(model: dict) -> list:
    """Every image path data/ names: assets and previews, gallery sources and sizes, finish-printing images."""
    assets = rows(model, "images.assets")
    paths = [a["path"] for a in assets] + [a["preview"] for a in assets if "preview" in a]
    paths += [p for r in rows(model, "images.galleryImages") for p in [r["source"], *(i["path"] for i in r["images"])]]
    return paths + [r["image"] for r in rows(model, FP) if r.get("image")]


def repository_files(model: dict) -> tuple[int, list]:
    paths = [path for path in image_paths(model) if not path.startswith(PHOTO_DIR)]  # originals: the next rule
    return len(paths), [path for path in paths if not (ROOT / path).is_file()]


def specimen_originals(model: dict) -> tuple[int, list]:
    """A specimen original lives in the photo repository, so data/ may name it only as a registered
    photograph, and every registered photograph records its SHA-256; check.py --photos then proves the
    registered bytes. Counts the specimen paths in data/ plus the register's photographs."""
    photographs = model["photographs"]
    paths = [path for path in image_paths(model) if path.startswith(PHOTO_DIR)]
    errors = [f"{path}: the register records no SHA-256" for path, sha in sorted(photographs.items()) if not sha]
    errors += [path for path in paths if path not in photographs]
    errors += [f"{a['assetId']}: sha256 differs from the register" for a in rows(model, "images.assets")
               if a["path"] in photographs and a["sha256"] != photographs[a["path"]]]
    return len(paths) + len(photographs), errors


def profile_item_error(profile: dict, item: dict | None, edition_sets: dict) -> bool:
    return (not item or not item["active"] or item["itemKind"] != "verified-printing" or bool(item["distribution"])
            or edition_sets[item["setEditionId"]] != profile["localSetId"]
            or rarity_class(item["rarity"]["display"] or "") != profile["rarityClass"])


def finish_evidence(model: dict) -> list:
    """Check assignments and exception profiles separately, including clauses shadowed by an exception."""
    assigned = [profile for profile in assigned_profiles(model["sets"])
                if valid_finish_clause({key: profile.get(key) for key in ("expects", "excludes")})
                and valid_item_ids(profile["itemIds"])]
    return [*rows(model, PROF), *assigned]


def profile_support(model: dict) -> tuple[int, list]:
    """FP1: expected finishes are shown by the cited cards of the local set and rarity class."""
    items = {row["itemId"]: row for row in rows(model, P)}
    edition_sets = {row["setEditionId"]: row["localSetId"] for row in rows(model, ED)}
    errors, seen = [], set()
    evidence = finish_evidence(model)
    for profile in evidence:
        cited = [items.get(item_id) for item_id in profile["itemIds"]]
        shown = {FAMILY.get(item["finish"], item["finish"]) for item in cited if item}
        bad = [i for i, item in zip(profile["itemIds"], cited) if profile_item_error(profile, item, edition_sets)]
        key = (profile["localSetId"], profile["rarityClass"], "ruleId" in profile)
        if bad or not set(profile["expects"]) <= shown & PROFILE_FINISHES or key in seen:
            errors.append(f"{profile['profileId']}: unsupported {sorted(set(profile['expects']) - shown)} {bad}")
        seen.add(key)
    return len(evidence), errors


def set_decision_covers(profile: dict, decision: dict | None, sets: dict, setwide: dict | None = None) -> bool:
    """A set-wide owner finish decision (no number) on this local set's code that rejects every excluded finish,
    one for each language its editions are in (a code can be shared across localities); `setwide` holds the
    owner's set-wide decisions by (set code, language), the cited decision one of them."""
    code, languages = sets.get(profile["localSetId"], ("", set()))
    if not decision or decision["number"] is not None or decision["setCode"].casefold() != code.casefold():
        return False
    setwide = setwide or {(code.casefold(), decision["language"]): decision}
    covered = [setwide.get((code.casefold(), language), {}) for language in languages]
    return decision["language"] in languages and all(
        row.get("number", "") is None and set(profile["excludes"]) <= set(row["rejectedFinishes"]) for row in covered)


def source_covers(profile: dict, tiers: dict, files: dict) -> bool:
    """A set rule a tier 1-2 source states in so many words ("all Non Holofoil"), with its URL, a retained
    capture under verification/evidence/ and the statement (owner decision, 2026-12-13)."""
    return profile.get("basis") == "source-stated" and tiers.get(profile.get("providerId")) in (1, 2) and str(
        profile.get("sourceUrl")).startswith("http") and profile.get("sourceRef") in files and len(
        profile.get("evidence") or "") >= 20


def decision_scope_selftest() -> None:
    """FP2's scope: only a set-wide decision on this set, in all its editions' languages, rejecting the finish."""
    profile = {"localSetId": "LOCALSET:KR:sv2a", "excludes": ["non-holo"]}
    sets = {"LOCALSET:KR:sv2a": ("sv2a", {"Korean"})}
    decision = {"number": None, "setCode": "sv2a", "language": "Korean", "rejectedFinishes": ["non-holo"]}
    assert set_decision_covers(profile, decision, sets)
    two = {"LOCALSET:KR:sv2a": ("sv2a", {"Korean", "English"})}  # one decision per language of the set
    assert not set_decision_covers(profile, decision, two)
    english = {**decision, "language": "English"}
    assert set_decision_covers(profile, decision, two, {("sv2a", "Korean"): decision, ("sv2a", "English"): english})
    assert not set_decision_covers(profile, decision, two, {("sv2a", "Korean"): decision, ("sv2a", "English"): {
        **english, "rejectedFinishes": []}})
    for wrong in ({"language": "Japanese"}, {"number": "143"}, {"setCode": "sv2"}, {"rejectedFinishes": []}):
        assert not set_decision_covers(profile, {**decision, **wrong}, sets), wrong
    stated = {"basis": "source-stated", "providerId": "bulbapedia", "sourceUrl": "https://example.org/deck",
              "sourceRef": "verification/evidence/x/capture.json", "evidence": "The deck's cards are all non-holofoil."}
    tiers, files = {"bulbapedia": 2, "seller": 5}, {"verification/evidence/x/capture.json": "{}"}
    assert source_covers(stated, tiers, files)
    for wrong in ({"providerId": "seller"}, {"sourceUrl": None}, {"sourceRef": "elsewhere.json"}, {"evidence": "all"},
                  {"basis": "owner-adjudication"}):
        assert not source_covers({**stated, **wrong}, tiers, files), wrong


def profile_exclusions(model: dict) -> tuple[int, list]:
    """FP2: exclude a finish only with a set-wide owner finish decision that rejects it (rule 4, E13),
    any other owner record, a card decision included, does not reach the set; or with a set rule a tier 1-2
    source states and a retained capture holds (owner decision, 2026-12-13)."""
    decided = {row["adjudicationId"]: row for row in model["owner"]["finishDecisions"]}
    tiers = {row["providerId"]: row["authorityTier"] for row in rows(model, "evidence.providers")}
    language = {row["localizationId"]: row["language"] for row in rows(model, "sets.localizations")}
    spoken = {}
    for edition in rows(model, ED):  # a broken localization reference is its own rule's finding
        spoken.setdefault(edition["localSetId"], set()).add(language.get(edition["localizationId"]))
    sets = {row["localSetId"]: (row["localSetCode"], spoken.get(row["localSetId"], set())) for row in rows(model, LS)}
    setwide = {(row["setCode"].casefold(), row["language"]): row for row in model["owner"]["finishDecisions"]
               if row["number"] is None}
    return failing(finish_evidence(model), lambda p: p["excludes"] and (
        not (p.get("basis") == "owner-adjudication" and set_decision_covers(
            p, decided.get(p.get("adjudicationId")), sets, setwide)
             or source_covers(p, tiers, model["evidence_files"]))
        or set(p["excludes"]) & set(p["expects"])), lambda p: p["profileId"])


def assigned_rule_ids(model: dict):
    for row in rows(model, LS):
        assignment = row.get("finishRule")
        if isinstance(assignment, dict) and isinstance(assignment.get("ruleId"), str):
            yield row, assignment["ruleId"]


def known_finish_rules(model: dict) -> tuple[int, list]:
    return missing(((row["localSetId"], rule) for row, rule in assigned_rule_ids(model)), ids(model, "sets.finishRules"))


def unique_finish_assignments(model: dict) -> tuple[int, list]:
    keys = [(row["locality"], (row["localSetCode"] or row["localSetId"]).casefold())
            for row, _ in assigned_rule_ids(model)]
    return len(keys), [f"{locality}/{code}: multiple finish-rule assignments" for (locality, code), n in Counter(keys).items()
                       if n > 1]


def unused_finish_rules(model: dict) -> list:
    return sorted(ids(model, "sets.finishRules") - {rule for _, rule in assigned_rule_ids(model)})


def unregistered_finish_rule(model: dict) -> None:
    local = edit(model, LS, lambda row: row["localSetId"] == "LOCALSET:WEST:B2")
    local["finishRule"] = dict.fromkeys(ASSIGNMENT_FIELDS)
    local["finishRule"].update(ruleId="FR-missing", itemIdsByRarity={})


def duplicate_finish_assignment(model: dict) -> None:
    local = edit(model, LS, lambda row: row["localSetId"] == "LOCALSET:WEST:B2")
    duplicate = dict(local, localSetId="LOCALSET:~finish-rule-test")
    duplicate.pop("baseSetCode", None)
    model["sets"]["localSets"].append(duplicate)
    add_row(ED, lambda m: edition_of(m, duplicate["localSetId"]))(model)


def owner_links(model: dict) -> tuple[int, list]:
    """Each cited adjudication is an owner decision about the citing unit (rule 4)."""
    decisions = {d["adjudicationId"]: d["unitId"] for d in model["owner"]["decisions"]}
    cited = [(c["unitId"], c["adjudicationId"]) for c in rows(model, C) if c["adjudicationId"]]
    return len(cited), [unit for unit, adjudication in cited if decisions.get(adjudication) != unit]


def uncited_decisions(model: dict) -> tuple[int, list]:
    """Every owner decision is cited by a claim: an owner decision data/ does not carry is not applied."""
    cited = {c["adjudicationId"] for c in rows(model, C)}
    decisions = model["owner"]["decisions"]
    return len(decisions), [d["adjudicationId"] for d in decisions if d["adjudicationId"] not in cited]


def add_decision(m: dict) -> None:
    m["owner"] = copy.deepcopy(m["owner"])
    m["owner"]["decisions"].append(dict(m["owner"]["decisions"][0], adjudicationId="OA-uncited", unitId="U9999"))


def specimen_photographers(model: dict) -> tuple[int, list]:
    """A photographer attribution names its basis and an archived photograph with its SHA-256 (owner_photo.py)."""
    specimens = model["specimens"]
    return len(specimens), [f"{key}: {problem}" for key, specimen in specimens.items()
                            if (problem := photographer_problem(specimen))]


LOCAL_PATH = re.compile(r"^(?:[A-Za-z]:|[/\\]|~[/\\]|file:)", re.IGNORECASE)  # build.public_specimen's shape


def specimen_sources(model: dict) -> tuple[int, list]:
    """A photograph's source is a URL or words, never a local filing path (#1350)."""
    sources = {key: s["photographSource"] for key, s in model["specimens"].items()
               if isinstance(s.get("photographSource"), str)}
    return len(sources), sorted(key for key, source in sources.items() if LOCAL_PATH.match(source.strip()))


# A JSON string value that starts with a drive path, a home path or a file URL; /tmp retrieval paths pass.
EVIDENCE_LOCAL_PATH = re.compile(r'[:\[,]\s*"(?:[A-Za-z]:(?:\\\\|/)|~(?:/|\\\\)|file:)', re.IGNORECASE)


def evidence_sources(model: dict) -> tuple[int, list]:
    """Retained evidence names no local filing path as a value (#1350)."""
    files = model["evidence_files"]
    return len(files), sorted(path for path, text in files.items() if EVIDENCE_LOCAL_PATH.search(text))


def local_evidence(m: dict) -> None:
    synthetic = {"verification/evidence/synthetic.json": '{"savedFile": "D:\\\\synthetic\\\\scan.png"}'}
    m["evidence_files"] = dict(m["evidence_files"], **synthetic)


def local_source(m: dict) -> None:
    key = next(k for k, s in m["specimens"].items() if s.get("photographSource"))
    m["specimens"] = dict(m["specimens"], **{key: dict(m["specimens"][key], photographSource="D:/synthetic/scan.png")})


def unbased_attribution(m: dict) -> None:
    """Attribute to the owner a photograph whose record gives no basis for any attribution."""
    key = next(k for k, s in m["specimens"].items() if not s.get("photographedByBasis"))
    m["specimens"] = dict(m["specimens"], **{key: dict(m["specimens"][key], photographedBy="collection owner")})


def specimen_refs(model: dict) -> tuple[int, list]:
    text = "".join(model["raw"][name].decode("utf-8") for name in FILES)
    found = re.findall(r'(?:specimen:|"specimenId": ")(SPEC-\d+)', text)
    return len(found), sorted({spec for spec in found if spec not in model["specimens"]})


def unique(values) -> tuple[int, list]:
    values = list(values)
    return len(values), sorted(str(v) for v, n in Counter(values).items() if n > 1)


REFERENCES = {
    **{f"{s}.{f} -> {t}" + (f".{k}" if k else ""): (simple_ref(s, f, t, k), (case or (lambda: break_ref(s, f)))())
       for s, f, t, k, case in SIMPLE_REFS},
    "evidence.printings 1:1 printings.printings": (
        lambda m: (len(rows(m, "evidence.printings")), sorted(ids(m, P) ^ ids(m, "evidence.printings"))),
        replace("evidence", printings=lambda records: records[1:])),
    "every providerId -> evidence.providers": (provider_refs, break_ref("claims.releaseRows", "sourceProviderId")),
    "finishUnits.products.productId -> claims.legacyProducts": (
        lambda m: missing(((label, pid) for label, pid, _ in unit_products(m)), ids(m, "claims.legacyProducts")),
        lambda m: edit(m, FU, lambda u: u["products"])["products"][0].update(productId=-1)),
    "finish-unit product has a claim in the unit's language": (product_claims, foreign_language),
    "finish printing id belongs to its finish unit": (printing_units, change(
        FP, lambda r: "finishUnitId" in r, finishUnitId="F0000")),
    "image files exist in the repository (originals excepted)": (repository_files, change(
        "images.assets", lambda a: "preview" not in a, path="images/none.png")),
    "specimen original path -> a photograph verification/specimens.json names, same SHA-256": (
        specimen_originals, change("images.galleryImages", lambda r: r["source"].startswith(PHOTO_DIR),
                                   source=PHOTO_DIR + "SPEC-9999.png")),
    "adjudicationId -> a verification/owner_adjudications.json decision on that unit": (owner_links, owner_unit),
    "every owner decision is cited by its claim": (uncited_decisions, add_decision),
    "completenessEvidence.adjudicationId -> owner finishDecisions": (
        lambda m: missing(((r["itemId"], r["completenessEvidence"].get("adjudicationId"))
                           for r in rows(m, P) if "completenessEvidence" in r),
                          {d["adjudicationId"] for d in m["owner"]["finishDecisions"]}),
        lambda m: edit(m, P, lambda r: "completenessEvidence" in r)["completenessEvidence"].update(
            adjudicationId="OAF-none")),
    "specimen:SPEC-nnnn -> verification/specimens.json": (specimen_refs, change(
        C, SPECIMEN, sourceRef="specimen:SPEC-9999")),
    "legacyChecklistIds unique across printings": (
        lambda m: unique(legacy for r in rows(m, P) for legacy in r["legacyChecklistIds"]),
        lambda m: (lambda r: r.update(legacyChecklistIds=r["legacyChecklistIds"][:1] * 2))(
            edit(m, P, lambda r: r["legacyChecklistIds"]))),
    "one claim per product and language": (
        lambda m: unique((c["productId"], c["languageCode"]) for c in rows(m, C)), add_claim()),
}


# --- domain rules: (check, negative case) ---

def resolved(model: dict) -> list:
    return [c for c in rows(model, C) if RESOLVED_CLAIM(c)]


def expected_status(claim: dict, code_cards: set) -> str:
    """A confirmation counts only where its evidence reaches the card; code cards are out of scope."""
    if claim["productId"] in code_cards:
        return "out-of-scope"
    grain, inference = claim["evidenceGranularity"], claim["evidenceInference"]
    if claim["repositoryVerdict"] == "confirmed":
        carries = grain == "specimen-or-card" or (grain == "product-or-set" and inference == "carries")
        return "exists" if carries else "needs-evidence"
    if claim["repositoryVerdict"] == "contradicted":
        return "not-printed" if inference == "owner-adjudicated" else "disputed"
    return "unresolved"


def application_status(model: dict) -> tuple[int, list]:
    code_cards = {p["productId"] for p in rows(model, "claims.legacyProducts") if p["isCodeCard"]}
    return failing(rows(model, C), lambda c: c["applicationStatus"] != expected_status(c, code_cards),
                   lambda c: c["unitId"])


def incomplete_claim(claim: dict) -> bool:
    """A resolved claim has a provider (E2), evidence of 20+ characters, a sourceType and a granularity."""
    evidence, source_type = claim["evidence"], claim["sourceType"]
    return (not claim["providerId"] or not isinstance(evidence, str) or len(evidence) < 20
            or not isinstance(source_type, str) or not source_type.strip()
            or claim["evidenceGranularity"] not in GRANULARITIES)


def unverifiable(model: dict) -> tuple[int, list]:
    # E3: fails only with no URL AND uncorroborated AND a declared provider below tier 2
    tiers = {p["providerId"]: p["authorityTier"] for p in rows(model, "evidence.providers")}
    return failing(resolved(model), lambda c: not c["sourceUrl"] and not c["corroborated"]
                   and tiers.get(c["providerId"], 0) > 2, lambda c: c["unitId"])


def absence_authority(provider: dict) -> bool:
    """E9: supportsAbsence, where present, is false, absenceScopes is empty, and the tier is 1, 2, 3 or 5."""
    return (provider.get("supportsAbsence", False) is not False or bool(provider.get("absenceScopes"))
            or provider["authorityTier"] not in (1, 2, 3, 5))


def item_kind_error(item: dict) -> bool:
    """What an item carries matches its kind (verified printing, finish candidate, research placeholder)."""
    kind, physical, progress = item["itemKind"], item["physicalPrintingId"], item["progressClass"]
    if kind == "verified-printing":
        return not physical or progress != "current-known"
    if kind == "finish-candidate":
        return physical is not None or progress != "research"
    return physical is not None or progress != "research" or item["finish"] is not None


def item_kinds(model: dict) -> tuple[int, list]:
    items = rows(model, P)
    physical = Counter(i["physicalPrintingId"] for i in items if i["itemKind"] == "verified-printing")
    count, errors = failing(items, item_kind_error, lambda i: i["itemId"])
    return count, errors + [f"physical printing projected twice: {p}" for p, n in physical.items() if n > 1]


def work_mapping(model: dict) -> tuple[int, list]:
    """The catalogue schema allOf: mapped -> workId, unmapped -> none, one mapping per card release."""
    items, by_release, errors = rows(model, P), {}, []
    for item in items:
        state = (item["workMappingState"], item["workId"])
        mapped_wrong = state[0] in MAPPED and not isinstance(state[1], str)
        if mapped_wrong or (state[0] in UNMAPPED and state[1] is not None):
            errors.append(item["itemId"])
        if by_release.setdefault(item["cardReleaseId"], state) != state:
            errors.append(f"mapping differs within {item['cardReleaseId']}")
    return len(items), errors


def marking_error(marks: list, finish: str | None) -> bool:
    """A marking has non-empty kind, role and text; a reverse-holo treatment sits only on a reverse holo."""
    return any(not isinstance(m, dict) or any(not isinstance(m.get(k), str) or not m[k] for k in ("kind", "text"))
               or m.get("role") not in MARKING_ROLES
               or (m["role"] == "reverse-holo-treatment" and finish != "reverse-holo") for m in marks)


def markings(model: dict) -> tuple[int, list]:
    marked = [(r["itemId"], r["markings"], r["finish"]) for r in rows(model, P)]
    marked += [(r["printingId"], r["markings"], r["finish"]) for r in rows(model, FP) if "markings" in r]
    return len(marked), [label for label, marks, finish in marked if marking_error(marks, finish)]


def not_applicable_units(model: dict) -> tuple[int, list]:
    """A not-applicable finish unit has no printings, nothing unresolved and only contradicted products."""
    printed = {r["finishUnitId"] for r in rows(model, P)} | {r.get("finishUnitId") for r in rows(model, FP)}
    units = [u for u in rows(model, FU) if u["applicabilityStatus"] == "not-applicable"]
    return failing(units, lambda u: u["availabilityStatus"] != "not-applicable" or u["unresolved"]
                   or u["finishUnitId"] in printed or any(p["claimStatus"] != "contradicted" for p in u["products"]),
                   lambda u: u["finishUnitId"])


def source_error(printing: dict) -> bool:
    """A finish printing cites sources, none claims absence authority, and every evidence scope is known."""
    sources = [s["source"] for s in printing["sources"]]
    return not sources or any(s.get("supportsAbsence") is True
                              or s.get("evidenceScope") not in (None, "finish-unit", "standard-set") for s in sources)


def unknown_finishes(model: dict) -> tuple[int, list]:
    """An unknown finish keeps its finish unit unresolved."""
    open_units = {u["finishUnitId"] for u in rows(model, FU) if u["unresolved"]}
    unknown = [(r["itemId"], r["finishUnitId"]) for r in rows(model, P) if r["finish"] == "unknown"]
    unknown += [(r["printingId"], r["finishUnitId"]) for r in rows(model, FP) if r.get("finish") == "unknown"]
    return len(unknown), [label for label, unit in unknown if unit not in open_units]


def decision_problem(unit: dict, decision: dict | None, printed: set) -> str | None:
    """E13: an owner finish decision names exactly the list the evidence established, rejects nothing
    still available, and never applies to a finish unit with no printing at all."""
    label, available = unit["finishUnitId"], sorted(unit["availableFinishes"])
    named = sorted((decision or {}).get("availableFinishes") or [])
    if unit["completenessStatus"] == "owner-adjudicated" and (not decision or named != available):
        return f"{label}: owner-adjudicated, decision names {named if decision else 'nothing'}, unit has {available}"
    return rejection_problem(label, decision, set(named) | set(available), printed) if decision else None


def rejection_problem(label: str, decision: dict, available: set, printed: set) -> str | None:
    rejected = set(decision.get("rejectedFinishes") or [])
    if rejected & available:
        return f"{label}: rejected finish {sorted(rejected)} is still available"
    return None if label in printed else f"{label}: adjudicated with no printing evidence at all"


def edition_places(model: dict) -> dict:
    """Each set edition's locality, release date and local set code, as a rarity rule's scope reads them."""
    local = {s["localSetId"]: s for s in rows(model, LS)}
    return {e["setEditionId"]: (local[e["localSetId"]]["locality"], e.get("releaseDate"),
                                local[e["localSetId"]]["localSetCode"])
            for e in rows(model, ED) if e["localSetId"] in local}


def rarity_rules(model: dict) -> tuple[int, list]:
    """O1: an owner rarity rule holds for every set card it covers (expect.rule_holds: class, regions, release
    bound, excepted sets): no such active printing outside a distribution shows a finish the rule rejects, and a
    rule never rejects a finish it allows."""
    rules = model["owner"].get("rarityFinishRules", [])
    cards = [r for r in rows(model, P) if r["active"] and not r["distribution"]]
    errors = [f"{rule['adjudicationId']}: rejects a finish it allows" for rule in rules
              if set(rule["rejectedFinishes"]) & set(rule["availableFinishes"])]
    place = edition_places(model)
    errors += [f"{r['itemId']}: {r['finish']} breaks {rule['adjudicationId']}" for rule in rules for r in cards
               if r["setEditionId"] in place and r["finish"] in rule["rejectedFinishes"]
               and rule_holds(rule, r["rarity"]["display"], *place[r["setEditionId"]])]
    return len(rules), errors


def rule_rejects_holo(m: dict) -> None:
    m["owner"] = copy.deepcopy(m["owner"])
    m["owner"]["rarityFinishRules"][0].update(rejectedFinishes=["holo"], availableFinishes=[])


def decision_keys(rows_: list) -> tuple[dict, dict]:
    """A decision names its unit by finishUnitId where set code, number and language do not tell it apart
    (unnumbered promos share them); every other decision matches its unit by those three."""
    by_unit = {d["finishUnitId"]: d for d in rows_ if "finishUnitId" in d}
    return by_unit, {(d["setCode"], d["number"], d["language"]): d for d in rows_ if "finishUnitId" not in d}


def finish_decisions(model: dict) -> tuple[int, list]:
    """Owner finishDecisions, keyed by set code, number and language name, against the finish units."""
    names = {row["languageCode"]: row["sourceName"] for row in rows(model, "sets.languages")}
    by_unit, decisions = decision_keys(model["owner"]["finishDecisions"])
    printed = {r["finishUnitId"] for r in rows(model, P)} | {r.get("finishUnitId") for r in rows(model, FP)}
    pairs = [(u, by_unit.get(u["finishUnitId"]) or decisions.get((u["setCode"], u["collectorNumber"],
                                                                   names[u["languageCode"]])))
             for u in rows(model, FU) if u["languageCode"] in names]  # an unresolved language: its reference
    problems = [decision_problem(unit, decision, printed) for unit, decision in pairs]
    problems += [f"{unit}: no such finish unit" for unit in by_unit.keys() - ids(model, FU)]
    return sum(decision is not None for _, decision in pairs), [p for p in problems if p]


def gallery_sizes_error(row: dict) -> bool:
    """Three sizes, 240, 480 and a full size of 600-1200 px, each named by its own SHA-256."""
    sizes = row["images"]
    if any(not isinstance(s, dict) or type(s.get("width")) is not int or not isinstance(s.get("sha256"), str)
           or s.get("path") != f"images/gallery/{s['sha256']}.webp" for s in sizes):
        return True  # a malformed size rejects its row, as marking_error does
    widths = [size["width"] for size in sizes]
    return len(widths) != 3 or widths[:2] != [240, 480] or not 600 <= widths[2] <= 1200


def unstamped_previews(model: dict) -> dict:
    """Each item's preview original, or None where the preview is an exact image: the grid never stamps those."""
    shown = {row["assetId"]: None if row["imageScope"] == "exact-printing" else row["path"]
             for row in rows(model, "images.assets")}
    return {row["itemId"]: shown.get(row["imageAssetId"], "") for row in rows(model, P)}


def misplaced_stamps(model: dict) -> tuple[int, list]:
    """The grid draws a stamp over a reference preview, so a stamped render must be that preview too."""
    previews = unstamped_previews(model)
    stamped = [row for row in rows(model, "images.galleryImages") if "stamp" in row and row["scope"] == "representative"]
    return failing(stamped, lambda row: previews.get(row["itemId"], "") not in (None, row["source"]), lambda row: row["itemId"])


def stamp_elsewhere(model: dict) -> None:
    """Point a stamped render's item at another reference image (chosen by the data, not by order)."""
    previews = unstamped_previews(model)
    row = next(r for r in rows(model, "images.galleryImages") if "stamp" in r and previews.get(r["itemId"]) == r["source"])
    other = next(a for a in rows(model, "images.assets") if a["imageScope"] != "exact-printing" and a["path"] != row["source"])
    edit(model, P, lambda r: r["itemId"] == row["itemId"]).update(imageAssetId=other["assetId"])


def exact_gallery_items(model: dict) -> set:
    """Items whose gallery holds an exact-printing image filed as an exact-printing asset."""
    exact = {row["path"] for row in rows(model, "images.assets") if row["imageScope"] == "exact-printing"}
    return {row["itemId"] for row in rows(model, "images.galleryImages")
            if row["scope"] == "exact-printing" and row["source"] in exact}


def inexact_previews(model: dict) -> tuple[int, list]:
    """An item with an exact gallery image must not show a product or representative image as its preview (#1399)."""
    scopes = {row["assetId"]: row["imageScope"] for row in rows(model, "images.assets")}
    shown = exact_gallery_items(model)
    candidates = [row for row in rows(model, P) if row["active"] and row["itemId"] in shown]
    return failing(candidates, lambda row: scopes.get(row["imageAssetId"]) != "exact-printing", lambda row: row["itemId"])


def product_preview(model: dict) -> None:
    """Give an item with an exact gallery image a legacy product image as its preview."""
    product = next(r["assetId"] for r in rows(model, "images.assets") if r["imageScope"] == "legacy-product")
    shown = exact_gallery_items(model)
    edit(model, P, lambda r: r["active"] and r["itemId"] in shown).update(imageAssetId=product)


RELATION_ID = re.compile(r"SETREL-\d{4}")


def typed_relations(model: dict) -> list:
    """Each relation with its type, once both sets and the type resolve (an unresolved one: its reference)."""
    sets, types = ids(model, LS), {t["relationTypeId"]: t for t in rows(model, RTYPE)}
    return [(r, types[r["relationType"]]) for r in rows(model, REL)
            if {r["fromLocalSetId"], r["toLocalSetId"]} <= sets and r["relationType"] in types]


def relation_key(relation: dict, kind: dict) -> tuple:
    pair = (relation["fromLocalSetId"], relation["toLocalSetId"])
    return (tuple(sorted(pair)) if kind["symmetric"] else pair), relation["relationType"]


def relation_shape_error(relation: dict, kind: dict) -> bool:
    """An id of the SETREL form, two different sets, and a symmetric relation in canonical order."""
    first, second = relation["fromLocalSetId"], relation["toLocalSetId"]
    return not RELATION_ID.fullmatch(str(relation["relationId"])) or first == second or (kind["symmetric"] and first > second)


def relation_identity(model: dict) -> tuple[int, list]:
    """R1: a relation joins two different local sets, once per type, under a SETREL id."""
    found, seen, errors = typed_relations(model), set(), []
    for relation_row, kind in found:
        key = relation_key(relation_row, kind)
        if relation_shape_error(relation_row, kind) or key in seen:
            errors.append(relation_row["relationId"])
        seen.add(key)
    return len(found), errors


def relation_sourced(relation: dict, tiers: dict) -> bool:
    if relation["basis"] == "owner-attested":
        return relation["providerId"] == "owner-attestation"
    return str(relation["sourceUrl"] or "").startswith("http") and tiers[relation["providerId"]] <= 3


def retained_evidence(ref: str | None) -> bool:
    """Nothing, or a retained proof file under verification/evidence/ (no path outside it)."""
    if ref is None:
        return True
    inside = ref.startswith("verification/evidence/") and ".." not in ref.split("/")
    return inside and (ROOT / ref).is_file()


def relation_source_error(relation: dict, tiers: dict) -> bool:
    """R2: a stated source with a URL (tier 1-3, never tier 5) or the owner; evidence and the decision recorded."""
    kept = retained_evidence(relation["sourceRef"]) and str(relation["sourceUrl"] or "http").startswith("http")
    described = len(str(relation["evidence"] or "")) >= 20 and bool(str(relation["decidedBy"] or "").strip())
    return not (relation_sourced(relation, tiers) and kept and described)


def relation_sources(model: dict) -> tuple[int, list]:
    tiers = {p["providerId"]: p["authorityTier"] for p in rows(model, "evidence.providers")}
    found = [r for r in rows(model, REL) if r["providerId"] in tiers]  # an unknown provider: its reference
    return failing(found, lambda r: relation_source_error(r, tiers), lambda r: r["relationId"])


def merging_partners(model: dict) -> tuple[int, list]:
    """R3: through availability-merging types a local set has at most one partner per locality."""
    locality = {s["localSetId"]: s["locality"] for s in rows(model, LS)}
    merging = [r for r, kind in typed_relations(model) if kind["mergesAvailability"]]
    partners = Counter()
    for r in merging:
        partners[r["fromLocalSetId"], locality[r["toLocalSetId"]]] += 1
        partners[r["toLocalSetId"], locality[r["fromLocalSetId"]]] += 1
    return len(merging), sorted(f"{s}: {n} partners in {loc}" for (s, loc), n in partners.items() if n > 1)


def coverage_error(relation: dict, kind: dict) -> bool:
    """R4: a type requiring coverage has it, a partial one says which part, differences use the vocabulary."""
    if kind["requiresCoverage"] and relation["coverage"] is None:
        return True
    if relation["coverage"] == "partial" and not (relation["note"] or relation["cardRange"]):
        return True
    return any(not isinstance(d, str) or d not in DIFFERENCES for d in relation["differences"] or [])


def variant_codes(model: dict) -> tuple[int, list]:
    """V1: a Cardmarket variant code is its base set's code plus the prefix."""
    sets = {s["localSetId"]: s for s in rows(model, LS)}
    found = [r for r in rows(model, VAR) if r["variantOfLocalSetId"] in sets]
    return failing(found, lambda r: r["cardmarketSetCode"] != r["variantPrefix"] + sets[r["variantOfLocalSetId"]]["localSetCode"],
                   lambda r: r["variantOfLocalSetId"])


def normalized_variants(model: dict) -> tuple[int, list]:
    """V2: no local set carries a Cardmarket variant code in its base set's locality: the x-sets are normalized
    into their base sets (owner ruling 2026-11-16)."""
    sets = {s["localSetId"]: s for s in rows(model, LS)}
    variant = {(sets[r["variantOfLocalSetId"]]["locality"], r["cardmarketSetCode"])
               for r in rows(model, VAR) if r["variantOfLocalSetId"] in sets}
    return failing(rows(model, LS), lambda s: (s["locality"], s["localSetCode"]) in variant, lambda s: s["localSetId"])


def variant_set(m: dict) -> list:
    """Re-create a local set under a Cardmarket variant code without carrying its edition or finish evidence."""
    row = rows(m, VAR)[0]
    base = next(s for s in rows(m, LS) if s["localSetId"] == row["variantOfLocalSetId"])
    copy = {k: v for k, v in base.items() if k not in ("baseSetCode", "finishRule")}
    return [dict(copy, localSetId="LOCALSET:~", localSetCode=row["cardmarketSetCode"])]


def marker_error(row: dict, language: str, specimens: dict) -> bool:
    """LM1: the marker cites a specimen of its language whose observation shows the marker as a word."""
    ref = str(row["sourceRef"] or "")
    if not ref.startswith("specimen:"):
        return True
    specimen = specimens.get(ref.removeprefix("specimen:"))
    if specimen is None:  # an unknown specimen: its reference rule
        return False
    shown = re.search(rf"\s{re.escape(str(row['marker']))}\b", specimen.get("observed") or "")
    return specimen["language"] != language or not shown


def locality_markers(model: dict) -> tuple[int, list]:
    languages = {loc["localizationId"]: loc["language"] for loc in rows(model, "sets.localizations")}
    found = [r for r in rows(model, MARK) if r["localizationId"] in languages]
    return failing(found, lambda r: marker_error(r, languages[r["localizationId"]], model["specimens"]),
                   lambda r: r["localizationId"])


def release_source_error(event: dict, tiers: dict) -> bool:
    """RE1, as E3: no URL fails only below tier 2; a URL is a URL; a sourceRef is a retained file."""
    url = str(event["sourceUrl"] or "")
    weak = not url and tiers[event["providerId"]] > 2
    return weak or bool(url and not url.startswith("http")) or not retained_evidence(event["sourceRef"])


def release_sources(model: dict) -> tuple[int, list]:
    tiers = {p["providerId"]: p["authorityTier"] for p in rows(model, "evidence.providers")}
    found = [e for e in rows(model, EV) if e["providerId"] in tiers]  # an unknown provider: its reference
    return failing(found, lambda e: release_source_error(e, tiers), lambda e: e["releaseEventId"])


RELEASE_FIELDS = ("releaseDate", "releaseDatePrecision", "releaseApproximate")


def edition_date_error(edition: dict, events: dict) -> bool:
    """RE2: no event, no date; with an event the edition repeats the event's date exactly."""
    event_id = edition["releaseEventId"]
    if event_id is None:
        return edition["releaseDate"] is not None
    event = events.get(event_id)
    return event is not None and any(edition[f] != event[f] for f in RELEASE_FIELDS)


def edition_dates(model: dict) -> tuple[int, list]:
    events = {e["releaseEventId"]: e for e in rows(model, EV)}
    return failing(rows(model, ED), lambda e: edition_date_error(e, events), lambda e: e["setEditionId"])


def unused_events(model: dict) -> tuple[int, list]:
    """RE3: every release event dates a set edition."""
    used = {e["releaseEventId"] for e in rows(model, ED)}
    return failing(rows(model, EV), lambda e: e["releaseEventId"] not in used, lambda e: e["releaseEventId"])


def adjudicated_sets(model: dict) -> tuple[int, list]:
    """LS1: no local set rests on a claim the owner adjudicated not-printed: such a set was never made."""
    gone = {"CLAIM:legacy:" + c["unitId"] for c in rows(model, C) if c["applicationStatus"] == "not-printed"}
    return failing(rows(model, LS), lambda s: bool(gone & set(s["sourceRefs"])), lambda s: s["localSetId"])


def not_printed_source(m: dict) -> None:
    unit = next(c["unitId"] for c in rows(m, C) if c["applicationStatus"] == "not-printed")
    for name, field in ((LS, "sourceRefs"), (P, "sourceClaimRefs")):  # SR1 wants a printing behind the claim
        edit(m, name)[field].append("CLAIM:legacy:" + unit)


DATED = ((P, "releaseDatePrecision"), (ED, "releaseDatePrecision"), (EV, "releaseDatePrecision"),
         ("claims.releaseRows", "datePrecision"))


def month_dates(model: dict) -> tuple[int, list]:
    """D1: a date known only to its month is stored on the 1st (owner ruling 2026-11-16)."""
    dated = [(name, row, field) for name, field in DATED for row in rows(model, name) if row.get("releaseDate")]
    return failing(dated, lambda t: t[1].get(t[2]) == "month" and not re.fullmatch(r"\d{4}-\d{2}-01", t[1]["releaseDate"]),
                   lambda t: f"{t[0]}: {t[1]['releaseDate']}")


# a distribution rarity carries the number of the run card it reprints and is no run member (AGENTS.md)
DISTRIBUTION_RARITIES = {"Promo", "Prize Pack Series", "Oversized", "World Championship Deck", "Online Code Card"}


def early_run_card(printing: dict, editions: dict) -> bool:
    edition = editions.get(printing["setEditionId"]) or {}
    run_card = not printing.get("distribution") and (printing.get("rarity") or {}).get("display") not in DISTRIBUTION_RARITIES
    return (run_card and bool(printing.get("releaseDate") and edition.get("releaseDate"))
            and printing["releaseDate"] < edition["releaseDate"])


def early_run_cards(model: dict) -> tuple[int, list]:
    """D2: a run card is not dated before its own set edition: it reached the shops with that edition.
    An earlier date is another locality's start carried over, never this edition's evidence."""
    editions = {e["setEditionId"]: e for e in rows(model, ED)}
    return failing(rows(model, P), lambda r: early_run_card(r, editions),
                   lambda r: f"{r['itemId']}: {r['releaseDate']} before {editions[r['setEditionId']]['releaseDate']}")


def early_card(m: dict) -> None:
    editions = {e["setEditionId"]: e for e in rows(m, ED)}
    item = edit(m, P, lambda r: not r.get("releaseDate") and not r.get("distribution")
                and (r.get("rarity") or {}).get("display") not in DISTRIBUTION_RARITIES
                and (editions.get(r["setEditionId"]) or {}).get("releaseDate", "0") > "1997")
    item.update(releaseDate="1996-01-09", releaseDatePrecision="day", releaseApproximate=False)


def repeated_dates(model: dict) -> tuple[int, list]:
    """D4: an item carries its own date only where it differs from its set edition's. A copy of the
    edition's day can claim a precision or exactness the edition does not have, and outlives a
    corrected edition date (#612: Russian TCGdex placeholders shown as exact)."""
    editions = {e["setEditionId"]: e for e in rows(model, ED)}
    return failing(rows(model, P), lambda r: r.get("releaseDate") is not None
                   and r["releaseDate"] == (editions.get(r["setEditionId"]) or {}).get("releaseDate"),
                   lambda r: f"{r['itemId']}: repeats {r['releaseDate']} of {r['setEditionId']}")


def repeated_date(m: dict) -> None:
    editions = {e["setEditionId"]: e for e in rows(m, ED)}
    item = edit(m, P, lambda r: "releaseDate" not in r and (editions.get(r["setEditionId"]) or {}).get("releaseDate"))
    edition = editions[item["setEditionId"]]
    item.update(releaseDate=edition["releaseDate"], releaseDatePrecision=edition["releaseDatePrecision"],
                releaseApproximate=False)


def inherited_date_sources(model: dict) -> list:
    """(item, its dateSource, the edition event's source URL) for every item dated by its set edition."""
    printings = {r["itemId"]: r for r in rows(model, P)}
    editions = {e["setEditionId"]: e for e in rows(model, ED)}
    events = {e["releaseEventId"]: e for e in rows(model, EV)}
    found = []
    for row in rows(model, "evidence.printings"):
        printing = printings.get(row["itemId"])
        if printing is None or "releaseDate" in printing:
            continue  # an unknown item is the reference rule's; an own date, or an own null, brings its own source
        event = events.get((editions.get(printing["setEditionId"]) or {}).get("releaseEventId")) or {}
        found.append((row["itemId"], row.get("dateSource"), event.get("sourceUrl")))
    return found


def inherited_date_source(model: dict) -> tuple[int, list]:
    """D3: an item dated by its set edition cites that edition's source: the page links the date to it,
    so an item's own older source must not outlive a corrected edition date. An event without URL is RE1's."""
    return failing(inherited_date_sources(model), lambda t: t[2] is not None and (t[1] or {}).get("url") != t[2],
                   lambda t: f"{t[0]}: {(t[1] or {}).get('url')} instead of {t[2]}")


def stale_date_source(m: dict) -> None:
    item_id = next(t[0] for t in inherited_date_sources(m) if t[2])
    edit(m, "evidence.printings", lambda r: r["itemId"] == item_id)["dateSource"] = {
        "provider": "Bulbapedia", "url": "https://bulbapedia.bulbagarden.net/wiki/Base_Set_(TCG)",
        "page": "Base Set (TCG)", "field": "enrelease"}


def mid_month(m: dict) -> None:
    item = edit(m, P, lambda r: r.get("releaseDatePrecision") == "month")
    item["releaseDate"] = item["releaseDate"][:8] + "15"


def weak_release(m: dict) -> None:
    tier3 = first_provider(m, 3)
    edit(m, EV, lambda e: e["sourceRef"] is None).update(providerId=tier3, sourceUrl=None)


def code_context(model: dict) -> list:
    """(code record, its edition, its set). A record whose edition or set does not resolve is left to its
    reference rule."""
    editions, sets = {e["setEditionId"]: e for e in rows(model, ED)}, {s["localSetId"]: s for s in rows(model, LS)}
    found = []
    for row in rows(model, CODE):
        edition = editions.get(row["setEditionId"])
        if edition is not None and edition["localSetId"] in sets:
            found.append((row, edition, sets[edition["localSetId"]]))
    return found


def code_source_shape(row: dict) -> bool:
    """A sourceRef is a specimen or nothing, a sourceUrl a URL or nothing."""
    ref, url = str(row["sourceRef"] or ""), str(row["sourceUrl"] or "")
    return (not ref or ref.startswith("specimen:")) and (not url or url.startswith("http"))


def code_unspecimened(row: dict) -> bool:
    """Without a specimen: a URL or the owner, never a specimen provider, and the evidence in words."""
    anchored = str(row["sourceUrl"] or "").startswith("http") or row["providerId"] == "owner-attestation"
    return not anchored or row["providerId"] in SPECIMEN_PROVIDERS or len(str(row["evidence"] or "")) < 20


def code_source_error(row: dict, tiers: dict) -> bool:
    """PC1: tier 1-2, anchored in a specimen, a URL or the owner; a specimen provider cites one; text only
    without one (a specimen's observation is its evidence)."""
    specimen = str(row["sourceRef"] or "").startswith("specimen:")
    weak = tiers[row["providerId"]] > 2 or not code_source_shape(row)
    return weak or (row["evidence"] is not None if specimen else code_unspecimened(row))


def code_sources(model: dict) -> tuple[int, list]:
    tiers = {p["providerId"]: p["authorityTier"] for p in rows(model, "evidence.providers")}
    found = [r for r in rows(model, CODE) if r["providerId"] in tiers]  # an unknown provider: its reference
    return failing(found, lambda r: code_source_error(r, tiers), lambda r: r["setEditionId"])


def code_markers(model: dict) -> tuple[int, list]:
    """PC2: a locality marker is the one registered for the edition's localization."""
    markers = {m["localizationId"]: m["marker"] for m in rows(model, MARK)}
    found = [(r, e) for r, e, _ in code_context(model) if r["localityMarker"] is not None]
    return failing(found, lambda pair: markers.get(pair[1]["localizationId"]) != pair[0]["localityMarker"],
                   lambda pair: pair[0]["setEditionId"])


def code_specimen_error(row: dict, language: str, specimens: dict) -> bool:
    """PC3: the cited specimen is in the edition's language and its observation shows the code as written."""
    specimen = specimens.get(str(row["sourceRef"]).removeprefix("specimen:"))
    if specimen is None:  # an unknown specimen: its reference rule
        return False
    shown = re.search(rf"(?<!\w){re.escape(row['printedSetCode'])}(?!\w)", specimen.get("observed") or "")
    return specimen["language"] != language or not shown


def code_specimens(model: dict) -> tuple[int, list]:
    language = {loc["localizationId"]: loc["language"] for loc in rows(model, "sets.localizations")}
    found = [(r, e) for r, e, _ in code_context(model) if str(r["sourceRef"] or "").startswith("specimen:")]
    return failing(found, lambda pair: code_specimen_error(
        pair[0], language.get(pair[1]["localizationId"]), model["specimens"]), lambda pair: pair[0]["setEditionId"])


def composed_code_error(row: dict, base_set: dict) -> bool:
    """PC4: printed code = printed base (only where it differs from the set's base) or the base, plus the marker."""
    set_base = base_set.get("baseSetCode")
    base = row["printedBaseCode"] or set_base
    marker = f" {row['localityMarker']}" if row["localityMarker"] else ""
    return base is None or row["printedBaseCode"] == set_base or row["printedSetCode"] != f"{base}{marker}"


def suffixed(code: str, markers: set) -> bool:
    """A code ending in a space and a registered marker or a single capital (a regulation mark)."""
    parts = code.rsplit(" ", 1)
    return len(parts) == 2 and (parts[1] in markers or re.fullmatch("[A-Z]", parts[1]) is not None)


def base_codes(model: dict) -> tuple[int, list]:
    """PC5: a base code carries no marker and no regulation mark."""
    markers = {m["marker"] for m in rows(model, MARK)}
    found = [(s["localSetId"], s["baseSetCode"]) for s in rows(model, LS) if "baseSetCode" in s]
    found += [(r["setEditionId"], r["printedBaseCode"]) for r in rows(model, CODE) if r["printedBaseCode"]]
    return failing(found, lambda f: suffixed(str(f[1]), markers), lambda f: f[0])


def carried_bases(model: dict) -> tuple[int, list]:
    """PC6: a base code stands only on a set with a printed set code of its own."""
    carried = {s["localSetId"] for _, _, s in code_context(model)}
    return failing([s for s in rows(model, LS) if "baseSetCode" in s], lambda s: s["localSetId"] not in carried,
                   lambda s: s["localSetId"])


def weak_code(m: dict) -> None:
    edit(m, CODE, lambda r: str(r["sourceRef"] or "").startswith("specimen:"))["providerId"] = first_provider(m, 5)


def foreign_code_marker(m: dict) -> None:
    """Rest a marked code on the owner, with another localization's marker and the code rebuilt to match."""
    row = edit(m, CODE, lambda r: r["localityMarker"])
    other = next(x["marker"] for x in rows(m, MARK) if x["marker"] != row["localityMarker"])
    row.update(providerId="owner-attestation", sourceRef=None, evidence="The collection owner states the code.",
               localityMarker=other, printedSetCode=row["printedSetCode"].rsplit(" ", 1)[0] + " " + other)


def foreign_code_specimen(m: dict) -> None:
    row = edit(m, CODE, lambda r: str(r["sourceRef"] or "").startswith("specimen:"))
    cited = m["specimens"][row["sourceRef"].removeprefix("specimen:")]
    row["sourceRef"] = "specimen:" + next(k for k, s in m["specimens"].items() if s["language"] != cited["language"])


def marked_base(m: dict) -> None:
    """Move the whole printed code into the set's base code and drop the marker."""
    row = edit(m, CODE, lambda r: r["localityMarker"] and not r["printedBaseCode"])
    edition = next(e for e in rows(m, ED) if e["setEditionId"] == row["setEditionId"])
    edit(m, LS, lambda s: s["localSetId"] == edition["localSetId"])["baseSetCode"] = row["printedSetCode"]
    row["localityMarker"] = None


def records(name: str, test, subset=None):
    """A rule failing every record of `name` (or `subset(model)`) that `test` rejects."""
    key = COLLECTIONS[name][0]
    return lambda m: failing(subset(m) if subset else rows(m, name), test, lambda row: row[key])


# --- names and references that nothing else resolves, so a slip in them stayed silent ---

def language_names(model: dict) -> set:
    """The one spelling of each language in specimens and owner decisions (sets.localizations `language`)."""
    return {row["language"] for row in rows(model, "sets.localizations")}


def specimen_languages(model: dict) -> tuple[int, list]:
    names = language_names(model)
    return failing(model["specimens"].values(), lambda s: s["language"] not in names, lambda s: s["specimenId"])


def decision_units(model: dict) -> tuple[int, list]:
    """OA1: a decision on one card finds its finish unit; a set-wide decision carries no number."""
    names, codes = language_names(model), {r["languageCode"]: r["sourceName"] for r in rows(model, "sets.languages")}
    units = {(u["setCode"], u["collectorNumber"], codes.get(u["languageCode"])) for u in rows(model, FU)}
    lost = lambda d: d["language"] not in names or (  # noqa: E731
        d["number"] is not None and "finishUnitId" not in d
        and (d["setCode"], d["number"], d["language"]) not in units)
    return failing(model["owner"]["finishDecisions"], lost, lambda d: d["adjudicationId"])


def misspelled_decision(m: dict) -> None:
    """Spell a set-wide decision's language as the page displays it; no finish profile cites the decision."""
    m["owner"] = copy.deepcopy(m["owner"])
    m["owner"]["finishDecisions"].append(dict(m["owner"]["finishDecisions"][0], adjudicationId="OAF-~", number=None,
                                              setCode="~", language="Chinese (Traditional)"))


SOURCE_CLAIM = "CLAIM:reviewed-positive-evidence:"  # the claim names a record of data/sources.json


def cited_sources(model: dict) -> list:
    """(citing record, source id) for each reference data/sources.json has to resolve."""
    cited = [(r["itemId"], ref) for r in rows(model, P) for ref in r["rarity"]["claimRefs"]]
    cited += [(r["itemId"], ref.removeprefix(SOURCE_CLAIM)) for r in rows(model, P) for ref in r["sourceClaimRefs"]
              if ref.startswith(SOURCE_CLAIM)]
    return cited + [(s["localSetId"], ref) for s in rows(model, LS) for ref in s["sourceRefs"]
                    if not ref.startswith("CLAIM:")]


def claim_references(model: dict) -> tuple[int, list]:
    """SR1: rarity and set sources are records; a legacy or specimen claim names its claim or specimen; and a set
    cites no other claim than one of its printings carries."""
    count, errors = missing(cited_sources(model), ids(model, SRC))
    carried = {ref for r in rows(model, P) for ref in r["sourceClaimRefs"]}
    claims = [(r["itemId"], ref) for r in rows(model, P) for ref in r["sourceClaimRefs"]
              if ref.startswith(("CLAIM:legacy:", "CLAIM:specimen:"))]
    known = {"CLAIM:legacy:" + unit for unit in ids(model, C)} | {"CLAIM:specimen:" + key for key in model["specimens"]}
    of_sets = [(s["localSetId"], ref) for s in rows(model, LS) for ref in s["sourceRefs"] if ref.startswith("CLAIM:")]
    for pairs, targets in ((claims, known), (of_sets, carried)):
        n, unresolved = missing(pairs, targets)
        count, errors = count + n, errors + unresolved
    return count, errors


def source_grounded(source: dict, providers: set) -> bool:
    """Named by registered providers, with something a reader can check or the owner's own word."""
    named = set(source["providerIds"])
    proof = source["urls"] or source["evidencePath"] or source["specimenIds"] or "owner-attestation" in named
    return bool(named and named <= providers and proof)


def source_problem(source: dict, providers: set, model: dict) -> bool:
    """SR2: grounded, with filed specimens, a retained path and a day."""
    path, day = source["evidencePath"], source["checkedAt"]
    return (not source_grounded(source, providers)
            or not set(source["specimenIds"]) <= model["specimens"].keys()
            or not (path is None or path in model["evidence_paths"])
            or not (day is None or re.fullmatch(r"\d{4}-\d{2}-\d{2}", day)))


def source_records(model: dict) -> tuple[int, list]:
    providers = ids(model, "evidence.providers")
    return failing(rows(model, SRC), lambda s: source_problem(s, providers, model), lambda s: s["sourceId"])


def unused_sources(model: dict) -> tuple[int, list]:
    used = {ref for _, ref in cited_sources(model)}
    return failing(rows(model, SRC), lambda s: s["sourceId"] not in used, lambda s: s["sourceId"])


def cite_unknown_source(m: dict) -> None:
    edit(m, P)["rarity"]["claimRefs"].append("RARITYCLAIM:none")


def citation_targets(model: dict) -> set:
    """What a specimen may name in citedBy: a printing, its claim (with or without the claim prefix), a language
    claim or a set edition."""
    refs = {ref for r in rows(model, P) for ref in r["sourceClaimRefs"]}
    short = {re.sub("^CLAIM:(legacy|source-first|finish):", "", ref) for ref in refs}
    return (refs | short | ids(model, P) | ids(model, P, "sourcePrintingId") | ids(model, C) | ids(model, ED)) - {None}


def specimen_citations(model: dict) -> tuple[int, list]:
    targets = citation_targets(model)
    pairs = [(s["specimenId"], ref) for s in model["specimens"].values() for ref in s["citedBy"]]
    return len(pairs), [f"{label} -> {ref}" for label, ref in pairs if ref not in targets]


def change_specimen(**values):
    """Change a specimen that no set edition code or locality marker rests on."""
    def mutate(m: dict) -> None:
        named = {str(r["sourceRef"]).removeprefix("specimen:") for r in rows(m, CODE) + rows(m, MARK)}
        key = next(k for k in m["specimens"] if k not in named)
        m["specimens"] = dict(m["specimens"], **{key: dict(m["specimens"][key], **values)})
    return mutate


def rarity_ids(model: dict) -> tuple[int, list]:
    """RA1: one printed rarity has one normalizedId, whatever its case."""
    found = {}
    for item in rows(model, P):
        rarity = item["rarity"]
        found.setdefault((rarity["display"] or "").casefold(), set()).add(rarity["normalizedId"])
    return len(found), sorted(display for display, values in found.items() if len(values) > 1)


def split_rarity(m: dict) -> None:
    row = edit(m, P, lambda r: r["rarity"]["normalizedId"] == "promo")
    row["rarity"]["normalizedId"] = None


def unit_completeness(model: dict) -> tuple[int, list]:
    """CS1: a finish list closes for its whole unit, so each active printing of the unit carries its status."""
    status = {u["finishUnitId"]: u["completenessStatus"] for u in rows(model, FU)}
    found = [r for r in rows(model, P) if r["active"] and r["finishUnitId"] in status]
    return failing(found, lambda r: r["completenessStatus"] != status[r["finishUnitId"]], lambda r: r["itemId"])


def artwork_artists(model: dict) -> tuple[int, list]:
    """AR1: one artwork has one illustrator in every language, spelled one way (owner decision, 2026-12-26).
    The artwork group decides, not the work: one card text can appear under different artworks."""
    group = {r["cardReleaseId"]: r["group"] for r in rows(model, "images.artworkGroups")}
    found = {}
    for item in rows(model, P):
        if item["active"] and item.get("artist") and item["cardReleaseId"] in group:
            found.setdefault(group[item["cardReleaseId"]], set()).add(item["artist"])
    return len(found), [f"{name}: {', '.join(sorted(artists))}" for name, artists in sorted(found.items())
                        if len(artists) > 1]


def reopen_printing(m: dict) -> None:
    row = edit(m, P, lambda r: r["active"] and r["completenessStatus"] == "owner-adjudicated")
    row["completenessStatus"] = "positive-evidence-only"
    row.pop("completenessEvidence", None)


def sets_without_edition(model: dict) -> tuple[int, list]:
    return missing(((s["localSetId"], s["localSetId"]) for s in rows(model, LS)), ids(model, ED, "localSetId"))


def orphan_set(m: dict) -> list:
    return [dict(next(s for s in rows(m, LS) if "finishRule" not in s and "baseSetCode" not in s),
                 localSetId="LOCALSET:~", localSetCode="~")]


DOMAIN = {
    "rule 4: not-printed if and only if an owner adjudication is cited": (
        records(C, lambda c: (c["applicationStatus"] == "not-printed") != (c["adjudicationId"] is not None)),
        change(C, lambda c: c["adjudicationId"], applicationStatus="disputed", evidenceInference="disagreement")),
    "application status follows verdict, granularity and inference": (application_status, change(
        C, lambda c: c["applicationStatus"] == "exists", evidenceGranularity="market-or-era")),
    "resolved claims carry provider, evidence, sourceType, granularity": (
        records(C, incomplete_claim, resolved), change(C, RESOLVED_CLAIM, evidence="short")),
    "E1: sourceUrl holds a URL or nothing": (
        records(C, lambda c: c["sourceUrl"] is not None and not c["sourceUrl"].startswith("http"), resolved),
        change(C, lambda c: RESOLVED_CLAIM(c) and c["sourceUrl"], sourceUrl="see notes")),
    "E3: an uncorroborated claim without URL rests on tier 1-2": (unverifiable, unverifiable_claim),
    "E9: no external absence authority; tiers 1, 2, 3, 5": (
        records("evidence.providers", absence_authority), change("evidence.providers", absenceScopes=["regional"])),
    "S13: sourceRef holds a reference or nothing": (
        records(C, lambda c: bool(c["sourceRef"]) and not c["sourceRef"].startswith("specimen:"), resolved),
        change(C, lambda c: RESOLVED_CLAIM(c) and not SPECIMEN(c), sourceRef="a sentence")),
    "S14: specimen authority cites a specimen": (records(
        C, lambda c: c["providerId"] in SPECIMEN_PROVIDERS and not str(c["sourceRef"] or "").startswith("specimen:"),
        resolved), change(C, SPECIMEN, sourceRef=None)),
    "item kind matches what the item carries": (item_kinds, change(
        P, lambda r: r["itemKind"] == "finish-candidate", physicalPrintingId="PHYSICAL:invented")),
    "work mapping state matches workId": (work_mapping, change(P, workMappingState="unmapped")),
    "owner-adjudicated completeness carries completenessEvidence": (
        records(P, lambda r: r["completenessStatus"] == "owner-adjudicated" and "completenessEvidence" not in r),
        lambda m: edit(m, P, lambda r: "completenessEvidence" in r).pop("completenessEvidence")),
    "markings are role-structured and finish-safe": (markings, change(
        P, markings=[{"kind": "stamp", "role": "invented", "text": "x"}])),
    "not-applicable finish units carry nothing": (not_applicable_units, change(
        FU, lambda u: u["applicabilityStatus"] == "not-applicable", unresolved=["x"])),
    "gallery sizes are 240, 480 and a full size of 600-1200 px, content-addressed": (
        records("images.galleryImages", gallery_sizes_error),
        lambda m: edit(m, "images.galleryImages")["images"][2].update(width=599)),
    "a stamp marks only a representative image, with visible text": (
        records("images.galleryImages", lambda r: "stamp" in r and (r["scope"] != "representative"
                                                                    or not r["stamp"].strip())),
        lambda m: edit(m, "images.galleryImages", lambda r: r["scope"] == "exact-printing").update(
            stamp="Reverse Holo")),
    "a stamped render is also its item's preview, unless that is an exact image": (misplaced_stamps, stamp_elsewhere),
    "an item with an exact gallery image shows an exact preview": (inexact_previews, product_preview),
    "finish printings cite sources, none with absence authority": (records(FP, source_error), change(FP, sources=[])),
    "an unknown finish keeps its finish unit unresolved": (unknown_finishes, change(
        FP, lambda r: "finish" in r, finish="unknown")),
    "O1: an owner rarity rule holds for every set card of its class": (rarity_rules, rule_rejects_holo),
    "E13: an owner finish decision closes only the list the evidence established": (finish_decisions, change(
        FU, lambda u: u["completenessStatus"] == "owner-adjudicated",
        availableFinishes=["holo", "mirror-holo", "non-holo", "reverse-holo"])),
    "A1: every active card release shows one artwork group": (
        lambda m: missing(((r["itemId"], r["cardReleaseId"]) for r in rows(m, P) if r["active"]),
                          ids(m, "images.artworkGroups")),
        lambda m: (lambda row: rows(m, "images.artworkGroups").remove(row))(  # edit() first copies the list
            edit(m, "images.artworkGroups", lambda r: r["group"] == "snorlax-ramen"))),
    "A2: every artwork is shown by a card release": (
        lambda m: missing(((a["group"], a["group"]) for a in rows(m, "images.artworks")),
                          {r["group"] for r in rows(m, "images.artworkGroups")}),
        add_row("images.artworks", lambda m: [{"group": "~unused", "cameo": False}])),
    "R1: a set relation joins two different local sets once, under a SETREL id": (
        relation_identity, add_row(REL, lambda m: [relation(m, toLocalSetId=plain_sets(m)[0])])),
    "R2: a set relation rests on a stated source with a URL or on the owner, never on tier 5": (
        relation_sources, add_row(REL, lambda m: [relation(m, providerId=first_provider(m, 5))])),
    "R3: a local set has one availability-merging partner per locality": (merging_partners, add_row(REL, merging_pair)),
    "R4: coverage and differences fit the relation type": (
        lambda m: failing(typed_relations(m), lambda pair: coverage_error(*pair), lambda pair: pair[0]["relationId"]),
        add_row(REL, lambda m: [relation(m, coverage=None)])),
    "V1: a Cardmarket variant code is its base set's code plus the prefix": (
        variant_codes, change(VAR, variantPrefix="y")),
    "V2: no local set carries a Cardmarket variant code: x-sets are normalized into their base set": (
        normalized_variants, add_rows(
            add_row(LS, variant_set), add_row(ED, lambda m: edition_of(m, "LOCALSET:~")))),
    "LM1: a locality marker cites a specimen of its language that shows it": (locality_markers, foreign_marker),
    "LS1: no local set rests on a claim the owner adjudicated not-printed": (adjudicated_sets, not_printed_source),
    "RE1: a release event's source is checkable or strong": (release_sources, weak_release),
    "RE2: a set edition's release date is its event's": (edition_dates, change(
        ED, lambda e: e["releaseEventId"], releaseDate="1999-01-01")),
    "D1: a date known only to its month falls on the 1st": (month_dates, mid_month),
    "D2: a run card is not dated before its own set edition": (early_run_cards, early_card),
    "D3: an item dated by its set edition cites that edition's source": (inherited_date_source, stale_date_source),
    "D4: an item's own date differs from its set edition's": (repeated_dates, repeated_date),
    "RE3: every release event dates a set edition": (unused_events, add_row(
        EV, lambda m: [dict(rows(m, EV)[0], releaseEventId="EVENT:~")])),
    "PC1: a printed set code rests on a card image, a tier 1-2 URL or the owner": (code_sources, weak_code),
    "PC2: the locality marker is registered for the edition's localization": (code_markers, foreign_code_marker),
    "PC3: the cited specimen is in the edition's language and shows the code verbatim": (
        code_specimens, foreign_code_specimen),
    "PC4: printed set code = base code plus locality marker": (
        lambda m: failing(code_context(m), lambda c: composed_code_error(c[0], c[2]), lambda c: c[0]["setEditionId"]),
        change(CODE, lambda r: r["printedBaseCode"], printedBaseCode="ZZZ")),
    "PC5: a base code carries no marker and no regulation mark": (base_codes, marked_base),
    "PC6: a base code is carried by a printed set code of the set": (carried_bases, lambda m: edit(
        m, LS, lambda s: s["localSetId"] in plain_sets(m) and "baseSetCode" not in s).update(baseSetCode="ZZ")),
    "FP1: expected finishes are shown by the cited cards of the local set and rarity class": (
        profile_support, change(PROF, lambda p: p["profileId"] == "FINPROF-0026", expects=["holo"])),
    "FP2: exclude a finish only with a set-wide owner decision or a stated, retained set rule": (
        profile_exclusions, lambda m: edit(m, PROF, lambda p: bool(p["excludes"])).update(  # a card decision does
            basis="owner-adjudication",  # not reach a set
            adjudicationId=m["owner"]["finishDecisions"][0]["adjudicationId"])),
    "SP1: a specimen names its language as sets.localizations spells it": (
        specimen_languages, change_specimen(language="Chinese (Traditional)")),
    "SP2: every specimen citedBy resolves to a printing, claim or set edition": (
        specimen_citations, change_specimen(citedBy=[None])),
    "SR1: every claim, rarity and set reference resolves": (claim_references, cite_unknown_source),
    "SR2: a source names registered providers and something a reader can check": (
        source_records, change(SRC, providerIds=["none"])),
    "SR3: every source is cited": (unused_sources, add_row(SRC, lambda m: [dict(rows(m, SRC)[0], sourceId="~")])),
    "OA1: an owner finish decision names a known language and, for one card, an existing finish unit": (
        decision_units, misspelled_decision),
    "RA1: one printed rarity has one normalizedId": (rarity_ids, split_rarity),
    "CS1: an active printing carries the completeness status of its finish unit": (unit_completeness, reopen_printing),
    "AR1: one artwork has one illustrator, spelled one way": (
        artwork_artists, change(P, lambda r: r["active"] and r.get("artist") == "Shizurow", artist="SHizURow")),
    "LS2: every local set has a set edition": (sets_without_edition, add_row(LS, orphan_set)),
    "FR1: each finish-rule assignment names a known rule": (known_finish_rules, unregistered_finish_rule),
    "FR2: a set has at most one finish-rule assignment per locality": (
        unique_finish_assignments, duplicate_finish_assignment),
}


RULES = {
    "specimen photographer: attributed photos require evidence and archive hash": (
        specimen_photographers, unbased_attribution),
    "specimen provenance: photographSource is never a local filing path": (specimen_sources, local_source),
    "retained evidence: no JSON value is a local filing path": (evidence_sources, local_evidence),
    "retained evidence: no image carries a location": (image_locations, lambda m: m.update(
        evidence_images=dict(m["evidence_images"], **{"verification/evidence/x/original.webp": True}))),
    "links: every published link is a web address": (link_schemes, change(
        "evidence.providers", homepage="javascript:alert(1)")),
    "format: canonical serialization": (file_format, lambda m: m.update(
        raw=dict(m["raw"], sets=m["raw"]["sets"] + b" "))),
    "format: unique ids in sorted order": (id_order, replace("sets", works=lambda works: works[::-1])),
    "schema": (schema, change("sets.works", colour="blue")),
    **REFERENCES, **DOMAIN,
}


def run(model: dict) -> dict:
    return {name: check(model) for name, (check, _) in RULES.items()}


def fired(model: dict) -> set:
    return {name for name, (_, errors) in run(model).items() if errors}


def canonical_raw(model: dict) -> dict:
    return {file: dump(model[file]).encode("utf-8") for file in FILES}


def standalone_assignment_selftest(base: dict) -> None:
    fp1 = dict(base)
    row = edit(fp1, LS, lambda local: any(local.get("finishRule", {}).get("itemIdsByRarity", {}).values()))
    row["finishRule"]["itemIdsByRarity"] = {}
    fp1["raw"] = canonical_raw(fp1)
    assert {name.split(":")[0] for name in fired(fp1)} == {"FP1"}
    fp2 = dict(base)
    row = edit(fp2, LS, lambda local: local.get("finishRule", {}).get("sourceRef"))
    row["finishRule"]["sourceRef"] = None
    fp2["raw"] = canonical_raw(fp2)
    assert {name.split(":")[0] for name in fired(fp2)} == {"FP2"}
    card_only = dict(base)
    row = edit(card_only, LS, lambda local: local.get("finishRule", {}).get("basis") == "owner-adjudication")
    row["finishRule"]["adjudicationId"] = base["owner"]["finishDecisions"][0]["adjudicationId"]
    card_only["raw"] = canonical_raw(card_only)
    assert {name.split(":")[0] for name in fired(card_only)} == {"FP2"}


def link_scheme_selftest(base: dict) -> None:
    for link in ("java\nscript:alert(1)", "\x01javascript:alert(1)", "//example.org/x", "http:example.org"):
        staged = dict(base)
        edit(staged, "evidence.providers")["homepage"] = link
        assert link_schemes(staged)[1] == [link], link


def unused_finish_rules_selftest(base: dict) -> None:
    assigned = {rule for _, rule in assigned_rule_ids(base)}
    used = [row for row in rows(base, "sets.finishRules") if row["ruleId"] in assigned]
    staged = dict(base, sets=dict(base["sets"], finishRules=used))
    assert not unused_finish_rules(staged)
    used.append(dict(used[0], ruleId="FR-unused-test"))
    assert unused_finish_rules(staged) == ["FR-unused-test"]


def selftest(base: dict) -> int:
    assert not fired(base), fired(base)
    for name, (_, mutate) in RULES.items():
        model = dict(base)
        mutate(model)
        if model["raw"] is base["raw"]:  # the documents changed: re-serialize them
            model["raw"] = {f: base["raw"][f] if model[f] is base[f] else dump(model[f]).encode("utf-8")
                            for f in FILES}
        assert fired(model) == {name}, (name, fired(model))
    bom = dict(base, raw=dict(base["raw"], sets=b"\xef\xbb\xbf" + base["raw"]["sets"]))  # load() tolerates it
    assert fired(bom) == {"format: canonical serialization"}, fired(bom)
    decision_scope_selftest()
    standalone_assignment_selftest(base)
    unused_finish_rules_selftest(base)
    link_scheme_selftest(base)
    print(f"selftest ok: each of {len(RULES)} rules fires on exactly its own mutation")
    return 0


def digest(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def gps_entries(data: bytes, tiff: int) -> int:
    """The number of entries in the GPS IFD of the TIFF/Exif block at `tiff`, 0 when it has none."""
    order = "big" if data[tiff:tiff + 2] == b"MM" else "little"
    read = lambda at, size: int.from_bytes(data[at:at + size], order)  # noqa: E731
    ifd0 = tiff + read(tiff + 4, 4)
    count = read(ifd0, 2)
    for entry in range(count if count <= 512 else 0):  # more is image data that looks like a TIFF header
        at = ifd0 + 2 + 12 * entry
        if (read(at, 2), read(at + 4, 4)) == (0x8825, 1) and read(at + 2, 2) in (4, 13):  # GPSInfo, one IFD offset
            return read(tiff + read(at + 8, 4), 2)
    return 0


def carries_location(data: bytes) -> bool:
    """A photograph carries location metadata: an Exif GPS IFD with entries, or XMP GPS coordinates.
    The photo repository is public, so intake removes it (snoredex-specimen-intake)."""
    starts = {m.start() for m in re.finditer(rb"MM\x00\x2a|II\x2a\x00", data)}
    return b"GPSLatitude" in data or any(gps_entries(data, s) for s in starts if len(data) > s + 8)


def photo_problems(photos: Path, photographs: dict) -> tuple[int, list, list]:
    """Every photograph the register names exists under the photo checkout with its SHA-256 and without
    location metadata. Also returns the photographs no record names: an intake in flight pushes its
    photograph before its record lands. They carry no location either, as that repository is public."""
    problems = []
    for path, sha in sorted(photographs.items()):
        file = photos / path
        if not file.is_file():
            problems.append(f"{path}: missing")
        elif digest(file) != sha:
            problems.append(f"{path}: SHA-256 differs")
        elif carries_location(file.read_bytes()):
            problems.append(f"{path}: carries GPS location metadata")
    present = {f.relative_to(photos).as_posix() for f in (photos / PHOTO_DIR).rglob("*") if f.is_file()}
    unnamed = sorted(present - photographs.keys())
    problems += [f"{path}: carries GPS location metadata" for path in unnamed
                 if carries_location((photos / path).read_bytes())]
    return len(photographs), problems, unnamed


def photo_selftest() -> None:
    """One matching file passes; a changed byte and a missing file fail; an unnamed file is only reported."""
    with tempfile.TemporaryDirectory() as tmp:
        root, name = Path(tmp), "SPEC-0001.png"
        (root / PHOTO_DIR).mkdir(parents=True)
        file = root / PHOTO_DIR / name
        file.write_bytes(b"photo")
        register = {PHOTO_DIR + name: digest(file)}
        assert photo_problems(root, register) == (1, [], []), photo_problems(root, register)
        file.write_bytes(b"photO")
        assert photo_problems(root, register)[1] == [f"{PHOTO_DIR}{name}: SHA-256 differs"]
        file.unlink()
        assert photo_problems(root, register)[1] == [f"{PHOTO_DIR}{name}: missing"]
        file.write_bytes(b"photo")
        (root / PHOTO_DIR / "SPEC-0002.png").write_bytes(b"other")
        assert photo_problems(root, register) == (1, [], [f"{PHOTO_DIR}SPEC-0002.png"])
        # big-endian TIFF: IFD0 at 8 with one GPSInfo entry pointing at a GPS IFD of 1 (located) or 0 entries
        tiff = lambda n: b"MM\x00\x2a" + (8).to_bytes(4, "big") + (1).to_bytes(2, "big") + (  # noqa: E731
            0x8825).to_bytes(2, "big") + b"\x00\x04\x00\x00\x00\x01" + (26).to_bytes(4, "big") + (
            0).to_bytes(4, "big") + n.to_bytes(2, "big") + b"\x00" * 12
        file.write_bytes(b"\xff\xd8\xff\xe1\x00\x30Exif\x00\x00" + tiff(1))
        register = {PHOTO_DIR + name: digest(file)}
        assert photo_problems(root, register)[1] == [f"{PHOTO_DIR}{name}: carries GPS location metadata"]
        assert photo_problems(root, {})[1] == [f"{PHOTO_DIR}{name}: carries GPS location metadata"], "no record yet"
        assert carries_location(b"\0" * 300000 + tiff(1)), "metadata may follow the image data"
        file.write_bytes(b"\xff\xd8\xff\xe1\x00\x30Exif\x00\x00" + tiff(0))
        register = {PHOTO_DIR + name: digest(file)}
        assert photo_problems(root, register)[1] == []


def check_photos(photos: Path | None, model: dict) -> int:
    if photos is None:
        print("note originals not checked: run python scripts/check.py --photos DIR against a photo-repository checkout")
        return 0
    count, problems, unnamed = photo_problems(photos, model["photographs"])
    print(f"{'FAIL' if problems else 'ok  '} originals in {photos} match their SHA-256 and carry no GPS: "
          f"{count} checked"
          + (f", {len(problems)} failing: {problems[:5]}" if problems else ""))
    if unnamed:
        print(f"note {len(unnamed)} photograph(s) in {photos} not named by the register: {unnamed[:5]}")
    return 1 if problems else 0


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--selftest", action="store_true", help="mutate the loaded model, expect each rule to fire")
    parser.add_argument("--photos", type=Path, metavar="DIR", help="a checkout of the photo repository to verify")
    args = parser.parse_args()
    model = load()
    if args.selftest:
        photo_selftest()
        return selftest(model)
    results = run(model)
    for name, (count, errors) in results.items():
        print(f"{'FAIL' if errors else 'ok  '} {name}: {count} checked"
              + (f", {len(errors)} failing: {errors[:5]}" if errors else ""))
    failed = sum(bool(errors) for _, errors in results.values())
    unused = unused_finish_rules(model)
    if unused:
        print(f"note FR3: finish rules with no set assignment: {', '.join(unused)}")
    print(f"check: {len(results) - failed} of {len(results)} rules hold")
    return 1 if check_photos(args.photos, model) or failed else 0


if __name__ == "__main__":
    sys.exit(main())

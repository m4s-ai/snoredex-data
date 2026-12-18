"""List the printings a card probably has, before searching for their evidence: a research guide.

Given a set, a collector number and a rarity, it reports every language edition of that set and of
the sets related to it (set relations, followed transitively), the finishes the owner's rarity pattern
expects there, the finishes the catalogue records for the same rarity in that edition, and what the
catalogue already holds for the number. Across a renumbered list the number and the rarity need
looking up. It writes nothing. An expectation confirms and refutes
nothing: only evidence makes a printing (METHODOLOGY, "The owner's rarity pattern").

    python scripts/expect.py PAR 175 Common
    python scripts/expect.py TWM 187 "Illustration Rare" --date 2024-05-24   # a set not catalogued yet
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Lists the same numbers, so a number carries across; any other relation needs the number looked up.
SAME_NUMBERS = {"identical-list", "same-list-different-finish"}
REVERSE_FROM = "2002-05-24"  # Legendary Collection: the first Western reverse holos
SV_FROM = {"west": "2023-03-31", "asia": "2023-01-20", "cn": "2023-01-20"}  # every Rare is holo
ASIA_REVERSE = "reverse or mirror only in high-class and special sets: check the set"
# The owner's rarity pattern (METHODOLOGY) as a table: region, era, rarity class -> expected finishes.
PATTERN = {
    ("west", "early"): {"low": ["non-holo"], "rare": ["non-holo"], "holo-rare": ["holo"]},
    ("west", "reverse"): {"low": ["non-holo", "reverse-holo"], "rare": ["non-holo", "reverse-holo"],
                          "holo-rare": ["holo", "reverse-holo"]},
    ("west", "sv"): {"low": ["non-holo", "reverse-holo"], "rare": ["holo", "reverse-holo"],
                     "holo-rare": ["holo", "reverse-holo"]},
    ("asia", "early"): {"low": ["non-holo"], "rare": ["non-holo or holo"], "holo-rare": ["holo"]},
    ("asia", "sv"): {"low": ["non-holo"], "rare": ["holo"], "holo-rare": ["holo"]},
    ("cn", "early"): {"low": ["non-holo", "reverse-holo"], "rare": ["holo", "reverse-holo"],
                      "holo-rare": ["holo", "reverse-holo"]},
}
PATTERN[("cn", "sv")] = PATTERN[("cn", "early")]
RARITY_CLASS = {
    **dict.fromkeys(("common", "uncommon", "c", "u"), "low"), "rare": "rare", "r": "rare",
    "holo rare": "holo-rare", "rare holo": "holo-rare",
    **dict.fromkeys(("double rare", "rr", "triple rare", "rrr", "ultra rare", "illustration rare", "ir",
                     "special illustration rare", "sir", "art rare", "ar", "special art rare", "sar",
                     "secret rare", "rainbow rare", "hyper rare", "hr", "super rare", "sr", "ur",
                     "shiny rare", "s", "shiny ultra rare", "ssr", "character rare", "chr", "character super rare", "csr",
                     "ace spec rare", "ace"), "special")}
FAMILY = {"mirror-holo": "reverse-holo"}
FINISHES = ("non-holo", "holo", "reverse-holo")  # the pattern's other entries are notes, not printings
RARITY_CLASSES = frozenset((*RARITY_CLASS.values(), "promo", "unknown"))
FINISH_RULE_INVENTORY = ROOT / "verification" / "evidence" / "issue-1567-finish-rule-inventory-20261218"


def rarity_class(rarity: str) -> str:
    """low, rare, holo-rare, special (one holo version), promo, or unknown: a label the pattern does
    not cover (Fixed, N, no printed rarity symbol) gets no expectation."""
    text = rarity.strip().casefold()
    if "promo" in text:
        return "promo"
    return RARITY_CLASS.get(text, "unknown")


def rule_holds(rule: dict, rarity: str, locality: str, date: str | None, code: str) -> bool:
    """Whether an owner rarity rule covers a set card: its rarity class, and where the rule names them its
    regions, a release within its bounds (from on or after, before earlier; an undated card stays outside) and
    no set it excepts."""
    return (rarity_class(rarity or "") == rule["rarityClass"]
            and region(locality) in rule.get("regions", (region(locality),))
            and (not rule.get("before") or bool(date) and date < rule["before"])
            and (not rule.get("from") or bool(date) and date >= rule["from"])
            and code not in rule.get("exceptSets", ()))


def region(locality: str) -> str:
    return {"WEST": "west", "LATAM": "west", "CN": "cn"}.get(locality, "asia")


def era(place: str, date: str | None) -> str | None:
    if not date:
        return None
    if date >= SV_FROM[place]:
        return "sv"
    return "reverse" if place == "west" and date >= REVERSE_FROM else "early"


def expected(locality: str, date: str | None, kind: str, profile: dict | None = None) -> list[str]:
    """The pattern's finishes; a special rarity has one holo version and a promo needs its own source. A set's
    finish profile (data/sets.json) adds the finishes its catalogued cards show and removes only what an
    owner adjudication excludes."""
    found = pattern(locality, date, kind)
    if not profile:
        return found
    left = [f for f in found if f not in profile["excludes"]]
    added = [f for f in profile["expects"] if f not in left]
    excluded = ", ".join(profile["excludes"])
    by = (f"owner excluded {excluded}: {profile['adjudicationId']}" if profile.get("basis") != "source-stated"
          else f"source excludes {excluded}: {profile['providerId']}")
    note = [by] if excluded else []
    return [f for f in left if f in FINISHES] + added + [f for f in left if f not in FINISHES] + note


def pattern(locality: str, date: str | None, kind: str) -> list[str]:
    if kind in ("special", "promo", "unknown"):
        return {"special": ["holo"], "promo": ["one version: find its source"],
                "unknown": ["rarity outside the pattern: read the set's checklist"]}[kind]
    place = region(locality)
    found = PATTERN.get((place, era(place, date) or "?"))
    if not found:
        return ["unknown era: pass --date"]
    return found[kind] + ([ASIA_REVERSE] if place == "asia" else [])


def number_key(number: str | None) -> str:
    return (number or "").split("/")[0].lstrip("0").casefold()


def assigned_profiles(sets: dict):
    """Expand each assigned clause with the local set's proof and its cited cards for the rarity."""
    rules = {rule["ruleId"]: rule["byRarity"] for rule in sets.get("finishRules", [])
             if isinstance(rule.get("ruleId"), str) and isinstance(rule.get("byRarity"), dict)}
    for local_set in sets["localSets"]:
        assignment = local_set.get("finishRule")
        if not isinstance(assignment, dict):
            continue
        rule_id = assignment.get("ruleId")
        clauses = rules.get(rule_id, {}) if isinstance(rule_id, str) else {}
        local_id = local_set["localSetId"]
        item_ids = assignment.get("itemIdsByRarity")
        for rarity, clause in clauses.items():
            if isinstance(clause, dict):
                yield {**assignment, **clause, "localSetId": local_id, "rarityClass": rarity,
                       "profileId": f"{local_id}/{rule_id}/{rarity}",
                       "itemIds": item_ids.get(rarity, []) if isinstance(item_ids, dict) else []}


def finish_profiles(sets: dict) -> dict:
    """Resolve assigned rule clauses by local set and rarity; a set-specific profile takes precedence."""
    return {(row["localSetId"], row["rarityClass"]): row
            for row in (*assigned_profiles(sets), *sets.get("finishProfiles", []))}


def load(root: Path = ROOT) -> dict:
    read = lambda name: json.loads((root / "data" / name).read_text(encoding="utf-8"))  # noqa: E731
    sets, printings = read("sets.json"), read("printings.json")["printings"]
    groups = {row["cardReleaseId"]: row["group"] for row in read("images.json")["artworkGroups"]}
    owner = json.loads((root / "verification" / "owner_adjudications.json").read_text(encoding="utf-8"))
    return {"sets": sets, "printings": [row for row in printings if row["active"]], "groups": groups,
            "profiles": finish_profiles(sets),
            "editionSets": {row["setEditionId"]: row["localSetId"] for row in sets["setEditions"]},
            "languages": {row["localizationId"]: row["displayName"] for row in sets["localizations"]},
            "sourceLanguages": {row["localizationId"]: row["language"] for row in sets["localizations"]},
            "decisions": {(row["setCode"].casefold(), number_key(row["number"]), row["language"]): row
                          # a decision naming its unit yields to one keyed by set, number and language
                          for row in sorted(owner["finishDecisions"], key=lambda r: "finishUnitId" not in r)}}


def find_sets(model: dict, query: str, locality: str | None = None) -> list[dict]:
    wanted = query.casefold()
    return [row for row in model["sets"]["localSets"] if locality in (None, row["locality"])
            and wanted in {(row.get(key) or "").casefold() for key in ("localSetCode", "baseSetCode", "localSetName")}]


def neighbours(model: dict, set_id: str) -> list[tuple[str, str, bool]]:
    """Related sets, the relation type, and whether a number carries: only across a same-numbered list
    whose relation has no note, since a note records numbering exceptions (Korean sv4K swaps 059/060)."""
    found = []
    for relation in model["sets"]["setRelations"]:
        ends = (relation["fromLocalSetId"], relation["toLocalSetId"])
        if set_id in ends:
            carries = relation["relationType"] in SAME_NUMBERS and not relation["note"]
            found.append((ends[1] if ends[0] == set_id else ends[0], relation["relationType"], carries))
    return found


def related(model: dict, starts: list[dict]) -> list[tuple[str, str, bool]]:
    """Every reachable local set with how it was reached and whether the number carries to it."""
    # A code shared by several local sets (sv4K in JP, KR and TH, SM-P) does not say whose number it is.
    reached = {row["localSetId"]: ("queried set", len(starts) == 1) for row in starts}
    queue = list(reached)
    while queue:
        current = queue.pop(0)
        for other, kind, carries in neighbours(model, current):
            if other not in reached:
                reached[other] = (kind, reached[current][1] and carries)
                queue.append(other)
    return [(set_id, kind, same) for set_id, (kind, same) in reached.items()]


def at(model: dict, edition_id: str, number: str) -> list[dict]:
    return [row for row in model["printings"] if row["setEditionId"] == edition_id and row["finish"]
            and number_key(row["collectorNumber"]) == number_key(number)]


def held(model: dict, edition_id: str, number: str, family: bool = True) -> list[str]:
    """The set card's finishes, by family or as recorded; a distribution variant (prerelease, league, blister)
    is not the set card."""
    return sorted({FAMILY.get(row["finish"], row["finish"]) if family else row["finish"]
                   for row in at(model, edition_id, number) if not row["distribution"]})


def variants(model: dict, edition_id: str, number: str) -> list[str]:
    return sorted({f"{row['finish']} ({row['distribution'].get('name') or row['distribution']['kind']})"
                   for row in at(model, edition_id, number)
                   if row["distribution"]})


def same_rarity(row: dict, rarity: str) -> bool:
    """The same pattern class; a label outside the pattern matches only itself."""
    other, kind = row["rarity"]["display"] or "", rarity_class(rarity)
    return other.casefold() == rarity.casefold() if kind == "unknown" else rarity_class(other) == kind


def seen(model: dict, edition_id: str, rarity: str) -> list[str]:
    """Finishes the catalogue records in this edition for cards of the same rarity."""
    return sorted({FAMILY.get(row["finish"], row["finish"]) for row in model["printings"]
                   if row["setEditionId"] == edition_id and row["finish"] and not row["distribution"]
                   and same_rarity(row, rarity)})


def to_find(hope: list[str], has: list[str], decision: dict | None) -> list[str]:
    """Expected finishes not yet held; an owner finish decision closes the list and rejects finishes."""
    if not decision:
        return [f for f in hope if f in FINISHES and f not in has]
    left = [f for f in decision["availableFinishes"] if f not in has]
    return left + [f"owner closed the list: {decision['adjudicationId']}"]


def edition_row(model: dict, edition: dict, local_set: dict, how: tuple, number: str, rarity: str) -> dict:
    relation, same = how
    profile = model["profiles"].get((local_set["localSetId"], rarity_class(rarity)))
    hope = expected(local_set["locality"], edition.get("releaseDate"), rarity_class(rarity), profile)
    has = held(model, edition["setEditionId"], number) if same else []
    decision = model["decisions"].get((local_set["localSetCode"].casefold(), number_key(number),
                                       model["sourceLanguages"][edition["localizationId"]])) if same else None
    return {"set": local_set["localSetCode"], "language": model["languages"][edition["localizationId"]],
            "released": edition.get("releaseDate") or "?", "relation": relation,
            "number": number if same else "look it up", "expects": hope,
            "seen": seen(model, edition["setEditionId"], rarity), "has": has,
            "recorded": held(model, edition["setEditionId"], number, False) if same else [],
            "variants": variants(model, edition["setEditionId"], number) if same else [],
            "owner": decision["availableFinishes"] if decision else [],
            "excluded": profile["excludes"] if profile else [],
            "missing": to_find(hope, has, decision)}


def targets(model: dict, query: str, number: str, rarity: str, locality: str | None = None) -> list[dict]:
    sets = {row["localSetId"]: row for row in model["sets"]["localSets"]}
    rows = []
    for set_id, relation, same in related(model, find_sets(model, query, locality)):
        for edition in (e for e in model["sets"]["setEditions"] if e["localSetId"] == set_id):
            rows.append(edition_row(model, edition, sets[set_id], (relation, same), number, rarity))
    return rows


def card_groups(model: dict, set_ids: set, number: str) -> set:
    """The artwork groups of the catalogued cards at this number in these sets."""
    return {model["groups"].get(row["cardReleaseId"]) for row in model["printings"]
            if model["editionSets"][row["setEditionId"]] in set_ids
            and number_key(row["collectorNumber"]) == number_key(number)} - {None}


def printed(row: dict) -> tuple[str, str]:
    return row["collectorNumber"] or "–", row["rarity"]["display"] or "–"


def same_artwork(model: dict, query: str, number: str, locality: str | None = None) -> list[dict]:
    """Printings outside the related sets that show the same artwork group as the queried card: a promo in
    one locality is a set card in another (XY-P and BKT), which no set relation links."""
    starts = find_sets(model, query, locality)
    reached = {set_id for set_id, _, _ in related(model, starts)}
    groups = card_groups(model, {row["localSetId"] for row in starts}, number)
    sets = {row["localSetId"]: row["localSetCode"] for row in model["sets"]["localSets"]}
    language = {row["setEditionId"]: model["languages"][row["localizationId"]] for row in model["sets"]["setEditions"]}
    found = {}
    for row in (r for r in model["printings"] if model["groups"].get(r["cardReleaseId"]) in groups):
        set_id = model["editionSets"][row["setEditionId"]]
        if set_id not in reached:
            key = (sets[set_id], language[row["setEditionId"]], *printed(row))
            found.setdefault(key, set()).add(row["finish"] or "unknown")
    return [{"set": key[0], "language": key[1], "number": key[2], "rarity": key[3], "finishes": sorted(finishes)}
            for key, finishes in sorted(found.items())]


def artwork_table(rows: list[dict]) -> str:
    lines = ["Same artwork elsewhere (not a related set: look up each edition's own list):", "",
             "| Set | Language | Number | Rarity | Catalogue has |", "|---|---|---|---|---|"]
    return "\n".join(lines + [f"| {r['set']} | {r['language']} | {r['number']} | {r['rarity']} | "
                              f"{', '.join(r['finishes'])} |" for r in rows])


def table(rows: list[dict]) -> str:
    columns = ("Set", "Language", "Released", "Reached by", "Number", "Pattern expects", "Same rarity here",
               "Catalogue has", "Variants held", "To find")
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    join = lambda values: ", ".join(values) or "–"  # noqa: E731
    lines += [f"| {r['set']} | {r['language']} | {r['released']} | {r['relation']} | {r['number']} | "
              f"{join(r['expects'])} | {join(r['seen'])} | {join(r['has'])} | {join(r['variants'])} | "
              f"{join(r['missing'])} |" for r in rows]
    return "\n".join(lines)


def uncatalogued(rarity: str, date: str | None) -> str:
    kind = rarity_class(rarity)
    return ("The set is not in the catalogue: find its language editions first. The pattern expects "
            + "; ".join(f"{place}: {', '.join(expected(locality, date, kind))}"
                        for place, locality in (("Western", "WEST"), ("Japanese and Asian", "JP"),
                                                ("Simplified Chinese", "CN"))) + ".")


def queries(model: dict) -> set[tuple]:
    """One query per catalogued set card: set code, locality, number and rarity as recorded."""
    sets = {row["localSetId"]: row for row in model["sets"]["localSets"]}
    found = set()
    for row in model["printings"]:
        if row["itemKind"] == "verified-printing" and not row["distribution"]:
            local_set = sets[model["editionSets"][row["setEditionId"]]]
            found.add((local_set["localSetCode"], local_set["locality"], row["collectorNumber"] or "",
                       row["rarity"]["display"] or ""))
    return found


def gone(excludes: list[str]) -> set[str]:
    """The families an exclusion removes whole: reverse-holo goes only with its mirror-holo member."""
    return set(excludes) - ({"reverse-holo"} if "mirror-holo" not in excludes else set())


def unexpected(row: dict) -> set[str]:
    """A row's catalogued finishes that nothing expects. The pattern counts with its notes ("non-holo or
    holo") but only where it names a finish: a promo or a label outside the pattern cannot deviate. An owner
    exclusion is checked always against the recorded finish, so excluding a patterned reverse-holo leaves a
    mirror-holo alone; its annotation is display text. An owner finish decision on the card settles it."""
    named = {word for entry in row["expects"] if not entry.startswith(("owner excluded", "source excludes"))
             for word in re.split(r"[ ,]+", entry)} & set(FINISHES) - gone(row["excluded"])
    held = set(row["has"]) - {"unknown"} - set(row["owner"])
    recorded = set(row["recorded"]) - set(row["owner"])
    return (held - named if named else set()) | (recorded & set(row["excluded"]))


def deviations(model: dict) -> set[str]:
    """The baseline: every catalogued set-card finish the pattern and the set's profile do not expect."""
    found = set()
    for code, locality, number, rarity in queries(model):
        for row in targets(model, code, number, rarity, locality):
            if row["relation"] == "queried set":
                found |= {f"{row['set']} {number} {row['language']} ({rarity}): {f}" for f in unexpected(row)}
    return found


# The baseline's known deviations, each with its open question; a new one fails the gate until a set profile,
# an owner decision or a data correction explains it, and an explained one must leave this list (#1452).
KNOWN_DEVIATIONS: set[str] = set()  # AS5D 118 left on 2026-12-13: a deck card without rarity symbol, not RR
PROFILE = {"expects": ["holo"], "excludes": ["non-holo"], "adjudicationId": "OAF-test"}


CASES = (  # (call, expected) pairs for the pure rules
    (lambda: [rarity_class(r) for r in ("Common", "U", "Rare", "Holo Rare", "Illustration Rare", "PROMO", "Fixed")],
     ["low", "low", "rare", "holo-rare", "special", "promo", "unknown"]),
    (lambda: expected("WEST", "2024-05-24", "unknown"), ["rarity outside the pattern: read the set's checklist"]),
    (lambda: [era("west", d) for d in ("1999-01-09", "2015-11-04", "2023-11-03", None)],
     ["early", "reverse", "sv", None]),
    (lambda: era("asia", "2023-01-20"), "sv"),
    (lambda: expected("WEST", "2016-02-03", "low"), ["non-holo", "reverse-holo"]),
    (lambda: expected("JP", "2023-09-22", "rare"), ["holo", ASIA_REVERSE]),
    (lambda: expected("WEST", None, "low"), ["unknown era: pass --date"]),
    (lambda: "Western: non-holo" in uncatalogued("Common", "2024-05-24"), True),
    (lambda: expected("WEST", "2024-05-24", "low", PROFILE),  # a profile adds; only the owner removes
     ["reverse-holo", "holo", "owner excluded non-holo: OAF-test"]),
)


def check_paths(model: dict) -> None:
    """A distribution variant is not the set card (CL 33 prerelease holo); a promo shares its artwork with a
    set card no relation reaches (BKT 118 and XY-P); a set profile expects what its cards show (30C)."""
    english = next(r for r in targets(model, "CL", "33", "Rare") if r["language"] == "English")
    assert "holo" not in english["has"] and any(v.startswith("holo (") for v in english["variants"]), english
    assert {r["set"] for r in same_artwork(model, "BKT", "118", "WEST")} == {"XY-P"}
    assert "holo" in next(iter(targets(model, "30C EN", "119", "Common")))["expects"]


def check_rule_scope() -> None:
    """A scoped rarity rule covers only its region, cards released before its bound and sets it does not except."""
    rare = {"rarityClass": "rare", "regions": ["west"], "before": "2023-03-31", "exceptSets": ["CL"]}
    assert rule_holds(rare, "Rare", "LATAM", "2010-01-01", "HS")
    assert not rule_holds(rare, "R", "JP", "2010-01-01", "x")
    assert not rule_holds(rare, "Rare", "WEST", "2024-01-01", "x")
    assert not rule_holds(rare, "Rare", "WEST", None, "x")
    assert not rule_holds(rare, "Rare", "WEST", "2011-02-09", "CL")
    assert not rule_holds(rare, "Common", "WEST", "2010-01-01", "x")
    late = {"rarityClass": "rare", "from": "2023-03-31"}
    assert rule_holds(late, "Rare", "WEST", "2023-03-31", "x")
    assert not rule_holds(late, "Rare", "WEST", "2023-03-30", "x")
    assert not rule_holds(late, "Rare", "WEST", None, "x")


def check_baseline(model: dict) -> None:
    """The catalogue run matches the known deviations; an owner finish decision settles one."""
    holo = "30C EN 119 English (Common): holo"  # without its profile, the holo common deviates
    bare = dict(model, profiles={k: v for k, v in model["profiles"].items() if k[0] != "LOCALSET:WEST:30C%20EN"})
    assert holo in deviations(bare)
    decided = dict(bare, decisions={**model["decisions"], ("30c en", "119", "English"): {
        "availableFinishes": ["holo"], "adjudicationId": "OAF-test"}})
    assert holo not in deviations(decided)
    # an owner exclusion the catalogue contradicts is a deviation, however the annotation reads
    excluded = dict(model, profiles={**model["profiles"], ("LOCALSET:KR:sv2a", "low"): {
        "expects": ["reverse-holo"], "excludes": ["non-holo", "holo"], "adjudicationId": "OAF-test"}})
    assert "sv2a 143 Korean (U): non-holo" in deviations(excluded)
    only = dict(model, profiles={**model["profiles"], ("LOCALSET:KR:sv2a", "low"): {  # nothing positive left
        "expects": [], "excludes": ["non-holo", "reverse-holo"], "adjudicationId": "OAF-test"}})
    assert "sv2a 143 Korean (U): non-holo" in deviations(only)
    assert gone(["reverse-holo"]) == set() and gone(["reverse-holo", "mirror-holo"]) >= {"reverse-holo"}
    assert not unexpected({"expects": ["reverse-holo"], "excluded": ["non-holo", "holo", "reverse-holo"],
                           "has": ["reverse-holo"], "recorded": ["mirror-holo"], "owner": []})
    found = deviations(model)
    assert found == KNOWN_DEVIATIONS, {"new": sorted(found - KNOWN_DEVIATIONS),
                                       "explained, remove": sorted(KNOWN_DEVIATIONS - found)}


def check_catalogue(model: dict) -> None:
    """Snorlax Doll PAR 175: held in English, renumbered in Japan, reached in Korea through Japan."""
    rows = {(r["set"], r["language"]): r for r in targets(model, "PAR", "175", "Common")}
    english = rows[("PAR", "English")]
    assert english["number"] == "175", english
    assert english["expects"][:2] == ["non-holo", "reverse-holo"], english  # then the profile's exclusion note
    assert "reverse-holo" in english["has"], english
    assert set(english["missing"]) <= {"non-holo"}, english
    assert rows[("sv4K", "Japanese")]["number"] == "look it up", "a counterpart list renumbers"
    assert rows[("sv4K", "Korean")]["relation"] == "identical-list", "relations are followed transitively"
    assert not targets(model, "no such set", "1", "Common")


def check_numbering(model: dict) -> None:
    """A relation note records numbering exceptions: Korean sv4K swaps 059 and 060 (SETREL-0011). A code
    several local sets share carries no number until --locality names the queried one."""
    for query, locality in (("Ancient Roar", None), ("sv4K", "JP")):
        rows = {(r["set"], r["language"]): r for r in targets(model, query, "059", "Common", locality)}
        assert rows[("sv4K", "Korean")]["number"] == "look it up", (query, rows[("sv4K", "Korean")])
        assert rows[("sv4K", "Japanese")]["number"] == "059", (query, rows[("sv4K", "Japanese")])
    shared = targets(model, "sv4K", "059", "Common")
    assert all(row["number"] == "look it up" for row in shared), "a shared code is ambiguous"


def check_owner_decisions(model: dict) -> None:
    """KSS 26: the owner closed the list at non-holo and rejected reverse holo (OAF-20261101-KSS-26-*)."""
    rows = {r["language"]: r for r in targets(model, "KSS", "26", "Common")}
    english = rows["English"]["missing"]
    assert "reverse-holo" not in english and english[-1].endswith("OAF-20261101-KSS-26-en"), english


def inventory_assignments(sets: dict) -> dict:
    """Build full assignment records from the existing profiles and the approved mapping for selftests."""
    profiles = {row["profileId"]: row for row in sets["finishProfiles"]}
    assignments = {}
    proof = ("basis", "adjudicationId", "providerId", "sourceUrl", "sourceRef", "evidence")
    with (FINISH_RULE_INVENTORY / "profile-mapping.tsv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            rule_id = row["ruleOrExceptionId"]
            if not rule_id.startswith("FR-"):
                continue
            profile = profiles[row["profileId"]]
            evidence = {key: profile[key] for key in proof}
            assignment = assignments.setdefault(row["localSetId"], dict(evidence, ruleId=rule_id, itemIdsByRarity={}))
            assert assignment["ruleId"] == rule_id and all(assignment[key] == evidence[key] for key in proof)
            assignment["itemIdsByRarity"][profile["rarityClass"]] = profile["itemIds"]
    return assignments


def with_inventory_assignments(sets: dict) -> dict:
    """Selftest fixture replacing the inventory's shared profiles with their proposed assignments."""
    assignments = inventory_assignments(sets)
    return dict(sets, localSets=[dict(row, finishRule=assignments[row["localSetId"]])
                                if row["localSetId"] in assignments else row for row in sets["localSets"]],
                finishProfiles=[row for row in sets["finishProfiles"] if row["localSetId"] not in assignments])


def check_assignment_parity(sets: dict) -> None:
    """Compare every set and rarity after assigning the shared rules, with exceptions retained."""
    original = finish_profiles(sets)
    converted = with_inventory_assignments(sets)
    resolved = finish_profiles(converted)
    assert finish_values(original) == finish_values(resolved)
    assert {rarity for _, rarity in original} == RARITY_CLASSES
    kept = {row["profileId"] for row in converted["finishProfiles"]}
    exception = next(row for row in sets["finishProfiles"] if row["profileId"] not in kept)
    overridden = finish_profiles(dict(converted, finishProfiles=[exception]))
    assert overridden[exception["localSetId"], exception["rarityClass"]] is exception


def finish_values(profiles: dict) -> dict:
    return {key: (profile["expects"], profile["excludes"]) for key, profile in profiles.items()}


def selftest() -> int:
    for call, want in CASES:
        assert call() == want, (call(), want)
    model = load()
    check_assignment_parity(model["sets"])
    check_catalogue(model)
    check_numbering(model)
    check_owner_decisions(model)
    check_paths(model)
    print("expect selftest ok")
    return 0


def baseline() -> int:
    """The catalogue run, a data check regen keeps for data-only changes too."""
    model = load()
    check_baseline(model)
    check_rule_scope()
    print(f"expect baseline ok: {len(queries(model))} catalogue queries, {len(KNOWN_DEVIATIONS)} known deviation(s)")
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("set", nargs="?", help="set code, base set code or set name")
    parser.add_argument("number", nargs="?", help="collector number as printed")
    parser.add_argument("rarity", nargs="?", help='rarity as printed, e.g. Common, "Illustration Rare"')
    parser.add_argument("--date", help="release date (YYYY-MM-DD) for a set not in the catalogue")
    parser.add_argument("--locality", help="the queried set's locality (JP, KR, WEST ...) when its code is shared")
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--baseline", action="store_true", help="check the catalogue against the known deviations")
    args = parser.parse_args()
    if args.selftest or args.baseline:
        return selftest() if args.selftest else baseline()
    if not (args.set and args.number and args.rarity):
        parser.error("set, number and rarity are required")
    model = load()
    rows = targets(model, args.set, args.number, args.rarity, args.locality)
    print(table(rows) if rows else uncatalogued(args.rarity, args.date))
    elsewhere = same_artwork(model, args.set, args.number, args.locality)
    if elsewhere:
        print("\n" + artwork_table(elsewhere))
    return 0


if __name__ == "__main__":
    sys.exit(main())

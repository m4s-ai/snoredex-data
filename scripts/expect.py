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
                     "shiny rare", "shiny ultra rare", "character rare", "chr", "character super rare", "csr",
                     "ace spec rare", "ace"), "special")}
FAMILY = {"mirror-holo": "reverse-holo"}
FINISHES = ("non-holo", "holo", "reverse-holo")  # the pattern's other entries are notes, not printings


def rarity_class(rarity: str) -> str:
    """low, rare, holo-rare, special (one holo version), promo, or unknown: a label the pattern does
    not cover (Fixed, N, no printed rarity symbol) gets no expectation."""
    text = rarity.strip().casefold()
    if "promo" in text:
        return "promo"
    return RARITY_CLASS.get(text, "unknown")


def region(locality: str) -> str:
    return {"WEST": "west", "LATAM": "west", "CN": "cn"}.get(locality, "asia")


def era(place: str, date: str | None) -> str | None:
    if not date:
        return None
    if date >= SV_FROM[place]:
        return "sv"
    return "reverse" if place == "west" and date >= REVERSE_FROM else "early"


def expected(locality: str, date: str | None, kind: str) -> list[str]:
    """The pattern's finishes; a special rarity has one holo version and a promo needs its own source."""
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


def load(root: Path = ROOT) -> dict:
    read = lambda name: json.loads((root / "data" / name).read_text(encoding="utf-8"))  # noqa: E731
    sets, printings = read("sets.json"), read("printings.json")["printings"]
    owner = json.loads((root / "verification" / "owner_adjudications.json").read_text(encoding="utf-8"))
    return {"sets": sets, "printings": [row for row in printings if row["active"]],
            "languages": {row["localizationId"]: row["displayName"] for row in sets["localizations"]},
            "sourceLanguages": {row["localizationId"]: row["language"] for row in sets["localizations"]},
            "decisions": {(row["setCode"].casefold(), number_key(row["number"]), row["language"]): row
                          for row in owner["finishDecisions"]}}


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


def held(model: dict, edition_id: str, number: str) -> list[str]:
    return sorted({FAMILY.get(row["finish"], row["finish"]) for row in model["printings"]
                   if row["setEditionId"] == edition_id and number_key(row["collectorNumber"]) == number_key(number)
                   and row["finish"]})


def same_rarity(row: dict, rarity: str) -> bool:
    """The same pattern class; a label outside the pattern matches only itself."""
    other, kind = row["rarity"]["display"] or "", rarity_class(rarity)
    return other.casefold() == rarity.casefold() if kind == "unknown" else rarity_class(other) == kind


def seen(model: dict, edition_id: str, rarity: str) -> list[str]:
    """Finishes the catalogue records in this edition for cards of the same rarity."""
    return sorted({FAMILY.get(row["finish"], row["finish"]) for row in model["printings"]
                   if row["setEditionId"] == edition_id and row["finish"] and same_rarity(row, rarity)})


def to_find(hope: list[str], has: list[str], decision: dict | None) -> list[str]:
    """Expected finishes not yet held; an owner finish decision closes the list and rejects finishes."""
    if not decision:
        return [f for f in hope if f in FINISHES and f not in has]
    left = [f for f in decision["availableFinishes"] if f not in has]
    return left + [f"owner closed the list: {decision['adjudicationId']}"]


def edition_row(model: dict, edition: dict, local_set: dict, how: tuple, number: str, rarity: str) -> dict:
    relation, same = how
    hope = expected(local_set["locality"], edition.get("releaseDate"), rarity_class(rarity))
    has = held(model, edition["setEditionId"], number) if same else []
    decision = model["decisions"].get((local_set["localSetCode"].casefold(), number_key(number),
                                       model["sourceLanguages"][edition["localizationId"]])) if same else None
    return {"set": local_set["localSetCode"], "language": model["languages"][edition["localizationId"]],
            "released": edition.get("releaseDate") or "?", "relation": relation,
            "number": number if same else "look it up", "expects": hope,
            "seen": seen(model, edition["setEditionId"], rarity), "has": has,
            "missing": to_find(hope, has, decision)}


def targets(model: dict, query: str, number: str, rarity: str, locality: str | None = None) -> list[dict]:
    sets = {row["localSetId"]: row for row in model["sets"]["localSets"]}
    rows = []
    for set_id, relation, same in related(model, find_sets(model, query, locality)):
        for edition in (e for e in model["sets"]["setEditions"] if e["localSetId"] == set_id):
            rows.append(edition_row(model, edition, sets[set_id], (relation, same), number, rarity))
    return rows


def table(rows: list[dict]) -> str:
    columns = ("Set", "Language", "Released", "Reached by", "Number", "Pattern expects", "Same rarity here",
               "Catalogue has", "To find")
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    join = lambda values: ", ".join(values) or "–"  # noqa: E731
    lines += [f"| {r['set']} | {r['language']} | {r['released']} | {r['relation']} | {r['number']} | "
              f"{join(r['expects'])} | {join(r['seen'])} | {join(r['has'])} | {join(r['missing'])} |" for r in rows]
    return "\n".join(lines)


def uncatalogued(rarity: str, date: str | None) -> str:
    kind = rarity_class(rarity)
    return ("The set is not in the catalogue: find its language editions first. The pattern expects "
            + "; ".join(f"{place}: {', '.join(expected(locality, date, kind))}"
                        for place, locality in (("Western", "WEST"), ("Japanese and Asian", "JP"),
                                                ("Simplified Chinese", "CN"))) + ".")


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
)


def check_catalogue(model: dict) -> None:
    """Snorlax Doll PAR 175: held in English, renumbered in Japan, reached in Korea through Japan."""
    rows = {(r["set"], r["language"]): r for r in targets(model, "PAR", "175", "Common")}
    english = rows[("PAR", "English")]
    assert english["number"] == "175", english
    assert english["expects"] == ["non-holo", "reverse-holo"], english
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


def selftest() -> int:
    for call, want in CASES:
        assert call() == want, (call(), want)
    model = load()
    check_catalogue(model)
    check_numbering(model)
    check_owner_decisions(model)
    print("expect selftest ok")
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
    args = parser.parse_args()
    if args.selftest:
        return selftest()
    if not (args.set and args.number and args.rarity):
        parser.error("set, number and rarity are required")
    rows = targets(load(), args.set, args.number, args.rarity, args.locality)
    print(table(rows) if rows else uncatalogued(args.rarity, args.date))
    return 0


if __name__ == "__main__":
    sys.exit(main())

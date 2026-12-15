#!/usr/bin/env python3
"""Retain the Snorlax slice of a pinned CardCorpus release for the comparison page.

Explicit network operation; normal builds and page visits use the retained JSON only.
Data: CardCorpus, CC BY 4.0. No images are downloaded.

    python scripts/cardcorpus_snapshot.py    # fetch the pinned release, rewrite site/cardcorpus-snorlax.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
COMMIT = "d0f931bea4b5dd11441e875c1fbc227ccdd12383"
BASE = f"https://raw.githubusercontent.com/cardcorpus/pokemon-card-dataset/{COMMIT}/v1/"
OUTPUT = ROOT / "site/cardcorpus-snorlax.json"


def fetch(path: str) -> tuple[str, dict, str]:
    request = Request(BASE + path, headers={"User-Agent": "Snoredex-comparison (+https://github.com/m4s-ai/snoredex-data)"})
    with urlopen(request, timeout=60) as response:
        raw = response.read()
    return path, json.loads(raw), hashlib.sha256(raw).hexdigest()


def subset(record: dict, fields: str) -> dict:
    return {key: record[key] for key in fields.split() if key in record}


def retained_card(card: dict, card_set: dict) -> dict:
    result = subset(card, "id set name englishName language number rarity")
    result["setInfo"] = subset(card_set, "name englishName code printedCode type")
    result["variants"] = [subset(v, "id name finish edition stamp errorState material serialCode eReaderStrip editionMark printRun role")
                          for v in card["variants"]]
    return result


def selected_cards(lists: list) -> tuple[set, dict]:
    wanted = set()
    for path, part, _ in lists:
        wanted.update((c["set"], c["id"]) for c in part["cards"]
                      if path.startswith("pokemon-cards/")
                      or "snorlax" in c.get("englishName", c.get("name", "")).lower())
    return wanted, {path: sha for path, _, sha in lists}


def main(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(argv)
    _, species, species_sha = fetch("pokemon.json")
    catalogs = next(p for p in species["species"] if p["dex"] == 143)["catalogs"]
    hashes = {"pokemon.json": species_sha}
    with ThreadPoolExecutor(max_workers=8) as pool:
        indexes = [f"pokemon-cards/{c}/143.json" for c in catalogs] + [f"cards/{c}.json" for c in catalogs]
        wanted, index_hashes = selected_cards(list(pool.map(fetch, indexes)))
        hashes.update(index_hashes)
        paths = sorted({f"sets/{s}.json" for s, _ in wanted})
        cards = []
        for path, card_set, sha in pool.map(fetch, paths):
            hashes[path] = sha
            cards.extend(retained_card(c, card_set) for c in card_set["cards"]
                         if (c["set"], c["id"]) in wanted)
    actual = {(c["set"], c["id"]) for c in cards}
    if actual != wanted:
        raise ValueError(f"Incomplete snapshot: {len(wanted - actual)} cards missing")
    result = {"source": {"name": "CardCorpus", "license": "CC BY 4.0", "release": "2026-12-15.2",
                         "commit": COMMIT, "retrievedAt": date.today().isoformat(),
                         "url": "https://github.com/cardcorpus/pokemon-card-dataset", "fileSha256": hashes},
              "catalogs": catalogs, "cards": sorted(cards, key=lambda c: (c["set"], c["id"]))}
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Retained {len(cards)} cards / {sum(len(c['variants']) for c in cards)} variants in {OUTPUT}")


if __name__ == "__main__":
    main()

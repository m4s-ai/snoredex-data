# Happy Set wave 6: one edition per wave, not per pack

Owner ruling, 2026-12-04: the Happy Set products are modelled **per wave** (`CSVH1C`, `CSVH4C`, …
as the store already does), not per pack (`…aC` modification pack, `…pC` reward pack). The pack is a
numbering inside the wave, so wave 6 is `CSVH6C` and the Snorlax ex `002/023` belongs to that
edition.

## Why the store was inconsistent before

`EDITION:CN:S-Chinese:CSVH1C` and `EDITION:CN:S-Chinese:CSVH4C` are wave editions. The two owner
attestations in `data/sets.json` → `setEditionCodes` (2026-11-15) prove the cards carry the wave
code, not a pack code:

- `EDITION:CN:S-Chinese:CSVH1C` prints `csvH1 C`, read on Snorlax `a001/023`.
- `EDITION:CN:S-Chinese:CSVH4C` prints `csvH4 C`, read on Snorlax `a003/023` and `p006/006`.

Wave 6 was the outlier: it carried `LOCALSET:CN:CSVH6aC` / `EDITION:CN:S-Chinese:CSVH6aC` (the
modification pack's catalogue code from CardCorpus). Under the wave rule it becomes
`LOCALSET:CN:CSVH6C` / `EDITION:CN:S-Chinese:CSVH6C`, local set name `Happy Set: Trainer's Pokémon`.

## What changed

- `data/sets.json`: local set, edition and release event renamed to `CSVH6C`; the event now cites the
  wave product's own CardCorpus record instead of the modification pack's.
- `data/printings.json`: `item-f219547f-2e92-45f4-917f-026cfdce3afc` (`002/023`) moves to
  `EDITION:CN:S-Chinese:CSVH6C`; `cardReleaseId` and the source-first claim follow the code.
- `data/images.json`: the artwork group key follows the release id.
- `verification/specimens.json`: SPEC-1276 `setCode` and `citedBy` follow the code.

## Source

The release event keeps citing the **modification pack's** CardCorpus record
(`…/happy-set-trainer-s-pokemon-modification-pack.json`, already retained under
`verification/evidence/cardcorpus-missing-language-printings-20261201/`) and not the wave deck set's:
rule D3 holds an item dated by its edition to that edition's source, and the wave deck set carries no
Snorlax, so it cannot be the printing's source. Both files state `released.date 2026-10-16`, and so do
the wave-6 reward pack — the date does not depend on which of the three is cited.

`code` / `printedCode` in those files (`CSVH6aC`, `CSVH1aC`, `CSVH4pC`, …) are CardCorpus catalogue
codes, **not** what the cards print — the owner's reads above outrank them. This directory therefore
retains documentation only, no excerpt; the cited records are already retained elsewhere.

## Not changed

`site/cardcorpus-snorlax.json` keeps `CSVH6aC`: it is a faithful snapshot of the CardCorpus catalogue
(`scripts/cardcorpus_snapshot.py`) and must not be rewritten to the store's model. Frozen evidence
directories that mention the old code are history and stay as they are.

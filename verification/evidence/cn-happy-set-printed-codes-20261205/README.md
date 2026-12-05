# Happy Set printed codes read off the retained images (2026-12-05)

Owner instruction on 2026-12-05 (#1327): undo the wave-6 re-keying of #1328 and record what the
retained images actually print. This directory holds documentation only; every image it reads is
already retained, with the SHA-256 below.

## What the images print

| Card | Image (SHA-256) | Read |
|---|---|---|
| Simplified Chinese Snorlax ex 002/023 | `verification/evidence/cardcorpus-missing-language-printings-20261201/zh-hans-002.avif` (SPEC-1276, 868x1212, `e8d9406e…e611`) | set-code box **`csvH6a C`**, number **`002/023`**, regulation `H`; legible at native resolution |
| same card | `verification/evidence/tcgcollector-cn-happy-set-20261204/ebay-seller-002-023.webp` (815x977, `64ee73c3…4c90`) | the same `csvH6a C` / `002/023`, smaller |
| Simplified Chinese Snorlax ex 006/006 | `verification/evidence/tcgcollector-cn-happy-set-20261204/ebay-seller-006-006.webp` (1066x1600, `d2e0e9fb…eefe`) | logo **嗨皮组合** in the artwork, upper right, legible; set-code box reads like **`csvH4p C`** next to **`006/006`** |

## What changed in the data

- `CSVH6aC` keeps its pre-#1328 identity: `LOCALSET:CN:CSVH6aC`, `EDITION:CN:S-Chinese:CSVH6aC`,
  `EVENT:CN:CSVH6aC:launch-2026-10-16`, the release id and the source-first claim of
  `item-f219547f-2e92-45f4-917f-026cfdce3afc`, the artwork-group key and SPEC-1276's `setCode` and
  `citedBy`. The local set keeps its source-native name `嗨皮组合 训练家的宝可梦 改造包`.
  The card prints the pack code, so the wave model of #1328 (`CSVH6C`) does not describe it.
- `setEditionCodes` records `csvH6a C` for that edition, cited to SPEC-1276 (`inspected-specimen`);
  the local set gains the matching `baseSetCode` `csvH6a` (check.py PC4).
- The owner-attested Non-Holo finish of 002/023 (#1328) is unchanged.
- The 006/006 reward-pack marking names the legible logo `嗨皮组合` instead of "wording not read".

## Waves 1 and 4: as printed (owner decision, 2026-12-05)

The owner decided that numbers and set codes are recorded as the card prints them; the `a`/`p` number
prefixes are Cardmarket's way of keeping pack variants apart, and a legible seller photograph is
evidence for the printed code.

| Card | Image | Read | Recorded |
|---|---|---|---|
| Snorlax 001/023 | SPEC-0619 (seller photograph, 1066x1600) | `csvH1a C`, regulation `F`, `001/023` | number `001`; `CSVH1C` prints `csvH1a C` (printed base `csvH1a`), replacing the owner attestation `csvH1 C` of 2026-11-15 |
| Snorlax 003/023 | SPEC-0630 (Cardmarket product image, 255x361); SPEC-1334 (CardCorpus rendering, 868x1212, `cardcorpus-zh-hans-003.avif`, see `sources.json`) | SPEC-0630: `003/023`, code box illegible; SPEC-1334: `csvH4a C`, regulation `H`, `003/023`, legible | number `003`; `CSVH4C` prints `csvH4a C` (printed base `csvH4a`), replacing the owner attestation `csvH4 C` of 2026-11-15 |
| Snorlax ex 006/006 | SPEC-1333 (seller photograph, filed from `ebay-seller-006-006.webp`, see `sources.json`) | `csvH4p C`, regulation `H`, `006/006`, at the limit of the resolution | number `006`; the reward pack is its own local set and edition `CSVH4pC` (base `csvH4p`, same wave release event) |

Item ids, physical-printing ids, card-release ids, legacy checklist ids and the Cardmarket legacy
claims (`CSVH1C a001`, `CSVH4C a003`, `CSVH4C p006`) are unchanged.

## Still open

Nothing for these three cards: every number and set code is read from a retained image.

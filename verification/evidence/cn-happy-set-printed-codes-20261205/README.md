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

## Not changed, for the owner

The 006/006 code box is small in the seller photograph. Read as `csvH4p C` + `006/006`, it disagrees
with the owner attestation of 2026-11-15 (`csvH4 C`, recorded with "no retained image is sharp enough
to read it") and with the stored number `p006`. Wave 6 shows the pack code printed in the set-code box
and the number without a pack prefix, so the wave 1 and 4 cards may print `csvH1a C` / `csvH4a C` /
`csvH4p C` with plain numbers as well. That is not established from these images: it needs a sharp
read of the cards' code boxes before `CSVH1C`, `CSVH4C`, `a001`, `a003` or `p006` change.

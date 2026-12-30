<!-- doc: role=licensing scope; stage=reference -->
# Licensing scope

This repository is a mixed work. No single licence covers all of it. This project is
noncommercial and source available. It is not OSI open source.

The owner approved the licence grants on 2026-07-26. The owner approved public repository and
site publication on 2026-07-31. Both decisions are recorded in `publication-decisions.json`.
Deployment remains a manual action through the Pages workflow.

## Original software

The software authored for this project is licensed under PolyForm Noncommercial 1.0.0. This
includes build scripts, verification tools, workflows, and authored configuration.

Full text: `LICENSES/PolyForm-Noncommercial-1.0.0.md`

Canonical source: <https://polyformproject.org/licenses/noncommercial/1.0.0/>

## Original data work and documentation

The original selection, arrangement, verification annotations, documentation, and site copy are
licensed under CC BY-NC-SA 4.0.

Full text: `LICENSES/CC-BY-NC-SA-4.0.md`

Canonical source: <https://creativecommons.org/licenses/by-nc-sa/4.0/>

The required attribution name is `M4S.Collection`.

## Excluded third-party material

The licences above do not grant rights to:

- Pokémon card artwork, card images, names, logos, character designs, or trademarks
- illustrator credits or the underlying illustrations
- quoted provider content
- marketplace, publisher, database, retailer, seller, collector, or archive images
- a physical card photograph unless `M4S.Collection` owns that photograph

The evidence store contains both owner photographs and third-party images. Custody labels such as
`heldBy` do not establish copyright ownership. Every depicted card and its artwork remain excluded
even when the collection owner owns the photograph.

`THIRD_PARTY_NOTICES.md` describes the retained material categories and links the provider
inventory. Raw facts are not claimed as project property.

## Owner decisions

`publication-decisions.json` records these settled decisions:

1. Noncommercial modification and redistribution are permitted under the two licences above.
2. `M4S.Collection` is the licensor and attribution name.
3. Owner attestations and specimen evidence may be published without personal identifiers.
4. The retained third-party image categories may be published for this project. This approval does
   not transfer ownership or extend the repository licences to those images.
5. Public repository visibility and site publication were approved on 2026-07-31.

The publication gate validates the decision record before deployment. Merging code does not deploy
the site.

## Non-affiliation

This is an unofficial fan project. It is not affiliated with or endorsed by Nintendo, Creatures
Inc., GAME FREAK inc., The Pokémon Company, Cardmarket, or any provider named in this repository.

Pokémon and related names are trademarks of Nintendo, Creatures Inc., and GAME FREAK inc.
© Pokémon / Nintendo / Creatures / GAME FREAK.

## No warranty

The dataset records evidence and its strength. It is not a print manifest and is not guaranteed
complete or correct. `pending` means not established. It never means proven absent. Verify material
independently before purchase, grading, insurance, or valuation decisions.

## Contact

Commercial-use enquiries and licensing questions: [@M4S.Collection on
Instagram](https://www.instagram.com/m4s.collection/).

For data corrections, see [reporting a correction](CONTRIBUTING.md#report-a-correction).

## Verifying the licence texts

The following files are pinned to the publisher bytes retrieved on 2026-07-25:

| File | Canonical source | SHA-256 |
|---|---|---|
| `PolyForm-Noncommercial-1.0.0.md` | [PolyForm's versioned publisher repository](https://github.com/polyformproject/polyform-licenses/blob/1.0.0/PolyForm-Noncommercial-1.0.0.md) | `c0ea4a896d2c8c394b29f9427589996db826cd501c512279ff0ed3ef48fabbe5` |
| `CC-BY-NC-SA-4.0.md` | <https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode.txt> | `e66c269d4819aaab34b49ef5220c4ddab6756f21bb5180761a4eb8561f2b7bbd` |

To refresh them, fetch the exact publisher files; never reconstruct legal text from memory:

    curl -fsSL https://raw.githubusercontent.com/polyformproject/polyform-licenses/1.0.0/PolyForm-Noncommercial-1.0.0.md \
      -o LICENSES/PolyForm-Noncommercial-1.0.0.md
    curl -fsSL https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode.txt \
      -o LICENSES/CC-BY-NC-SA-4.0.md

Then update the pinned hashes only after comparing the bytes with the publisher source.

`verification/publication_audit.py` check `L1` verifies both exact SHA-256 values. Presence or file
length alone is not accepted.

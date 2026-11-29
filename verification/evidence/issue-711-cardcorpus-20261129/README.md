# CardCorpus compared with the SnoreDex catalogue (issue #711)

A read-only comparison of every active SnoreDex item with the CardCorpus Pokémon Card Dataset. It
is research context, not evidence for any claim: nothing in `data/` cites it, and a CardCorpus
value without a source at the field confirms or refutes nothing (rules 2 and 3). The findings and
recommendations are in [the issue comment](https://github.com/m4s-ai/snoredex-data/issues/711#issuecomment-7248880596).

**Source.** CardCorpus static API `https://pokemon.cardcorpus.com/v1/`, `index.json` version 2.0.0.
This is release `2026-11-27`, repository commit `28ee9506f4c291c3f219600c0231a0724744f6b3`,
retrieved 2026-11-29. Data © CardCorpus, licensed CC BY 4.0. Images are not retained.
`comparison.json` records the SHA-256 of each file read (`source.fileSha256`): `index.json`, the 16
`sets/<catalog>.json`, the 16 `pokemon-cards/<catalog>/143.json` and the 423 `sets/<set>.json`
that hold a card linked to species 143. Those files are not committed (121 MB).

**SnoreDex side.** `collector_catalogue.json` at `bcb47753`: 934 active items.

## Method

- **Card.** An item matches a CardCorpus card with the same language (CardCorpus `es` is `es-ES`),
  the same collector number without leading zeros, and a set whose `code` or `printedCode` equals
  the item's `localSetCode` or printed set code, compared with punctuation and spaces removed. If
  that finds nothing, a second pass tries the same language, number and printed set size (`match`
  is then `number+total`).
- **Variant.** A matched item has a CardCorpus variant of the same finish family when the families
  agree. CardCorpus `holo`, `cosmos_holo`, `vertical_line_holo` and `crosshatch_holo` count as holo.
  `reverse_holo`, `poke_ball`, `master_ball`, `energy_symbol` and `mirror_holo` count as reverse.
  `non_holo` and `glossy` count as non-holo. The edition must not conflict, and a CardCorpus
  `stamp` must match an item with a `distribution-promo` marking. A variant with no finish matches
  any finish.

## Fields

| Field | Meaning |
|---|---|
| `items[].result` | `variant-match`, `card-match-variant-differs` or `unmatched` |
| `items[].match` | `code` or `number+total`, or `none` |
| `items[].cardcorpusCard` | the matched card: set id, card id, printed number, release date (`releasedInferred` when CardCorpus marks it `inferred`) and its variants; `pictureOwn` says whether the variant has its own image rather than another variant's |
| `cardcorpusWithoutItem` | CardCorpus cards linked to species 143 that no item matched |

## Limits

`unmatched` and `cardcorpusWithoutItem` mostly reflect different notation rather than missing
cards. Promo numbers such as `SM05` are split as `SM` + `05` here. CardCorpus files Prize Packs,
WCD and Battle Academy as sets of their own, and early Japanese sets have no code or number. The
issue comment lists the cases that remain after these. Trainer cards that only depict Snorlax
(Snorlax Doll) are not linked to species 143 in CardCorpus and therefore absent from both lists.

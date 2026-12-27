<!-- doc: role=third-party attribution; stage=reference -->
# Third-party notices

The repository licences cover only original project work. Third-party material remains subject to
the rights and terms of its owner or provider.

## Pokémon material

Pokémon names, characters, artwork, logos, trademarks, and trading card designs belong to their
respective rights holders. This project is unofficial and makes no ownership claim over that
material.

Files under `images/` include retained Cardmarket product images and generated previews,
thumbnails and gallery renditions of catalogue or specimen images. Derivatives retain the original
source's rights and provenance; a Cardmarket source does not establish ownership of the photograph
or depicted work. No repository licence grant applies to this material.

## Platform icons

The Instagram, Facebook and Threads glyphs in `scripts/labels.py` come from
[Simple Icons](https://simpleicons.org) 16.38.1, released under CC0 1.0. The marks themselves are
trademarks of Meta Platforms, Inc. The page shows them unmodified and in one plain colour, only to
link to this project's own posts. That use follows Meta's
[brand resources](https://about.meta.com/brand/resources/) and implies no endorsement.

## Specimen evidence

The specimen files, kept in the photo repository `m4s-ai/snoredex-photos` under
`verification/specimens/`, include several source categories:

- photographs supplied by the collection owner
- photographs or scans from third-party collectors
- seller-listing photographs
- marketplace and catalogue images
- publisher and database images
- retailer and archive images

The `heldBy` field records evidence custody or source category. It is not a copyright ownership
statement. Owner-created photographs remain subject to the exclusion for the card artwork they
depict. Third-party photographs and scans remain the property of their respective rights holders.

Publication approval is recorded in `publication-decisions.json`. That approval permits this
project to publish the retained evidence. It does not transfer ownership and does not include the
material in the repository licences.

## CardCorpus comparison snapshot

The reduced CardCorpus snapshot in `site/cardcorpus-snorlax.json` is adapted from the
[CardCorpus Pokémon Card Dataset](https://github.com/cardcorpus/pokemon-card-dataset),
release 2026-12-15.2, © CardCorpus, under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The snapshot retains selected Snorlax
card and variant fields; its source commit and file hashes are recorded in the file. The comparison
snapshot contains data only. The [CardCorpus licence guide](https://www.cardcorpus.com/docs/download)
identifies card pictures as separate third-party material.

Separately, the [CSV5C 115/129 Master Ball evidence packet](verification/evidence/csv5c-115-master-ball-20261207/README.md)
retains the watermarked image supplied via CardCorpus as SPEC-1339. Its PNG thumbnail is included
in the Pages package as a specimen preview. The gallery excludes this specimen. The dataset licence
covers the adapted data, and the card picture has the separate rights described above.
The project owner will replace the preview when a cleared photograph of this exact printing is available.

## Provider inventory

`providers` in `data/evidence.json` is the provider inventory: stable provider IDs, attribution
wording, coverage limits and evidence use. `data/sources.json` names the provider behind each rarity
and set reference. `METHODOLOGY.md` explains how each source is used.

External evidence is positive only; marketplace metadata and internal derivations are separately
labelled and do not become independent verification. An official Pokémon page or checklist confirms only
the release it names for the corresponding language and region. An omitted card, language, region,
or finish remains unknown. No provider can establish non-release by omission.

Bulbapedia original content is licensed under CC BY-NC-SA 2.5 for the revisions described by its
[copyright statement](https://bulbapedia.bulbagarden.net/wiki/Bulbapedia:Copyrights). Attribution
and ShareAlike apply to quoted or adapted Bulbapedia content.

Cardmarket material is subject to Cardmarket's [general terms and
conditions](https://www.cardmarket.com/en/Pokemon/Policies/GeneralTermsAndConditions/GB). This
repository claims no licence to redistribute Cardmarket material beyond the approved project use.

## Evidence without a public URL

Owner attestations and direct physical inspections are recorded as named evidence classes without
fabricated links or personal identifiers. Their publication is covered by the owner decision in
`publication-decisions.json`.

## Reporting

Rights holders can request removal or attribution correction through the repository issue tracker:
<https://github.com/m4s-ai/snoredex-data/issues>.

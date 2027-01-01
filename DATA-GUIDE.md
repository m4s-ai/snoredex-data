<!-- doc: role=data file guide and usage caveats; stage=public -->
# Using the data

Which file answers which question, and what each field does *not* mean. Start at the
[README](README.md) for what the project is; read [Scope and caveats](#scope-and-caveats--read-before-using)
before building anything on the data.

## Which file to use

| You want | Read |
|---|---|
| A ready-to-use application database | [`snoredex.sqlite`](https://www.snoredex.app/snoredex.sqlite), starting from its `app_*` views ([DATABASE.md](DATABASE.md)) |
| A versioned collector-app contract | [`collector_catalogue.json`](https://www.snoredex.app/collector_catalogue.json) (contract 3.0.0), [schema](collector_catalogue.schema.json), [fixture](collector_catalogue.fixture.json) |
| A personal have/need tracker | [`snoredex-tracker-template.sqlite`](https://www.snoredex.app/snoredex-tracker-template.sqlite) and `scripts/collection.py` |
| The facts themselves | the files in `data/`, below |
| Final owner decisions | [`data/owner_adjudications.json`](data/owner_adjudications.json) |
| Inspected physical specimens | [`data/specimens.json`](data/specimens.json) |
| What the last research round on an open point came to | [`data/wanted_log.json`](data/wanted_log.json), entered after each round |
| The historical candidate universe | [`legacy-cardmarket-baseline.json`](legacy-cardmarket-baseline.json): provenance, not an all-locality manifest |

Specimen records may name `photographedBy` and its supporting `photographedByBasis`.
A `photographSource` is a URL or a description in words, never a local filing path; no JSON value
in `verification/evidence/` is one either.
The photographer is independent of the card holder (`heldBy`, a closed list; `heldByNote` keeps what the
list cannot say, such as a certificate number or an uncertain holder). A missing photographer means unknown.
The collection header counts registered owner-held specimen IDs and distinct documented owner
photos shown on their exact printings. The photo count uses the archive SHA-256 to count each
original once. An owner-photo badge requires documented authorship and a match to the exact
printing. Representative images keep their reference badge.
The Instagram workflow requires an explicitly attributed owner photograph, the archived SHA-256
and a single exact verified printing.

## Scope and caveats — read before using

- **A Cardmarket language is marketplace availability, not a print manifest.** Every legacy
  language claim descends from a marketplace filter that over-claims (`KSS 26` is offered in 17
  languages; far fewer exist). Use `applicationStatus`, never the mere existence of a claim.
- **`pending` and `unresolved` mean not yet established, never absent.** Nothing here claims
  non-existence by silence; a source that omits a printing has a gap.
- **`disputed` is never "does not exist".** A contradicted claim without an owner adjudication is a
  disagreement. Only `not-printed`, which always cites an `adjudicationId`, is a settled absence,
  and it means no regular release.
- **`needs-evidence` is not established.** The evidence reaches the product, set or a sibling but
  not the exact card. Do not show it as confirmed.
- **"Spanish" in a legacy claim means European Spanish.** Latin-American Spanish (`LATAM`,
  `es-419`) is a physically distinct edition from Journey Together (2025) onward. Cardmarket does
  not carry it, so the LATAM printings here are a positive slice, not a complete list.
- **`cardKey` groups the same card text, not the same artwork.** A reprint with new art shares the
  key. Never read it as art identity: that is the item's `artworkGroupId`.
- **The illustrator belongs to the artwork.** It is the same in every language, so it is recorded once,
  on the artwork, not on the printing.
- **A V-token is not a finish, and is set-specific.** Always read `variantName`.
- **The catalogue is not all-locality complete.** It grew from a frozen Cardmarket candidate
  universe plus separately evidenced admissions; source and locality gaps stay explicit.
- **Code cards are excluded** from the catalogue; their legacy claims are `out-of-scope`.

### Official-source boundaries

These are the source gaps that remain after the source pilot of
[#444](https://github.com/m4s-ai/snoredex-data/issues/444), which is closed; the table is their
current record. They qualify coverage, not the positive card records already retained.

| Source | What remains unknown |
|---|---|
| Japan | The name search omits known variants; its results are not a complete print manifest or a rule excluding a rarity class. |
| Mainland China | The announced WeChat directory has not supplied inspected native card responses. Its existence alone confirms no card. |
| Korea | Current name-search results do not establish historical coverage; earlier positive identities remain valid independently. |
| Singapore English | Collector numbers may be readable in the official card image despite missing text fields. A regional listing and English render do not establish a separately manufactured SEA edition or its physical finish. |
| LATAM xJTG | The exact localized stamped versions still need positive evidence; European Spanish cannot fill that gap. |

## The status vocabularies

| Field | Values and what an application may conclude |
|---|---|
| `applicationStatus` (language claims) | `exists` the printing is established; `needs-evidence` a confirmation that does not reach the exact card; `not-printed` settled absence by owner adjudication; `disputed` a source disagrees, unsettled; `unresolved` not yet researched; `out-of-scope` a code card |
| `repositoryVerdict` (language claims) | the raw verdict: `confirmed`, `contradicted`, `needs-manual-review`, `pending`, `out-of-scope`. Show `applicationStatus`, not this |
| `finishVerificationStatus` (items) | `confirmed` or `observed` established; `owner-attested` on the owner's word; `marketplace-claimed` a marketplace positive only; `pending` nothing yet |
| `completenessStatus` (finish units; derived for catalogue items) | `owner-adjudicated` the owner closed the finish list; `positive-evidence-only` finishes found, every unlisted alternative still unknown; `pending` no positive evidence; `not-applicable` every product-language claim is contradicted |
| `itemKind` / `progressClass` | `verified-printing` / `current-known` a printing to collect; `finish-candidate` / `research` a marketplace finish claim awaiting evidence |
| `markings[].role` | `print-identity`, `reverse-holo-treatment` (part of the reverse design), `distribution-promo` (does not imply a reverse holo) |

## The catalogue contract

`collector_catalogue.json` was made for an external collector app that is paused, so its format may change
without regard to it ([project scope](AGENTS.md#project-scope)). The
[JSON schema](collector_catalogue.schema.json) declares its fields. Beyond the fields of `data/` it derives
dates, set codes, availability, `finishFamily` and source links. Three things are easy to misread:

- `cardmarketSetCodes` on a local set is bookkeeping, never evidence.
- A localization missing from `knownLocalizationIds`, or an edition with `availability`
  `unresolved-placeholder`, is unknown, never absent.
- Items with `active: false` stay for traceability and are left out of the table, the gallery and the kind and
  progress counts.

An `itemId` is stored verbatim and never recomputed. An item can still be removed or re-keyed between two
versions; a consumer sees an id that is gone and one that is new.

## The files in `data/`

Every file is UTF-8 JSON with one record per line; the model files are sorted by id. Each file's
fields, types and closed value lists are declared once, as JSON Schema in `data/schemas/`. Every file
starts with `$schema`, which names that schema, so an editor can check the file while you type, and
`schemaVersion`, which changes with the shape of the file. The closed lists stand in
[`vocabularies.schema.json`](data/schemas/vocabularies.schema.json); a new value is added there in
the change that first uses it. A missing value is `null` or its field is absent, never an empty
string or a dash. A date of checking or recording is a day and is called `checkedAt` or `recordedAt`; the day a record was added is `addedAt`.
A language is named by its BCP 47 `languageCode` or through a set edition; its name is the
`displayName` in `languages`, which `localizations` repeats unchanged (rule LN1). A SHA-256 carries the prefix `sha256:`.

`scripts/check.py` validates format, schema, references and the domain rules; the catalogue, pages
and database are built from these files and add only derived fields.

### data/printings.json

`printings`: one record per catalogue item. What the names do not say:

- `legacyChecklistIds` are old tracker keys, `sourcePrintingId` and `finishUnitId` the item's finish-store printing.
- `artworkGroupId` is the illustration, compared by image, never inferred from name, attacks or work.
- `sourceClaimRefs` are the claims behind it: `CLAIM:legacy:` names a language claim, `CLAIM:specimen:` a
  specimen and `CLAIM:reviewed-positive-evidence:` a source (rule SR4). `CLAIM:source-first:` is the identity
  key of a printing from outside the legacy baseline.
- `collectorNumber` and its denominator stand as printed.
- `completenessEvidence` is the owner decision that closed the finish list.

`releaseDate`, `releaseDatePrecision` and `releaseApproximate` appear only where the
item's date differs from its set edition's (rule D4); a copy of the edition's day would claim a
precision or exactness the edition does not have. A run card is never dated before its own set edition
(rule D2): an earlier date is another locality's start carried over; promos, distributions and
distribution rarities are exempt. A date known only to its month is stored on the 1st with
`releaseDatePrecision: month` and shown as that day (rule D1, owner decision #581); a year date stays
the bare year. A promo whose source names a month as the time it was handed out (a league month, a purchase
campaign) was available from the 1st, and no finer date exists: it takes `releaseDatePrecision: period`, a
complete date that opens no point on the wanted list (owner decision, 2026-12-28). Keep `month` where one day
existed and the source leaves it out: a set, a tin or blister, a single event. Where a dated source shows a promo
already out but names no first day, and the owner accepts that day, it takes `releaseDatePrecision: by-day`, shown
as "by 13 Oct 2016": its first day at the latest, also complete (owner decision, 2026-12-28). Rule D5 holds both to
an item with its own `dateSource` and never to an estimate. The table's `dateStatus` says how far to trust the day:
`exact` is a source-stated day, `by-day` a promo's first day at the latest, `period` a promo's distribution month from its 1st, `month` and `year` carry
a placeholder day or none, `approximate` is a flagged estimate,
`unknown` has no date. `meta` carries the data cutoff (`dataAsOf`), bumped by hand with a data
change. The pages state no build time: the published
site reads its publication time and commit from `collector_deployment.json`, and a local preview
says it has none.

#### The day a printing was added

`addedAt` is the day the record became a documented printing here (`active` and `verified-printing`), never
the card's release. Set it to today when you add a printing, confirm a `finish-candidate` or bring a retired
printing back. A re-keyed printing keeps its `addedAt`, so it is not shown as new. The printings documented before 30 Dec 2026
have no day and never get an estimated one: `data/undated_printings.json` lists them. That list is closed;
change an entry only when its printing is re-keyed, and drop it when the printing is removed. Rule AD1
requires one or the other and holds the day between `trackedSince` and `dataAsOf`. The page `new/` and `feed.xml` read
`addedAt` here and `recordedAt` in the specimen register; the catalogue and the database do not carry it.

### data/sets.json

Sets, their editions and dates, printed codes, markers, set relations and finish rules. The fields are declared in
[`sets.schema.json`](data/schemas/sets.schema.json), and `scripts/check.py` explains each rule it enforces.
These points need judgement:

- **Localizations** are languages with a locality: `WEST/es-ES` and `LATAM/es-419` are distinct.
- **Set code:** `localSetCode` is a legacy mix and stays as it is. Use `baseSetCode` of the set
  (`ma3`, without marker or regulation mark; for a Prize Pack the owner's set identity, `PPS8 JTG`) and
  `printedSetCode` of the edition in `setEditionCodes`. Without a value, none is established.
- **Reading a printed code** (`ma3 T`, `JTG DE`, `XY10`): record it exactly as printed, without the regulation
  mark. The font prints a lowercase letter as a small capital, so read the case from its height against the
  digits, never from its shape, and only on a sharp image. A locality marker is told by its glyph style, not by
  spacing (the F in `sv2a F`, the C in `cs1D C`). A box that shows only PROMO takes the code from the
  collector number (`S-P` from `030/S-P`, `SWSH` from `SWSH032`). Where a card prints no code at all, only the
  owner may assign the recognized one (`WP`, `DP`), as an `owner-attestation`.
- **Locality markers** are the letters after the set code (`F` Traditional Chinese, `C` Simplified Chinese, `I`
  Indonesian, `T` Thai, `LA` Latin American Spanish, the language code in the West). One enters only with a
  specimen that shows it; a localization without a record may still print one.
- **Release dates** stand only in `releaseEvents`, one per language and locality, and an official source outranks a
  wiki. Never derive a date from the cards of a set. Where no local date is found, the international date may stand
  in with `releaseApproximate: true` and an `evidence` text that says so, until a local date replaces it. A promo
  series has no launch and no event; a promo item carries its own date. A box purchase promo takes the date of the
  release it ships with; a campaign with a third-party maker or an event is dated by its own source.
- **Ids** spell their record (rule ID1): `LOCALSET:<locality>:<set code>`, `EDITION:<locality>:<language tag>:<set code>`
  and `EVENT:…`. Correcting a set code renames them in the same change.
- **Cardmarket's `x` sets** (`xm2a` beside `m2a`) are no sets: their cards belong to the base set's editions. They are
  recorded only in `cardmarketVariantSets`.
- **Set relations** are decided by the owner case by case (`decidedBy`). For a directed type, `from` is the derived set
  and `to` its source. Promo series of the same name in different localities get no relation. A family of the same
  list is a star around its Japanese set, or without one around the smallest id; another numbering of the same cards stays `identical-list` with a `note`.
  A similar code, a shared Cardmarket set or a run match is only a candidate. A relation's number is never reused, and
  a new type is a new record, because the rules read its properties, never its name.
- **Finish rules:** `finishRules` holds the approved definitions, `localSets[].finishRule` assigns one to a set with the
  evidence for that set, and `finishProfiles` holds set-specific exceptions, which win for their own class. Rules for a
  whole rarity class (`rarityFinishRules`) and between languages (`languageFinishRules`) live in
  `data/owner_adjudications.json`; the [methodology](METHODOLOGY.md#finishes-foil-patterns-and-stamps) says what they
  cover.

### data/images.json

`assets` (retained images with path, hash, scope and alt text, keyed by
`asset-` plus the UUIDv5 of `https://github.com/m4s-ai/snoredex-data/asset/v1/<path>` in the URL
namespace; a specimen original, kept in the photo repository `m4s-ai/snoredex-photos` under its
`path`, records the `preview` derivative the table shows), `galleryImages` (the prepared gallery
image of an item: recipe, scope, source and the responsive sizes, content-addressed WebP at 240,
480 and a full size above 480 and up to 1200 px; a representative image may carry a `stamp`, the text the
page writes onto it for what it does not show, such as `"Reverse Holo"` on the regular card's
render; `images/thumbs/` holds the table's 120 px copy of each picture it shows, named after the smallest
size or the preview and made by `python verification/table_thumbs.py`), `artworks` (each illustration once, with its `artist` and `cameo`: Snorlax appears on a card that does not name it, such as a plush, a picture or a
cookie; rule A1: every active printing names one, the same for all printings of one edition, number and
work; rule A2: every artwork is shown by a printing) and `placeholders` (open gallery research hypotheses beside the
printing they vary).

### data/evidence.json

`providers` (every source with display name, category, `authorityTier`,
coverage, usage, attribution, notes and hosts) and `printingEvidence` (per item: its `sourceLinks`, and for
a verified printing the `languageEvidence` provider, `corroborated` and `checkable`, plus the
`dateSource` of its release date, its provider named by `providerId`). An item dated by its set edition cites that edition's release
event URL there (rule D3), so correcting an edition date means correcting its items' `dateSource`.

### data/claims.json

the evidence layer behind the legacy universe. `legacyProducts` (one
Cardmarket product: its `cardmarketSetCode`, number, variant token and name, rarity, artist and its source, image,
product URL, `isCodeCard`, axes), `languageClaims` (one claim per product and language: verdict,
application status, adjudication, provider, corroboration, source URL and reference, source type,
evidence text, granularity, inference, check date, editions), `releaseRows` (legacy release dates
and their sources), `finishUnits` (one card number in one language: applicability, availability,
completeness, mapping and pattern statuses, per-finish status, and the products it names; the
available finishes follow from the per-finish status, and the set from its products or printings) and `sourcePrintings` (every finish-store
printing, keyed by `sourcePrintingId`, with its sources verbatim; the facts an
item already carries are not repeated; `samePrintingAs` names the record of the same card under another
legacy product).

### data/sources.json

`sources`: one record per reference in `rarity.claimRefs`, `localSets.sourceRefs` and
`CLAIM:reviewed-positive-evidence:…` (rules SR1 to SR3). `sourceId` is the opaque key those fields
name. `kind` says what it supports (`rarity`, `local-set` or `finish`), `providerIds` who states it,
and `urls`, `evidencePath` and `specimenIds` where to check it. `statedValue` keeps the source's own
wording, `checkedAt` the day it was read, and `note` any reasoning. Some records were rebuilt from the
source links of the printing that cites them; their `note` says so and their `checkedAt` is null,
because the original reading is no longer held. A new rarity or local set needs its source record in
the same change; a source nothing cites is removed.

### data/social.json

`shares`: one row per printing shared on social media, keyed by `itemId`, with the
owner photograph its posts show (`specimenId`). `shortAlias` is the printing's verified YOURLS
keyword: recorded only from a verified result, kept on the same item, never reused for another. A row
has none between the intake of its first photograph and that result.
`postCorners` holds the approved cover's card corners (four `[x, y]` pairs, clockwise from top left
in the upright photo), so every machine builds the same draft. `carousel` lists further own photos
of the same printing in post order, one to nineteen, each with its `specimenId`, an `altText` and,
when approved, its `postCorners`. `toneTarget` is the black point, white point and saturation
(each 0 to 1) that intake toned the gallery face towards, so the cover keeps that tone after the
render it came from is replaced. `instagramPosts`, `facebookPosts` and `threadsPosts` hold the
permalinks of published posts, each at most once. `scripts/card_pages.py` validates the file; the
card pages and the photo inbox read it.

## Editing invariants

### Identity and reconciliation

Keep the stored `itemId` and `legacyChecklistIds` stable.
Code treats every id as an opaque key: read a set code, locality or language from its own field, never from a part of
an id. One printed rarity keeps one `rarity.normalizedId` (RA1).
The ids `sr`, `hr`, `ur` and `n` stand for the printed mark alone and equate it with no named rarity.
A new printing receives a fresh ID and [`addedAt`](#the-day-a-printing-was-added). If evidence requires removing or re-keying a record, describe
the change in the commit. Compare all compatible candidates before refining an unknown field.
Refine it only when one value remains. Reordering candidates must preserve identity, provenance
and the catalogue. Apply established set rules to all items of the set, regardless of origin.

### Language, finish and markings

A legacy language unit refers to one product and language. A finish unit groups a card
number in one set and language across V-tokens. Every printing belongs to a finish unit, a
source-first printing included (owner decision, 2026-12-16). A new printing joins the unit of its
card release, or opens a new one. A unit without a Cardmarket product has no `products` and the
mapping and pattern statuses `not-applicable`. Its finish statuses are those its printings carry,
and every other finish is `pending`. Read the [status fields](#the-status-vocabularies) and
[finish rules](METHODOLOGY.md#finishes-foil-patterns-and-stamps) before editing either.

- Assign an approved rule to the exact local set. Cite verified set cards of the matching rarity
  class for each expectation. Cite a set-wide owner decision for each edition language, or a
  tier 1-2 source with a retained statement of the set rule, for each exclusion. Keep one assignment
  per local set and record a profile only for a set-specific exception. Get owner approval for
  a new rule ID, name and definition before editing the catalogue of rules.
- Read a V-token alongside its own `variantName`. In xsv2a, V1/V2 mean Poké Ball/Master Ball.
  In xm2a they mean Colorless Energy star/Poké Ball. In PPS8 they mean Non-Holo/Holo.
  The xJTG variants distinguish stamps.
- A marking's `text` quotes what is printed (`GameStop`, `丸美屋`); its `kind` says what the mark is, and
  where it sits belongs in the specimen record (rule MK1). Only a mark without words, an
  `observed-marking`, gets a short description. `product-logo` is the name of a product or brand.
- Preserve the technical `finish` and individual printing IDs when grouping mirror-holo and
  reverse-holo under the displayed `finishFamily` of Reverse Holo.
- Determine run membership from the denominator for the printed set and locality. A distribution
  reprint may reuse the run number. Promo, Prize Pack Series, Oversized, World Championship Deck
  and Online Code Card rarities need separate treatment. Bulbapedia's Japanese
  `{{Setlist/entry}}` and English `{{Setlist/nmentry}}` can occur in the same article.
- Inspect the edition-mark position for that era. On a complete legible face, a visibly empty
  position distinguishes Unlimited in a set printed in both editions. On DF 1–12, the set logo
  distinguishes the reverse finish. A retailer or Staff stamp identifies distribution.
  See [source techniques](METHODOLOGY.md#source-techniques).
- A language verdict, finish, artwork identity and artist credit each need their own supporting
  observation. The `cardKey` groups card text. Compare the images before carrying an artist credit
  between printings. The illustrator stands once, on the artwork.

### Specimen records

Cite `specimen:SPEC-nnnn` in the relevant field. Register the source, photograph path and SHA-256
in [the specimen register](data/specimens.json). Keep the original with GPS removed
losslessly in the [photo archive](https://github.com/m4s-ai/snoredex-photos) before landing the
record. Retain WebP originals. The original issue or listing URL records provenance. Preserve
each registered photograph’s name and bytes. `setEditionId` names the set and
language the card shows, `collectorNumber` and `collectorNumberDenominator` its number as the catalogue
writes it; a specimen without a matching edition holds null and says so in `observed` (SP1, SP3). `citedBy` names printings, claims or
set editions that exist (SP2). Check the archive with `python scripts/check.py --photos DIR`. The [intake procedure](.agents/skills/snoredex-specimen-intake/SKILL.md) covers
derivatives and distinguishes photographic authorship from custody.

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

`collector_catalogue.json` was made for an external collector app that keys personal state by
`itemId`. That app is paused, so the format may change without regard to it
([project scope](AGENTS.md#project-scope)). The catalogue's collections are `localizations`,
`localSets`, `setEditions`, `works`, `artworks`, `setRelationTypes`, `setRelations`, `items` and
`assets`, plus `meta` and `counts`; the JSON schema is
[`collector_catalogue.schema.json`](collector_catalogue.schema.json). `meta.catalogueFingerprint`
hashes the whole document, and `meta.assetAttribution` holds for every asset.

Beyond the fields of `data/`, the catalogue derives:

- on `localSets` the Cardmarket bookkeeping `cardmarketSetCodes` (through the legacy claims its
  printings cite, an x code included; never evidence), the `availabilityGroupId` of the sets joined by
  availability-merging relations and their `knownLocalizationIds` (a missing localization is unknown,
  never absent);
- on `setEditions` the `printedSetCode` and `localityMarker`, `availability` (`established`,
  `unresolved-placeholder`, or `not-printed` only beside an owner adjudication) and the
  `releaseSource` of its release event;
- on `items` the set, language and release date resolved from the edition, `finishFamily`, `imageScope`,
  `sourceLinks` and the sort keys. The illustrator and `cameo` stand on the item's artwork.

Contract 3.0.0 names the language of a localization by `languageCode` alone; `language` and
`languageTag` are gone. Contract 2.0.0 dropped what was empty, repeated or left over from the predecessor: `evidenceLinks`
(the same list as `sourceLinks`), `correctionLink`, `cardReleaseId`, `physicalPrintingId`,
`finishGroupId`, `languageId`, `identityState`, the two Cardmarket variant fields of a set, the set
code and name repeated on an edition, the attribution repeated on each asset, `previousFingerprint`
and `qualitySummary`, whose `counts` now stand on their own. `artworkGroup` became `artworkGroupId`,
`artworks` gained `artist`, and set, edition and event ids got one spelling (rule ID1).

An `itemId` is stored verbatim and never recomputed. No migration routes are published, so between
two catalogue versions an item can be removed or re-keyed, and a consumer sees that as an id that is
gone and one that is new. Items with `active: false` stay in the catalogue for traceability, but are
excluded from the table and gallery. In `counts`, `items` counts all retained records, `activeItems`
and `inactiveItems` split that total, and the kind and progress totals count active items only.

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

`printings`: one record per catalogue item.
`itemId` (stable), `addedAt` (see [the recorded day](#the-day-a-printing-was-added)), `legacyChecklistIds` (old tracker keys, unique), `active`, `itemKind`,
`progressClass`, `workId` and `workMappingState`, `artworkGroupId` (the illustration it shows; compared by
image, never inferred from name, attacks or work), `setEditionId` (the set edition the item belongs
to), `sourcePrintingId` and `finishUnitId` (its finish-store printing), `sourceClaimRefs` (the claims behind it: `CLAIM:legacy:` names a
language claim, `CLAIM:specimen:` a specimen and `CLAIM:reviewed-positive-evidence:` a source, rule SR4;
`CLAIM:source-first:` is the identity key of a printing from outside the legacy baseline), `cardName` and `localCardName`, `collectorNumber` and
`collectorNumberDenominator` (as printed), `edition` and `editionAssignmentStatus`,
`finishVerificationStatus`, `finish`, `foilPattern`, `markings` (`kind`, `role`,
`text`), `distribution`, `cardSize`, `errorClass`, `rarity` (display text, normalized id, evidence
status, claim refs), `completenessEvidence` (the owner decision that closed its finish list; the
catalogue derives `completenessStatus` from it), and `imageAssetId`. `releaseDate`, `releaseDatePrecision` and `releaseApproximate` appear only where the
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

`localizations` (locality-qualified languages: `WEST/es-ES` and
`LATAM/es-419` are distinct; their `displayOrder` is the language order of the table and
gallery), `languages` (every language a claim, finish unit or localization names), `localSets` (a set or
product of one locality, with its source references; never one resting on a claim the owner
adjudicated `not-printed`, rule LS1), `setEditions` (a local set released in one
localization, with its release date where known) and `works` (card text, by `cardKey`).

`productKind: "promo-series"` identifies a numbering series for individually distributed promos.
Its editions have no shared launch date, so the research list asks for dates on undated printings.

`localSetCode` is a legacy value that mixes Cardmarket bookkeeping, the locality marker and the
printed code; it stays as it is. The set code is recorded on three levels instead: `baseSetCode` on a
local set (language-independent, without marker or regulation mark: `ma3`, `s2`; for a Prize Pack the
owner's set identity, `PPS8 JTG`), and per edition the `localityMarker` and the `printedSetCode` in
`setEditionCodes`. A set without `baseSetCode` has none established.

Six further collections describe sets rather than cards. The database carries each as a table
(2.2.0). The catalogue (1.1.0) carries `setRelationTypes` and `setRelations` as they are and derives
set fields from two others (`setEditionCodes`, `releaseEvents`, see the catalogue contract above);
`cardmarketVariantSets` and `localityMarkers` stay out of it. Finish-rule definitions, assignments and
exception profiles are source data used by `scripts/expect.py` and the wanted list.

- `setEditionCodes` — the set code an edition prints, at most one record per `setEditionId`:
  `printedSetCode` exactly as printed, without the regulation mark (`ma3 T`, `JTG DE`, `s2`, `XY10`
  from a set-mark badge); `printedBaseCode` only where the printed base differs from the set's
  `baseSetCode` (`JTG` on `PPS8 JTG`); `localityMarker` (null: the card shows the code without a
  marker); and the proof: `providerId`, `sourceRef` (`specimen:SPEC-nnnn` or null), `sourceUrl`,
  `evidence` (required, at least 20 characters, without a specimen; null with one, whose
  observation is the evidence), `corroborated` and `checkedAt`.

  Reading the code: the code font prints a lowercase letter as a small capital, so read the case
  from the letter's height against the digits (a letter at x-height is lowercase, one at digit
  height uppercase), never from its shape, and only where the image is sharp enough to compare
  them. A locality marker is told by its own glyph style, not by spacing (the F in `sv2a F`, the C
  in `cs1D C`). A promo whose code box shows only PROMO takes its code from the collector number
  (`S-P` from `030/S-P`, `SWSH` from `SWSH032`, `XY` from `XY179`; owner ruling 2026-11-15). Where a
  card prints no code at all (the Wizards promo number `49`, Diamond & Pearl's set symbol), only
  the collection owner may assign the recognized code (`WP`, `DP`), recorded as an
  `owner-attestation`; without that ruling the edition has no record.

  PC1 holds the proof at tier 1-2, resting on a specimen, a URL or the owner; PC2 holds the marker
  to the one registered for the edition's localization; PC3 holds a cited specimen to the edition's
  language and to showing the code verbatim (it does not apply to an owner attestation); PC4 holds
  the printed code to the base (printed or the set's) plus a space and the marker; PC5 keeps
  markers and regulation marks out of a base code; PC6 lets a set carry a `baseSetCode` only where
  an edition of it has a printed code.

- `releaseEvents` — the dated release of a set edition and its source. A `setEditions` record with
  a date names its `releaseEventId`; the date, `releaseDatePrecision` and `releaseApproximate` stand
  only in the event, and the build carries them to the edition. An edition without an event has no date established, and a
  date is never derived from the cards of a set. Each event records `providerId`, `sourceUrl`,
  `sourceRef` (a retained file under `verification/evidence/` or null), `evidence` (the page and
  field or the quoted wording) and `checkedAt` (the retrieval date, null where none was recorded).
  RE1 holds the source checkable or strong, as E3 does for claims: without a URL the provider is
  tier 1 or 2. RE3 keeps no event without an edition. The date is the release in that edition's
  language and locality. Where none is found, the international date may stand in as a placeholder
  with `releaseApproximate: true` and an `evidence` text that says so (owner rule 2026-11-16), until a
  local date replaces it; in the West each language has its own
  event, and an official source outranks a wiki. A date known only to its month is stored on the 1st (D1). Promo series have no single
  launch and no event; a promo item carries its own date. A box purchase promo (in the box or given
  with its purchase) ships with the release it belongs to and takes that edition's date, unlike a
  campaign with a third-party maker or an event, which is dated by its own source (owner decision
  2026-12-07). An event's id is its edition's id with `EVENT:` in front, or that of one of the
  editions it dates.

  Set, edition and event ids spell their record (rule ID1): `LOCALSET:<locality>:<set code>`,
  `EDITION:<locality>:<language tag>:<set code>` and `EVENT:…`, with every other character of the code
  than letters, digits, `.` and `-` written as `-`. Correcting a set code renames them in the same change.

- `cardmarketVariantSets` — Cardmarket bookkeeping. Cardmarket files alternative versions of a card
  under an `x`-prefixed copy of the set (`xm2a` beside `m2a`). That copy is not a set: its cards
  belong to the base set's editions, and it never becomes a local set, an edition or a release event
  (owner ruling 2026-11-16). Each record names the `variantOfLocalSetId`, the `cardmarketSetCode` and
  the `variantPrefix`; the Cardmarket code stays on the legacy products. Rule V1 holds the code equal
  to the prefix plus the base code; V2 keeps any local set from carrying it.
- `localityMarkers` — the marker a localization prints after the set code (`F` Traditional Chinese,
  `C` Simplified Chinese, `I` Indonesian, `T` Thai, `LA` Latin American Spanish, `EN`, `DE`, `FR`,
  `IT`, `ES`, `PT` in the West), one per localization. A marker enters only with its proof:
  `sourceRef` cites a specimen of that language whose observation shows the marker (rule LM1). A localization without a record has
  no marker established, which does not mean it prints none.
- `setRelationTypes` — the registry of relation types: `symmetric` (no direction; the pair is stored
  in id order), `mergesAvailability` (the two sets count as one for language availability),
  `requiresCoverage` (the relation must state `coverage`), `status` (`active` or `retired`, which
  stays valid for existing relations) and `addedAt`. A new type is a new record, not a code change;
  the rules read these properties, never a type's name, and a type is never removed while a
  relation uses it.
- `setRelations` — relations between local sets, mostly across localities, each decided by the owner
  case by case (`decidedBy`). `relationId` is `SETREL-` plus four digits, assigned by hand, never
  renumbered or reused. A relation names `fromLocalSetId`, `toLocalSetId` and its `relationType`
  (for a directed type `from` is the derived set, a catch-up or combined set, and `to` its source),
  `coverage` (`full`, `partial` or null), `cardRange` and `note` for a partial one, `differences`
  (`finish`, `card-list`, `features`) and its evidence: `basis` (`source-stated` with a tier 1-3
  `providerId` and a `sourceUrl`, or `owner-attested` with `owner-attestation`; a `sourceUrl` is
  always a URL or null), `sourceRef` (a
  retained file under `verification/evidence/` or null), `evidence` (what the source says about both
  lists) and `checkedAt`. Rules R1 to R4 hold the shape: two different sets once per type, a source
  that is never tier 5, at most one availability-merging partner per locality, and coverage where
  the type requires it. Promo series of the same name in different localities get no relation. A
  family of the same list across localities is a star around its Japanese set (without one, around
  the smallest id); a different numbering of the same cards stays `identical-list` with a `note`. A
  similar code, a shared Cardmarket set or a run match is only a candidate, never a relation.
- `finishRules` — the shared rules in `data/sets.json`.
  Each rule has a `ruleId`, `name`, `byRarity` and `basis` with a `sourceRef` to the approved inventory.
  `byRarity` holds the `expects` and `excludes` arrays for each covered rarity class. An omitted class
  has no clause. The rule's `basis` records approval of the definition. Applied exclusions still need
  evidence for the particular local set.
- `localSets[].finishRule` — the optional assignment for a local set. It names a `ruleId`, the evidence
  `basis` and its set-wide `adjudicationId` or retained `sourceRef` with `providerId`, `sourceUrl` and
  `evidence`. An assignment that only adds expectations uses a null exclusion basis and null exclusion
  evidence fields. `itemIdsByRarity` holds the supporting catalogue item IDs for each rarity class.
  Expectations and the wanted list share the assignment lookup. A set-specific profile takes precedence
  for its own class. FP1 and FP2 check each assigned clause using the local set's evidence. FR1 requires
  a defined rule and FR2 permits one assignment per set and locality. FR3 reports unused rules as a note.
  The collector catalogue and SQLite contracts keep their current versions.
- `finishProfiles` — set-specific exceptions with `profileId` (`FINPROF-` plus four digits),
  `localSetId`, `rarityClass`, `expects`, `excludes`, `itemIds`, the same exclusion evidence fields
  as the assignment, and `note`. Both formats use the classes `low`, `rare`, `holo-rare`, `special`,
  `promo` and `unknown` from `expect.py`.
- A rule for a whole rarity class lives in `data/owner_adjudications.json`
  `rarityFinishRules`, not in a profile: `rarityClass`, `availableFinishes`, `rejectedFinishes` and the
  owner's ruling, optionally narrowed by `regions` (`west`, `asia`, `cn`), `before` (covers only cards
  released earlier), `from` (covers only cards released on that day or later; under either bound an undated
  card stays outside) and `exceptSets` (local set codes). `expect.py`
  `rule_holds` applies the scope. The wanted list opens no rejected finish for a finish unit whose printings
  are all set cards the rule covers, and rule O1 stops the build on such a printing that shows one. The
  `special` class is holo only; Western Commons and Uncommons, and Western Rares before Scarlet & Violet,
  are never standard holo (owner decisions, 2026-12-17), nor are Asian Commons and Uncommons outside the
  excepted special and Set A products (owner decision, 2026-12-18).
- `languageFinishRules` in the same file carry a confirmed finish between the languages of one local set
  (owner decision, 2026-12-27): `regions` (only `west`), `from` (the set's first release) and optional
  `exceptSets`. The wanted list then drops the "Finish rests on owner attestation" point of a set card whose
  number and make are confirmed in another language. The printing keeps `owner-attested`. Its
  [limits](METHODOLOGY.md#finishes-foil-patterns-and-stamps) stand in the methodology.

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
  between printings. The same artwork has the same illustrator in every language, spelled one way (AR1).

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

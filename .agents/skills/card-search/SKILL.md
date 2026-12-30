---
name: card-search
description: Search online for evidence of specific Snoredex cards supplied in the prompt or an issue, inspect exact-card sources and images, and route accepted findings into retained evidence and scoped commits. Excludes set discovery, whole-setlist evaluation and foundational market research.
---

<!-- doc: role=targeted card-search workflow skill; stage=task -->

# Card search

Find checkable evidence for the requested cards and missing fields. Derive targets from the
current request; there is no standing card list, issue number or backlog in this skill. Commands
run from the repository root.

## Card-search scope

Read [AGENTS.md](../../../AGENTS.md), and before accepting evidence the evidence ladder and source
techniques in [METHODOLOGY.md](../../../METHODOLOGY.md) (its finish section too for finishes or
markings).

- For an issue, read its current body, comments and linked PRs, and reconcile open rows with
  `data/` and retained evidence; historical remaining-work lists may be stale.
- For a set-and-number request, resolve language and locality, local set code, the full collector
  number with its denominator, and the requested fields. Preserve leading zeroes and source-native
  suffixes. Ask only about distinctions that affect identification; continue independent targets.
- Map existing item, release, claim and SPEC ids. Separate identity gaps from missing finish, date,
  rarity, image or provenance. An unadmitted target is searchable without inventing an id.
- For a new card, run `python scripts/expect.py SET NUMBER RARITY` (with `--date` for a set not yet
  catalogued) and take its rows as the targets: every language edition, related set and finish the
  owner's rarity pattern and the assigned set rule expect, plus the same artwork in unrelated sets
  (promo lines). They are hypotheses; each row still needs its own evidence.
- Check retained photographs, hashes, captures and earlier queries first; "continue" resumes the
  unanswered fields instead of fetching retained images again.

**Boundary:** discovering sets, processing whole PDFs or checklists, mapping market launches,
general rarity or finish rules and provider-wide refreshes need their own explicit task. Reading
one setlist row to support a target does not authorize harvesting the set. Applying an already
supplied source belongs to [claim evidence](../snoredex-claim-evidence/SKILL.md); supplied photos go
to [specimen intake](../snoredex-specimen-intake/SKILL.md).

## Card-search retrieval

Work in bounded rounds and keep one row per target and missing field: queries, inspected URLs,
findings, access blockers and the next useful lead. An unsearched route and a searched route with
no usable evidence are different, and neither proves absence; reviewing supplied seller links is
not coverage of every open card.

- **Queries.** Exact local set code and full number, then native name, local spelling and English
  name; padded and unpadded numbers and slash and space spellings separately
  (`"{setCode}" "{number}/{denominator}"`, `"{nativeName}" "{number}"`,
  `site:{marketplaceDomain} "{setCode}" "{number}"`). Search native product and distribution
  aliases and broad multi-variant offers when titles omit numbers. Search aliases are not identity
  mappings.
- **Sources.** Exact-card publisher pages and reviewed providers for printed identity fields; actual
  card photographs for physical treatment. Seller sources where relevant: Cardmarket offer
  photographs (METHODOLOGY.md, Cardmarket), eBay including sold listings, regional Shopee, Korean
  Bunjang, Thai shops and classifieds such as LnwShop or OjamaCard, and comparable marketplaces,
  including other regions' (an Indonesian card can be sold elsewhere). Search quoted titles or
  item ids for alternate and expired pages. A seller's location does not establish card language.
- **eBay API.** `python scripts/ebay_images.py search "{query}" --market EBAY_FR --details` queries
  eBay's official Browse API per marketplace (EBAY_DE, EBAY_FR, EBAY_IT, EBAY_ES, EBAY_GB, EBAY_US
  ...) and prints each listing's URL, seller-stated item specifics and full-size photo URLs; `item
  {id}` reads one listing by its bare listing number or Browse id (`v1|<number>|0`), and a 404
  there means the listing is not live, which the website confirms. It needs the owner's app credentials outside the repository (see the
  script). It covers live listings only; sold listings still need the website.
- **Finish gaps.** Read the matching localized product article's explanatory text as well as its
  card row. An explicit deck finish statement may support a target whose language, product, set
  symbol and full number match; never transfer another language's finish or close an inventory
  from silence, and keep the source wording and its scope.
- **Images.** Results and snippets are leads: open the original source. Inspect carousel views and
  zoom viewers for readable originals and retain listing and image URLs; CDN image links often
  outlive a listing. A guessed URL is unverified until fetched, and a resized preview is not the
  original. Compare retrieved image hashes with retained renders before reporting a new photograph.
- **Blocked pages.** Follow METHODOLOGY.md's access notes (fetch services, else a browser session,
  then an independent source). Record login, 403 and expired-image limits; never bypass a login or
  paywall or retry without a new route. If images stay out of reach, give the user the listing and
  image links, the target and the missing field. Never claim inspection of bytes you did not get.

Stop a round when the fields are supported, the promising routes are exhausted, or a specific image
or clarification is needed. A listing found today does not show it was indexed during an earlier
run.

## Card-search evidence decisions

Match the visible card face: locality markers, set code, numerator **and denominator**, name,
artwork and other identity cues. Titles and categories may be wrong, and imported, catch-up and
reprint cards must not land on the wrong target; record an unexpected identity as a separate lead
without widening the scope.

Follow specimen intake's OCR and visual-inspection guidance. OCR supports printed text, not foil;
assess identity, rarity, artist, finish and markings separately. A render or legible scan may
establish identity without a physical finish, and missing glare does not prove non-holo. Never
transfer a finish from rarity, another language or a neighbouring card; a sale date is not a release
date. Keep an explicit owner determination with its field-specific attribution.

Resolve the provider in `data/evidence.json` before accepting a claim; a source not listed there
stays a lead until claim evidence adds its provider record. Never grant absence authority or borrow
another provider's authority. Reposts and several URLs for one listing are not independent
corroboration, and one seller photo never counts twice as listing and specimen.

## Card-search retention and integration

A research-only request delivers evidence and unresolved links without changing verdicts. When
integration is authorized, entry is by hand (there is no importer):

| Finding | Retention and writer |
|---|---|
| Exact-card page or assertion | A scoped capture under `verification/evidence/<YYYY-MM-DD>-<topic>/`: source URL, actual retrieval date, capture method, relevant content, SHA-256 (excerpt and full-response hashes kept apart) and field limits. Applied through [claim evidence](../snoredex-claim-evidence/SKILL.md). |
| Photograph or identity-legible image | [Specimen intake](../snoredex-specimen-intake/SKILL.md), with its [collision check](../snoredex-specimen-intake/SKILL.md#specimen-intake-collision-check): original bytes, SPEC id, hash, listing and image provenance, only supported observations; several views of one card use `sameCardAs`. |
| Target not yet in the catalogue | The evidence, reported as a candidate. Admitting a printing adds a record to `data/printings.json` with a fresh `itemId` and today as `addedAt` (rule AD1) and needs explicit authorization. |

Accepted evidence belongs outside ignored caches. Keep original bytes apart from OCR, crops and
conversions, labelled as derivatives. Never commit credentials, cookies or private retrieval
configuration. A saved file or bare URL is not integration: the claim cites the specimen or source,
`python scripts/check.py` resolves every reference, and the rebuilt outputs show it.

## Card-search validation and commits

Use the [repository branch and delivery rules](../../../AGENTS.md#git-and-publication).
Stage reviewed captures, images, data and rebuilt outputs together, never unrelated
research. Respect the session's authorization (for example "always put accepted findings in the
PR" or draft-only) and never copy publication decisions from another round.

Report each target's supported fields, source and image links, SPEC and reference ids, remaining
gaps, validation and actual commit or PR state. Search success, retained evidence, integrated
claims and merged changes are separate outcomes; report only those reached, and one resolved field
does not finish a card's research. Once the task is finished, document it in its connected issues
(AGENTS.md authority table); the same table says when it may be merged. Publication needs its own authorization.

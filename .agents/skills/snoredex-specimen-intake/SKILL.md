---
name: snoredex-specimen-intake
description: File physical Snoredex card or seller-listing photographs as stable specimen records in data/specimens.json, cite them from data/, and prepare an item's table preview and gallery images from them. Use for local images, issue attachments, scans or listing photos, and for moving a filed photograph that shows another printing; not for source pages without a card image.
---

<!-- doc: role=specimen-intake workflow skill; stage=task -->

# Snoredex specimen intake

Turn physical-card image evidence into a stable, checkable specimen record without asserting
anything the image cannot establish. Evidence and archive reservation are reviewed manually.
The [gallery workflow](../../../verification/GALLERY-WORKFLOW.md) can prepare and apply
reviewed batches. `scripts/check.py` and its `--selftest` guard the data.

## Specimen-intake context

Read [AGENTS.md](../../../AGENTS.md), the finish and source-technique sections of
[METHODOLOGY.md](../../../METHODOLOGY.md) (recording what a photograph shows, editions, multiple
views, GitHub issue attachments) and [DATA-GUIDE.md](../../../DATA-GUIDE.md).

## Photo-inbox jobs: the intake script

A job from the private photo inbox (#626) that the owner assigned to a printing, with approved card
corners, is filed by `apps/photo_inbox/intake.py`, not by hand (owner decision, 2026-11-24,
#654). The owner's assignment is an owner attestation of the printing's identity; the script records
that and nothing read from the face. It reserves the SPEC in the photo archive, writes the record, its
citation, preview, gallery images and share row, runs the checks and commits; `--pr` opens the pull
request, which is merged on green CI (AGENTS.md). Use the workflow below for everything else: issue
attachments, seller photos, and inbox jobs whose observations (finish, edition, marking) should be
read and recorded as a separate inspection.

## Choose the working shape

The outcome is one traceable original, correctly graded observations and complete, unaltered card
images, with unrelated records and files preserved. Delegate independent batch work only when it
saves more than the handoff costs, to any capable lower-cost model with vision (no required model or
effort, owner clarification 2026-12-03). One session owns archive reservation, canonical writes and
Git; a worker gets original paths and hashes, sources, targets, owner determinations and its own
`verification/cache/` directory, and returns staged images and observations with uncertainties. It
never edits `data/`, the register or canonical images, mutates Git or cleans shared directories, and
its report is not proof: the owning session inspects the original and every derivative. For one card
a compact source/crop record is enough; use the gallery workflow for reviewed batches, and ask only
about unresolved decisions.

## Specimen-intake workflow

1. Obtain the original bytes. For an issue attachment, fetch the issue's HTML page and download the
   resolved image URL as METHODOLOGY.md describes. An image pasted into the chat is not the
   original: the chat can re-encode it (pasted images have arrived as WebP). Ask for the image
   address or a local file path and take the bytes from there;
   file a pasted copy only when the owner confirms the original cannot be reached, and say so in
   `inspectedFrom`. Determine the format from the bytes, not the URL. For an eBay listing, run
   `python scripts/ebay_images.py item <listing number>` first: it returns the title, seller
   location, item specifics and every full-size photo URL. Grade the specifics as evidence; where
   they contradict the face, say so in `observed` and follow the face. A 404 there means the listing
   is not live; open the page in the browser to confirm before calling it ended, and take an ended
   listing's photos from the page. Download each photo URL and inspect them all: listings often add
   the back, slab labels or seller logos, and only a photo of the card face becomes the specimen.
2. Inspect the original at sufficient resolution. Identify only visible facts: card identity,
   printed language and locality markers, finish or foil pattern, stamps or markings, distribution
   marks and size cues.
   For a seller photo, compare the small print with the official image of the same card: the
   copyright year and typeface, word spacing, and the decimal mark in the height line. A mismatch
   there marks a counterfeit; do not file it, and do not explain a missing foil with another finish.
3. Run the collision check below, then assign the next free `SPEC-nnnn`. Identical bytes reuse their
   existing record; never give identical bytes a second id.
4. Scrub location. The photo repository is public, so a photograph never carries location metadata.
   Before the file is saved, remove the GPS block from its Exif (and any XMP GPS coordinates) without
   recompressing the image data: rewrite only the metadata segment, keep the orientation tag, and
   prove the scrubbed file decodes pixel-identical to the download. Record the scrubbed file's
   SHA-256; state "Exif GPS removed before filing; image data unchanged" in `inspectedFrom`, without
   coordinates, device or person names; and delete the unscrubbed download. `check.py --photos` fails
   any photograph that still carries GPS, registered or not. A job from the private photo inbox (#626)
   instead goes through `apps/photo_inbox/derive.py`, which writes the photograph with only
   orientation and colour profile kept (a DNG gives its embedded full-size preview) and proves the
   pixels unchanged; SPEC-1111 is the worked example.
5. Prepare and review any needed images in `verification/cache/<task>/`, using the shared helpers
   in the image section below. Check corners against the original and inspect the complete face,
   preview and all gallery sizes before canonical writes. A rejected crop is replaced in staging;
   leave existing images in place. If no acceptable crop is possible, retain the evidence and
   record the image gap instead of blocking the specimen.
6. Photograph. Reuse an existing checkout of `https://github.com/m4s-ai/snoredex-photos` from the
   session or a known shared location; clone beside the data repository only if none is available.
   Verify its remote, branch and clean status, then update `main` with `git pull --ff-only`.
   Prefer a persistent checkout over a new multi-gigabyte clone per task. Establish usable access
   once; after a permissions or network failure, fix that cause before retrying and keep only one
   clone running. Save the original as `verification/specimens/SPEC-nnnn.<png|jpg>`, compute
   its SHA-256, and run `python scripts/check.py --photos DIR` here: it also fails a photograph no
   record names yet that carries a location, and after the push it is too late. Once it passes,
   commit and push the photograph to that repository's `main` directly: no pull request and no
   separate permission, it is part of intake. The pushed file is what reserves the id. It is never
   changed, renamed or deleted afterwards; a wrong photograph gets a new record, not an overwrite.
7. Record. Add the register entry to `data/specimens.json` here, keeping the fields existing
   records use: `specimenId`, `setEditionId`, `collectorNumber` and `collectorNumberDenominator` (all
   three as the cited printing writes them, SP3), `heldBy` (a closed list in
   `data/schemas/vocabularies.schema.json`; `heldByNote` for any detail),
   `inspectedFrom`, `observed`, `recordedAt` (the real inspection date), `photograph` (the file
   name), `photographSha256` (the hash just computed), `photographSource` (the issue or image URL)
   and `listingUrl` for a seller photo (never invent one), `photographedBy` and
   `photographedByBasis` where the photographer is established (DATA-GUIDE.md), and `citedBy` (the
   exact `unitId`, printing id or claim reference the image supports; it must resolve, SP2). File a seller photograph as a
   third-party-held specimen, never as a bare marketplace link.
   Preserve existing records and their order; append the new entry without sorting or reformatting
   the whole register. Once the staged evidence is settled and the archive reservation is pushed,
   apply the register, supported catalogue changes and image associations together, then validate.
8. Record visible physical properties under `physicalObservation` (`finish`, `foilPattern` from the closed list,
   `markings`, `markingRole`, `cardSize`, `edition`) with a `basis` that quotes what the image
   shows. Leave a property unset when the image does not establish it. An explicit owner
   determination is recorded as `ownerAttestedFields` with `ownerAttestedAt`. For a set printed in
   both editions, a visible 1st Edition mark is 1st Edition and a visibly empty mark position on a
   complete, legible face is Unlimited.
9. Cite the specimen where it carries a claim: a language claim's `sourceRef: "specimen:SPEC-nnnn"`
   with the matching provider (`inspected-specimen`, `cardmarket-listing-photo` or
   `seller-listing-photo`), or the printing's evidence. Follow
   [claim evidence](../snoredex-claim-evidence/SKILL.md) for the claim change.
10. Verify. Use `python scripts/check.py` while editing. On the settled delivery state, run
   `python scripts/regen.py --photos DIR` once against the photo checkout. It checks that specimen
   citations resolve, registered paths and asset hashes agree, originals match their SHA-256 and
   carry no GPS, and generated outputs and code checks pass; an archived photograph no record
   names yet is only noted (another intake may be in flight). Check the diff against the task
   baseline: existing item IDs, unrelated records, gallery files and previews stay. Never
   wildcard-delete canonical image directories; remove rejected outputs only from this task's
   staging. Repeat a check when an input changed or it failed, not to cover overlapping writers.
   Follow AGENTS.md for the final audit and PR. Report retained, cited and unresolved
   evidence separately.
11. Share an owner photograph. When the specimen is the item's image and `photographedBy` is the
   collection owner, add its `data/social.json` row (`itemId`, `specimenId`, empty
   `instagramPosts`) in the intake PR. After the merge, publishing, short links, the alias PR and the
   Instagram draft follow the AGENTS.md authority table and the
   [publishing guide](../../../apps/photo_inbox/PUBLISHING.md).

### WebP source photographs

When the source itself serves WebP (a chat-pasted copy is not such a source; see step 1), keep the
original WebP and convert losslessly; never ask for another format when the original bytes
are reachable. A WebP with a location is scrubbed as in step 4 first, since `check.py` refuses a
retained image that carries one. Retain the otherwise untouched WebP under `verification/evidence/<YYYY-MM-DD>-<topic>/`, decode to PNG
without cropping, resizing or enhancement, and require exact pixel equality between the decoded
source and the reopened PNG in the same mode. Record the original URL, retrieval date, MIME type,
size, dimensions and SHA-256, plus the PNG's path and SHA-256, the decoder and version and the
equality result, in that folder's `sources.json`. File the PNG as the specimen: it goes to the
photo repository (step 6), while the untouched WebP stays under `verification/evidence/` here.

## Move a filed photograph to its true printing

When a filed owner photograph turns out to show another printing, only the owner's word moves it:
in chat or recorded by Hermes. The photo's bytes, SPEC number and archive copy stay; one data PR
moves its records (owner decision, 2026-12-13, SPEC-1227 from CSVE2C 122 to CS1DC 152):

1. `data/specimens.json`: `setEditionId` and the collector number of the new printing, `citedBy` the new printing, and
   `observed` and `physicalObservation.basis` naming the old and the corrected assignment with dates.
2. `data/claims.json`: move the `owner-attestation` identity source with `sourceRef: specimen:SPEC-n`
   to the new printing, quoting the owner's correction; drop it from the old one.
3. `data/images.json`: the asset's `altTextBasis` names the new printing. Remove the old printing's
   gallery faces cut from this photo, and `git rm` their WebP files. In `data/printings.json`, point
   the old printing's `imageAssetId` to another of its photographs, if one exists. Point the new
   printing's `imageAssetId` to this photo only if it has no owner photo yet.
4. `data/social.json`: the row moves to the new `itemId` **without** `shortAlias`. An alias stays on
   its item and is never reused (DATA-GUIDE). The old printing keeps no row unless another owner
   photograph with a documented photographer can carry it. Its alias is derived from its itemId, so
   provisioning recreates it there. The new printing needs a provisioning run before it can be
   posted.
5. Close or rewrite any `unresolved` note that named the mismatch. Run the gate and
   `python tests/test_site.py` (social rows are page inputs).

The inbox follows the merged checkout. A filed job takes its printing from it, and the post queue
withdraws a planned post of the photo that was never sent once the photo belongs to another printing
(`posting.withdrawn`). A post that already went out stays; tell the owner its permalink and the
wrong caption.

## Specimen-intake table and gallery images

Image preparation uses Pillow, an optional dependency for intake and gallery review. The
standard site build does not need it. SPEC-0742 is the worked example.

- **When:** an item's image follows one ranking (owner decisions, 2026-11-23 and 2026-12-08, #1368),
  best first: the owner's own photograph (a specimen the collection owner photographed or holds),
  a third-party or marketplace photograph of the printing, an official render of the printing, an
  official render of a neighbouring printing carrying a `stamp` (the regular card's render stamped
  "Reverse Holo" when the reverse holo has no image of its own), and a placeholder without an image.
  The owner's photograph is always the image, in the table and above all in the gallery, however
  good the others are. Prepare a new image when it ranks above the item's current one, or when the
  item has a clearly worse photograph. Between two owner photographs, or two others, a new one replaces an existing one only
  when it is clearly better (sharper, flatter, less worn); name why in the commit. Only the crop and
  size rules below keep an owner photograph out of the gallery; name that reason in the commit.
- **Crop:** the individual card face, upright, with its edges, text and on-card marks; record the
  pixel box in the original. Perspective-correct a visibly skewed card to the face's own
  proportions. Never retouch or remove marks. Glare, blur, a watermark over the card or an
  incomplete face means no gallery image; the specimen is still evidence.
- **Size:** a cropped face should be at least 600 px wide. A narrower one, above 480 px, becomes the
  gallery image when the item has no better picture (owner decision, 2026-12-30): a face of 600 px or
  more comes before any narrower one, the owner's included, and within each group the ranking above
  decides. At 480 px or less it gets the table preview only. Never enlarge. The full size is the crop width, downscaled to 1200 px when wider.
- **Outputs:** `images/previews/SPEC-nnnn.webp`, the crop at 360 px width (narrower when the crop is
  narrower) at WebP quality 85; and `images/gallery/<sha256>.webp` at 240 px, 480 px and the full
  size, WebP quality 90 with a Lanczos downscale, each named by the SHA-256 of its own bytes.
  Once the data rows are in place, `python verification/table_thumbs.py` makes the table's small
  copies in `images/thumbs/` and removes unused ones; `check.py` fails until it has run.
  Use `verification/gallery_prepare.py`: `extract` bounds perspective correction by native edge
  lengths; `webp_renditions` and `webp_preview` are the shared encoders (#680); `output` writes
  derivatives only into a cache staging directory. Record the original hash, corner coordinates,
  output dimensions and derivative hashes. These helpers do not establish that the chosen corners
  include the whole card: that requires visual inspection. A standard card's proportions must
  also be checked; unusual card sizes retain their own proportions. `apps/photo_inbox/corners.suggest`
  returns candidate quadrilaterals, not one answer; in a slab, a stand or a sleeve it can frame the
  holder instead of the card. Then read the four corners off enlarged, labelled pixel grids of each
  corner region and crop with those.
- **Data:** one `images.assets` row (`assetId` = `asset-` + the UUIDv5 in the URL namespace of
  `https://github.com/m4s-ai/snoredex-data/asset/v1/` + its `path`; `sha256` = the register's
  `photographSha256`; `imageScope`; `altTextBasis` as existing rows write it; `preview`), one
  `images.galleryImages` row (`itemId`, `recipe` `intake-spec-nnnn`, `mediaKind`, `scope`, `source`,
  `images` with each size's `width`, `height`, `path` and prefixed `sha256`), and the item's `imageAssetId`
  in `data/printings.json`. Use `"mediaKind": "photo"` for photographs (`"render"` for renders).
  Reuse `gallery_apply.asset_row` and `gallery_apply.gallery_row` when their reviewed-input shape
  fits, and `scripts/check.py`'s `dump` for canonical `data/` serialization; ordinary pretty-printed
  JSON is not the catalogue format. Both image lists stay sorted by their id. Bump `dataAsOf` in
  `data/printings.json`. Cite the retained crop parameters in the commit.

## Specimen-intake image verification

Use available local OCR when it helps verify text, then inspect the image for
artwork, layout, finish, stamps and damage. OCR establishes printed text (name, attacks, artist,
set code, number), never foil or subtle stamps; finish needs a visible feature, a comparison photo
or an explicit owner determination. Record per field whether it is an observation, OCR extraction,
user confirmation or inference, and leave uncertain finishes unset.

One photograph per `SPEC-nnnn`. Several views of one card follow
[multiple views](../../../METHODOLOGY.md#finishes-foil-patterns-and-stamps) (`sameCardAs` to the
primary, with its positive basis); never overwrite a retained photograph to add an angle.

## Specimen-intake multi-photo batches

1. Inventory every image first with a sequence number, source path, SHA-256 and OCR output.
2. Build one review row per photographed card: identity, language and market, set code, collector
   number, artist, candidate claim ids, visible or owner-confirmed finish, stamp and confidence.
3. Group by `(localization, market, set code, collector number)`, then compare finish and stamp
   separately: cards with identical text may still be distinct variants.
4. Never merge Non-Holo, Holo, Reverse Holo, Cosmos Holo, Poké Ball, Master Ball, stamped and other
   treatments. A model's label is a lead; an explicit owner correction overrides it.
5. One specimen establishes only what its visible face proves, never that no other variant exists.

If the original bytes cannot be obtained or matched, stop with the exact missing input. A missing
photograph is not evidence of absence.

## Specimen-intake collision check

Before assigning ids, fetch `origin/main` and compare its specimen ids and photograph hashes with the
working branch; inspect known overlapping intake PRs without modifying them. Then `git pull` the
photo repository: an id whose file already exists there is taken even when no record on
`origin/main` names it yet (another intake in flight). A branch-local next number is not a
reservation; the pushed photograph is. If the photo push is rejected because another intake pushed
first, pull and check again, and take the next free id for a file that is not yet pushed. Repeat
the comparison with `origin/main` before pushing the record. Reuse identical bytes; on a collision
re-key only the unintegrated observation and every reference to it, never a pushed photograph.

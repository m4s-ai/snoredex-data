<!-- doc: role=dated gallery research decisions; stage=history -->
# Gallery research, rounds 05–10

[Return to the gallery research index](README.md#round-records). Each section records what was known at the time. The linked packet contains its original inputs, source decisions and verification results. File names quoted in a round refer to that packet.

[Round 05](#round-05) · [Round 06](#round-06) · [Round 07](#round-07) · [Round 08](#round-08) · [Round 09](#round-09) · [Round 10](#round-10)

## Round 05

Packet: [targets.json](../issue-481-gallery-gap-05-20261115/targets.json) · [source-map.json](../issue-481-gallery-gap-05-20261115/source-map.json) · [validation.json](../issue-481-gallery-gap-05-20261115/validation.json).

Part of [#476](https://github.com/m4s-ai/snoredex-data/issues/476), inspected 2026-11-15.
`targets.json` froze four active, unprepared RR 33/111 items against main `c5263c2c` before
acquisition. This bounded round accepts one exact photograph and documents three remaining image
needs. It is not the gallery-wide acceptance in #482 and closes no language or finish question.
Before PR delivery the branch was merged with current main `5daa655c`; source records were
preserved from both sides and generated outputs were rebuilt.

### Source review and outcome

The four items initially shared a representative legacy marketplace asset; none had a matching
specimen asset. Reviewed retained sources and the round-04 report before the bounded localized
searches. The source map records acquired bytes, hashes, dimensions and URLs.

| Item | Target | Result and remaining work |
| --- | --- | --- |
| `item-053fc7df-8865-5b74-ae7e-bef9e10822b2` | German Reverse Holo | Placeholder retained. Results included English League crosshatch copies and 81/111, neither interchangeable with this card. Need a complete German 33/111 front with visible reverse foil and at least 600 effective pixels across the card. |
| `item-09429ed9-cdf8-594d-9677-19183a4798e8` | French Reverse Holo | Accepted exact photo, SPEC-0796: Ronflex niv.37, PV100, Choisir et collectionner, Se retourner 60, 33/111, RR symbol and ©2009. Rainbow foil crosses the rules area and header outside the artwork. Complete yellow border, no stand or slab hiding the face. Corrected 840 × 1176 face, 360-pixel preview and 240/480/840-pixel gallery images. |
| `item-ad9ed036-f421-5934-8a4f-61f3606bd05d` | Italian non-holo | Placeholder retained. Publisher image is only 245 × 342; its URL comes from the earlier retained publisher HTML. Italian price pages point to English sales and cannot establish an Italian face by translation. Need a larger complete Italian regular front; do not upscale the thumbnail. |
| `item-c703b5f2-de23-54f6-8897-5e9fe21d9a4d` | German non-holo | Placeholder retained. Publisher image is 245 × 342 and the acquired Last Sold face is 467 × 650, below the 600-pixel threshold before cropping. Need a larger exact German front. |

The live Italian publisher page returned an interstitial. German and Italian Last Sold listing
pages returned the same Italian-market content on this retrieval; translated labels were not
used as localized-card evidence. Seller metadata alone did not identify the French reverse:
the retained face was inspected manually. Local OCR was unavailable.

### Preparation and canonical records

`preparation.json` records the source hash, source quadrilateral, inverse homography, Pillow
version, conservative effective width, encoding parameters and derivative hashes. Classical
perspective correction preserves the complete border and printed marks; no retouching or
enlargement. The orchestrator independently reviewed the original and final crop and verified
all four homography mappings, exact reconstructed pixels, preview mode and all output hashes.
Preparation was delegated to GPT-6 Luna at medium effort.

The unchanged JPEG is reserved as `verification/specimens/SPEC-0796.jpg` in
[photo commit f6ac25a](https://github.com/m4s-ai/snoredex-photos/commit/f6ac25a5d1900e07ae807b78548eb94d421d18d6).
The remote commit and original SHA-256 were independently checked after the owner explicitly
approved the upload. Canonical changes: one specimen record, one exact image asset, one gallery
association, the existing item's image reference, and its seller-listing provenance URL.
All item ids, other items, language/finish verdicts, providers and owner decisions are unchanged.
The five consumer outputs were rebuilt from those inputs.

### Verification and remaining scope

- Full `python scripts/regen.py --check` after the main merge: passed (75 model rules and selftests).
- Full `python verification/test_site.py`: 102/102 passed.
- Built Pages artifact `_site-round05`: 2661 files, 196247 KB; allowlist verification passed.
- All four targets in the built artifact: grid/lightbox on desktop and mobile DPR2 passed.
  The accepted French image also passed 2×2, 3×3, 4×4 and 5×5 binders in both reading orders
  on both viewports (16 layout checks), with adequate loaded pixel sizes and no browser/HTTP errors.
- A scope assertion verified only the intended specimen and exact image association were added;
  all other item records, ids and verdicts were preserved. `validation.json` records the final scope.
- Full photo checkout check after the main merge: all 706 photographs match their SHA-256 and
  carry no GPS. The earlier SPEC-0042 register mismatch was already corrected on main and that
  correction is preserved; the 14 previously unregistered photo files are now registered there.
  SPEC-0796 remains the only specimen this round adds.

The three remaining image needs stay open in #481; #476 and #482 remain open.
No Pages deployment was performed.

## Round 06

Packet: [targets.json](../issue-481-gallery-gap-06-20261115/targets.json) · [validation.json](../issue-481-gallery-gap-06-20261115/validation.json).

The six active targets were frozen in `targets.json` at PR head `0f49ae23`, starting
2026-11-15; preparation and visual acceptance continued on 2026-11-16. All sources were already
registered and retained in `m4s-ai/snoredex-photos`. No photograph, specimen record, verdict or
owner decision was created or changed in this round.

### Accepted images and remaining need

| Target | Retained source | Outcome |
| --- | --- | --- |
| English CLV 016/034 | SPEC-0786, 733 × 1024 database image | Prepared at original canvas size; render, explicitly representative. The database image does not independently establish the physical treatment. |
| Korean BW7 055/070 | SPEC-0788, 3024 × 4032 owner-supplied photo | Prepared 1200 × 1680; representative. Exact finish/edition is not established by this photo; the existing item fields stay unchanged. |
| Korean FXY 026/036 | SPEC-0789, 3024 × 4032 owner-supplied photo | Prepared 1200 × 1680; representative. No finish is inferred from its appearance. |
| Simplified Chinese CS5DC 098/153 | SPEC-0792, 1204 × 1600 seller photo | Placeholder retained: acrylic stand overlaps the lower card border and copyright. Need an unobstructed complete front at 600+ effective pixels; do not crop away or retouch the stand. |
| Simplified Chinese CS5DC 097/153 | SPEC-0793, 1600 × 2133 seller photo | Prepared 940 × 1316; representative, with the specimen's finish uncertainty preserved. |
| Simplified Chinese CSM2.1C 054/045 | SPEC-0795, 868 × 1127 seller photo | Prepared 720 × 1008; exact printing. The number, localized text and visible whole-face rainbow foil match the existing holo item. |

Older matching originals were also checked: BW7 SPEC-0442 is only 480 × 480; CSM2.1C SPEC-0147
and SPEC-0148 are 516/519 pixels wide before their slab crop. They cannot meet the 600-pixel
gallery threshold. The existing table images for the four representative cases are preserved;
only the exact CSM2.1C item receives a new primary image reference.

### Preparation and provenance

`preparation.json` records each original hash, native quadrilateral, inverse homography,
resampling, conservative full width, RGB pixel hash, preview hash and all responsive output
hashes. SPEC-0786 retains its source canvas. The other four faces are classically rectified,
with complete rims and rounded corners, no enlargement and no retouching. Slight corner
background and genuine source surface/lighting remain. All five have 360-pixel palette previews
and 240/480/full WebPs at quality 90, method 6, using Lanczos downscaling.

The five image assets and gallery associations are canonical `data/images.json` records. Four
assets have `card-release` scope and four gallery associations are `representative`; the fifth
is exact. The gallery's representative notice and retained-source label were checked in the
lightbox on desktop and mobile. New asset descriptions use readable card and set names.

Preparation ran in GPT-6 Luna at medium effort. The orchestrator independently inspected every
original and full-size output, corrected initially clipped perimeters, and verified source
hashes, all homography corners, exact RGB reconstruction, no enlargement, palette previews,
and every output's dimensions/hash. Local OCR was unavailable; printed identities were read
visually. Sources remain unchanged, including their previously removed location metadata.

### Verification and scope

- Full `scripts/regen.py` and pre-push `scripts/regen.py --check`.
- 106/106 general browser checks after integrating main `d8ddd365`.
- All six targets in grid and lightbox on desktop and mobile DPR2, with correct source and scope.
- All six targets in 2×2/3×3/4×4/5×5 binders, both reading orders, both viewports:
  96 target/layout checks, adequate selected image pixel sizes, no page overflow or HTTP/page errors.
- Built `_site-round06-final`: 2681 files, 200722 KB; allowlist verification passed.
- All 706 registered photos match their hashes and carry no GPS.
- Independent scope assertions: five image-asset/gallery additions, one primary image reference,
  and the two data-date fields. All existing images, identities, claims, registry entries,
  provider grades, finish fields and owner decisions are preserved.

The final conflict resolution integrated main `093dedb6`, including its release-event,
catalogue 1.1.0 / SQLite 2.1.0 and SPEC-0015 corrections. Independent assertions against
main confirm the cumulative PR changes: six added asset/gallery records, two primary
image references, one seller-source link, SPEC-0796 and data dates. All other canonical
records from main are preserved. The full gate, browser suite, photo check and all 96
round-06 target/layout checks passed again on the integrated tree.
The subsequent main `d8ddd365` adds owner-decided set relations; these are also preserved,
with outputs rebuilt and the same gate, browser and target/layout checks repeated.

`validation.json` records the batch result. The single obstructed-image need remains open in
#481. Together with round 05, this PR covers ten fixed targets, six new gallery images
(two exact, four representative), and four documented image needs. #476 and #482 remain open.
No merge or Pages deployment was performed.

## Round 07

Packet: [targets.json](../issue-481-gallery-gap-07-20261116/targets.json) · [source-review.json](../issue-481-gallery-gap-07-20261116/source-review.json) · [validation.json](../issue-481-gallery-gap-07-20261116/validation.json).

Twelve active targets are fixed in `targets.json` at `50f809e1`. Six retained owner-photo
targets were triaged first; six retained catalogue/retailer targets were added before derivative
preparation. Four complete catalogue images are accepted as representative renders. Eight
targets keep their placeholders and specific image needs. No original upload, specimen record,
item identity, language verdict, finish claim or owner decision changes in this round.

| Target | Original | Accepted result / remaining need |
| --- | --- | --- |
| Korean XY-P 167 | SPEC-0031 | Glare washes out printed text. Need a sharp complete front in diffuse light. |
| Thai SM-P 083 | SPEC-0026 | Stand overlaps the bottom rim. Need an unobstructed full front. |
| Korean SM-P 140 | SPEC-0028 | About 530–550 effective pixels across the card inside its slab. Need a closer complete front, at least 600 pixels wide. |
| Japanese PCG3 062/084 Unlimited | SPEC-0095 | Holder reflections and thumb at the lower-left perimeter. Owner views SPEC-0096/0097 do not resolve the obstruction. Need a clear complete perimeter; First Edition copies are a different target. |
| English SVP 184 STAFF | SPEC-0076 | Stand at the bottom rim. SPEC-0077 clips the lower edge; other retained same-card views do not supply a better complete front. |
| Simplified Chinese CS1aC 188/135 | SPEC-0098 | Thumb hides the right border. SPEC-0099/0100 also obscure text/borders. Need a front clear of fingers. |
| Indonesian SV2a I 181/165 | SPEC-0177 | Accepted representative render, full native 868 × 1212 canvas. |
| Thai sv2a 181/165 | SPEC-0266 | Accepted representative render, full native 868 × 1212 canvas. |
| Traditional Chinese SV9 F 075/100 | SPEC-0308 | Accepted representative render, full native 868 × 1212 canvas. |
| Indonesian SV4a I 310/190 | SPEC-0180 | Accepted representative render, downscaled from 1364 × 1905 to 1200 × 1676. Physical photo SPEC-0540 has insufficient effective width. |
| Simplified Chinese CS2aC 086/115 Reverse Holo | SPEC-0474 | Soft source detail despite nominal 968-pixel width. Need a sharper scan/photo. |
| Simplified Chinese CS2aC 086/115 Holo | SPEC-0473 | Soft source detail despite nominal 968-pixel width. Need a sharper scan/photo. |

`source-review.json` records 23 rejected primary/alternative sources with hashes, dimensions,
reasons and assessment method. Eight alternatives are excluded from existing registry observations
and source dimensions; the other 15 were inspected visually. Four metadata-only Instagram
alternatives have no retained image bytes. No live source refresh was run. Local OCR was
unavailable; the four accepted images' artwork, printed language, code and number were read
visually. Their catalogue display does not independently establish physical treatment.

`preparation.json` pins the four retained originals and every output. GPT-6 Luna at medium effort
prepared the images. The parent independently inspected all four full-size results and originals,
corrected an initial height-based sizing attempt, and exactly reconstructed every final WebP and
palette PNG encoding from the pinned source. Final sizes are based on width: 240/480/full WebPs,
WebP quality 90 method 6, Lanczos downscaling; previews are 360 × 503 median-cut palette PNGs.
Transparent corners are composited onto white; the entire source canvas is retained. No crop,
perspective transform, enlargement, sharpening, colour adjustment or retouching is applied.

Four existing `card-release` assets are reused. Only their matching previews are regenerated;
primary asset references and asset metadata stay unchanged. Four representative gallery
associations are added. Existing gallery records remain unchanged. With rounds 05–06 this PR
now covers 22 distinct targets, ten new gallery images (two exact, eight representative), and
twelve documented remaining image needs. The global image count becomes 254; that count is not
a whole-gallery visual acceptance.

Local verification: full regeneration gate, 106/106 general browser checks, all 706 photo hashes
and GPS checks, and all twelve targets in desktop/mobile DPR2 grid, lightbox and eight binder
layouts per viewport (192 target/layout checks). Source/scope notices, placeholders, selected
pixel density, no overflow and no HTTP/page errors were checked. The built and allowlist-verified
package `_site-round07-sync` has 2693 files / 202743 KB; its published database matches the built
source. Independent scope assertions preserve all other canonical records. `validation.json`
records the result. #476, #481 and whole-gallery acceptance #482 remain open. No merge or
Pages deployment was performed.

Before the follow-up push, main `7cfae944` was integrated. Its release events, month-date
normalization, display changes and new date rule are preserved. Generated conflicts were
resolved by rebuilding. The integrated tree passed the full pre-push gate (76 data rules with
negative tests), 106 browser checks and the 192 target/layout checks. A cumulative comparison
against that main allows only the PR's six asset additions, ten gallery additions, two primary
image references, one seller-source link, SPEC-0796 and data dates; all other canonical source
records from main are preserved.

## Round 08

Packet: [targets.json](../issue-481-gallery-gap-08-20261116/targets.json) · [source-review.json](../issue-481-gallery-gap-08-20261116/source-review.json) · [validation.json](../issue-481-gallery-gap-08-20261116/validation.json).

Twelve active targets are fixed in `targets.json` at `850c43de`. Eight initial targets and
four further retained photographs were selected before derivative preparation. Two complete
Traditional Chinese catalogue images are accepted as representative renders. Ten targets retain
placeholders and concrete image needs. This round changes no original, specimen record, asset
metadata, primary image reference, item identity, language/finish verdict or owner decision.

| Target | Retained source | Result / remaining image need |
| --- | --- | --- |
| English VIV 131/185 Reverse Holo | SPEC-0753 | About 490 effective face pixels in the easel scene. Need a closer full reverse front. SPEC-0752 is the different artwork-Holo finish; SPEC-0756 is the stamped promo. |
| Simplified Chinese CSVH1C a001/023 | SPEC-0619 | About 500 effective face pixels. Need a closer full front at least 600 pixels wide. |
| Japanese sI100 342 | SPEC-0592 | Stand tips cover the lower number line and rim. Need an unobstructed full front. The watermark below the card does not resolve the obstruction. |
| Traditional Chinese sv4a F 145/190 Reverse Holo | SPEC-0692 | Upper perimeter reaches the source boundary; the complete top edge cannot be verified in the retained crop. Need a full-perimeter front. |
| Korean sm9 066/095 | SPEC-0620 | Only about 580 face pixels inside the 633-pixel canvas. Need a closer full front. |
| Korean sv2a 143/165 | SPEC-0675 | About 500 face pixels and stand across the bottom rim. Need a closer unobstructed front. |
| Traditional Chinese sv2a F 181/165 | SPEC-0300 | Accepted representative render, full native 868 × 1212 source canvas. |
| Traditional Chinese sv4a F 310/190 | SPEC-0303 | Accepted representative render, full 1364 × 1905 canvas downscaled to 1200 × 1676. |
| French PGO 055/078 | SPEC-0652 | Soft native-detail text and artwork despite a large front/back scene. Need a sharper full front. |
| French VIV 131/185 Holo | SPEC-0649 | Sealed-bag seam and reflections cross the artwork. Need a front clear of packaging seams. SPEC-0755 is a worn Reverse Holo, a different target. |
| Korean s10a 077/071 | SPEC-0539 | Bright sleeve reflection crosses the top rim. Need diffuse light without rim glare. Retained render SPEC-0237 is only 512 pixels wide. |
| Korean s5a 093/070 | SPEC-0552 | About 530–560 face pixels and glare at the right edge. Need a closer full front without glare. |

`source-review.json` records ten visual quality assessments and seven alternatives excluded
from existing positive register observations and source dimensions. Scene-width estimates are
approximate; no enlargement is used to meet the 600-pixel face threshold. No live source refresh
or new original upload was needed. OCR was unavailable; accepted artwork, printed language,
number and code were read visually. A catalogue render does not independently establish the
physical finish, so both associations remain explicitly representative.

GPT-6 Luna at medium effort prepared the two derivatives. The parent inspected both original
canvases and full-size WebPs, matched the registered source hashes, and independently reconstructed
the native RGB canvases, all six WebP encodings and both palette PNG encodings exactly.
`preparation.json` records the source URLs, hashes, full-canvas pixel boxes, native/output sizes,
alpha-to-white treatment and every output hash. Final widths are 240/480/full, WebP quality 90,
method 6, Lanczos downscaling. Previews are 360 × 503 median-cut palette PNGs with Floyd-Steinberg
dither. No crop, perspective correction, enlargement, sharpening, colour adjustment or retouching.

Two existing `card-release` assets are reused; their two matching previews are regenerated.
Only two representative gallery associations are added. Existing gallery associations and
all canonical evidence and identity records remain unchanged from the batch basis. Together,
rounds 05–08 cover 34 distinct targets, twelve new gallery images (two exact, ten representative)
and 22 documented image needs. The global prepared-image count becomes 256; this is not a
whole-gallery visual acceptance. #476, #481 and whole-gallery acceptance #482 remain open.
No merge into main or Pages deployment was performed.

### Verification

Main `643ebe0d` is integrated, including its set-code guidance and page documentation.
Generated outputs were rebuilt. The full `scripts/regen.py` and pre-push
`scripts/regen.py --check` passed, including 76 data rules with negative tests. All 106 browser
checks passed. All twelve targets were checked on desktop and mobile DPR2 in grid/lightbox and
eight binder layouts each: 192 target/layout checks, correct sources/scope/placeholders,
adequate selected pixel density, no overflow and no HTTP/page errors. All 706 original photos
match their register hashes and carry no GPS.

The built and allowlist-verified `_site-round08` package has 2699 files / 203747 KB. All 2687
non-Markdown source files match byte-for-byte, and both SQLite files pass `quick_check`.
An independent comparison with current main preserves its canonical records and allows only
the PR's six new assets, twelve gallery associations, two primary references, one seller-source
link, SPEC-0796 and data dates. `validation.json` records the result. No deployment was run.

## Round 09

Packet: [targets.json](../issue-481-gallery-gap-09-20261116/targets.json) · [source-review.json](../issue-481-gallery-gap-09-20261116/source-review.json) · [validation.json](../issue-481-gallery-gap-09-20261116/validation.json).

Eight active targets are fixed in `targets.json` at `63c4d8f8`: four English/German MEW finish
items with two shared catalogue sources, and four retained physical-photo sources. Five gallery
associations are accepted: one exact photo and four representative renders. Three targets retain
placeholders and concrete image needs. Original photographs, register entries, existing assets,
primary image references, item identities, language/finish verdicts and owner decisions are unchanged.

| Target | Source | Accepted result / remaining need |
| --- | --- | --- |
| English MEW 143/165 Non-Holo | SPEC-0528 | Complete 600 × 825 catalogue render, representative. |
| English MEW 143/165 Reverse Holo | SPEC-0528 | Same catalogue render, explicitly representative; physical treatment is not inferred. |
| German MEW 143/165 Non-Holo | SPEC-0529 | Complete 600 × 825 catalogue render, representative. |
| German MEW 143/165 Reverse Holo | SPEC-0529 | Same catalogue render, explicitly representative; physical treatment is not inferred. |
| Korean sN 008/024 Mirror Holo | SPEC-0699 | Stand tips cover lower rule text and rim. Need a complete front clear of the stand. |
| Traditional Chinese SM-P 053 | SPEC-0496 | Upper perimeter meets the source boundary and detail is soft. Owner-supplied SPEC-0029 has the same framing limitation. Need a sharper full-perimeter front. |
| Japanese sv4a 310/190 | SPEC-0611 | Soft detail and holder reflections reduce readability. Need a sharper full front without holder glare. |
| Indonesian AC3b 238/204 | SPEC-0557 | Complete physical front, classically rectified to 600 × 840; exact printing. Language, number, existing full-art foil treatment and complete perimeter are visible. |

The two MEW source files are prepared once each and reused for their two finish items.
Representative notices remain visible on both item types. No finish-specific photo claim is made
from a digital image. The Indonesian photo reuses its already exact asset and source association;
no new finish claim or unpictured alternative is inferred. SPEC-0335 is metadata only, with no
retained photograph to prepare. `source-review.json` records the three rejected primaries and
one visually inspected owner-supplied alternative. No live source refresh or new original upload.

`preparation.json` pins all three source hashes, every output, and the photo geometry. GPT-6 Luna
at medium effort prepared the derivatives. The parent inspected every original and final full-size
WebP, corrected the initial photo aspect and perimeter margin, reconciled source/output metadata,
and independently reconstructed the native RGB canvases, all nine WebP encodings and all three
palette PNG encodings. Local OCR was unavailable; printed names, language, numbering and layout
were read visually. The existing specimen observation and clearly visible textured foil support
the exact Indonesian association; no claim or provider grade is edited.

SPEC-0557 source is 1024 × 1024. Its clockwise source corners are TL (166,115), TR (811,103),
BR (833,959), BL (205,967); the inverse homography maps them to output pixel centres
(0,0), (599,0), (599,839), (0,839), with bicubic resampling. The real face has over 600 effective
source pixels across it; no enlargement is used. A small amount of original background remains
around rounded corners so the complete rim is preserved. No background replacement or retouching.

Render widths remain 600, with their full source canvas and original corners. All three sources
produce WebPs at 240/480/600 widths, quality 90 method 6, using Lanczos downscaling. Preview PNGs
are median-cut 256-colour palettes with Floyd-Steinberg dither: 360 × 495 for renders and
360 × 504 for the photo. The photo preview preserves the original sRGB ICC profile. No sharpening,
colour adjustment or mark removal. Three existing previews are regenerated; no asset metadata or
primary reference changes. Existing gallery associations stay unchanged.

Together, rounds 05–09 cover 42 distinct targets, 17 new gallery images (three exact, fourteen
representative) and 25 documented remaining image needs. The global prepared-image count is 261;
this is not a whole-gallery visual acceptance. #476, #481 and whole-gallery acceptance #482 stay
open. No merge into main or Pages deployment was performed.

### Verification

Main `643ebe0d` remains integrated. The full regeneration and pre-push observational gate passed,
including 76 data rules and negative tests. All 106 browser checks passed. All eight targets were
checked in desktop/mobile DPR2 grid and lightbox, with source and exact/representative labels,
then in 2×2/3×3/4×4/5×5 binders in both reading orders: 128 target/layout checks, adequate selected
pixel sizes within the available source limit, no overflow and no HTTP/page errors. Shared MEW
sources were checked on both finish items. All 706 original hashes and GPS checks passed.

The built and allowlist-verified `_site-round09` package contains 2708 files / 204660 KB. All
2696 non-Markdown files match their built sources byte-for-byte; both SQLite files pass
`quick_check`. Scope assertions preserve every other canonical source record from the batch
basis and current main. `validation.json` records the result. No publication was run.

## Round 10

Packet: [targets.json](../issue-481-gallery-gap-10-20261116/targets.json) · [source-review.json](../issue-481-gallery-gap-10-20261116/source-review.json) · [validation.json](../issue-481-gallery-gap-10-20261116/validation.json).

The twenty target IDs are frozen in `targets.json`. Three new sources are accepted: English
Base Set 2 30/130 as a representative catalogue image (SPEC-0797), German Jungle 27/64
First Edition as an exact-printing photograph (SPEC-0798), and Japanese EC5 062/088 First
Edition as a representative photograph (SPEC-0799). The remaining seventeen targets still
need suitable images. Failed retrievals and missing catalogue images do not establish absence.

The original bytes are retained unchanged, GPS-free, in photo-repository commit
`14d386eec49e2259d2c664b6885b7916ea138081`. `intake.json` records the collision check,
provenance, dimensions and source hashes. Seller listing page addresses were not established;
their fields remain null. These photographs are third-party held, never owner attributed.

The printed German EDITION 1 mark, language, Jungle symbol and 27/64 identify the exact existing
printing independently of the grading label. Only that primary image reference is replaced.
Both representative assignments preserve their existing primary references. The Japanese edition
mark is visible, but the photograph is not used to assert its physical finish. A digital image or
a photograph without glare establishes no non-holo claim. No language, finish, owner decision,
item ID or catalogue membership changes.

`preparation.json` records the classical crop geometry, inverse homography and byte hashes.
German source corners are (316,609), (1233,615), (1235,1910), (296,1905), producing 880×1232.
Japanese corners are (198,103), (849,103), (858,1017), (198,1020), producing 600×840.
The English 600×825 source keeps its entire canvas. Rounded corners retain their original
background. There is no retouching, sharpening or enlargement. Each produces WebPs at 240,
480 and full width, quality 90/method 6, plus a 360px palette PNG preview. Perspective sampling
is bicubic; downscaling is Lanczos. Original ICC profiles are preserved in previews when present.

The parent inspected every original and full prepared face. Luna performed the source research;
its usage limit prevented further delegated preparation, so the parent completed filing and
preparation under the documented fallback. Local OCR was unavailable; printed fields were read
visually. `source-review.json` contains the parent decisions. The Portuguese XY179 Enjoei image
has only about 522–530 effective card pixels despite its 800px canvas and is rejected for gallery
use. The other rejected candidates have insufficient face resolution or mismatching treatment.

Main `c3a5f156` is integrated, including its set normalization and SQLite schema 2.2.0. Cumulative
scope checks against that main preserve all unrelated canonical records. Rounds 05–10 add twenty
gallery associations; the current prepared-image count is 264 of 940 active physical items.
This batch is not whole-gallery acceptance. Issues #476, #481 and #482 remain open; later frozen
rounds and the final gallery audit are still pending. No merge into main or publication.

### Verification

All 75 current data rules and their negative tests pass. Full regeneration rebuilt the five
outputs; its initial sandboxed sensitive-scan fixture could not clone a local test repository.
The subsequent complete observational gate passed with the required local-file access.
All 709 registered originals match their SHA-256 and carry no GPS. All 106 browser checks pass.
All twenty targets pass desktop and mobile DPR2 grid/detail checks, then eight binder layouts
each (2×2, 3×3, 4×4, 5×5 in both reading orders): 320 target/layout checks in total, with no
HTTP/page errors or horizontal overflow. All three accepted sources and their scope labels are
correct; seventeen placeholders remain explicit. Selected image sizes meet displayed demand
within the available full-source limit. Every final full-size WebP was also visually inspected.

The local, allowlist-verified package contains 2720 files / 206292 KB. All 2708 non-Markdown
files match the generated source bytes; both SQLite databases pass `quick_check`. The package
is a local acceptance artifact only. No deployment was run.

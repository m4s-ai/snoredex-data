<!-- doc: role=dated gallery research decisions; stage=history -->
# Gallery research, rounds 11–16

[Return to the gallery research index](README.md#round-records). Each section records what was known at the time. The linked packet contains its original inputs, source decisions and verification results. File names quoted in a round refer to that packet.

[Round 11](#round-11) · [Round 12](#round-12) · [Round 13](#round-13) · [Round 14](#round-14) · [Round 15](#round-15) · [Round 16](#round-16)

## Round 11

Packet: [targets.json](../issue-481-gallery-gap-11-20261116/targets.json) · [source-review.json](../issue-481-gallery-gap-11-20261116/source-review.json) · [validation.json](../issue-481-gallery-gap-11-20261116/validation.json).

All 20 frozen IDs received targeted image-source review on 2026-11-16. Round03/04 dead ends were not retried without a new lead. Cardmarket was not requested. The three API and direct seller image retrieval paths are fully logged in `retrieval-log.json`; per-target inspection and candidate disposition are in `source-review.json` and `candidate-manifest.json`.

The initial default network path failed DNS. A separate authorized public-read route retrieved 10 image files; the search-result leads returned only four plausible new physical fronts, with one below the effective-width threshold, one with an unreadable first-edition mark, and two held for finish/quality review. TCGdex produced English and French 600×825 renders for RR81; these are representative only and do not establish exact finish. eBay URLs for English RR81 and Japanese Pt2 070 returned 80×80 placeholders. Yahoo image endpoints returned HTTP 403; Okini returned HTTP 426. Parent verification accepts two sources as representative only: the French physical front (SPEC-0800) and English catalogue image (SPEC-0801). Eighteen targets remain image needs.

| Printing | Target | Round 11 disposition |
|---|---|---|
| `F0248-P01` | Japanese 001 Holo | Seller photo is full/sharp 900×1200; 1st-edition mark unreadable. Hold. |
| `F0086-P02` | German DF 10 Reverse | New search found German regular holo, not target finish; no qualifying exact reverse image. |
| `F0087-P02` | Italian DF 10 Reverse | Found Italian regular holo, not target finish; no qualifying exact reverse image. |
| `F0101-P02` | Japanese DPBP#174 Unlimited | Tradera photo 675×900; complete face but ~550 effective px at narrow edge. Yahoo 403; Okini 426. |
| `F0091-P01` | Italian DP 37 non-holo | No exact-language photo; low-resolution English render retained. |
| `F0092-P01` | Spanish DP 37 non-holo | No exact-language photo; low-resolution English render retained. |
| `F0093-P01` | Portuguese DP 37 non-holo | SPEC-0056 shows text but stand covers bottom rim and effective width is near/below threshold. |
| `F0091-P02` | Italian DP 37 Reverse | No exact-language reverse photo; English regular render is wrong finish. |
| `F0090-P02` | German DP 37 Reverse | German regular image found, wrong finish; no exact reverse photo. |
| `F0089-P01` | French DP 37 non-holo | No exact face above the previously reviewed undersized scan. |
| `F0089-P02` | French DP 37 Reverse | No exact reverse photo; prior listing leads unchanged. |
| `—` | Korean BS2 30 non-holo | SPEC-0037 is 207×288 with face watermark; no improved physical image. |
| `F0098-P01` | Japanese DP-P 127 Holo | Physical photo 1111×1200 rejected: stand touches lower rim and text is soft. |
| `F0319-P01` | Italian RR 111 Holo | SPEC-0119 has small card face (~550 effective px); no exact Italian replacement found. |
| `F0099-P01` | Korean DP 006 Holo | SPEC-0440 is only 480×480 and card is behind holder; no better exact photo. |
| `F0301-P01` | Japanese Pt2 070 non-holo 1st Ed | eBay photo URLs are 80×80 placeholders; Yahoo URLs return 403. SPEC-0635 is Unlimited. |
| `F0312-P01` | English RR 81 non-holo | TCGdex 600×825 image accepted as representative SPEC-0801; eBay URL returned 80×80 placeholder. |
| `F0314-P01` | German RR 81 non-holo | Full face, but fine text is visibly soft at native size. Parent rejects gallery use; no finish inferred. |
| `F0315-P01` | Italian RR 81 non-holo | No exact-language photo found. |
| `F0313-P01` | French RR 81 non-holo | Physical image 698×920 has full sharp face; parent accepts as representative SPEC-0800. Finish remains unasserted; preferred over the alternative render. |

The two selected unchanged, GPS-free originals are retained in photo-repository commit
`6cd0977` (full SHA in `intake.json`). Seller listing page URLs were not established and
remain null. Neither primary image reference changes. No physical finish, language verdict,
owner decision, item identity or catalogue membership changes.

The French source corners (9,9), (689,9), (689,911), (9,911) map to 640×896 by bicubic
perspective sampling. The complete original border and corner background are retained; no
retouching, sharpening, replacement or enlargement. The English image keeps its 600×825
canvas. Both have WebPs at 240/480/full width, quality 90/method 6, Lanczos downscaling, and
360px palette PNG previews. `preparation.json` pins original and derivative hashes and geometry.
The parent inspected both native sources and every prepared full face. Luna performed source
research but reached its usage limit; preparation and filing used the documented parent fallback.
Local OCR was unavailable; text was read visually.

Round 11 is a bounded source review, not proof that the eighteen unresolved images cannot be
found. Later rounds and whole-gallery acceptance #482 remain pending. No merge or publication.

### Verification

All 75 data rules, their negative tests and the complete regeneration pass. All 711 registered
original files match their hashes and carry no GPS. All 106 general browser checks pass.
The twenty frozen targets pass desktop/mobile DPR2 grid and detail checks plus eight binder
layouts per view (320 target/layout checks): correct representative source labels, eighteen
placeholders, adequate selected image sizes within full-source limits, no overflow or HTTP/page
errors. Both final full-size WebPs were independently inspected. A transient local-server
connection reset during browser navigation did not affect any assertion; the suite exited zero.

The local allowlist-verified package contains 2728 files / 207111 KB. All 2716 non-Markdown
files match built source bytes and both SQLite files pass `quick_check`. Cumulative scope vs
main `c3a5f156` is eleven new assets, twenty-two gallery associations, three primary image
references, two source-link additions and SPEC-0796–0801. All other canonical source records
are preserved. Main 2.2.0 schema changes remain integrated. This is not whole-gallery acceptance.

## Round 12

Packet: [targets.json](../issue-481-gallery-gap-12-20261116/targets.json) · [source-review.json](../issue-481-gallery-gap-12-20261116/source-review.json) · [accepted.json](../issue-481-gallery-gap-12-20261116/accepted.json) · [validation.json](../issue-481-gallery-gap-12-20261116/validation.json).

All twenty stable target IDs are fixed in `targets.json`. Fifteen gallery associations are
prepared: three exact physical photographs and twelve representative associations. Five
targets retain explicit image needs. This round changes no language/finish verdict, owner
decision, printing identity or catalogue membership.

| Sources | Result |
| --- | --- |
| SPEC-0802, German CL 33/95 | Two representative finish associations. |
| SPEC-0803, English BCR 109/149 | Two representative finish associations. |
| SPEC-0804, English CL 33/95 | Two representative associations for regular Non-Holo/Reverse only. |
| SPEC-0805, Spanish BCR 109/149 | One representative association. |
| SPEC-0806, Italian BCR 109/149 | Two representative finish associations. |
| SPEC-0807, Portuguese BCR 109/149 | One representative association. |
| SPEC-0808, Japanese LL 028/040 | Exact complete physical front; visible star foil in artwork. |
| SPEC-0809, German RR 81/111 | Exact complete physical front; visible foil bands across rules text. |
| SPEC-0810, Italian CL 33/95 | Exact reverse front, clearer artwork than glare-obscured SPEC-0106. |
| Existing SPEC-0800/0801 | Reused for French/English RR 81 reverse targets as representative only. |

The remaining five targets are English CL Prerelease and Staff, Italian CL Non-Holo and both
French CL finishes. Generic unstamped images are not substituted for the two stamp targets.
Actual stamped sources are only 205–388px wide. The Italian reverse photo is not substituted
for its non-holo sibling. The new French catalogue sources either show English text or are
below the 600px floor. Their concrete needs and attempted routes remain in `source-review.json`.
No failed retrieval or missing source establishes absence.

Retained sources were checked first. Owner-supplied Italian BCR SPEC-0068 cuts off the bottom
of the card. Italian CL SPEC-0106 has strong glare across the artwork; its new exact replacement
retains the artwork and perimeter. Japanese LL SPEC-0203 is 255×361. A new 751×1048 official
Japanese image was also inspected, but the qualifying physical photo has source priority.
Only the three exact associations replace primary image references; representative assignments
keep their previous primaries. Existing accepted gallery files are unchanged.

The nine original files are reserved in photo-repository commit
`24aea1e508dceaedca75622167ba3816d149e2c0`. Six catalogue PNGs and the Japanese JPEG are filed
unchanged. The German and Italian original WebPs are retained under `originals/`; full native
PNG decodes are filed in the photo repository. `sources.json` pins native and PNG hashes,
decoder/version and exact RGBA pixel equality. All sources and filed files have no GPS.
Seller listing URLs are retained; catalogue image addresses do not invent listing pages.

Luna medium prepared and filed the images. The parent independently inspected every source
and final full WebP and reconstructed every native/face RGB canvas, homography corner mapping,
all 27 WebP encodings and all nine palette PNG encodings (`parent-verification.json`). Local
OCR was unavailable; printed identity was read visually. The photo corner coordinates and
inverse transforms are in `preparation.json`: Japanese 600×840, German 700×980 and Italian
600×840. Catalogue faces keep their full 600×825 canvases. The WebPs are 240/480/full width,
quality 90/method 6, with Lanczos downscaling; perspective sampling is bicubic. Previews are
360px median-cut palette PNGs with Floyd–Steinberg dither and original ICC where present.
No retouching, sharpening, background replacement or enlargement.

All 75 data rules and all 720 registered original hashes/GPS checks passed after integration.
Full regeneration, 106 browser checks and targeted desktop/mobile-DPR2 acceptance passed.
All twenty targets passed grid/detail and eight binder layouts per view; five explicit placeholders remain.
The combined delivery checks all 732 registered originals. The local artifact has 2812 files,
214433 KB; 2800 non-Markdown source files match byte-for-byte and both SQLite quick checks pass.
`validation.json` records this snapshot.
Later rounds and whole-gallery acceptance #482 remain open. No merge or publication.

## Round 13

Packet: [targets.json](../issue-481-gallery-gap-13-20261116/targets.json) · [source-review.json](../issue-481-gallery-gap-13-20261116/source-review.json) · [accepted.json](../issue-481-gallery-gap-13-20261116/accepted.json) · [validation.json](../issue-481-gallery-gap-13-20261116/validation.json).

The twenty fixed target IDs cover localized BCR 109/149, PLS 101/135, KSS 26/39 and Japanese
BW7 055/070 First Edition. All twenty now have integrated representative catalogue images. No physical finish is inferred from any catalogue image.
Finish siblings keep distinct item IDs and representative labels. Source priority and per-target
identity are recorded in `source-review.json`.

Eleven new TCGdex originals and one official Japanese image were prepared. Spanish BCR uses
the source and derivatives already filed as SPEC-0805 in round 12. Each catalogue image matches
the visible language, name and full collector number. The Japanese official source is 744×1039
and visibly prints the 1EDITION mark at lower left. It is representative, not a physical-copy
claim. Owner-supplied SPEC-0583 has only about 425 effective card pixels; SPEC-0197 is 255px.
SPEC-0572/0637/0638 are visibly Unlimited and are not substituted for the first-edition target.
New seller routes were checked directly and in a normal Chromium browser; Carousell remained
403 and Yahoo showed its regional-access notice. No login or challenge bypass was attempted.
No image inspection is claimed for unavailable bytes. The independent publisher image is usable.

The parent inspected all twelve new final faces and independently reconstructed source RGB,
all 39 WebP encodings and thirteen palette PNG encodings including the reused source.
An initial preparation-metadata error repeated the last source hash for ten CAT entries;
it was corrected against each frozen source and actual bytes before any intake or integration.
The image files were unchanged. The final independent check passes for every source and output,
including the SPEC-0805 preview path after its round-12 filing rename. `parent-verification.json`
records the successful checks. A preparer's matching output hash alone was not treated as proof.

All original canvases are retained: 600×825 for TCGdex and 744×1039 for the official Japanese
image. WebPs use 240/480/full width, quality 90/method 6; downscales use Lanczos. The 360px
previews are median-cut palette PNGs with Floyd–Steinberg dither and source ICC where present.
No crop, retouching, sharpening or enlargement. Local OCR was unavailable; text was read visually.

The twelve originals are reserved in photo commit `ce6c3b4b9aedd4ce746cc6c156f8713e6ce3ac45`
as SPEC-0811–0822. SPEC-0805 is reused without a duplicate original. All 75 data rules,
732 original hashes/GPS checks, full regeneration and 106 browser checks passed. Each of the
twenty targets passed desktop/mobile-DPR2 grid/detail and eight binder layouts per view.
The local artifact has 2812 files, 214433 KB; 2800 non-Markdown source files match and both
SQLite quick checks pass. `validation.json` retains the delivery results.

This is a bounded round, not whole-gallery acceptance. Language/finish verdicts, owner decisions,
item identity and catalogue membership are unchanged. Later rounds and #482 remain open.
No merge or publication.

## Round 14

Packet: [targets.json](../issue-481-gallery-gap-14-20261116/targets.json) · [source-review.json](../issue-481-gallery-gap-14-20261116/source-review.json) · [accepted.json](../issue-481-gallery-gap-14-20261116/accepted.json) · [validation.json](../issue-481-gallery-gap-14-20261116/validation.json).

Nineteen of the twenty frozen targets receive gallery images: two exact owner-confirmed Russian
Non-Holo photos and seventeen representative associations. Portuguese GEN58/83 remains an explicit
image need. The retained face is below 600 px; two new Portuguese-labelled pages show English cards,
and the concrete MercadoLivre lead remains inaccessible after direct and normal-browser checks.
No missing source is an absence finding. The Japanese XY2 photo visibly has an empty edition
position; the official Japanese 20th render matches047/072. The XY2 official First Edition image
was rejected for the Unlimited target. Renders and the Japanese photo establish no physical finish.

The owner supplied four originals. Their Russian26/39, plain80/106 and plain118/162 photographs
have the owner's explicit Non-Holo determination dated2026-11-17, recorded inside physicalObservation
as ownerAttestedFields/ownerAttestedAt. This is an owner determination for those supplied photographs,
not a general rule that no reflection means Non-Holo. Physical ownership remains unestablished.
The reverse80/106 photograph visibly shows rainbow bands and the colorless type-symbol pattern.
Its clearer700 px standalone face replaces the softer626 px SPEC-0051 binder crop. The supplied plain
BKT118/162 photo is retained and cited as SPEC-0837, while its existing sharper1200 px SPEC-0047 gallery
photo is preserved. The supplement is separate from the twenty frozen targets and adds no new gap.
No same-card link is inferred between distinct photographs.

Fifteen originals are reserved as SPEC-0823–0837 in photo commit
67480f08c96697e8b47acb2f2b0be21a0e49cf1a; all unchanged, hash-verified and withoutGPS.
The main preparation has thirteen sources and the supplement two. The parent independently
reconstructed all 45 WebP and 15 palettePNG encodings and inspected every final face. Geometries,
source pixels and output hashes are retained in preparation.json and owner-photo-supplement.json.
Photos are700×980, except Japanese XY2 at660×924; catalogue/publisher faces keep full canvases.
WebPs240/480/full use quality90/method6 and Lanczos downsizing; perspective sampling is bicubic;
360 px previews use median-cut palettePNG with Floyd–Steinberg dither. No enhancement or enlargement.
The BKT supplement derivatives remain ignored staging because the existing gallery is better.

Local OCR was unavailable; identity was read visually. Claims, owner decisions, item identities and
catalogue membership are unchanged. Browser/artifact delivery results are retained in validation.json
for this snapshot. Later rounds and whole-gallery acceptance #482 remain open. No merge or publication.

Full regeneration, all 75 rules and negative cases, all 756 original hashes/GPS checks and
106 browser checks passed. Every frozen target passed desktop/mobile-DPR2 grid/detail and
eight binder layouts per view. The two supplemental cards passed the same checks. Local artifact:
2904 files, 222410 KB; 2892 non-Markdown source-byte matches, both SQLite quick checks passed.

## Round 15

Packet: [targets.json](../issue-481-gallery-gap-15-20261116/targets.json) · [source-review.json](../issue-481-gallery-gap-15-20261116/source-review.json) · [accepted.json](../issue-481-gallery-gap-15-20261116/accepted.json) · [validation.json](../issue-481-gallery-gap-15-20261116/validation.json).

Sixteen of twenty frozen targets receive images: one exact Russian BKT118/162 reverse photograph
and fifteen representative associations. Four concrete needs remain: Korean 20th047/071,
Spanish GEN58/83 in both finishes, and the English Build-A-Bear FLF80 stamp. An unstamped catalogue
image is not substituted. New stamped VGMX405 px, retained255 px, Korean343 px, SpanishWikiDex512 px
and Pokexperto245 px faces are below 600 px. The Spanish512 px image duplicatesSPEC-0131 bytes;
SPEC-0674 has a watermark over the card. Pokecardex offers a French image. The new eBay offer
remains403 through direct and normal-browser access. These limitations do not establish absence.

The owner-uploaded Russian original is2880×3840 and visibly shows the colorless type-symbol
background and rainbow reflection outside the artwork. Its full card face is rectified to1200×1680
using the recorded four corners. It is exact reverse-holo evidence; physical ownership was not
stated. ItalianGEN uses existingSPEC-0409 without duplicating its original or changing its registry
record. The new800×1120 crop represents both finishes without asserting physical finish. Its360 px
preview replaces a coarse full-photo thumbnail; the existing asset and primary reference stay intact.
The official Japanese149/XY-P image visibly carries the red丸美屋 mark and matches the target;
its748×1044 render is representative only. The retained owner-supplied face was onlyabout 530 px.

Nine originals are filed as SPEC-0838–0846 in photo commit
c537e6e5004f06238d9137c951c406955a47b043; byte/GPS checks passed. The parent independently
reconstructed all 10 selected native faces,30 WebPs and10 palettePNGs and inspected every final face.
Seven localized catalogue images retain full600×825 canvases. WebPs240/480/full use quality90/method6,
Lanczos downsizing andbicubic perspective sampling;360 px median-cut palettePNG previews retain
source ICC where present. No retouching, sharpening or enlargement. Local OCR was unavailable;
printed identity was read visually. Source priority, per-target decisions and concrete needs are
recorded in source-review.json; parent-verification.json retains the independent pixel checks.

Claims, owner decisions, printing identities and catalogue membership are unchanged. Delivery
results are recorded in validation.json for this snapshot. Later rounds and whole-gallery acceptance
#482 remain open. No merge or publication.

Full regeneration, all 75 rules and negative cases, all 756 original hashes/GPS checks and
106 browser checks passed. Every frozen target passed desktop/mobile-DPR2 grid/detail and
eight binder layouts per view. The two supplemental cards passed the same checks. Local artifact:
2904 files, 222410 KB; 2892 non-Markdown source-byte matches, both SQLite quick checks passed.

A subsequent full-width policy audit caught three premature600px full renditions. The staged
follow-up restores SPEC-0409 to800×1120, SPEC-0845 to1200×1680 and SPEC-0846 to748×1044.
The original bytes,240/480 renditions and previews remain unchanged. Independent reconstruction
passes; browser/artifact acceptance for this follow-up passed with round16 (see its validation.json).

## Round 16

Packet: [targets.json](../issue-481-gallery-gap-16-20261116/targets.json) · [source-review.json](../issue-481-gallery-gap-16-20261116/source-review.json) · [accepted.json](../issue-481-gallery-gap-16-20261116/accepted.json) · [validation.json](../issue-481-gallery-gap-16-20261116/validation.json).

Fifteen of twenty frozen targets have integrated representative images. Seven localized catalogue
sources and two Japanese publisher images are filed as SPEC-0847–0855 in photo commit
515f2713bbf989523c26efcf58e5362214b1ed05. German BKT118 reuses SPEC-0838 and its unchanged
derivatives from round 15. No original is duplicated. All ten sources and all thirty WebP / ten
palettePNG encodings were independently reconstructed by the parent, and all final faces were
visually inspected. Catalogue faces retain 600×825 canvases; Japanese publisher sources retain
748×1044. WebPs 240/480/full use quality 90/method 6 and Lanczos resizing; previews are 360px
median-cut palettePNGs with Floyd–Steinberg dither. No retouching, sharpening or enlargement.
Local OCR was unavailable; identity was read visually.

The publisher XY10 image visibly carries 1EDITION and fills only the first-edition target.
Unlimited SPEC-0642 is 356px; the owner-supplied SPEC-0589 first-edition photo has onlyabout 550px
of card width, and SPEC-0104 is partial with a memory overlay. The Japanese GX publisher image
visibly prints 001/SM-P, PROMO and regulation A. Neither render establishes physical finish.

Five image needs remain: Japanese XY10 Unlimited and German/French/Italian/Spanish standard-size
SM05. Known jumbo photographs are not substituted for standard-size items. SPEC-0645 is visibly
jumbo beside a standard card back; SPEC-0646 is positively linked to it through sameCardAs.
SPEC-0653/0654 are also jumbo size-comparison photos. Newly fetched German/French URLs duplicate
those originals, so no new ids are assigned. Spanish SPEC-0655 is a jumbo video frame with
onlyabout 520px effective face width; Italian SPEC-0657 is an incomplete box frame. The new
German shop photo has a stand covering the lower rim. French Pokecardex offers 444×620 pixels;
the classless image is403. Official localized pages return security interstitials; normal browsers
expose no card images. The new Italian listing remains403; the Spanish database is unavailable
through direct and normal-browser routes. No login/challenge bypass or Cardmarket request.
Concrete per-target needs and source attempts are retained; none establishes absence.

The full-width follow-up from round 15 restores three over-downscaled renditions to their native
face widths: SPEC-0409 at 800×1120, SPEC-0845 at 1200×1680 and SPEC-0846 at 748×1044.
The two smaller WebPs, previews and all original bytes are unchanged. The parent now explicitly
asserts that every full rendition retains min(native face width, 1200), in addition to pixel and
encoding reconstruction. Browser and delivery results are retained in validation.json for this snapshot.

Language/finish verdicts, owner decisions, item ids and catalogue membership are unchanged.
Later rounds and whole-gallery acceptance #482 remain open. No merge or publication.

Full regeneration, 75 rules and negative cases, 765 original hashes/GPS checks and 106 browser checks
passed. All twenty round 16 targets and all twenty round 15 follow-up targets passed desktop/mobile-DPR2
grid/detail and eight binder layouts per view. Local artifact: 2940 files, 226508 KB; 2928 non-Markdown
source-byte matches and both SQLite quick checks passed. All 55 source-preparation instances across
rounds 12–16 now meet the native-full-width rule. Later rounds and full-gallery acceptance remain open.

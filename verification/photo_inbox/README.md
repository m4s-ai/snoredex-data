<!-- doc: role=private photo inbox for owner phone uploads (#626, #639, #641, #646); stage=task -->

# Private Snoredex photo inbox

A small LAN service where the owner hands in their own photos from the phone: the iPhone's DNG
(ProRAW) or JPEG. Every photo here is the owner's own; images found elsewhere go through the regular
specimen intake, never through this inbox. An upload keeps the original bytes, including GPS, in a private folder outside every Git checkout. Each photo becomes a
job folder named by the SHA-256 of its bytes, holding `photo.dng` or `photo.jpg` and `job.json` with
`ownPhoto`, the file name, the hash, `receivedAt`, and once described `specimenHint`, `note` and
`describedAt`. A job is its bytes: uploading the same photo again, described or not, is the same
job.


Start in **Hochladen**, choose the exact printing in **Fotos** and approve its corners before filing.
**Übersicht** shows progress. In **Posts**, review the image and caption before you schedule or publish.
For installation, API endpoints, nightly runs and tests, see [Operations](OPERATIONS.md).
For the photo-package commands and stable links, see the [publishing guide](PUBLISHING.md).

## Upload and identify a photo

The German page (`templates/index.html`, `static/`) has seven
tabs instead of one long page: Hochladen, Fotos, Übersicht, Posts, Läufe, Statistik and Papierkorb.
On a phone the tab bar sits at the bottom with an icon and a label, each tab at least 44 × 44 CSS
px. From 48rem upward it moves beside the title, in a second row where seven do not fit. The tabs
follow the WAI-ARIA tabs pattern: automatic activation, arrow keys, Home and End, one tab stop. Each
tab has a hash (`#fotos`) for reload, back and links; the hash never equals the panel's id, so the
browser neither scrolls nor focuses on load. Badges on the tabs count the photos without details,
the drafts ready for Instagram, the waiting, running and failed intake runs and the trashed ones.
The layout follows WCAG 2.2 target sizes and impeccable.style guidance: 17 px body text at 1.5 line
height, flat lists with dividers instead of nested cards, a visible focus outline, and no motion.

Upload and card assignment are separate (owner decision, 2026-11-23). Hochladen takes any number of
photos at once, without details, and sends them one by one with progress and a result per file; a
bad file does not stop the rest. Fotos lists every job, newest first, with a preview (a DNG shows
its embedded full-size preview), a link to a large view, its state ("ohne Angabe", "beschrieben" or
"übernommen als SPEC-nnnn") and a form for the SPEC number, a short note or the exact printing
picked from the catalogue (`itemId`), checked as the single upload always checked them. A printing
is picked by its label, which names everything that tells variants apart (foil pattern, markings, a
size other than standard) and carries the `itemId` where two printings would still read the same.
The label also names the distribution (for example Prerelease), separately from the visible stamp
text, so a set-logo stamp remains identifiable as a Prerelease printing.
Its views show all jobs, those without details, the unclassified ones (no printing yet) and those
already filed. Saving writes `job.json` at once; a description can be corrected, the photo never
changes. Previews are cached beside the job as `preview-400.jpg` and `preview-1600.jpg`, upright and
without Exif. There is no access code (owner decision, 2026-11-23): the service is reachable only in
the home network.

## Approve the card corners

A job with a printing gets "Ecken festlegen". The inbox suggests the card
corners with `corners.py`: long straight edges paired into quads of the card's shape, without a
trained model (OpenCV and NumPy; measured in #655, within about 1 % of the card width for one card
on a dark backdrop). The suggestion is cached beside the job as `corners-suggested.json`. With
several cards on the photo the owner taps the right one; with none found, a card-shaped frame in the
middle is the start. The owner drags the four handles on the photo, at least 44 × 44 px, with a
loupe beside the corner under the thumb, or moves them with the arrow keys (Shift for large steps),
and sees the post's title image those corners make. "Ecken freigeben" writes `corners` (four `[x,
y]` pairs, clockwise from top left in the upright full-size photo, the coordinates intake uses) and
`cornersApprovedAt` into `job.json`. The corners must lie inside the photo, run clockwise and frame
a card at least 600 px wide, as the gallery needs. Another printing drops the approval; a filed job
keeps its corners in the catalogue. Without OpenCV the inbox suggests nothing and the owner drags
from the middle.

**Agent corners (#710).** On the stand photos the edge search frames the stand or the backdrop
instead of the card. Measured on 28 owner approvals on 28.11.2026, it hit none of 16 stand photos.
So an agent working from its app suggests the corners: Claude, or ChatGPT/Codex. No API key is
involved (owner, 28.11.2026). Following `.agents/skills/snoredex-inbox-corners`, the agent fetches
the waiting photos with `agent_corners.py pending`. It reads each card's corners off a per-cent grid
and sends them with `agent_corners.py submit`. `corners.refine` snaps each side to the card's edge,
searching only within 7 % of the card width of the agent's side, on a slightly blurred image so a
woven backdrop's texture does not win. A side keeps the agent's line when fewer than half its
cross-sections agree on an edge, or when the edge turns more than about six degrees against it.
Measured on the 28 owner approvals, frames off by up to 6 % land within 2 % of the card width in 22
of 28. On the first live batch, Claude's readings from four-photo sheets were up to 6 % off at the
bottom edge. The frame is stored as `corners-agent.json` with the agent's name. The editor starts
from it and says "Von <Agent> vorgeschlagen". The inbox's own suggestions stay a choice beside it.
Approving stays the owner's.

The printing is suggested the same way (#710). Following `.agents/skills/snoredex-inbox-items`, the
agent fetches the photos without a printing with `agent_items.py pending`, reads the card, looks up
the catalogue's candidates with `agent_items.py find` and sends one to five itemIds, the best first,
with what it read, by `agent_items.py submit`. The suggestion is stored as `item-agent.json`. The
photo then shows "Von <Agent> vorgeschlagen" with the reading and one button per candidate. The
field is never prefilled, so saving a note cannot assign a suggestion unseen: a pick fills the field
and only "Speichern" assigns it. The photos tab's view "Druck von KI vorgeschlagen" lists these
photos and the tab's count includes them.

**Number check (#658).** On approval the inbox reads the collector number from the bottom of the
card face those corners frame, with Tesseract offline (`number_check.py`: two readings, grey and
binarized, in the printing's language and English), and stores `numberCheck` (`result`, `expected`,
`read`, `itemId`, `checkedAt`) in `job.json`. It is a guard, never evidence. A number that
contradicts the printing (`mismatch`, e.g. read `067/080` for `066/080`) shows on the job and stops
intake until the owner corrects the printing or presses "Zuordnung stimmt trotzdem"
(`numberConfirmedAt`). A number it cannot read (`unreadable`), or no Tesseract at all
(`unavailable`), stops nothing. A new frame is read again and needs a new confirmation; another
printing drops the check. It cannot tell apart variants with the same number, and it does not check
the set code (read in only 18 % in #655). On the Homelab the container needs `tesseract-ocr` with
the language packs of the collection (`tesseract-ocr-jpn`, `-deu`, `-chi-sim`, `-kor`, `-fra`,
`-ita`, `-spa`, `-ind`, …); `TESSERACT` names another binary.

**Duplicate photo (2026-12-11).** When the assigned printing already shows one of the owner's own
photos, the job shows a "Doppelt" warning with that photo (`ownerPhotoOf`). Detection is by printing,
not by image bytes, so a second shot of the same card is caught. Intake waits until the owner chooses
"Altes Foto ersetzen" or "Nur als Beleg ablegen". The choice is stored as `ownerPhoto` (`decision`,
`specimen`, `decidedAt`) in `job.json`. It holds only against the photo it was made for, and another
printing drops it. "Übernehmen" freezes the choice with the approval. "Ersetzen" makes the new photo
the printing's image. While the old photo is not posted yet, the new photo also replaces it in the
Instagram draft. The short link stays the printing's. A post of the old photo that is planned or under way blocks the
replacement until it is cancelled in the Posts tab, so the card is not posted twice. "Nur als Beleg" files the new photo as a further
piece of evidence, as before (D03). Each printing still has exactly one post.

## Restore or delete a photo

A job that has not been filed as a specimen can be moved to
the trash after a confirmation. The trash is the folder `.trash` inside the data folder: intake
reads only job folders named by their hash, so it never sees it. A trashed job can be restored, or
deleted for good at once after a second confirmation; after 30 days it is deleted for good on its
own, at the next start or hourly sweep. A filed job is never lost here: its archive copy is already in the public photo archive, and
taking back a SPEC is a catalogue change. The same check guards all three ways a job goes: into the
trash, for good from it, and the 30-day sweep. A job intake files after it was trashed stays there
until it is restored. Each check reads the checkout as it is at that moment. Uploading a deleted
photo again makes it a new job. Deleting needs the catalogue (below); without it the inbox cannot
tell whether a photo was filed, so it neither deletes nor empties the trash.

## Track a printing through the inbox

With `--repo` pointing at a checkout of snoredex-data `main`, the page lists
every active printing with the furthest stage its own photo has reached: no own photo, uploaded and
assigned (a job names its `itemId`), filed (an owner specimen is the printing's image on `main`),
online (the published site's catalogue shows that image), ready for Instagram (a verified short link
in `data/social.json`) and posted (an Instagram permalink). A job counts as filed as SPEC-nnnn when
`derive.py` makes exactly that specimen's archived photograph from it. A successful hash is cached
beside the job as `archive.sha256`; a failed derivation is not cached and is tried again. A filed
job takes its SPEC number and its printing from the checkout into `job.json` (owner decision,
2026-11-24), again whenever the checkout reassigns them: the printing whose image that specimen is,
else the one printing its citations name; a specimen cited by several printings leaves the job's own
pick. Views show the printings with an owner photo, those without and every
printing, with a stage filter, a search, the count per stage and statistics by language or set, all
counted from the same rows. The published catalogue is re-read every ten minutes; when the site
cannot be read, the online status is unknown until a refresh succeeds. The statistics label
that count as unknown. Recorded short links and posts keep their own stages. The overview writes nothing to the
repository, the photo archive or the site. Keep the checkout current (`git pull` on `main`).

## Prepare and publish a post

With `--photos` pointing at a checkout of
snoredex-photos, the Posts tab lists every printing with a verified short link in
`data/social.json`. Opening one ("Entwurf öffnen") shows its draft: the post image, caption, alt
text, the open points before posting, and links to the card page, the short link and the image file.
The checkout's own `instagram_package.py` builds each draft from that checkout, with the cover
corners stored in `postCorners`, into `.drafts` inside the data folder (#678):
- **The list starts no exporter.** A draft is built when it is opened, and the list shows the drafts
  already built for their current inputs.
- **One draft per fingerprint.** `instagram_package.py SPEC --fingerprint` hashes what the draft is
  made of: its photographs' SHA-256, the printing's record, its set edition, local set and
  localization, the share row (short link, corners, carousel), every module of the checkout the
  exporter loads (`gallery_prepare.py` for the cover included) and Pillow's version. A change to
  another printing rebuilds nothing; a change to this one, or a pulled fix to the cover (#691),
  rebuilds it once it is opened. The inbox asks for the fingerprint again only after the catalogue
  files or the code changed.
- **No unseen approval.** An order names the draft version the owner saw; a draft that changed since
  is refused with 409. An order keeps the images, caption and alt texts it froze.

Keep the photo checkout current (`git pull`), like the catalogue. A carousel shows every image in
order, each with its own alt text.

**Post planner.** The Posts tab has a monthly calendar with marked posting days and an agenda,
sorted by due time, with previews. Clicking a day filters that agenda; clicking an agenda entry
opens its frozen post. Month arrows and “Heute” navigate the calendar. The draft view shows one
post at a time: a large image on the left and its fields on the right on desktop, stacked on a
phone. Previous/next buttons, the left/right arrow keys and a horizontal swipe on the image browse
the selected view. Arrow keys keep their normal behaviour in input fields, the calendar and the tab
bar; modified shortcuts are left to the browser. Opening an unbuilt draft still requires
“Entwurf öffnen”. A catalogue preview starts no exporter. Edits to
the day, time and selected accounts survive browsing within the page. A new scheduling form defaults
to today in Germany, or the calendar day after the last pending post if that is later, with 20:00
as before. Calendar arithmetic follows Europe/Berlin, including month/year and daylight-saving
boundaries; a past time still requires correction before scheduling. These suggestions never
schedule a post by themselves.

**Posting (#646, owner decisions 2026-11-24).** With `--uploader` pointing at the owner's upload
service and its key in the environment variable `UPLOADER_KEY` (never in a file, the repository or a
log), each draft offers the SnoreDex accounts on Instagram, Facebook and Threads, all preselected,
and a time; the uploader's other accounts never appear and cannot be posted to (owner decision
2026-11-25). The list shows at once; an opened draft's send form follows when the uploader names the
accounts. Only the owner's click posts: "Jetzt posten" at once after a confirmation, "Einplanen"
at the chosen time without an extra confirmation. The order freezes the draft the owner saw in
`.posts/<SPEC>/` inside the data folder, so a later catalogue change never alters it; a draft that changed since the page loaded is
refused. A queue thread sends every due order: it uploads the images to the uploader, which serves
them to Meta under an unguessable URL, and starts one job per account. Orders live on disk, so a
scheduled post survives a restart. Every job carries a `clientRef` the uploader deduplicates on, so
a restart between sending and recording never posts twice. The page shows each account's state and
permalink. The Posts tab and the overview show “Teilweise veröffentlicht” after the first successful
target, then “gepostet” once all selected targets have published. Partial posts stay under “Offen”
in the Posts tab. Every post with a target still to go is listed above the Posts tab with its time
and accounts, soonest first, carries the badge “eingeplant” (“wird gesendet” once due), comes first
in each view it belongs to and has a view “Eingeplant” of its own. A job that failed before
publishing shows its reason and can be sent again, as a new attempt. A planned order can be taken
back until it goes; a sent post cannot. When a filed photo is moved to another printing (the owner tells an agent, who changes the records on `main`), the queue withdraws that photo's planned order that was never sent, so the old printing's caption and link never go out; the post is then prepared again for the new printing once it has its short link. In an order already sent to some accounts, the others are held with a note that the post needs a fresh approval; a send that had started is only matched to its job, and a published post keeps its link. While the catalogue cannot be read, no account is sent for the first time or again (#1469). One order per draft. The queue touches only accounts still
to send or still running: a published or failed one costs no call to the uploader and no write, and
an order is written only when one of its accounts changed. An `order.json` that cannot be read is
logged under its SPEC and shown at its own post; the other orders go on (#676).

Uploader failures include the HTTP method and API path, for example
`Uploader POST /api/v1/media: HTTP 404` (#741). JSON error details remain visible;
HTML error pages, request bodies and the API key are not copied into that message.

## Record published links

With the intake runner enabled, its worker checks published
orders after each intake run and otherwise once a minute. It gathers their links by printing and
platform (`instagramPosts`, `facebookPosts`, `threadsPosts`), freezes a batch in
`.work/permalinks/intake-run.json`, and imports it in the runner's own checkout. The mounted
catalogue checkout stays read-only. It validates the complete result before replacing `social.json`,
runs `regen.py --base origin/main`, commits, audits the final head at the shared push boundary, and opens or reuses a data PR through the same branch
and exact-head required-check guards as intake. A failed or still-running target contributes no
link; a broken order is logged under its SPEC and the others go on. Repeated links are added only
once.

A restart or lost response resumes the saved batch and its PR. Targets published meanwhile join the
next batch. Once the unchanged batch is on main, subsequent checks make no Git/API call or write.
Errors and the PR number/head remain beside the batch; a failure is retried on the next worker turn.
This starts no post and no immediate Pages run. It marks merged links for the next common nightly
deployment (D06, #679). `sync` brings them into the inbox sooner. Their public data, short-link
target and preview are reconciled after the common deployment. The phone/test-account acceptance in
#646 remains separate.

Without a runner, the existing local import from the data folder or its read-only share is available
for an authorized data PR (AGENTS.md):

```console
python verification/photo_inbox/permalinks.py I:\
```

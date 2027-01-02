<!-- doc: role=private inbox operations, API and verification; stage=development -->
# Operating the photo inbox

For the owner’s upload, assignment and posting steps, see the [inbox guide](README.md).
Run commands from the data repository root. Start with [local startup](#run) or
[Homelab deployment](#container-on-the-homelab). For recovery and scheduled jobs, see
[intake runs](#intake-run-on-the-homelab-659) and [verification](#check).

A nightly run skips unreadable job records and writes the short job identifier and error class to
the service log. The page's lists leave such a record out and name it above the list, in the trash too, and the
inbox still starts. The files are left in place for operator inspection. If the round itself aborts,
the next scheduled round still runs. After an interruption while queuing a batch, the inbox's restart
carries persisted queued/running jobs on with their saved approvals and checkpoints. Avoid editing approvals or replaying external steps by hand.

## How the inbox works

The owner's steps are in the [inbox guide](README.md); this is how each of them works. The page's colours,
mark and wording follow the [style guide](../../STYLEGUIDE.md).

### The job

A small LAN service where the owner hands in their own photos from the phone: the iPhone's DNG
(ProRAW) or JPEG. Every photo here is the owner's own; images found elsewhere go through the regular
specimen intake, never through this inbox. An upload keeps the original bytes, including GPS, in a private folder outside every Git checkout. Each photo becomes a
job folder named by the SHA-256 of its bytes, holding `photo.dng` or `photo.jpg` and `job.json` with
`ownPhoto`, the file name, the hash, `receivedAt`, and once described `specimenHint`, `note` and
`describedAt`. A job is its bytes: uploading the same photo again, described or not, is the same
job.

### Jobs, tabs and descriptions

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
bad file does not stop the rest. Each line shows the ending of the photo's real format, read from its
first bytes before the upload, because an iPhone can name a DNG `.jpeg`.
Fotos lists every job, newest first, with a preview (a DNG shows
its embedded full-size preview), a link to a large view, its state ("ohne Angabe", "beschrieben" or
"übernommen als SPEC-nnnn") and a form for the SPEC number, a short note or the exact printing
picked from the catalogue (`itemId`), checked as the single upload always checked them. A printing
is picked by its label, which names everything that tells variants apart (foil pattern, markings, a
size other than standard) and carries the `itemId` where two printings would still read the same.
The label also names the distribution (for example Prerelease), separately from the visible stamp
text, so a set-logo stamp remains identifiable as a Prerelease printing.
Its views show all jobs, those without details, the unclassified ones (no printing yet) and those
already filed. Saving writes `job.json` at once; a description can be corrected, the photo never
changes. The note stays in the inbox; intake never publishes it. An upload is refused while the data
volume has less than about 8 GB free: 2 GB for the records, the rest for uploads still arriving. Previews are cached beside the job as `preview-400.jpg` and `preview-1600.jpg`, upright and
without Exif. There is no access code (owner decision, 2026-11-23): the service is reachable only in
the home network. So that a website open in a browser at home cannot use it either, the inbox
answers only under an IP address, a name without a dot, a home name (`.local`, `.lan`, `.home.arpa`,
`.fritz.box`) or a name listed in `INBOX_HOSTS`, and refuses requests other websites send.

### Corners, suggested printings, number check and duplicates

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
a card at least 600 px wide: the gallery takes narrower faces only from pictures nobody can retake. Another printing drops the approval; a filed job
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
bottom edge. On a dark or holo border before a dark backdrop the snap takes the border's inner edge:
36 of 85 frames on 24.12.2026 came out too tight. So the agent checks the returned frame on the photo and sends
one that went wrong again with `--exact`, which keeps it as sent. The frame is stored as `corners-agent.json` with the agent's name; `GET /jobs` lists it as
`cornersAgent`. Under the photo the inbox shows the title image it makes, with "Ecken freigeben" for a
one-tap approval and "Ecken anpassen" for the editor (owner decision, 2026-12-21). After approval it
scrolls to the next photo with a waiting frame, unless the photo's intake is still blocked. "Groß
prüfen" opens the corner review (`static/corner-review.js`; owner, 2026-12-24): one waiting frame after
the other on a full screen without scrolling, its four corners magnified from `GET /jobs/<id>/closeup` with
lifted shadows, because a dark border on the dark backdrop cannot be judged on the small title image.
"Freigeben" shows the next frame at once; the approvals are saved one after the other behind it, and
two photos are loaded ahead. A number that does not match is asked there after the frame in view, a
frame the server refuses comes back with its reason, and a duplicate asks nothing. The
editor starts from the frame and says "Von <Agent> vorgeschlagen". The inbox's own suggestions stay a
choice beside it. Approving stays the owner's.

The printing is suggested the same way (#710). Following `.agents/skills/snoredex-inbox-items`, the
agent fetches the photos without a printing with `agent_items.py pending`, reads the card, looks up
the catalogue's candidates with `agent_items.py find` and sends one to five itemIds, the best first,
with what it read, by `agent_items.py submit`. The suggestion is stored as `item-agent.json`. The
photo then shows "Von <Agent> vorgeschlagen" with the reading and one card per candidate, with the
printing's picture. The owner's tap on a card saves that printing at once, focusing no field, and
scrolls to the next photo waiting for a suggestion (owner decision, 2026-12-20). The field is never
prefilled and the cards are no submit buttons, so "Speichern" or Enter never assigns a suggestion unseen. The photos tab's view "Druck von KI vorgeschlagen" lists these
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
photos (`ownerPhotoOf`), the job's state is "doppelt" and the photos tab lists it under the view of that
name. Detection is by printing, not by image bytes, so a second shot of the same card is caught. Nothing
asks for a choice without showing both photos (owner decision, 2026-12-24). Once the corners are approved,
"Alt und neu vergleichen" opens the comparison (`static/photo-compare.js`), one duplicate after the other:
the present photo from the checkout (`GET /jobs/<id>/owner-photo`) beside the new card face, cropped and
toned as the gallery would show it (`GET /jobs/<id>/face`, kept as `face-*.webp` beside the job). A tap
magnifies both at the same spot. Intake waits until the owner chooses "Neues nehmen" (`replace`) or "Altes
behalten" (`keep`); "Neues nehmen" stays closed while one of the photos cannot be shown. A saved choice always moves on to the next duplicate;
what still stops the intake of a chosen photo, such as a post being sent, is listed above the photos with a link to that post (`#post-SPEC-nnnn`). The choice is stored as `ownerPhoto` (`decision`,
`specimen`, `decidedAt`) in `job.json`. It holds only against the photo it was made for, and another
printing drops it. "Übernehmen" freezes the choice with the approval. "Neues nehmen" makes the new photo
the printing's image. While the old photo is not posted yet, the new photo also replaces it in the
Instagram draft. The short link stays the printing's. "Altes behalten" files the new photo as a further
piece of evidence, as before (D03). Each printing still has exactly one post.

**The old photo's post (owner decision, 2026-12-30; `swaps.py`).** The card is never posted twice, once with
each photo. The comparison says before the tap what happens to the post:

| Post of the old photo | "Neues nehmen" |
|---|---|
| planned | taken off the queue and planned again with the new photo, same time and accounts |
| failed on every account | taken off the queue; the post waits for the owner with the new photo |
| being sent, partly published | intake waits until every account has published |
| published | changes nothing: the post and its share row keep the old photo, the new one becomes the printing's image |

A planned order is held as `.posts/.swap-SPEC-nnnn` with a `swap.json` naming the new photo's job; the queue
reads `SPEC-*` only, so the old photo cannot go out. Every 30 seconds a round looks at the held orders. Once the
synced catalogue shows the new photo as filed from that job, the round builds its draft and orders it for the
held time and accounts: this order carries the owner's choice in the comparison, not a further click. A failure is
shown at the post and tried again after ten minutes. If the time passes first, nothing is sent and the post says
that it needs a new time. "Altes behalten", another printing or deleting the new photo puts the order back while
its time is still ahead. While a waiting photo replaces a picture, its old draft cannot be ordered.

**Keys (2026-12-24).** On a computer each button of the corner review and the comparison shows its key
(`data-key`, `static/hotkeys.js`). Photos tab: P opens the review, V the comparison. Review: Enter
approves, S skips, T shows the title image, R resets, 1 to 4 pick a corner for the arrow keys, J confirms
a number. After the last frame the comparison opens by itself when a duplicate was approved in that round. Comparison: A keeps the old photo, N takes the new one, S leaves it for later, Z magnifies and
the arrow keys move the detail. Esc closes. The key ? or
"Tastenübersicht" in the photos tab lists them all. No key acts while a field is being typed in.

### Trash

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

### Overview stages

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

### Drafts, planner and posting queue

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
at the chosen time without an extra confirmation, and "Neues nehmen" for a post already planned (see above). The order freezes the draft the owner saw in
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

### Recording published links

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
python apps/photo_inbox/permalinks.py I:\
```

## HTTP API

A JPEG is decoded completely. A DNG is checked at header level only (a TIFF whose first IFD carries
`DNGVersion`); the intake derives the cleaned public copy from it. Intake takes the described jobs.

| Request | Does |
|---|---|
| `GET /health` | 200 `{"ok": true}` while the data folder and the trash exist and the data folder is writable, else 503; the container's health check, which neither renders the page nor reads Git (#1477) |
| `GET /version` | the running code, the mounted checkouts, the tools and, under `sync`, whether the checkouts are kept current (#666, #681, #1799) |
| `POST /uploads` | one photo as `application/octet-stream`; 201 new, 200 already there |
| `GET /jobs` | every job, newest first |
| `GET /runs` | every intake run the jobs record, newest first, and the last nightly round (#685) |
| `POST /jobs/<id>/intake` | "Übernehmen": queues the job for the intake run, 202; 409 when it is not ready or already running, 503 without a runner |
| `GET /jobs/<id>/preview?size=400\|1600` | the cached preview JPEG |
| `POST /jobs/<id>` | JSON `{"specimen", "note", "itemId", "base"}`: saves the description; another printing drops approved corners. With `base` (`specimenHint`, `note`, `itemId` as the page showed them) only the changed fields are saved, and a field changed elsewhere meanwhile answers 409 (#1470) |
| `GET /jobs/<id>/corners` | the photo's upright size, the suggested card quads and the approved corners |
| `POST /jobs/<id>/corners` | JSON `{"corners"}`: approves them and reads the number; 400 without printing or for invalid corners, 409 when filed |
| `POST /jobs/<id>/corners/agent` | JSON `{"corners", "by"}`: an agent's frame as fractions of width and height, snapped to the card's edges and offered first; with `"exact": true` kept as sent; never an approval; 400 for an invalid frame or no name |
| `POST /jobs/<id>/item/agent` | JSON `{"candidates", "by", "reading"}`: one to five active itemIds, the best first, and what the agent read; shown beside the printing field, never an assignment; 400 for an invalid suggestion, 409 when the photo has a printing, 503 without catalogue |
| `POST /jobs/<id>/number` | the owner confirms the printing although the number read differs; 400 without a mismatch |
| `GET /jobs/<id>/closeup?box=x0,y0,x1,y1` | that part of the upright photo, at most 3200 px, shadows lifted, for the corner review; 400 outside the photo |
| `GET /jobs/<id>/cover?c=x1,y1,…` | the post's title image from these corners; a printing's render that cannot be read tones it with the gallery's median render instead and is logged as "cover tone of <itemId>" |
| `DELETE /jobs/<id>` | moves an unfiled job to the trash; 409 when filed or without catalogue |
| `GET /trash` | the trashed jobs; it deletes nothing: anything older than 30 days is deleted at startup and then hourly (#1477) |
| `GET /trash/<id>/preview?size=400\|1600` | the preview of a trashed job |
| `POST /trash/<id>/restore` | puts a trashed job back |
| `DELETE /trash/<id>` | deletes a trashed job for good; 409 when filed or without catalogue |
| `GET /overview` | every active printing with its stage, links and jobs (needs `--repo`) |
| `GET /posts` | every shared printing, with its draft where it is built already and its order; it builds nothing (needs `--repo` and `--photos`) |
| `GET /posts/<SPEC>` | that printing's draft, built now unless it is built for its current inputs (#678) |
| `GET /posts/<SPEC>/image?n=1` | that draft's post image, `n` counting the carousel |
| `GET /accounts` | the uploader's SnoreDex accounts on Instagram, Facebook and Threads (needs `--uploader`) |
| `POST /posts/<SPEC>/order` | JSON `{"draft", "accounts", "at"}`: posts now (`at` null) or at that time; 409 for a changed draft or a second order |
| `DELETE /posts/<SPEC>/order` | takes back a planned order; 409 once it was sent |
| `POST /posts/<SPEC>/retry` | JSON `{"account"}`: sends a failed job again |

## Run

```console
pip install -r apps/photo_inbox/requirements.lock
python apps/photo_inbox/app.py --data-dir <private folder outside Git> --host 0.0.0.0 --repo <checkout of main> --photos <checkout of snoredex-photos> --uploader <uploader base URL>
```

Set `UPLOADER_KEY` in the environment for `--uploader`.

Without `--host` the service listens on loopback only; `--host 0.0.0.0` (or a reverse proxy on the
Homelab) makes it reachable in the home network on port 8765 (`--port`). Uploads are limited to
200 MB, and JPEGs to 60 megapixels.

## Container on the Homelab

`docker/` holds the manifest the Homelab runs:

- `Dockerfile` builds two images from the repository root. `packages` installs the locked wheels
  with Python 3.15 on Trixie and removes pip, ensurepip and the unused Tk bindings. Only its
  `/usr/local` tree enters `inbox`. The shared Debian Trixie Slim stage `sync` contains Git,
  CA certificates and the entrypoint, but no SSH, Python, OCR or application modules. Both mount
  `/tmp` as tmpfs, run read-only, drop every capability and forbid privilege escalation, so a
  finding that needs root or a mount capability is unreachable. Drill any tool change with
  `docker run --rm --cap-drop ALL`. It runs `sync` by default. Both mounted checkouts must use
  HTTPS origins. The deploy key and SSH
  client are only for the inbox's archive push. The builder also drops Python development
  headers, IDLE, bytecode caches and NumPy test data. Git retains its package dependencies
  and licence files. `inbox` adds the runtime libraries and starts the web app. Both run as
  the same unprivileged user. The web health check belongs only to `inbox`.
  - **Build:** `docker compose build inbox sync` in the Docker folder with the operator settings.
    `update.sh` still builds both on deployment. Do not copy the inbox tag onto the sync service.
    Test both Git pulls with disposable clones. Check the inbox with `toolchain.py --check` and
    `docker/smoke.py` on a disposable data volume, never against live uploads.
  - **Updates:** Dependabot checks the Dockerfile weekly and proposes changes by PR, not by
    deployment. Keep both base digests pinned. For Python changes also review `toolchain.json`
    and the Python version in `inbox-image.yml`; a mismatch intentionally fails CI. Compare OCR,
    DNG and export results against approved examples before accepting tool changes. Automated base
    PRs compare both targets to the PR base with one Trivy database. New HIGH or CRITICAL IDs block that job; never auto-merge.
    Before rollout also compare the packages in the running images against the candidates (not the IDs, which
    differ for equal content too): rebuilding the old recipe can already include newer Debian packages. Count shared layers only once.
  - **Recovery:** retain both old image IDs and the previous Compose file until health, version,
    OCR and sync checks pass. On failure stop the rollout, capture logs and restore the previous
    reviewed revision through a revert and the normal update procedure. Never remove the data
    or checkout volumes. Before the split both services used the same image.
  - **Contents:** Python 3.15, the inbox's packages (OpenCV and NumPy for the corners, jsonschema for the data checks), Tesseract
    with the collection's languages for the number check, and git.
  - **Fixed tools** (#681, owner decision D04): the base image is named by its digest, and
    `requirements.lock` pins every Python package, dependencies included; `requirements.txt` keeps
    the ranges the lock is chosen from. `toolchain.json` records the rest of the accepted state: the
    Python version of that base, Tesseract's version and the languages. Debian's packages, Tesseract
    among them, follow Trixie's updates and are not pinned.
  - **Repository code:** the image holds only the code the inbox runs or imports.
    `Dockerfile.dockerignore` excludes data, images, evidence and `.env*` files, including backups.
    Keep operator backups outside the build context. Treat earlier images as sensitive.
  - **User:** it runs as an unprivileged user whose `PUID` and `PGID` match the owner of the mounted
    folders.
- `compose.yaml` runs two services: `inbox`, and `sync`, which `git pull`s both checkouts every ten
  minutes, fast-forward only.
  - `inbox` gets the private data folder at `/data`, and the checkouts of snoredex-data and
    snoredex-photos (branch `main`) read-only under `/checkouts`.
  - The inbox notices a changed catalogue by itself.
  - A change to the inbox's own code or requirements needs a rebuild.
  - After each round `sync` writes a status into the small volume `sync-status`, which the inbox reads
    ([hanging sync](#a-hanging-sync-1799)). The volume holds nothing private.
- `env.example` lists the settings. Copy it to `.env` beside `compose.yaml`; Git ignores that file.
  It holds the three host paths, `PUID`/`PGID`, the port, the sync interval, `INBOX_HOSTS` (needed
  when the inbox is opened under a public domain name, a reverse proxy's for example), for posting
  `UPLOADER_URL` and `UPLOADER_KEY`, and for the intake run `INTAKE_GITHUB_TOKEN` and
  `PHOTOS_DEPLOY_KEY_FILE` (below). The uploader key and the intake token reach the inbox only
  through the environment; the deploy key is a host file mounted read-only, and only its path is
  passed on as `PHOTOS_DEPLOY_KEY`.

The data checkout is a partial sparse clone, because the inbox needs few of the repository's images.
It needs `data/`, `scripts/`, `apps/` and `verification/`, which the image build copies and the inbox
reads. The inbox builds the catalogue from them itself, whenever one of them changes. It also needs `images/gallery/`,
because a printing's own render is the cover preview's tone target. The picker's thumbnails come
from the published site. A checkout without `images/gallery/` still shows
each preview, toned with the median render and logged as "cover tone of <itemId>" (#1673). Widen an
existing checkout with `git sparse-checkout add /images/gallery/`. The intake run's clones under
`.work/` are full and separate (below).

```console
git clone --filter=blob:none --no-checkout --single-branch https://github.com/m4s-ai/snoredex-data /srv/snoredex/snoredex-data
git -C /srv/snoredex/snoredex-data sparse-checkout set --no-cone /data/ /scripts/ /apps/ /verification/ /images/gallery/
git -C /srv/snoredex/snoredex-data checkout main
git clone https://github.com/m4s-ai/snoredex-photos /srv/snoredex/snoredex-photos
cd /srv/snoredex/snoredex-data/apps/photo_inbox/docker
cp env.example .env        # then set the paths, PUID/PGID and the uploader
docker compose up -d --build
```

Both images are built from the checkout the compose file sits in. A merge that changes the inbox
(`scripts/`, `apps/photo_inbox/`, `verification/*.py`) needs an update on the Homelab, which
the owner or Hermes runs, never an agent (AGENTS.md). Hermes follows the skill
[`snoredex-inbox-update`](../../.agents/skills/snoredex-inbox-update/SKILL.md) when the owner says
"Update": it checks that no intake run is going, updates, checks the version line and reports. For
it, run `sh update.sh` in that folder
instead of the last line above. It pulls the checkout, then rebuilds and restarts with
the commit the image is built from, and prints that commit.

Compose restarts only a service whose image content or settings changed. `inbox` carries the commit, so every update
restarts it; `sync` keeps running unless its own stage or settings changed. A `sync` container whose image ID differs from
the tag `snoredex-inbox-sync` is therefore not outdated by itself: builds outside `update.sh` stamp their
time into the image. Ask Compose, which compares the content; this changes nothing:

```console
docker compose --dry-run up -d --no-build --no-deps sync
```

`Running` means it matches the last built image and the current settings. On `Recreate` it does not: the same
command without `--dry-run` renews it and leaves the inbox, and so a running intake, alone.

Then check the version line at the foot of the page (also as JSON under `/version`, #666). After an
update it must name the merged commit and say `Code aktuell`. It shows:

- **Code:** the commit the image was built from, and when. Without `update.sh` it says `unbekannt`.
- **Katalog** and **Fotos:** the commit of each mounted checkout. Their dates show whether `sync`
  pulls.
- **Neu bauen:** the line warns `Anderer Eingangs-Code im Checkout: neu bauen` when the synced
  checkout carries other inbox code (`scripts/`, `apps/photo_inbox/`, `verification/*.py`)
  than the running image. It says `Code aktuell` when it does not.
- **Sync:** `Sync aktuell`, `Sync hängt`, or `Sync unbekannt` without a readable status. While it hangs or
  is unknown, the line never says `Code aktuell`, because that compares with the synced checkout; a hanging
  catalogue checkout makes it `Code nicht prüfbar`.
- **Werkzeuge:** `Werkzeuge wie abgenommen` when Python, every locked package, Tesseract and its
  languages are the accepted ones; else `Werkzeuge weichen ab`, with the differences under `tools`
  in `/version`. In the container, `docker compose exec inbox python
  apps/photo_inbox/toolchain.py` prints them.

**Rollback** is the owner's decision. Building an earlier accepted commit restores its tools: the
same base by digest and the same locked packages. Only a Debian package can have moved since, and
the version line shows it. A renewed lock or base is its own change, with the inbox suites and the
image's smoke test, never a side effect.

The workflow `Inbox image` builds the image on every pull request that touches the inbox.
`toolchain.py --check` verifies the accepted tools and required OCR languages. The workflow runs
the number guard's tests, starts the inbox against the repository and runs `docker/smoke.py` inside it. The
smoke test covers the page, the catalogue, suggested corners, a printed number read, and a version
line naming the commit just built with the accepted tools. It then runs both services against throwaway
clones and waits for the inbox to report the sync's state.

### A hanging sync (#1799)

The page warns above every tab, and reads the state again when its tab comes back to the front:

| Warning | When |
|---|---|
| a checkout has changed files | at once, while the pull still works: it fails as soon as `main` changes one of them |
| a checkout is not updated: changed files, another branch or own commits, another Git error | after two failed pulls in a row |
| a checkout is not updated: fetching from GitHub fails | after 60 minutes |
| the sync does not report | after three intervals (`SYNC_SECONDS`): the service has stopped or hangs in a pull |

Git's own message is in `docker compose logs sync`. Nothing repairs a checkout by itself, because changed
files may be somebody's work: look at `git status` there, keep what is needed and clean up by hand. The
intake run is not blocked; it uses its own clones.

`Sync unbekannt` that stays after the first round usually means that the service cannot write its status
folder. `docker compose logs sync` then shows `cannot create /sync/status.new: Permission denied`, while the
pulls keep working, because `sync.sh` writes the status only after the round. In the image every uid may write
`/sync`, because `sync` runs as `PUID`, or as another uid where a `compose.override.yaml` sets `user:`. Docker
passes that on to a new or still empty volume when it creates the container, so an update repairs those. A
volume that already holds a status keeps its owner and mode. If the log still shows that line after an update,
open the folder once, without deleting the volume:

```console
sudo chmod 0777 "$(docker volume inspect -f '{{.Mountpoint}}' <project>_sync-status)"
```

Compose gives `sync` a healthcheck of its own (`sync-health.sh`): the container is unhealthy once `/sync/status`
is missing or older than three `SYNC_SECONDS`, which is one round earlier than the page's warning. A volume
that cannot be written shows there as an unhealthy container, not only as a silent page.

## Private data backup and isolated restore

The collection owner or Homelab operator performs backup and restore. Keep the inbox, its
read-only SMB share and its backup storage inside the trusted network. Limit access to the owner
and the operator. Encrypt backups at rest and keep a recoverable copy outside the inbox volume.

Back up the complete private `INBOX_DATA` bind mount, including hidden directories. It holds the
raw JPEG/DNGs and private metadata, job records and corner approvals, trash, frozen post orders
and their media in `.posts`, and runner jobs, batch checkpoints and publication reconciliation
in `.work`. The draft cache can be rebuilt, but the media frozen in existing orders must be kept.
Keep runner Git worktrees and local branch state. Their alternates can depend on the matching
photo checkout, so separately record and retain the exact checkout revisions and dependencies.
Keep the deploy key, uploader credential, intake token and environment configuration through the
operator's separate configuration and secret backup. Do not copy secret values into the data archive.

1. Wait until externally writing jobs are idle. Stop the inbox and stop other writers to the
   mount. Record the running image revision, catalogue and photo checkout revisions, and the
   bind mount UID/GID. With a restrictive umask, take a complete archive into protected storage
   outside the data mount. On the Linux host, an example is
   `tar --numeric-owner -cpf "$BACKUP_FILE" -C "$INBOX_DATA" .` while the writers are stopped.
   Archive symlinks as symlinks. Record a checksum and verify the archive inventory.
2. Check the checksum before extracting the trusted archive into a new private directory.
   Compare paths and file bytes against the archive. Verify ownership and modes, including
   the service UID/GID and read-only owner access to any SMB share. For a drill, put no credentials
   in the restored environment. Use a disposable service instance with no uploader, runner or
   scheduler and with network egress blocked. Keep the existing instance and data path separate.
3. Inspect the restored job list, original bytes, printing and corner approval, frozen posts and
   intake/nightly checkpoints. Check the restored clones and any Git alternates with the pinned
   checkouts before relying on them. Compare any partially completed posts, PRs and workflows to
   the external services before allowing a live replacement to resume writing. Only the operator
   reconnects the replacement, after checking mounts, permissions and external reconciliation.

Run the fixture drill using the accepted inbox tools:

```console
python apps/photo_inbox/test_backup_restore.py
```

It archives and restores a synthetic private tree and verifies all file bytes, the restored job
listing, approved corners, a failed intake checkpoint with its batch and nightly record, and a
frozen order plus media. The fixture uses no credentials, disables worker startup, and blocks
socket connections. CI runs it in the inbox suites. Live host permissions, storage retention, Git alternates and remote state
reconciliation still require the operator's verification.

## Intake access

The inbox runs as a Docker container on the Homelab with the data folder as a bind mount. Intake
reads the jobs through a read-only SMB share of that folder, `snoredex-inbox`, hidden from browsing
and open to the owner's user only (owner decision, 2026-11-23). The host firewall must allow TCP 445
from the home network; a Docker port passes the firewall differently, so the page being reachable
does not prove the share is. On the Windows intake machine, store the login once (the command asks
for it) and map the share; where PowerShell does not find the commands, call them from `System32`:

```console
cmdkey /add:<host> /user:<owner user> /pass
net use I: \\<host>\snoredex-inbox /persistent:yes
```

Raw files are read from the share and never copied into a repository.

## Archive copy

`derive.py` turns one job into the photograph intake files (snoredex-specimen-intake, step 4):

```console
python apps/photo_inbox/derive.py I:\<job> <photo checkout>\verification\specimens\SPEC-nnnn.jpg
```

A DNG gives its embedded full-size preview, the camera's own rendering; a JPEG gives itself. The
image data is copied, never re-encoded. Only the orientation tag and the ICC colour profile stay:
GPS, XMP, maker data and any further frame (the HDR gain map) go. The script refuses unless the copy
decodes pixel-identical to its source and carries no location, never overwrites a file, and prints
the hashes and size the specimen record names. It reproduces SPEC-1111, the first inbox photo,
byte for byte. A DNG without a full-size JPEG preview is refused and needs a raw decoder instead.

## Filing a job without an agent (#656)

`intake.py` files one job as an owner specimen, without an agent and without an AI service (owner
decision, 2026-11-24, #654):

```console
python apps/photo_inbox/intake.py I:\<job> --photos <photo checkout> [--pr] [--result <file>]
```

- It needs the job's printing (`itemId`) and its approved card corners (`corners` in `job.json`, or
  `--corners` with eight pixel values clockwise from top left in the upright photo). Without them it
  stops and says why. It also stops on a number check that contradicts the printing until the owner
  has confirmed it (#658).
- The owner's assignment is an owner attestation of the printing's identity. The record claims that
  (`ownerAttestedFields: ["identity"]`, dated by the assignment) and nothing read from the face: no
  finish, edition or marking, neither read nor copied from the printing. The printing's source row
  cites it with the provider `owner-attestation`.
- The photo's archive copy comes from `derive.py`. Bytes that are already registered stop the run
  with their SPEC. A copy that an interrupted run pushed but never recorded is found again by its
  bytes and reused. Otherwise the next number after `origin/main` and the photo archive is reserved
  by pushing the copy; when another intake pushed first, the run takes the next one.
- Preview and gallery images come from the approved corners, with the gallery workflow's own encoder
  (`gallery_prepare.webp_renditions` and `webp_preview`, #680): WebP at 240, 480 and up to 1200 px
  and a 360 px WebP preview carrying the source's ICC profile, so the same face gives the same bytes
  on both paths. Before encoding, intake tones the face towards the printing's render, or the
  gallery's median render when it has none (owner decision 2026-12-10, variant B): levels stretched
  to the render's black and white point, saturation raised by 1.15 to 1.6, a light unsharp mask
  against haze; brightness stays the photo's, since a render has no foil. The specimen record names
  the target; the filed photograph is never altered. The Instagram cover is toned the same way. They replace the item's image unless that already is an owner photograph. A new share row records
  the corners as `postCorners`. For a printing with an owner photograph, intake refuses until the owner
  has chosen in the inbox (`ownerPhoto` in `job.json`, made against that photograph). With "keep" the
  new photo is a further piece of evidence only (owner decision D03, #675): exactly one SPEC, no share
  row, no short link. With "replace" it becomes the item's image. A share row whose post is still
  unpublished takes the new SPEC, corners and tone target, and keeps its short link. It becomes a carousel candidate only when the owner picks it
  (#646).
- Then `regen.py --photos DIR --base origin/main`, which checks the model once together with the photo archive's originals
  (#677), and a commit on `intake/SPEC-nnnn`. `--pr` audits that commit, then pushes it and opens the pull request, which is
  merged on green CI (AGENTS.md). `--dry-run` writes nothing.
- It prints the branch. `--result` also writes what was filed as JSON: `branch`, `specimen`,
  `itemId`, `keeps`, the owner photo's SPEC the printing keeps, or `null`, and `replaces`, the owner
  photo's SPEC the new photo replaced, or `null`.

## Intake run on the Homelab (#659)

`runner.py` runs the chain in the inbox container, without an agent. The **Übernehmen** button
starts an individual run immediately. At 03:00 UTC the nightly round groups ready jobs and resumes
failed batches (D05/D06, owner decisions of 2026-11-26 in #679). A job is ready when it has its
printing, approved corners, no unconfirmed number mismatch and, for a printing with an owner photo,
the owner's choice, and is not filed yet; a failed
delivery of a filed job is ready to resume too.

An individual button run follows these steps:

1. `intake.py` files the job in the run's own clones (`.work/` in the data folder) and hands its
   result over with `--result`. The run then pushes the branch and opens its pull request.
   The clones persist between runs. A fresh photos clone borrows the objects of the mounted
   archive checkout (`--reference-if-able`) instead of holding a second copy of every original,
   so that mount stays in place while the clone exists. The data clone keeps its whole history,
   because the history audit reads every blob (2026-12-10). A photos clone made before this change
   keeps its own objects until `.work/snoredex-photos` is deleted.
2. The pull request is merged at the head the run pushed, once every check main's ruleset requires
   (`gate (ubuntu-latest)`, `gate (windows-latest)`) passed there (#674). Another green check never
   stands in for a required one, and a check still running, required or not, is waited for (#890's
   follow-up). A red check, a head someone else moved, or a main that requires no
   check stops the run with its link. A pull request already merged by hand counts as landed when
   all that was put on the run's head is merges of main whose tree is Git's own automatic merge, as when a stale branch is brought up
   to date (#1674); any other commit there still stops the run.
3. `Publish site` runs on main, when the filing changed a file the Pages artifact carries
   (`scripts/publish.py`); otherwise nothing is deployed (#675).
4. `Provision Snoredex short links` runs for the printing; its verified alias is read from the run's
   artifact.
5. A second pull request records the alias in `data/social.json` and is merged on green CI. Once
   `sync` has pulled main, the Posts tab shows the draft.

A further piece of evidence (`keeps` in the result) ends after step 3: no short link, no second pull
request, and the printing's image and share row stay as they are.

### Shared nightly round (#679)

- The queue freezes membership and approvals under `.work/night-batches/<id>/intake-run.json`.
  The runner files one commit per SPEC on `intake/night-<id>`, builds and checks the combined
  catalogue locally, then opens one intake PR. It merges only its own head after the required
  checks pass and every check has finished. A refused photo leaves the group and its neighbours
  continue. If the combined local gate fails, the runner first checks the base and then narrows the
  failure to a prefix of the photo commits before excluding a photo.
- Retrying any included job resumes its batch. Before merge, the runner files the group again on
  current `main` from the frozen approvals. The archive hash matches each reserved SPEC, so a retry
  keeps its number. Two red CI heads for the same tree stop further attempts at that tree, with the
  failing check named on each job. Once the intake PR has merged, a retry resumes the remaining
  delivery steps.
- The nightly round also collects failed individual filings with an unmerged PR. It uses their
  existing frozen approvals and archived SPECs. Once those records are on `main` through the batch,
  it closes the superseded PRs with a link to the batch PR. It deletes an old branch only at its
  recorded runner head and after checking that its unmerged history belongs to the runner. A
  pre-#672 filing without a frozen approval continues on its original path. Tapping “Übernehmen” on
  a fresh job still starts an immediate individual run.
- The successfully merged cohort gets one common initial Pages run if it changed public files.
  Its run ID stays on the batch and each job. The public social rows, card metadata and exact own
  preview bytes are checked against the prepared checkout before alias work starts.
- Already recorded verified aliases are reused and marked `aliasReused`; they consume no YOURLS
  dispatch. Missing aliases are checked in groups of at most ten distinct item IDs. Both the
  single-object and list artifact formats are checked against the frozen group, expected keyword,
  exact card target and verified public redirect. An item-local failure does not discard its
  neighbours' results, even when the workflow failed.
- Group outcomes are saved before updating the jobs. A restart replays those outcomes before
  planning retries, so it starts no second successful group. An unresolved dispatch follows its
  existing request token and run ID. A completed failed group retries only its unresolved items.
- Once every primary photo in the cohort has a confirmed alias, one shared alias PR records them.
  Until then, confirmed outcomes stay private beside the batch, and the jobs show the stopped
  delivery. A retry from any member queues that batch exactly once. The alias PR uses the same
  branch ownership, local gate and required-check-at-head guards as intake.
- A successful alias or permalink data PR marks its item IDs in `.work/publication/intake-run.json`.
  These records are included in the next common nightly deploy, even when there are no new photos;
  there is no deploy per data PR. Its final reconciliation checks the published social rows, card
  page, preview bytes and, for recorded aliases, exact public redirect. It records the checked IDs,
  checkout head, run ID and time. A failed read resumes that deployment and does not dispatch it
  again. Empty rounds with nothing pending publish nothing.
- A batch stopped by an outage starts again by itself, twice, 15 minutes apart (owner decision,
  2026-11-30). An outage is GitHub, the network or the site not answering, or answering 404 or 5xx.
  That includes the photo archive refusing or not answering while `intake.py` files a photo (exit 3,
  or git's own words for an unreachable remote): the photo stays in its batch, which stops as an
  outage, instead of being excluded as refused. The job keeps one line of the error; the full output
  of `intake.py` and of a failed gate script goes to the inbox's container log. Red CI, a refused photo, a catalogue conflict or a failed public check wait for „Erneut
  versuchen“. A start by the owner or the nightly round grants the two retries again. A restart of
  the inbox starts a pending retry's 15 minutes anew.

The shared round's record and its per-group `alias-<n>/intake-run.json` distinguish completed work
from reused aliases. The Läufe tab links each job to its deployment and alias verification run and
labels reused aliases. The real Homelab acceptance remains separate from the local simulated
ten-photo test. An inbox-code change still needs the owner/Hermes update described above.

**Läufe (#685).** The tab lists every run from the jobs' `intake-run.json`, newest first, in three
groups: waiting or running, failed, done. Each run shows a thumbnail that jumps to its photo, its
SPEC and printing, where it came from (the button or the nightly round), its start and end, the step
it is at or stopped at and the steps done, and links to its intake PR, its alias PR and its short
link. A failed one shows the error the run stored and "Erneut versuchen", the same `POST
/jobs/<id>/intake` as on the photo. A retry of a filing whose intake PR never merged files it again
on the current main, with the frozen approval and the same SPEC, and replaces only the run's own
commit on that PR: a red check or a conflict on the old head is never retried in place. Above them
stands the last nightly round with the number of jobs it started; without a runner the tab says so.
It reads only; the run records `origin`, `queuedAt`, `startedAt` and `finishedAt` for it, the night
`.work/nightly.json`. The Pages link identifies the latest known dispatch, including failed
attempts. The completed steps show whether publication succeeded. Approvals, pushed commits and
request tokens stay off the page.

The job shows each step, and when a step fails, the reason. The run writes every finished step to
`intake-run.json` beside the job, so a new start, by the button or the night, carries on where it
stopped:

Data-only runner and nightly-batch gates use `regen.py --base origin/main`, retaining model,
output, link and publication-tree checks (including `--photos` where supplied). Code changes keep
all selftests. Every new pushed runner head passes the candidate history audit at `Runner.push`;
the shared batch audits its final head once, rather than auditing each member. Published-ref
coverage and the complete L4 checks remain CI's responsibility. The weekly CI run exercises all
selftests regardless of changed paths.

- `intake.py` finds its archive copy again by its bytes.
- An open pull request is reused, and a merged one gets no new action.
- The branch on GitHub is reused when it holds the same files, and replaced only when it holds a
  commit this run pushed, with a lease on exactly that commit. Anything else on it is someone's: it
  stays, and the run stops (#674). The run checks the head itself and does not rely on native
  auto-merge.
- An alias already on main is not recorded again.
- `Publish site` and `Provision Snoredex short links` are dispatched once and followed by the id of
  the run GitHub started (#673), never by its start time, so a foreign run of the same workflow
  decides nothing. The id is written beside the job: a new start waits for that same run.
- The dispatch is written down before GitHub hears of it, with a request token the run carries in
  its title (`run-name`). An answer lost on the way is found again by that token. A new dispatch
  follows only a run that clearly failed, or once GitHub lists every run since the dispatch, ten
  minutes on, and none carries the token. Until then the job says it is unresolved.

A restart of the container, an update's included, carries a cut-off run on by itself: the run is queued
again with its frozen approval, in the old order, and starts at the step it was at. A batch is queued once, as
a whole. Lock files a killed git left in the run's own clones are removed first. After three restarts in a row
without an end or a new start by the button or the night, the run stays at "Unterbrochen durch einen Neustart"
and waits for „Erneut versuchen“, so a run that brings the inbox down cannot do so forever. A run that had
failed stays failed.

An approval holds for exactly one printing (owner decision D01, 2026-11-25, #672). Queuing, by the
button or the night, freezes the photo's hash, its printing and its corners in `intake-run.json`:

- Intake starts only when the job still has the frozen printing and corners; otherwise the run stops
  before anything is filed.
- Before the short link and again before the alias pull request, the run checks on main that its
  SPEC is filed for the frozen printing. A different or no unique printing stops the run there.
- A run from before the freeze takes the printing main filed its SPEC for.
- The run records which printing a short link was verified for. The alias pull request verifies the
  link again when that printing is unknown or another one, so a row never gets another printing's
  link.
- The page closes the printing field and the corners from the queue on. A run that stops before
  filing opens them again, and the next start freezes the corrected approval. Once the SPEC is filed
  they stay closed: a wrong assignment is then corrected in the catalogue.

Access stays in the Homelab's environment only (owner decision, 2026-11-24, #654):

- `INTAKE_GITHUB_TOKEN`: a fine-grained token for snoredex-data only (contents, pull requests and
  actions read/write, checks read).
- `PHOTOS_DEPLOY_KEY_FILE`: the host path of a deploy key with write access to snoredex-photos
  only, mounted read-only; the inbox reads its container path from `PHOTOS_DEPLOY_KEY`. The push
  accepts only GitHub's published host keys in `github_known_hosts`. When GitHub rotates one, the
  push fails until that file is renewed from the `ssh_keys` of GitHub's `meta` API.

Without both, the page shows no button and nothing runs at night. The token reaches git through an
askpass script that reads it from the environment, never from a file or a command line. The run
commits as `SnoreDex inbox` with a GitHub noreply address.

## Check

```console
pip install -r requirements.txt -r apps/photo_inbox/requirements.lock
python apps/photo_inbox/test_app.py
python apps/photo_inbox/test_posting.py
python apps/photo_inbox/test_intake.py --photos <photo checkout>
python apps/photo_inbox/test_number_check.py
python apps/photo_inbox/test_runner.py
python apps/photo_inbox/test_night_batch.py
python tests/test_instagram_package.py
```

CI runs them on every pull request that changes the inbox, `scripts/`, a Python file in
`verification/` or the requirements (`inbox-image.yml`, #677): the image job checks the accepted
tools and runs the number guard, the intake run, the nightly batch and the smoke test in the built
image, and the `inbox suites` job runs `test_app.py`, `test_intake.py` on synthetic photos and
`test_instagram_package.py`. A pull request that changes only Markdown starts neither;
`tests/test_inbox_ci.py` checks that filter. The byte comparison with the photo archive stays
a local run: `test_intake.py --photos <photo checkout>`.

What each suite covers:

- `test_runner.py`: the intake run against local Git remotes and a stand-in GitHub. The whole chain;
  a restart after any step without a second filing, pull request or merge; red CI and a refused job;
  the frozen approval (#672); the workflow runs followed by their id (#673); a foreign commit on the
  branch, the required checks at the pushed head and a PR merged by hand (#674); a further piece of
  evidence (#675); the run records and the nightly round (#685); the page's button and lock.
- `test_night_batch.py`: ten synthetic jobs sharing one initial deploy, one alias dispatch and one
  alias PR; failed group members, restarts at persistence boundaries, foreign
  artifacts/branches, reused aliases, refused intakes, pending-only publication retries and public
  reconciliation. The same button path still runs individually.
- `test_intake.py`: a synthetic phone photo (sideways, with GPS) filed for a printing with and one
  without an owner photo, every `check.py` rule on the result, the refusals, an orphaned archive
  copy, two intakes racing for a number, the single gate run with the archive (#677) and one encoder
  for intake and gallery (#680), and render toning. With the photo archive, the test verifies
  SPEC-1125's original hash, gallery WebP byte identity, and the
  preview's dimensions and ICC profile.
- `test_number_check.py`: the misreadings seen in #655 as verdicts, and when the guard stops intake.
- `test_posting.py`: the uploader client's error messages (#741), and that a photo moved to another printing,
  or an unreadable catalogue, sends no account the old caption: mixed targets, a retry, a restart (#1469);
  how far an order has come and which one a new photo takes along; it runs in `regen.py`.
- `test_app.py`: uploads (JPEG with GPS kept privately, DNGs in both byte orders, refused files,
  limits, repeats), the dashboard, the trash, the overview for every stage, restart, the card
  corners and the number read (with Tesseract installed, else it says so), the Posts tab with a
  stand-in exporter (a draft built when opened, once per fingerprint, a stale draft refused; #678)
  and a stand-in uploader (orders, retries, deduplication, finished targets left alone, a broken
  order isolated; #676), two views editing one job and parallel writers (#1470), the Läufe tab (#685), the version line with its tools (#681), the archive
  copy, and in a phone-sized Chromium the tabs, labels in a wide font and no sideways scroll. It is
  not part of `regen.py`, whose gate needs neither a browser nor the inbox's packages beyond jsonschema.

[Upload and import issue](https://github.com/m4s-ai/snoredex-data/issues/626) · [Bulk upload and
dashboard](https://github.com/m4s-ai/snoredex-data/issues/639)
<!-- doc: role=private social photo packages and permanent printing links; stage=task -->
# Publish a photographed printing

An owner photograph and its exact printing connect the image, the caption and the permanent link.
[Prepare the post](#prepare-an-instagram-package), [verify the short link](#provision-a-short-link)
and return to the [owner’s posting workflow](README.md#prepare-and-publish-a-post). Look and language follow
the [style guide](../../STYLEGUIDE.md).

## Prepare an Instagram package

Install Pillow in the environment used for image preparation. Supply the local photo archive and a
SPEC with documented owner authorship and exactly one verified printing.

```console
python verification/instagram_package.py SPEC-0774 --photos ../snoredex-photos
```

The private output directory `verification/cache/instagram/SPEC-0774/` contains the 4:5 portrait JPEG,
an English caption draft, alt text and a JSON record linking the files, photo hash and exact printing.
The @SnoreDex account is kept in English (owner decision, 2026-11-23). A localized card name joins
Snorlax and never replaces it, for example `カビゴン (Snorlax)`.

The caption ends with at most five hashtags, Instagram's limit per post, in the caption rather than a
comment: `#Snorlax #PokemonTCG #PokemonCards`, then Snorlax's local name when the card carries one
(`#カビゴン`, `#Relaxo`), the set when its name makes a short Latin tag (`#GymHeroes`) and
`#ReverseHolo`, in that order until five. Hashtags label a post for collectors; they do not raise its
reach. The searchable words are the card facts in the caption itself.

The export verifies the archived original by SHA-256. Pass `--corners x1 y1 x2 y2 x3 y3 x4 y4` at the
card face's own edges, clockwise from top left after applying the original's EXIF orientation. The
cover then frames the card at about 60 % of the width, nudged down to keep its stand in view, and
darkens everything around the card in a soft vignette, in the style of the owner's edited holder
photos: to about 60 % of its brightness beside the card and 40 % at the edge, so even a dark wall and
the stand stay visible instead of turning black (#691). Before that, the photo is toned as the
gallery's card face is (owner decision 2026-12-10, variant B): measured on the card face, its levels
are stretched to the printing's render, or the gallery's median render, and its saturation raised;
the vignette leaves the card's toned pixels, foil included, as they are. With no corners, the draft shows the whole original on a dark canvas. Every cover
carries a small `@SnoreDex` watermark at the bottom right. The exporter never enlarges a small
crop. Once a cover is approved, record its corners as `postCorners` in the item's
`data/social.json` entry; the exporter then uses them when no `--corners` are passed, so every
machine with the photo archive and `main` builds the same draft (#646). Use a new output directory
via `--out` if the inputs have changed.

### Use an edited photo of the card on its stand

Pass `--owner-feed-jpeg` only for an edited JPEG you photographed and have checked against the
exact printing for the SPEC. Use `--feed-alt` to describe the visible card, stand and any important
details in that image. The command below assumes a new, locally prepared photo of SPEC-0774.

```console
python verification/instagram_package.py SPEC-0774 --photos ../snoredex-photos --owner-feed-jpeg halter.jpg --feed-alt "Chinese Snorlax card 061/S-P on a card stand against a dark background." --out verification/cache/instagram/SPEC-0774-halter
```

This option preserves the edited composition, adds padding when needed, adds the watermark, and
writes a 1080 × 1350 sRGB JPEG without EXIF or XMP. Use `--corners` only with the original-photo
path. The archive still supplies the verified specimen and its hash. The private manifest also records the edited JPEG's
hash and your confirmation that it shows the same printing. Keep any DNG originals in your private
photo archive. Review legibility, borders and foil in the phone draft before posting.

Use the [short-link workflow](#provision-a-short-link) to check or assign a permanent keyword.

Once the matching entry in `data/social.json` has a verified `shortAlias`, generate a fresh draft.
The full `go.m4s.eu` URL appears in the caption. An unconfigured alias is shown as
`[short link missing]`. Before posting, compare image, caption and alt text against the card, then open
the actual short URL and verify the variant and share image. Confirm fit and cropping in the draft
on the target account.

Posting goes through the photo inbox's Posts tab (#646, [owner guide](README.md#prepare-and-publish-a-post)): the owner
checks the draft there and clicks to post it now or at a chosen time, to Instagram, the Facebook page
and Threads. No agent posts on its own. The permalinks of a published post reach the item's
`instagramPosts`, `facebookPosts` and `threadsPosts` through a data PR, opened by the inbox's intake
runner or, without one, by an agent with `apps/photo_inbox/permalinks.py` ([record published links](README.md#record-published-links)); the card page and gallery then link back to the post.

### Carousel

A post may carry up to 20 images: the cover, then further own photos of the same printing, such as
a detail of the foil or a stamp. Each one is its own owner SPEC of that printing. List them in order
under `carousel` in the item's `data/social.json` entry, each with `specimenId`, an `altText` that
describes that photo and, when approved, its `postCorners`. The exporter writes them as
`post-2.jpg`, `alt-text-2.txt` and so on, every image 4:5 like the cover, since Instagram crops a
carousel to its first image.

`--fingerprint` builds nothing and prints one hash over what the SPEC's draft is made of (its
photographs, the printing's record and set rows, the share row, the checkout's modules it loads and
Pillow's version); the photo inbox keys its draft cache by it (#678).

Run the focused tests with `python tests/test_instagram_package.py`.

## Provision a short link

The card ID and its public keyword are kept together in `data/social.json`. The keyword should remain
the same even when the site moves. Keep the YOURLS server's database backed up so that its existing
links can be restored.

Use the local planner for a configured printing:

```console
python scripts/yourls_cards.py item-bbea2621-c8f4-5647-b576-e309aa29d24a
```

This mode uses local data only and prints the proposed keyword, card URL and approved preview URL.
The suggested lowercase keyword is based on the stable item ID. Once the card and preview are publicly
available, pass `--check` to check an existing keyword, or `--create` to create an unused one. Those modes
read the YOURLS API signature from the local process environment as `SNOREDEX_YOURLS_SIGNATURE`.
Use the protected workflow below for the hosted pilot. Local planning needs no signature.

The script confirms an exact destination through `expand` and refuses a keyword that points elsewhere.
It verifies the deployed page metadata and preview bytes before creating a link. A verified result
also reports the public HTTP redirect status. This public request can be counted as a visit by YOURLS.
Record the verified keyword as `shortAlias` on the same item before generating its Instagram caption.
The script prints a result and leaves the catalogue record to review.

### Protected provisioning workflow

Configure the GitHub Environment `yourls-pilot` **before** adding credentials. Set its deployment
policy to **Selected branches and tags**, add an exact **branch** rule for `main`, leave tags out,
and leave **Required reviewers** off so each run can finish automatically. Do this in GitHub
settings even though the workflow checks its ref. Scope the dedicated YOURLS signature to the
environment secret `SNOREDEX_YOURLS_SIGNATURE`. Keep the signature out of the repo, PRs, chat and
artifacts.
The core YOURLS signature grants broad API access. The workflow boundary and its reviewed code
limit which operations the pilot performs.

Run **Provision Snoredex short links** from `main` using the GitHub Actions UI or workflow dispatch
API. The job accepts one to ten space-separated item IDs from the catalogue. Leave `request` empty:
the photo inbox's intake run sets it to find its own run (#673). The photo inbox's individual
intake run starts it for a primary owner photo; its nightly round groups missing aliases in batches
of at most ten and reuses already recorded verified aliases (#679).

The pilot's three aliases, recorded in `data/social.json`, are the worked examples:

| Pilot | Item ID |
|---|---|
| SPEC-0774 | `item-bbea2621-c8f4-5647-b576-e309aa29d24a` |
| SPEC-0779 (Poke Ball) | `item-b26a638d-ed89-538b-ab49-a5c879572f60` |
| SPEC-0780 (Master Ball) | `item-a2f8335e-94ff-54d2-8b10-5bdf55349451` |

Read the `yourls-verified` artifact. A single item produces an object; a batch produces a list in
input order. Only a result with `status: verified` may enter `data/social.json`. Each verified result
includes its checked public `redirectStatus`. If an item's provision or redirect check fails, its
result has `status: failed`, `error` and `outage`: true when YOURLS or the site gave no answer, a
404 or a 5xx, which a later attempt may get past (the photo inbox's nightly batch then retries by
itself), false for a refusal. The other items are still checked and their outcomes retained (#679). The CLI returns nonzero when any item failed, and the workflow uploads the result even then.
A rejected batch configuration or missing credential still stops before any provisioning result.

Record each verified `shortAlias` under its exact `itemId` in a reviewed data change. A successful
workflow alone is not an item's verification, and a failed workflow does not discard its verified
items. The job leaves GitHub content unchanged. Fix the reported condition and retry the failed
items, preserving the successful results. Existing correct aliases are read back and reused. A timeout
or duplicate response triggers a read of the exact keyword before another attempt. The job
never renames, deletes or retargets an existing alias.

[GitHub Environment branch rules and secrets](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)

### Moving the site

First test the migration with a disposable keyword. Record the old destination, verify that the new
page and preview show the same printing, and edit only the destination in YOURLS Admin. Then check
the original keyword in a fresh browser and in one that previously followed it. Also check the share
preview in the target app.

YOURLS uses 301 redirects by default. A client may retain that old destination after an admin edit.
For links that must remain movable, check the installation's actual redirect status and cache headers
before using them in posts. If a temporary redirect is needed, use a YOURLS plugin or a correctly
scoped server rule for Snoredex keywords. If destination changes later become a recurring task,
prefer a narrow authenticated plugin action using YOURLS's link-edit function. Require the old
destination, maintain the same keyword, and verify the result before distributing it.

[Standard YOURLS API](https://yourls.org/docs/guide/advanced/api) ·
[Plugin hooks](https://yourls.org/docs/development/plugins) ·
[Default redirect and redirect hook](https://github.com/YOURLS/YOURLS/blob/master/includes/functions.php) ·
[Link edit and cache handling](https://github.com/YOURLS/YOURLS/blob/master/includes/functions-shorturls.php)

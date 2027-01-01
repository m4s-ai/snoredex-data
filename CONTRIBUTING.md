<!-- doc: role=reporting corrections and contributing changes; stage=public -->
# Contributing to Snoredex

## Report a correction

Open the affected printing in the [collection](https://www.snoredex.app/).
Choose **Info → Report a correction**, or **Found a mistake?** on the card's own page, to prefill the record. For a
missing printing, use the [printing correction form](https://github.com/m4s-ai/snoredex-data/issues/new?template=printing-correction.yml).

Without a GitHub account, copy the card details from its page and send them with your photo as a direct message to
[@SnoreDex on Instagram](https://www.instagram.com/snoredex/). For a missing printing, copy the empty text under
[Help correct this](https://www.snoredex.app/#contribute) instead. The facts you report may be recorded here in
public; your name, profile and message are not, and your photo is published only if you agree.

1. Identify the card by its printed set and number, language and edition. For Spanish, specify
   European or Latin-American Spanish. Code cards are outside the catalogue.
2. Say which field should change and what you observed. Describe the finish, stamp or other
   distinguishing feature only when the evidence shows it.
3. Link the source page and, if available, the original photograph. Label each image and say who
   inspected the card, whether you own it and which details are obscured.

A photo of a German XY179 can establish the German printing even when a database lists only
English. A marketplace filter alone cannot establish that a card was manufactured. A source
omitting a card leaves the question open. A proof or error copy can be reported separately from
a regular release.

## What happens next

A reviewer checks the specific claim against the [evidence ladder](METHODOLOGY.md#how-a-claim-becomes-a-fact)
and records the result or explains the decision in the issue. An accepted photograph is registered
with its provenance. Contributor observations, owner attestations and physical inspections are
attributed separately. Only the owner settles absence through a recorded adjudication.
See [catalogue coverage](DATA-GUIDE.md#scope-and-caveats--read-before-using).

## Changing code or data

Edit the canonical records in `data/` or the page sources in `templates/` and `site/`.
Each factual change needs its supporting source. A change to how a page, the photo inbox or a post looks
or reads follows the [style guide](STYLEGUIDE.md). Follow the [build and review commands](#commands)
and the [development workflow](verification/DEVELOPMENT-WORKFLOW.md). For collection and gallery
assets, see the [gallery workflow](verification/GALLERY-WORKFLOW.md).

## Build and check

From the repository root with Python 3.15 (3.13 works too):

```console
pip install -r requirements-check.txt
python scripts/regen.py --base origin/main
python scripts/publish.py --out _site
python -m http.server 8000 --directory _site
```

Open <http://localhost:8000/>. The card pages exist only in the published artifact, which `publish.py` builds. After changing source data, run `python scripts/regen.py` to rebuild
and validate the outputs.

### Commands

Run from the repository root.

```console
pip install -r requirements-check.txt            # what regen.py and check.py need
pip install -r requirements.txt                  # for the browser suite
python -m playwright install chromium            # for the browser suite

python scripts/regen.py                          # build outputs; every code selftest and publication-tree check
python scripts/regen.py --base origin/main         # data/docs-only diffs skip unchanged-code tests
python scripts/regen.py --photos DIR             # the gate with the photo checkout's originals
python -m ty check                               # the types in scripts/ (part of regen.py; its own step in CI)
python scripts/check_site_types.py               # the types in site/*.js (the same way; needs Node.js, npx fetches TypeScript)
python scripts/check.py                          # validate data/ (format, schema, references, rules)
python scripts/check.py --selftest               # each rule fires on exactly its own mutation of tests/fixtures/model
python scripts/check.py --photos DIR             # also: registered photographs exist with their bytes
python scripts/build.py                          # write the outputs into the repository root (Git ignores them)
python scripts/build.py --out DIR                # write them elsewhere
python scripts/collection.py --help              # the personal tracker (DATABASE.md)
python scripts/expect.py SET NUMBER RARITY       # printings to look for before a card search (a guide)
python tests/test_site.py                 # browser suite, both halves at once (needs Chromium)
python tests/test_site.py --part table    # one half (table or features) on the outputs already built
python styleguide/render.py                      # renew the style guide's pictures (needs Chromium)
python scripts/publish.py --out _site            # build the Pages artifact, THEN verify it
python scripts/publish.py --out _site --verify
python verification/publication_audit.py         # once on the final commit: tree and candidate history
python verification/publication_audit.py --published # also fetched origin branches, own PR heads and tags
```

Without `--base`, `regen.py` runs every step in `STEPS`. With a base, only data/docs changes may
skip unchanged-code selftests; data validation, the build, every test that reads the live data, links
and publication-tree checks always run. Code, schema and unknown paths retain the full suite. PR CI uses that selection on
both platforms; the weekly run and L4 Pages gate always run all selftests. The
pages, the catalogue and the `.sqlite` files are built, never committed. `publish.py --verify` compares
the `.sqlite` files by logical dump, because SQLite embeds its library version.

The separate P6/P7 audit checks the final commit's ancestry, and P9 its new commit messages for personal details; P6 fails on a shallow clone
(`git fetch --unshallow` once). Run it once after the final commit and before pushing; a changed
head needs a new audit. Unpublished local branches are outside that candidate audit; how CI runs
the history audit is in [the development workflow](verification/DEVELOPMENT-WORKFLOW.md#publication-history-audit-in-ci).

### Working copies

The full history is large. Keep one full checkout and add parallel work as `git worktree add`, which
shares its objects. For reading code, data or documents, a partial sparse clone is enough:

```console
git clone --filter=blob:none --no-checkout --single-branch --no-tags https://github.com/m4s-ai/snoredex-data.git
git -C snoredex-data sparse-checkout set --no-cone /data/ /scripts/ /site/ /templates/ /.agents/ /.github/ /tests/ /apps/ "/*.md"
git -C snoredex-data checkout main
```

It is for reading only: `check.py`, `regen.py` and the history audit need the full tree. The photo
inbox has its own profile with `images/gallery/` ([Operations](apps/photo_inbox/OPERATIONS.md#container-on-the-homelab)). Widen it with `git sparse-checkout disable`.

### Local CardCorpus comparison

Serve the repository root (`python -m http.server 8000`) and open <http://localhost:8000/comparison.html> to compare active catalogue
items with the pinned CardCorpus variants. This maintainer tool runs locally against
`site/cardcorpus-snorlax.json`. Its separate refresh command is `python scripts/cardcorpus_snapshot.py`.
Its card links open the pages that `python scripts/publish.py --out _site` built.
The two catalogues count different units. An unmatched row records a gap in the comparison.
The owner's 2026-12-01 decision accepts the CardCorpus evidence for the English Jungle 27/64
highlighter error and white-border test print. [Source and attribution](THIRD_PARTY_NOTICES.md#cardcorpus-comparison-snapshot).

### Releases

A merge updates the repository. The gated Pages workflow publishes a selected commit, so the live
catalogue may lag behind. Its footer identifies the deployment commit and time from
`collector_deployment.json`. Site redesigns increment `SITE_VERSION` in `scripts/build.py` and
the corresponding publish is tagged `v<N>`. The collector contract carries its own
`schemaVersion`. The publisher stamps script and stylesheet URLs with a content digest.

## Licensing of contributions

The project's licence grants are **in force**, granted by `M4S.Collection` on 2026-07-26 — see
[`LICENSE.md`](LICENSE.md) and [`publication-decisions.json`](publication-decisions.json). This is
a mixed work: PolyForm Noncommercial 1.0.0 covers the code, CC BY-NC-SA 4.0 covers the data
selection, arrangement and annotation. By filing a correction you are providing factual
information about physical cards and agreeing that it may be recorded in this dataset under those
grants. Please do not paste text or images you do not have the right to share; a link to the
source is always better than a copy of it.

## Conduct

Be straightforward and assume good faith. Disagreements here are about evidence; final absence
decisions also require the recorded collection-owner adjudication described above. Reports that are
abusive, or that pursue a person rather than a claim, will be closed without discussion.

<!-- doc: role=public entry point for using the data; stage=public -->
# Snoredex Data

Snoredex documents physical Snorlax Pokémon TCG printings, including localized names such as
Relaxo and Ronflex. Use the catalogue to distinguish languages, editions, finishes and stamps
and inspect the evidence for a particular card.

[Browse the collection](https://www.snoredex.app/) ·
[Open the grid](https://www.snoredex.app/index.html?view=grid#collection) ·
[Report a correction](CONTRIBUTING.md#report-a-correction)

## Find a printing

Search by collector number or set, then select a language and finish. The collection's list, grid,
binder and card × language matrix share the filters. Open **Info** for the sources and correction
form. The grid groups the printings of a card by collecting category. Card details return to the
same collection filters, view and sort order; old gallery links open the collection grid.
A share link of the form `cards/<itemId>/` opens the
same printing as `card.html?item=<itemId>`. Its social preview uses an exact owner photograph
when one is available.

Open **Proxies** to select printings for a binder. Standard proxies print nine per A4 or US Letter
sheet, with their own gallery image, a marked low-resolution preview, or a text placeholder.
Use **Print proxies**, match the paper in the dialog, choose **Actual size** or **100%**, and
measure the 50 mm line. Jumbo proxies use separate sheets, one card per sheet and one series per
size, with the size marked on each sheet. SM05 prints at 144 × 201 mm and PRE 076 at 134 × 188 mm,
as measured on German cards. Unmeasured jumbos print at the SM05 size, marked provisional.
[Jumbo measurements](verification/evidence/issue-1369-jumbo-measurements-20261210/README.md)

The catalogue covers documented physical releases. A marketplace language filter is a starting
point for research. For example, the Spanish KSS 26 was digital-only. An unlisted printing or a
pending finish remains an open question. European and Latin-American Spanish are distinct editions
with different coverage. [Scope and caveats](DATA-GUIDE.md#scope-and-caveats--read-before-using)
explain how to interpret a gap.

## Use or maintain the data

| Task | Start here |
|---|---|
| Choose a download or interpret a JSON field | [Data guide and catalogue contract](DATA-GUIDE.md) |
| Query the SQLite database or maintain a personal have/need tracker | [SQL examples and tracker commands](DATABASE.md) |
| Check whether a source supports a language, finish or absence decision | [Evidence methodology](METHODOLOGY.md) |
| Identify a specimen or trace a decision | [Specimen register](verification/specimens.json), [photo archive](https://github.com/m4s-ai/snoredex-photos) and [owner adjudications](verification/owner_adjudications.json) |
| Review earlier investigations | [Evidence directory guide](verification/evidence/README.md) |
| Use the private owner photo inbox | [Upload, identify and publish a photo](verification/photo_inbox/README.md) |
| Change the project or check a release | [Working rules](AGENTS.md), [development workflow](verification/DEVELOPMENT-WORKFLOW.md) and [issue tracker](https://github.com/m4s-ai/snoredex-data/issues) |

## Build and check

From the repository root with Python 3.11:

```console
python scripts/regen.py --check --base origin/main
python -m http.server 8000
```

Open <http://localhost:8000/>. After changing source data, run `python scripts/regen.py` to rebuild
and validate the generated files.

### Commands

Run from the repository root.

```console
pip install -r requirements.txt
python -m playwright install chromium            # for the browser suite

python scripts/regen.py                          # build outputs; every code selftest and publication-tree check
python scripts/regen.py --check --base origin/main # observational; data/docs-only diffs skip unchanged-code tests
python scripts/regen.py --photos DIR             # the gate with the photo checkout's originals
python scripts/check.py                          # validate data/ (format, schema, references, rules)
python scripts/check.py --selftest               # each rule fires on exactly its own mutation
python scripts/check.py --photos DIR             # also: registered photographs exist with their bytes
python scripts/build.py                          # write the outputs into the repository
python scripts/build.py --check                  # fail if a committed output is stale; writes nothing
python scripts/build.py --out DIR                # write them elsewhere
python scripts/collection.py --help              # the personal tracker (DATABASE.md)
python scripts/expect.py SET NUMBER RARITY       # printings to look for before a card search (a guide)
python verification/test_site.py                 # browser suite (needs Chromium)
python scripts/publish.py --out _site            # build the Pages artifact, THEN verify it
python scripts/publish.py --out _site --verify
python verification/publication_audit.py         # once on the final commit: tree and candidate history
python verification/publication_audit.py --published # also fetched origin branches, PR heads and tags
```

Without `--base`, `regen.py` runs every step in `STEPS`. With a base, only data/docs changes may
skip unchanged-code selftests; data validation, build parity, links and publication-tree checks
always run. Code, schema and unknown paths retain the full suite. PR CI uses that selection on
both platforms; the weekly run and L4 Pages gate always run all selftests. Every
`--check` is observational: it creates and replaces nothing in the checkout. The `.sqlite` files
are compared by logical dump, never by bytes, because SQLite embeds its library version.

The separate P6/P7 audit checks the final commit's ancestry; P6 fails on a shallow clone
(`git fetch --unshallow` once). Run it once after the final commit and before pushing; a changed
head needs a new audit. Unpublished local branches are outside that candidate audit; how CI runs
the history audit is in [the development workflow](verification/DEVELOPMENT-WORKFLOW.md#publication-history-audit-in-ci).

### Working copies

The full history is large. Keep one full checkout and add parallel work as `git worktree add`, which
shares its objects. For reading code, data or documents, a partial sparse clone is enough:

```console
git clone --filter=blob:none --no-checkout --single-branch --no-tags https://github.com/m4s-ai/snoredex-data.git
git -C snoredex-data sparse-checkout set --no-cone /data/ /scripts/ /site/ /templates/ /.agents/ /.github/ "/*.md" /verification/photo_inbox/
git -C snoredex-data checkout main
```

It is for reading only: `check.py`, `regen.py`, the photo inbox and the history audit need the full
tree. Widen it with `git sparse-checkout disable`.

### Local CardCorpus comparison

Serve the repository and open <http://localhost:8000/comparison.html> to compare active catalogue
items with the pinned CardCorpus variants. This maintainer tool runs locally against
`site/cardcorpus-snorlax.json`. Its separate refresh command is `python scripts/cardcorpus_snapshot.py`.
The two catalogues count different units. An unmatched row records a gap in the comparison.
The owner's 2026-12-01 decision accepts the CardCorpus evidence for the English Jungle 27/64
highlighter error and white-border test print. [Source and attribution](THIRD_PARTY_NOTICES.md#cardcorpus-comparison-snapshot).

### Published versions

A merge updates the repository. The gated Pages workflow publishes a selected commit, so the live
catalogue may lag behind. Its footer identifies the deployment commit and time from
`collector_deployment.json`. Site redesigns increment `SITE_VERSION` in `scripts/build.py` and
the corresponding publish is tagged `v<N>`. The collector contract carries its own
`schemaVersion`. The publisher stamps script and stylesheet URLs with a content digest.

Applications, dashboards and other consumers read the published files, not the repository:
<https://www.snoredex.app/collector_catalogue.json>, <https://www.snoredex.app/snoredex.sqlite> and
<https://www.snoredex.app/snoredex-tracker-template.sqlite>, served with
`Access-Control-Allow-Origin: *`. Their freshness is the last approved publication.
<https://www.snoredex.app/collector_deployment.json> names its commit, time and catalogue fingerprint.
A consumer of more than one file checks that their fingerprints match and keeps its last matching
set while a CDN serves a mix (owner decision, 2026-12-10, #1416).

## Licence and authorship

M4S.Collection licenses the original code under PolyForm Noncommercial 1.0.0 and the original
data selection, arrangement and annotations under CC BY-NC-SA 4.0. Pokémon artwork and
third-party photographs have separate rights. See the [licence and attribution terms](LICENSE.md),
[third-party notices](THIRD_PARTY_NOTICES.md) and [AI declaration](AI-DECLARATION.md).

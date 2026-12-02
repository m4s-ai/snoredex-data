<!-- doc: role=public entry point for using the data; stage=public -->
# Snoredex Data

**Which Snorlax Pokémon cards (Relaxo, Ronflex, Kabigon …) were really printed — in which language
and finish — checked against evidence, not marketplace listings.** A marketplace tells you which
languages a card is *sold* in. This project records which ones were actually *printed*, and names
the evidence for each.

### 👉 [Open the collection](https://m4s-ai.github.io/snoredex-data/)

A sortable, filterable table of every confirmed physical printing, with its evidence, TSV export
and a correction link on every row, plus an artwork gallery. Nothing to install. Each deployment is
a manual, gated workflow run — merging never publishes — so the live site can lag `main`.

## What this is, and what it is not

- **Marketplace availability is not a print manifest.** Ask Cardmarket about `KSS 26` (XY Kalos
  Starter Set) and it offers 17 languages; far fewer were physically printed, and the Spanish
  version is digital-only (owner adjudication OA-20261001-U0482). Every inherited language claim is
  therefore re-checked against positive evidence — an official database, an inspected card, a fan
  wiki, or an exact card photograph — and each piece of evidence is named, ranked and dated.
- **Positive evidence only.** A source that fails to list a printing has a gap; it has not proved
  the printing does not exist. Only the collection owner settles an absence, recorded in
  `verification/owner_adjudications.json`. `not-printed` means no regular release; a proof copy or an
  error card is a separate category.
- **`pending` means not yet established — never proven absent.** Nothing here claims
  non-existence by silence.
- **Not a complete all-locality catalogue.** The catalogue grew from a frozen Cardmarket-derived
  candidate universe ([`legacy-cardmarket-baseline.json`](legacy-cardmarket-baseline.json)) plus
  separately evidenced source-first admissions, with source and locality gaps kept explicit.
- **Latin-American Spanish has gaps.** European and LATAM Spanish are physically distinct editions;
  Cardmarket does not carry LATAM at all, so the retained LATAM printings are a positive slice, not
  a complete list.

[DATA-GUIDE.md](DATA-GUIDE.md#scope-and-caveats--read-before-using) has the full list of caveats;
read it before building on the data. [METHODOLOGY.md](METHODOLOGY.md) explains how a claim becomes
a fact.

## The files

| File | What it is |
|---|---|
| [`data/`](data/printings.json) | The canonical model, edited by hand and checked: `printings.json` (one record per catalogue item), `sets.json`, `images.json`, `evidence.json`, `claims.json`, and `social.json` for the printings shared on social media |
| [`collector_catalogue.json`](collector_catalogue.json) | The versioned collector-app contract 1.1.0, with its [schema](collector_catalogue.schema.json) |
| [`snoredex.sqlite`](snoredex.sqlite) | The same facts as an application database; start from the `app_*` views ([DATABASE.md](DATABASE.md)) |
| [`snoredex-tracker-template.sqlite`](snoredex-tracker-template.sqlite) | A blank personal have/need tracker; manage your copy with `scripts/collection.py` |
| [`index.html`](index.html), [`gallery.html`](gallery.html) | The collection as list, grid, binder or card × language matrix, sharing one set of filters; and the artwork gallery |
| [`comparison.html`](comparison.html) | Local maintainer tool, not on the public site: every active catalogue item beside the retained [CardCorpus](https://github.com/cardcorpus/pokemon-card-dataset) Snorlax slice (CC BY 4.0), with the variants that match in neither direction; CardCorpus is accepted for that comparison and, by owner decision of 2026-12-01, as the basis of the English Jungle 27/64 highlighter-error and white-border test-print printings |
| [`verification/owner_adjudications.json`](verification/owner_adjudications.json), [`verification/specimens.json`](verification/specimens.json) | Owner decisions and the register of inspected physical specimens; the photographs it names live in [`m4s-ai/snoredex-photos`](https://github.com/m4s-ai/snoredex-photos) under `verification/specimens/` |

The catalogue, both pages, the database and the tracker template are built from `data/` by
`scripts/build.py`; never edit them by hand.

The gallery and table open card details at `card.html?item=<itemId>`, which loads the printing and
its image from the current catalogue. The Pages artifact also serves a share URL `cards/<itemId>/`
for every printing, built from the data and opening the same detail view; its link preview is the
printing's own exact owner photo, and a printing without one shares without an image. The printings
shared on social media, with their short links and post permalinks, are in `data/social.json`
([DATA-GUIDE.md](DATA-GUIDE.md#the-six-files-in-data)).

## Build and check

Python 3.11, standard library only; `requirements.txt` (Playwright) is for the browser suite.

```console
python -m pip install -r requirements.txt
python -m playwright install chromium
python scripts/regen.py           # build outputs; all selftests and publication-tree checks
python scripts/regen.py --check --base origin/main  # observational; unchanged-code selftests may be skipped
python verification/publication_audit.py            # once after the final commit, before pushing
python -m http.server 8000        # serve the site locally at http://localhost:8000/
```

The fast path always checks the current data, generated outputs, links and publication tree. Code,
schema and unknown file changes run the complete selftest suite. CI checks the committed history
once on Linux against the real PR head (the model/build gate still checks the merge tree);
pushes to `main` include the fetched permanent PR heads, and Pages keeps the full
L4 gate and artifact approval. The complete selftest suite also runs weekly. The history scanner
reuses immutable blob results by matching-policy fingerprint, independently of comments and cache code.

Three versions stay apart. The catalogue contract (`collector_catalogue.json` `schemaVersion`)
changes only with an incompatible field or identity change. The site's major version
(`SITE_VERSION` in `scripts/build.py`, shown in the footer) is raised by hand for a redesign of the
public site, and that publish is tagged `v<N>`. Each deploy itself is identified by
`collector_deployment.json` (commit and time, shown in the footer on Pages). `scripts/publish.py`
stamps every `site/` stylesheet and script link with its content digest, so a browser never pairs a
new page with a cached asset from the previous deploy.

`comparison.html` is a local maintainer tool, linked from no page and never published to Pages
(owner decision, 2026-12-01). It reads a pinned CardCorpus snapshot (`site/cardcorpus-snorlax.json`) and makes no
external requests; `python scripts/cardcorpus_snapshot.py` refreshes the snapshot over the network.

[`AGENTS.md`](AGENTS.md) has the working rules; the
[issue tracker](https://github.com/m4s-ai/snoredex-data/issues) has the current priorities.

## Report a correction

Wrong row, missing printing, a card in your hand that the data calls `pending`: every row on the
site has a **Report a correction** link in its **Info** details that pre-fills what the data records. No Git, Python or setup is
needed. [`CONTRIBUTING.md`](CONTRIBUTING.md) explains what counts as evidence. The one thing that is
not a correction: *"it isn't listed on some site, so it does not exist."*

## Licence, attribution and AI transparency

A mixed work, and explicitly **not** OSI open source: **PolyForm Noncommercial 1.0.0** for the
code, **CC BY-NC-SA 4.0** for the data selection, arrangement and annotation. Card images,
artwork, names and trademarks are third-party rights this project does not hold and does not
grant. See [`LICENSE.md`](LICENSE.md) and [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

Development used AI in a human-directed copilot workflow, declared in
[`AI-DECLARATION.md`](AI-DECLARATION.md).

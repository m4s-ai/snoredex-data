<!-- doc: role=how to report a correction; stage=public -->
# Contributing

This project is asking for one specific kind of help: **tell us where the data is wrong.**

You do not need to know Python, Git, or anything about how the repository is built. If you own
Snorlax cards, or you have a photo, a listing, or an official checklist that contradicts what the
site shows, that is the contribution we want.

## Report a correction

Open the collection page, find the row that is wrong, open its **Info** details and use **Report a correction**. The link
pre-fills the row identity and everything the site currently records, so in most cases you only
tick the right boxes and describe what is wrong.

If you would rather start from scratch:
[open a printing correction](https://github.com/m4s-ai/snoredex-data/issues/new?template=printing-correction.yml).

For a photograph, include the listing or source page and a direct image link when available.
Say whether the card is yours and which details you can actually read or inspect. If an image is
cropped, unclear, or has an unknown origin, say so; an identifiable card can still help even when
its foil treatment cannot be established. Label additional photos so we can match each one to
the card and source it supports.

## The one rule that matters

**Positive evidence only. An absence is not evidence.**

A source failing to list a printing is a gap in that source, not proof the printing does not
exist. This rule is not pedantry — an absence argument once produced a false correction here that
had to be reverted.

Concretely:

- **"I have this card in hand"** is a contribution. Record who inspected it and what they observed;
  a contributor report does not automatically become a collection-owner attestation.
- **"Here is a photo / a listing / an official checklist entry"** is a contribution.
- **"It isn't on <site>, so it must not exist"** is not, and will be closed.

The same rule explains a word you will see everywhere on the site. **`pending` means *not yet
established*, never *does not exist*.** If a finish shows as pending, the project is not claiming
the card is unavailable in that finish — it is saying nobody has shown us one yet. There is
nothing to correct unless you have actually seen it.

## How your report is graded

Evidence is ranked, and the ranking is public: see
[the ladder in `METHODOLOGY.md`](METHODOLOGY.md#how-a-claim-becomes-a-fact); every provider and its
tier is listed in [`data/evidence.json`](data/evidence.json). Tiers 1-3 grade external evidence,
strongest first; tier 5 marks what is *not* external evidence.

**An inspected physical specimen is tier 1.** Exact seller or catalogue photographs and
collection-owner attestations are tier 2. A photograph supports only details actually visible on
the card, not unverified listing metadata. Specimen reports have overturned three databases at once
here: TCGdex, pokumon and Bulbapedia all recorded `XYPR 179` as English-only until photographs of
the German, Italian, Spanish and Portuguese cards proved otherwise.

Absence is the one thing this ladder does not settle by rank — **no source settles it, at any
tier**. Converging evidence from dependable sources is what the collection owner weighs, and
deciding which way it points is their call, recorded separately as an adjudication and never
credited to a single provider. So *"it isn't listed anywhere"* is not a correction, however many
places you looked. [How absence is handled](METHODOLOGY.md#how-absence-is-handled) explains why.

One consequence worth knowing: **"not printed" here means no regular release.** A proof copy or an
error card is a different category, so finding one does not overturn a decision — but it is still
worth telling us about.

A correction does not need to reach the top of the ladder to be worth filing.

## What happens next

A correction is triaged, checked against the ladder above, and either applied with its source
recorded in `data/`, or closed with the reason stated in the issue. Every claim in the dataset
traces back to a source, so an accepted correction adds one — it never lands as an unattributed
edit. A photograph you supply is filed as a numbered specimen record with its image and source, so
it stays checkable after the listing or issue attachment is gone.

## Scope

- **Physical cards only.** Online and live code cards are deliberately excluded.
- **Spanish locality is required.** From *Journey Together* (2025) onward, Latin-American Spanish
  is a physically distinct edition and is in scope, but it has no rows in the legacy Cardmarket
  universe. Pick `WEST / es-ES` or `LATAM / es-419` in the form; never submit an unqualified
  Spanish claim.
- Before reporting, it is worth skimming
  [Scope and caveats](DATA-GUIDE.md#scope-and-caveats--read-before-using) — some surprising values are
  documented limitations rather than errors.

## Changing the code or data directly

Pull requests are welcome but are not the expected path, and a data change made without a source
will not be merged. The facts live in `data/` and are edited by hand, with each record naming its
source; `scripts/check.py` validates them. The catalogue, the two pages, the database and the
tracker template are generated from `data/` by `scripts/build.py` and must never be hand-edited.

Before opening a pull request, run the same gate CI runs:

```console
python -m pip install -r requirements.txt
python -m playwright install chromium
python scripts/regen.py --check
```

That runs the data checks, the build comparison and the publication audit. Pull requests that change
page code also run the Chromium browser suite (`python verification/test_site.py`).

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

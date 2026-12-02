<!-- doc: role=reporting corrections and contributing changes; stage=public -->
# Contributing to Snoredex

## Report a correction

Open the affected printing in the [collection](https://m4s-ai.github.io/snoredex-data/).
Choose **Info → Report a correction** to prefill the record. For a missing printing, use the
[printing correction form](https://github.com/m4s-ai/snoredex-data/issues/new?template=printing-correction.yml).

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
Each factual change needs its supporting source. Follow the [build and review commands](AGENTS.md#commands)
and the [development workflow](verification/DEVELOPMENT-WORKFLOW.md). For collection and gallery
assets, see the [gallery workflow](verification/GALLERY-WORKFLOW.md).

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

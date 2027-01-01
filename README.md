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
Every printing has its own static page at `cards/<itemId>/`, complete without JavaScript; older links
of the form `card.html?item=<itemId>` open it. Its social preview uses an exact owner photograph
when one is available and the site's own graphic otherwise.
Every page has the same menu: Collection, Artworks, Languages, What's new and About. `about/` explains how to read the data
and holds the exports, the ways to correct it, the sources and the licence.
One overview page per language at `languages/<language>/` lists all of its printings (#1760); `languages/` shows them all side by side.
`names/` lists the printed Snorlax names in every language, ready to copy (#1794); each card page copies its own search term.
`artworks/` shows every documented artwork once, oldest first; an artwork with several printings has its own page at
`artworks/<artworkGroupId>/` that lists them all by release date (#1795).
`new/` shows the printings and owner photographs recorded in the last 90 days, `feed.xml` the same as an Atom feed (#1790).

The catalogue covers documented physical releases. A marketplace language filter is a starting
point for research. For example, the Spanish KSS 26 was digital-only. An unlisted printing or a
pending finish remains an open question. European and Latin-American Spanish are distinct editions
with different coverage. [Scope and caveats](DATA-GUIDE.md#scope-and-caveats--read-before-using)
explain how to interpret a gap.

## Print proxies

Open **Proxies** to select printings for a binder. Standard proxies print nine per A4 or US Letter
sheet, with their own gallery image, a marked low-resolution preview, or a text placeholder.
Use **Print proxies**, match the paper in the dialog, choose **Actual size** or **100%**, and
measure the 50 mm line. Jumbo proxies use separate sheets, one card per sheet and one series per
size, with the size marked on each sheet. SM05 prints at 144 × 201 mm and PRE 076 at 134 × 188 mm,
as measured on German cards. Unmeasured jumbos print at the PRE 076 size, marked provisional.
[Jumbo measurements](verification/evidence/issue-1369-jumbo-measurements-20261210/README.md)

## Downloads

Applications, dashboards and other consumers read the published files, not the repository:
<https://www.snoredex.app/collector_catalogue.json>, <https://www.snoredex.app/snoredex.sqlite> and
<https://www.snoredex.app/snoredex-tracker-template.sqlite>, served with
`Access-Control-Allow-Origin: *`. Their freshness is the last approved publication.
<https://www.snoredex.app/collector_deployment.json> names its commit, time and catalogue fingerprint.
A consumer of more than one file checks that their fingerprints match and keeps its last matching
set while a CDN serves a mix (owner decision, 2026-12-10, #1416).

A merge updates the repository; the live files change only with the next approved publication. The
site's footer names the deployment commit and time.

## Report a correction

Open the printing's **Info → Report a correction**, or **Found a mistake?** on its card page, which also has a way
without a GitHub account. For a missing printing, follow [reporting a correction](CONTRIBUTING.md#report-a-correction).
A correction needs the source or photograph that shows it.

## Preview locally

With Python 3.15 (3.13 works too), from the repository root:

```console
python scripts/publish.py --out _site
python -m http.server 8000 --directory _site
```

Open <http://localhost:8000/>. To change the data or the page and check a release, follow
[build and check](CONTRIBUTING.md#build-and-check).

## Use or maintain the data

| Task | Start here |
|---|---|
| Choose a download or interpret a JSON field | [Data guide and catalogue contract](DATA-GUIDE.md) |
| Query the SQLite database or maintain a personal have/need tracker | [SQL examples and tracker commands](DATABASE.md) |
| Check whether a source supports a language, finish or absence decision | [Evidence methodology](METHODOLOGY.md) |
| Identify a specimen or trace a decision | [Specimen register](data/specimens.json), [photo archive](https://github.com/m4s-ai/snoredex-photos) and [owner adjudications](data/owner_adjudications.json) |
| Review earlier investigations | [Evidence directory guide](verification/evidence/README.md) |
| Design a page or a building block | [Style guide](STYLEGUIDE.md) |
| Use the private owner photo inbox | [Upload, identify and publish a photo](apps/photo_inbox/README.md) |
| Change the project or check a release | [Working rules](AGENTS.md), [development workflow](verification/DEVELOPMENT-WORKFLOW.md) and [issue tracker](https://github.com/m4s-ai/snoredex-data/issues) |

## Licence and authorship

M4S.Collection licenses the original code under PolyForm Noncommercial 1.0.0 and the original
data selection, arrangement and annotations under CC BY-NC-SA 4.0. Pokémon artwork and
third-party photographs have separate rights. See the [licence and attribution terms](LICENSE.md),
[third-party notices](THIRD_PARTY_NOTICES.md) and [AI declaration](AI-DECLARATION.md).

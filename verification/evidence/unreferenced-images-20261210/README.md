<!-- doc: role=record of the unreferenced preview and thumbnail removal; stage=reference -->
# Unreferenced previews and thumbnails, removed 2026-12-10 (#1419)

[`removed.tsv`](removed.tsv) lists every removed file with its former public URL, SHA-256 and size.
The bytes stay reachable in the Git history.

## Checks on `main` 80a6adfc

- **Current tree:** no tracked non-image file names any of them by path or SHA-256. This includes
  `verification/archive/` and `verification/evidence/`. Hits on the bare file name all pointed to
  the Cardmarket images directly under `images/`, not to `images/previews/` or `images/thumbs/`.
- **Earlier public states:** the catalogue, `data/` (including `data/social.json`), `site/`,
  `templates/` and `index.html` never named them in any commit. Only the old `gallery.html`
  embedded 326 thumbnails and 5 JPEG previews, from 2026-11-04 until commit e2b6dd32 (2026-11-08).
  Pages served those states from 2026-11-05 to 2026-11-06. `gallery.html` is now a redirect.
  The `lastReference` column marks these files.
- **Photo inbox:** neither the code, the overview nor the job data uses these paths.

All 1240 files were deleted. Nothing referenced them any more, and the only earlier use was inside
the replaced gallery page.

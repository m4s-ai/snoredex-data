<!-- doc: role=record of the unused gallery image removal; stage=reference -->
# Gallery images no printing shows, 2026-12-26

`images/gallery/` held renditions that later rounds had replaced. It now holds exactly what
`data/images.json` names, and `scripts/check.py` keeps it that way.

- [`removed.tsv`](removed.tsv) lists the renditions no text file named any more, with their size. Each
  file name is the SHA-256 of its bytes. They were deleted after a look at every one: all are crops of
  specimen photographs whose originals stay in the photo repository.
- `superseded/` holds the renditions that an earlier round's record still names as
  `images/gallery/<sha256>.webp`, moved here under the same file name.

The bytes of the deleted files stay reachable in the Git history. The specimen previews became WebP
in the same change; records from before it name them as `.png` or `.jpg`.

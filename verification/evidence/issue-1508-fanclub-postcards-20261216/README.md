<!-- doc: role=Fan Club postcard size measurement for the proxy print series; stage=reference -->
# Fan Club special postcard sizes (#1508, 2026-12-16)

A collector scanned each of the three Pokémon Card Fan Club special postcards on a flatbed scanner,
beside the back of a standard Japanese card. The owner linked the uploads on 2026-12-16. The scans are
filed as SPEC-1769 (Tropical Present, 1999), SPEC-1770 (Tropical Present, 2001) and SPEC-1771 (New
Century Present).

## Method

- The scale comes from the height of the standard card in the same scan, taken as 88 mm. That height
  was read as the median length of the card's run of non-background pixels across a band of columns.
  Its spread was at most a few pixels.
- The postcard's four edges were fitted as straight lines on the same background threshold. The face
  was cut along them with `verification/gallery_prepare.extract`. Width and height are the corrected
  face's pixel size times that scale.
- The two cards touch in every scan, so the standard card's width could not be read separately. The
  scale assumes the scanner samples both axes equally.

| Specimen | Face in px | Scale in mm/px | Width × height in mm |
|---|---:|---:|---:|
| SPEC-1769 | 1141 × 1721 | 0.0851 | 97.1 × 146.5 |
| SPEC-1770 | 1144 × 1725 | 0.0851 | 97.4 × 146.8 |
| SPEC-1771 | 1133 × 1716 | 0.0856 | 97.0 × 146.9 |

## Use in the proxy print

All three print at **97 × 147 mm** (±1 mm), the format `jumbo-postcard` in `PROXY_SIZES` in
`site/app.js`. That replaces the provisional SM05 size of 144 × 201 mm. The owner accepted the
scan comparison as the measurement on 2026-12-16.

## Finish

Each postcard is non-holo. Pokumon's exact card page names the finish `Non Holo`, and its picture
matches the scan. Each scan shows the whole face, artwork included, as a flat matte print without
foil, texture or metallic reflection. The page URLs, the finish field and the picture hashes are kept
in `pokumon-finish.json`. The owner ruled on 2026-12-16 that a promo exists only in the finishes
its evidence shows. Each postcard's list is therefore closed at non-holo by an owner decision in
`verification/owner_adjudications.json`.

Pokumon also lists a July 1999 Tropical Present by Naoyo Kimura. Its artwork shows Marill,
Magikarp, Lapras and Tentacruel, not Snorlax, so it is not a catalogue printing.

## Release dates

`release-dates.json` keeps each postcard's printed marks and four sources: CardCorpus, WikiDex,
Pokumon and PokeBoon. None of them gives a day. Where a source's month contradicts the card's own
print, the print wins and only the year is kept.

- **Tropical Present 1999 (SPEC-1769): 1999.** The card is printed as a summer holiday special
  postcard. The January to June 1999 the wikis give is the GET point qualifying period that
  CardCorpus describes, not the release month.
- **Tropical Present 2001 (SPEC-1770): 2001.** The card is printed `2001/Summer`.
- **New Century Present (SPEC-1771): 2000, flagged approximate.** All four sources give 2000, and
  the wikis say summer 2000. The card is printed as a New Year special postcard that names the new
  century, so the summer cannot be its release, and a mailing for New Year 2001 is not ruled out.

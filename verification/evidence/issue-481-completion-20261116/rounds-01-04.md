<!-- doc: role=dated gallery research decisions; stage=history -->
# Gallery research, rounds 01–04

[Return to the gallery research index](README.md#round-records). Each section records what was known at the time. The linked packet contains its original inputs, source decisions and verification results. File names quoted in a round refer to that packet.

[Round 01](#round-01) · [Round 02](#round-02) · [Round 03](#round-03) · [Round 04](#round-04)

## Round 01

Packet: [source-map.json](../issue-481-gallery-gap-01-20261108/source-map.json).

The [frozen round](https://github.com/m4s-ai/snoredex-data/issues/481#issuecomment-6726889800)
covers the first 20 image needs in the Jungle artwork group. Sources were searched and inspected
on 2026-11-08. [Selected fronts](https://github.com/m4s-ai/snoredex-data/issues/481#issuecomment-6727240815)
were recorded before import.
The [English 11/64 first-edition source update](https://github.com/m4s-ai/snoredex-data/issues/481#issuecomment-6727319233)
records the replacement for an early candidate whose usable front fell below 600 pixels.

Ten seller photographs have a complete readable face and a compatible edition area. For Western
Jungle, the existing owner-reviewed number-to-finish mapping supplies the finish. The unnumbered
Japanese Jungle card displays No.143 as the Pokédex species number and shows stars and circles in
the foil. The intake links each photo to its existing finish-printing ID.

`raw/` retains the received WebP bytes. Pillow 13.0.0 decoded each original at its native size
into an unedited PNG for the canonical SPEC importer. Each reopened PNG matched the decoded
original's mode, dimensions and pixels. `source-map.json` records both hashes, dimensions,
the listing and image URLs and the inspected crop coordinates. `manifest.json` replays intake
from the retained PNGs. Text, stamp and set-symbol checks used visual inspection at source
resolution. Tesseract was unavailable.

### Remaining image needs

| Item ID prefix | Target and search | Finding and next lead |
| --- | --- | --- |
| `item-0bfa6f3f` | Italian 27/64 first edition, `Snorlax 27/64 Jungle prima edizione italiano` | The [first photo](https://www.ebay.it/itm/287121716010) obscures part of the artwork with glare, and the [second](https://www.ebay.it/itm/267591694968) obscures rules text. Seek a diffuse-lit front. |
| `item-7e440522` | Dutch 11/64 Unlimited, `Snorlax 11/64 Jungle Nederlands Unlimited` | Retained SPEC-0041 fails the earlier front review. The marketplace search exposed first-edition and English offers. Seek a Dutch front with the edition area fully visible. |
| `item-9379b3ed` | Portuguese 11/64 first edition, `Snorlax 11/64 Jungle Holo português 1ª edição` | The [seller listing](https://www.ebay.com/itm/397923018972) did not expose a retrievable front here. Other offers were ambiguous on edition. Seek a verified slab scan or a raw seller front with the stamp visible. |
| `item-a371c960` | Portuguese 27/64 first edition, `Snorlax 27/64 Selva primeira edição português` | Search exposed catalogue or price context and translated English listings. SPEC-0120 did not meet the earlier image review. Seek a Portuguese collector or grading scan showing the stamp and 27/64. |
| `item-bffdd1fe` | Spanish 11/64 first edition, `Snorlax 11/64 Jungla primera edición español holo` | Existing SPEC-0129/0130 did not meet the earlier image review. Slab listing leads did not yield a retrievable qualifying front. Seek a direct grading front with visible Spanish rules text and stamp. |
| `item-e416ec54` | Dutch 27/64 Unlimited, `Snorlax 27/64 Jungle Nederlands ongelimiteerd` | SPEC-0042/0043 did not meet the earlier image review. The [Marktplaats search](https://www.marktplaats.nl/q/snorlax%2Bjungle/) returned a first-edition Dutch lead and unverified-language offers. Seek a complete Dutch Unlimited seller photo. |
| `item-f36fcf4e` | English Base Set 2 30/130, `Snorlax 30/130 Base Set 2 front` | Both [seller views](https://www.ebay.com/itm/406284938703) are soft around the collector number and small print. Seek a sharper scan with the Base Set 2 symbol visible. |
| `item-183b9f73` | German 27/64 first edition, `Relaxo 27/64 Dschungel 1. Edition deutsch` | Seller and slab listings did not expose an inspectable original. Follow the [individual listing](https://www.ebay.de/itm/168565349539) or an exact grading scan. |
| `item-af566729` | German 27/64 Unlimited, `Relaxo 27/64 Dschungel deutsch unlimitiert` | The [individual listing](https://www.ebay.de/itm/158221627972) did not expose an inspectable original. A German price page explicitly uses an English fallback. Seek a complete German front. |
| `item-742c2d85` | French 27/64 first edition, `Ronflex 27/64 Jungle première édition français` | The [front](https://www.ebay.fr/itm/800651118387) shows the edition stamp and number but glare covers part of the rules text. Seek a diffuse-lit or flatbed front. |

## Round 02

Packet: [source-map.json](../issue-481-gallery-gap-02-20261109/source-map.json).

The [target freeze](https://github.com/m4s-ai/snoredex-data/issues/481#issuecomment-6734420218)
covers 20 image needs in gallery order. The [source freeze](https://github.com/m4s-ai/snoredex-data/issues/481#issuecomment-6734496417)
records the choices inspected on 2026-11-09.

Twelve seller fronts show the exact existing printings. The Toretoku catalogue front is a
representative render for the confirmed Japanese 261/XY-P Holo entry. It retains the Japanese
text, printed number, Pokémon Pan logo and speckled artwork and is used as gallery media only.

`raw/` retains the original seller photograph WebPs. The Toretoku WebP is kept in the local
research workspace because it embeds contact fields. The source map retains its original URL and
hash. The gallery-only PNG carries no embedded metadata. Pillow 13.0.0 decoded each to PNG without cropping or resampling.
The reopened PNGs matched the decoded original pixels, mode and dimensions. The two hashes,
provenance, decoded dimensions and crop corners are in `source-map.json`. The SPEC importer can
replay the photographs from `manifest.json`. Text, edition and card features were inspected visually
at source resolution. Local Tesseract was unavailable.

One eBay listing advertised Legendary Collection 64/110 but its front showed the Jungle
flower and 27/64. The batch uses the separately inspected 64/110 copy showing the Legendary
Collection symbol and number.

### Round 02 image needs

| Item ID prefix | Target and search | Finding and next lead |
| --- | --- | --- |
| `item-350b3703` | Japanese 261/XY-P reverse holo, `261/XY-P カビゴン ポケモンパン キラ` | Toretoku and PokéBoon show speckling within the artwork. They do not identify a reverse finish. The reverse-holo claim is still marketplace-only. Seek a complete front with independently visible reverse treatment. |
| `item-1b4fff85` | Portuguese XY179 Holo, `Snorlax XY179 português original foto Copag` | The MYP and Shopee leads did not yield a suitable large original in this pass. Existing SPEC-0057 and SPEC-0695 were rejected in #479. Seek a sharp Portuguese front with clearly visible cosmos foil. |
| `item-1c8618e5` | Italian XY179 Holo, `Snorlax XY179 italiano promo foto` | The [Subito listing](https://www.subito.it/hobby-collezionismo/snorlax-xy179-black-star-promo-holo-ita-lucca-661738055.htm) did not yield an accessible original. Existing SPEC-0467 and SPEC-0698 failed width or focus review. Seek an Italian front with no sleeve glare. |
| `item-73a2d023` | German XY179 Holo, `Relaxo XY179 Holo Deutsch Foto` | Ricardo photos are 900 × 1200 frames but the card is roughly 480 px wide at best. Existing SPEC-0128 and SPEC-0696 are not sharp enough. Seek a closer German front. |
| `item-13fdeb56` | Japanese 062/088 first edition, `カビゴン 062/088 1ED 神秘なる山` | The [eBay original](https://www.ebay.com/itm/377577746872) has a white reflection over the rules text. Alternate detail is incomplete. The [Mercari source](https://jp.mercari.com/item/m20822162158) returned HTTP 403 for the original. Seek a diffuse-lit front. |
| `item-49f8c50e` | German Skyridge 100/144 non-holo, `Relaxo 100/144 Skyridge deutsch non holo` | The [German listing](https://www.ebay.de/itm/960027121549) did not expose an inspectable original. The accepted German reverse photo shows a different finish. Seek a full front with the regular e-Reader code. |
| `item-5c100e8b` | Italian Skyridge 100/144 reverse holo, `Snorlax 100/144 Skyridge reverse italiano` | SPEC-0113 is below the effective minimum in its slab. The [individual Italian listing](https://www.ebay.de/itm/358747551423) was unavailable. Seek a raw photo or higher-resolution grading scan. |

## Round 03

Packet: [source-map.json](../issue-481-gallery-gap-03-20261109/source-map.json).

The [target freeze](https://github.com/m4s-ai/snoredex-data/issues/481#issuecomment-6734762852)
covers 20 image needs in gallery order. The [source freeze](https://github.com/m4s-ai/snoredex-data/issues/481#issuecomment-6734879128)
records the choices inspected on 2026-11-09.

Eleven seller photographs show complete fronts of existing printings. The FireRed & LeafGreen
English and German reverse sources visibly show the Poké Ball treatment. The Italian front
shows foil inside the artwork and a plain rules area. Its regular Holo assignment supersedes the
Italian Reverse label in the source freeze. For Dragon Frontiers, the existing
number-and-stamp evidence distinguishes the two treatments. One French offer titled Reverse
shows the unstamped Holo front, and a different French source shows the Reverse set logo.
The included photos are linked to the respective existing printing IDs.

`raw/` retains the received WebPs, whose metadata contains image technical fields only.
Pillow 13.0.0 decoded them to unedited PNGs. Each reopened PNG matched the original decoded
pixels, mode and dimensions. `source-map.json` records the two hashes, dimensions, sources and
crop coordinates. `manifest.json` replays the retained SPEC inputs. Text and visible marks were
inspected at source resolution. Local Tesseract was unavailable.

### FireRed, Rocket and Dragon Frontiers image decisions

| Item ID prefix | Target and search | Finding and next lead |
| --- | --- | --- |
| `item-e143b77c` | Italian Skyridge 100/144 non-holo, `Snorlax 100/144 Skyridge italiano non holo` | The [Subito listing](https://www.subito.it/hobby-collezionismo/snorlax-100-144-skyridge-e-reader-2003-carta-ita-bologna-665672062.htm) did not expose an original here. SPEC-0113 depicts Reverse. Seek a complete Italian front with the standard e-Reader code. |
| `item-a70dc0f2` | Japanese PCG1 074/082 first edition non-holo, `カビゴン PCG1 074/082 1ED` | The [Toreca Camp listing](https://torecacamp-pokemon.com/products/rc_ituqxxoljus4_c1qx) and Hareruya returned HTTP 429 for the request. The inspected eBay lead shows visible foil. Seek a complete front for the stored finish and edition. |
| `item-aef59bce` | Japanese PCG1 074/082 Unlimited non-holo, `Snorlax 074/082 Unlimited Flight of Legends` | The [retrieved face](https://www.ebay.com/itm/178543821625) visibly shows foil within the artwork. It cannot supply the stored non-holo image. Keep the finish records as they are and seek a front matching the target. |
| `item-df142d0a` | Italian FireRed & LeafGreen 15/112 Reverse Holo, `Snorlax 15/112 RossoFuoco VerdeFoglia reverse italiano` | The reviewed Italian front shows the regular Holo treatment. Seek a complete Italian front with the Poké Ball in the rules area. |
| `item-93f15213` | German FireRed & LeafGreen 15/112 Holo, `Relaxo 15/112 Feuerrot Blattgrün Holo deutsch` | The [shop lead](https://shpnpokestore.de/products/pokemon-karte-holo-relaxo-15-112-deutsch-kopie) returned HTTP 429. The reviewed German Reverse shows the Poké Ball in the rules area. Seek a full regular Holo front. |
| `item-2575f68f` | Japanese PCG3 062/084 Unlimited Holo, `R団のカビゴンex 062/084 アンリミ` | The [auction front](https://hibid.com/en/lot/319352667/pokemon-rockets-snorlax-ex-062-084-unlimited-japa) is at most 576 px wide. Other leads were inaccessible. Existing owner photographs have a thumb over a corner. Seek a complete larger front. |
| `item-669de0c0` | Japanese PCG9 001/068 first edition Holo, `Snorlax delta 001/068 1st edition Japanese` | The [graded photos](https://www.ebay.com/itm/318726829108) are too small after excluding the slab. A larger raw photo shows no stamp. Seek an unobstructed view of the marked edition. |
| `item-77994710` | Italian Dragon Frontiers 10/101 Reverse, `Snorlax 10/101 Isola dei Draghi reverse italiano` | Searches did not surface a qualifying marked Italian original. SPEC-0662 shows the unstamped Holo. Seek a complete front showing the Italian set logo. |
| `item-c64e770b` | German Dragon Frontiers 10/101 Reverse, `Relaxo 10/101 Dragon Frontiers Stempel deutsch` | The two Kleinanzeigen originals are 720 px-wide frames. Their actual card widths fall below 600 px. The regular German Holo is an alternate finish. Seek a closer, glare-free stamped front. |

## Round 04

Packet: [source-map.json](../issue-481-gallery-gap-04-20261109/source-map.json).

The [target freeze](https://github.com/m4s-ai/snoredex-data/issues/481#issuecomment-6736556115)
lists the 20 image needs in gallery order. The [source freeze](https://github.com/m4s-ai/snoredex-data/issues/481#issuecomment-6736607704)
records the nine selected sources and their effective widths on 2026-11-09.

The full auction photograph of the English Dragon Frontiers card shows the unstamped Holo front.
Diamond & Pearl and Rising Rivals regular, reverse and crosshatch finishes were compared on the
visible rules area. The Japanese DP-P promo shows sparkle foil within the artwork and the
Domino's logo. Each gallery image is scoped to its existing printing.

Six SPEC files retain the downloaded JPEG bytes. Three sources contain additional metadata.
Their retained PNGs preserve the decoded pixels, colour mode and dimensions, and omit the
metadata. The source map records both hashes, source links, crop coordinates and effective width.
The observation manifest replays from the retained SPEC files. The image review used the
original-resolution faces and printed marks. Local Tesseract was unavailable.

### Remaining Diamond and Pearl and Rising Rivals image needs

| Item ID prefix | Target | Finding and next lead |
| --- | --- | --- |
| `item-9cec74ef` | Japanese DP1 DPBP#174 Unlimited non-holo | SPEC-0581 narrows to about 550 px at its far edge. The [Mercari pair](https://jp.mercari.com/item/m85956878766) shows two editions in one frame and both are below the width threshold. Seek a closer, unobstructed Unlimited front. |
| `item-1f538f9c` | Italian DP 37/130 non-holo | Searches for `Snorlax 37/130 Diamante e Perla italiano` found [catalogue information](https://cotemon.app/it/cards/dp1/37-snorlax) and English seller fronts. Seek a complete Italian photo of the regular printing. |
| `item-468fb4c4` | European Spanish DP 37/130 non-holo | The [Spanish index](https://www.cardaly.fr/es/cote/pokemon/snorlax-37-130--dp1-37) is a price and identity lead. Searches for `Snorlax 37/130 Diamante y Perla castellano` returned English photos or different cards. Seek the Spanish card face. |
| `item-58c53aa9` | French DP 37/130 Reverse Holo | French reverse searches reached [market data](https://project151.fr/carte/dp1-37/ronflex-37) and a regular scan. Seek the French front with visible foil in the rules area. |
| `item-6b4ab492` | French DP 37/130 non-holo | The [PokéCardex scan](https://www.pokecardex.com/carte/3601) is 444 × 620 px. The [seller lead](https://www.ebay.fr/itm/135784327221) did not yield a qualifying original. Seek a full larger French front. |
| `item-caa17c85` | German DP 37/130 Reverse Holo | The [Kleinanzeigen lead](https://www.kleinanzeigen.de/s-anzeige/comics-masters-of-the-universe-motu-he-man-condor-verlag/3160463835-234-3199) preserved a listing title. The available German photo shows the plain face. Seek a complete German front with visible reverse foil. |
| `item-d424418b` | Italian DP 37/130 Reverse Holo | The [reverse market page](https://www.ebay.it/p/9043370475) points to English copies. Seek the Italian reverse front at adequate width. |
| `item-daa3d95a` | Portuguese DP 37/130 non-holo | SPEC-0056 shows Portuguese text, with a display stand crossing the lower border. The [local catalogue](https://matchtcg.com.br/pokemon/cartas/snorlax-37-diamante-e-perola) is a search lead. Seek an unobstructed front. |
| `item-f34871ab` | Korean BS2 30/40 non-holo | The [publisher face](https://pokemoncard.co.kr/cards/detail/BS2010002030) matches the card and is 207 × 288 px with a watermark. Seek a higher-resolution physical photograph. |
| `item-053fc7df` | German RR 33/111 Reverse Holo | [German seller leads](https://lastsold.de/de/sets/rising-rivals/relaxo-33) reached only pricing or unavailable photos. A Swiss listing depicts 81/111. Seek 33/111 with visible reverse foil. |
| `item-09429ed9` | French RR 33/111 Reverse Holo | The [PokéDekai reverse lead](https://pokedekai.com/platine-rivaux-emergeants/3708-ronflex-33-111-carte-pokemon-rare-brillante-rivaux-emergeants.html) timed out. The French regular photo belongs to its own printing. Seek a complete French reverse front. |

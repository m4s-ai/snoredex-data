<!-- doc: role=retained Indonesian research evidence and search limitations; stage=reference -->
# Indonesian finish research — 2026-10-02

[Indonesian early-card research, 2026-10-02](#indonesian-early-card-research-2026-10-02) · [Indonesian middle-card research, 2026-10-02](#indonesian-middle-card-research-2026-10-02) · [Exact Indonesian modern-card research — 2026-10-02](#exact-indonesian-modern-card-research--2026-10-02) · [Seven Indonesian findings accepted — 2026-10-05](#seven-indonesian-findings-accepted--2026-10-05)

Research covers the 18 Indonesian finish gaps remaining after SPEC-0606 (AS1b 112/150 Holo).
Three authorized gpt-6.1-sol medium agents searched six targets each; the root inspected the
sc1b original and two additional localized deck articles. The seven findings were accepted on
2026-10-05 and now establish canonical physical printings. The six deck statements remain
attributed to Bulbapedia; the seller photograph is retained as SPEC-0607. The original proposal
JSON files describe the research snapshot of 2026-10-02, before this acceptance.

The current Indonesian catalogue has 26 of 37 releases without recorded gaps and 11 remaining
physical-finish gaps. See [integration and preservation checks](#seven-indonesian-findings-accepted--2026-10-05).

| Exact Indonesian target | Finding | Supporting source |
|---|---|---|
| AS1D 108/140 | Non-Holo | [First Impact deck](https://bulbapedia.bulbagarden.net/wiki/First_Impact_GX_Starter_Deck_(ATCG)) |
| AC3D 120/172 | Non-Holo | [Tag Team Collection deck](https://bulbapedia.bulbagarden.net/wiki/Tag_Team_Collection_GX_Starter_Deck_(ATCG)) |
| sc1D I 132/164 | Non-Holo | [Sword & Shield deck](https://bulbapedia.bulbagarden.net/wiki/Sword_%26_Shield_V_Starter_Deck_(ATCG)) |
| sc1D I 133/164 | Non-Holo | Same article explicitly includes Pokémon V |
| scA I 084/135 | Non-Holo | [Partners deck](https://bulbapedia.bulbagarden.net/wiki/Partners_V_Starter_Deck_(ATCG)) |
| scD I 111/159 | Non-Holo | [Strength deck](https://bulbapedia.bulbagarden.net/wiki/Strength_V_Starter_Deck_(ATCG)) |
| sc1b I 119/153 | Holo | [Original seller photo](https://down-my.img.susercontent.com/file/id-11134207-7r98t-lzrosoy95pad0a), [listing](https://shopee.com.my/Snorlax-V-RR-sc1b-Pokemon-TCG-Indonesia-foil-holo-i.1383074464.29914412874) |

Each deck article explicitly names its Indonesian release, includes the exact target number
in its set list and states that its cards lack Holofoil treatment. Existing localized identity
SPECs supply the printed local code. This is a positive finish statement about the named deck,
not inference from another language, source silence, rarity or a complete finish inventory.
The sc1b photograph visibly shows Indonesian text, sc1b I 119/153 and colored foil reflections.
No named foil pattern, same-card identity or inventory closure is asserted.

## Eleven unresolved targets

- sc1a I 127/154: original 1024px photograph retrieved; exact identity, finish ambiguous.
- sc3b I 126/158: no new exact physical view establishing finish.
- S-P 030: new exact physical photo; broad white glare does not establish finish. eBay Non-Holo
  titles conflict with Pokumon Mirror metadata; eBay images inaccessible in this round.
- S-P 100: INACO listing lead; no newly inspected finish-positive photo.
- S8b I 126/184: Japanese cards sold in Indonesia excluded; finish unresolved.
- S-P 356 Chatime: two new exact physical views; sleeve/binder lighting inconclusive.
- SV4s I 118/132: native Boneka Snorlax shop lead; no exact physical image recovered.
- SV4a I 145/190: new physical view, inconclusive finish. Cardtell depiction already SPEC-0562.
- SV6s I 136/167: new hand-held physical view, inconclusive finish. Mintoplus remains a render.
- SVM I 094/175: retrieved marketplace titles explicitly Japanese; no Indonesian finish evidence.
- SV9s I 109/139: exact two-image Holo offer found; original photos not inspected due access limits.

Per-target queries, original URLs, prior SPECs, access limitations and next leads are retained in
[early-research.md](#indonesian-early-card-research-2026-10-02), [middle-research.md](#indonesian-middle-card-research-2026-10-02) and
[modern-research.md](#exact-indonesian-modern-card-research--2026-10-02). Root browser fallback reached
the multi-language Shopee offer but its visible Indonesian variant was 136, not the middle
targets. CAPTCHA prevented further inspection; no claim rests on that inaccessible gallery.
The SV9s browser fallback likewise did not yield inspected original bytes.

## Root cause and process correction

The earlier documented PR-402 browser intake reviewed 24 supplied links. That was useful link
intake, not systematic coverage of every open Indonesian card. The earlier research record does
not prove that today's AS1b listing existed or was indexed then; its unique historical miss
cannot be established. This round demonstrates narrower, actionable coverage weaknesses:

1. Exact code/number queries miss native product names and broad multi-card offers.
2. Physical finish statements in localized deck descriptions were not consistently joined to
   their exact target rows; existing Traditional Chinese acceptance was locality-scoped.
3. Indonesia-only marketplace searches miss Indonesian cards sold through regional storefronts.
4. Web-reader failure is distinct from unavailable imagery; exposed CDN originals can work.
5. Reposted publisher renders and identical photos need hash comparison before counting new evidence.

The existing card-search skill now requires target-by-target route accounting, scoped product
finish text, native aliases, regional offers, carousel/selector inspection and explicit blockers.
No new importer, framework or universal query quota was introduced. These search requirements
preserve the existing separation between research proposals and accepted canonical evidence.

Original research images are retained unchanged, with SHA-256 hashes in [retained-image-hashes.json](retained-image-hashes.json).
Article captures are excerpts; their hashes are not complete-response hashes. No verdict, owner
decision, existing specimen or photo date was changed by this research round.


## Indonesian early-card research, 2026-10-02

Research only. No canonical stores changed, no SPEC IDs allocated. Public image downloads required network escalation after sandbox urllib returned WinError10061. Web-tool image fetch Cache miss did not mean the source was inaccessible: ordinary approved HTTP downloaded the originals.

| Target | Queries used (representative exact submitted queries) | Outcome |
|---|---|---|
| AS1D 108/140 | site:shopee.co.id "Snorlax" "108" "AS1D"; "Snorlax" "108/140" Indonesia; site:shopee.co.id snorlax as1d; snorlax gx as1d kartu bahasa indonesia | Positive Non-Holo assertion in First Impact GX Starter Deck article Information; exact 108/140 row and Indonesian scope inspected. Photos found via index mainly Thai; no Indonesian exact new photo. |
| AC3D 120/172 | site:shopee.co.id "Snorlax" "120" "AC3D"; "Eevee" "Snorlax" "120/172" Indonesia; site:shopee.co.id eevee snorlax ac3d; eevee snorlax ac3d starter deck indonesia | Positive Non-Holo assertion in Tag Team Collection GX Starter Deck article Information; exact 120/172 row and Indonesian-only scope inspected. Many index false matches to 166/SM-P promo or AC3b238/204. |
| sc1a I 127/154 | site:shopee.co.id "Snorlax" "127" "sc1a"; site:shopee.co.id snorlax sc1a 127; "Snorlax" "127/154" "Indonesia" "holo"; "Snorlax" "sc1a" "Indonesia" | Existing SPEC0559 source original successfully fetched at1024x1024. Identity exact; finish unresolved. Pastel/opalescent-looking text area not a reliable independent foil determination. No non-holo conclusion from absent reflections. |
| sc1b I 119/153 | site:shopee.co.id "Snorlax" "119/153"; "snorlax" "sc1b" "119"; "snorlax v" "119/153" shopee; "snorlax" "SC1b" "RR" Indonesia kartu | Exact physical Indonesian original900x900 from Shopee Malaysia rokieshop81.my. Cyan/green/rainbow reflections in upper/right illustration, border and lower rule bars establish Holo. No named pattern or complete inventory. |
| sc1D I 132/164 | site:shopee.co.id "Snorlax" "132/164"; site:shopee.co.id snorlax sc1d; "Snorlax" "132/164" "Indonesia" | Positive Non-Holo assertion in localized Sword & Shield V Starter Deck article, exact132/164 row and Indonesian scope inspected. |
| sc1D I 133/164 | site:shopee.co.id "Snorlax" "133"; "Snorlax" "133/164" "Indonesia"; snorlax v sc1d kartu indonesia | Same positive deck assertion explicitly includes Pokémon V; exact133/164 row and Indonesian scope inspected. |

### Accepted research proposals

[deck-finish-proposals.json](deck-finish-proposals.json) retains manually transcribed scoped excerpts, source URLs, retrieval date and individual excerpt hashes for AS1D,AC3D,sc1D I. The scratch proposal named `proposed-source-records.json` was not included in this retained package; the linked proposal file is the retained research record. Review/capability resolution and authoritative integration remained root work at this checkpoint. Excerpts are not raw HTML or complete-response captures; do not relabel their hashes.

sc1b-lead.image (original JPEG900x900,179754bytes):
- Listing: https://shopee.com.my/Snorlax-V-RR-sc1b-Pokemon-TCG-Indonesia-foil-holo-i.1383074464.29914412874
- Original: https://down-my.img.susercontent.com/file/id-11134207-7r98t-lzrosoy95pad0a
- Visible: Indonesian Snorlax V220, sc1b I D119/153 RR, Menelan60, Falling Down170, Masakazu Fukuda; physical card on textured maroon cloth, colored foil reflections.
- Seller title matches, but language/number/finish verdict rests on visible card itself.

sc1a-original.image (original JPEG1024x1024,470764bytes):
- Listing: https://shopee.co.id/pokemon-%28ID%29-snorlax-SC1a-127-154-U-i.164644304.29074483660
- Original variant verified by download: https://down-id.img.susercontent.com/file/id-11134201-7rasa-m5d6w400oy3h48
- Existing retained resized URL: https://down-id.img.susercontent.com/file/id-11134201-7rasa-m5d6w400oy3h48@resize_w450_nl.webp
- Visible: exact Indonesian sc1a I D127/154 U, Eri Yamaki, Mengumpulkan/Tumbang120, physical card on playmat. Finish remains unknown.
- Next useful step: root/owner review this original for an explicit field-specific finish determination; native in-Shopee query for127154,127/154,SnorlaxMengumpulkan and deck/set name may find more physical views.

### Other inspected images

lead-0.image: https://down-id.img.susercontent.com/file/id-11134207-822wg-mmmhmx4rjk7c1e from https://shopee.co.id/Pokemon-Indonesia-SNORLAX-(COMMON)-i.36208482.40379758854 ; physical Indonesian MA4I091/123, outside six-card scope.

lead-1.image,lead-2.image,lead-3.image: https://down-id.img.susercontent.com/file/sg-11134201-820nv-mnjolqxvdbsy61 , https://down-id.img.susercontent.com/file/sg-11134201-820mt-mnjolrml84y053 , https://down-id.img.susercontent.com/file/sg-11134201-820lm-mnjom6sv2f41a6 from https://shopee.co.id/Snorlax-pokemon-indonesia-english-japan-i.308769393.55009543981 . Byte-identical originals all show Indonesian MA4I091/123 despite three regional image keys. No independent corroboration.

promo-lead.image: https://down-id.img.susercontent.com/file/id-11134207-7ra0p-mcwy3dvq0c6w23 from https://shopee.co.id/Kartu-Pokemon-Indonesia-Snorlax-V-Promo-Pedang-Perisai-i.435120010.40111236289 . Physical Indonesian030/S-P Snorlax V220 with Pedang&Perisai stamp; broad white glare alone does not establish Holo. Shared with middle agent/root because target belongs to their scope.

The retained originals and their byte hashes are listed in [retained-image-hashes.json](retained-image-hashes.json). The `.image` files listed there are committed JPEG originals; the other inspected leads above were scratch research files and are not part of this package. No crops, conversions or altered originals were applied to the retained images.

### Process diagnosis

Evidence supports three concrete causes of missed sources, without claiming old rounds had exhaustively searched:
1. Requiring full number and code in every title filters out listings with broad/native deck names. Localized deck articles hold explicit physical finish statements outside exact-card product pages.
2. Restricting to Shopee Indonesia loses cross-border re-export listings of Indonesian cards. The successful sc1b result is Shopee Malaysia with an Indonesian-origin image key; printed card language still had to be inspected.
3. Treating web-tool Cache miss or sandbox network refusal as unavailable image would incorrectly stop this round. Approved ordinary HTTP retrieval returned full-resolution originals. Likewise stopping at450px derivative unnecessarily limits identity/finish review; a known CDN base variant was fetched and inspected before being called an original.

The ordinary full-size sc1a shot still does not establish Non-Holo by itself. Five of six now have positive field evidence proposals; sixth remains unknown.

## Indonesian middle-card research, 2026-10-02

Research only. No canonical writes, no SPEC allocation, no new finish conclusion.

### Prior retained evidence
scA I 084/135: official render SPEC-0165 only.
sc3b I 126/158: render SPEC-0167 and physical collector carousel SPEC-0357, image 3/6 row 3 column 1.
scD I 111/159: render SPEC-0168 and physical collector carousel SPEC-0361, image 3/6 row 4 column 3.
S8b I 126/184: render SPEC-0169 and physical collector carousel SPEC-0360, image 3/6 row 4 column 1.
S-P030: render SPEC-0170 and physical collector carousel SPEC-0344, image 2/6 row 3 column 2.
S-P100: render SPEC-0172, physical collector carousel SPEC-0343, image 2/6 row 3 column 1; physical seller SPEC-0564 remains finish-unresolved.
Carousel: https://www.instagram.com/p/DLKJu7Mvpap/

### Queries and results
Per card searched exact set token, quoted full denominator identity, spaced numerator/denominator, Indonesian/native marketplace keyword forms. Shopee code-only searches usually yielded unrelated products. More effective broad queries: site:shopee.co.id Snorlax inaco; site:shopee.co.id Snorlax pedang; site:shopee.co.id Snorlax 126 158; site:shopee.co.id Snorlax 084 135; site:shopee.co.id Snorlax 126 184 indonesia; site:shopee.co.id Snorlax starter; Snorlax Koleksi VMAX Berkilau holo; Snorlax V Starter Kekuatan. Also padded/unpadded 084/135 and 84/135; Snorlax 030 and Snorlax 100/S-P shopee. Image searches used exact-card and localized title forms; they mainly returned publisher renders or other localities, which were excluded.

sc3b I 126/158: queries Snorlax 126/158 Indonesia; Snorlax sc3b kartu; site:shopee.co.id Snorlax SC3B; Snorlax Koleksi VMAX Berkilau holo. Exact publisher decklists returned; Xollexio row is catalogue only. No retrieved new physical exact-card image. Next lead: inspect multi-language Shopee gallery below or original collector carousel at full size. No absence inference.
scA I 084/135: queries Snorlax 084/135 Indonesia; Snorlax 84/135; site:shopee.co.id Snorlax SCA; Snorlax Starter Buddy Indonesia kartu. Mostly official decklists or wrong-language Thai sources. Next lead: multi-language Shopee gallery or owner exact-card determination.
scD I 111/159: queries Snorlax 111/159 Indonesia; site:shopee.co.id Snorlax SCD; Snorlax V Starter Kekuatan. Official publisher exact identity returned. No new exact physical seller image. Next lead: gallery or collector carousel.
S8b I 126/184: queries Snorlax 126/184 site:shopee.co.id; site:shopee.co.id Snorlax S8B -pikachu -japan -jepang; POKEMON TCG INDONESIA SNORLAX S8B; Snorlax Klimaks VMAX kartu. Japanese cards in Indonesian listings are common false matches. Next lead: gallery or exact local carousel.
S-P030: native title query found https://shopee.co.id/Kartu-Pokemon-Indonesia-Snorlax-V-Promo-Pedang-Perisai-i.435120010.40111236289 (TheQueensNih; single photo in indexed description). Search also found https://www.ebay.de/itm/318787324238 and https://www.ebay.fr/itm/318787312164 (MG Fun Station, 5 photos, Non Holo titles). Actual eBay image bytes unavailable: ordinary read-only HTTP returned 403, web open inaccessible. Title finish is a lead, especially because Pokumon conflicts Mirror. Root received links for browser inspection.
S-P100: distribution query found https://shopee.co.id/-READY-Kartu-Pokemon-Inaco-Indonesia-card-part-1-sobble-yamper-snorlax-limited-i.160048761.17463035981 . Exact eBay https://www.ebay.com/itm/298271538592 already retained as SPEC-0564. Pokumon says Non-holo, but image is digital duplicate, not physical evidence.

### Generic physical gallery leads
https://shopee.co.id/Kartu-Pokemon-TCG-Japan-Indonesia-Snorlax-i.5096237.54257221215 : 6 views / 5 variants in indexed listing, BlackBee Tee & Fashion. Web open cache miss. Read-only HTTP retrieved 198118 bytes, but inspection shows Shopee JS shell; no product photo URLs. Saved shopee-gallery.html is transport diagnostic, not card evidence.
https://id.carousell.com/p/terjual-kartu-pokemon-snorlax-original-indonesia-holo-rare-dapat-toploader-1429381579/ : Indonesian holo rare title with multiple images, exact number unknown. Web open cache miss; HTTP 403. Must inspect actual face before assigning any target.

### Digital duplicate proof
https://pokumon.com/card/snorlax-v-030-s-p-indonesian-promo/ retrieved; metadata says Mirror. Exposed original https://cdn6966.templcdn.com/wp-content/uploads/2022/07/ID_030S-P.png downloaded: 174111 bytes, SHA256 a1e2a51b002d8670cf4d61d22609bafceb02b4351a7513353d25190a7fdfe2d0. Exactly existing publisher SPEC-0170 hash.
https://pokumon.com/card/snorlax-100-s-p-indonesian-promo/ retrieved; metadata says Non-holo. Exposed original https://cdn6966.templcdn.com/wp-content/uploads/2022/07/ID_100S-P.png downloaded: 254833 bytes, SHA256 3f048c502b52de90d7722c4d9c9eac4c8262e941d0de44c6ede78f471359881d. Exactly existing publisher SPEC-0172 hash.
No new physical inference from these bytes. The downloaded duplicates and HTML were scratch research files, not retained in this package. The matching publisher originals remain under [SPEC-0170](https://github.com/m4s-ai/snoredex-photos/blob/main/verification/specimens/SPEC-0170.png) and [SPEC-0172](https://github.com/m4s-ai/snoredex-photos/blob/main/verification/specimens/SPEC-0172.png). The package [README](README.md) and [retained-image-hashes.json](retained-image-hashes.json) identify the retained image subset.

### Search-route improvement supported by this round
Search native distribution/product aliases and broad multi-variant listings in addition to exact number/code. Exact quoted numbers exclude listings whose titles omit them. Inspect carousel/variant images to resolve exact card; marketplace country and title cannot establish card language. Hash compare provider imagery to retained publisher renders before treating a provider image as physical or independent corroboration. Track cache miss, JS shell and 403 separately from no relevant search hit.

## Exact Indonesian modern-card research — 2026-10-02

Research only. No canonical writes, SPEC allocation, finish acceptance, or absence inference. All five downloaded images were inspected manually. Search snippets are leads; their Holo words are not physical observations.

### Inspected originals

| Target | Listing | Original URL / local file | Observation |
|---|---|---|---|
| SV6s I 136/167 | https://shopee.co.id/KARTU-POKEMON-SNORLAX-SV6s-i.10221808.29711061305 | https://down-id.img.susercontent.com/file/id-11134207-7r98u-m032bok09rk2b8 / sv6s-136-original | Physical card held in hand. Indonesian Mengisi Perut, Heavy Impact 160, printed sv6s I H 136/167 U, Souichirou Gunjima. No positively demonstrated technical finish; do not call Non-Holo from lack of glare. |
| SV6s I 136/167 | https://shopee.co.id/Snorlax-SV6S-136-167-U-Kartu-Pokemon-ID-i.194362844.57859531443 | https://down-id.img.susercontent.com/file/id-11134207-822wn-mnjbkwwf1hxg6b / sv6s-136-mintoplus-original | 1024px digital render, exact Indonesian identity. Already retained 450px derivative as SPEC-0561. No physical-finish evidence. |
| SV4a I 145/190 | https://shopee.co.id/Snorlax-145-190-Pokemon-TCG-Indonesia-i.77634661.25240971392 | https://down-id.img.susercontent.com/file/id-11134207-7rasa-m5pvbcxnxm6w9b / sv4a-145-original | Physical card on white surface, Indonesian Kemaruk, Tekanan Gedebuk 130, sv4a I G 145/190, HYOGONOSUKE. No positively demonstrated finish. |
| S-P 356 Chatime | https://shopee.co.id/POKEMON-TCG-EVEE-PSYDUCK-SNORLAX-PROMO-CHATIME-i.86818069.20871718854 | https://down-id.img.susercontent.com/file/id-11134207-23010-9kmz61n7pnmv0b / chatime-gamemonster-original | Physical multi-card binder photograph, Indonesian Snorlax PROMO E 356/S-P, Oswaldo KATO, HP160 Heavy Impact80 and purple Chatime logo. Sleeve/binder lighting does not establish technical finish. |
| S-P 356 Chatime | https://shopee.co.id/Snorlax-356-S-P-Chatime-Promo-Pokemon-TCG-Indonesia-i.210300984.27864731971 | https://down-id.img.susercontent.com/file/id-11134207-7rasb-m1m3kdb8zagm9c / chatime-actionfigure-original | Physical sleeved card held outdoors, Indonesian text, 356/S-P and Chatime logo readable. No positively demonstrated finish. |

Exposed CDN URLs were obtained by opening the listing in the web reader and clicking its numbered Image link. The web image fetch returned cache-miss; an approved direct Python urllib retrieval succeeded. Originals retained unchanged. No resize URL was guessed. A direct SV9s listing HTTP 200 yielded a 198118-byte application shell with no Snorlax title, item id or original photo links; sv9s-listing.html is only a retrieval diagnostic.

### Prioritized unresolved leads

- **SV9s I 109/139:** https://shopee.co.id/Snorlax-Hop-R-109-139-Holo-SV9s-Ikatan-Takdir-Kartu-Pokemon-TCG-Original-Indonesia-i.1470359779.42958597197 . Exact Indonesian title explicitly advertises Holo and two images. Indexed source only; web reader cache-miss and direct HTTP app shell. Root browser inspection requested. Alternate shop https://shopee.co.id/ordinarydaddystore?entryPoint=ShopByPDP advertises Pokemon TCG SNORLAX ID 109/139 Holo; exact item URL not exposed. Search index https://shopee.co.id/list/Snorlax advertises Snorlax Hop 109/139 - sv9s Kartu Pokemon Indonesia, Rp16500, but no exact item identifier recovered.
- **S-P 356:** https://shopee.co.id/Snorlax-Chatime-Promo-Pokemon-TCG-Indo-i.1595891777.43775336190 advertises six images; browser carousel worthwhile. https://shopee.co.id/Snorlax-Chatime-Promo-356-S-P-2022-Mint-i.913397753.52313234686 advertises two images. https://shopee.co.id/Snorlax-Promo-Chatime-356-S-P-Pokemon-TCG-Indonesia-i.897055977.42851466133 , https://shopee.co.id/KARTU-POKEMON-TCG-INDONESIA-SNORLAX-CHATIME-PROMO-356-S-P-RG99-i.772033873.54112607537 , https://shopee.co.id/Kartu-Pokemon-Snorlax-356-S-P-Indonesia-Promo-Chatime-i.1775964041.54212634758 , https://shopee.co.id/Snorlax-356-S-P-TCG-Pokemon-Promo-Chatime-Coffe-Bahasa-Indonesia-2022-i.1343192572.51910250909 . These remain uninspected originals; several pages cache-miss. Existing SPEC-0548, SPEC-0549 and SPEC-0558 are already identity-only physical seller views, so lack of new finish is not lack of known physical copies.
- **SV4s I 118/132 Boneka Snorlax:** https://shopee.co.id/fitriwilson shop VIVERRI Hobbies advertises exact native title Boneka Snorlax trainer sv4s kartu pokemon tcg indonesia. Exact item URL not recovered; shop page cache-miss. Native search often returns actual plush toys, so retain kartu/trainer/sv4s qualifiers. Official exact identity page https://asia.pokemon-card.com/id/card-search/detail/9774/ is a render/text identity source, no physical finish.
- **SV4a I 145/190:** https://shopee.co.id/Kartu-Pokemon-Snorlax-145-190-Indonesia-Harta-Berkilau-i.1775964041.55264953640 advertises one image; original not exposed. https://cardtell.id/shop/Z8C6C7SSPW explicitly advertises Reverse Holo but its https://cardtell.id/images/products/14558.png?v=1784128890 is already SPEC-0562, a digital depiction with sparkle effects. Do not treat re-found title as new physical evidence.
- **SV6s I 136/167:** https://cardtell.id/shop/8VV96JNXMH Steven Lie WTS advertises target. Web retrieval failed/timeout; approved direct retrieval returned HTTP403. No images inspected from it.
- **SVM I 094/175:** no matching Indonesian physical listing found in these targeted queries. Shopee results https://shopee.co.id/Pokemon-TCG-Japan-Snorlax-EX-%28SVM%29-094-175-i.305287017.42428846221 , https://shopee.co.id/Snorlax-Ex-094-175-RR-Japanese-stater-deck-generation-i.1189706179.55109654123 and https://shopee.co.id/Kartu-Pok%C3%A9mon-Snorlax-ex-%E2%80%93-SV1M-094-175-%28Bahasa-Jepang%29-%E2%80%93-Holo-Full-Art-i.240474981.50852390955 explicitly say Japanese; images not inspected, no Indonesian inference. Official exact identity https://asia.pokemon-card.com/id/card-search/detail/15253/ and deck recipe https://asia.pokemon-card.com/id/deck-build/recipe/PrJYiu-bBemmP-KWcZiJ/ establish Indonesian identity only. Next useful avenue is Indonesian Generations deck-opening video/photo, exact Snorlax face and visible finish together.

### Process finding

The AS1b miss cannot be assigned a unique historical cause from this agent's inspected records: those records often cover Thai AS1b and cannot be substituted for an Indonesian query log. New round does establish concrete method improvements: exact collector-number Shopee queries find offers that set-code-only queries miss; native card aliases need kartu/trainer qualifiers; exposed original CDN URLs can succeed through approved direct retrieval even when the web image tool says cache-miss. Known renders must be excluded before reporting new finish evidence. Root received SV9s two-image and Chatime six-image browser leads during research.

### Queries executed

Search rounds used these exact query strings (image queries marked):

```
site:shopee.co.id "Snorlax" "SV4a"
site:shopee.co.id "Snorlax" "SV6s"
site:shopee.co.id "Snorlax" "Chatime"
site:shopee.co.id "Boneka Snorlax"
site:shopee.co.id snorlax "SV4"
site:shopee.co.id snorlax "SVM"
site:shopee.co.id snorlax "SV9"
site:shopee.co.id snorlax chatime kartu
site:shopee.co.id "Snorlax" "145"
site:shopee.co.id "Snorlax" "094"
site:shopee.co.id "Snorlax" "109"
site:shopee.co.id "Boneka Snorlax" kartu sv4s
site:shopee.co.id "Snorlax Promo" "Chatime"
site:shopee.co.id "Snorlax" "SVM" 094 175
site:shopee.co.id "Boneka Snorlax trainer"
site:shopee.co.id "Snorlax" "136/167"
site:shopee.co.id "Snorlax" "118/132"
site:shopee.co.id "Snorlax" "SV4s" kartu
site:shopee.co.id "Snorlax" "SVM" Indonesia
site:shopee.co.id "Snorlax" "109/139"
"Snorlax Hop 109/139" "sv9s" Shopee
"Boneka Snorlax trainer sv4s" Shopee
"Snorlax ex" "094/175" Indonesia kartu -japan -Japanese -jepang
"Snorlax Doll" "118/132" Indonesia
site:shopee.co.id "Snorlax" "sv4a" "holo"
"snorlax hop" "109" "shopee.co.id" kartu
"boneka snorlax" "sv4s" kartu pokemon -plush -30cm
"Snorlax ex" "Generations" "Indonesia" shopee
IMAGE: "Snorlax Hop" "109/139" Indonesia
IMAGE: "Boneka Snorlax" "SV4s"
IMAGE: "Snorlax ex" "SVM" Indonesia
"Snorlax" "SV4a" "Indonesia" "145" mirror
"Snorlax" "SV6s" "136" holo
"Boneka Snorlax" "118" jual
"Snorlax ex" "SVM" "Indonesia" foil
site:cardtell.id "Snorlax" "SV4a"
site:cardtell.id "Snorlax" "SVM"
site:cardtell.id "Snorlax" "SV9s"
site:cardtell.id "Boneka Snorlax"
"Snorlax Hop" "109/139" -site:shopee.co.id
"Snorlax" "094/175" "bahasa indonesia"
"Boneka Snorlax" kartu shopee 118
"Snorlax" "145/190" "Indonesia" foil
site:shopee.co.id "snorlax" "145-190"
site:shopee.co.id "snorlax" "136-167"
site:shopee.co.id "snorlax" "109-139"
site:shopee.co.id "boneka" "118-132"
```

## Seven Indonesian findings accepted — 2026-10-05

The owner authorized acceptance of all seven retained findings into draft PR #421. The baseline
is 8f6dc2bd231d5d380fbaf31eacf5f0357ae06e67, including main a5e8428 and the merged batch workflow.

Six exact deck printings now carry positive Non-Holo evidence: AS1D 108/140, AC3D 120/172,
sc1D I 132/164 and 133/164, scA I 084/135, and scD I 111/159. The five articles explicitly
identify Indonesian releases and the exact card numbers. Existing official identity specimens
establish the printed set codes; they do not supply physical-finish authority. Source-native
excerpts, capture methods and retrieval dates remain the original 2026-10-02 observations.
The acceptance pass uses the existing reviewed-source graph helpers and retains six source
records, five positive finish profiles and six exact physical-printing claims. It is byte-idempotent.

The final reference audit exposed a shared registry gap: reviewed physical-printing evidence
in set-source records was omitted from the evidence index, although the graph and collector
projection consumed it. The existing set-source indexing function now records explicit finish
observations as well as dates. Authority follows the observation's bound URL, including mixed
source containers; identity-only set membership does not create a finish claim. The acceptance
check covers every affected retained source, including the earlier Traditional Chinese and
official localized observations, and rejects the same boundary regression with a mixed-source
fixture. Those earlier printings themselves are unchanged.

Indexing the complete affected scope also exposed an unregistered existing publisher URL.
Its exact Journey Together Build & Battle article now has a manual positive-finish surface,
bound to the retained 2026-09-02 product statement and a separate out-of-scope fixture. It does
not grant general news coverage, regional identity, Staff, patterns or finish-list closure.
The 2026-10-05 web-reader probe returned an iframe rather than article text; no new retrieval
date or claim of current article accessibility is assigned to the historical observation.

The original 900x900 seller JPEG for sc1b I 119/153 was imported through the canonical manifest
importer as SPEC-0607. Its SHA-256 is
4446e79e2dd204ff9d54602e0600c92991c7b756bc8ea00903b63b5a4c5fa106.
Indonesian text and the printed number establish identity; cyan/green foil reflections in the
upper illustration, right border and lower rule bar establish Holo. This is an inspected seller
photo, not owner custody or an owner-attested finish. Tesseract is unavailable; inspection was
visual at original resolution. The original inspection date is preserved as 2026-10-02.

No finish list is closed, no absence is asserted and no rarity is changed. All existing specimen
records, language verdicts, owner decisions, release identities and unrelated collector items
are preserved. The catalogue moves from 19/37 to 26/37 gap-free Indonesian releases, with 11
remaining finish gaps. The HTML research checklist now lists those eleven only.

Reproduction:

```console
python verification/fetch_attachment.py --manifest verification/evidence/id-targeted-research-20261002/manifest.json
python verification/passes/admit_issue258_id_deck_finishes_20261005.py
python scripts/scoped_regen.py --lane source-discovery
python verification/evidence/id-targeted-research-20261002/check_integration.py
python scripts/regen.py
```

The scoped source-discovery checkpoint passed 19/19; it is not the L3 gate. Full delivery
validation and the post-push publication-history check are reported in PR #421.

Local delivery note: the combined write pipeline intermittently raised Windows OSError 22
when opening existing JSON outputs. The same canonical generators completed in isolation;
the completed output tree is validated with the normal full `scripts/regen.py --check` gate.
No checks or generators are omitted and no retry behavior is added to product code.

Final reconciliation: documentation commit 7e5d500feb9393317f461bdb9c0e4c7d34b6b656
was incorporated before push. With expanded execution permissions, the full canonical
`python scripts/regen.py` write/check/core pipeline completed successfully on the combined tree.
The seven-finish conservation check also passed against the original pre-acceptance head.

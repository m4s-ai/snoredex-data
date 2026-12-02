<!-- doc: role=bounded follow-up research for Thai issue 262; stage=reference -->
# Issue #262: further web research, 2026-09-15

[Efour thread 48232](#efour-thread-48232) · [Thai MA4: rarity versus physical properties](#thai-ma4-rarity-versus-physical-properties) · [TCG Collector source assessment](#tcg-collector-source-assessment)

Research supplement to draft PR #383. No canonical claims or candidate statuses are changed by this packet. The draft remains at 13/28 gap-free releases; 15 releases still have unresolved fields. Search results are leads, not proof of physical finish. Failed access and unsuccessful searches are not evidence of absence.

## Most useful leads

| Target | Public source | Observation and remaining work |
|---|---|---|
| svM 094/175 | https://shopee.co.th/product/136710401/29725513893 | Newly located indexed offer explicitly identifies Thai Snorlax ex from the Generations starter deck, svM-094. The title does not establish finish. Direct page opening failed; an inspectable original physical-card image is still needed. |
| svM 094/175 | https://www.ebay.com.au/str/tcgbangkok | Indexed store offer identifies Thai 094/175 and calls it a starter-deck exclusive with no rarity. Neither phrase establishes NonHolo. Exact item and its photographs remain unresolved. |
| MA4 091/123 | https://krystalkollectz.com/blogs/news/void-blast-pokemon-card-list-thai | Successfully retrieved and visually inspected the linked 091 image. Thai text, MA4 T, 091/123, C and regulation J are visible. This is a clean card render, not positive evidence of physical finish. Identity/rarity corroboration only; finish gap remains. |
| s8b 126/184 | https://shopee.co.th/product/34894051/12382671946 | Indexed Thai offer explicitly labels the card R/Foil. Seller wording is a finish lead; original physical-card photographs are still needed to distinguish Holo and ReverseHolo. |
| s10b 056/071 | https://shopee.co.th/product/412643607/25102563945 | Exact Thai card offer located. Other indexed offers use Foil wording. No additional inspected physical finish evidence obtained. |
| sv4a 310/190 | https://shopee.co.th/product/1416820789/27231339385 | Explicit Thai Shiny/Foil offer remains an actionable image lead. Search images frequently substitute Japanese cards; locality must be checked on the actual card. |
| sc1b 120/153 | https://shopee.co.th/product/412643607/23229873986 and https://shopee.co.th/product/19819669/7970582025 | Exact Thai VMAX offers found again. RRR alone is not a finish conclusion. |

## Retained images and exclusions

Original downloaded bytes, source URLs, retrieval timestamps, byte lengths and SHA-256 hashes are recorded in `image-captures.json`. These are research artifacts, not imported specimens or registered-source adapter outputs.

- `ma4-091.png`: linked directly by the KrystalKollectz card list. Visually confirms the printed Thai identity and C rarity already present in the draft. Its flat presentation cannot establish NonHolo or another physical finish.
- `sv4a-group.jpg`: six-card seller photograph from https://shopee.co.th/product/662272307/24816366015 . The Snorlax at bottom centre is Thai **145/190**, not the outstanding **310/190**. The photo therefore does not close that gap. Lack of visible foil reflection is not a NonHolo confirmation.

Conflicting archived listing: https://www.mavin.io/item/Pokemon-Card-Snorlax-VMAX-RRR-120%2F153-Chinese?itemId=404493852354&q=pokemon+card . Its title says Chinese while the language metadata says Thai. Neither field resolves locality. Both linked image retrievals failed TLS negotiation; no images were inspected or retained:

- https://cdn5.mavin.io/production/soldItems/326580949/images/image-0.webp
- https://cdn7.mavin.io/production/soldItems/326580949/images/image-1.webp

## Coverage and next evidence required

| Remaining release | Result of this bounded pass |
|---|---|
| sc1a T127/154 | Retail catalogue index gives identity/rarity; physical finish still unresolved. |
| sc1b T119/153 | Existing exact Thai retailer leads remain; no new inspected finish evidence. |
| sc1b T120/153 | Exact Thai offers plus conflicting archived listing above; obtain readable actual-card photographs. |
| sc1D T132/164 | Official Thai identity corroboration; no finish evidence. |
| sc1D T133/164 | No qualified additional source obtained in this pass. |
| scA T084/135 | Official Thai identity corroboration; no finish evidence. |
| SH 026/038 | Indexed two-card offer combines 026/038 with 091/123, but exact item and images remain unresolved. Product statements restricted to Pokemon V cannot establish this non-V card's finish. |
| s8b 126/184 | Exact R/Foil seller lead above; ReverseHolo candidate remains unconfirmed. |
| scD T111/159 | No qualified additional source obtained in this pass. |
| s10b 056/071 | Exact Thai offers; NonHolo candidate remains unconfirmed. |
| s10a 058/071 | Indexed Thai Foil offers, but no additional inspected originals; NonHolo and ReverseHolo candidates remain unconfirmed. |
| sv4a 310/190 | Exact Thai Shiny/Foil lead; inspected group picture was 145/190 instead. |
| svM 094/175 | New exact starter-deck offer; no rarity and deck membership do not establish finish. |
| MA4 091/123 | Readable Thai render retained; no physical finish conclusion. |
| MA6 T121/130 | Official announcement remains dated 2026-09-16, after this research date. No new qualifying finish or rarity evidence obtained. |

Official identity/context pages inspected during the pass:

- https://asia.pokemon-card.com/th/archive/special/card/svm/index.html
- https://asia.pokemon-card.com/th/card-search/detail/3281/ (s10b)
- https://asia.pokemon-card.com/th/card-search/detail/439/ (sc1D)
- https://asia.pokemon-card.com/th/card-search/detail/1806/ (scA)

Next productive step: obtain readable original seller photographs for the exact svM, s8b and sv4a offers above. For NonHolo, seek an explicit applicable print specification or sufficiently documented physical examination; do not treat a flat image as proof. Image-search throttling and blocked marketplace pages limited retrieval in this pass. No access control or TLS checks were bypassed.

## Official Thai set-list PDF follow-up

The [subsequent PDF audit](../issue-262-pdf-audit-20260915/README.md) follows 83 official product pages, processes 27 linked PDFs (464 pages), and retains ten inspected card excerpts. Its combined index covers 95 observed set codes across PDFs and 83 online set lists. Four additional Thai card-release candidates and the s8b sample-number discrepancy remain explicit research observations; no additional finish claims or canonical admissions are made in that increment. PR #383 remains a draft.

## Multilingual source survey

The owner-requested [survey beyond Thai](../multilang-setlists-20260915/README.md) records 69 reachable Asian set-list PDF links, 20 retrieved western checklists in five languages, and language-specific online alternatives. All 69 Asian PDFs (45 unique contents) now have bounded visual triage, including the [completed remaining-queue review](../multilang-setlists-20260915/REMAINING-REVIEW.md). Selected western/translation examples were inspected. Three new admission candidates, a numerator-only identity reconciliation and an Indonesian filename/content mismatch are retained as research observations. No cross-language physical-print or finish inference is made.

## Further Thai search

The [next Thai pass](../issue-262-thai-further-20260915/README.md) adds the overlooked official-PDF candidate **AS5a 117/184 RR**, bringing the Thai PDF candidate queue to five. AS5D 118/169 and AS5a 222/184 remain text-only leads. Both official name-search pages and all 26 detail records were read; seven inspected image artifacts retain the new candidate, exact Shiny/MA6/MA3 depictions and the online s8b number discrepancy. Physical-finish gaps remain unchanged.


## Efour thread 48232

Reviewed 2026-09-15: https://www.elitefourum.com/t/48232

The May 2024 discussion supplies a historical regional set-mapping chart (retained with capture metadata), a community assertion about Thai/Indonesian 151 lacking ReverseHolo, and a VMAX Climax packaging caveat. These are research leads, not admitted finish confirmations. It predates MA4 and cannot resolve its finish rules.

Jihuanshe was already documented as app-only in `verification/FINISH_SOURCES.md`; its current homepage still offers app downloads, not an inspectable card list. No new canonical data or gap closure.

## Thai MA4: rarity versus physical properties

Research date: 2026-09-15. Manual web search and page reading only. No new canonical confirmation, specimen admission or set-wide finish rule.

### Findings

The official Thai MA4 announcement specifies 123 base designs plus special cards, five randomly assorted cards per booster and the 2026-03-20 release. It does not provide a rarity-to-finish specification:
https://asia.pokemon-card.com/th/archives/7073/

The Thai set checklist distinguishes C, U, R, RR, AR, SR, SAR and MUR. Its entries identify rarity, not a physical finish:
https://thaipkmn.shop/en/catalogue/?pct_set_id=1328

| Rarity | MA4-specific information found | Evidential limit |
|---|---|---|
| C / U | Checklist explicitly labels Common and Uncommon. Snorlax 091 is C. | No applicable statement found establishing all C/U as NonHolo. This unsuccessful search is not evidence that foil variants do not exist. |
| R | Thai retailer explicitly groups MA4 cards as R (Foil); another seller identifies 123/123 as R-Foil. | Positive seller descriptions, not an inspected specimen or exhaustive print specification. Exact foil pattern remains unresolved. |
| RR | Thai Mega Emboar ex 028/123 listing explicitly states Double Rare and Holo. | Applies to the offered card; not proof of every RR's exact surface or texture. |
| AR | Thai Probopass 139/123 and Raticate 146/123 offers explicitly state Full Art Holo. | Seller evidence for examples; no set-wide claim that every AR is untextured. |
| SR | Thai checklist includes 148–168/123 as SR. | No sufficiently clear Thai MA4-specific texture specification found. Do not import Japanese properties automatically. |
| SAR | Thai checklist includes 169–179/123 as SAR. | Special Art classification established at checklist level; physical texture not independently established in this pass. |
| MUR | Thai 180/123 listing explicitly describes Gold; checklist places 180–181/123 in MUR. | Gold description for 180 only; exact material, foil pattern and embossing not verified. |

Direct seller sources (titles and item details read through the web search/page tool; original photographs not inspected in this pass):

- R selection: https://shopee.co.th/product/700293252/53757696784
- Rocky F Energy 123/123 R-Foil: https://shopee.co.th/product/136710401/54508293636
- Boss's Orders 117/123 R-Foil/SD: https://shopee.co.th/product/136710401/55657750901 — mixed product options; do not conflate deck and booster prints.
- RR Mega Emboar ex 028/123 Holo: https://www.ebay.com.au/itm/287428809670
- AR Probopass 139/123 Full Art Holo: https://www.ebay.com/itm/287464763179
- AR Raticate 146/123 Full Art Holo: https://www.ebay.com/itm/278186651439
- MUR Mega Charizard Y ex 180/123 Gold: https://shopee.co.th/product/72518048/26744416914
- SR/SAR/MUR numbering checklist: https://krystalkollectz.com/blogs/news/void-blast-pokemon-card-list-thai

Excluded as internally conflicting: https://www.ebay.com/itm/298277035603 . Title identifies Thai MA4 Mightyena 142/123 AR, but structured fields instead identify Japanese Start Deck 100, 753/742 and Common. Its Holofoil field cannot establish an AR or C rule for Thai MA4.

Additional primary observation lead: https://www.manypocket.net/articles/pokemon-tcg-void-blast-24-packs/ reports a personal opening of 24 Thai boosters (73 C, 36 U, 4 R, 4 RR, 2 AR, 1 SR). This is one sample, not guaranteed pull rates or a finish matrix. The indexed article names video qS1FnphK6YE; its video frames were not inspected. Direct page opening failed, but its indexed article text was readable.

### Consequence for issue #262

The set research strengthens R/RR/AR foil leads but does not supply the missing positive evidence for Snorlax MA4 091/123 NonHolo. Keep C rarity and physical finish separate. Do not assert that MA4 lacks reverse, mirror, Poké Ball or Master Ball variants merely because no qualifying result was found.

## TCG Collector source assessment

Reviewed 2026-09-15 through its public documentation. Useful as a secondary discovery and corroboration source, not an automatic physical-finish confirmation for Thai MA4. No canonical claims changed.

- Published source overview: https://tcgcollector.notion.site/Card-data-sources-1684eff5c17f8066935dc7ade438a6cb . It names official Pokemon sources, Bulbapedia, Pokumon and others, but does not identify a dedicated Thai source scope. This does not prove Thai cards are absent.
- Contribution workflow: https://tcgcollector.notion.site/Contribute-to-the-card-database-1684eff5c17f80d9899ec0e38100f043 . Contributors coordinate work and use documented resource formats.
- Mapping limitations: https://cli.docs.tcgcollector.com/pokemon-tcg/applying-a-mapping/issues-and-limitations/ . The mapping command can copy generic standard/parallel variants and defaults to Standard Set when no variants can be assigned. This documents a tool behavior, not proof that a specific live entry was generated incorrectly.
- Pricing limitations: https://tcgcollector.notion.site/Frequently-asked-questions-1684eff5c17f80dd8bf4c86edde0a6fe . Its stated collection valuation excludes card language and condition, and can substitute the most common variant price when a variant price is unavailable.

For #262, require an exact Thai set/number and check what supports the claimed physical finish. A language selector or generic Standard Set field alone does not establish MA4 091/123 NonHolo. Do not treat sources shared with our existing evidence as independent corroboration without checking provenance.

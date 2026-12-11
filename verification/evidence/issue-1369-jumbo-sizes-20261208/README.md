# Jumbo card size references (#1369, 2026-12-08)

Dimensions are width × height in millimetres. These are comparison measurements for original
cards. The print layout can use a separate, explicitly provisional dimension.

| Class or example | Width × height | Evidence and scope |
|---|---:|---|
| Standard card, cited for comparison | 63.0 × 87.0 | Bulbapedia's Box Topper comparison. This value applies to the cited comparison. The Standard Proxy layout in #1367 specifies 63 × 88 mm. [Comparison](https://bulbapedia.bulbagarden.net/wiki/Box_Topper_(TCG)) |
| Early oversized box topper | 90.0 × 126.5 | Bulbapedia's measurements for the early Legendary Collection and e-Card format. From EX Team Magma vs Team Aqua, the article lists standard-size box toppers. [Measurements and card lists](https://bulbapedia.bulbagarden.net/wiki/Box_Topper_(TCG)) |
| Classic jumbo comparison | 145.5 × 205.5 | The jumbo used as the size reference in Bulbapedia's Box Topper article. A collector reports an independently measured Shadow Lugia at approximately 146.8 × 204.8 mm and reports variation between copies from the same event. This supports the scale of the class. [Bulbapedia](https://bulbapedia.bulbagarden.net/wiki/Box_Topper_(TCG)) · [Shadow Lugia report](https://www.elitefourum.com/t/most-difficult-card-to-authenticate-the-mysterious-case-of-jumbo-shadow-lugia/61171?page=2) |
| Smaller modern jumbo example | Approx. 135 × 190 | A collector reports these measurements for the English Meowth VMAX SWSH005 jumbo and provides a comparison photo. The same post places Zacian and Zamazenta from the Galar Collection in the previous size. Bulbapedia describes the Meowth transition and the release of a binder sized for the smaller cards. [Measurement and product comparison](https://www.elitefourum.com/t/thoughts-on-jumbo-collecting/23329/27) · [Comparison photo](https://i.imgur.com/bFuk9CE.jpg) · [Bulbapedia](https://bulbapedia.bulbagarden.net/wiki/Jumbo_cards_(TCG)#Sword_&_Shield_Series) |

Era is useful for finding candidates. Confirm the product, language and printing before assigning
a dimension. Bulbapedia records different product contents for some regions and separate Japanese
jumbos from magazines and events. Storage dimensions describe the holder, with allowance for
edges and tolerances. The cases above do not establish an upper bound or a single modern size.
[Regional products and Japanese releases](https://bulbapedia.bulbagarden.net/wiki/Jumbo_cards_(TCG)) · [Storage sizes](https://www.bcwsupplies.com/blog/2023/04/14/pokemon-jumbo-card-storage/)

## Application to Snoredex

- **SM05** has an existing ruler photo for the Portuguese printing, SPEC-0656. The ruler supports
  a height of about 200 mm. It gives no direct width measurement. The classic jumbo measurements
  provide context without settling the size for all six languages.
  [Retained ruler photo](../sm05-jumbo-20261027/raw/mercadolivre-MLBU3828676596.webp) · [Intake record](../sm05-jumbo-20261027/intake-manifest-pt.json)
- **SSH 141/202** has a stamped English launch promotion and an unstamped French Carrefour
  printing. The available sources establish each print's identity and jumbo class. Measure each separately.
  [Retained sources](../ssh141-jumbo-fr-20261207/sources.json)
- **SSH 142/202 EN** has a rounded retailer listing of 150 × 200 mm and a different catalogue
  reference reported in #1369. The source disagreement leaves the pair unverified.
  [Retailer listing](https://www.mercadolibre.com.ar/jumbo-snorlax-vmax-full-art-142202-sword--shield-pokemon/up/MLAU317808188) · [Issue #1369](https://github.com/m4s-ai/snoredex-data/issues/1369)
- **PRE 076/131** is from the Snorlax ex & Blissey ex Special Collection. A direct measurement
  and evidence that it transfers across the five language printings are still open. Include the
  unstamped Spanish printing in the comparison.
  [Product contents](https://www.pokeguardian.com/2582113_snorlax-ex-blissey-ex-special-collection-revealed) · [Retained language observations](../pre076-jumbo-seller-photos-20261201/sources.json)

The first Jumbo Proxy output used **146 × 203 mm** as a provisional layout setting. Measurements of
the owner's German SM05 and PRE 076 cards replaced it on 2026-12-10; see
[Jumbo measurements](../issue-1369-jumbo-measurements-20261210/README.md). The full
printing-by-printing measurement record stays open in
[#1369](https://github.com/m4s-ai/snoredex-data/issues/1369).

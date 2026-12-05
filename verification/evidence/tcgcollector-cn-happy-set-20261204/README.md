<!-- doc: role=retained TCGCollector identity reference and owner finish evidence; stage=task -->

# Simplified Chinese CSVH6aC 002/023 — Non-Holo

On 2026-12-04 the collection owner states the Snorlax ex 002/023 is `non holo` and cites
TCGCollector's page for "Snorlax ex (Happy Set: Trainer's Pokémon (Modification Pack) 002/023)",
expansion CSVH6aC (issue #1327). In the same message pair the owner states `holo` for the sibling
CSVH4pC 006/006, which the store already records as confirmed Holo, so that row is untouched.

`page.md` retains the page's extracted text with its URL and retrieval date. In its anonymous state
the page carries card identity and the collection indicators only — expansion CSVH6aC, card number
002/023, HP 260, Strength 80 and Toss-and-Turn Press 120×, Rarity `—`, Illus. N-DESIGN Inc.,
regulation mark H, card format Standard. The finish labels appear only in the owner's logged-in
variant view; nothing here claims TCGCollector states a finish, and it is cited as reference and
identity evidence only. The finish is the owner determination, recorded as `ownerAttestedFields`
in `manifest.json` and on SPEC-1276.

SPEC-1276 keeps its bytes, hash and third-party catalogue provenance. The finish attribution and
the open finish list are stated in the specimen's `physicalObservation`; no foil pattern is
invented and no other printing is touched. This is positive Non-Holo evidence, not closure of the
finish list — closing it needs an owner `finishDecisions` entry in
`verification/owner_adjudications.json`.

Open question, not recorded in data: the owner reports the Reward Pack print (CSVH4pC p006/006)
carries a green in-artwork product stamp that the Modification Pack print lacks. A green in-artwork
mark is visible in the retained Reward Pack scan, but its lettering is not legible at 300×419 and
`markings` records no provenance, so no marking is filed. See `markingQuestion` in `manifest.json`.

## Beifund: physisches Verkaufsfoto

`ebay-seller-002-023.webp` (815x977, SHA-256 `64ee73c3c0885f60…`, Quelle https://i.ebayimg.com/images/g/XZwAAeSwZvtq9Xie/s-l1600.webp, abgerufen 2026-12-04) zeigt eine physische Kopie von `CSVH6aC` 002/023: 卡比兽ex, 260 KP, 002/023, Regulation H, Illus. N-DESIGN Inc., Perspektive und Schlagschatten belegen ein Foto und keinen Scan. Die Kartenoberfläche wirkt matt, kein Foilmuster und kein aufgedruckter Stempel. Das Foto **stuetzt** die Owner-Attestation, es **ersetzt** sie nicht: nach METHODOLOGY belegt ein Verkaufsfoto kein Finish, deshalb bleibt der Status `owner-attested`.

## Beifund: zweites Verkaufsfoto (Reward Pack)

`ebay-seller-006-006.webp` (1066x1600, SHA-256 `d2e0e9fb7326505c…`, Quelle https://i.ebayimg.com/images/g/Ay4AAeSwwyJqeahe/s-l1600.webp, abgerufen 2026-12-04) zeigt `CSVH4pC` 006/006 als Studiofoto auf einem Staffelei-Staender: 卡比兽ex, 260 KP, 006/006, Regulation H, Illus. N-DESIGN Inc., mit sichtbarem diagonalem Spiegelmuster - deckt sich mit dem bereits `confirmed` gefuehrten `holo`, ist aber nicht dessen Quelle.

Im Artwork oben rechts sitzt ein aufgedruckter Stempel: weisse Zeichen mit dicker gruener Kontur und Schlagschatten. Nur `组合` ist ueber mehrere Lesungen stabil; fuer die fuehrenden Zeichen ergaben drei unabhaengige Bildmodell-Lesungen `游戏组合`, `腾飞组合` und `咆哮组合`. Der Stempel ist damit **gesehen, aber nicht gelesen** und wird nicht als `markings`-Eintrag erfunden - `markings[]` traegt nur `kind`/`role`/`text` und keine Provenienz, und ein geratener Wortlaut waere ein erfundener Wert. Die Frage steht als `markingQuestion` im Manifest.

## Stempel: als Merkmal erfasst

Owner-Entscheid 2026-12-04: wichtig ist, **dass** die Karte gestempelt ist; was der Stempel sagt, ist zweitrangig. Der Druck `CSVH4pC` 006/006 traegt deshalb jetzt

```json
{"kind": "observed-marking", "role": "print-identity", "text": "product stamp in artwork (upper right), wording not read"}
```

Das erfasst Marke und Position und behauptet **keinen** Wortlaut. Der Stempel unterscheidet die Reward-Pack-Karte von der Modification-Pack-Karte, daher `print-identity`. `markings[]` traegt keine Provenienzfelder; der Beleg liegt in diesem Verzeichnis.

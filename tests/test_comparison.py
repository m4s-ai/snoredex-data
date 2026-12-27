"""Browser and matching regressions for the CardCorpus side-by-side comparison."""
from __future__ import annotations

import contextlib
import io
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def check_snapshot_help():
    """`--help` explains the refresh and exits before any network fetch rewrites the snapshot."""
    import cardcorpus_snapshot

    def no_fetch(path):
        raise AssertionError(f"--help fetched {path}")

    real, cardcorpus_snapshot.fetch = cardcorpus_snapshot.fetch, no_fetch
    try:
        with contextlib.redirect_stdout(io.StringIO()) as shown, contextlib.suppress(SystemExit):
            cardcorpus_snapshot.main(["--help"])
    finally:
        cardcorpus_snapshot.fetch = real
    assert "network operation" in shown.getvalue(), shown.getvalue()


def check_comparison(browser, origin):
    check_snapshot_help()
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(origin + "/comparison.html")
    page.wait_for_selector("#rows tr")
    result = page.evaluate("""async () => {
      const {compare, variantState, numberMatches, cardCandidates, variantKey, normalize} = await import('./site/cardcorpus-match.js');
      const [cat, corpus] = await Promise.all(['collector_catalogue.json', 'site/cardcorpus-snorlax.json'].map(p => fetch(p).then(r=>r.json())));
      const rows = compare(cat, corpus);
      const assert = (ok, message) => { if (!ok) throw Error(message); };
      assert(corpus.cards.some(c=>c.englishName==='Snorlax Doll'), 'Named Trainer cards are retained beyond species 143');
      for (const [a,b] of [['기본','확장'], ['ชุดเริ่มต้น','โบราณ']]) {
        assert(normalize(a) && normalize(a)!==normalize(b), 'Native set names cannot collapse to the same empty key');
      }
      const active = cat.items.filter(i => i.active);
      assert(rows.filter(r=>r.item).length === active.length, 'Every active item appears exactly once');
      assert(new Set(rows.filter(r=>r.item).map(r=>r.item.itemId)).size === active.length, 'Unique item rows');
      const represented = new Set(rows.flatMap(r=>r.variants.map(v=>variantKey(v.card,v.variant))));
      assert(corpus.cards.every(c=>c.variants.every(v=>represented.has(variantKey(c,v)))), 'Every CardCorpus variant represented');
      const item = {cardSize:'standard', errorClass:null, edition:'Unlimited', markings:[], finish:'holo', foilPattern:null};
      assert(variantState(item,{finish:'holo',edition:'first_edition'}) === 'different', 'Editions cannot cross-match');
      assert(variantState(item,{}) === 'uncertain', 'Missing finish is not a match');
      assert(variantState(item,{finish:'holo'}) === 'uncertain', 'Missing edition stays uncertain');
      assert(variantState(item,{finish:'holo',material:'jumbo'}) === 'different', 'Jumbo stays distinct');
      assert(variantState(item,{finish:'holo',errorState:'no_set_symbol'}) === 'different', 'Errors stay distinct');
      assert(variantState({...item,edition:null},{finish:'holo',stamp:'staff_prerelease'}) === 'uncertain', 'An unrecorded Staff marking cannot become an exact match or an absence');
      const prerelease = {...item,edition:null,distribution:{kind:'prerelease'}};
      assert(variantState(prerelease,{finish:'holo',stamp:'prerelease'}) === 'match', 'Recorded prerelease distribution identifies its stamp');
      assert(variantState({...prerelease,distribution:{kind:'prerelease-staff'}},{finish:'holo',stamp:'staff_prerelease'}) === 'match', 'Recorded Staff distribution identifies its stamp');
      assert(variantState(prerelease,{finish:'holo',stamp:'staff_prerelease'}) === 'different', 'Regular prerelease cannot match Staff');
      assert(variantState(prerelease,{finish:'holo'}) !== 'match', 'Known prerelease identity cannot become a generic unstamped match');
      const anniversary = {...item,edition:null,markings:[{kind:'observed-marking',role:'print-identity',text:'yellow Pikachu 30th anniversary logo'}]};
      assert(variantState(anniversary,{finish:'holo',stamp:'30th_anniversary_stamp'}) === 'match', 'Identity logos can correspond to the source stamp vocabulary');
      const rarity = {...item,edition:null,markings:[{kind:'rarity-symbol',role:'print-identity',text:'Rare'}]};
      assert(variantState(rarity,{finish:'holo'}) === 'match', 'A rarity identity mark does not become a distribution stamp');
      const treatment = {...anniversary,finish:'reverse-holo',markings:[{kind:'set-logo',role:'reverse-holo-treatment',text:'yellow Pikachu 30th anniversary logo'}]};
      assert(variantState(treatment,{finish:'reverse_holo',stamp:'30th_anniversary_stamp'}) === 'uncertain', 'A reverse treatment does not establish or refute a separate stamp');
      const signature = {...item,edition:null,markings:[{kind:'signature',role:'distribution-promo',text:'Gabriel Fernandez'}]};
      assert(variantState(signature,{finish:'holo'}) === 'uncertain', 'An unrepresented signature is incomplete metadata, not an explicit contradiction');
      assert(variantState({...signature,finish:'non-holo'},{finish:'holo'}) === 'different', 'Unknown marking metadata cannot hide a known finish conflict');
      assert(variantState({...item,finish:'mirror-holo',foilPattern:'poke-ball'}, {finish:'master_ball'}) !== 'match', 'Ball patterns stay distinct');
      assert(variantState({...item,edition:null,foilPattern:'cosmos'}, {finish:'holo'}) === 'uncertain', 'A generic holo cannot identify a Cosmos printing');
      assert(variantState({...item,edition:null,foilPattern:null}, {finish:'cosmos_holo'}) === 'uncertain', 'Pattern uncertainty is symmetric');
      for (const foilPattern of ['energy-symbol-artwork-poke-ball','colorless-energy-star']) {
        assert(variantState({...item,edition:null,finish:'reverse-holo',foilPattern}, {finish:'energy_symbol'}) === 'uncertain', 'Generic energy symbols do not identify a set-specific treatment');
      }
      const prize = {...item,localSetCode:'PPS8 JTG',localSetName:'Play! Pokémon Prize Pack Series Eight',collectorNumber:'JTG 117',collectorNumberDenominator:'159', distribution:{kind:'prize-pack'}};
      const card = {set:'english/prize-pack',id:'117', language:'en',number:{printed:'117/159',short:'117'},setInfo:{englishName:prize.localSetName},variants:[{id:'holo',finish:'holo',edition:'unlimited'}]};
      assert(numberMatches(prize, card, {}), 'Prize Pack prefixes normalize');
      assert(numberMatches({...prize,collectorNumber:'017/SM-P',collectorNumberDenominator:null}, {...card,number:{printed:'017/SM-P',short:'017'}}, {}), 'Promo slash notation normalizes');
      assert(!cardCandidates(prize,[card],{}, {languageCode:'es-419'}).length, 'Language and locality stay distinct');
      assert(!numberMatches({...prize,collectorNumberDenominator:'100'}, card,{}), 'Printed totals must agree');
      for (const [lang,a,b] of [['ko','기본','확장'], ['th','ชุดเริ่มต้น','โบราณ']]) {
        const native = {...prize,localSetCode:'own',localSetName:a,collectorNumber:'117',distribution:null};
        const other = {...card,language:lang,setInfo:{name:b,code:'other'}};
        assert(!cardCandidates(native,[other],{}, {languageCode:lang}).length, 'Different native sets cannot cross-match');
        assert(cardCandidates(native,[{...other,setInfo:{name:a}}],{}, {languageCode:lang}).length===1, 'Matching native set names remain usable');
      }
      const fixture = {items:[{...prize,collectorNumber:'117',itemId:'test',active:true,localizationId:'en',setEditionId:'e',distribution:null}],localizations:[{localizationId:'en',languageCode:'en'}],setEditions:[{setEditionId:'e'}]};
      const extra = {...card,variants:[...card.variants,{id:'first',finish:'holo',edition:'first_edition'}]};
      const comparison = compare(fixture,{cards:[extra]});
      assert(comparison[0].status === 'match', 'Unique variant matched');
      assert(comparison.some(r=>r.status==='cardcorpus-only' && r.variants[0].variant.id==='first'), 'Reverse comparison includes extra variants of a matched card');
      const rejected = compare(fixture,{cards:[{...card,variants:[{id:'non-holo',finish:'non_holo',edition:'unlimited'}]}]});
      assert(rejected[0].status==='snoredex-only', 'A card with only incompatible variants has no printing match');
      assert(rejected[0].cards.length===1 && rejected[0].variants[0].state==='different', 'Rejected candidate details remain inspectable');
      assert(rejected.some(r=>r.status==='cardcorpus-only'), 'Rejected variants are unmatched in both directions');
      const unknown = compare(fixture,{cards:[{...card,variants:[{id:'plain',edition:'unlimited'}]}]});
      assert(unknown[0].status==='uncertain', 'An underspecified compatible variant remains uncertain');
      const ambiguous = compare(fixture,{cards:[{...card,variants:[...card.variants,{id:'plain',edition:'unlimited'}]}]});
      assert(ambiguous[0].status==='uncertain' && ambiguous[0].variants.length===2, 'An exact candidate cannot hide another compatible alternative');
      const deck = {...prize,cardName:'Snorlax',localSetCode:'EXS',collectorNumber:null,distribution:{kind:'fixed-deck',name:'Quick Starter Gift Set Red Deck'}};
      const japanese = corpus.cards.filter(c=>c.language==='ja');
      const deckCards = cardCandidates(deck,japanese,{}, {languageCode:'ja'});
      assert(deckCards.length===1 && deckCards[0].set==='japanese/quick-starter-gift-set', 'A shared legacy set code cannot merge Vending and Quick Starter');
      const wcd = cat.items.find(i=>i.localSetCode==='WCD23 LOR' && i.distribution?.name==='2023 Colorless Lugia' && cat.localizations.some(l=>l.localizationId===i.localizationId && l.languageCode==='en'));
      const wcdEdition = cat.setEditions.find(e=>e.setEditionId===wcd.setEditionId);
      const wcdLanguage = cat.localizations.find(l=>l.localizationId===wcd.localizationId);
      const wcdCards = cardCandidates(wcd,corpus.cards,wcdEdition,wcdLanguage);
      assert(wcdCards.length===1 && wcdCards[0].set==='english/2023-world-championships-deck-colorless-lugia', 'WCD year and deck name match the longer source title');
      assert(rows.find(r=>r.item?.itemId===wcd.itemId).status==='uncertain', 'The retained WCD signature stays an open annotation rather than a missing deck match');
      assert(!cardCandidates({...wcd,distribution:{...wcd.distribution,name:'2022 Colorless Lugia'}},wcdCards,wcdEdition,wcdLanguage).length, 'WCD years cannot cross-match');
      assert(!cardCandidates({...wcd,distribution:{...wcd.distribution,name:'2023 Other Deck'}},wcdCards,wcdEdition,wcdLanguage).length, 'WCD deck names cannot cross-match');
      return {items:active.length, cards:corpus.cards.length, variants:corpus.cards.reduce((n,c)=>n+c.variants.length,0), rows:rows.length};
    }""")
    page.select_option("#status", "cardcorpus-only")
    assert page.locator("#rows tr:visible").count() > 0
    assert page.locator("#rows tr:visible:not(.cardcorpus-only)").count() == 0
    page.select_option("#status", "")
    page.select_option("#language", "es-419")
    assert page.locator("#rows tr:visible").count() > 0
    assert "LATAM" in page.locator("#rows tr:visible").first.inner_text()
    page.select_option("#language", "")
    page.fill("#search", "nothing-matches-this-query-143")
    assert page.locator("#rows tr:visible").count() == 0
    assert "0 Zeilen" in page.locator("#summary").inner_text()
    page.fill("#search", "")
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors, errors
    print(f"[ok ] CardCorpus comparison: {result}; matching, reverse coverage, filters, mobile")
    page.close()


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright
    from test_site import serve_site

    with serve_site() as origin, sync_playwright() as p:
        browser = p.chromium.launch(channel=os.environ.get("SNOREDEX_BROWSER_CHANNEL") or None)
        check_comparison(browser, origin)
        browser.close()

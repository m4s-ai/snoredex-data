# Russian release dates: item overrides removed (#612, 2026-12-06)

## Data correction

The five Russian Snorlax items (KSS 26, FLF 80 non-holo and reverse, BKT 118 non-holo and reverse)
repeated their set edition's date as their own `releaseDate` with `releaseApproximate: false`. The
editions carry TCGdex's international catalogue dates as placeholders with `releaseApproximate: true`
(owner decision 2026-11-16). The page therefore showed placeholder dates as exact. The items now drop
their own date fields and inherit the edition's flagged date. Their `dateSource` cites the edition's
TCGdex set page (rule D3). Item ids are unchanged.

## Local launch dates: still open

Retrieved on 2026-12-06:

| Set | Lead | Result |
|---|---|---|
| all | [Quuador, Elite Fourum post 657](https://www.elitefourum.com/t/14735/657) (2021-11-05) | Gives XY 2014-10-06, Furious Fists 2015-03-12, Phantom Forces and Kalos Starter Set 2015-06-02, Primal Clash 2015-08-14, Flashfire "February 5th, 2016", BREAKthrough 2016-11-23. A secondary compilation that credits bouncepaw and links pokeru.shoutwiki.com; it names no contemporary source for a day. Not entered. |
| KSS | [1C-Interes news 20310817](https://www.1c-interes.ru/news/20310817/) | HTTP 403 from both the fetch service and the browser; not read. |
| BKT | [CNews post 67312](https://zoom.cnews.ru/b/post/tehnoblog/67312) | Read: a general Pokémon article that gives no BREAKthrough sale date. The earlier reading in #612 is not confirmed by the current page text. |
| BKT | [VK `wall-68795228_126185`](https://vk.com/wall-68795228_126185) | Read on 2026-12-07 from the owner's screenshot (below). Entered. |

Apart from BKT, no date is entered from these leads. Source silence is not a finding.

## BREAKthrough: 2016-11-23 (2026-12-07)

The VK wall needs a login, so the collection owner opened the post and supplied a screenshot,
retained here as `vk-wall-68795228_126185.webp` (1964x966, WebP, no Exif, SHA-256
`fa73f7ffe408e086beac160b49c55b1b98ebe5658e98f1c6b6e86cdf32fcce06`). The post of the community
Мир Pokemon, dated 17 Oct 2016, announces that boosters and blisters of «Турбо Импульс» go on sale in
Russia on 23 November, with prerelease tournaments on 12-13 and 19-20 November. «Турбо Импульс» is
the Russian name TCGdex gives `xy8` (BREAKthrough); the booster in the post shows BREAKthrough's
Mewtwo artwork. Quuador's list above gives the same day, 2016-11-23.

The release event of `EDITION:WEST:Russian:BKT` now carries 2016-11-23 (day, not approximate,
provider `vk-mir-pokemon`, tier 3) in place of the TCGdex placeholder. Its id
`EVENT:WEST:BKT:Russian:launch-2015-11-04` is kept: event ids are opaque and are not renamed after a
date correction (DATA-GUIDE.md). The two BKT 118 items inherit it; their `dateSource` cites the post (rule D3).
The date is an announced sale day; no later source contradicting it was found.


## Round of 2026-12-07: KSS, BKT and Italian BCR

The owner allowed the Wayback Machine for pages that refuse direct access.

- **KSS (Стартовый набор Калоса), 2015-06-02, day.** The 1C-Interes shop news 20310817 (snapshot
  `20160701082312`) is titled «Новые выпуски коллекционной карточной игры Pokemon уже в продаже», is dated
  2 June 2015, and lists XY0 Kalos Starter Set and XY4 Phantom Forces with «Начало продаж: 02.06.2015».
  It reports a sale that has started, not an announcement. It is the first documented sale day, and
  Quuador gives the same day. Provider `retailer-listing`, tier 3.
- **BKT stays 2016-11-23, now approximate.** The VK post is an announcement, and #612 does not count
  announcements as a sale day; CNews had announced 22 November for one Moscow shop.
- **Italian BCR (Confini Varcati), 2013-02-08, day.** The press release «… Confini Varcati è ora
  disponibile!», London, 08/02/2013 (Star2Com press office, informazione.it, snapshot `20130414132300`),
  matches Pokémon Times' announced 8 February. pokemon.com's «01 febbraio 2013» had been recorded as a
  month only. Provider `informazione-it`, tier 3.

FLF stays a TCGdex placeholder: the LastSticker forum only bounds it between 20 Nov 2014 and
15 Jun 2015.

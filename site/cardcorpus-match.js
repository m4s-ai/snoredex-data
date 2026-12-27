// CardCorpus is accepted for this comparison; by owner decision (2026-12-01) it also grounds the English Jungle 27/64 highlighter-error and white-border test-print items (provider cardcorpus, tier 3).
export const normalize = value => String(value ?? "").normalize("NFKD")
  .replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
const numberKey = value => normalize(value).replace(/\d+/g, n => String(Number(n)));
const language = value => value === "es-ES" ? "es" : value;
const setName = value => normalize(value).replace(/^pokemon/, "");
const championshipName = value => normalize(value).replace(/worldchampionships?decks?/g, "");
// Explicit aliases for the same named products; never infer a relation from a similar code.
const setAliases = {
  UNP: "japanese/miscellaneous-promos",
  G2: "japanese/challenge-from-the-darkness-gym-challenge",
  EXS: "japanese/vending-sheet-1",
  sA: "japanese/grass-starter-set-v",
  svIba: "japanese/pokemon-card-game-battle-academy",
  CLV: "english/pokemon-tcg-classic-venusaur",
};
const finishMap = {non_holo: "non-holo", glossy: "non-holo", holo: "holo",
  cosmos_holo: "holo", vertical_line_holo: "holo", crosshatch_holo: "holo",
  reverse_holo: "reverse-holo", mirror_holo: "mirror-holo", poke_ball: "mirror-holo",
  master_ball: "mirror-holo", energy_symbol: "mirror-holo"};
const patterns = {cosmos_holo: "cosmos", crosshatch_holo: "crosshatch",
  poke_ball: "poke-ball", master_ball: "master-ball"};
// energy_symbol covers distinct treatments across sets, so it does not identify a specific pattern.

export function numberMatches(item, card, edition) {
  const printed = card.number?.printed;
  if (item.collectorNumber == null) return !printed || /^No\.?\s*143$/i.test(printed);
  const ownNumber = String(item.collectorNumber);
  const numbers = [ownNumber, `${item.localSetCode}${ownNumber}`,
    `${edition.printedSetCode ?? ""}${ownNumber}`];
  if (ownNumber.includes("/")) numbers.push(ownNumber.split("/")[0]);
  if (["prize-pack", "world-championship-deck"].includes(item.distribution?.kind)) numbers.push(ownNumber.split(" ").at(-1));
  const sameNumber = numbers.some(n => numberKey(n) === numberKey(card.number?.short ?? printed?.split("/")[0]));
  const total = printed?.split("/")[1];
  return sameNumber && (!total || !item.collectorNumberDenominator ||
    numberKey(total) === numberKey(item.collectorNumberDenominator));
}

export function cardCandidates(item, cards, edition, localization) {
  const possible = cards.filter(c => language(c.language) === language(localization.languageCode) &&
    numberMatches(item, c, edition));
  const aliasId = item.distribution?.name === "Quick Starter Gift Set Red Deck" ?
    "japanese/quick-starter-gift-set" : setAliases[item.localSetCode];
  const alias = possible.filter(c => c.set === aliasId && normalize(c.englishName) === normalize(item.cardName));
  if (alias.length) return alias;
  const byName = possible.filter(c => [c.setInfo.name, c.setInfo.englishName].some(n =>
    n && setName(n) && [item.localSetName, item.distribution?.name].some(s => s && setName(n) === setName(s))));
  if (byName.length) return byName;
  if (item.distribution?.kind === "world-championship-deck") {
    return possible.filter(c => championshipName(c.setInfo.englishName) === championshipName(item.distribution.name));
  }
  // A deck may reprint another set's code. It must match its own set name above.
  if (["prize-pack", "world-championship-deck", "fixed-deck"].includes(item.distribution?.kind)) return [];
  const codes = [item.localSetCode, edition.printedSetCode].filter(Boolean).map(normalize);
  return possible.filter(c => [c.setInfo.code, c.setInfo.printedCode].some(code =>
    code && codes.includes(normalize(code))));
}

function stampMatches(item, variant) {
  const marks = item.markings.filter(m => m.role === "distribution-promo");
  const identities = item.markings.filter(m => m.role === "print-identity" && m.kind !== "rarity-symbol");
  const kind = item.distribution?.kind;
  const knownDistribution = ["prerelease", "prerelease-staff", "prize-pack"].includes(kind);
  // null is missing annotation metadata; only positive incompatible identities return false.
  if (!variant.stamp) return marks.length || identities.length || knownDistribution ? null : true;
  const text = normalize(marks.map(m => `${m.kind} ${m.text}`).join(" "));
  const stamp = normalize(variant.stamp.replace(/stamp|silhouette/g, ""));
  if (stamp === "playpokemon") return /playpokemon|prizepack/.test(text + normalize(kind)) ? true : knownDistribution ? false : null;
  if (stamp === "staffprerelease") {
    if (text.includes("staff") || kind === "prerelease-staff") return true;
    return knownDistribution ? false : null;
  }
  if (stamp === "prerelease") {
    if (text.includes("staff") || kind === "prerelease-staff") return false;
    if (kind === "prerelease" || text.includes("prerelease")) return true;
    return knownDistribution ? false : null;
  }
  return text.includes(stamp) || identities.some(m => normalize(m.text).includes(stamp)) ? true : null;
}

export function variantState(item, variant) {
  if ((item.cardSize === "jumbo") !== (variant.material === "jumbo")) return "different";
  const error = {"missing-expansion-symbol": "no_set_symbol", "highlighter-error": "highlighter_error"}[item.errorClass] ?? item.errorClass;
  // A white-border test print is a corpus edition value, not an error state.
  const testPrint = variant.edition === "white_border_test_print";
  if ((error ?? null) !== (testPrint ? "white-border-test-print" : variant.errorState ?? null)) return "different";
  const noRarity = item.markings.some(m => m.kind === "rarity-symbol" && m.text === "No rarity symbol");
  const edition = noRarity ? "no_rarity" : {"1st Edition": "first_edition", Unlimited: "unlimited"}[item.edition];
  if (!testPrint && edition && variant.edition && edition !== variant.edition) return "different";
  const stampMatch = stampMatches(item, variant);
  if (stampMatch === false) return "different";
  if (!variant.finish) return "uncertain";
  // These two technical values share a collector family; a specific pattern still has to agree.
  const family = finish => finish === "mirror-holo" ? "reverse-holo" : finish;
  if (family(item.finish) !== family(finishMap[variant.finish])) return "different";
  const corpusPattern = patterns[variant.finish] ?? null, ownPattern = item.foilPattern ?? null;
  if (corpusPattern && ownPattern && corpusPattern !== ownPattern) return "different";
  if (stampMatch === null || corpusPattern !== ownPattern) return "uncertain";
  return Boolean(variant.edition) !== Boolean(edition) ? "uncertain" : "match";
}

export const variantKey = (card, variant) => `${card.set}/${card.id}/${variant.id}`;

export function compare(catalogue, snapshot) {
  const localizations = new Map(catalogue.localizations.map(l => [l.localizationId, l]));
  const editions = new Map(catalogue.setEditions.map(e => [e.setEditionId, e]));
  const matched = new Set(), possible = new Set();
  const rows = catalogue.items.filter(i => i.active).map(item => {
    const localization = localizations.get(item.localizationId);
    const cards = cardCandidates(item, snapshot.cards, editions.get(item.setEditionId), localization);
    const variants = cards.flatMap(card => card.variants.map(variant =>
      ({card, variant, state: variantState(item, variant)})));
    const exact = variants.filter(v => v.state === "match");
    const compatible = variants.filter(v => v.state !== "different");
    const status = cards.length === 1 && exact.length === 1 && compatible.length === 1 ? "match" : compatible.length ? "uncertain" : "snoredex-only";
    if (status === "match") matched.add(variantKey(exact[0].card, exact[0].variant));
    for (const v of compatible) possible.add(variantKey(v.card, v.variant));
    return {item, localization, cards, variants: status === "match" ? exact : variants,
      status, language: localization.languageCode};
  });
  for (const card of snapshot.cards) {
    for (const variant of card.variants) {
      const key = variantKey(card, variant);
      if (!matched.has(key)) rows.push({cards: [card], variants: [{card, variant}],
        status: possible.has(key) ? "uncertain-corpus" : "cardcorpus-only", language: card.language});
    }
  }
  return rows;
}

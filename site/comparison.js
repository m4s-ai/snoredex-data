import {compare, normalize} from "./cardcorpus-match.js";

const labels = {match: "Treffer", uncertain: "Zuordnung offen", "uncertain-corpus": "Zuordnung offen",
  "snoredex-only": "Kein CardCorpus-Match", "cardcorpus-only": "Kein Snoredex-Match"};
const languageNames = new Intl.DisplayNames(["de"], {type: "language"});
const languageName = tag => tag === "es" || tag === "es-ES" ? "Spanisch (Europa)" :
  tag === "es-419" ? "Spanisch (LATAM)" : languageNames.of(tag);
// CardCorpus tags European Spanish "es"; the language filter offers it as "es-ES".
const filterLanguage = tag => tag === "es" ? "es-ES" : tag;
const $ = selector => document.querySelector(selector);
const text = (tag, value, className) => {
  const element = document.createElement(tag);
  element.textContent = value;
  if (className) element.className = className;
  return element;
};
function link(label, href) {
  const a = text("a", label);
  a.href = href;
  return a;
}
function snoredexCell(row) {
  const cell = document.createElement("td");
  if (!row.item) {
    cell.append(text("p", row.status === "uncertain-corpus" ? "Kein eindeutiger Treffer" : "Kein Match im Katalog", "missing"));
    return cell;
  }
  const i = row.item;
  cell.append(link(`${i.localCardName || i.cardName} · ${i.collectorNumber ?? "ohne Nummer"}${i.collectorNumberDenominator ? "/" + i.collectorNumberDenominator : ""}`,
    `_site/cards/${encodeURIComponent(i.itemId)}/`));  // served from the repository root beside the built artifact
  cell.append(text("p", `${i.localSetName} (${i.localSetCode})`));
  cell.append(text("p", `${languageName(row.language)} · ${i.edition || "Edition: —"} · ${i.finish || "Finish: unbekannt"}`));
  const details = [i.foilPattern, ...i.markings.map(m => m.text), i.cardSize === "jumbo" ? "Jumbo" : null,
    i.errorClass, i.itemKind !== "verified-printing" ? "Recherchekandidat" : null].filter(Boolean);
  if (details.length) cell.append(text("p", details.join(" · "), "detail"));
  return cell;
}
function corpusCell(row) {
  const cell = document.createElement("td");
  if (!row.cards.length) {
    cell.append(text("p", "Kein Match bei CardCorpus", "missing"));
    return cell;
  }
  for (const card of row.cards) {
    const box = text("div", "", "variant");
    const url = `https://pennysleeve.app/sets/${card.set.split("/").map(encodeURIComponent).join("/")}/${encodeURIComponent(card.id)}`;
    box.append(link(`${card.name} · ${card.number?.printed || "ohne Nummer"}`, url));
    box.append(text("p", card.setInfo.englishName || card.setInfo.name));
    for (const {variant} of row.variants.filter(v => v.card === card)) {
      box.append(text("p", `${languageName(card.language)} · ${variant.edition?.replaceAll("_", " ") || "Edition: —"} · ${variant.finish?.replaceAll("_", " ") || "Finish: unbekannt"}`));
      box.append(text("p", [variant.name, variant.stamp, variant.material, variant.errorState].filter(Boolean).join(" · "), "detail"));
    }
    cell.append(box);
  }
  return cell;
}
async function read(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  return response.json();
}
async function main() {
  const [catalogue, snapshot] = await Promise.all([read("collector_catalogue.json"), read("site/cardcorpus-snorlax.json")]);
  const rows = compare(catalogue, snapshot);
  const activeCount = catalogue.items.filter(i => i.active).length;
  const variantCount = snapshot.cards.reduce((n, c) => n + c.variants.length, 0);
  $("#source").textContent = `Snoredex: ${activeCount} Einträge, Stand ${catalogue.meta.dataAsOf} · CardCorpus: ${snapshot.cards.length} Karten / ${variantCount} Varianten, Release ${snapshot.source.release}.`;
  const languages = [...new Set(rows.map(r => filterLanguage(r.language)))].sort((a,b) => languageName(a).localeCompare(languageName(b), "de"));
  for (const tag of languages) {
    const option = text("option", languageName(tag));
    option.value = tag;
    $("#language").append(option);
  }
  const rendered = rows.map(row => {
    const tr = document.createElement("tr");
    tr.className = row.status;
    tr.append(snoredexCell(row), corpusCell(row), text("td", labels[row.status]));
    return {row, tr, search: normalize(tr.textContent)};
  });
  $("#rows").append(...rendered.map(r => r.tr));
  function filter() {
    const query = normalize($("#search").value), lang = $("#language").value, status = $("#status").value;
    let shown = 0;
    for (const entry of rendered) {
      const r = entry.row;
      const state = status === "gaps" ? r.status !== "match" : status === "uncertain" ? r.status.startsWith("uncertain") : !status || r.status === status;
      entry.tr.hidden = !(state && (!lang || filterLanguage(r.language) === lang) && entry.search.includes(query));
      if (!entry.tr.hidden) shown++;
    }
    const count = status => rows.filter(r => r.status === status).length;
    $("#summary").textContent = `${shown} Zeilen angezeigt · ${count("match")} Treffer · ${count("snoredex-only")} Snoredex ohne Match · ${count("cardcorpus-only")} CardCorpus-Varianten ohne Match · ${count("uncertain") + count("uncertain-corpus")} offene Zuordnungen`;
  }
  for (const id of ["#search", "#language", "#status"]) $(id).addEventListener("input", filter);
  filter();
}
main().catch(error => {
  $("#source").textContent = "Vergleich konnte nicht geladen werden. Bitte die Seite über einen Webserver öffnen und erneut laden.";
  $("#summary").textContent = error.message;
});

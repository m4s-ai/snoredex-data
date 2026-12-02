/* Snoredex review view: table filtering and sorting, evidence and correction links.
 *
 * Vanilla JS, no dependencies, and no third-party network calls. Row data are embedded in the page
 * as JSON script blocks. Corrections use the linked GitHub issue form.
 *
 * Two invariants hold throughout:
 *   - a row is identified by its stable `rowId`, never by its position, so sorting and filtering
 *     cannot retarget a correction link;
 *   - nothing here infers data. The page shows what the export says, including the difference
 *     between "no evidence" and "not attributable to this product".
 */
(function () {
  "use strict";

  const readJSON = (id) => JSON.parse(document.getElementById(id).textContent);
  const ROWS = readJSON("data-rows");
  const DETAIL_SPAN = document.querySelectorAll("#collection-table thead th").length;

  // FINISH_LABELS and PATTERN_LABELS live in social.js, shared with the gallery and card pages.

  const $ = (sel, root) => (root || document).querySelector(sel);
  const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));


  function escapeHTML(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  const finishLabel = (value) => FINISH_LABELS[value] || value;
  const patternLabel = (value) => PATTERN_LABELS[value] ||
    String(value || "").replace(/-/g, " ").replace(/^./, (c) => c.toUpperCase());


  // Collector numbers are not lexicographic: "9" sorts before "10", and "TG10" before "TG2"
  // only if the digit runs are compared as numbers. Split into alternating text/number parts.
  function naturalKey(value) {
    const parts = String(value == null ? "" : value).match(/(\d+|\D+)/g) || [];
    return parts.map((part) => (/^\d+$/.test(part) ? part.padStart(12, "0") : part.toLowerCase()));
  }

  function compareNatural(a, b) {
    const ka = naturalKey(a);
    const kb = naturalKey(b);
    for (let i = 0; i < Math.max(ka.length, kb.length); i += 1) {
      const x = ka[i] === undefined ? "" : ka[i];
      const y = kb[i] === undefined ? "" : kb[i];
      if (x !== y) return x < y ? -1 : 1;
    }
    return 0;
  }

  const SORTERS = {
    release: (r) => r.dateSort,
    name: (r) => r.name.toLowerCase(),
    setCode: (r) => r.setCode.toLowerCase(),
    setName: (r) => r.setName.toLowerCase(),
    number: null, // compared naturally in sortRows
    rarity: (r) => (r.rarity || "").toLowerCase(),
    artist: (r) => (r.artist || "").toLowerCase(),
    edition: (r) => r.edition.toLowerCase(),
    finish: (r) => r.finishes.join(","),
    pattern: (r) => r.patterns.join(","),
    marking: (r) => r.markings.join(","),
    markingRole: (r) => r.markingRoles.join(","),
    size: (r) => r.sizes.join(","),
    distribution: (r) => r.distributions.join(","),
    evidence: (r) => r.evidence.join(","),
    language: (r) => r.languageOrder,
  };

  let sortKey = "release";
  let sortDir = 1;

  function sortRows(rows) {
    const get = SORTERS[sortKey];
    const sorted = rows.slice();
    sorted.sort((a, b) => {
      let cmp;
      if (sortKey === "number") cmp = compareNatural(a.number, b.number);
      else {
        const x = get(a);
        const y = get(b);
        cmp = x === y ? 0 : x < y ? -1 : 1;
      }
      // Equal keys fall back to the default order (date, artwork, number, variant, language),
      // always ascending, so a column sort never scrambles the rows it does not separate.
      return cmp ? cmp * sortDir : a.order - b.order;
    });
    return sorted;
  }


  // The checkbox facets, each a <fieldset id="f-…"> in templates/index.html. Card name and collector
  // number have no facet: the search covers both (owner, 2026-12-02).
  const MULTI = ["dateStatus", "setCode", "setName", "edition",
    "language", "rarity", "artist", "finish", "pattern", "marking",
    "markingRole", "size", "distribution", "evidence"];
  // Columns a reader may hide or show; the identity block, language, edition and finish always show.
  const OPTIONAL_COLUMNS = [["setName", "col-expansion", "Expansion"], ["rarity", "col-rarity", "Rarity"],
    ["artist", "col-artist", "Artist"], ["pattern", "col-pattern", "Pattern"],
    ["marking", "col-marking", "Stamp / marking"], ["markingRole", "col-marking-role", "Marking role"],
    ["size", "col-size", "Size"], ["distribution", "col-distribution", "Distribution"],
    ["evidence", "col-evidence", "Evidence"]];
  const DEFAULT_COLUMNS = ["setName", "rarity", "artist", "pattern", "marking"];
  const state = { q: "", yearFrom: "", yearTo: "", cols: DEFAULT_COLUMNS.slice(),
    ...Object.fromEntries(MULTI.map((field) => [field, []])) };

  const valuesOrNone = (values) => values && values.length ? values : ["—"];

  const ROW_FIELD = {
    dateStatus: (r) => [r.dateStatus],
    setCode: (r) => [r.setGroup],
    setName: (r) => [r.setName],
    edition: (r) => [r.edition],
    language: (r) => [r.languageLabel],
    rarity: (r) => [r.rarity || "—"],
    artist: (r) => [r.artist || "—"],
    finish: (r) => valuesOrNone(r.finishes),
    pattern: (r) => valuesOrNone(r.patterns),
    marking: (r) => valuesOrNone(r.markings),
    markingRole: (r) => valuesOrNone(r.markingRoles),
    size: (r) => valuesOrNone(r.sizes),
    distribution: (r) => valuesOrNone(r.distributions),
    evidence: (r) => valuesOrNone(r.evidence),
  };

  function matches(row, skipField) {
    if (state.q) {
      const needle = state.q.toLowerCase();
      if (!row.search.includes(needle)) return false;
    }
    // AND between fields, OR within a field.
    for (const field of MULTI) {
      const chosen = state[field];
      if (!chosen.length || field === skipField) continue;
      const values = ROW_FIELD[field](row);
      if (!values.some((v) => chosen.includes(v))) return false;
    }
    const year = parseInt(row.dateSort.slice(0, 4), 10);
    if (state.yearFrom && year < parseInt(state.yearFrom, 10)) return false;
    if (state.yearTo && year > parseInt(state.yearTo, 10)) return false;

    return true;
  }


  function writeURL() {
    const params = new URLSearchParams();
    if (state.q) params.set("q", state.q);
    MULTI.forEach((f) => { if (state[f].length) params.set(f, state[f].join("~")); });
    ["yearFrom", "yearTo"].forEach((f) => {
      if (state[f] !== "") params.set(f, state[f]);
    });
    if (sortKey !== "release" || sortDir !== 1) params.set("sort", `${sortKey}:${sortDir > 0 ? "a" : "d"}`);
    if (state.cols.join("~") !== DEFAULT_COLUMNS.join("~")) params.set("cols", state.cols.join("~") || "none");
    const query = params.toString();
    const url = window.location.pathname + (query ? "?" + query : "") + window.location.hash;
    window.history.replaceState(null, "", url);
  }

  function readURL() {
    const params = new URLSearchParams(window.location.search);
    const allowed = new Set(["q", "yearFrom", "yearTo", "sort", "cols", ...MULTI]);
    const columnKeys = OPTIONAL_COLUMNS.map(([key]) => key);
    const invalid = [...params].some(([key, value]) => {
      if (!allowed.has(key) || params.getAll(key).length !== 1) return true;
      if (MULTI.includes(key)) return value.split("~").some(v => !distinct(ROW_FIELD[key]).includes(v));
      if (key === "cols") return value !== "none" && value.split("~").some((v) => !columnKeys.includes(v));
      if (key === "sort") {
        const parts = value.split(":");
        return parts.length !== 2 || !Object.hasOwn(SORTERS, parts[0]) || !["a", "d"].includes(parts[1]);
      }
      if (key === "yearFrom" || key === "yearTo") {
        const input = document.getElementById("f-" + key);
        return !/^\d{4}$/.test(value) || Number(value) < Number(input.min) || Number(value) > Number(input.max);
      }
      return false;
    });
    if (invalid) {
      window.history.replaceState(null, "", window.location.pathname + window.location.hash);
      return;
    }
    state.q = params.get("q") || "";
    MULTI.forEach(f => { state[f] = (params.get(f) || "").split("~").filter(Boolean); });
    ["yearFrom", "yearTo"].forEach(f => { state[f] = params.get(f) || ""; });
    if (params.has("cols")) {
      const shown = params.get("cols").split("~");
      state.cols = columnKeys.filter((key) => shown.includes(key));
    }
    if (params.has("sort")) {
      const [key, direction] = params.get("sort").split(":");
      sortKey = key; sortDir = direction === "a" ? 1 : -1;
    }
  }


  function distinct(getter) {
    const set = new Set();
    ROWS.forEach((row) => getter(row).forEach((v) => { if (v) set.add(v); }));
    return Array.from(set).sort((a, b) => compareNatural(a, b));
  }

  // A facet option's words: finish and pattern labels, "No edition mark", token words, and for a set
  // group its most common expansion name beside the code. Values themselves stay raw.
  let setGroupNames = new Map();

  function optionLabel(field, value) {
    if (value === "—") return "None recorded";
    if (field === "setCode") return (setGroupNames.get(value) || [value])[0] + " · " + value;
    if (field === "finish") return finishLabel(value);
    if (field === "pattern") return patternLabel(value);
    if (field === "edition" && value === "none") return "No edition mark";
    return TOKEN_FIELDS.has(field) ? displayValue(value) : value;
  }

  // Every expansion name of a set group, most common first: the cross-language set facet shows the
  // first and searches them all.
  function groupNames() {
    const counts = new Map();
    ROWS.forEach((row) => {
      const names = counts.get(row.setGroup) || new Map();
      names.set(row.setName, (names.get(row.setName) || 0) + 1);
      counts.set(row.setGroup, names);
    });
    return new Map([...counts].map(([group, names]) =>
      [group, [...names].sort((a, b) => b[1] - a[1]).map(([name]) => name)]));
  }

  // Long facets get a search box that narrows the visible options by their words.
  function facetSearch(fieldset, label) {
    const input = document.createElement("input");
    input.type = "search";
    input.className = "facet-search";
    input.placeholder = "Search " + label.toLowerCase() + "…";
    input.setAttribute("aria-label", "Search " + label + " options");
    input.addEventListener("input", () => {
      const needle = input.value.trim().toLowerCase();
      $$(".facet-option", fieldset).forEach((option) => {
        option.hidden = Boolean(needle) && !option.dataset.search.includes(needle);
      });
    });
    return input;
  }

  function facetOption(field, value) {
    const option = document.createElement("label");
    option.className = "facet-option";
    const words = optionLabel(field, value);
    option.dataset.search = [words, ...(field === "setCode" ? setGroupNames.get(value) || [] : [])]
      .join(" ").toLowerCase();
    option.innerHTML = '<input type="checkbox" value="' + escapeHTML(value) + '"><span class="facet-label">' +
      escapeHTML(words) + '</span><span class="facet-count"></span>';
    return option;
  }

  function buildFacet(field) {
    const fieldset = document.getElementById("f-" + field);
    const label = fieldset.querySelector("legend").textContent;
    const values = distinct(ROW_FIELD[field]);
    const languageOrder = new Map(ROWS.map((r) => [r.languageLabel, r.languageOrder]));
    if (field === "language") values.sort((a, b) => languageOrder.get(a) - languageOrder.get(b));
    if (field === "setCode") values.sort((a, b) => compareNatural(optionLabel(field, a), optionLabel(field, b)));
    if (values.length > 10) fieldset.appendChild(facetSearch(fieldset, label));
    const list = document.createElement("div");
    list.className = "facet-options";
    values.forEach((value) => list.appendChild(facetOption(field, value)));
    fieldset.appendChild(list);
    fieldset.addEventListener("change", (event) => {
      if (!event.target.matches('input[type="checkbox"]')) return;
      state[field] = $$('input[type="checkbox"]:checked', fieldset).map((box) => box.value);
      render();
    });
  }

  // How many rows each option would show, given every other active filter.
  function refreshFacetCounts() {
    MULTI.forEach((field) => {
      const counts = new Map();
      ROWS.filter((row) => matches(row, field)).forEach((row) =>
        ROW_FIELD[field](row).forEach((value) => counts.set(value, (counts.get(value) || 0) + 1)));
      $$(".facet-option", document.getElementById("f-" + field)).forEach((option) => {
        const box = option.querySelector("input");
        const count = counts.get(box.value) || 0;
        option.querySelector(".facet-count").textContent = count;
        option.classList.toggle("is-empty", count === 0 && !box.checked);
      });
    });
  }

  // A menu's summary carries how many of its values are chosen ("Language · 2").
  function refreshMenuSummaries() {
    $$(".facet-menu").forEach((menu) => {
      const chosen = $$('.facet input[type="checkbox"]:checked', menu).length;
      const summary = menu.querySelector("summary");
      summary.textContent = summary.dataset.label + (chosen ? " · " + chosen : "");
      menu.classList.toggle("is-active", chosen > 0);
    });
  }

  // One open menu at a time; a click outside closes it.
  function initMenus() {
    const menus = $$(".facet-menu, .columns-menu");
    menus.forEach((menu) => menu.addEventListener("toggle", () => {
      if (menu.open) menus.forEach((other) => { if (other !== menu) other.open = false; });
    }));
    document.addEventListener("click", (event) => {
      menus.forEach((menu) => { if (menu.open && !menu.contains(event.target)) menu.open = false; });
    });
  }

  function buildColumnMenu() {
    const box = $("#column-choices");
    OPTIONAL_COLUMNS.forEach(([key, , label]) => {
      const option = document.createElement("label");
      option.className = "facet-option";
      option.innerHTML = '<input type="checkbox" value="' + key + '"><span class="facet-label">' + label + "</span>";
      box.appendChild(option);
    });
    box.addEventListener("change", () => {
      state.cols = $$("input:checked", box).map((input) => input.value);
      render();
    });
  }

  function applyColumns() {
    const table = $("#collection-table");
    OPTIONAL_COLUMNS.forEach(([key, cls]) => table.classList.toggle("hide-" + cls, !state.cols.includes(key)));
    $$("#column-choices input").forEach((input) => { input.checked = state.cols.includes(input.value); });
  }

  function buildControls() {
    setGroupNames = groupNames();
    MULTI.forEach(buildFacet);
    buildColumnMenu();
    initMenus();

    $("#mobile-sort-key").addEventListener("change", (event) => {
      sortKey = event.target.value;
      sortDir = 1;
      render();
    });
    $("#mobile-sort-direction").addEventListener("click", () => {
      sortDir = -sortDir;
      render();
    });

    $("#f-q").addEventListener("input", (event) => { state.q = event.target.value; render(); });
    ["yearFrom", "yearTo"].forEach((field) => {
      $("#f-" + field).addEventListener("input", (event) => { state[field] = event.target.value; render(); });
    });
    $("#reset").addEventListener("click", () => {
      MULTI.forEach((f) => { state[f] = []; });
      state.cols = DEFAULT_COLUMNS.slice();
      state.q = ""; state.yearFrom = ""; state.yearTo = "";
      sortKey = "release"; sortDir = 1;
      syncControls();
      render();
    });

    document.addEventListener("click", (event) => {
      const button = event.target.closest && event.target.closest("button.sort");
      if (!button) return;
      activateSort(button.dataset.key);
    });
  }

  function syncSortControls() {
    $("#mobile-sort-key").value = sortKey;
    const direction = $("#mobile-sort-direction");
    const ascending = sortDir > 0;
    direction.textContent = ascending ? "↑ Ascending" : "↓ Descending";
    direction.setAttribute("aria-label", ascending ? "Sort ascending" : "Sort descending");
  }

  function syncControls() {
    $("#f-q").value = state.q;
    MULTI.forEach((field) => {
      $$('input[type="checkbox"]', document.getElementById("f-" + field)).forEach((box) => {
        box.checked = state[field].includes(box.value);
      });
    });
    ["yearFrom", "yearTo"].forEach((f) => { $("#f-" + f).value = state[f]; });
    syncSortControls();
  }

  function activateSort(key) {
    if (!Object.hasOwn(SORTERS, key)) return;
    if (sortKey === key) sortDir = -sortDir;
    else { sortKey = key; sortDir = 1; }
    render();
  }

  function renderChips() {
    const box = $("#chips");
    box.innerHTML = "";
    const add = (label, clear) => {
      const chip = document.createElement("span");
      chip.className = "chip";
      chip.textContent = label + " ";
      const button = document.createElement("button");
      button.type = "button";
      button.setAttribute("aria-label", "Remove filter " + label);
      button.textContent = "×";
      button.addEventListener("click", () => { clear(); syncControls(); render(); });
      chip.appendChild(button);
      box.appendChild(chip);
    };
    if (state.q) add('search "' + state.q + '"', () => { state.q = ""; });
    MULTI.forEach((field) => {
      state[field].forEach((value) => {
        const label = document.querySelector("#f-" + field + " legend").textContent;
        add(label + ": " + optionLabel(field, value),
          () => { state[field] = state[field].filter((v) => v !== value); });
      });
    });
    if (state.yearFrom) add("from " + state.yearFrom, () => { state.yearFrom = ""; });
    if (state.yearTo) add("to " + state.yearTo, () => { state.yearTo = ""; });
  }


  let visibleRows = [];
  let refreshLanguageEvidence = () => {};
  let refreshCardPreview = () => {};

  // Fields whose values are data-model tokens ("vending-sheet"); they display as words.
  const TOKEN_FIELDS = new Set(["markingRole", "size", "distribution", "evidence", "dateStatus"]);
  // The evidence every ordinary row carries; only a departure from it is worth a label (owner, 2026-12-02).
  const USUAL_EVIDENCE = new Set(["confirmed", "positive-evidence-only", "verified-printing"]);
  const evidenceDepartures = (row) => row.evidence.filter((token) => !USUAL_EVIDENCE.has(token));
  const words = (values) => values.map(displayValue).join(", ");

  function pill(text, cls) {
    return '<span class="pill ' + escapeHTML(cls) + '">' + escapeHTML(text) + "</span>";
  }

  function clippedCell(value, classes, rendered) {
    const text = value || "—";
    return '<td class="secondary ' + classes + '"><span class="cell-clip" title="' +
      escapeHTML(text) + '">' + (rendered === undefined ? escapeHTML(text) : rendered) +
      "</span></td>";
  }

  /* How strong the evidence behind a confirmed language is (#32). Confirmed is not one thing:
     an official database entry and an uncorroborated owner attestation are both "present" and a
     reader deciding whether to trust a row needs to be able to tell them apart. Tier comes from
     the provider registry; "checkable" means the citation is a URL a reader can follow. */
  function evidenceNote(row, code) {
    const ev = row.langEvidence && row.langEvidence[code];
    if (!ev) return null;
    const parts = [];
    if (ev.provider) parts.push(ev.provider);
    if (ev.tier) parts.push("tier " + ev.tier);
    parts.push(ev.corroborated ? "corroborated" : "single source");
    if (!ev.checkable) parts.push("no public URL");
    return { text: parts.join(", "), tier: ev.tier || 0,
             weak: !ev.checkable && !ev.corroborated };
  }

  // Details use the same structured identity and evidence as the visible row.
  function rowDetailHTML(row) {
    const entries = [
      ["Card", '<a href="card.html?item=' + encodeURIComponent(row.rowId) + '">Card detail page</a>'],
      ["Release", escapeHTML(row.dateDisplay) + (row.dateSource && row.dateSource.url
        ? ' · <a class="release-source" href="' + escapeHTML(row.dateSource.url) +
          '" target="_blank" rel="noopener">' +
          escapeHTML(row.dateSource.page || row.dateSource.provider || "Reviewed source") + "</a>" : "")],
      ["Expansion", escapeHTML(row.setName || "—")],
      ["Set code", escapeHTML(row.printedSetCode ? row.printedSetCode + " (printed)"
        : row.setCode + " (catalogue code; no printed code recorded)")],
      ["Base set code", escapeHTML(row.baseSetCode || "—")],
      ["Cardmarket code", escapeHTML((row.cardmarketSetCodes || []).join(", ") || "—")],
      ["Related sets", (row.relatedSets || []).map(escapeHTML).join("<br>") || "—"],
      ["Language", escapeHTML(row.languageLabel)],
      ["Rarity", escapeHTML(row.rarity || "—")],
      ["Artist", escapeHTML(row.artist || "—")],
      ["Edition", escapeHTML(row.edition === "none" ? "No edition mark" : row.edition)],
      ["Pattern", escapeHTML(row.patterns.join(", ") || "—")],
      ["Stamp / marking", escapeHTML(row.markings.join(", ") || "—")],
      ["Marking role", escapeHTML(words(row.markingRoles) || "—")],
      ["Size", escapeHTML(words(row.sizes) || "—")],
      ["Distribution", escapeHTML(words(row.distributions) || "—")],
      ["Evidence", escapeHTML(words(row.evidence) || "—")],
      ["Correction", '<a class="correction-link" href="' + escapeHTML(row.correctionUrl) +
        '" target="_blank" rel="noopener">Report a correction</a>'],
      ["Sources", siteLinks(row.sourceLinks || []).map(([label, url]) => '<a href="' + escapeHTML(url) +
        '" target="_blank" rel="noopener">' + escapeHTML(label) + '</a>').join('<br>') || "—"],
    ];
    return '<dl class="rowdetail-list">' + entries
      .map(([term, value]) => "<dt>" + term + "</dt><dd>" + value + "</dd>").join("") + "</dl>";
  }

  function rowHTML(row, index) {
    const detailId = "rowdetail-" + index;
    // The printed code where one is recorded, else the catalogue's legacy code; sorting stays on the latter.
    const shownCode = row.printedSetCode || row.setCode;
    const note = evidenceNote(row, row.langCodes[0]);
    const label = row.languageLabel + ": confirmed";
    const languageCell = '<td class="col-language" data-tier="' + (note ? note.tier : 0) +
      '" data-unverifiable="' + Boolean(note && note.weak) + '">' +
      (note ? '<button type="button" class="lang-evidence-trigger" aria-expanded="false" aria-label="' +
        escapeHTML(label + " — " + note.text) + '" data-label="' + escapeHTML(label) +
        '" data-evidence="' + escapeHTML(note.text) + '"><span>' + escapeHTML(row.languageLabel) +
        '</span></button>' : escapeHTML(row.languageLabel)) + '</td>';
    const finishPills = row.finishDisplay.map((f) => pill(f.label, f.status)).join("");
    const departures = evidenceDepartures(row);
    const image = row.image
      ? '<button type="button" class="card-preview-trigger" aria-expanded="false" ' +
        'aria-label="Enlarge card image: ' + escapeHTML(row.name) + '" title="Enlarge card image">' +
        '<img loading="lazy" src="' + escapeHTML(row.image) + '" alt="' + escapeHTML(row.name) + '">' +
        "</button>"
      : "";
    const patternBadges = row.patterns.map((pattern) =>
      '<span class="treatment">' + escapeHTML(patternLabel(pattern)) + "</span>").join("");
    const release = escapeHTML(row.dateDisplay);
    return (
      "<tr>" +
      // Identity block, in the order and with the classes templates/index.html declares for the header —
      // app.css pins exactly these five columns, so the two must not drift apart (#124).
      '<td class="img">' + image + "</td>" +
      '<td class="col-release">' + release + "</td>" +
      '<td class="col-card"><a class="card-link" href="card.html?item=' + encodeURIComponent(row.rowId) + '">' +
        escapeHTML(row.name) + "</a></td>" +
      '<td class="col-set">' + escapeHTML(shownCode) + "</td>" +
      '<td class="col-number">' + escapeHTML(row.number || "—") + "</td>" +
      languageCell +
      clippedCell(row.setName, "col-expansion") +
      clippedCell(row.rarity || "—", "col-rarity") +
      clippedCell(row.artist || "—", "col-artist") +
      '<td class="col-edition"' + (row.edition === "none" ? ' title="No edition mark">—' : ">" +
        escapeHTML(row.edition)) + "</td>" +
      '<td class="col-finish">' + (finishPills || '<span class="pill pending">no evidence</span>') + "</td>" +
      clippedCell(row.patterns.join(", ") || "—", "col-pattern", patternBadges || "—") +
      clippedCell(row.markings.join(", ") || "—", "col-marking") +
      clippedCell(words(row.markingRoles) || "—", "col-marking-role") +
      clippedCell(words(row.sizes), "col-size") +
      clippedCell(words(row.distributions) || "—", "col-distribution") +
      clippedCell(words(departures), "col-evidence" + (departures.length ? "" : " is-usual"),
        departures.map((e) => pill(displayValue(e), e)).join("") || "") +
      '<td class="col-more">' +
      '<button type="button" class="rowmore" aria-expanded="false" aria-controls="' + detailId + '" ' +
      'data-row-id="' + escapeHTML(row.rowId) + '" data-detail-id="' + detailId + '" ' +
      'aria-label="More details for ' +
      escapeHTML(row.name + " " + row.setCode + " " + (row.number || "")) + '">Info</button>' +
      "</td>" +
      "</tr>"
    );
  }

  function render() {
    visibleRows = sortRows(ROWS.filter(matches));

    syncSortControls();

    $$("thead th[data-key]").forEach((th) => {
      th.setAttribute("aria-sort",
        th.dataset.key === sortKey ? (sortDir > 0 ? "ascending" : "descending") : "none");
    });

    const body = $("#rows");
    if (!visibleRows.length) {
      body.innerHTML = '<tr><td class="empty" colspan="' + DETAIL_SPAN +
        '">No rows match these filters. Use <strong>Reset all</strong> to start over.</td></tr>';
    } else {
      // Year separators are only meaningful in chronological order. Under any other sort they
      // would attach a heading to cards that are not from that year, so they are omitted and
      // restored automatically when the release sort returns.
      const chronological = sortKey === "release";
      let previousYear = null;
      const parts = [];
      visibleRows.forEach((row) => {
        if (chronological) {
          const year = row.dateSort.slice(0, 4);
          if (year !== previousYear) {
            previousYear = year;
            parts.push('<tr class="yearsep"><td colspan="' + DETAIL_SPAN + '">' +
              (year === "9999" ? "Undated" : year) + "</td></tr>");
          }
        }
        parts.push(rowHTML(row, parts.length));
      });
      body.innerHTML = parts.join("");
    }

    $("#count").textContent = "Showing " + visibleRows.length + " of " + ROWS.length + " rows";
    renderChips();
    refreshFacetCounts();
    refreshMenuSummaries();
    applyColumns();
    writeURL();
    window.requestAnimationFrame(() => {
      refreshClippedCells();
      refreshLanguageEvidence();
      refreshCardPreview();
    });
  }


  let refreshClippedCells = () => {};

  function initClippedCells() {
    // Runs after every render — including every keystroke in the search field — over roughly two
    // thousand cells. Measuring and marking in one pass interleaves reads with writes, so each
    // attribute write invalidates style for the next scrollWidth read and layout runs again. The
    // measurements are taken first, then applied, and a cell already in the right state is left
    // alone: 10.9ms to 4.1ms per pass at 3072px, which is the difference between fitting in a
    // frame and dropping one.
    const update = () => {
      const cells = $$(".cell-clip");
      const clipping = cells.map((cell) =>
        cell.classList.contains("is-expanded") ? null : cell.scrollWidth > cell.clientWidth + 1);
      cells.forEach((cell, index) => {
        const clipped = clipping[index];
        if (clipped === null) return;
        if (clipped) {
          if (cell.dataset.clipped === "true") return;
          const text = cell.getAttribute("title") || cell.textContent.trim();
          cell.dataset.clipped = "true";
          cell.tabIndex = 0;
          cell.setAttribute("role", "button");
          cell.setAttribute("aria-expanded", "false");
          cell.setAttribute("aria-label", text + ". Show full value");
        } else if (cell.dataset.clipped) {
          delete cell.dataset.clipped;
          cell.removeAttribute("tabindex");
          cell.removeAttribute("role");
          cell.removeAttribute("aria-expanded");
          cell.removeAttribute("aria-label");
        }
      });
    };

    const toggle = (cell, force) => {
      if (!cell || (cell.dataset.clipped !== "true" && !cell.classList.contains("is-expanded"))) return;
      const expanded = force === undefined ? !cell.classList.contains("is-expanded") : force;
      const text = cell.getAttribute("title") || cell.textContent.trim();
      cell.classList.toggle("is-expanded", expanded);
      cell.dataset.clipped = "true";
      cell.tabIndex = 0;
      cell.setAttribute("role", "button");
      cell.setAttribute("aria-expanded", String(expanded));
      cell.setAttribute("aria-label", text + (expanded ? ". Hide full value" : ". Show full value"));
      if (!expanded) window.requestAnimationFrame(update);
    };

    document.addEventListener("click", (event) => {
      const cell = event.target.closest && event.target.closest(".cell-clip");
      if (cell) toggle(cell);
    });
    document.addEventListener("keydown", (event) => {
      const cell = event.target.closest && event.target.closest(".cell-clip");
      if (!cell) return;
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        toggle(cell);
      } else if (event.key === "Escape" && cell.classList.contains("is-expanded")) {
        event.preventDefault();
        toggle(cell, false);
      }
    });
    // A window drag fires resize continuously; one measurement per frame is enough.
    let scheduled = 0;
    window.addEventListener("resize", () => {
      if (scheduled) return;
      scheduled = window.requestAnimationFrame(() => { scheduled = 0; update(); });
    });
    return update;
  }


  function initLanguageEvidence() {
    const popover = document.createElement("div");
    popover.id = "collection-language-evidence";
    popover.className = "lang-evidence-popover";
    popover.hidden = true;
    popover.setAttribute("aria-hidden", "true");
    popover.setAttribute("role", "status");
    popover.setAttribute("aria-live", "polite");
    document.body.appendChild(popover);

    let active = null;

    const position = () => {
      if (!active || popover.hidden) return;
      const anchor = active.getBoundingClientRect();
      const box = popover.getBoundingClientRect();
      const gap = 10;
      const margin = 12;
      let left;
      let top;

      if (window.innerWidth <= 720) {
        left = (window.innerWidth - box.width) / 2;
        top = (window.innerHeight - box.height) / 2;
      } else {
        left = anchor.left;
        top = anchor.bottom + gap;
        if (left + box.width > window.innerWidth - margin) left = anchor.right - box.width;
        if (top + box.height > window.innerHeight - margin) top = anchor.top - box.height - gap;
      }

      popover.style.left = Math.round(Math.max(margin,
        Math.min(left, window.innerWidth - box.width - margin))) + "px";
      popover.style.top = Math.round(Math.max(margin,
        Math.min(top, window.innerHeight - box.height - margin))) + "px";
    };

    const hide = () => {
      if (active) {
        active.setAttribute("aria-expanded", "false");
        active.removeAttribute("aria-describedby");
      }
      active = null;
      popover.hidden = true;
      popover.setAttribute("aria-hidden", "true");
    };

    const show = (trigger) => {
      if (active && active !== trigger) {
        active.setAttribute("aria-expanded", "false");
        active.removeAttribute("aria-describedby");
      }
      active = trigger;
      popover.textContent = trigger.dataset.label + " — " + trigger.dataset.evidence;
      popover.hidden = false;
      popover.setAttribute("aria-hidden", "false");
      trigger.setAttribute("aria-expanded", "true");
      trigger.setAttribute("aria-describedby", popover.id);
      window.requestAnimationFrame(position);
    };

    document.addEventListener("click", (event) => {
      const trigger = event.target.closest && event.target.closest(".lang-evidence-trigger");
      if (trigger) {
        if (active === trigger) hide();
        else show(trigger);
        return;
      }
      if (active) hide();
    });
    document.addEventListener("focusout", (event) => {
      const trigger = event.target.closest && event.target.closest(".lang-evidence-trigger");
      if (!trigger) return;
      window.setTimeout(() => {
        if (active === trigger && document.activeElement !== trigger) hide();
      }, 0);
    });
    document.addEventListener("keydown", (event) => {
      if (event.key !== "Escape" || !active) return;
      const trigger = active;
      hide();
      trigger.focus();
    });
    window.addEventListener("resize", position);
    window.addEventListener("scroll", position, { passive: true });

    return () => {
      if (active && !active.isConnected) hide();
      else position();
    };
  }


  function initCardPreview() {
    const preview = document.createElement("figure");
    preview.className = "card-preview";
    preview.hidden = true;
    preview.setAttribute("aria-hidden", "true");
    preview.innerHTML = '<img alt=""><figcaption></figcaption>';
    document.body.appendChild(preview);

    const previewImage = $("img", preview);
    const caption = $("figcaption", preview);
    // States: closed (active null), hovering (active, not pinned), pinned (active, pinned by a click).
    // Every way out goes through hide(), which resets both.
    let active = null;
    let pinned = false;

    const position = () => {
      if (!active || preview.hidden) return;
      const anchor = active.getBoundingClientRect();
      const box = preview.getBoundingClientRect();
      const gap = 14;
      const margin = 12;
      let left;
      let top;

      if (window.innerWidth <= 720) {
        left = (window.innerWidth - box.width) / 2;
        top = (window.innerHeight - box.height) / 2;
      } else {
        left = anchor.right + gap;
        if (left + box.width > window.innerWidth - margin) left = anchor.left - gap - box.width;
        if (left < margin) left = (window.innerWidth - box.width) / 2;
        top = anchor.top + (anchor.height - box.height) / 2;
      }

      preview.style.left = Math.round(Math.max(margin, Math.min(left, window.innerWidth - box.width - margin))) + "px";
      preview.style.top = Math.round(Math.max(margin, Math.min(top, window.innerHeight - box.height - margin))) + "px";
    };

    const hide = () => {
      if (active) active.setAttribute("aria-expanded", "false");
      active = null;
      pinned = false;
      preview.hidden = true;
      preview.setAttribute("aria-hidden", "true");
    };

    const show = (trigger, keepOpen) => {
      if (active && active !== trigger) active.setAttribute("aria-expanded", "false");
      active = trigger;
      pinned = Boolean(keepOpen);
      const image = $("img", trigger);
      previewImage.src = image.currentSrc || image.src;
      caption.textContent = image.alt;
      trigger.setAttribute("aria-expanded", "true");
      preview.hidden = false;
      preview.setAttribute("aria-hidden", "false");
      window.requestAnimationFrame(position);
    };

    document.addEventListener("pointerover", (event) => {
      const trigger = event.target.closest && event.target.closest(".card-preview-trigger");
      if (!trigger || trigger.contains(event.relatedTarget) || event.pointerType === "touch") return;
      show(trigger, false);
    });
    document.addEventListener("pointerout", (event) => {
      const trigger = event.target.closest && event.target.closest(".card-preview-trigger");
      if (!trigger || trigger.contains(event.relatedTarget) || pinned) return;
      hide();
    });
    document.addEventListener("focusin", (event) => {
      const trigger = event.target.closest && event.target.closest(".card-preview-trigger");
      if (trigger) show(trigger, false);
    });
    document.addEventListener("focusout", (event) => {
      const trigger = event.target.closest && event.target.closest(".card-preview-trigger");
      if (trigger && !pinned) hide();
    });
    document.addEventListener("click", (event) => {
      const trigger = event.target.closest && event.target.closest(".card-preview-trigger");
      if (trigger) {
        if (active === trigger && pinned) hide();
        else show(trigger, true);
      } else if (pinned) hide();
    });
    document.addEventListener("keydown", (event) => { if (event.key === "Escape") hide(); });
    previewImage.addEventListener("load", position);
    window.addEventListener("resize", position);
    window.addEventListener("scroll", position, { passive: true });

    // render() replaces the rows: a preview whose thumbnail is gone gets no pointerout to close it.
    return () => {
      if (active && !active.isConnected) hide();
      else position();
    };
  }


  function initSectionNav() {
    const details = $("#section-nav-disclosure");
    const narrow = window.matchMedia("(max-width: 720px)");
    const sync = () => { details.open = !narrow.matches; };
    sync();
    narrow.addEventListener("change", sync);
    details.addEventListener("click", (event) => {
      if (event.target.closest("a") && narrow.matches) details.open = false;
    });
  }

  /* Per-row disclosure for the narrow breakpoint (#121).
   *
   * Delegated from the tbody rather than bound per row, because render() replaces the whole body on
   * every filter and sort — per-row listeners would be rebound hundreds of times and any open panel
   * would be lost. The rows are re-rendered collapsed, which is intended: after a re-sort the panel
   * would otherwise belong to whichever row happened to land in that position. */
  function initRowDetails() {
    const body = $("#rows");
    const byRowId = new Map(ROWS.map((row) => [row.rowId, row]));

    body.addEventListener("click", (event) => {
      const button = event.target.closest(".rowmore");
      if (!button) return;
      const detailId = button.dataset.detailId;
      let panel = document.getElementById(detailId);

      // Built on first use rather than with every row. Emitting all of them up front added a
      // second <tr> per printing that a reader above the breakpoint never sees — 204 spare rows
      // in the DOM, and enough of them to make the row-counting checks read double.
      if (!panel) {
        const row = byRowId.get(button.dataset.rowId);
        if (!row) return;
        panel = document.createElement("tr");
        panel.className = "rowdetail";
        panel.id = detailId;
        panel.hidden = true;
        const cell = document.createElement("td");
        cell.colSpan = DETAIL_SPAN;
        cell.innerHTML = rowDetailHTML(row);
        panel.appendChild(cell);
        button.closest("tr").after(panel);
      }

      const open = button.getAttribute("aria-expanded") === "true";
      button.setAttribute("aria-expanded", open ? "false" : "true");
      panel.hidden = open;
    });
  }

  /* Raw export of the current view (#125).
   *
   * TSV rather than CSV on purpose: the values here carry commas routinely — evidence lists, artist
   * names, "Stamp / marking" — and every one of those would need quoting and escaping in CSV. Tabs
   * do not occur in the data, so a tab-separated file needs no quoting rules at all and pastes
   * straight into a spreadsheet. Newlines and stray tabs are still collapsed defensively, because a
   * single one would silently break the row structure of the whole file.
   *
   * Exports what the reader is looking at — current filters, current sort order — since that is the
   * view they asked for. Each exported row carries its own language. */
  function initExport() {
    const button = $("#export-tsv");
    const clean = (value) => String(value == null ? "" : value).replace(/[\t\r\n]+/g, " ").trim();

    button.addEventListener("click", () => {
      // visibleRows is what render() last produced — already filtered and in the displayed sort
      // order — so the file and the table cannot disagree about what "the current view" means.
      const rows = visibleRows;
      const header = [
        "Release", "Card", "Set", "No.", "Language", "Expansion", "Rarity",
        "Artist", "Edition", "Finish", "Pattern", "Stamp / marking", "Marking role", "Size",
        "Distribution", "Evidence",
      ];

      const body = rows.map((row) => [
        row.dateDisplay, row.name, row.printedSetCode || row.setCode, row.number || "", row.languageLabel, row.setName || "",
        row.rarity || "", row.artist || "",
        row.edition, row.finishes.map(finishLabel).join("; "),
        row.patterns.map(patternLabel).join("; "), row.markings.join("; "),
        row.markingRoles.join("; "), row.sizes.join("; "),
        row.distributions.join("; "), row.evidence.join("; "),
      ]
        .map(clean).join("\t"));

      // A BOM so a spreadsheet opening this by double-click reads it as UTF-8 rather than as the
      // local 8-bit codepage, which mangles the accented card and artist names.
      const text = "﻿" + [header.join("\t")].concat(body).join("\r\n") + "\r\n";
      const blob = new Blob([text], { type: "text/tab-separated-values;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "snoredex-collection-" + new Date().toISOString().slice(0, 10) + ".tsv";
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      setTimeout(() => URL.revokeObjectURL(url), 2000);
    });
  }


  initSectionNav();
  initRowDetails();
  initExport();
  readURL();
  buildControls();
  refreshClippedCells = initClippedCells();
  refreshLanguageEvidence = initLanguageEvidence();
  refreshCardPreview = initCardPreview();
  syncControls();
  render();
  // Columns hidden past the right edge are otherwise undiscoverable (no scrollbar until hovered).
  const scroller = $("#collection-table-scroll");
  const scrollHint = () => {
    $("#scroll-hint").hidden = scroller.scrollWidth <= scroller.clientWidth + 1 ||
      scroller.scrollLeft + scroller.clientWidth >= scroller.scrollWidth - 1;
  };
  scroller.addEventListener("scroll", scrollHint, { passive: true });
  new ResizeObserver(scrollHint).observe($("#collection-table"));
  new ResizeObserver(scrollHint).observe(scroller);
  scrollHint();
})();

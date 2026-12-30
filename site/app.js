/* Snoredex review view: table filtering and sorting, evidence and correction links.
 *
 * Vanilla JS, no dependencies, and no third-party network calls. The table's rows come from the
 * collection-rows-*.js files the page names (#1749); a page and rows of two deploys never mix.
 * Corrections use the linked GitHub issue form.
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
  const DETAIL_SPAN = document.querySelectorAll("#collection-table thead th").length;

  const $ = (sel, root) => (root || document).querySelector(sel);
  const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));
  // The nearest match around an event's target; the document itself is a target without closest().
  const closestTo = (event, sel) => /** @type {HTMLElement | null | undefined} */ (event.target.closest?.(sel));

  // Each part is registered under the name of its content. A part that is missing or from another deploy
  // leaves the plain list of card pages in place of a table with wrong or missing rows.
  const PAGE = /** @type {typeof self & {SNOREDEX_ROWS?: Record<string, any[]>}} */ (self);
  const PARTS = readJSON("data-meta").rowParts.map((name) => PAGE.SNOREDEX_ROWS?.[name]);
  if (!PARTS.every(Boolean)) {
    showPlainList();
    return;
  }
  const ROWS = PARTS.flat();

  function showPlainList() {
    const box = $("#loading");
    box.setAttribute("role", "alert");
    box.innerHTML = "<p>The collection table could not load, or the site was updated just now. " +
      '<button type="button" class="ghost">Reload the page</button></p>' + $("#static-cards").textContent;
    $("button", box).addEventListener("click", () => location.reload());
    document.body.classList.add("no-table");
  }


  function escapeHTML(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  // A browser that translates the page leaves names as printed on the card (#1797): translate="no" marks card, set
  // and artist names, set codes with numbers, stamp texts and the collectors' terms for rarity, edition, finish and foil
  // pattern, which a translation gets wrong. Everything else stays translatable.
  const nameHTML = (text) => '<span translate="no">' + escapeHTML(text) + "</span>";

  // A translation rewrites some ISO dates and leaves others, so a column would mix two formats.
  const dateHTML = (text) => escapeHTML(text).replace(/\b\d{4}-\d\d(?:-\d\d)?\b/g, nameHTML);

  // Values that say something in words instead of naming it.
  const PLAIN_WORDS = new Set(["—", "none", "unknown", "unresolved", "Error", "no printed rarity symbol"]);
  const termHTML = (value, text = value) => (PLAIN_WORDS.has(value) ? escapeHTML : nameHTML)(text);

  // A line of parts joined by " · " with only the row's own names marked.
  function namesHTML(line, row) {
    const names = new Set([row.name, row.setName, [row.setName, row.number].filter(Boolean).join(" "),
      codeAndNumber(row), row.artist, ...row.markings, row.rarity, row.edition, row.finishes.map(finishLabel).join(" / "),
      ...row.technicalFinishes.map(finishLabel), ...row.patterns.map(patternLabel)].filter((value) => !PLAIN_WORDS.has(value)));
    const isName = (part) => names.has(part) || row.markings.some((text) => part === text + " stamp");
    return line.split(" · ").map((part) => isName(part) ? nameHTML(part) : dateHTML(part)).join(" · ");
  }

  const finishLabel = (value) => LABELS.finishes[value] || value;
  const patternLabel = (value) => LABELS.patterns[value] ||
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
  // Cameo cards: "" shows every card, "no" hides cameo cards, "only" shows only them (owner, #1452).
  const CAMEO = ["", "no", "only"];
  const state = { q: "", yearFrom: "", yearTo: "", cameo: "", cols: DEFAULT_COLUMNS.slice(), view: "list", card: "",
    .../** @type {{language: string[]}} */ (Object.fromEntries(MULTI.map((field) => [field, []]))) };

  const valuesOrNone = (values) => values && values.length ? values : ["—"];

  const ROW_FIELD = {
    dateStatus: (r) => [r.dateStatus],
    setCode: (r) => [r.setGroup],
    setName: (r) => [r.setName],
    edition: (r) => [r.errorClass ? "Error" : r.edition],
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

  function matchesFilters(row, skipField) {
    if (state.card && cardKey(row) !== state.card) return false;
    // AND between fields, OR within a field.
    for (const field of MULTI) {
      const chosen = state[field];
      if (!chosen.length || field === skipField) continue;
      const values = ROW_FIELD[field](row);
      if (!values.some((v) => chosen.includes(v))) return false;
    }
    if (state.cameo && row.cameo !== (state.cameo === "only")) return false;
    const year = parseInt(row.dateSort.slice(0, 4), 10);
    if (state.yearFrom && year < parseInt(state.yearFrom, 10)) return false;
    if (state.yearTo && year > parseInt(state.yearTo, 10)) return false;

    return true;
  }


  function writeURL() {
    const params = new URLSearchParams();
    if (state.q) params.set("q", state.q);
    MULTI.forEach((f) => { if (state[f].length) params.set(f, state[f].join("~")); });
    ["yearFrom", "yearTo", "cameo"].forEach((f) => {
      if (state[f] !== "") params.set(f, state[f]);
    });
    if (sortKey !== "release" || sortDir !== 1) params.set("sort", `${sortKey}:${sortDir > 0 ? "a" : "d"}`);
    if (state.cols.join("~") !== DEFAULT_COLUMNS.join("~")) params.set("cols", state.cols.join("~") || "none");
    if (state.view !== "list") params.set("view", state.view);
    if (state.view === "proxies" && proxyPaper !== "a4") params.set("paper", proxyPaper);
    if (state.card) params.set("card", state.card);
    const query = params.toString();
    const url = window.location.pathname + (query ? "?" + query : "") + window.location.hash;
    window.history.replaceState(null, "", url);
  }

  function readURL() {
    const params = new URLSearchParams(window.location.search);
    const allowed = new Set(["q", "yearFrom", "yearTo", "cameo", "sort", "cols", "view", "card", "paper", ...MULTI]);
    const columnKeys = OPTIONAL_COLUMNS.map(([key]) => key);
    const invalid = [...params].some(([key, value]) => {
      if (!allowed.has(key) || params.getAll(key).length !== 1) return true;
      if (MULTI.includes(key)) return value.split("~").some(v => !distinct(ROW_FIELD[key]).includes(v));
      if (key === "view") return !VIEWS.includes(value);
      if (key === "cameo") return !CAMEO.includes(value) || !value;
      if (key === "paper") return !Object.hasOwn(PAPERS, value);
      if (key === "card") return !ROWS.some((row) => cardKey(row) === value);
      if (key === "cols") return value !== "none" && value.split("~").some((v) => !columnKeys.includes(v));
      if (key === "sort") {
        const parts = value.split(":");
        return parts.length !== 2 || !Object.hasOwn(SORTERS, parts[0]) || !["a", "d"].includes(parts[1]);
      }
      if (key === "yearFrom" || key === "yearTo") {
        const input = $("#f-" + key);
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
    ["yearFrom", "yearTo", "cameo"].forEach(f => { state[f] = params.get(f) || ""; });
    state.view = params.get("view") || "list";
    proxyPaper = params.get("paper") || "a4";
    state.card = params.get("card") || "";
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

  // The facets whose options are names or collectors' terms.
  const NAME_FIELDS = new Set(["setCode", "setName", "artist", "marking", "rarity", "edition", "finish", "pattern"]);
  const optionHTML = (field, value) =>
    NAME_FIELDS.has(field) ? termHTML(value, optionLabel(field, value)) : escapeHTML(optionLabel(field, value));

  function optionLabel(field, value) {
    if (value === "—") return "None recorded";
    if (field === "setCode") return (setGroupNames.get(value) || [value])[0] + " · " + value;
    if (field === "finish") return finishLabel(value);
    if (field === "pattern") return patternLabel(value);
    if (field === "edition" && value === "none") return "No edition mark";
    if (field === "edition" && value === "Error") return "Error and test prints";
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
      optionHTML(field, value) + '</span><span class="facet-count"></span>';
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
      if (!closestTo(event, 'input[type="checkbox"]')) return;
      state[field] = $$('input[type="checkbox"]:checked', fieldset).map((box) => box.value);
      render();
    });
  }

  // A closed menu needs only its selection summary. Update option counts when it opens.
  let facetSearchRows = ROWS;
  function refreshFacet(fieldset) {
    const field = fieldset.id.slice(2);
    const counts = new Map();
    for (const row of facetSearchRows) {
      if (!matchesFilters(row, field)) continue;
      for (const value of ROW_FIELD[field](row)) counts.set(value, (counts.get(value) || 0) + 1);
    }
    $$(".facet-option", fieldset).forEach((option) => {
      const box = option.querySelector("input");
      const count = counts.get(box.value) || 0;
      const label = option.querySelector(".facet-count");
      if (label.textContent !== String(count)) label.textContent = count;
      option.classList.toggle("is-empty", count === 0 && !box.checked);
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

  // An open menu near the window's edge moves sideways until all of it shows.
  function fitMenu(menu) {
    const panel = /** @type {HTMLElement} */ ($(".facets, fieldset", menu));
    panel.style.translate = "none";
    const { left, right } = panel.getBoundingClientRect();
    const margin = 8;
    const shift = Math.max(margin - left, Math.min(0, document.documentElement.clientWidth - margin - right));
    if (getComputedStyle(panel).position === "absolute" && shift) panel.style.translate = Math.round(shift) + "px";
  }

  // One open menu at a time; a click outside closes it.
  function initMenus() {
    const menus = $$(".facet-menu, .columns-menu");
    window.addEventListener("resize", () => menus.filter((menu) => menu.open).forEach(fitMenu));
    menus.forEach((menu) => menu.addEventListener("toggle", () => {
      if (!menu.open) return;
      menus.forEach((other) => { if (other !== menu) other.open = false; });
      // More filters holds several fieldsets; refresh every one it contains.
      $$(".facet", menu).forEach(refreshFacet);
      fitMenu(menu);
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

  function clearFilters() {
    MULTI.forEach((field) => { state[field] = []; });
    ["q", "yearFrom", "yearTo", "cameo", "card"].forEach((field) => { state[field] = ""; });
  }

  // --- Collecting goals (#1791): links whose address holds the filters they stand for (GOALS in scripts/build.py). ---
  const goalFilters = (link) => [...new URL(link.href).searchParams];

  function initGoals() {
    const menu = $("#f-language").closest(".facet-menu");
    const filterPanel = () => menu.closest(".phone-panel");  // only on a phone (site/layout.js)
    const replaceFilters = (filters) => {
      clearFilters();
      filters.forEach(([field, value]) => { state[field] = MULTI.includes(field) ? [value] : value; });
      syncControls();
      render();
    };
    $("#goals").addEventListener("click", (event) => {
      const link = closestTo(event, "a");
      if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;  // a new tab or window
      event.preventDefault();
      if (filterPanel()) filterPanel().open = false;  // it would cover the results
      replaceFilters(goalFilters(link));
    });
    $("#goals").addEventListener("focusin", (event) => {  // a goal reached by keyboard is never cut off
      if (event.target.matches(":focus-visible")) event.target.scrollIntoView({ block: "nearest", inline: "nearest" });
    });
    $("#goal-language").addEventListener("click", (event) => {
      event.stopPropagation();  // a click outside a menu closes it
      replaceFilters([]);
      if (filterPanel()) filterPanel().open = true;
      menu.open = true;
      $("summary", menu).focus();
      // The languages can open below the screen: under the phone's other filters, or in a low window.
      if (filterPanel()) menu.scrollIntoView();
      else $("#f-language").scrollIntoView({ block: "nearest" });
    });
  }

  // A goal is current while the filters are exactly its own; "One language" while one language is all that is set.
  function markGoal() {
    const active = [...MULTI.flatMap((field) => state[field].map((value) => [field, value])),
      ...["q", "yearFrom", "yearTo", "cameo", "card"].filter((field) => state[field]).map((field) => [field, state[field]])];
    const isCurrent = (goal) => goal.id === "goal-language"
      ? active.length === 1 && active[0][0] === "language"
      : String(goalFilters(goal)) === String(active);
    const row = $("#goals");
    $$("a, button", row).forEach((goal) => {
      const current = isCurrent(goal);
      if (current === goal.hasAttribute("aria-current")) return;
      if (!current) { goal.removeAttribute("aria-current"); return; }
      goal.setAttribute("aria-current", "true");
      // On a phone the row scrolls sideways; bring the marked goal into it without moving the page.
      row.scrollLeft = goal.offsetLeft - (row.clientWidth - goal.offsetWidth) / 2;
    });
  }

  function buildControls() {
    setGroupNames = groupNames();
    MULTI.forEach(buildFacet);
    buildColumnMenu();
    initMenus();
    initGoals();

    $("#mobile-sort-key").addEventListener("change", (event) => {
      sortKey = event.target.value;
      sortDir = 1;
      render();
    });
    $("#mobile-sort-direction").addEventListener("click", () => {
      sortDir = -sortDir;
      render();
    });

    // A full render costs ~0.3 s at 950 rows. Rendering once per frame lets keystrokes that
    // arrive while a render runs coalesce into the next one instead of each queuing a render
    // (#1304 phase 7).
    let searchFrame = 0;
    $("#f-q").addEventListener("input", (event) => {
      state.q = event.target.value;
      if (!searchFrame) searchFrame = window.requestAnimationFrame(() => { searchFrame = 0; render(); });
    });
    ["yearFrom", "yearTo", "cameo"].forEach((field) => {
      $("#f-" + field).addEventListener("input", (event) => { state[field] = event.target.value; render(); });
    });
    $("#reset").addEventListener("click", () => {
      clearFilters();
      state.cols = DEFAULT_COLUMNS.slice();
      state.view = "list";
      proxyPaper = "a4";
      proxySelection.clear();
      sortKey = "release"; sortDir = 1;
      syncControls();
      render();
    });

    document.addEventListener("click", (event) => {
      const button = closestTo(event, "button.sort");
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
    ["yearFrom", "yearTo", "cameo"].forEach((f) => { $("#f-" + f).value = state[f]; });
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
    const add = (label, clear, labelHTML = escapeHTML(label)) => {
      const chip = document.createElement("span");
      chip.className = "chip";
      chip.innerHTML = "<span>" + labelHTML + "</span>";
      const button = document.createElement("button");
      button.type = "button";
      button.setAttribute("aria-label", "Remove filter " + label);
      button.textContent = "×";
      button.addEventListener("click", () => { clear(); syncControls(); render(); });
      chip.appendChild(button);
      box.appendChild(chip);
    };
    if (state.q) add('search "' + state.q + '"', () => { state.q = ""; }, 'search "' + nameHTML(state.q) + '"');
    MULTI.forEach((field) => {
      state[field].forEach((value) => {
        const label = document.querySelector("#f-" + field + " legend").textContent;
        add(label + ": " + optionLabel(field, value),
          () => { state[field] = state[field].filter((v) => v !== value); },
          (["setCode", "finish"].includes(field) ? nameHTML : escapeHTML)(label) + ": " + optionHTML(field, value));
      });
    });
    if (state.yearFrom) add("from " + state.yearFrom, () => { state.yearFrom = ""; });
    if (state.yearTo) add("to " + state.yearTo, () => { state.yearTo = ""; });
    if (state.cameo) add("cameo: " + state.cameo, () => { state.cameo = ""; });
    const card = state.card && ROWS.find((row) => cardKey(row) === state.card);
    if (card) add("card: " + groupTitle(card), () => { state.card = ""; }, "card: " + namesHTML(groupTitle(card), card));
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

  const nameCell = (value, classes) => clippedCell(value, classes, nameHTML(value || "—"));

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
      ["Card", '<a href="' + escapeHTML(cardDetailURL(row.rowId)) + '">Card detail page</a>'],
      ["Release", dateHTML(row.dateDisplay) + (row.dateSource && row.dateSource.url
        ? ' · <a class="release-source" href="' + escapeHTML(row.dateSource.url) +
          '" target="_blank" rel="noopener">' +
          escapeHTML(row.dateSource.page || row.dateSource.provider || "Reviewed source") + "</a>" : "")],
      ["Expansion", nameHTML(row.setName || "—")],
      ["Expansion code", row.printedSetCode ? nameHTML(row.printedSetCode) + " (printed)"
        : nameHTML(row.setCode) + " (catalogue code; no printed code recorded)"],
      ["Base set code", nameHTML(row.baseSetCode || "—")],
      ["Cardmarket code", nameHTML((row.cardmarketSetCodes || []).join(", ") || "—")],
      ["Related sets", (row.relatedSets || []).map(([relation, set]) => escapeHTML(relation) + " " + nameHTML(set)).join("<br>") || "—"],
      ["Language", escapeHTML(row.languageLabel)],
      ["Rarity", termHTML(row.rarity || "—")],
      ["Artist", nameHTML(row.artist || "—")],
      ["Edition", termHTML(row.edition, row.edition === "none" ? "No edition mark" : row.edition)],
      ["Pattern", termHTML(row.patterns.join(", ") || "—")],
      ["Stamp / marking", nameHTML(row.markings.join(", ") || "—")],
      ["Marking role", escapeHTML(words(row.markingRoles) || "—")],
      ["Size", escapeHTML(words(row.sizes) || "—")],
      ["Distribution", escapeHTML(words(row.distributions) || "—")],
      ["Evidence", escapeHTML(words(row.evidence) || "—")],
      ["Correction", '<a class="correction-link" href="' + escapeHTML(row.correctionUrl) +
        '" target="_blank" rel="noopener">Report a correction</a> · <a href="' + escapeHTML(cardDetailURL(row.rowId)) +
        '#card-correction">Report without a GitHub account</a>'],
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
    const finishPills = row.finishDisplay.map((f) => pill(f.label, f.status).replace("<span ", '<span translate="no" ')).join("");
    const departures = evidenceDepartures(row);
    const image = row.image
      ? '<button type="button" class="card-preview-trigger" aria-expanded="false" ' +
        'data-preview-src="' + escapeHTML(row.imageRenditions?.at(-1)?.[0] || row.image) + '" ' +
        'aria-label="Enlarge card image: ' + escapeHTML(row.name) + '" title="Enlarge card image">' +
        thumbHTML(row) +
        "</button>"
      : "";
    const patternBadges = row.patterns.map((pattern) =>
      '<span class="treatment" translate="no">' + escapeHTML(patternLabel(pattern)) + "</span>").join("");
    const release = dateHTML(row.dateDisplay);
    return (
      "<tr>" +
      // Identity block, in the order and with the classes templates/index.html declares for the header —
      // app.css pins exactly these five columns, so the two must not drift apart (#124).
      '<td class="img">' + image + "</td>" +
      '<td class="col-release">' + release + "</td>" +
      '<td class="col-card"><a class="card-link" translate="no" href="' + escapeHTML(cardDetailURL(row.rowId)) + '">' +
        escapeHTML(row.name) + "</a></td>" +
      '<td class="col-set" translate="no">' + escapeHTML(shownCode) + "</td>" +
      '<td class="col-number" translate="no">' + escapeHTML(row.number || "—") + "</td>" +
      languageCell +
      nameCell(row.setName, "col-expansion") +
      clippedCell(row.rarity || "—", "col-rarity", termHTML(row.rarity || "—")) +
      nameCell(row.artist, "col-artist") +
      '<td class="col-edition"' + (row.edition === "none" ? ' title="No edition mark">—' : ">" +
        termHTML(row.edition)) + "</td>" +
      '<td class="col-finish">' + (finishPills || '<span class="pill pending">no evidence</span>') + "</td>" +
      clippedCell(row.patterns.join(", ") || "—", "col-pattern", patternBadges || "—") +
      nameCell(row.markings.join(", "), "col-marking") +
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

  let renderedList = null;
  // Rows the first render still owes the table. Building them all in one task kept a phone from answering
  // for over a second (#1757), so the start adds them in steps. Everything that needs the whole table
  // (a new render, printing, a jump past the table, the browser's find) calls finishList() first.
  let pendingRows = [];
  const FIRST_ROWS = 30;
  const STEP_ROWS = 30;

  function appendRows(count) {
    $("#rows").insertAdjacentHTML("beforeend", pendingRows.splice(0, count).join(""));
    if (!pendingRows.length) $("#collection-table").removeAttribute("aria-busy");
  }

  function finishList() {
    if (!pendingRows.length) return;
    appendRows(pendingRows.length);
    refreshClippedCells();
  }

  function stepList() {
    if (!pendingRows.length) return;
    const shown = $("#rows").childElementCount;
    appendRows(STEP_ROWS);
    refreshClippedCells(shown);
    setTimeout(stepList);
  }

  function startList(parts) {
    pendingRows = parts;
    $("#collection-table").setAttribute("aria-busy", "true");
    appendRows(FIRST_ROWS);
    setTimeout(stepList);
    window.addEventListener("beforeprint", finishList);
    document.addEventListener("keydown", (event) => {
      if (event.key === "End" || ((event.ctrlKey || event.metaKey) && ["f", "g", "p"].includes(event.key.toLowerCase()))) finishList();
    }, { capture: true });
    document.addEventListener("click", (event) => {
      if (closestTo(event, 'a[href^="#"]')) finishList();
    }, { capture: true });
  }

  function dropPending() {
    pendingRows = [];
    $("#collection-table").removeAttribute("aria-busy");
  }

  function clearList() {
    dropPending();
    $("#rows").replaceChildren();
    renderedList = null;
  }

  function renderList() {
    const body = $("#rows");
    const chronological = sortKey === "release";
    if (renderedList?.chronological === chronological && renderedList.rows.length === visibleRows.length
        && visibleRows.every((row, i) => row === renderedList.rows[i])) {  // keeps focus and disclosures
      finishList();
      return;
    }
    dropPending();
    renderedList = {rows: visibleRows, chronological};
    if (!visibleRows.length) {
      body.innerHTML = '<tr><td class="empty" colspan="' + DETAIL_SPAN +
        '">No rows match these filters. Use <strong>Reset all</strong> to start over.</td></tr>';
    } else {
      // Year separators are only meaningful in chronological order. Under any other sort they
      // would attach a heading to cards that are not from that year, so they are omitted and
      // restored automatically when the release sort returns.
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
      if (starting) startList(parts);
      else body.innerHTML = parts.join("");
    }
  }

  // The first render may build the list in steps. A start that lands further down (a link into the page, a
  // reload or a step back in the history) needs the full height at once.
  let starting = ["", "#collection"].includes(location.hash) &&
    /** @type {PerformanceNavigationTiming[]} */ (performance.getEntriesByType("navigation"))[0]?.type === "navigate";

  function render() {
    writeURL();
    const terms = state.q.toLowerCase().split(/\s+/).filter(Boolean);
    const searchRows = terms.length ? ROWS.filter((row) => terms.every((term) => row.search.includes(term))) : ROWS;
    visibleRows = sortRows(searchRows.filter((row) => matchesFilters(row)));

    syncSortControls();

    $$("thead th[data-key]").forEach((th) => {
      th.setAttribute("aria-sort",
        th.dataset.key === sortKey ? (sortDir > 0 ? "ascending" : "descending") : "none");
    });

    if (state.view === "list") renderList();
    else clearList();

    $("#count").textContent = "Showing " + visibleRows.length + " of " + ROWS.length + " rows";
    renderChips();
    markGoal();
    facetSearchRows = searchRows;
    $$(".facet-menu[open] .facet").forEach(refreshFacet);
    refreshMenuSummaries();
    $$(":is(.facet-menu, .columns-menu)[open]").forEach(fitMenu);  // a longer label can move its button to the next line
    applyColumns();
    renderView();
    starting = false;
    window.requestAnimationFrame(() => {
      refreshClippedCells();
      refreshLanguageEvidence();
      refreshCardPreview();
    });
  }



  // --- Collection views (UI audit phase 5, #1304): the one filtered, sorted row set as a list, a
  // grid grouped by card, a binder or a card × language matrix. ---
  const VIEWS = ["list", "grid", "binder", "matrix", "proxies"];
  const PAPERS = {
    a4: { css: "A4", width: 210, height: 297, gapY: 3 },
    letter: { css: "letter", width: 215.9, height: 279.4, gapY: 1.35 },
  };
  const PROXY_SIZES = {
    standard: { width: 63, height: 88, columns: 3, rows: 3, gapX: 3, label: "standard" },
    // Jumbo families measured on the owner's German cards (#1369, 2026-12-10). Other languages of the
    // same product share the size until a copy of their own is measured.
    "jumbo-sm05": { width: 144, height: 201, columns: 1, rows: 1, gapX: 0, label: "jumbo SM05", measured: "German card" },
    "jumbo-pre076": { width: 134, height: 188, columns: 1, rows: 1, gapX: 0, label: "jumbo PRE 076", measured: "German card" },
    // The Fan Club special postcards, scaled from a collector's scans beside a standard card (#1508, 2026-12-16).
    "jumbo-postcard": { width: 97, height: 147, columns: 1, rows: 1, gapX: 0, label: "Fan Club postcard", measured: "collector's scan" },
    // Jumbo families still unmeasured in #1369 print at the PRE 076 size until measured (owner, 2026-12-23).
    jumbo: { width: 134, height: 188, columns: 1, rows: 1, gapX: 0, label: "jumbo", provisional: true },
  };
  const JUMBO_FAMILIES = { "SM|05": "jumbo-sm05", "PRE|076": "jumbo-pre076", "UNP|": "jumbo-postcard" };
  const proxySelection = new Set();
  let proxyPaper = "a4";
  let proxyRows = [];
  let proxyBusy = false;
  // An error or test print is its own collecting category beside 1st Edition and Unlimited, whatever
  // edition mark it carries (owner, 2026-12-02).
  const CATEGORY_RANK = { "1st Edition": 0, Unlimited: 1, Error: 2 };
  const category = (row) => row.errorClass ? "Error" : (row.edition === "none" ? "" : row.edition);
  const categoryRank = (row) => CATEGORY_RANK[category(row)] ?? 3;
  // One card in one category: the identity of a grid group, a matrix row and a matrix drill-down.
  const cardKey = (row) => [row.setGroup, row.number, row.name, category(row)].join("|");
  // The owner's language order first, then the category, then the catalogue order.
  const byLanguage = (a, b) => a.languageOrder - b.languageOrder || categoryRank(a) - categoryRank(b) || a.order - b.order;
  const binder = { rows: 3, cols: 3, fill: "page", spread: 0 };

  // One group per card and category; a card's categories stay together where the card first appears.
  function cardGroups(rows) {
    const groups = new Map();
    rows.forEach((row) => {
      const key = cardKey(row);
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(row);
    });
    const first = new Map();
    const card = (key) => key.split("|").slice(0, 3).join("|");
    [...groups.keys()].forEach((key, index) => { if (!first.has(card(key))) first.set(card(key), index); });
    return [...groups.entries()]
      .sort(([a, x], [b, y]) => first.get(card(a)) - first.get(card(b)) || categoryRank(x[0]) - categoryRank(y[0]))
      .map(([, members]) => members.slice().sort(byLanguage));
  }

  const BADGES = { owner: ["owner", "Owner photo"], reference: ["reference", "Reference image"] };
  const codeAndNumber = (row) => [row.printedSetCode || row.setCode, row.number].filter(Boolean).join(" ");

  // A representative render carries on its face what it does not show (owner, #1368).
  // An owner photo or exact image of the printing needs none, whatever the gallery record says.
  const stampHTML = (row) => row.imageStamp && row.imageKind === "reference" ? '<span class="image-stamp">' + namesHTML(row.imageStamp, row) + "</span>" : "";

  function responsiveImageHTML(row, alt, sizes) {
    // Keep the existing medium rendition as the ceiling for inline images.
    const srcset = row.imageRenditions?.slice(0, 2).map(([path, width]) => path + " " + width + "w").join(", ");
    const responsive = srcset ? ' srcset="' + escapeHTML(srcset) + '" sizes="' + sizes + '"' : "";
    return '<img loading="lazy" src="' + escapeHTML(row.image) + '"' + responsive + ' alt="' + escapeHTML(alt) + '">';
  }

  // The size attributes keep the row's height while the picture loads.
  function thumbHTML(row) {
    const [path, width, height] = row.thumb;
    const larger = row.imageRenditions.slice(0, 2).map(([file, size]) => file + " " + size + "w");
    return '<img loading="lazy" src="' + escapeHTML(path) + '" srcset="' + escapeHTML([path + " " + width + "w", ...larger].join(", ")) +
      '" sizes="(max-width: 480px) 58px, (max-width: 720px) 34px, 40px" width="' + width + '" height="' + height +
      '" alt="' + escapeHTML(row.name) + '">';
  }

  function pictureHTML(row) {
    if (row.image) return responsiveImageHTML(row, "", "auto, 100vw") + stampHTML(row);
    return '<span class="view-placeholder"><strong translate="no">' + escapeHTML(codeAndNumber(row)) + "</strong><span>" +
      escapeHTML(row.languageLabel) + "</span><span>No image yet</span></span>";
  }

  // What tells printings of one card and language apart: finish, foil pattern and markings. Two
  // printings can share a reference image and finish family (sv2a 143 Master Ball / Poké Ball).
  const printingWords = (row) => [row.finishes.map(finishLabel).join(" / ") || "Finish pending",
    ...row.patterns.map(patternLabel), ...row.markings];

  function tileHTML(row) {
    const badge = BADGES[row.imageKind];
    const kind = row.errorClass ? displayValue(row.errorClass) : "";
    const label = [row.name, row.setName, row.number, row.languageLabel, category(row), kind,
      ...printingWords(row)].filter(Boolean).join(", ");
    return '<a class="view-tile" href="' + escapeHTML(cardDetailURL(row.rowId)) + '" aria-label="' +
      escapeHTML(label) + '"><span class="view-picture">' + pictureHTML(row) +
      (badge ? '<span class="view-badge ' + badge[0] + '">' + badge[1] + "</span>" : "") +
      '</span><span class="view-caption"><b>' + escapeHTML([row.langCodes[0] || row.languageLabel, kind]
        .filter(Boolean).join(" · ")) + "</b>" + namesHTML([row.errorClass ? row.edition : "",
        ...printingWords(row)].filter((v) => v && v !== "none").join(" · "), row) +
      "</span></a>";
  }

  function groupTitle(row) {
    return [row.name, [row.setName, row.number].filter(Boolean).join(" "), category(row)].filter(Boolean).join(" · ");
  }

  function groupRelease(members) {
    const dates = new Set(members.map((row) => row.dateDisplay));
    return dates.size === 1 ? members[0].dateDisplay : "Dates vary";
  }

  function gridHTML(rows) {
    return cardGroups(rows).map((members) => {
      const row = members[0];
      const meta = [codeAndNumber(row), row.artist, groupRelease(members),
        members.length + (members.length === 1 ? " printing" : " printings")].filter(Boolean).join(" · ");
      return '<section class="view-group"><div class="view-group-head"><h3>' + namesHTML(groupTitle(row), row) +
        "</h3><span>" + namesHTML(meta, row) + '</span></div><div class="view-tiles">' +
        members.map(tileHTML).join("") + "</div></section>";
    }).join("");
  }

  // "Page by page" fills the left page, then the right; "Across both pages" fills each row over both.
  function binderPages(rows) {
    const per = binder.rows * binder.cols;
    const chunk = rows.slice(binder.spread * per * 2, (binder.spread + 1) * per * 2);
    const side = (n) => binder.fill === "page" ? chunk.slice(n * per, (n + 1) * per)
      : Array.from({ length: binder.rows }, (_, r) => {
        const start = r * binder.cols * 2 + n * binder.cols;
        const cells = chunk.slice(start, start + binder.cols);
        return cells.concat(Array(binder.cols - cells.length).fill(null));
      }).flat();
    return [side(0), side(1)].map((cells) => Array.from({ length: per }, (_, i) => cells[i] || null));
  }

  // A binder fills in the grid's order: card by card, each card's printings in the owner's language order.
  function binderHTML(ordered) {
    const rows = cardGroups(ordered).flat();
    const spreads = Math.max(1, Math.ceil(rows.length / (binder.rows * binder.cols * 2)));
    binder.spread = Math.min(binder.spread, spreads - 1);
    const page = (cells, n) => '<div class="binder-page" style="grid-template-columns:repeat(' + binder.cols +
      ',minmax(0,1fr))" aria-label="Page ' + n + '">' + cells.map((row) => row
        ? '<a class="binder-slot" href="' + escapeHTML(cardDetailURL(row.rowId)) + '" title="' +
          escapeHTML([groupTitle(row), row.languageLabel, ...printingWords(row)].join(" · ")) + '">' + pictureHTML(row) + "</a>"
        : '<span class="binder-slot empty"></span>').join("") + "</div>";
    const [left, right] = binderPages(rows);
    return '<div class="binder-spread" data-spreads="' + spreads + '">' + page(left, binder.spread * 2 + 1) +
      page(right, binder.spread * 2 + 2) + "</div>";
  }

  // The binder's controls are drawn once and kept, so typing rows then columns never loses focus;
  // only the pages and the position redraw.
  function binderBarHTML() {
    const preset = (n) => '<button type="button" data-preset="' + n + '">' + n + "×" + n + "</button>";
    return '<div class="binder-bar"><span class="binder-presets">' + [3, 4, 5].map(preset).join("") + "</span>" +
      '<label>Rows <input id="binder-rows" type="number" min="1" max="8" value="' + binder.rows + '"></label>' +
      '<label>Columns <input id="binder-cols" type="number" min="1" max="8" value="' + binder.cols + '"></label>' +
      '<label>Fill order <select id="binder-fill"><option value="page"' + (binder.fill === "page" ? " selected" : "") +
      '>Page by page</option><option value="row"' + (binder.fill === "row" ? " selected" : "") +
      ">Across both pages</option></select></label>" +
      '<button type="button" data-spread="-1">Previous</button><output id="binder-where" aria-live="polite"></output>' +
      '<button type="button" data-spread="1">Next</button></div><div class="binder-pages"></div>';
  }

  function renderBinder(box) {
    if (!box.querySelector(".binder-bar")) box.innerHTML = binderBarHTML();
    $(".binder-pages", box).innerHTML = binderHTML(visibleRows);
    $$("[data-preset]", box).forEach((button) => button.setAttribute("aria-pressed",
      String(binder.rows === Number(button.dataset.preset) && binder.cols === binder.rows)));
    $("#binder-rows").value = binder.rows;
    $("#binder-cols").value = binder.cols;
    $("#binder-fill").value = binder.fill;
    $("#binder-where").textContent = "Spread " + (binder.spread + 1) + " of " + $(".binder-spread", box).dataset.spreads;
  }

  function matrixHTML(rows) {
    const languages = [...new Map(rows.slice().sort(byLanguage).map((row) => [row.languageLabel, row])).values()];
    const head = '<tr><th scope="col">Card</th>' + languages.map((row) => '<th scope="col" title="' +
      escapeHTML(row.languageLabel) + '" aria-label="' + escapeHTML(row.languageLabel) + '">' +
      escapeHTML(row.langCodes[0] || row.languageLabel) + "</th>").join("") + "</tr>";
    const body = cardGroups(rows).map((members) => {
      const row = members[0];
      return '<tr><th scope="row"><span class="matrix-card-title">' + namesHTML(groupTitle(row), row) + "</span><small>" + dateHTML(groupRelease(members)) +
        "</small></th>" + languages.map((language) => {
          const hits = members.filter((member) => member.languageLabel === language.languageLabel);
          return hits.length ? '<td><button type="button" class="matrix-hit" data-row="' + escapeHTML(row.rowId) +
            '" data-language="' + escapeHTML(language.languageLabel) + '" aria-label="' + escapeHTML(groupTitle(row) +
            ", " + language.languageLabel + ": " + hits.length) + '">' + hits.length + "</button></td>"
            : '<td class="matrix-gap" title="No evidence yet">·</td>';
        }).join("") + "</tr>";
    }).join("");
    return '<div class="matrix-wrap" tabindex="0" role="region" aria-label="Language matrix"><table class="matrix"><thead>' + head + "</thead><tbody>" + body +
      '</tbody></table></div><p class="matrix-legend">One row per card and category (<span translate="no">1st Edition</span>, <span translate="no">Unlimited</span>, Error). ' +
      "A number counts documented printings; select it to list them. · means no evidence yet, never that a " +
      "printing does not exist.</p>";
  }

  function renderView() {
    const list = state.view === "list";
    $("#print-filtered").hidden = state.view === "proxies";
    $("#collection-table-frame").hidden = !list;
    $("#collection-table-legend").hidden = !list;
    // Grid, binder and matrix have no column headers to sort by; the standalone sort control stands in.
    $("#collection-mobile-sort").classList.toggle("is-shown", !list);
    $$(".view-switch button").forEach((button) => button.setAttribute("aria-pressed", String(button.dataset.view === state.view)));
    const box = $("#collection-view");
    box.hidden = list;
    if (box.dataset.view !== state.view) box.innerHTML = "";
    box.dataset.view = state.view;
    if (list) return;
    if (state.view === "proxies") {
      renderProxies(box);
    } else if (!visibleRows.length) {
      box.innerHTML = '<p class="empty">No rows match these filters. Use <strong>Reset all</strong> to start over.</p>';
    } else if (state.view === "binder") {
      if (box.querySelector(":scope > p.empty")) box.innerHTML = "";
      renderBinder(box);
    } else {
      box.innerHTML = (state.view === "grid" ? gridHTML : matrixHTML)(visibleRows);
    }
  }

  const selectedProxies = () => proxyRows.filter((row) => proxySelection.has(row.rowId));
  const proxyCapacity = (size) => size.columns * size.rows;
  const proxyFormat = (row) => row.sizes[0] === "jumbo"
    ? JUMBO_FAMILIES[`${row.setCode}|${row.number}`] ?? "jumbo" : row.sizes[0];
  const proxySize = (row) => Object.hasOwn(PROXY_SIZES, proxyFormat(row)) ? PROXY_SIZES[proxyFormat(row)] : undefined;
  const proxyDimensions = ({ width, height }) => `${width} × ${height} mm`;

  function proxySelectionStatus(box) {
    const selected = selectedProxies();
    const pending = selected.filter((row) => !proxySize(row)).length;
    const series = Object.entries(PROXY_SIZES).map(([format, size]) => {
      const count = selected.filter((row) => proxyFormat(row) === format).length;
      return count ? `${Math.ceil(count / proxyCapacity(size))} ${size.label} sheets` : "";
    });
    const missing = selected.filter((row) => !row.proxyImage).length;
    const low = selected.filter((row) => row.proxyImage?.source === "preview").length;
    const renders = selected.filter((row) => row.proxyImage?.source === "render").length;
    $(".proxy-summary", box).textContent = [
      `${selected.length} selected`, ...series, `${missing} without own image`, `${low} low resolution`,
      `${renders} official renders`,
      pending ? `${pending} selected cards have no configured print size. Deselect or filter them out to print.` : "",
    ].filter(Boolean).join(" · ");
    $("#proxy-print", box).disabled = !selected.length || pending > 0 || proxyBusy;
    $("#proxy-select-all", box).disabled = !proxyRows.length || selected.length === proxyRows.length;
    $("#proxy-clear", box).disabled = !proxySelection.size;
  }

  function proxyChoiceHTML(row) {
    const source = row.proxyImage?.source;
    const picture = source === "preview" ? "Own preview · low resolution"
      : source === "render" ? ["Official render", row.proxyImage.stamp && `stamped: ${namesHTML(row.proxyImage.stamp, row)}`].filter(Boolean).join(" · ")
      : row.proxyImage ? "Own gallery image" : "No own image";
    const title = [codeAndNumber(row), row.name, row.languageLabel, category(row), ...printingWords(row)]
      .filter(Boolean).join(" · ");
    const size = proxySize(row);
    const format = size?.provisional ? `Jumbo · provisional ${proxyDimensions(size)}`
      : size?.measured ? `Jumbo · ${proxyDimensions(size)}, measured on a ${size.measured}`
      : size ? "" : "Print size unavailable";
    const detail = [picture, escapeHTML(format)].filter(Boolean).join(" · ");
    return `<label class="proxy-choice"><input type="checkbox" value="${escapeHTML(row.rowId)}"
      ${proxySelection.has(row.rowId) ? "checked" : ""}><span>${namesHTML(title, row)}
      <small>${detail}</small></span></label>`;
  }

  function renderProxies(box) {
    if (!$(".proxy-tools", box)) {
      box.innerHTML = `<div class="proxy-tools">
        <label for="proxy-paper">Paper</label>
        <select id="proxy-paper"><option value="a4">DIN A4</option><option value="letter">US Letter</option></select>
        <button type="button" class="ghost" id="proxy-select-all">Select all shown</button>
        <button type="button" class="ghost" id="proxy-clear">Clear selection</button>
        <button type="button" class="ghost" id="proxy-print">Print proxies</button>
        <p>Use Print proxies, match the paper in the print dialog, choose Actual size or 100%, and check the 50 mm line.</p>
        <p class="proxy-summary" role="status"></p><p class="proxy-message" role="status"></p>
        </div><div class="proxy-choices" role="group" aria-label="Printings to print"></div>`;
    }
    proxyRows = cardGroups(visibleRows).flat();
    $("#proxy-paper", box).value = proxyPaper;
    $(".proxy-choices", box).innerHTML = proxyRows.length ? proxyRows.map(proxyChoiceHTML).join("")
      : '<p class="empty">No rows match these filters.</p>';
    proxySelectionStatus(box);
  }

  function proxyInfoHTML(row) {
    const finish = row.technicalFinishes.length ? row.technicalFinishes.map(finishLabel).join(" / ") : printingWords(row)[0];
    const edition = category(row);
    const meta = [row.languageLabel, edition === "unknown" ? "" : edition, row.rarity || "Rarity unknown",
      finish, ...row.patterns.map(patternLabel)].filter(Boolean);
    return `<div class="proxy-info"><svg class="proxy-info-paper" aria-hidden="true"><rect width="100%" height="100%"/></svg>
      <div class="proxy-mark"><svg viewBox="0 0 42 13" role="img" aria-label="PROXY">
      <rect width="42" height="13"/><text x="21" y="9.5" text-anchor="middle">PROXY</text></svg>
      ${row.proxyImage?.source === "preview" ? "<strong>LOW RES</strong>" : ""}
      <strong translate="no">${escapeHTML(codeAndNumber(row))}</strong></div>
      <div>${namesHTML(meta.join(" · "), row)}</div>
      <small>${proxyStamp(row) ? `<b>${namesHTML(proxyStamp(row), row)}</b> ` : ""}${namesHTML(row.markings.join(" · "), row)}</small></div>`;
  }

  // A render's stamp, unless a marking already names it ("Prismatic Evolutions stamp" beside the
  // "Prismatic Evolutions" set logo).
  function proxyStamp(row) {
    const stamp = row.proxyImage?.stamp || "";
    return row.markings.some((text) => text && stamp.toLowerCase().includes(text.toLowerCase())) ? "" : stamp;
  }

  function proxyCardHTML(row, x, y) {
    const placeholder = `<div class="proxy-placeholder"${row.proxyImage ? " data-load-error hidden" : ""}>
      <strong>${row.proxyImage ? "IMAGE COULD NOT LOAD" : "NO OWN IMAGE"}</strong>
      <span translate="no">${escapeHTML(row.name)}</span><span translate="no">${escapeHTML(row.setName)}</span></div>`;
    const image = row.proxyImage ? `<img loading="lazy" src="${escapeHTML(row.proxyImage.path)}" alt="">` : "";
    return `<article class="proxy-card" data-printing="${escapeHTML(row.rowId)}"
      style="left:${x}mm;top:${y}mm">${image}${placeholder}${proxyInfoHTML(row)}</article>`;
  }

  function proxyMarks(paper, size, left, top) {
    const { width, height, columns, rows, gapX } = size;
    const right = paper.width - left;
    const bottom = paper.height - top;
    const line = (x1, y1, x2, y2) => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/>`;
    const edges = (count, start, size, gap) => Array.from({ length: count }, (_, n) =>
      [start + n * (size + gap), start + n * (size + gap) + size]).flat();
    const cuts = edges(columns, left, width, gapX).map(x =>
      line(x, Math.max(1, top - 6), x, top - 1) + line(x, bottom + 1, x, Math.min(paper.height - 1, bottom + 6)));
    edges(rows, top, height, paper.gapY).forEach(y => cuts.push(
      line(Math.max(1, left - 6), y, left - 1, y) + line(right + 1, y, Math.min(paper.width - 1, right + 6), y)));
    const calibration = line(0, 0, 50, 0) + Array.from({ length: 6 }, (_, n) => line(n * 10, 0, n * 10, 1.5)).join("");
    const placement = top >= 10 ? `translate(${(paper.width - 50) / 2} ${bottom + 7})`
      : `translate(${paper.width - 4.5} ${(paper.height - 50) / 2}) rotate(90)`;
    const note = size.provisional || size.measured ? `<text class="proxy-size-note" x="${paper.width / 2}" y="${bottom + 17}"
      text-anchor="middle">Jumbo · ${proxyDimensions(size)} (${size.provisional ? "provisional" : "measured"})</text>` : "";
    return `<svg class="proxy-marks" aria-hidden="true" viewBox="0 0 ${paper.width} ${paper.height}">
      ${cuts.join("")}<g transform="${placement}">${calibration}
      <text x="25" y="4.5" text-anchor="middle">50 mm at 100%</text></g>${note}</svg>`;
  }

  function proxySheets(selected, paper, format, size) {
    const { width, height, columns, rows, gapX } = size;
    const left = (paper.width - columns * width - (columns - 1) * gapX) / 2;
    const top = (paper.height - rows * height - (rows - 1) * paper.gapY) / 2;
    const marks = proxyMarks(paper, size, left, top);
    const capacity = proxyCapacity(size);
    return Array.from({ length: Math.ceil(selected.length / capacity) }, (_, page) => {
      const cards = selected.slice(page * capacity, (page + 1) * capacity).map((row, i) =>
        proxyCardHTML(row, left + i % columns * (width + gapX), top + Math.floor(i / columns) * (height + paper.gapY)));
      return `<div class="proxy-sheet" data-format="${format}" style="--proxy-width:${width}mm;--proxy-height:${height}mm">
        ${marks}${cards.join("")}</div>`;
    }).join("");
  }

  async function prepareProxyImages(output, message) {
    const images = $$("img", output);
    // Load in groups so a full-catalogue job does not request every full-size image together.
    for (let start = 0; start < images.length; start += 18) {
      await Promise.all(images.slice(start, start + 18).map(async (image) => {
        let timeout;
        image.loading = "eager";
        const loaded = await Promise.race([
          image.decode().then(() => true, () => false),
          new Promise((resolve) => { timeout = setTimeout(() => resolve(false), 12000); }),
        ]);
        clearTimeout(timeout);
        if (!loaded) {
          image.nextElementSibling.hidden = false;
          image.remove();
        }
      }));
      message.textContent = `Preparing print images: ${Math.min(start + 18, images.length)} of ${images.length}.`;
    }
  }

  async function printProxies(box) {
    const selected = selectedProxies();
    if (proxyBusy || !selected.length || selected.some((row) => !proxySize(row))) return;
    proxyBusy = true;
    proxySelectionStatus(box);
    const paper = PAPERS[proxyPaper];
    const output = $("#proxy-print-output");
    const message = $(".proxy-message", box);
    message.textContent = "Preparing print images…";
    output.innerHTML = Object.entries(PROXY_SIZES).map(([format, size]) =>
      proxySheets(selected.filter((row) => proxyFormat(row) === format), paper, format, size)).join("");
    const title = document.title;
    const finish = () => {
      document.title = title;
      output.replaceChildren();
      $("#proxy-page").textContent = "";
      document.body.classList.remove("proxy-printing");
      proxyBusy = false;
      if (state.view === "proxies") proxySelectionStatus(box);
    };
    try {
      await prepareProxyImages(output, message);
      if (state.view !== "proxies" || !message.isConnected) {
        finish();
        return;
      }
      const current = selectedProxies();
      if (paper !== PAPERS[proxyPaper] || selected.length !== current.length || selected.some((row, i) => row !== current[i])) {
        message.textContent = "The print selection or paper changed. Select Print proxies again.";
        finish();
        return;
      }
      $("#proxy-page").textContent = `@page { size: ${paper.css} portrait; margin: 0 }
        #proxy-print-output { --proxy-sheet-width: ${paper.width}mm; --proxy-sheet-height: ${paper.height}mm }`;
      document.body.classList.add("proxy-printing");
      const failures = output.querySelector(".proxy-placeholder[data-load-error]:not([hidden])");
      message.textContent = failures ? "Some images could not load and will print as marked placeholders." : "";
      window.addEventListener("afterprint", finish, { once: true });
      // "Save as PDF" in Chromium browsers and macOS proposes the document title as the file name.
      document.title = `Snoredex proxies ${paper.css} ${new Date().toLocaleDateString("sv-SE")}`;
      window.print();
    } catch {
      window.removeEventListener("afterprint", finish);
      message.textContent = "The print job could not be prepared.";
      finish();
    }
  }

  function initProxyControls(box) {
    box.addEventListener("click", (event) => {
      const id = event.target.id;
      if (id === "proxy-print") printProxies(box);
      if (id === "proxy-select-all" || id === "proxy-clear") {
        if (id === "proxy-clear") proxySelection.clear();
        else proxyRows.forEach((row) => proxySelection.add(row.rowId));
        $$(".proxy-choice input", box).forEach((input) => { input.checked = proxySelection.has(input.value); });
        proxySelectionStatus(box);
      }
    });
    box.addEventListener("change", (event) => {
      const input = event.target;
      if (input.id === "proxy-paper") {
        proxyPaper = input.value;
        writeURL();
      } else if (input.matches(".proxy-choice input")) {
        if (input.checked) proxySelection.add(input.value);
        else proxySelection.delete(input.value);
        proxySelectionStatus(box);
      }
    });
    document.addEventListener("keydown", (event) => {
      if (state.view !== "proxies" || !(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== "p") return;
      event.preventDefault();
      printProxies(box);
    });
  }

  // A matrix number lists exactly the printings it counted: every active filter stays, narrowed to the
  // cell's card and category and its language.
  function showMatrixCell(button) {
    const row = ROWS.find((entry) => entry.rowId === button.dataset.row);
    state.language = [button.dataset.language];
    state.card = cardKey(row);
    state.view = "list";
    syncControls();
  }

  function initViews() {
    $(".view-switch").addEventListener("click", (event) => {
      const button = closestTo(event, "button[data-view]");
      if (!button) return;
      state.view = button.dataset.view;
      render();
    });
    const box = $("#collection-view");
    initProxyControls(box);
    box.addEventListener("click", (event) => {
      const target = closestTo(event, "button[data-preset], button[data-spread], button.matrix-hit");
      if (!target) return;
      if (target.dataset.preset) Object.assign(binder, { rows: Number(target.dataset.preset), cols: Number(target.dataset.preset), spread: 0 });
      else if (target.dataset.spread) binder.spread = Math.max(0, binder.spread + Number(target.dataset.spread));
      else showMatrixCell(target);
      render();
    });
    box.addEventListener("change", (event) => {
      if (!closestTo(event, ".binder-bar")) return;
      const clamp = (value) => Math.min(8, Math.max(1, Math.round(Number(value)) || 1));
      Object.assign(binder, { rows: clamp($("#binder-rows").value), cols: clamp($("#binder-cols").value),
        fill: $("#binder-fill").value, spread: 0 });
      render();
    });
  }

  let refreshClippedCells = (_from = 0) => {};

  function initClippedCells() {
    // Runs after every render — including every keystroke in the search field — over roughly two
    // thousand cells. Measuring and marking in one pass interleaves reads with writes, so each
    // attribute write invalidates style for the next scrollWidth read and layout runs again. The
    // measurements are taken first, then applied, and a cell already in the right state is left
    // alone: 10.9ms to 4.1ms per pass at 3072px, which is the difference between fitting in a
    // frame and dropping one.
    // `from` limits the pass to the table rows added since the last one.
    const update = (from = 0) => {
      const cells = from ? $$(`#rows > tr:nth-child(n+${from + 1}) .cell-clip`) : $$(".cell-clip");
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
      if (!expanded) window.requestAnimationFrame(() => update());
    };

    document.addEventListener("click", (event) => {
      const cell = closestTo(event, ".cell-clip");
      if (cell) toggle(cell);
    });
    document.addEventListener("keydown", (event) => {
      const cell = closestTo(event, ".cell-clip");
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
      const trigger = closestTo(event, ".lang-evidence-trigger");
      if (trigger) {
        if (active === trigger) hide();
        else show(trigger);
        return;
      }
      if (active) hide();
    });
    document.addEventListener("focusout", (event) => {
      const trigger = closestTo(event, ".lang-evidence-trigger");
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


  /* A page left open across a site update still names pictures that update removed. Say so in place
   * of the browser's broken-image icon. Error events do not bubble, so listen while capturing. */
  function initImageErrors() {
    document.addEventListener("error", (event) => {
      const image = /** @type {HTMLElement} */ (event.target);
      if (image.tagName !== "IMG") return;
      const trigger = image.closest(".card-preview-trigger");
      if (trigger) {
        trigger.outerHTML = '<button type="button" class="image-reload" title="Image did not load. Reload the page" ' +
          'aria-label="Image did not load. Reload the page"><span aria-hidden="true">↻</span></button>';
        refreshCardPreview();
        return;
      }
      const picture = image.closest(".view-picture, .binder-slot");
      if (picture) picture.innerHTML = '<span class="view-placeholder" data-load-error>' +
        "<strong>Image did not load</strong><span>Reload the page</span></span>";
    }, true);
    document.addEventListener("click", (event) => {
      if (closestTo(event, ".image-reload")) window.location.reload();
    });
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
      previewImage.hidden = false;
      previewImage.src = trigger.dataset.previewSrc;
      caption.textContent = image.alt;
      caption.translate = false;  // the card's name; the message below is for translation
      trigger.setAttribute("aria-expanded", "true");
      preview.hidden = false;
      preview.setAttribute("aria-hidden", "false");
      window.requestAnimationFrame(position);
    };

    document.addEventListener("pointerover", (event) => {
      const trigger = closestTo(event, ".card-preview-trigger");
      if (!trigger || trigger.contains(/** @type {Node | null} */ (event.relatedTarget)) || event.pointerType === "touch") return;
      show(trigger, false);
    });
    document.addEventListener("pointerout", (event) => {
      const trigger = closestTo(event, ".card-preview-trigger");
      if (!trigger || trigger.contains(/** @type {Node | null} */ (event.relatedTarget)) || pinned) return;
      hide();
    });
    document.addEventListener("focusin", (event) => {
      const trigger = closestTo(event, ".card-preview-trigger");
      if (trigger) show(trigger, false);
    });
    document.addEventListener("focusout", (event) => {
      const trigger = closestTo(event, ".card-preview-trigger");
      if (trigger && !pinned) hide();
    });
    document.addEventListener("click", (event) => {
      const trigger = closestTo(event, ".card-preview-trigger");
      if (trigger) {
        if (active === trigger && pinned) hide();
        else show(trigger, true);
      } else if (pinned) hide();
    });
    document.addEventListener("keydown", (event) => { if (event.key === "Escape") hide(); });
    previewImage.addEventListener("load", position);
    previewImage.addEventListener("error", () => {
      previewImage.hidden = true;
      caption.textContent = "Image did not load. Reload the page.";
      caption.translate = true;
      position();
    });
    window.addEventListener("resize", position);
    window.addEventListener("scroll", position, { passive: true });

    // render() replaces the rows: a preview whose thumbnail is gone gets no pointerout to close it.
    return () => {
      if (active && !active.isConnected) hide();
      else position();
    };
  }


  /* Per-row disclosure for the narrow breakpoint (#121).
   *
   * Delegate from the tbody to cover both retained rows and rows replaced after a filter or sort.
   * Replaced rows start collapsed because panel IDs encode the row's position. */
  function initRowDetails() {
    const body = $("#rows");
    const byRowId = new Map(ROWS.map((row) => [row.rowId, row]));

    body.addEventListener("click", (event) => {
      const button = closestTo(event, ".rowmore");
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
      link.download = "snoredex-collection-" + new Date().toLocaleDateString("sv-SE") + ".tsv";
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      setTimeout(() => URL.revokeObjectURL(url), 2000);
    });
  }


  // The footer's publication time: from the deployment record, never invented (#1488).
  function showDeployment(deploy) {
    if (!deploy || !deploy.publishedAt || !deploy.artifactCommit) return;
    const when = String(deploy.publishedAt).replace("T", " ").replace(/:\d\d(\.\d+)?Z$/, " UTC");
    const own = readJSON("data-meta").catalogueFingerprint;
    $("#deployed").textContent = deploy.catalogueFingerprint === own
      ? ` · published ${when} from commit ${String(deploy.artifactCommit).slice(0, 7)}`
      : ` · the deployment record (${when}) is for other data than this page; publication time not known`;
  }

  // The deploy manifest exists only on the published site (a local copy would log a 404); it names
  // the published commit and time (#1488). Without it the footer keeps its "not known here" text,
  // and a record for other data says so instead of lending this page its time.
  if (["snoredex.app", "www.snoredex.app"].includes(location.hostname)) fetch("collector_deployment.json").then((response) => response.ok ? response.json() : null).then(showDeployment).catch(() => {});

  // The print stylesheet uses the filtered list even when the screen shows another view.
  window.addEventListener("beforeprint", () => {
    if (state.view !== "list" && state.view !== "proxies") renderList();
  });
  window.addEventListener("afterprint", () => {
    if (state.view !== "list") clearList();
  });

  // A card page's back link returns to this exact view (#1751).
  document.addEventListener("click", (event) => {
    if (closestTo(event, 'a[href^="cards/"]')) rememberCollection(location.href);
  }, { capture: true });

  initImageErrors();
  initRowDetails();
  initViews();
  initExport();
  readURL();
  buildControls();
  refreshClippedCells = initClippedCells();
  refreshLanguageEvidence = initLanguageEvidence();
  refreshCardPreview = initCardPreview();
  syncControls();
  render();
  $("#loading").remove();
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

// The wanted list (#1455): sort, filter by kind and search, export TSV. One row per open point.
(() => {
  "use strict";
  const POINTS = JSON.parse(document.getElementById("wanted").textContent);
  const KEYS = ["kind", "card", "set", "number", "language", "finish", "missing", "status", "worked", "settle", "id"];
  const EXPORT = KEYS.concat("note", "log", "link", "ref", "cards");
  const kinds = [...new Set(POINTS.map((p) => p.kind))].sort();
  const statuses = [...new Set(POINTS.map((p) => p.status))].sort();
  const state = { q: "", status: "", kinds: new Set(kinds), key: "set", dir: 1 };
  const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });
  const escapeHTML = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  const box = document.getElementById("w-kinds");
  kinds.forEach((kind) => {
    const n = POINTS.filter((p) => p.kind === kind).length;
    box.insertAdjacentHTML("beforeend", `<label><input type="checkbox" value="${escapeHTML(kind)}" checked> ${escapeHTML(kind)} (${n})</label>`);
  });

  const statusBox = document.getElementById("w-status");
  statuses.forEach((status) => {
    const n = POINTS.filter((p) => p.status === status).length;
    statusBox.insertAdjacentHTML("beforeend", `<option value="${escapeHTML(status)}">${escapeHTML(status)} (${n})</option>`);
  });

  function shown() {
    const q = state.q.toLowerCase();
    return POINTS.filter((p) => state.kinds.has(p.kind) && (!state.status || p.status === state.status)
      && (!q || KEYS.concat("note").some((k) => String(p[k]).toLowerCase().includes(q))))
      .sort((a, b) => state.dir * collator.compare(a[state.key], b[state.key]) || collator.compare(a.id, b.id));
  }

  const anchor = (href, text) => href ? `<a href="${escapeHTML(href)}">${escapeHTML(text)}</a>` : escapeHTML(text);

  // A set-level point names its affected cards, each with its card page and picture.
  function setCard(p, c) {
    const about = [c.language === p.language ? "" : c.language, c.finish].filter(Boolean).map(escapeHTML);
    return `<li>${[anchor(c.link, `${c.card} ${c.number}`.trim()), ...about,
      c.image ? anchor(c.image, "Image") : "no image"].join(" · ")}</li>`;
  }

  // The TSV holds the same list as text, with addresses that work outside the site.
  function exported(p, key) {
    if (key !== "cards") return p[key];
    const full = (path) => path && new URL(path, document.baseURI).href;
    return (p.cards || []).map((c) => [`${c.card} ${c.number}`.trim(), c.language, c.finish, full(c.link), full(c.image)]
      .filter(Boolean).join(" ")).join(" | ");
  }

  function cell(p, key) {
    if (key === "card" && p.cards && p.cards.length) return `<ul class="cards">${p.cards.map((c) => setCard(p, c)).join("")}</ul>`;
    if (key === "card" && p.link) return `<a href="${escapeHTML(p.link)}">${escapeHTML(p.card)}</a>`;
    if (key === "id" && /^https?:/.test(p.ref)) return `<a href="${escapeHTML(p.ref)}">${escapeHTML(p.id)}</a>`;
    if (key === "status" && p.note) return `${escapeHTML(p.status)}<span class="note">${escapeHTML(p.note)}</span>`;
    if (key === "worked" && p.log) return `<a href="${escapeHTML(p.log)}">${escapeHTML(p.worked)}</a>`;
    return escapeHTML(p[key]);
  }

  function render() {
    const rows = shown();
    document.getElementById("w-rows").innerHTML = rows.map((p) =>
      `<tr data-point="${escapeHTML(p.id)}">` + KEYS.map((k) => `<td class="${k}">${cell(p, k)}</td>`).join("")
      + `<td class="more"><details><summary>How to settle it</summary>${cell(p, "settle")}<br>Point ${cell(p, "id")}</details></td>`
      + "</tr>").join("");
    document.getElementById("w-count").textContent = `Showing ${rows.length} of ${POINTS.length} open points`;
    document.querySelectorAll("th").forEach((th) => {
      const key = th.querySelector("button").dataset.key;
      th.setAttribute("aria-sort", key !== state.key ? "none" : state.dir > 0 ? "ascending" : "descending");
    });
  }

  // The search field, status menu or checkbox an event comes from.
  const control = (e) => /** @type {HTMLInputElement} */ (e.target);
  document.getElementById("w-q").addEventListener("input", (e) => { state.q = control(e).value; render(); });
  statusBox.addEventListener("change", (e) => { state.status = control(e).value; render(); });
  box.addEventListener("change", (e) => {
    const { checked, value } = control(e);
    if (checked) state.kinds.add(value); else state.kinds.delete(value);
    render();
  });
  const setAll = (on) => {
    state.kinds = new Set(on ? kinds : []);
    box.querySelectorAll("input").forEach((i) => { i.checked = on; });
    render();
  };
  document.getElementById("w-all").addEventListener("click", () => setAll(true));
  document.getElementById("w-none").addEventListener("click", () => setAll(false));
  document.querySelector("thead").addEventListener("click", (e) => {
    const button = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest("button.sort"));
    if (!button) return;
    if (state.key === button.dataset.key) state.dir = -state.dir;
    else { state.key = button.dataset.key; state.dir = 1; }
    render();
  });
  document.getElementById("w-tsv").addEventListener("click", () => {
    const clean = (s) => String(s).replace(/[\t\r\n]+/g, " ");
    const text = [EXPORT.join("\t"),
      ...shown().map((p) => EXPORT.map((k) => clean(exported(p, k))).join("\t"))].join("\n") + "\n";
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([text], { type: "text/tab-separated-values" }));
    link.download = "snoredex-wanted.tsv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  });
  render();
})();

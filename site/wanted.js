// The wanted list (#1455): sort, filter by kind and search, export TSV. One row per open point.
(() => {
  "use strict";
  const POINTS = JSON.parse(document.getElementById("wanted").textContent);
  const KEYS = ["kind", "card", "set", "number", "language", "finish", "missing", "settle", "id"];
  const kinds = [...new Set(POINTS.map((p) => p.kind))].sort();
  const state = { q: "", kinds: new Set(kinds), key: "set", dir: 1 };
  const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });
  const escapeHTML = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  const box = document.getElementById("w-kinds");
  kinds.forEach((kind) => {
    const n = POINTS.filter((p) => p.kind === kind).length;
    box.insertAdjacentHTML("beforeend", `<label><input type="checkbox" value="${escapeHTML(kind)}" checked> ${escapeHTML(kind)} (${n})</label>`);
  });

  function shown() {
    const q = state.q.toLowerCase();
    return POINTS.filter((p) => state.kinds.has(p.kind)
      && (!q || KEYS.some((k) => String(p[k]).toLowerCase().includes(q))))
      .sort((a, b) => state.dir * collator.compare(a[state.key], b[state.key]) || collator.compare(a.id, b.id));
  }

  function cell(p, key) {
    if (key === "card" && p.link) return `<a href="${escapeHTML(p.link)}">${escapeHTML(p.card)}</a>`;
    if (key === "id" && /^https?:/.test(p.ref)) return `<a href="${escapeHTML(p.ref)}">${escapeHTML(p.id)}</a>`;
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

  document.getElementById("w-q").addEventListener("input", (e) => { state.q = e.target.value; render(); });
  box.addEventListener("change", (e) => {
    if (e.target.checked) state.kinds.add(e.target.value); else state.kinds.delete(e.target.value);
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
    const button = e.target.closest("button.sort");
    if (!button) return;
    if (state.key === button.dataset.key) state.dir = -state.dir;
    else { state.key = button.dataset.key; state.dir = 1; }
    render();
  });
  document.getElementById("w-tsv").addEventListener("click", () => {
    const clean = (s) => String(s).replace(/[\t\r\n]+/g, " ");
    const text = [KEYS.concat("link", "ref").join("\t"),
      ...shown().map((p) => KEYS.concat("link", "ref").map((k) => clean(p[k])).join("\t"))].join("\n") + "\n";
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([text], { type: "text/tab-separated-values" }));
    link.download = "snoredex-wanted.tsv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  });
  render();
})();

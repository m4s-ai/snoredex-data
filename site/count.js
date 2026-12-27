"use strict";

// Counts visits as totals (#1762). A request names a page or a function, never a visitor: no cookie, no ID, no
// search text and no filter value. The page works the same when the counter is blocked or down.
(() => {
  const counter = document.currentScript.dataset.counter;
  const OPT_OUT = "snoredex-no-count";
  const button = document.querySelector("#count-switch");

  // Storage holds a reader's own "do not count me" and nothing else.
  function optedOut() {
    try { return localStorage.getItem(OPT_OUT) === "1"; } catch { return false; }
  }

  function setOptOut(value) {
    try {
      if (value) localStorage.setItem(OPT_OUT, "1");
      else localStorage.removeItem(OPT_OUT);
    } catch { /* Blocked storage: the switch keeps showing what is in force. */ }
  }

  const counts = () => location.hostname === "www.snoredex.app" && !navigator.globalPrivacyControl
    && !navigator.webdriver && !optedOut();

  function send(fields) {
    if (!counts()) return;
    fetch(`${counter}?${new URLSearchParams(fields)}`, { method: "POST", mode: "no-cors", credentials: "omit",
      referrerPolicy: "no-referrer", keepalive: true }).catch(() => {});
  }

  // Each function counts once per page load.
  const used = new Set();
  function use(name) {
    if (used.has(name)) return;
    used.add(name);
    send({ p: name, e: "true" });
  }

  function cameFrom() {
    try { return new URL(document.referrer).hostname; } catch { return ""; }
  }

  // Going back and reloading are not new visits. An entry is a visit that does not come from this site.
  function countPage() {
    if (performance.getEntriesByType("navigation")[0]?.type !== "navigate") return;
    const from = cameFrom();
    const entry = from !== location.hostname;
    send({ p: location.pathname.replace(/index\.html$/, ""), ...(entry && from ? { r: from } : {}) });
    if (entry) use("entry");
  }

  function showSwitch() {
    button.textContent = navigator.globalPrivacyControl ? "Not counted (Global Privacy Control)"
      : optedOut() ? "Count my visits again" : "Don't count my visits";
    button.disabled = Boolean(navigator.globalPrivacyControl);
    button.hidden = false;
  }

  button.addEventListener("click", () => { setOptOut(!optedOut()); showSwitch(); });
  document.addEventListener("input", (event) => { if (event.target.id === "f-q") use("search"); });
  document.addEventListener("change", (event) => {
    if (event.target.closest('fieldset[id^="f-"], #f-yearFrom, #f-yearTo, #f-cameo')) use("filter");
  });
  document.addEventListener("click", (event) => {
    const view = event.target.closest?.(".view-switch button[data-view]");
    if (view) use(`view-${view.dataset.view}`);
    if (event.target.closest?.(".rowmore")) use("row-details");
  });
  showSwitch();
  countPage();
})();

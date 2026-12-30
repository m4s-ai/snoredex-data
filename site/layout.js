/* The phone and narrow-screen arrangement of the collection page. It needs no data, so templates/index.html
 * calls arrangePage() as soon as the controls are parsed: waiting for the table's rows moved the whole page
 * under a reader who had already seen it (#1757). */
function arrangePage() {
  "use strict";

  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));

  // Keep the actual controls (including listeners and form values) across the card breakpoint.
  function initPhoneLayout() {
    const phone = window.matchMedia("(max-width: 480px)");
    const controls = $("#collection .controls");
    const toolbar = document.createElement("div");
    toolbar.className = "phone-tools";
    const restore = [];

    function move(node, parent, before = null) {
      const place = document.createComment("desktop position");
      node.before(place);
      parent.insertBefore(node, before);
      restore.push(() => place.replaceWith(node));
    }

    function group(parent, title, selectors) {
      const panel = document.createElement("details");
      const summary = document.createElement("summary");
      summary.textContent = title;
      panel.append(summary);
      panel.className = "phone-panel";
      if (parent === toolbar) panel.setAttribute("name", "collection-tools");
      parent.append(panel);
      $$(selectors).forEach((node) => move(node, panel));
      // Escape closes the innermost open disclosure (a facet menu before its Filters panel).
      panel.addEventListener("keydown", (event) => {
        if (event.key !== "Escape") return;
        const inner = /** @type {HTMLDetailsElement} */ (
          /** @type {HTMLElement} */ (event.target).closest("details[open]") || panel);
        inner.open = false;
        /** @type {HTMLElement} */ (inner.querySelector(":scope > summary")).focus();
        event.stopPropagation();
      });
      restore.push(() => panel.remove());
    }

    function sync() {
      if (!phone.matches) {
        const focused = /** @type {HTMLElement | null} */ (document.activeElement);
        while (restore.length) restore.pop()();
        toolbar.remove();
        if (focused && focused !== document.activeElement && focused.isConnected) focused.focus();
        return;
      }
      move($(".news-link"), $(".headline"));
      group($(".headline"), "Collection details", ".headline .stat:nth-child(n+3), .latest");
      move($("#count"), $("#collection"), controls);
      $(".view-switch").after(toolbar);
      group(toolbar, "Filters", ".controls .row > .field:not(.field-search), .facet-bar");
      group(toolbar, "Sort", "#collection-mobile-sort");
      group(toolbar, "Actions", "#reset, #export-tsv, #print-filtered");
      // The intro and the language key stay in the collection section, next to the cards they explain.
      group(toolbar, "About", "#collection > p:first-of-type, #collection-table-legend");
    }

    sync();
    phone.addEventListener("change", sync);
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

  initSectionNav();
  initPhoneLayout();
}

---
name: snoredex-ui-audit
description: Audit the static Snoredex pages (table, gallery, card detail and share pages) or the photo inbox's browser UI for responsive layout, accessibility, interaction, dark mode, print and image behaviour, or inspect the artwork records in data/images.json for issue-based corrections. Read-only unless the owner also asks for the fixes. The embedded browser proposal interface is retired.
---

<!-- doc: role=static-UI and inbox-UI audit and artwork correction handoff workflow skill; stage=task -->

# Snoredex UI audit

Find what a reader or the owner actually hits in the browser, and trace each defect to the source
that owns it. Read [AGENTS.md](../../../AGENTS.md) first.

## Sources

- **Static site.** `scripts/build.py` writes `index.html` and the legacy `gallery.html` redirect from
  `templates/index.html`, `site/gallery.html` and `data/`. The collection has list, grid, binder and
  matrix views; there is no separate public gallery. The card detail page is `card.html`
  with `site/card.js`; `scripts/publish.py` renders the per-card share pages from
  `templates/card.html` via `scripts/card_pages.py`. Styles and scripts: `site/app.css`,
  `site/app.js`, `site/card.css`, `site/navigation.js`, `site/social.js`. Never edit a built page.
- **Photo inbox.** `verification/photo_inbox/templates/index.html`, `static/inbox.js` and
  `static/inbox.css`, served by `app.py` on the owner's LAN and used mostly on a phone. Its routes
  and JSON fields belong to `app.py`; a UI fix keeps them.
- **Artwork.** The browser proposal editor was retired by owner instruction on 2026-10-10: do not
  offer it or its export, and do not delete existing browser draft storage. Artwork findings cite
  exact item ids, source observations and images from `data/images.json` in the site's correction
  issue form; a correction still needs positive evidence and reviewed integration.

## Audit

Serve the tree as it is (`python -m http.server 8000`; for a built artifact,
`python scripts/publish.py --out _site` when artifact preparation is authorized). Run
`python verification/test_site.py`, or for the inbox `verification/photo_inbox/test_app.py` the way
CI runs it, and use a real browser for what the suites do not cover: narrow mobile, tablet,
desktop and wide viewports; overflow, sticky and clipped content; zoom; keyboard navigation and
visible focus; semantics, accessible names and contrast; reduced motion, dark mode, print; enlarged
card images.

Report each finding with severity, reproduction steps, viewport or input method, the owning source
path, the impact, and the smallest repair. Separate data defects from presentation defects, give
no redesign advice the evidence does not carry, and name any coverage you could not run. Broken
access, hidden data and misleading presentation outrank cosmetics.

## When the owner also asks for the fixes

Edit only the UI sources and add a focused regression: runtime behaviour in
`verification/test_site.py` (or `test_app.py` for the inbox), a rule about the data in
`scripts/check.py`. Run `python scripts/regen.py` and the browser suite; for the static site also
build `python scripts/publish.py --out _site` and verify it with `--verify`. Review the built diff.

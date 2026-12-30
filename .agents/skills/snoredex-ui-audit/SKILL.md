---
name: snoredex-ui-audit
description: Audit the static Snoredex pages (table, gallery, card detail and share pages) or the photo inbox's browser UI for responsive layout, accessibility, interaction, dark mode, print and image behaviour, or inspect the artwork records in data/images.json for issue-based corrections. Read-only unless the owner also asks for the fixes.
---

<!-- doc: role=static-UI and inbox-UI audit and artwork correction handoff workflow skill; stage=task -->

# Snoredex UI audit

Find what a reader or the owner actually hits in the browser, and trace each defect to the source
that owns it. Read [AGENTS.md](../../../AGENTS.md) and the
[style guide](../../../STYLEGUIDE.md) first.

## Sources

- **Static site.** `scripts/build.py` writes `index.html` and the legacy `gallery.html` redirect from
  `templates/index.html`, `site/gallery.html` and `data/`, and
  the table's rows into `collection-rows-*.js`, which stay below a crawler's 2 MB cut (#1749). The collection has list, grid, binder and
  matrix views; there is no separate public gallery. Each printing's page
  `cards/<itemId>/` is static (#1748): `scripts/publish.py` renders it from `templates/card.html` via
  `scripts/card_pages.py`, so a local preview serves the built `_site`. `card.html` only forwards old links.
  Display words shared by table and card pages live in `scripts/labels.py`. Styles and scripts: `site/app.css`,
  `site/app.js`, `site/card.css`, `site/card.js`, `site/card-link.js`, `site/copy.js`, `site/navigation.js`, `site/labels.js`. Never edit a built page.
- **Photo inbox.** `apps/photo_inbox/templates/index.html`, `static/inbox.js` and
  `static/inbox.css`, served by `app.py` on the owner's LAN and used mostly on a phone. Its routes
  and JSON fields belong to `app.py`; a UI fix keeps them.
- **Artwork.** The browser proposal editor was retired by owner instruction on 2026-10-10: do not
  offer it or its export, and do not delete existing browser draft storage. Artwork findings cite
  exact item ids, source observations and images from `data/images.json` in the site's correction
  issue form; a correction still needs positive evidence and reviewed integration.

## Browser checks

Use `python tests/test_site.py` for the public collection and
`python apps/photo_inbox/test_app.py` for the phone inbox. For a published-page defect,
reproduce it against the output of `scripts/publish.py` so the rendered card pages are covered.

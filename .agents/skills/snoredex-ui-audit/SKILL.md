---
name: snoredex-ui-audit
description: Audit the static Snoredex pages (table, gallery, card detail and share pages) or the photo inbox's browser UI for responsive layout, accessibility, interaction, dark mode, print and image behaviour, or inspect the artwork records in data/images.json for issue-based corrections. Read-only unless the owner also asks for the fixes.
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
  `templates/card.html` via `scripts/card_pages.py`, each with a `facts.json` holding the rows the
  card page reads (#1479). Without it, as in a local preview, the card page reads the full `data/` files. Styles and scripts: `site/app.css`,
  `site/app.js`, `site/card.css`, `site/navigation.js`, `site/social.js`. Never edit a built page.
- **Photo inbox.** `verification/photo_inbox/templates/index.html`, `static/inbox.js` and
  `static/inbox.css`, served by `app.py` on the owner's LAN and used mostly on a phone. Its routes
  and JSON fields belong to `app.py`; a UI fix keeps them.
- **Artwork.** The browser proposal editor was retired by owner instruction on 2026-10-10: do not
  offer it or its export, and do not delete existing browser draft storage. Artwork findings cite
  exact item ids, source observations and images from `data/images.json` in the site's correction
  issue form; a correction still needs positive evidence and reviewed integration.

## Browser checks

Use `python verification/test_site.py` for the public collection and
`python verification/photo_inbox/test_app.py` for the phone inbox. For a published-page defect,
reproduce it against the output of `scripts/publish.py` so the rendered share pages are covered.

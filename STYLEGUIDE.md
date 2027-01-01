<!-- doc: role=visual identity and interface conventions; stage=reference -->
# Style guide

How Snoredex looks and reads on the website, in the photo inbox and in posts. This first version
records what already exists. Extend it when the owner approves a new pattern, in the same change
that introduces the pattern.

`site/app.css` holds the exact values. This guide names each colour by its variable and says what
it is for. Where a page differs today, see [known deviations](#known-deviations).

## Overview

| Light | Dark |
|---|---|
| ![Colours, type and building blocks in light mode](styleguide/overview-light.png) | ![The same overview in dark mode](styleguide/overview-dark.png) |

[`styleguide/overview.html`](styleguide/overview.html) is the page behind both pictures. It uses the real
stylesheet, so opening it from a checkout shows the present design. After a change to colours or building
blocks, renew the pictures with `python styleguide/render.py`. It also renews `share-preview.png`, the picture
a shared link shows.

## Identity

| Element | Rule |
|---|---|
| Name | "Snoredex" in running text. The bar's `.wordmark` sets it in capitals through CSS, never in the markup |
| Mark | "Zz" in a rounded square. Cream on petrol when it stands alone (`favicon.svg`), petrol on cream on a petrol surface (`.mark`, `share-preview.png`) |
| Petrol | `#1d5a65`, from Snorlax's body: masthead, selected controls, links in light mode |
| Cream | `#f2e6c8`, from Snorlax's belly: the mark, and accents on petrol |
| Artwork | The identity uses no Pokémon artwork or logo. Card pictures appear as catalogue content only |

## Colours

Use the variables, never a literal colour, so that dark mode and print follow. A new colour needs a
value for light and for dark mode.

| Variable | Use |
|---|---|
| `--bg`, `--panel` | page background; raised areas such as controls, table heads and callouts |
| `--fg`, `--muted` | main text; labels, captions and secondary facts |
| `--line` | decorative separators and card edges |
| `--control-line` | the edge of anything a reader operates: fields, buttons, popovers |
| `--accent` | links, active filters, hover edges |
| `--focus` | the keyboard focus ring; on the petrol masthead the ring is `--cream` |
| `--brand`, `--brand-ink` | petrol surfaces and the text on them |
| `--brand-soft`, `--cream` | quiet petrol areas such as binder pages; cream highlights |
| `--chip` | background of active filter chips |
| `--confirmed`, `--marketplace`, `--pending`, `--contradicted` | evidence status only |

- **Brand and status stay apart.** Petrol and cream never signal an evidence status, and a status
  colour never decorates.
- **Colour never carries meaning alone.** A status also has its word, a mark or an underline.
- **Contrast** is at least 4.5:1 for text and 3:1 for control edges and focus rings, in both modes.
  `--line` is below 3:1, so it never marks the edge of a control.

- **The photo inbox and `404.html`** cannot load the stylesheet and repeat the values under the same names;
  `tests/test_shared_colours.py` compares them. Change a colour in all three files.
- **Lines drawn over a photograph**, such as the inbox's corner frame, are bright cyan with a dark edge,
  because petrol vanishes on dark cards.

## Type

System fonts only; no web font is loaded. Body text on the website is 15px with a line height of 1.55.

| Role | Website size |
|---|---|
| Wordmark | 28px, 21px on phones |
| Page heading (`h1`) | 26px, 21px on narrow screens |
| Card name on its own page | 32 to 54px with the screen width |
| Section heading (`h2`) | 20px |
| Subheading (`h3`) | 16px |
| Table text, counts and buttons in dense areas | 13px |
| Field labels, captions and chips | 12px |
| Pills and badges | 11px, the smallest size for text |

- Body text in the photo inbox is 17px. Its seven tab labels shrink below 11px on
  narrow phones, so that all seven fit.
- Uppercase with slight letter spacing is for the wordmark, stamps and short labels.
- Paragraphs end at about 78 characters (`p { max-width: 78ch; }`).
- Numbers that line up in columns use `font-variant-numeric: tabular-nums`.

## Space, shape and width

- **Spacing:** choose from 4, 6, 8, 10, 12, 16, 20 and 28px. Related items sit 4 to 8px apart,
  blocks 10 to 16px, sections 28px.
- **Corners:** 6px for fields and buttons, 8px for panels and tables, 10 to 12px for tiles and larger
  cards, fully round for chips, pills and filter buttons.
- **Shadows** belong to elements that float above the page, such as previews and popovers. Panels use an edge.
  Card pictures on the stage and in `.tiles` cast one too.
- **Card pictures** keep the 63:88 card ratio with `object-fit: contain`. Never crop a card. On its own page and in
  `.tiles` a picture takes the card's round corners, so that a scan's white corners disappear.
- **Breakpoints:** 480px for phones, 720px for narrow screens, 1024px for the wide table. The page
  itself never scrolls sideways; a wide table scrolls inside its own frame.

## Building blocks

Reuse these classes from `site/app.css` before writing a new one.

| Block | Class | Use |
|---|---|---|
| Bar with the menu | `.site-bar`, `.site-menu`, `.brand`, `.mark`, `.wordmark` | the top of every published page, built by `scripts/site_frame.py`: the same five entries in the same order and place, each a page of its own, the reader's place underlined in cream. On a phone the menu is a second line that shows every entry |
| Way up | `.trail` | one link above the heading of a page below a menu entry, such as "← All languages" |
| Foot links | `.foot-links` | the pages and sections that are not in the menu, at the foot of every page |
| Masthead | `.masthead` | the petrol band under the collection's bar; the wanted list's heading |
| Page frame | `.wrap` | page width and side margins |
| Panel | `.controls`, `.callout` | grouped controls; a note with an accent edge |
| Secondary button | `button.ghost` | actions beside the content |
| View switch | `.view-switch` | one choice out of a few views; the selected one is petrol |
| Collecting goals | `.goals` | one line of shortcuts that set filters, each with its count, and one that opens the language menu; the one that matches the filters is petrol. Scrolls sideways on a phone |
| Filter | `.facet-menu`, `.chip` | a filter with counts; an active filter that can be removed |
| Status | `.pill` with the status class | evidence status in words |
| Finish | `.treatment` | finish and pattern labels |
| Stage | `.stage`, `.page-intro` | the petrol area that shows one card centred on a cream disc that holds all of it, or a page heading (`site/card.css`) |
| Filter link | `a.label` | the language, finish or foil pattern under a card's name; opens the collection filtered to it (`site/card.css`) |
| Finish label | `.label[data-finish]` | the finish in words, with a small card that shows where the foil sits (`site/card.css`) |
| Related cards | `.tiles` | small card pictures that link to other printings or to an artwork; `.tiles.large` for an overview of few entries, such as the languages (`site/card.css`) |
| Folded tiles | `.more-tiles` | the rest of a long tile list, opened by its reader (`site/card.css`) |
| Copy button | `button.copy[data-copy-text]` | copies a name, or a search term made of words on the page, says "Copied" for two seconds and announces it; hidden without JavaScript (`site/card.css`) |
| Card tile | `.view-tile`, `.view-caption`, `.view-badge` | a card picture with its facts |
| Missing picture | `.view-placeholder` | hatched area that says what is missing, or that a picture did not load and the page needs a reload |
| Text to copy | `.copy-text`, `button[data-copy]` | text a reader takes along, such as a correction report; stays selectable without JavaScript, the button announces "Copied". All of it carries `translate="no"`, so that every report arrives in the same words |
| Failed thumbnail | `.image-reload` | takes the place of a table thumbnail that did not load; reloads the page |
| Stamp | `.stamped`, `.image-stamp` | what a representative picture does not show, such as "Reverse Holo" |

## Behaviour and accessibility

- Everything works with the keyboard and shows a visible focus ring.
- Main controls on phones are at least 44px high; `tests/test_site.py` measures them. Links in running text and the
  language word in a card row stay at text height.
- Text fields on phones use at least 16px, because iOS zooms into smaller ones.
- Light and dark mode follow the device. Check a change in both, on a phone and on a wide screen.
- Animation is short and explains a state; `prefers-reduced-motion` switches it off.
- Purely decorative signs carry `aria-hidden="true"`. A card picture's alt text names the card.

## Words

- The website and the @SnoreDex posts are in English, the photo inbox in German.
- Say what is known and what is open. A gap is "pending" or "unresolved"; only a recorded
  owner adjudication says that a printing does not exist.
- Link text names the site and what the link is, such as "eBay listing", never the full URL.
- Display words for catalogue values come from `scripts/labels.py`, so every page says the same.
- Names stay as printed when a browser translates the page: card, set and artist names, set codes with numbers and
  stamp texts carry `translate="no"`, only the name and not the whole line. So do the collectors' terms for rarity,
  edition, finish and foil pattern, the labels "Set" and "Finish", and dates such as 1997-03-05 in the table, which
  translations get wrong ("Common" as shared).
  Everything else stays translatable. Labels avoid "Set …" where it reads as an order:
  "Code / number" or "Expansion code", not "Set code".
- Dates read "5 Mar 1997", "Mar 1997" or "1997", as precise as the record.

## Where it applies

| Surface | Source | State |
|---|---|---|
| Collection and wanted list | `site/app.css`, `templates/` | the reference for this guide |
| Card, language, names and artwork pages, "What's new", "About" | `site/card.css`, `templates/card.html`, `templates/about.html` | bar, stage and tiles of this guide |
| Photo inbox | `apps/photo_inbox/static/inbox.css` | the same colours, mark and petrol band; its own larger type and layout for thumbs |
| Posts | [publishing rules](apps/photo_inbox/PUBLISHING.md), `verification/instagram_package.py` | the card photograph; where it does not fill the frame, on the one near-black `CANVAS` of the renderer |
| CardCorpus comparison | `site/comparison.css` | local tool, not published; may keep its own look |

### Known deviations

Reconcile a deviation when its page is next redesigned, and delete its line here in the same change.

None at present. List a new one here when a page cannot follow the guide yet.

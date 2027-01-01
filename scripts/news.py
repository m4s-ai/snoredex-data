"""What's new (#1790): the printings and owner photographs of the last 90 days, as a page and as an Atom feed."""
from datetime import date, timedelta
from html import escape
from pathlib import Path, PurePosixPath
from string import Template
import xml.etree.ElementTree as ET

from build import ASSET_BASE_URL, printed_number
from card_pages import (card_facts, card_name, joined, link, page_intro, page_tables, preview_meta, printing_words,
                        read_social, shared_photo, tile)
from check import documented, load
from discovery import FEED_PATH, NEWS_PATH, breadcrumbs, feed_link
from labels import display_date
from language_pages import chronological_key, counted
from owner_photo import owner_specimen
from site_frame import UP, fill

DAYS = 90
SHOWN = 12  # tiles of one group before the rest folds away
ATOM = "http://www.w3.org/2005/Atom"
TITLE = "What's new"
# An entry's id must never change, so it names the day and not the page's address.
ENTRY_ID = "tag:m4s-ai.github.io,2026:snoredex/new"
GROUPS = (("printings", "New printings", "new printing"), ("photos", "New owner photos", "new owner photo"))


def shown_specimen(item: dict, share: dict | None, tables: dict) -> str:
    """The specimen whose photograph the card page shows, or the name of another image."""
    prepared = tables["gallery"].get(item["itemId"], {})
    if share and shared_photo(share, prepared, tables):
        return share["specimenId"]
    return PurePosixPath(prepared.get("source") or tables["assets"].get(item["imageAssetId"], {}).get("path", "")).stem


def photographed_on(item: dict, share: dict | None, model: dict, tables: dict) -> str | None:
    """The day the owner photograph on the card page was recorded. A photo that a better one replaced, or that is
    kept as evidence only, is on no page and so is no news."""
    specimen_id = shown_specimen(item, share, tables)
    try:
        specimen, pictured = owner_specimen(model, specimen_id)
    except ValueError:
        return None
    return specimen["recordedAt"] if pictured["itemId"] == item["itemId"] else None


def recorded_days(model: dict, shares: dict, tables: dict) -> dict[str, dict]:
    """The last 90 days with something new, newest first, each with its printings and photographs. A printing that
    is new and photographed on the same day counts as a printing only."""
    days = {}
    items = [row for row in model["printings"]["printings"] if documented(row)]
    for item in sorted(items, key=lambda row: chronological_key(row, tables)):
        added = item.get("addedAt")
        photographed = photographed_on(item, shares.get(item["itemId"]), model, tables)
        for group, day in (("printings", added), ("photos", photographed if photographed != added else None)):
            if day:
                days.setdefault(day, {"printings": [], "photos": []})[group].append(item)
    # The build has no clock: the window ends with the data's own cutoff, so two builds of one state agree.
    newest = max([model["printings"]["meta"]["dataAsOf"], *days])
    first = (date.fromisoformat(newest) - timedelta(days=DAYS - 1)).isoformat()
    return {day: days[day] for day in sorted(days, reverse=True) if day >= first}


def day_name(day: str) -> str:
    return display_date(day, "exact", False)


def day_summary(groups: dict) -> str:
    return ", ".join(counted(len(groups[key]), one, one + "s") for key, _, one in GROUPS if groups[key])


def card_words(item: dict, tables: dict) -> tuple[str, str]:
    """The card with its number, then set, language and what tells the printing apart."""
    facts = dict(card_facts(item, tables))
    return (joined(card_name(item), printed_number(item), by=" "),
            joined(facts.get("Set"), facts["Language"], *printing_words(item)))


def group_html(title: str, items: list[dict], shares: dict, tables: dict, root: Path) -> str:
    if not items:
        return ""
    tiles = [tile(item, *card_words(item, tables), tables, root, share=shares.get(item["itemId"])) for item in items]
    rest = tiles[SHOWN:]
    more = (f'<details class="more-tiles"><summary>Show {len(rest)} more</summary><ul class="tiles">{"".join(rest)}</ul>'
            "</details>") if rest else ""
    return f'<h3>{title}</h3><ul class="tiles">{"".join(tiles[:SHOWN])}</ul>{more}'


def day_html(day: str, groups: dict, shares: dict, tables: dict, root: Path) -> str:
    listed = "".join(group_html(title, groups[key], shares, tables, root) for key, title, _ in GROUPS)
    return f'<section id="{day}" class="news-day"><h2><time datetime="{day}">{day_name(day)}</time></h2>{listed}</section>'


def news_page(root: Path, days: dict, since: str, shares: dict, tables: dict) -> str:
    text = f"Printings added to the catalogue and owner photos recorded in the last {DAYS} days."
    intro = (f"<p>{text} A date is the day of the record; the site shows it from the next publication on. "
             f"Added printings are listed from {day_name(since)}.</p>"
             f'<p class="feed-link">{link(UP + FEED_PATH, "Subscribe to the feed (Atom)")}</p>')
    listed = "".join(day_html(day, groups, shares, tables, root) for day, groups in days.items())
    url = ASSET_BASE_URL + NEWS_PATH
    page = fill(
        Template((root / "templates/card.html").read_text(encoding="utf-8")), NEWS_PATH, exact=True,
        title=escape(TITLE), tab_title=escape(f"{TITLE} · Snoredex"), description=escape(text), url=url,
        meta="\n".join((preview_meta("", TITLE), feed_link(UP), breadcrumbs([("Snoredex", ASSET_BASE_URL), (TITLE, url)]))),
        content=page_intro(TITLE, intro) + f'<div class="card-more">{listed or "<p>Nothing new in this time.</p>"}</div>')
    return page.replace(UP, "../")  # the template serves pages two levels deep; this one is one level deep


def updated(day: str, groups: dict) -> str:
    """The records know the day, not the hour. The seconds count the day's cards, so an addition moves the time
    on and a reader fetches the entry again."""
    seconds = min(sum(map(len, groups.values())), 86399)
    return f"{day}T{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}Z"


def entry_html(groups: dict, tables: dict) -> str:
    """One day's cards as linked text; a feed reader needs absolute addresses."""
    parts = []
    for key, title, _ in GROUPS:
        lines = [f"<li>{link(ASSET_BASE_URL + 'cards/' + item['itemId'] + '/', joined(*card_words(item, tables)))}</li>"
                 for item in groups[key]]
        parts += [f"<h3>{title}</h3><ul>", *lines, "</ul>"] if lines else []
    return "".join(parts)


def element(parent: ET.Element, name: str, text: str | None = None, **attributes: str) -> ET.Element:
    child = ET.SubElement(parent, name, attributes)
    child.text = text
    return child


def feed(days: dict, as_of: str, tables: dict) -> str:
    """One entry a day, not one a card: a day can bring more than a hundred photographs."""
    page = ASSET_BASE_URL + NEWS_PATH
    root = ET.Element("feed", {"xmlns": ATOM, "xml:lang": "en"})
    element(root, "title", f"Snoredex: {TITLE.lower()}")
    element(root, "id", ENTRY_ID)
    element(root, "link", rel="self", type="application/atom+xml", href=ASSET_BASE_URL + FEED_PATH)
    element(root, "link", rel="alternate", type="text/html", href=page)
    element(root, "updated", max((updated(day, groups) for day, groups in days.items()), default=f"{as_of}T00:00:00Z"))
    element(element(root, "author"), "name", "Snoredex")
    for day, groups in days.items():
        entry = element(root, "entry")
        element(entry, "title", f"{day_name(day)}: {day_summary(groups)}")
        element(entry, "id", f"{ENTRY_ID}/{day}")
        element(entry, "link", rel="alternate", type="text/html", href=f"{page}#{day}")
        element(entry, "updated", updated(day, groups))
        element(entry, "content", entry_html(groups, tables), type="html")
    ET.indent(root, "")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def render_news(root: Path, model: dict | None = None) -> dict[str, str]:
    model, shares = model or load(), read_social(root)
    tables = page_tables(model)
    days = recorded_days(model, shares, tables)
    return {NEWS_PATH + "index.html": news_page(root, days, model["undated"]["trackedSince"], shares, tables),
            FEED_PATH: feed(days, model["printings"]["meta"]["dataAsOf"], tables)}

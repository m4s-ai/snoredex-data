"""One overview page per language (#1760): every card documented in it, with its printings, images and evidence."""
from collections import Counter
from collections.abc import Callable
from html import escape
from pathlib import Path
from string import Template

from build import ASSET_BASE_URL, UNDATED, natural_key, printed_number, release_sort, variant_order
from card_pages import (UP, card_facts, card_image, card_name, dated_by, joined, language_of, link, page_intro, page_tables,
                        preview_meta, printed_names, printing_words, section, told_apart)
from check import load
from discovery import LANGUAGES_PATH, NAMES_PATH, breadcrumbs, language_path
from labels import kept_names

INDEX_TITLE = "Snorlax cards by language"
NAMES_LINK = f'<p class="intro-link">{link(UP + NAMES_PATH, "Snorlax names in every language")}</p>'


def counted(number: int, one: str, many: str) -> str:
    return f"{number} {one if number == 1 else many}"


def grouped(items: list[dict]) -> list[list[dict]]:
    """The printings of one card in one set, together, in the order of their first release."""
    groups = {}
    for item in items:
        groups.setdefault((item["setEditionId"], item["collectorNumber"], item["cardName"]), []).append(item)
    return list(groups.values())


def thumbnail(item: dict, names: set[str], tables: dict, root: Path) -> str:
    """The card's smallest prepared image with its proportions; its link is the card's own, so it needs no text."""
    image = card_image(item, None, tables, root)
    if not image:
        return '<span class="overview-picture"></span>'
    small, stamp = image["sizes"][0], image["stamp"]
    label = f'<span class="image-stamp">{kept_names(stamp, names)}</span>' if stamp else ""
    return (f'<a class="overview-picture stamped" href="{UP}cards/{item["itemId"]}/" tabindex="-1" aria-hidden="true">'
            f'<img loading="lazy" src="{UP}{escape(small["path"])}" width="{small["width"]}" height="{small["height"]}" '
            f'alt="">{label}</a>')


def printing_item(item: dict, words: str, facts: dict) -> str:
    """One printing: what tells it apart, linked to its page, and its evidence status where that is not "Confirmed"."""
    status = facts.get("Evidence status", "")
    note = "" if status == "Confirmed" else f" <small>{escape(status)}</small>"
    return f'<li><a href="{UP}cards/{item["itemId"]}/">{kept_names(words, printed_names(item, facts))}</a>{note}</li>'


def card_entry(members: list[dict], facts: dict, tables: dict, root: Path) -> str:
    first = facts[members[0]["itemId"]]
    words = told_apart({item["itemId"]: joined(*printing_words(item)) or "Finish pending" for item in members}, facts)
    pictured = next((item for item in members if card_image(item, None, tables, root)), members[0])
    artists = sorted({facts[item["itemId"]]["Artist"] for item in members if "Artist" in facts[item["itemId"]]})
    credit = " / ".join(artists)
    details = joined(first.get("Set"), first["Code / number"], first["Release"], credit)
    names = {credit}.union(*(printed_names(item, facts[item["itemId"]]) for item in members))
    return (f'<li class="overview-card">{thumbnail(pictured, names, tables, root)}<div>'
            f'<h2 translate="no">{escape(joined(card_name(members[0]), printed_number(members[0]), by=" "))}</h2><p>{kept_names(details, names)}</p>'
            f'<ul>{"".join(printing_item(item, words[item["itemId"]], facts[item["itemId"]]) for item in members)}</ul></div></li>')


def summary(name: str, items: list[dict], groups: list, facts: dict) -> str:
    """What the catalogue documents in this language, counted from the same printings the page lists."""
    dated = [facts[item["itemId"]]["Release"] for item in items if facts[item["itemId"]]["Release"] != "Undated"]
    span = f" from {dated[0]} to {dated[-1]}" if len(set(dated)) > 1 else f" from {dated[0]}" if dated else ""
    sets = len({facts[item["itemId"]].get("Set") for item in items})
    return (f"{counted(len(items), 'documented printing', 'documented printings')} of "
            f"{counted(len(groups), 'card', 'cards')} in {counted(sets, 'set or promo series', 'sets and promo series')}, "
            f"released{span}. Finishes: ")


def finish_counts(items: list[dict], facts: dict, show: Callable[[str], str] = str) -> str:
    """How often each finish occurs, as "Holo 3, Non-Holo 1."; `show` writes the finish itself."""
    known = Counter(facts[item["itemId"]].get("Finish") for item in items).most_common()
    return ", ".join(f"{show(finish) if finish else 'finish pending'} {number}" for finish, number in known) + "."


def language_page(template: Template, name: str, items: list[dict], facts: dict, tables: dict, root: Path,
                  names: list[str]) -> str:
    groups, url = grouped(items), ASSET_BASE_URL + language_path(name)
    text = summary(name, items, groups, facts)
    finishes = finish_counts(items, facts, lambda finish: f'<span translate="no">{escape(finish)}</span>')
    title = f"{name} Snorlax cards: every documented printing"
    others = [f'<li aria-current="page">{escape(other)}</li>' if other == name
              else f"<li>{link(UP + language_path(other), other)}</li>" for other in names]
    content = "".join((
        page_intro(title, f'<p id="overview-summary">{escape(text)}{finishes} Cards that show Snorlax in their illustration are '
                          "included. A printing that is missing here has no evidence yet; that does not mean it does not exist.</p>"
                          + NAMES_LINK),
        '<div class="card-more"><ul class="overview">', *(card_entry(group, facts, tables, root) for group in groups), "</ul>",
        section("languages", "Other languages", others, "sibling-list"),
        f'<p>{link(UP + LANGUAGES_PATH, "All languages")}</p></div>'))
    return template.substitute(title=escape(title), tab_title=escape(title), description=escape(f"{title}. {text}{finish_counts(items, facts)}"),
                               url=url, content=content, meta=preview_meta("", title) + "\n"
                               + breadcrumbs([("Snoredex", ASSET_BASE_URL), ("Languages", ASSET_BASE_URL + LANGUAGES_PATH), (name, url)]))


def language_index(template: Template, languages: dict[str, list[dict]], names: list[str]) -> str:
    """languages/ itself: every language with its number of printings, in the owner's order."""
    text = "Every language with a documented Snorlax printing. Each page lists all of its printings."
    entries = [f"<li>{link(UP + language_path(name), name)} {len(languages[name])}</li>" for name in names]
    url = ASSET_BASE_URL + LANGUAGES_PATH
    page = template.substitute(
        title=INDEX_TITLE, tab_title=f"{INDEX_TITLE} · Snoredex", description=escape(text), url=url,
        meta=preview_meta("", INDEX_TITLE) + "\n" + breadcrumbs([("Snoredex", ASSET_BASE_URL), ("Languages", url)]),
        content=page_intro(INDEX_TITLE, f"<p>{text}</p>{NAMES_LINK}") + '<div class="card-more">'
        + section("languages", "Printings per language", entries, "sibling-list") + "</div>")
    return page.replace(UP, "../")  # the template serves pages two levels deep


def chronological_key(item: dict, tables: dict) -> tuple:
    """Oldest first and undated last, then number and variant, as in the collection."""
    date = dated_by(item, tables).get("releaseDate")
    return release_sort(date) if date else UNDATED, natural_key(item["collectorNumber"]), variant_order(item), item["itemId"]


def render_language_pages(root: Path, model: dict | None = None) -> dict[str, str]:
    """A static page for every language with a verified printing, in the owner's language order, and their index."""
    model = model or load()
    tables, languages = page_tables(model), {}
    items = [row for row in model["printings"]["printings"] if row["active"] and row["itemKind"] == "verified-printing"]
    facts = {item["itemId"]: dict(card_facts(item, tables)) for item in items}
    for item in sorted(items, key=lambda item: chronological_key(item, tables)):
        languages.setdefault(language_of(item, tables)["displayName"], []).append(item)
    names = sorted(languages, key=lambda name: language_of(languages[name][0], tables)["displayOrder"])
    template = Template((root / "templates/card.html").read_text(encoding="utf-8"))
    return {f"{language_path(name)}index.html": language_page(template, name, languages[name], facts, tables, root, names)
            for name in names} | {LANGUAGES_PATH + "index.html": language_index(template, languages, names)}

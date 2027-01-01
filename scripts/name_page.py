"""What Snorlax is called on cards (#1794): the documented names in every language, each ready to copy."""
from collections import Counter
from html import escape
from pathlib import Path
from string import Template
import re

from build import ASSET_BASE_URL
from card_pages import copy_button, language_of, link, page_intro, page_tables, preview_meta, trail
from check import documented, load
from discovery import LANGUAGES_PATH, NAMES_PATH, breadcrumbs, language_path
from site_frame import UP, fill

TITLE = "Snorlax names in every language"
LEVEL = re.compile(r"\s(?:Lv|LV|Niv)\.\s?(?:\d+|X)$")  # "Snorlax Lv.35", "Ronflex Niv. 37"
PLAIN = "Snorlax"
# Snorlax with a rule or type addition is the same name again, so it gets no table of its own.
ADDITION = re.compile(r"Snorlax (?:ex|GX|V|VMAX|δ.*)")


def without_level(name: str) -> str:
    return LEVEL.sub("", name)


def documented_names(model: dict, tables: dict) -> dict[str, list[tuple[dict, list[str]]]]:
    """Each named card's languages in the owner's order, each with its printed names, the most frequent first."""
    cards = {}
    for item in filter(documented, model["printings"]["printings"]):
        card, local = without_level(item["cardName"]), item["localCardName"]
        if PLAIN in card and not ADDITION.fullmatch(card) and local:
            language = language_of(item, tables)
            names = cards.setdefault(card, {}).setdefault(language["localizationId"], (language, Counter()))[1]
            names[without_level(local)] += 1
    ordered = sorted(cards.items(), key=lambda entry: (entry[0] != PLAIN, -len(entry[1]), entry[0]))
    return {card: [(language, spellings(names))
                   for language, names in sorted(languages.values(), key=lambda pair: pair[0]["displayOrder"])]
            for card, languages in ordered}


def spellings(names: Counter[str]) -> list[str]:
    """The most frequent first. Names that differ in their spaces only are one spelling, shown as most often recorded."""
    found: dict[str, str] = {}
    for name in sorted(names, key=lambda name: (-names[name], name)):
        found.setdefault(name.replace(" ", ""), name)
    return list(found.values())


def name_html(name: str, language: dict) -> str:
    return (f'<div class="copyable"><span lang="{language["languageCode"]}" translate="no">{escape(name)}</span>'
            f'{copy_button(name, "Copy", f"Copy {name}, {language["displayName"]}")}</div>')


def names_table(card: str, languages: list) -> str:
    rows = "".join(f'<tr><th scope="row">{link(UP + language_path(language["displayName"]), language["displayName"])}</th>'
                   f'<td>{"".join(name_html(name, language) for name in names)}</td></tr>' for language, names in languages)
    return (f'<section><h2 translate="no">{escape(card)}</h2><table class="names"><thead><tr><th scope="col">Language</th>'
            f'<th scope="col">Name on the card</th></tr></thead><tbody>{rows}</tbody></table></section>')


def render_name_page(root: Path, model: dict | None = None) -> dict[str, str]:
    model = model or load()
    cards = documented_names(model, page_tables(model))
    text = "The names printed on Snorlax cards in each language, for searching shops and marketplaces abroad."
    intro = (f"<p>{text} Every name comes from a documented printing. Snorlax V, GX, ex and cards with a level "
             "carry the same name and have no list of their own.</p>")
    url = ASSET_BASE_URL + NAMES_PATH
    page = fill(
        Template((root / "templates/card.html").read_text(encoding="utf-8")), LANGUAGES_PATH,
        title=TITLE, tab_title=f"{TITLE} · Snoredex", description=escape(text), url=url,
        meta=preview_meta("", TITLE) + "\n" + breadcrumbs([("Snoredex", ASSET_BASE_URL), (TITLE, url)]),
        content=page_intro(TITLE, intro, trail(LANGUAGES_PATH, "All languages")) + '<div class="card-more name-tables">'
        + "".join(names_table(card, languages) for card, languages in cards.items()) + "</div>")
    return {NAMES_PATH + "index.html": page.replace(UP, "../")}  # the template serves pages two levels deep

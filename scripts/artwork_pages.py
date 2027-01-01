"""The overview by artwork (#1795): every artwork once, and for one with several printings a page that lists them all."""
from html import escape
from itertools import groupby
from pathlib import Path
from string import Template

from build import ASSET_BASE_URL, UNDATED, natural_key, printed_number, variant_order
from card_pages import (card_facts, card_image, dated_by, figure_html, joined, language_of, link, page_intro,
                        page_tables, preview_meta, printed_names, printing_words, read_social, section, tile_body, told_apart, trail)
from check import load
from discovery import artwork_path, breadcrumbs
from labels import kept_names
from language_pages import counted
from page_titles import cut
from site_frame import UP, fill

HEADING = "Snorlax card artworks, oldest first"
ONE_LANGUAGE = "documented in one language so far"


def latest_day(dated: dict) -> str:
    """The end of the recorded day, month or year. These pages say what came first, so "2006" must not stand before
    an exact day of 2006."""
    date = dated.get("releaseDate")
    if not date:
        return UNDATED
    return {"year": f"{date[:4]}-12-31", "month": f"{date[:7]}-31", "period": f"{date[:7]}-31"}.get(dated["releaseDatePrecision"], date)


def release_key(item: dict, facts: dict, tables: dict) -> tuple:
    """Oldest first and undated last. One release day stays together, in the owner's language order."""
    return (latest_day(dated_by(item, tables)), facts[item["itemId"]]["Release"], language_of(item, tables)["displayOrder"],
            natural_key(item["collectorNumber"]), variant_order(item), item["itemId"])


def artwork_groups(tables: dict, facts: dict) -> dict[str, list[dict]]:
    """Each artwork's printings by release; the artworks in the order of their first printing."""
    groups = {group: sorted((item for card in cards for item in card), key=lambda item: release_key(item, facts, tables))
              for group, cards in tables["sameArtwork"].items()}
    return dict(sorted(groups.items(), key=lambda entry: release_key(entry[1][0], facts, tables)))


def origins(groups: dict, facts: dict, tables: dict) -> dict[str, str]:
    """Artist and first set: an artwork has no title of its own, and none is made up. Two that read alike add a detail."""
    texts, firsts = {}, {}
    for group, items in groups.items():
        first = facts[items[0]["itemId"]]
        artist = tables["artworks"][group]["artist"]
        texts[group] = joined(items[0]["cardName"], artist and f"by {artist},", f"first in {first.get('Set', 'an unnamed set')}", by=" ")
        firsts[group] = first
    return told_apart(texts, firsts)


def card_shaped(image: dict) -> bool:
    """A picture near the 63:88 of a card; a cropped photograph does not stand for an artwork while another exists."""
    size = image["sizes"][-1]
    return 1.25 <= size["height"] / size["width"] <= 1.55


def pictured(items: list[dict], shares: dict, tables: dict, root: Path) -> dict | None:
    """The oldest printing's own picture, else the oldest representative one."""
    images = [image for item in items if (image := card_image(item, shares.get(item["itemId"]), tables, root))]
    images.sort(key=lambda image: (not image["exact"], not card_shaped(image)))
    return images[0] if images else None


def picture_note(image: dict | None) -> str:
    return "Representative picture" if image and not image["exact"] else ""


def languages(items: list[dict], tables: dict) -> list[str]:
    rows = {row["displayName"]: row["displayOrder"] for row in (language_of(item, tables) for item in items)}
    return sorted(rows, key=lambda name: rows[name])


def coverage(items: list[dict], tables: dict) -> list[str]:
    number = len(languages(items, tables))
    return [counted(len(items), "printing", "printings"), ONE_LANGUAGE if number == 1 else f"{number} languages"]


def artwork_tile(group: str, items: list[dict], facts: dict, shares: dict, tables: dict, root: Path) -> str:
    """One artwork of the overview. With a single printing it leads straight to that card."""
    image, first = pictured(items, shares, tables, root), items[0]
    path = artwork_path(group) if len(items) > 1 else f"cards/{first['itemId']}/"
    body = tile_body(image, first["cardName"], [tables["artworks"][group]["artist"], facts[first["itemId"]]["Release"],
                                                *coverage(items, tables), picture_note(image)],
                     printed_names(first, facts[first["itemId"]]))
    return f'<li><a href="{UP}{path}">{body}</a></li>'


def printing_tiles(items: list[dict], facts: dict, shares: dict, tables: dict, root: Path) -> dict[str, str]:
    """Every printing as a tile: language, set with number, then edition, finish and markings."""
    lines = {item["itemId"]: (facts[item["itemId"]]["Language"],
                              joined(facts[item["itemId"]].get("Set"), printed_number(item), by=" "),
                              joined(*printing_words(item)) or "Finish pending") for item in items}
    alike = {item_id: joined(*texts) for item_id, texts in lines.items()}
    apart, tiles = told_apart(alike, facts), {}
    for item in items:
        item_id = item["itemId"]
        language, place, words = lines[item_id]
        image = card_image(item, shares.get(item_id), tables, root)
        extra = apart[item_id].removeprefix(alike[item_id]).removeprefix(" · ")
        body = tile_body(image, language, [place, joined(words, extra), picture_note(image)],
                         printed_names(item, facts[item_id]) | {place})
        tiles[item_id] = f'<li><a href="{UP}cards/{item_id}/">{body}</a></li>'
    return tiles


def fact_list(group: str, items: list[dict], facts: dict, tables: dict) -> str:
    first = facts[items[0]["itemId"]]
    released = [facts[item["itemId"]]["Release"] for item in items if facts[item["itemId"]]["Release"] != "Undated"]
    rows = [("First printing", link(f"{UP}cards/{items[0]['itemId']}/", joined(first["Release"], first["Language"]))),
            ("Latest release", escape(released[-1]) if len(set(released)) > 1 else ""),
            ("Printings", str(len(items))),
            ("Cameo", "Snorlax appears in the illustration" if tables["artworks"][group]["cameo"] else ""),
            ("Languages", escape(", ".join(languages(items, tables))))]
    return '<dl id="card-facts" class="origin-facts">' + "".join(f"<div><dt>{label}</dt><dd>{value}</dd></div>" for label, value in rows if value) + "</dl>"


def filled(template: Template, title: str, text: str, path: str, content: str, trail: list[tuple[str, str]]) -> str:
    url = ASSET_BASE_URL + path
    return fill(template, artwork_path(), exact=path == artwork_path(), title=escape(title), tab_title=escape(cut(title)), description=escape(text), url=url, content=content,
                               meta=preview_meta("", title) + "\n" + breadcrumbs([("Snoredex", ASSET_BASE_URL), *trail, (title, url)]))


def origin_html(origin: str, first: dict) -> str:
    """"by <artist>, first in <set>" with both names left as printed when a browser translates the page (#1797)."""
    text = escape(origin)
    for before, name in (("by ", first.get("Artist")), ("first in ", first.get("Set"))):
        if name:
            text = text.replace(before + escape(name), f'{before}<span translate="no">{escape(name)}</span>', 1)
    return text


def artwork_page(template: Template, group: str, items: list[dict], origin: str, facts: dict, shares: dict, tables: dict,
                 root: Path) -> str:
    name = items[0]["cardName"]
    names = set().union(*(printed_names(item, facts[item["itemId"]]) for item in items))
    first = facts[items[0]["itemId"]]
    tiles = printing_tiles(items, facts, shares, tables, root)
    days = "".join(f'<h3>{escape(day)}</h3><ul class="tiles">{"".join(tiles[item["itemId"]] for item in released)}</ul>'
                   for day, released in groupby(items, key=lambda item: facts[item["itemId"]]["Release"]))
    text = f"Every documented printing of this Pokémon card artwork, oldest first: {', '.join(coverage(items, tables))}."
    content = (f'<div class="stage">{trail(artwork_path(), "All artworks")}<div id="card-content">{figure_html(pictured(items, shares, tables, root), name, names)}<div class="card-info">'
               f'<h1><span class="name" translate="no">{escape(name)}</span> <span class="origin">{origin_html(origin.removeprefix(name).strip(), first)}</span></h1>'
               f'{fact_list(group, items, facts, tables)}</div></div></div>'
               '<div class="card-more"><section id="printings" class="dated"><h2>All printings with this artwork, oldest first</h2>'
               "<p>A language that is missing here has no evidence yet; that does not mean it does not exist.</p>"
               f"{days}</section></div>")
    return filled(template, origin, f"{origin}. {text}", artwork_path(group), content, [("Artworks", ASSET_BASE_URL + artwork_path())])


def overview_page(template: Template, groups: dict, facts: dict, shares: dict, tables: dict, root: Path) -> str:
    tiles = {False: [], True: []}
    for group, items in groups.items():
        tiles[tables["artworks"][group]["cameo"]].append(artwork_tile(group, items, facts, shares, tables, root))
    text = (f"{sum(map(len, groups.values())):,} documented printings show {len(groups)} different artworks: {len(tiles[False])} of "
            f"Snorlax cards and {len(tiles[True])} cameos on other cards.")
    intro = page_intro(HEADING, f'<p id="artwork-summary">{text} Each artwork appears once, dated by its first documented printing.</p>')
    content = "".join((intro, '<div class="card-more">', section("snorlax-cards", "Snorlax cards", tiles[False], "tiles"),
                       section("cameos", "Cameos: Snorlax on other cards", tiles[True], "tiles"), "</div>"))
    return filled(template, HEADING, text, artwork_path(), content, []).replace(UP, "../")  # this page is one level deep


def render_artwork_pages(root: Path, model: dict | None = None) -> dict[str, str]:
    """The overview, and a page for every artwork that more than one verified printing shows."""
    model, shares = model or load(), read_social(root)
    tables = page_tables(model)
    facts = {item["itemId"]: dict(card_facts(item, tables)) for cards in tables["sameArtwork"].values() for card in cards for item in card}
    groups = artwork_groups(tables, facts)
    titles = origins(groups, facts, tables)
    template = Template((root / "templates/card.html").read_text(encoding="utf-8"))
    pages = {artwork_path(group) + "index.html": artwork_page(template, group, items, titles[group], facts, shares, tables, root)
             for group, items in groups.items() if len(items) > 1}
    return pages | {artwork_path() + "index.html": overview_page(template, groups, facts, shares, tables, root)}

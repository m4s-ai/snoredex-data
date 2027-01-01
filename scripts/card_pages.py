"""The static page of every printing, and validation of the post links and aliases in data/social.json."""
from html import escape
from pathlib import Path
from string import Template
import json
import re
from urllib.parse import urlencode, urlsplit

from build import (ASSET_BASE_URL, CATALOGUE_FAMILY, CORRECTION_CONTACT, FINISH_LABEL, SPECIMEN_DIR, completeness,
                   correction_link, mark_values, printed_number)
from check import dump, load
from discovery import ABOUT_PATH, SHARE_IMAGE, SHARE_IMAGE_ALT, artwork_path, breadcrumbs, language_path
from image_size import image_size
from labels import SOCIAL_ICONS, display_date, display_value, kept_names, site_keys, site_kind, site_links
from owner_photo import owner_specimen
from page_titles import set_and_number, short_titles
from site_frame import COLLECTION, UP, fill

ROOT = Path(__file__).resolve().parents[1]
SOCIAL_FILE = "data/social.json"
ITEM_ID = re.compile(r"item-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
# the permalinks the uploader reports per platform (#646)
PLATFORM_URLS = {"instagramPosts": re.compile(r"https://www\.instagram\.com/(?:p|reel)/[\w-]+/", re.ASCII),
                 "facebookPosts": re.compile(r"https://www\.facebook\.com/[\w./?=&%-]+", re.ASCII),
                 "threadsPosts": re.compile(r"https://www\.threads\.(?:net|com)/@[\w.]+/post/[\w-]+/?", re.ASCII)}
PLATFORM_NAMES = {"instagramPosts": "Instagram", "facebookPosts": "Facebook", "threadsPosts": "Threads"}
SHORT_ALIAS = re.compile(r"[a-zA-Z0-9-]+")
SPECIMEN_ID = re.compile(r"SPEC-[0-9]{4,8}")
# Sources are listed by what they are (evidence.json names each provider's category), the most official first.
OFFICIAL, REFERENCE, OFFERS, FURTHER = "Official", "Databases and references", "Listings and photographs", "Further sources"
SOURCE_GROUPS = {"official-publisher": OFFICIAL, "licensee-distributor": OFFICIAL, "licensee-partner": OFFICIAL,
                 "retail-listing": OFFERS, "marketplace": OFFERS, "marketplace-photo": OFFERS}
OFFER_KINDS = ("listing", "auction", "post")
SHARED_HOSTS = ("cloudfront", "b-cdn", "akamaized")  # they serve many sites, so only the whole host names a provider
SOCIAL_FIELDS = {"itemId", "specimenId", "shortAlias", "postCorners", "carousel", "toneTarget", *PLATFORM_URLS}


def checked_posts(links, used: set, pattern: re.Pattern) -> None:
    if not isinstance(links, list) or any(not isinstance(url, str) or not pattern.fullmatch(url) for url in links):
        raise ValueError("Invalid post permalink")
    if used.intersection(links) or len(set(links)) != len(links):
        raise ValueError("Duplicate post permalink")
    used.update(links)


def checked_carousel(slides, item_id: str) -> None:
    """Further own photos after the cover, in order, each with its corners and its own alt text (#646)."""
    if slides is None:
        return
    if not isinstance(slides, list) or not 1 <= len(slides) <= 19:
        raise ValueError(f"Invalid carousel: {item_id}")
    for slide in slides:
        if not valid_slide(slide):
            raise ValueError(f"Invalid carousel slide: {item_id}")
        checked_corners(slide.get("postCorners"), item_id)


def valid_slide(slide) -> bool:
    return (isinstance(slide, dict) and slide.keys() <= {"specimenId", "postCorners", "altText"}
            and isinstance(slide.get("specimenId"), str) and bool(SPECIMEN_ID.fullmatch(slide["specimenId"]))
            and isinstance(slide.get("altText"), str) and 0 < len(slide["altText"].strip()) <= 1000)


def checked_alias(alias, aliases: set) -> None:
    if alias is None:
        return
    if not isinstance(alias, str) or not SHORT_ALIAS.fullmatch(alias) or alias in aliases:
        raise ValueError(f"Invalid or duplicate short alias: {alias}")
    aliases.add(alias)


def checked_corners(corners, item_id: str) -> None:
    """The post cover's card corners: four [x, y] pixel pairs of the upright original, clockwise from top left."""
    if corners is None:
        return
    if not (isinstance(corners, list) and len(corners) == 4 and all(
            isinstance(pair, list) and len(pair) == 2 and all(type(v) is int and v >= 0 for v in pair)
            for pair in corners)):
        raise ValueError(f"Invalid post corners: {item_id}")


def checked_tone(target, item_id: str) -> None:
    """The cover's tone target as intake chose it: black point, white point and saturation, each 0 to 1."""
    if target is None:
        return
    if not (isinstance(target, list) and len(target) == 3 and all(
            type(v) in (int, float) and 0 <= v <= 1 for v in target) and target[0] < target[1]):
        raise ValueError(f"Invalid tone target: {item_id}")


def write_social(root: Path, rows) -> None:
    """Replace the shares in data/social.json, one record per line and in one step: a crash leaves the old
    or the new file."""
    path = root / SOCIAL_FILE
    document = dict(json.loads(path.read_text(encoding="utf-8")), shares=list(rows))
    pending = path.with_name(path.name + ".tmp")
    pending.write_text(dump(document), encoding="utf-8", newline="\n")
    pending.replace(path)


def read_social(root: Path) -> dict:
    rows = json.loads((root / SOCIAL_FILE).read_text(encoding="utf-8"))["shares"]
    items, aliases, posts = {}, set(), set()
    for row in rows:
        if not isinstance(row, dict) or row.keys() - SOCIAL_FIELDS or "instagramPosts" not in row:
            raise ValueError("Unexpected social fields")
        item_id = row["itemId"]
        if not ITEM_ID.fullmatch(item_id) or item_id in items:
            raise ValueError(f"Invalid or duplicate social item: {item_id}")
        checked_corners(row.get("postCorners"), item_id)
        checked_tone(row.get("toneTarget"), item_id)
        checked_carousel(row.get("carousel"), item_id)
        for field, pattern in PLATFORM_URLS.items():
            checked_posts(row.get(field, []), posts, pattern)
        checked_alias(row.get("shortAlias"), aliases)
        items[item_id] = row
    return items


def joined(*parts, by: str = " · ") -> str:
    return by.join(filter(None, parts))


def link(href: str, label: str) -> str:
    return f'<a href="{escape(href)}">{escape(label)}</a>'


def section(anchor: str, title: str, items: list[str], classes: str = "", after: str = "") -> str:
    """A titled list of ready HTML items and what follows it, or nothing at all when there are none."""
    listed = f' class="{classes}"' if classes else ""
    return (f'<section id="{anchor}"><h2>{title}</h2><ul{listed}>' + "".join(items) + f"</ul>{after}</section>") if items else ""


def post_items(row: dict) -> list[str]:
    """A post link shows the platform's glyph; its accessible name and tooltip stay "Instagram post 1"."""
    items = []
    for field, platform in PLATFORM_NAMES.items():
        for number, url in enumerate(row.get(field, []), start=1):
            name = f"{platform} post {number}"
            items.append(f'<li><a class="post-icon" href="{escape(url)}" title="{name}" aria-label="{name}">'
                         f'<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
                         f'<path d="{SOCIAL_ICONS[platform]}"/></svg></a></li>')
    return items


def approved_preview(root: Path, model: dict, row: dict, photos: dict) -> str:
    specimen, printing = owner_specimen(model, row["specimenId"])
    asset = photos.get(SPECIMEN_DIR + specimen["photograph"])
    if printing["itemId"] != row["itemId"] or not asset or asset["imageScope"] != "exact-printing":
        raise ValueError(f"{row['itemId']}: requires a matching exact owner photo")
    preview = asset["preview"]
    if not preview or asset["sha256"] != specimen["photographSha256"] or not (root / preview).is_file():
        raise ValueError(f"{row['itemId']}: own preview does not match its archived specimen")
    return preview


def own_preview(root: Path, model: dict, item: dict, photos: dict) -> str:
    """The preview of the item's own exact owner photo, or "" when its image is anything else."""
    asset = next((row for row in photos.values() if row["assetId"] == item.get("imageAssetId")), None)
    match = asset and re.fullmatch(re.escape(SPECIMEN_DIR) + r"(SPEC-\d+)\.\w+", asset["path"])
    if not match:
        return ""
    try:
        return approved_preview(root, model, {"itemId": item["itemId"], "specimenId": match[1]}, photos)
    except ValueError:
        return ""


def work_key(row: dict, tables: dict) -> tuple:
    """The same card in other languages, editions and finishes: one base set, one collector number, one card text.
    Japanese and other separately numbered releases keep their own set and are not mixed in."""
    local_set = tables["localSets"][tables["editions"][row["setEditionId"]]["localSetId"]]
    return local_set.get("baseSetCode"), row["collectorNumber"], row["workId"]


def language_of(row: dict, tables: dict) -> dict:
    return tables["languages"][tables["editions"][row["setEditionId"]]["localizationId"]]


def indexed(rows: list[dict], key: str) -> dict:
    return {row[key]: row for row in rows}


def provider_categories(providers: list[dict]) -> dict[str, str]:
    """Each provider's category by host and by site name, so that a site's image server counts as the site."""
    hosts = [(host, row["category"]) for row in providers for host in row.get("hosts", [])]
    names: dict[str, str] = {}
    for host, category in hosts:
        *_, name = site_keys(f"https://{host}/")[0]
        if name not in SHARED_HOSTS:
            names.setdefault(name, category)
    return names | dict(hosts)


def page_tables(model: dict) -> dict:
    """The model indexed for the card pages."""
    sets, images = model["sets"], model["images"]
    tables: dict = {"editions": indexed(sets["setEditions"], "setEditionId"),
              "localSets": indexed(sets["localSets"], "localSetId"),
              "languages": indexed(sets["localizations"], "localizationId"),
              "events": indexed(sets["releaseEvents"], "releaseEventId"),
              "codes": indexed(sets["setEditionCodes"], "setEditionId"),
              "photos": indexed(images["assets"], "path"), "assets": indexed(images["assets"], "assetId"),
              "gallery": indexed(images["galleryImages"], "itemId"),
              "artworks": indexed(images["artworks"], "artworkGroupId"),
              "evidence": indexed(model["evidence"]["printingEvidence"], "itemId"),
              "providers": provider_categories(model["evidence"]["providers"])}
    tables["siblings"] = sibling_groups(model["printings"]["printings"], tables)
    tables["sameArtwork"] = {}
    for group in tables["siblings"].values():
        for artwork in dict.fromkeys(row["artworkGroupId"] for row in group):
            tables["sameArtwork"].setdefault(artwork, []).append([row for row in group if row["artworkGroupId"] == artwork])
    return tables


def sibling_groups(printings: list[dict], tables: dict) -> dict[tuple, list[dict]]:
    """Each card's active verified printings: the owner's language order, then edition and finish."""
    groups = {}
    for row in printings:
        if row["active"] and row["itemKind"] == "verified-printing":
            groups.setdefault(work_key(row, tables), []).append(row)
    for group in groups.values():
        group.sort(key=lambda row: (language_of(row, tables)["displayOrder"], str(row["edition"]).casefold(),
                                    str(row["finish"])))
    return groups


def card_name(item: dict) -> str:
    """A local name that differs from the English one carries the English name with it (#1517)."""
    local = item["localCardName"]
    return f"{local} ({item['cardName']})" if local and local != item["cardName"] else item["cardName"]


def printing_words(item: dict) -> list[str | None]:
    """Edition, finish, foil pattern and markings: what tells the printings of one card and language apart."""
    return [item["edition"], display_value(item["finish"]), display_value(item["foilPattern"]),
            *mark_values(item, "text")]


def dated_by(item: dict, tables: dict) -> dict:
    """The record that dates a printing: its own where it has one, else its set's release event."""
    return item if "releaseDate" in item else tables["events"].get(
        tables["editions"][item["setEditionId"]]["releaseEventId"], {})


def card_facts(item: dict, tables: dict) -> list[tuple[str, str]]:
    """The documented facts as [label, value] pairs. Empty values are left out rather than shown as a dash."""
    edition = tables["editions"][item["setEditionId"]]
    local_set = tables["localSets"][edition["localSetId"]]
    code = (tables["codes"].get(item["setEditionId"]) or {}).get("printedSetCode") or local_set["localSetCode"]
    dated = dated_by(item, tables)
    verified = item["itemKind"] == "verified-printing"
    facts = [
        ("Set", local_set["localSetName"]), ("Code / number", joined(code, printed_number(item), by=" ")),
        ("Language", language_of(item, tables)["displayName"]),
        ("Release", display_date(dated.get("releaseDate"), dated.get("releaseDatePrecision"),
                                 bool(dated.get("releaseApproximate")))),
        ("Edition", item["edition"]), ("Finish", display_value(item["finish"])),
        ("Foil pattern", display_value(item["foilPattern"])), ("Rarity", (item.get("rarity") or {}).get("display")),
        ("Artist", tables["artworks"][item["artworkGroupId"]]["artist"]),
        ("Stamp / marking", ", ".join(mark_values(item, "text"))),
        ("Distribution", (item["distribution"] or {}).get("name")), ("Card size", display_value(item["cardSize"])),
        ("Evidence status", display_value(item["finishVerificationStatus"]) if verified else "Open research")]
    return [(label, value) for label, value in facts if value and value != "unknown"]


NAME_FACTS = ("Set", "Code / number", "Artist", "Stamp / marking", "Rarity", "Edition", "Finish", "Foil pattern")
NO_SYMBOL = "no printed rarity symbol"  # says something in words instead of naming a rarity


def printed_names(item: dict, facts: dict) -> set[str]:
    """Every name and collectors' term a line about this printing can hold; a browser's translation leaves them alone (#1797)."""
    marks = mark_values(item, "text")
    return {joined(card_name(item), printed_number(item), by=" "), item["cardName"], printed_number(item),
            *(facts[label] for label in NAME_FACTS if facts.get(label, NO_SYMBOL) != NO_SYMBOL), *marks,
            *(f"{mark} stamp" for mark in marks)}


def page_title(item: dict, facts: dict, extra: str | None = None) -> str:
    """Name and number first, then the set and what tells this printing from its siblings."""
    return joined(joined(card_name(item), printed_number(item), by=" "), facts.get("Set"), facts["Language"],
                  *printing_words(item), extra)


def distinct_titles(facts: dict, items: list[dict]) -> dict[str, str]:
    return told_apart({item["itemId"]: page_title(item, facts[item["itemId"]]) for item in items}, facts)


def told_apart(titles: dict[str, str], facts: dict) -> dict[str, str]:
    """The texts by printing. Where two read alike, both add the first detail that differs between them."""
    titles = dict(titles)
    for label in ("Distribution", "Card size", "Code / number", "Rarity", "Artist", "Release"):
        alike = {}
        for item_id, title in titles.items():
            alike.setdefault(title, []).append(item_id)
        for group in (ids for ids in alike.values() if len(ids) > 1):
            if len({facts[item_id].get(label) for item_id in group}) > 1:
                titles.update({item_id: joined(titles[item_id], facts[item_id].get(label)) for item_id in group})
    return titles


def title_parts(item: dict, facts: dict, title: str, own_code: str) -> dict[str, str | None]:
    """What a card page's title chooses from, with the English card name; the page itself names the local one too."""
    printed_code = facts.get("Code / number", "").split(" ")[0]
    return {
        "name": item["cardName"], "language": facts["Language"], "edition": item["edition"],
        **set_and_number(facts.get("Set"), printed_number(item) or "", printed_code, own_code),
        "finish": display_value(item["finish"]), "pattern": display_value(item["foilPattern"]),
        "marks": joined(*mark_values(item, "text")),
        "extra": title.removeprefix(page_title(item, facts)).removeprefix(" · "),
        "year": facts.get("Release", "").split(" ")[-1]}


def tab_titles(tables: dict, active: list[dict], facts: dict[str, dict], titles: dict[str, str]) -> dict[str, str]:
    parts = {}
    for item in active:
        item_id, local_set = item["itemId"], tables["localSets"][tables["editions"][item["setEditionId"]]["localSetId"]]
        parts[item_id] = title_parts(item, facts[item_id], titles[item_id], local_set["baseSetCode"])
    return short_titles(parts)


def page_description(item: dict, facts: dict, cameo: bool) -> str:
    """The printing, its release and its artist in a few sentences, from documented facts only."""
    printed = joined(facts["Language"], *printing_words(item), by=", ")
    named = joined(card_name(item), printed_number(item), by=" ")
    source = f" from {facts['Set']}" if "Set" in facts else ""
    released = "" if facts["Release"] == "Undated" else f" Released {facts['Release']}."
    artist = f" Illustrated by {facts['Artist']}." if "Artist" in facts else ""
    pictured = " Snorlax appears in the illustration." if cameo else ""
    return (f"{named}{source}: {printed}.{released}{artist}{pictured} "
            "Evidence, sources and other printings of this Pokémon card.")


def shared_photo(share: dict | None, prepared: dict, tables: dict) -> str:
    """The preview of the owner's exact photo a social row names, unless the prepared images already show it."""
    if not share:
        return ""
    prefix = f"{SPECIMEN_DIR}{share['specimenId']}."
    owner = next((row for path, row in tables["photos"].items()
                  if path.startswith(prefix) and row["imageScope"] == "exact-printing"), {})
    shown = (prepared.get("source"), prepared.get("scope")) == (owner.get("path"), "exact-printing")
    return "" if shown else owner.get("preview") or ""


def card_image(item: dict, share: dict | None, tables: dict, root: Path) -> dict | None:
    """What the page shows: the owner's exact photo a social row names, else the prepared images, else the asset."""
    prepared = tables["gallery"].get(item["itemId"], {})
    if owner := shared_photo(share, prepared, tables):
        return single_image(owner, True, root)
    if prepared.get("images"):
        return {"sizes": prepared["images"], "exact": prepared["scope"] == "exact-printing",
                "stamp": prepared.get("stamp")}
    asset = tables["assets"].get(item["imageAssetId"], {})
    path = asset.get("preview") or asset.get("path", "")
    return single_image(path, asset["imageScope"] == "exact-printing", root) if path.startswith("images/") else None


def single_image(path: str, exact: bool, root: Path) -> dict:
    width, height = image_size(root / path)
    return {"sizes": [{"path": path, "width": width, "height": height}], "exact": exact, "stamp": None}


def figure_html(image: dict | None, name: str, names: set[str]) -> str:
    """The card picture with its real proportions, so the facts keep their place while it loads (#1756)."""
    if not image:
        return '<figure><figcaption id="image-caption">Image unavailable</figcaption></figure>'
    largest, stamp = image["sizes"][-1], image["stamp"]
    srcset = ", ".join(f"{UP}{size['path']} {size['width']}w" for size in image["sizes"])
    label = f'<span id="image-stamp" class="image-stamp">{kept_names(stamp, names)}</span>' if stamp else ""
    caption = "" if image["exact"] else "Representative card image" + (f", stamped: {kept_names(stamp, names)}" if stamp else "")
    full = f"{UP}{escape(largest['path'])}"
    return (f'<figure><a href="{full}" title="Open the full-size image"><span class="stamped">'
            f'<img id="card-photo" src="{full}" srcset="{escape(srcset)}" sizes="(max-width: 36rem) 12.5rem, (max-width: 56rem) 16rem, 22rem" '
            f'width="{largest["width"]}" height="{largest["height"]}" fetchpriority="high" '
            f'alt="{escape("Card front: " + name)}">{label}</span></a>'
            f'<figcaption id="image-caption">{caption}</figcaption></figure>')


def card_shaped(image: dict) -> bool:
    """A picture near the 63:88 of a card; a cropped photograph does not stand for an artwork while another exists."""
    size = image["sizes"][-1]
    return 1.25 <= size["height"] / size["width"] <= 1.55


def tile_body(image: dict | None, first: str, rest: list[str], names: set[str]) -> str:
    """A small picture with its lines of text, the first one in bold; `names` stay as printed in a translation."""
    picture = '<span class="no-picture">No image yet</span>'
    if image:
        small = image["sizes"][0]
        stamp = f'<span class="image-stamp" aria-hidden="true">{kept_names(image["stamp"], names)}</span>' if image["stamp"] else ""
        picture = (f'<span class="stamped"><img loading="lazy" src="{UP}{escape(small["path"])}" width="{small["width"]}" '
                   f'height="{small["height"]}" alt="">{stamp}</span>')
    text = f"<strong>{kept_names(first, names)}</strong>" + "".join(
        f'<span class="sep"> · </span><span>{kept_names(line, names)}</span>' for line in rest if line)
    return f'<span class="picture">{picture}</span><span class="tile-text">{text}</span>'


def tile(row: dict, first: str, rest: str, tables: dict, root: Path, current: bool = False,
         share: dict | None = None) -> str:
    """Another printing as its small picture with two lines of text; the page's own one is marked, not linked."""
    body = tile_body(card_image(row, share, tables, root), first, [rest], printed_names(row, dict(card_facts(row, tables))))
    return (f'<li aria-current="page">{body}</li>' if current else f'<li><a href="{UP}cards/{row["itemId"]}/">{body}</a></li>')


def sibling_items(item: dict, tables: dict, root: Path) -> list[str]:
    group = tables["siblings"].get(work_key(item, tables), [])
    return [tile(row, language_of(row, tables)["displayName"], joined(*printing_words(row)), tables, root,
                 row["itemId"] == item["itemId"]) for row in group] if len(group) > 1 else []


def artwork_items(item: dict, tables: dict, root: Path) -> list[str]:
    """The other cards with this artwork, oldest first: one tile a card, in this page's language where it exists."""
    own, language = work_key(item, tables), language_of(item, tables)
    others = [next((row for row in group if language_of(row, tables) is language), group[0])
              for group in tables["sameArtwork"].get(item["artworkGroupId"], []) if work_key(group[0], tables) != own]
    others.sort(key=lambda row: (dated_by(row, tables).get("releaseDate") or "9999", row["itemId"]))
    items = []
    for row in others:
        facts = dict(card_facts(row, tables))
        items.append(tile(row, facts.get("Set") or row["cardName"], joined(printed_number(row), facts["Language"]), tables, root))
    return items


def artwork_section(item: dict, tables: dict, root: Path) -> str:
    """The other cards with this artwork and the way to its page (#1795), which exists from two printings on."""
    group, tiles = item["artworkGroupId"], artwork_items(item, tables, root)
    number = sum(map(len, tables["sameArtwork"].get(group, [])))
    if number < 2:
        return ""
    way = f'<p class="artwork-link">{link(UP + artwork_path(group), f"All {number} printings with this artwork, oldest first")}</p>'
    return (section("card-artwork", "Same artwork on other cards", tiles, "tiles", way)
            or f'<section id="card-artwork"><h2>Artwork</h2>{way}</section>')


def preview_meta(preview: str, name: str) -> str:
    """The share preview: the printing's own exact owner photo, else the site's neutral graphic. Another
    printing's picture never stands in (#1755)."""
    image, alt = (preview, "Card front: " + name) if preview else (SHARE_IMAGE, SHARE_IMAGE_ALT)
    return (f'<meta property="og:image" content="{escape(ASSET_BASE_URL + image)}">\n'
            f'<meta property="og:image:alt" content="{escape(alt)}">\n'
            '<meta name="twitter:card" content="summary_large_image">')


def copy_button(text: str, label: str, name: str = "") -> str:
    """A button that copies `text` (#1794). It works by script only, so site/copy.js shows it."""
    named = f' aria-label="{escape(name)}"' if name else ""
    return f'<button type="button" class="copy" data-copy-text="{escape(text)}" title="{escape(text)}"{named} hidden>{escape(label)}</button>'


def search_term(item: dict, facts: dict) -> str:
    """What finds this card in a shop or marketplace: the printed name with the number, else with the set."""
    return joined(item["localCardName"] or item["cardName"], printed_number(item) or facts.get("Set"), by=" ")


def fact_html(label: str, value: str, names: set[str], extra: str = "") -> str:
    shown = link(UP + language_path(value), value) if label == "Language" else escape(value)
    status = f' data-status="{escape(value.lower())}"' if label == "Evidence status" else ""
    kept = ' translate="no"' if value in names else ""
    word = ' translate="no"' if label in ("Set", "Finish") else ""  # translations take both for verbs (#1797)
    return f"<div{status}><dt{word}>{escape(label)}</dt><dd{kept}>{shown}</dd>{extra}</div>"


def collection_filters(item: dict, language: str) -> list[tuple[str, dict]]:
    """Language, finish and foil pattern in words, each with the collection view that shows its printings.
    The table files a technical finish such as Mirror Holo under its family, so only the search finds it alone."""
    finish, pattern = item["finish"], item["foilPattern"]
    filters = [(language, {"language": language}),
               (display_value(finish), {"finish" if finish in FINISH_LABEL else "q": finish}),
               (display_value(pattern), {"pattern": pattern})]
    return [(text, query) for text, query in filters if text]


def heading_html(item: dict, language: str) -> str:
    """The name large, with the English one behind a local one, then what the printing is as links into the
    collection. The number stands in the facts only: no view belongs to it (owner, 2026-12-28)."""
    local, _, english = card_name(item).partition(f" ({item['cardName']})") if item["localCardName"] else (item["cardName"], "", "")
    named = f'{escape(local)} <span class="english-name">({escape(item["cardName"])})</span>' if local != item["cardName"] else escape(local)
    labels = "".join(f'<span class="sep"> · </span><a class="label" href="{UP}?{escape(urlencode(query))}#collection"'
                     + (f' data-finish="{escape(item["finish"])}"' if query.keys() & {"finish", "q"} else "")
                     + ("" if "language" in query else ' translate="no"') + f">{escape(text)}</a>" for text, query in collection_filters(item, language))
    return f'<h1><span class="name" translate="no">{named}</span>{labels}</h1>'


def source_group(url: str, tables: dict) -> str:
    """Official, reference, offer or neither: by the kind of page first, then by the provider's category."""
    if site_kind(url) in OFFER_KINDS:
        return OFFERS
    keys = site_keys(url)[0]
    category = tables["providers"].get(urlsplit(url).hostname) or tables["providers"].get(keys[-1])
    if category and (not keys[-1].startswith("github") or "github/cardcorpus" in keys):  # GitHub hosts others' files too
        return SOURCE_GROUPS.get(category, REFERENCE)
    return OFFERS if site_kind(url) == "image" else REFERENCE if site_kind(url) == "product page" else FURTHER


def sources_html(item: dict, tables: dict) -> str:
    """The sources by kind; the one that states the release date says so."""
    evidence = tables["evidence"].get(item["itemId"], {})
    dated = (evidence.get("dateSource") or {}).get("url")
    groups = {name: [] for name in (OFFICIAL, REFERENCE, OFFERS, FURTHER)}
    for label, url in site_links([url for url in evidence.get("sourceLinks", []) if url.startswith(("https://", "http://"))]):
        note = " <small>states the release date</small>" if url == dated else ""
        groups[source_group(url, tables)].append(f"<li>{link(url, label)}{note}</li>")
    listed = "".join(f"<div><h3>{name}</h3><ul>{''.join(items)}</ul></div>" for name, items in groups.items() if items)
    return f'<section id="card-evidence"><h2>Sources</h2><div class="source-groups">{listed}</div></section>' if listed else ""


def correction_message(item: dict, facts: dict) -> str:
    """What a reader without a GitHub account sends: which printing it is, then the open questions."""
    place = joined(facts.get("Set"), facts["Code / number"], by=" ")
    return "\n".join(("Snoredex correction", joined(item["cardName"], place, facts["Language"], *printing_words(item)),
                      f"{ASSET_BASE_URL}cards/{item['itemId']}/", "What is wrong:", "Source or photo:",
                      "May Snoredex show your photo (yes/no):"))


def correction_html(item: dict, facts: dict, tables: dict) -> str:
    """Both ways to report a mistake on this printing, with and without a GitHub account (#1792)."""
    local_set = tables["localSets"][tables["editions"][item["setEditionId"]]["localSetId"]]
    form = correction_link(dict(item, localSetCode=local_set["localSetCode"], localSetName=local_set["localSetName"],
                                finishFamily=CATALOGUE_FAMILY.get(item["finish"]), completenessStatus=completeness(item)))
    return ('<section id="card-correction"><h2>Found a mistake?</h2>'
            "<p>A photo of the card or a link to a source helps most. Without either, a report is only a hint.</p>"
            '<div class="report-ways"><div><h3>With a GitHub account</h3>'
            f'<p><a class="correction-link" href="{escape(form)}">Report on GitHub</a>. The form already names this card.</p></div>'
            "<div><h3>Without a GitHub account</h3>"
            "<p>Copy these details and send them with your photo as a direct message to "
            f'<a href="{CORRECTION_CONTACT}">@SnoreDex on Instagram</a>.</p>'
            f'<pre id="correction-text" class="copy-text" translate="no">{escape(correction_message(item, facts))}</pre>'
            '<p class="copy-line"><button type="button" class="ghost" data-copy="correction-text" hidden>Copy card details</button>'
            ' <span role="status"></span></p>'
            "<p>The facts you report may be recorded in our public GitHub repository. Your name, profile and message "
            "are not, and your photo is published only if you agree.</p>"
            "</div></div></section>")


def card_page(template: Template, item: dict, share: dict | None, preview: str, titles: tuple[str, str], facts: dict,
              tables: dict, root: Path) -> str:
    (title, tab_title), names = titles, printed_names(item, facts)
    details = [text for text in (printed_number(item), facts["Language"], display_value(item["finish"]),
                                 display_value(item["foilPattern"])) if text]
    heading = joined(card_name(item), *details)
    copy = f'<dd>{copy_button(search_term(item, facts), "Copy search term")}</dd>'
    content = "".join((
        '<div class="stage">', BACK, '<div id="card-content">', figure_html(card_image(item, share, tables, root), card_name(item), names),
        '<div class="card-info">', heading_html(item, facts["Language"]), '<dl id="card-facts">',
        *(fact_html(label, value, names, copy if label == "Code / number" else "") for label, value in facts.items()), "</dl>",
        section("card-posts", "Published posts", post_items(share or {})), "</div></div></div>",
        '<div class="card-more">',
        section("card-siblings", "Other printings of this card", sibling_items(item, tables, root), "tiles"),
        artwork_section(item, tables, root),
        sources_html(item, tables), correction_html(item, facts, tables), "</div>"))
    cameo = tables["artworks"][item["artworkGroupId"]]["cameo"]
    url = f"{ASSET_BASE_URL}cards/{item['itemId']}/"
    meta = preview_meta(preview, heading) + "\n" + breadcrumbs(
        [("Snoredex", ASSET_BASE_URL), (facts["Language"], ASSET_BASE_URL + language_path(facts["Language"])), (title, url)])
    page = fill(
        template, COLLECTION,
        title=escape(title), tab_title=escape(tab_title), description=escape(page_description(item, facts, cameo)),
        url=url, meta=meta, content=content)
    # The section right above the footer has this card's own ways to report.
    return page.replace(f'<p>Found a mistake? <a href="{UP}{ABOUT_PATH}#contribute">Help correct this page</a></p>\n', "")


def trail(path: str, label: str, anchor: str = "") -> str:
    """The way one step up, above the heading of every page that has one."""
    return f'<p class="trail"><a{anchor} href="{UP}{path}">← {label}</a></p>'


# site/card.js points it at the filtered view the reader came from.
BACK = trail(COLLECTION, "Back to collection", ' id="back-to-collection"')


def page_intro(heading: str, text: str, up: str = "") -> str:
    """The head of a page that shows no single card; `up` is its trail."""
    return f'<div class="page-intro">{up}<h1>{escape(heading)}</h1>{text}</div>'


def retired_page(template: Template, item_id: str) -> str:
    """A retired printing keeps its address for old links and stays out of search results (#1753)."""
    gone = "This printing is no longer in the active collection."
    return fill(template, COLLECTION, title="Retired printing", tab_title="Retired printing · Snoredex",
                               description=gone,
                               url=ASSET_BASE_URL + f"cards/{item_id}/",
                               meta='<meta name="robots" content="noindex">', content=page_intro("Retired printing", f'<p id="card-status">{gone}</p>', BACK))


def render_pages(root: Path = ROOT, model: dict | None = None) -> dict[str, str]:
    """A static page for every printing: built from the data, never added one by one (owner, 2026-11-23).

    The preview image is the printing's own exact owner photo; a social row must have one."""
    rows, model = read_social(root), model or load()
    printings = {row["itemId"]: row for row in model["printings"]["printings"]}
    if unknown := rows.keys() - printings.keys():
        raise ValueError(f"social rows name unknown printings: {sorted(unknown)}")
    tables = page_tables(model)
    active = [item for item in printings.values() if item["active"]]
    facts = {item["itemId"]: dict(card_facts(item, tables)) for item in active}
    titles = distinct_titles(facts, active)
    short = tab_titles(tables, active, facts, titles)
    template = Template((root / "templates/card.html").read_text(encoding="utf-8"))
    pages = {}
    for item_id, item in printings.items():
        if not item["active"]:
            page = retired_page(template, item_id)
        else:
            share = rows.get(item_id)
            preview = (approved_preview(root, model, share, tables["photos"]) if share
                       else own_preview(root, model, item, tables["photos"]))
            page = card_page(template, item, share, preview, (titles[item_id], short[item_id]), facts[item_id], tables, root)
        pages[f"cards/{item_id}/index.html"] = page
    return pages

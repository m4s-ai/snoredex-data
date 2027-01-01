"""What search engines read about the site: the sitemap, robots.txt and the structured data (#1750, #1754)."""
from html import escape
import json
import re

SHARE_IMAGE = "share-preview.png"  # the project's own graphic, 1200 x 630: it shows no card and no artwork (#1755)
SHARE_IMAGE_ALT = "Snoredex: documented Snorlax TCG printings"
DATA_LICENCE = "https://creativecommons.org/licenses/by-nc-sa/4.0/"
DOWNLOADS = (("collector_catalogue.json", "application/json", "Catalogue as JSON"),
             ("snoredex.sqlite", "application/vnd.sqlite3", "Catalogue as an SQLite database"))
NEWS_PATH, FEED_PATH = "new/", "feed.xml"  # what's new (#1790), as a page and as an Atom feed
LANGUAGES_PATH = "languages/"  # the overview pages' own index
ABOUT_PATH = "about/"  # how to read the data, its exports, sources and licence, and how to correct it
NAMES_PATH = "names/"  # what Snorlax is called in every language (#1794)
CANONICAL = re.compile(r'<link rel="canonical" href="([^"]+)">')
NOINDEX = '<meta name="robots" content="noindex">'


def language_path(name: str) -> str:
    """A language's overview page (#1760): "Spanish (Latin America)" is languages/spanish-latin-america/."""
    return f"{LANGUAGES_PATH}{re.sub(r'[^a-z]+', '-', name.lower()).strip('-')}/"


def artwork_path(group: str = "") -> str:
    """The overview by artwork (#1795), or one artwork's own page. A renamed group needs a redirect page."""
    return f"artworks/{group}/" if group else "artworks/"


def feed_link(up: str = "") -> str:
    """The head link by which a browser or feed reader finds the feed; `up` leads from the page to the site root."""
    return f'<link rel="alternate" type="application/atom+xml" title="Snoredex: what\'s new" href="{up}{FEED_PATH}">'


def json_ld(record: dict) -> str:
    text = json.dumps({"@context": "https://schema.org"} | record, ensure_ascii=False, separators=(",", ":"))
    text = text.replace("</", "<\\/")
    return f'<script type="application/ld+json">{text}</script>'


def dataset(site: str, repository: str, description: str, as_of: str, licensor: str, contact: str) -> str:
    """The catalogue as a schema.org Dataset. The licence covers the project's own data work only."""
    return json_ld({
        "@type": "Dataset", "name": "Snoredex: documented Snorlax TCG printings", "alternateName": "Snoredex",
        "description": description + " Card artwork, card images, names and other third-party material are not"
                                     " covered by the licence.",
        "url": site, "sameAs": repository, "image": site + SHARE_IMAGE,
        "keywords": ["Snorlax", "Pokémon Trading Card Game", "card printings", "card finishes", "card languages"],
        "license": DATA_LICENCE, "usageInfo": repository + "/blob/main/LICENSE.md", "isAccessibleForFree": True,
        "creator": {"@type": "Organization", "name": licensor, "url": contact},
        "version": as_of, "dateModified": as_of,
        "distribution": [{"@type": "DataDownload", "name": name, "encodingFormat": kind, "contentUrl": site + path}
                         for path, kind, name in DOWNLOADS]})


def breadcrumbs(steps: list[tuple[str, str]]) -> str:
    """The page's place in the site, from the collection down: (name, address) pairs."""
    return json_ld({"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": position, "name": name, "item": address}
        for position, (name, address) in enumerate(steps, start=1)]})


def sitemap(texts: list[str]) -> str:
    """Every given page that is its own canonical and indexable. No lastmod: the build knows no true change date."""
    addresses = [match[1] for text in texts if NOINDEX not in text and (match := CANONICAL.search(text))]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"<url><loc>{address}</loc></url>\n" for address in addresses) + "</urlset>\n")


def robots(site: str) -> str:
    return f"User-agent: *\nAllow: /\n\nSitemap: {escape(site)}sitemap.xml\n"

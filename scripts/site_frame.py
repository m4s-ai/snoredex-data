"""What every page shares: the bar with the one menu at the top, and the links at the foot."""
from string import Template

from discovery import ABOUT_PATH, FEED_PATH, LANGUAGES_PATH, NAMES_PATH, NEWS_PATH, artwork_path

UP = "../../"  # from a page two levels deep, such as cards/<itemId>/, to the site's root
COLLECTION = "#collection"
# The one menu, in this order on every page (owner request, 2027-01-01). Each entry leads to a page of its own.
MENU = ((COLLECTION, "Collection"), (artwork_path(), "Artworks"), (LANGUAGES_PATH, "Languages"),
        (NEWS_PATH, "What's new"), (ABOUT_PATH, "About"))
FOOT = ((NAMES_PATH, "Snorlax names"), (ABOUT_PATH + "#methodology", "Data exports"), (ABOUT_PATH + "#sources", "Sources"),
        (ABOUT_PATH + "#license", "License"), (FEED_PATH, "Feed (Atom)"))
MARK = '<span class="mark" aria-hidden="true">Zz</span>Snoredex'


def menu(up: str, current: str = "", exact: bool = False) -> str:
    """The menu with the reader's place in it: the page itself, or the section that holds the page."""
    state = f' aria-current="{"page" if exact else "true"}"'
    links = (f'<a{" id=\"menu-collection\"" if path == COLLECTION else ""} href="{up}{path}"{state if path == current else ""}>{label}</a>'
             for path, label in MENU)
    return f'<nav class="site-menu" aria-label="Main">{"".join(links)}</nav>'


def bar(up: str, current: str = "", exact: bool = False) -> str:
    return f'<header class="site-bar"><a class="wordmark brand" href="{up}">{MARK}</a>{menu(up, current, exact)}</header>'


def foot_links(up: str) -> str:
    return '<nav class="foot-links" aria-label="More">' + "".join(f'<a href="{up}{path}">{label}</a>' for path, label in FOOT) + "</nav>"


def fill(template: Template, current: str = "", exact: bool = False, **slots: str) -> str:
    """templates/card.html with its frame. `current` is the menu entry the page belongs to."""
    return template.substitute(slots, bar=bar(UP, current, exact), foot_links=foot_links(UP))

"""The <title> of a card page: what collectors search for, and what makes the printing unlike every other one."""
from collections import Counter
from itertools import combinations

TITLE_LENGTH = 70  # Bing Webmaster Tools reports longer titles; its first site scan flagged pages from 71 characters
IF_NEEDED = ("marks", "pattern", "extra")  # named only where another printing would read the same without them
# Where the title is too long, the set's name gives way to its short form, then the number loses its total, and at
# last the year stands in for a long detail.
ADDED = [some for size in range(len(IF_NEEDED) + 1) for some in combinations(IF_NEEDED, size)]
FORMS = [(place, added) for extras in (ADDED, [("marks", "year"), ("year",)])
         for place in ("full", "brief", "least") for added in extras]

NUMERALS = ("Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten")


def product_names(name: str) -> tuple[str, str]:
    """A set's name as collectors write it, and a shorter one: "Prize Pack Series 8" and "Prize Pack 8"."""
    if name.startswith("Play! Pokémon Prize Pack Series "):
        series = name.rsplit(" ", 1)[1]
        number = NUMERALS.index(series) if series in NUMERALS else series
        return f"Prize Pack Series {number}", f"Prize Pack {number}"
    return (f"World Championships Deck {name[4:]}", name) if name.startswith("WCD ") else (name, name)


def set_and_number(name: str | None, number: str, printed: str, own: str) -> dict[str, str]:
    """The number with the set in full, and in brief: the printed code says enough only where it is the set's own.
    A reprint in a Prize Pack or a championship deck carries the original set's code, so its product stays named."""
    code = printed if printed.casefold().startswith(own.casefold()) else ""
    long, short = product_names(name or "")
    coded = number if number.casefold().startswith(code.casefold()) else f"{code} {number}".strip()
    full = " · ".join(text for text in (number, long) if text)
    brief = coded if code else " · ".join(text for text in (number, short) if text)
    return {"full": full if long else coded, "brief": brief, "least": brief.replace(number, number.split("/")[0])}


def written(parts: dict, form: tuple) -> str:
    """The card with its number and set, then language, edition and finish, then what sets the printing apart."""
    place, added = form
    details = ("language", "edition", "finish", *(part for part in ("pattern", "marks", "extra", "year") if part in added))
    return " · ".join(text for text in (f"{parts['name']} {parts[place]}".strip(), *(parts[part] for part in details)) if text)


def without_lone_unlimited(parts: dict[str, dict]) -> dict[str, dict]:
    """Unlimited says something only about a card that is documented in a First Edition as well."""
    editions = {}
    for own in parts.values():
        editions.setdefault((own["name"], own["full"], own["language"]), set()).add(own["edition"])
    return {page: dict(own, edition=None)
            if editions[own["name"], own["full"], own["language"]] == {"Unlimited"} else own
            for page, own in parts.items()}


def cut(title: str) -> str:
    """The last resort: whole words up to the limit."""
    return title if len(title) <= TITLE_LENGTH else title[:TITLE_LENGTH - 1].rsplit(" ", 1)[0].rstrip(" ·") + "…"


def short_titles(parts: dict[str, dict]) -> dict[str, str]:
    """Every page's title: the first form that fits and in which no other printing reads the same."""
    parts = without_lone_unlimited(parts)
    texts = [{page: written(own, form) for page, own in parts.items()} for form in FORMS]
    counts, titles, taken = [Counter(each.values()) for each in texts], {}, set()
    for page, own in parts.items():
        fitting = (each[page] for each, alike in zip(texts, counts)
                   if len(each[page]) <= TITLE_LENGTH and alike[each[page]] == 1 and each[page] not in taken)
        titles[page] = next(fitting, None) or cut(written(own, ("least", IF_NEEDED)))
        taken.add(titles[page])
    return titles

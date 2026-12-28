"""The <title> of a card page: what collectors search for, and what makes the printing unlike every other one."""
from collections import Counter
from itertools import combinations

TITLE_LENGTH = 70  # Bing Webmaster Tools reports longer titles; its first site scan flagged pages from 71 characters
ALWAYS = ("language", "edition", "finish")
IF_NEEDED = ("marks", "pattern", "extra")  # named only where another printing would read the same without them
PLACES = (("name", "number", "set"), ("name", "code"), ("english", "number", "set"), ("english", "code"))


def forms() -> list[tuple]:
    """The parts a title may consist of, the best first: as few details as possible, then the set's code for its name
    and the English card name alone where that is too long. Last, the year replaces a long text, or the finish goes."""
    needed = [some for size in range(len(IF_NEEDED) + 1) for some in combinations(IF_NEEDED, size)]
    choices = [(ALWAYS, some) for some in needed] + [(ALWAYS, ("marks", "year")), (ALWAYS, ("year",))]
    shorter = [(ALWAYS[:2], some) for some in needed]
    return [(place, (*always, *(part for part in ("pattern", "marks", "extra", "year") if part in some)))
            for group in (choices, shorter) for place in PLACES for always, some in group]


def written(parts: dict, form: tuple) -> str:
    """Name and number are one phrase; the set and the details follow it."""
    place, details = form
    phrase = " ".join(parts[part] for part in place if part != "set" and parts[part])
    return " · ".join(text for text in (phrase, *(parts[part] for part in (*place, *details)
                                                  if part == "set" or part in details)) if text)


def cut(title: str) -> str:
    """The last resort: whole words up to the limit."""
    return title if len(title) <= TITLE_LENGTH else title[:TITLE_LENGTH - 1].rsplit(" ", 1)[0].rstrip(" ·") + "…"


def without_plain_finish(parts: dict[str, dict]) -> dict[str, dict]:
    """Non-Holo says something only about a card that is documented in another finish as well."""
    card = {page: written(own, (PLACES[0], ALWAYS[:2])) for page, own in parts.items()}
    printings = Counter(card.values())
    return {page: dict(own, finish="") if own["finish"] == "Non-Holo" and printings[card[page]] == 1 else own
            for page, own in parts.items()}


def short_titles(parts: dict[str, dict]) -> dict[str, str]:
    """Every page's title: the first form that fits and in which no other printing reads the same."""
    parts = without_plain_finish(parts)
    texts = [{page: written(own, form) for page, own in parts.items()} for form in forms()]
    counts, titles, taken = [Counter(each.values()) for each in texts], {}, set()
    for page, own in parts.items():
        fitting = (each[page] for each, alike in zip(texts, counts)
                   if len(each[page]) <= TITLE_LENGTH and alike[each[page]] == 1 and each[page] not in taken)
        titles[page] = next(fitting, None) or cut(written(own, (PLACES[-1], (*ALWAYS[:2], *IF_NEEDED))))
        taken.add(titles[page])
    return titles

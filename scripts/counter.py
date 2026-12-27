"""The visitor count (#1762): switched off until both addresses are set, and then in the published pages only."""
from html import escape

# Setting both starts the count with the next site publication. The privacy notice must be online first.
COUNTER_URL = ""  # the count address of apps/visitor_stats, such as "https://stats.example.org/count"
PRIVACY_URL = ""  # the privacy notice, which stays outside this repository

CLAIM = "<p>No analytics, cookies or trackers; everything loads from this site.</p>"
NOTE = ('<p>Visits are counted as totals only, without cookies or visitor IDs. <a href="{privacy}">Privacy</a>'
        ' <button type="button" id="count-switch" hidden></button></p>')


def is_counted(relative: str) -> bool:
    """The homepage, the card pages and the language pages; the wanted list stays uncounted."""
    return relative == "index.html" or relative.startswith(("cards/", "languages/"))


def replaced(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        raise ValueError(f"the counter expects exactly one {old!r} in a page")
    return text.replace(old, new)


def with_counter(text: str, relative: str, counter: str | None = None, privacy: str | None = None) -> str:
    """The page with the count script and a true footer; unchanged while the count is off."""
    counter = COUNTER_URL if counter is None else counter
    privacy = PRIVACY_URL if privacy is None else privacy
    if not counter and not privacy:
        return text
    if not (counter.startswith("https://") and privacy.startswith("https://")):
        raise ValueError("the counter needs an https count address and an https privacy notice")
    if not is_counted(relative):
        return text
    script = f'<script src="{"../" * relative.count("/")}site/count.js" data-counter="{escape(counter)}" defer></script>'
    note = NOTE.format(privacy=escape(privacy))
    text = replaced(text, "</head>", script + "\n</head>")
    if relative == "index.html":
        return replaced(text, CLAIM, note)
    return replaced(text, "</body>", f'<footer class="sitefoot">{note}</footer>\n</body>')

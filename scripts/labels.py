"""Display words shared by the table (site/labels.js reads them from the page) and the static card pages."""
from __future__ import annotations

from html import escape
import re
from urllib.parse import urlsplit

# Platform glyphs from Simple Icons 16.38.1 (CC0-1.0, https://simpleicons.org); the marks themselves are
# trademarks of Meta, shown unmodified in one plain colour to link to our own posts (THIRD_PARTY_NOTICES.md).
SOCIAL_ICONS = {
    "Instagram": "M7.0301.084c-1.2768.0602-2.1487.264-2.911.5634-.7888.3075-1.4575.72-2.1228 1.3877-.6652.6677-1.075 1.3368-1.3802 2.127-.2954.7638-.4956 1.6365-.552 2.914-.0564 1.2775-.0689 1.6882-.0626 4.947.0062 3.2586.0206 3.6671.0825 4.9473.061 1.2765.264 2.1482.5635 2.9107.308.7889.72 1.4573 1.388 2.1228.6679.6655 1.3365 1.0743 2.1285 1.38.7632.295 1.6361.4961 2.9134.552 1.2773.056 1.6884.069 4.9462.0627 3.2578-.0062 3.668-.0207 4.9478-.0814 1.28-.0607 2.147-.2652 2.9098-.5633.7889-.3086 1.4578-.72 2.1228-1.3881.665-.6682 1.0745-1.3378 1.3795-2.1284.2957-.7632.4966-1.636.552-2.9124.056-1.2809.0692-1.6898.063-4.948-.0063-3.2583-.021-3.6668-.0817-4.9465-.0607-1.2797-.264-2.1487-.5633-2.9117-.3084-.7889-.72-1.4568-1.3876-2.1228C21.2982 1.33 20.628.9208 19.8378.6165 19.074.321 18.2017.1197 16.9244.0645 15.6471.0093 15.236-.005 11.977.0014 8.718.0076 8.31.0215 7.0301.0839m.1402 21.6932c-1.17-.0509-1.8053-.2453-2.2287-.408-.5606-.216-.96-.4771-1.3819-.895-.422-.4178-.6811-.8186-.9-1.378-.1644-.4234-.3624-1.058-.4171-2.228-.0595-1.2645-.072-1.6442-.079-4.848-.007-3.2037.0053-3.583.0607-4.848.05-1.169.2456-1.805.408-2.2282.216-.5613.4762-.96.895-1.3816.4188-.4217.8184-.6814 1.3783-.9003.423-.1651 1.0575-.3614 2.227-.4171 1.2655-.06 1.6447-.072 4.848-.079 3.2033-.007 3.5835.005 4.8495.0608 1.169.0508 1.8053.2445 2.228.408.5608.216.96.4754 1.3816.895.4217.4194.6816.8176.9005 1.3787.1653.4217.3617 1.056.4169 2.2263.0602 1.2655.0739 1.645.0796 4.848.0058 3.203-.0055 3.5834-.061 4.848-.051 1.17-.245 1.8055-.408 2.2294-.216.5604-.4763.96-.8954 1.3814-.419.4215-.8181.6811-1.3783.9-.4224.1649-1.0577.3617-2.2262.4174-1.2656.0595-1.6448.072-4.8493.079-3.2045.007-3.5825-.006-4.848-.0608M16.953 5.5864A1.44 1.44 0 1 0 18.39 4.144a1.44 1.44 0 0 0-1.437 1.4424M5.8385 12.012c.0067 3.4032 2.7706 6.1557 6.173 6.1493 3.4026-.0065 6.157-2.7701 6.1506-6.1733-.0065-3.4032-2.771-6.1565-6.174-6.1498-3.403.0067-6.156 2.771-6.1496 6.1738M8 12.0077a4 4 0 1 1 4.008 3.9921A3.9996 3.9996 0 0 1 8 12.0077",
    "Facebook": "M9.101 23.691v-7.98H6.627v-3.667h2.474v-1.58c0-4.085 1.848-5.978 5.858-5.978.401 0 .955.042 1.468.103a8.68 8.68 0 0 1 1.141.195v3.325a8.623 8.623 0 0 0-.653-.036 26.805 26.805 0 0 0-.733-.009c-.707 0-1.259.096-1.675.309a1.686 1.686 0 0 0-.679.622c-.258.42-.374.995-.374 1.752v1.297h3.919l-.386 2.103-.287 1.564h-3.246v8.245C19.396 23.238 24 18.179 24 12.044c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.628 3.874 10.35 9.101 11.647Z",
    "Threads": "M18.263 11.097c-.03-3.486-1.92-5.586-5.111-5.586-2.13 0-3.922.963-4.863 2.499l2.062 1.438c.535-.843 1.272-1.543 2.628-1.543 1.528 0 2.318.85 2.544 2.431a15 15 0 0 0-2.236-.173c-4.125 0-6.068 1.867-6.068 4.336s1.943 3.99 4.804 3.99c3.139 0 5.013-2.115 5.781-4.735.798.361 1.348 1.204 1.348 2.47 0 3.387-3.907 5.232-7.22 5.232-4.885 0-8.077-3.207-8.077-8.424 0-6.392 4.223-10.487 9.9-10.487 3.808 0 5.69 1.671 6.97 3.914l2.108-1.475C21.44 2.078 18.331 0 13.663 0 6.227 0 1.168 5.277 1.168 12.934c0 7 4.953 11.066 10.856 11.066 4.878 0 9.809-2.846 9.809-7.716 0-2.545-1.46-4.231-3.569-5.187m-6.33 4.855c-1.077 0-2.026-.512-2.026-1.453 0-1.483 1.822-1.934 3.606-1.934.678 0 1.34.045 1.927.173-.422 1.927-1.671 3.215-3.508 3.214Z",
}

# Link text names the site, never the full URL (owner, 2026-11-28); the link itself keeps the full URL.
# A repository owner on GitHub has a key of its own: the site behind a data file is its publisher, not GitHub.
# Keys are a whole host or the label before the registrable suffix (`ebay` covers ebay.de and ebay.co.uk).
SITE_NAMES = {
    "asia.pokemon-card.com": "Pokémon Card Asia", "pokemon-card.com": "Pokémon Card Japan",
    "play.pokemon.com": "Play! Pokémon", "pokemon.cn": "Pokémon China", "drive.google.com": "Google Drive",
    "web.archive.org": "Wayback Machine", "auctions.yahoo.co.jp": "Yahoo! Auctions",
    "paypayfleamarket.yahoo.co.jp": "PayPay Flea Market", "efour.b-cdn.net": "Elite Fourum", "52poke": "52Poké",
    "d1wx537rtdixyy.cloudfront.net": "Pokémon", "dz3we2x72f7ol.cloudfront.net": "Pokémon",
    "github/cardcorpus": "CardCorpus", "github/m4s-ai": "Snoredex archive",
    "archive": "Internet Archive", "beehivetcg": "Beehive TCG", "bulbagarden": "Bulbapedia", "bunjang": "Bunjang",
    "cardcorpus": "CardCorpus",
    "cardmarket": "Cardmarket", "cgccards": "CGC", "collectory": "Collectory", "ebay": "eBay", "ebayimg": "eBay",
    "elitefourum": "Elite Fourum", "excaliburtcg": "Excalibur TCG", "gamespress": "Pokémon Press",
    "github": "GitHub", "githubusercontent": "GitHub", "globalbunjang": "Bunjang", "imgur": "Imgur",
    "instagram": "Instagram", "limitlesstcg": "Limitless TCG", "pikaqian": "PikaQian", "pkparaiso": "PKParaiso",
    "pokecardex": "PokéCardex", "pokemon": "Pokémon", "pokemoncard": "Pokémon Card Korea",
    "pokemonkorea": "Pokémon Korea", "pokepedia": "Poképédia", "pokewiki": "PokéWiki", "pokumon": "Pokumon",
    "psacard": "PSA", "shopee": "Shopee", "snkrdunk": "SNKRDUNK", "susercontent": "Shopee", "target": "Target",
    "tcgcsv": "TCGCSV", "tcgdex": "TCGdex", "vinted": "Vinted", "wikidex": "WikiDex", "yahoo": "Yahoo! Japan",
    "yimg": "Yahoo! Auctions",
}

# What a link on a marketplace or social site points at; an image file always reads "image".
SITE_KINDS = {
    "auctions.yahoo.co.jp": "auction", "paypayfleamarket.yahoo.co.jp": "listing", "web.archive.org": "snapshot",
    "bunjang": "listing", "cardmarket": "product page", "ebay": "listing", "globalbunjang": "listing",
    "instagram": "post", "shopee": "listing", "snkrdunk": "listing", "vinted": "listing",
}

FINISH_LABELS = {
    "non-holo": "Non-Holo", "holo": "Holo", "reverse-holo": "Reverse Holo", "unresolved": "Unresolved",
}
PATTERN_LABELS = {
    "cosmos": "Cosmos", "crosshatch": "Crosshatch", "poke-ball": "Poké Ball", "master-ball": "Master Ball",
    "colorless-energy-star": "Colorless energy star",
    "energy-symbol-artwork-poke-ball": "Energy symbol + Poké Ball artwork",
    "tiled-type-symbol": "Tiled type symbol", "intricate-tiled-type-symbol": "Intricate tiled type symbol",
    "type-symbol-background": "Type symbol background", "large-type-symbol-left": "Large type symbol (left)",
    "plain-foil-background": "Plain foil background", "plain-foil-on-pokemon": "Plain foil on the Pokémon",
    "flat-foil-card-body": "Flat foil card body", "fireworks": "Fireworks",
}

# Display words for catalogue tokens. Filters, URLs and exports keep the raw values.
VALUE_LABELS = {
    "mirror-holo": "Mirror Holo", "none": "—", "positive-evidence-only": "Positive evidence only",
    "owner-adjudicated": "Owner adjudicated", "period": "Distribution period",
    "by-day": "By this day at the latest",
}

# What site/labels.js reads from the page's data-labels block.
PAGE_LABELS = {"siteNames": SITE_NAMES, "siteKinds": SITE_KINDS, "finishes": FINISH_LABELS,
               "patterns": PATTERN_LABELS, "values": VALUE_LABELS}
WORDS = VALUE_LABELS | FINISH_LABELS | PATTERN_LABELS
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def display_value(value: str | None) -> str | None:
    """A catalogue token in words; site/labels.js displayValue() says the same."""
    if not value or value in WORDS:
        return WORDS.get(value, value)
    return value[0].upper() + value[1:].replace("-", " ") if re.fullmatch(r"[a-z0-9-]+", value) else value


def kept_names(line: str, names) -> str:
    """The line as HTML; those of its " · " parts that are names stay as printed when a browser translates the page
    (#1797). namesHTML() in site/app.js does the same."""
    return " · ".join(f'<span translate="no">{escape(part)}</span>' if part and part in names else escape(part)
                      for part in line.split(" · "))


def display_date(date: str | None, precision: str | None, approximate: bool) -> str:
    """"5 Mar 1997", "Mar 1997" (month or period) or "1997" by recorded precision; "≈" marks an approximate date,
    "by" a first day at the latest."""
    if not date:
        return "Undated"
    year, *rest = date.split("-")
    month = MONTHS[int(rest[0]) - 1] if rest else ""
    parts = {"year": [year], "month": [month, year], "period": [month, year]}.get(precision) or [str(int(rest[1])), month, year]
    prefix = "≈ " if approximate else "by " if precision == "by-day" else ""
    return prefix + " ".join(parts)


def site_keys(url: str) -> tuple[list[str], str]:
    """The keys a link is looked up by, most telling first (GitHub owner, host, name), and its name without one."""
    parts = urlsplit(url)
    host = (parts.hostname or "").removeprefix("www.")
    labels = host.split(".")
    cut = 3 if len(labels) > 2 and labels[-2] in ("co", "com", "or", "ne", "go", "ac") else 2
    key = labels[-cut] if len(labels) >= cut else ""
    owner = [f"github/{parts.path.split('/')[1]}"] if key.startswith("github") and "/" in parts.path else []
    return [*owner, host, key], ".".join(labels[-cut:])


def site_kind(url: str) -> str | None:
    """What a link on a marketplace or social site points at; an image file always reads "image"."""
    if re.search(r"\.(?:jpe?g|png|webp|gif)(?:[?#]|$)", url, re.IGNORECASE):
        return "image"
    return next((SITE_KINDS[key] for key in site_keys(url)[0] if key in SITE_KINDS), None)


def site_words(url: str) -> str:
    """The site and what the link is ("eBay listing", "Cardmarket image"), never the URL."""
    keys, fallback = site_keys(url)
    name = next((SITE_NAMES[key] for key in keys if key in SITE_NAMES), fallback)
    return " ".join(filter(None, (name, site_kind(url))))


def site_links(urls: list[str]) -> list[tuple[str, str]]:
    """[label, URL] pairs; a repeated label is numbered. site/labels.js siteLinks() says the same."""
    seen, links = {}, []
    for url in urls:
        name = site_words(url)
        seen[name] = seen.get(name, 0) + 1
        links.append((f"{name} ({seen[name]})" if seen[name] > 1 else name, url))
    return links

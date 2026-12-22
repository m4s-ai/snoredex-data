"""Find eBay listing photos of a printing through eBay's official Browse API (#1368).

    python scripts/ebay_images.py search "Ronflex 206/264 reverse" --market EBAY_FR
    python scripts/ebay_images.py item v1|227390825431|0

Prints JSON: per listing its id, title, web URL, every item specific as the seller states it
(language, set, finish, size; search needs --details for them) and every photo URL at its
largest size (s-l1600). A listing is a lead to inspect, never evidence by itself: a photo becomes evidence only when filed as a SPEC record.

Credentials (an eBay developer app's client id and secret) come from EBAY_CLIENT_ID and
EBAY_CLIENT_SECRET, else from ~/.config/snoredex/ebay.env (KEY=value lines). They never belong in
this repository. Standard library only.
"""
import argparse
import base64
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

from yourls_cards import NoRedirect

API = "https://api.ebay.com"
SCOPE = "https://api.ebay.com/oauth/api_scope"
CARDS = "183454"  # eBay category: CCG individual cards
ENV_FILE = Path.home() / ".config" / "snoredex" / "ebay.env"


def credentials() -> tuple[str, str]:
    values = dict(os.environ)
    if ENV_FILE.is_file():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            values.setdefault(key.strip(), value.strip())
    client, secret = values.get("EBAY_CLIENT_ID"), values.get("EBAY_CLIENT_SECRET")
    if not client or not secret:
        raise SystemExit(f"Set EBAY_CLIENT_ID and EBAY_CLIENT_SECRET, or write them to {ENV_FILE}.")
    return client, secret


def request(url: str, headers: dict, data: bytes | None = None) -> dict:
    """One API call. A redirect is an error: urllib would send the credentials on to its target."""
    opener = urllib.request.build_opener(NoRedirect)
    with opener.open(urllib.request.Request(url, data=data, headers=headers), timeout=30) as response:
        return json.load(response)


def token() -> str:
    client, secret = credentials()
    basic = base64.b64encode(f"{client}:{secret}".encode()).decode()
    body = urllib.parse.urlencode({"grant_type": "client_credentials", "scope": SCOPE}).encode()
    return request(API + "/identity/v1/oauth2/token", {
        "Authorization": "Basic " + basic, "Content-Type": "application/x-www-form-urlencoded"}, body)["access_token"]


def largest(url: str | None) -> str | None:
    """eBay serves every photo size from one path; s-l1600 is the largest."""
    return re.sub(r"/s-l\d+\.", "/s-l1600.", url) if url else None


def listing(item: dict) -> dict:
    photos = [item.get("image", {}).get("imageUrl")] + [i.get("imageUrl") for i in item.get("additionalImages", [])]
    aspects = {a["name"]: a["value"] for a in item.get("localizedAspects", [])}
    url = (item.get("itemWebUrl") or "").split("?")[0] or None
    return {"itemId": item.get("itemId"), "title": item.get("title"), "url": url,
            "condition": item.get("condition"), "seller": (item.get("seller") or {}).get("username"),
            "location": (item.get("itemLocation") or {}).get("country"), "aspects": aspects,
            "photos": [largest(url) for url in photos if url]}


def headers(bearer: str, market: str) -> dict:
    return {"Authorization": "Bearer " + bearer, "X-EBAY-C-MARKETPLACE-ID": market, "Accept-Language": "en-US"}


def search(query: str, market: str, limit: int, details: bool) -> list:
    bearer = token()
    params = urllib.parse.urlencode({"q": query, "category_ids": CARDS, "limit": limit})
    found = request(f"{API}/buy/browse/v1/item_summary/search?{params}", headers(bearer, market))
    items = found.get("itemSummaries", [])
    if not details:
        return [listing(item) for item in items]
    return [item_detail(item["itemId"], market, bearer) for item in items]


def item_detail(item_id: str, market: str, bearer: str | None = None) -> dict:
    item_id = item_id if "|" in item_id else f"v1|{item_id}|0"  # a bare listing number is the legacy id
    url = f"{API}/buy/browse/v1/item/{urllib.parse.quote(item_id, safe='')}"
    return listing(request(url, headers(bearer or token(), market)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    find = commands.add_parser("search", help="search card listings")
    find.add_argument("query")
    find.add_argument("--limit", type=int, default=20)
    find.add_argument("--details", action="store_true", help="fetch every photo and item specific per listing")
    one = commands.add_parser("item", help="one listing by Browse item id (v1|<legacy id>|0) or bare listing number")
    one.add_argument("item_id")
    for sub in (find, one):
        sub.add_argument("--market", default="EBAY_DE", help="EBAY_DE, EBAY_FR, EBAY_IT, EBAY_ES, EBAY_GB, EBAY_US ...")
    args = parser.parse_args()
    if args.command == "search":
        result = search(args.query, args.market, args.limit, args.details)
    else:
        result = item_detail(args.item_id, args.market)
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

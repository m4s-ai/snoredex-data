#!/usr/bin/env python3
"""The static card pages (#1748, #1752, #1753): whole, distinct, true to the catalogue, and only live ones indexable."""
from html import unescape
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit
import json
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import ASSET_BASE_URL, CORRECTION_CONTACT, catalogue_text  # noqa: E402
from card_pages import distinct_titles, provider_categories, render_pages, source_group  # noqa: E402
from image_size import image_size  # noqa: E402
from labels import display_date, display_value, site_links  # noqa: E402
from page_titles import TITLE_LENGTH, set_and_number, short_titles  # noqa: E402
from page_rows import TranslatableText, read_rows  # noqa: E402
from about_page import render_about_page  # noqa: E402


def found(pattern: str, page: str) -> str:
    match = re.search(pattern, page, re.S)
    return unescape(match[1]) if match else ""


def page_facts(page: str) -> dict:
    return {unescape(label): unescape(value) 
            for label, value in re.findall(r"<dt[^>]*>(.*?)</dt><dd[^>]*>(?:<a [^>]*>)?(.*?)(?:</a>)?</dd>", page)}


class CardPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        document = json.loads(catalogue_text())
        cls.pages = render_pages()
        cls.languages = {row["localizationId"]: row["displayName"] for row in document["localizations"]}
        cls.artists = {row["artworkGroupId"]: row["artist"] for row in document["artworks"]}
        cls.active = {row["itemId"]: row for row in document["items"] if row["active"]}
        cls.retired = {row["itemId"] for row in document["items"] if not row["active"]}

    def page(self, item_id):
        return self.pages[f"cards/{item_id}/index.html"]

    def test_every_printing_has_exactly_one_page(self):
        self.assertEqual(self.pages.keys(), {f"cards/{key}/index.html" for key in self.active.keys() | self.retired})

    def test_labels_open_a_collection_view_that_holds_the_printing(self):
        fields = {"language": "languageLabel", "finish": "finishes", "pattern": "patterns", "q": "search"}
        rows = {row["rowId"]: row for row in read_rows(ROOT)}
        for item_id, item in self.active.items():
            labels = re.findall(r'<a class="label" href="(.*?)"[^>]*>(.*?)</a>', self.page(item_id))
            expected = [self.languages[item["localizationId"]], display_value(item["finish"]), display_value(item["foilPattern"])]
            self.assertEqual([unescape(text) for _, text in labels], list(filter(None, expected)), item_id)
            for href, _ in labels:
                address = urlsplit(unescape(href))
                self.assertEqual((address.path, address.fragment), ("../../", "collection"))
                for field, value in parse_qsl(address.query, strict_parsing=True):
                    self.assertIn(value, rows[item_id][fields[field]], (item_id, field))

    def test_facts_match_the_catalogue(self):
        for item_id, item in self.active.items():
            facts = page_facts(self.page(item_id))
            number = "/".join(filter(None, (item["collectorNumber"], item["collectorNumberDenominator"])))
            expected = {
                "Set": item["localSetName"], "Language": self.languages[item["localizationId"]],
                "Edition": item["edition"], "Finish": display_value(item["finish"]),
                "Foil pattern": display_value(item["foilPattern"]), "Rarity": (item["rarity"] or {}).get("display"),
                "Artist": self.artists[item["artworkGroupId"]],
                "Release": display_date(item["releaseDate"], item["releaseDatePrecision"], item["releaseApproximate"]),
                "Stamp / marking": ", ".join(mark["text"] for mark in item["markings"] if mark.get("text"))}
            for label, value in expected.items():
                self.assertEqual(facts.get(label), value if value and value != "unknown" else None, (item_id, label))
            self.assertTrue(facts["Code / number"].endswith(number), item_id)
            for url in filter(lambda url: url.startswith("http"), item["sourceLinks"]):
                self.assertIn(f'href="{url.replace("&", "&amp;")}"', self.page(item_id).replace("&#x27;", "'"))

    def test_every_card_can_be_reported_with_and_without_a_github_account(self):
        rows = {row["rowId"]: row for row in read_rows(ROOT)}
        for item_id, item in self.active.items():
            page = self.page(item_id)
            self.assertEqual(found(r'class="correction-link" href="(.*?)"', page), rows[item_id]["correctionUrl"])
            message = found(r'<pre id="correction-text"[^>]*>(.*?)</pre>', page)
            facts = page_facts(page)
            for part in (item["cardName"], facts["Code / number"], facts["Language"], facts.get("Set", ""),
                         facts.get("Finish", ""), facts.get("Foil pattern", ""), f"{ASSET_BASE_URL}cards/{item_id}/"):
                self.assertIn(part, message, item_id)
            self.assertIn(f'href="{CORRECTION_CONTACT}"', page)
            self.assertNotIn("#contribute", page)
        for text in (render_about_page(ROOT)["about/index.html"], (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")):  # every place names the same profile
            self.assertIn(CORRECTION_CONTACT, text)

    def test_a_translation_leaves_the_printed_names_alone(self):
        for item_id, item in self.active.items():
            page = self.page(item_id)
            self.assertNotIn('<span translate="no"></span>', page, item_id)  # an empty image caption stays hidden
            facts, open_text = page_facts(page), set(TranslatableText(page.partition('<section id="card-evidence">')[0]).parts)
            number = "/".join(filter(None, (item["collectorNumber"], item["collectorNumberDenominator"])))
            names = {item["cardName"], item["localCardName"], item["localSetName"], facts["Code / number"], number,
                     facts.get("Artist"), facts.get("Stamp / marking"), *(mark.get("text") for mark in item["markings"]),
                     *({facts.get(label) for label in ("Rarity", "Edition", "Finish", "Foil pattern")} - {"no printed rarity symbol"})}
            self.assertFalse(names & open_text, item_id)
            product = facts.get("Distribution")  # how a card was sold may be translated, even where it names Snorlax
            self.assertFalse([text for text in open_text - {product} if "Snorlax" in text], item_id)
            self.assertLessEqual({"Language", facts["Language"]}, open_text, item_id)
            self.assertFalse([text for text in open_text if text.startswith("Representative") and "Holo" in text], item_id)
            # Words a translation takes for verbs or orders.
            self.assertFalse({text for text in open_text if text in ("Set", "Finish") or text.startswith("Set code")}, item_id)

    def test_active_pages_are_canonical_and_indexable(self):
        for item_id in self.active:
            page = self.page(item_id)
            self.assertEqual(found(r'rel="canonical" href="(.*?)"', page), f"{ASSET_BASE_URL}cards/{item_id}/")
            self.assertNotIn("noindex", page)
            self.assertNotIn("location.replace", page)
            self.assertNotIn("http-equiv", page)

    def test_retired_pages_say_so_and_stay_out_of_the_index(self):
        self.assertTrue(self.retired)
        for item_id in self.retired:
            self.assertIn('<meta name="robots" content="noindex">', self.page(item_id))
            self.assertIn("no longer in the active collection", self.page(item_id))

    def test_titles_are_distinct_and_name_the_card_in_english(self):
        titles = [found("<title>(.*?)</title>", self.page(item_id)) for item_id in self.active]
        self.assertEqual(len(titles), len(set(titles)), [t for t in titles if titles.count(t) > 1][:5])
        for item_id, item in self.active.items():
            self.assertIn(item["cardName"], found("<title>(.*?)</title>", self.page(item_id)))
            self.assertIn(item["localSetName"] or "", found('name="description" content="(.*?)"', self.page(item_id)))

    def test_titles_fit_search_results(self):
        titles = [unescape(found("<title>(.*?)</title>", page)) for page in self.pages.values()]
        self.assertEqual([title for title in titles if len(title) > TITLE_LENGTH], [])

    def test_a_title_names_only_what_the_printing_needs(self):
        base = {"name": "Snorlax", **set_and_number("Jungle", "1/2", "JU", "JU"), "language": "German",
                "edition": None, "finish": "Non-Holo", "pattern": "", "marks": "", "extra": "", "year": "2020"}
        reverse = dict(base, finish="Reverse Holo", pattern="Star", marks="Staff")
        ball = dict(reverse, pattern="Master Ball")
        long_set = dict(ball, **set_and_number("A set with a rather long name", "1/2", "JU", "JU"))
        first, unlimited = dict(base, edition="1st Edition"), dict(base, edition="Unlimited")
        head, brief = "Snorlax 1/2 · Jungle · German", "Snorlax JU 1/2 · German · Reverse Holo"
        for parts, titles in (([base], [f"{head} · Non-Holo"]), ([reverse], [f"{head} · Reverse Holo"]),
                              ([unlimited], [f"{head} · Non-Holo"]),
                              ([first, unlimited], [f"{head} · 1st Edition · Non-Holo", f"{head} · Unlimited · Non-Holo"]),
                              ([reverse, ball], [f"{head} · Reverse Holo · Star", f"{head} · Reverse Holo · Master Ball"]),
                              ([long_set, dict(long_set, pattern="Poké Ball")],
                               [f"{brief} · Master Ball", f"{brief} · Poké Ball"])):
            self.assertEqual(list(short_titles(dict(enumerate(parts))).values()), titles)
        endless = short_titles({"a": dict(base, name="Snorlax " * 20)})["a"]
        self.assertTrue(endless.endswith("…") and len(endless) <= TITLE_LENGTH, endless)

    def test_a_reprint_names_its_product_and_not_only_the_original_set(self):
        prize = set_and_number("Play! Pokémon Prize Pack Series Eight", "JTG 117", "JTG", "PPS8 JTG")
        self.assertEqual(prize, {"full": "JTG 117 · Prize Pack Series 8", "brief": "JTG 117 · Prize Pack 8",
                                 "least": "JTG 117 · Prize Pack 8"})
        championship = set_and_number("WCD 2023", "LOR 143", "LOR", "WCD23 LOR")
        self.assertEqual((championship["full"], championship["brief"]),
                         ("LOR 143 · World Championships Deck 2023", "LOR 143 · WCD 2023"))
        titles = {key: unescape(found("<title>(.*?)</title>", page)) for key, page in self.pages.items()}
        reprints = [titles[key] for key, page in self.pages.items()
                    if any(value.startswith(("Play! Pokémon Prize Pack", "WCD ")) for value in page_facts(page).values())]
        self.assertTrue(reprints)
        self.assertEqual([title for title in reprints if not re.search("Prize Pack|World Championships|WCD", title)], [])

    def test_a_reverse_holo_says_so(self):
        wrong = [item_id for item_id, item in self.active.items()
                 if ("Reverse Holo" in found("<title>(.*?)</title>", self.page(item_id))) != (item["finish"] == "reverse-holo")]
        self.assertEqual(wrong, [])

    def test_alike_titles_add_what_differs(self):
        base = {"cardName": "Snorlax", "localCardName": None, "collectorNumber": "1", "collectorNumberDenominator": None,
                "edition": None, "finish": "holo", "foilPattern": None, "markings": []}
        items = [dict(base, itemId=key) for key in ("a", "b")]
        facts = {"a": {"Language": "English", "Card size": "Standard"}, "b": {"Language": "English", "Card size": "Jumbo"}}
        self.assertEqual(distinct_titles(facts, items), {"a": "Snorlax 1 · English · Holo · Standard",
                                                         "b": "Snorlax 1 · English · Holo · Jumbo"})

    def test_images_state_their_real_size(self):
        for item_id in list(self.active)[::50]:
            image = re.search(r'<img id="card-photo" src="../../(.*?)".*?width="(\d+)" height="(\d+)"', self.page(item_id))
            if image:
                self.assertEqual(image_size(ROOT / image[1]), (int(image[2]), int(image[3])), item_id)

    def test_the_same_artwork_leads_to_other_cards_only(self):
        rocket_gang = self.page("item-9d61ad11-d98a-4f20-ae86-fd4a3b807abe")
        shown = found('<section id="card-artwork">(.*?)</section>', rocket_gang)
        self.assertIn("Team Rocket", shown)
        for item_id in self.active:
            tiles = found('<section id="card-artwork">(.*?)</section>', self.page(item_id))
            linked = re.findall(r'href="../../cards/(item-[^/]+)/"', tiles)
            siblings = found('<section id="card-siblings">(.*?)</section>', self.page(item_id))
            self.assertEqual([key for key in linked if key == item_id or key in siblings], [], item_id)
            self.assertTrue(self.active.keys() >= set(linked), item_id)

    def test_sources_are_grouped_by_what_they_are(self):
        tables = {"providers": provider_categories([
            {"category": "official-publisher", "hosts": ["asia.pokemon-card.com", "pokemonkorea.co.kr", "a.cloudfront.net"]},
            {"category": "card-database", "hosts": ["raw.githubusercontent.com"]},
            {"category": "open-database", "hosts": ["api.tcgdex.net"]},
            {"category": "fan-wiki", "hosts": ["bulbapedia.bulbagarden.net"]},
            {"category": "licensee-partner", "hosts": ["www.instagram.com"]}])}
        for url, group in (("https://asia.pokemon-card.com/x.png", "Official"),
                           ("https://bulbapedia.bulbagarden.net/wiki/Jungle", "Databases and references"),
                           ("https://www.instagram.com/p/x/", "Listings and photographs"),
                           ("https://cards.image.pokemonkorea.co.kr/x.png", "Official"),
                           ("https://assets.tcgdex.net/x.png", "Databases and references"),
                           ("https://raw.githubusercontent.com/cardcorpus/x/y.json", "Databases and references"),
                           ("https://raw.githubusercontent.com/m4s-ai/x/y.jpg", "Listings and photographs"),
                           ("https://github.com/user-attachments/assets/x", "Further sources"),
                           ("https://b.cloudfront.net/x", "Further sources"),
                           ("https://www.ebay.de/itm/1", "Listings and photographs"),
                           ("https://example.org/", "Further sources")):
            self.assertEqual(source_group(url, tables), group, url)


class Words(unittest.TestCase):
    def test_dates(self):
        self.assertEqual([display_date("1997-03-05", "day", False), display_date("2000-02-01", "month", True),
                          display_date("2002-08-01", "period", False), display_date("2016-10-13", "by-day", False),
                          display_date("1999", "year", False),
                          display_date(None, None, False)],
                         ["5 Mar 1997", "≈ Feb 2000", "Aug 2002", "by 13 Oct 2016", "1999", "Undated"])

    def test_source_links_name_the_site_and_number_repeats(self):
        links = site_links(["https://www.ebay.de/itm/1", "https://www.ebay.co.uk/itm/2", "https://i.ebayimg.com/x.jpg",
                            "https://shop.example.org/card"])
        self.assertEqual([label for label, _ in links], ["eBay listing", "eBay listing (2)", "eBay image", "example.org"])
        self.assertEqual(site_links(["https://raw.githubusercontent.com/cardcorpus/x/y.json"])[0][0], "CardCorpus")


if __name__ == "__main__":
    unittest.main()

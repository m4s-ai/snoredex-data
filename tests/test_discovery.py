#!/usr/bin/env python3
"""What search engines read (#1750, #1754, #1755): sitemap, robots.txt, canonical, share tags, structured data."""
from html import unescape
from pathlib import Path
import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import ASSET_BASE_URL, DECISIONS, read_model  # noqa: E402
from discovery import SHARE_IMAGE, breadcrumbs, sitemap  # noqa: E402
from image_size import image_size  # noqa: E402
from publish import collect, rendered_pages  # noqa: E402

NAMESPACE = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def tag(page: str, name: str) -> str:
    match = re.search(rf'<meta (?:property|name)="{re.escape(name)}" content="([^"]*)">', page)
    return unescape(match[1]) if match else ""


def structured(page: str) -> dict:
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)[1])


class Discovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = rendered_pages()
        cls.home = (ROOT / "index.html").read_text(encoding="utf-8")
        cls.published = set(collect(cls.pages)) | cls.pages.keys()
        cls.meta, *_ = read_model()
        cls.active = [row["itemId"] for row in cls.meta["printings"] if row["active"]]

    def listed(self):
        return [node.text for node in ET.fromstring(self.pages["sitemap.xml"]).iter(NAMESPACE + "loc")]

    def test_sitemap_lists_each_indexable_page_once(self):
        cards = [f"{ASSET_BASE_URL}cards/{item_id}/" for item_id in self.active]
        cards += [ASSET_BASE_URL + name.removesuffix("index.html") for name in self.pages if name.startswith(("languages/", "artworks/", "names/", "new/", "about/"))]
        listed = self.listed()
        self.assertEqual(len(listed), len(set(listed)))
        self.assertEqual({ASSET_BASE_URL, *cards}, set(listed))

    def test_listed_pages_exist_and_are_their_own_canonical(self):
        for address in self.listed():
            name = address.removeprefix(ASSET_BASE_URL) + "index.html"
            self.assertIn(name, self.published)
            page = self.home if name == "index.html" else self.pages[name]
            self.assertEqual(re.findall('<link rel="canonical" href="([^"]+)">', page), [address])
            self.assertNotIn("noindex", page)

    def test_sitemap_leaves_out_noindex_and_pages_without_a_canonical(self):
        page = '<link rel="canonical" href="https://a.example/x/">'
        self.assertNotIn("<loc>", sitemap([page + '<meta name="robots" content="noindex">', "<title>No canonical</title>"]))
        self.assertIn("<loc>https://a.example/x/</loc>", sitemap([page]))

    def test_robots_blocks_nothing_and_names_the_sitemap(self):
        lines = self.pages["robots.txt"].splitlines()
        self.assertIn("User-agent: *", lines)
        self.assertIn(f"Sitemap: {ASSET_BASE_URL}sitemap.xml", lines)
        self.assertFalse([line for line in lines if line.startswith("Disallow")])

    def test_homepage_share_tags_are_complete_and_absolute(self):
        for name in ("og:title", "og:description", "og:image:alt", "description"):
            self.assertTrue(tag(self.home, name), name)
        self.assertEqual((tag(self.home, "og:url"), tag(self.home, "og:image")),
                         (ASSET_BASE_URL, ASSET_BASE_URL + SHARE_IMAGE))
        self.assertEqual(tag(self.home, "twitter:card"), "summary_large_image")
        self.assertIn(SHARE_IMAGE, self.published)
        self.assertEqual(image_size(ROOT / SHARE_IMAGE),
                         (int(tag(self.home, "og:image:width")), int(tag(self.home, "og:image:height"))))

    def test_card_previews_exist_and_are_an_own_photo_or_the_neutral_graphic(self):
        for item_id in self.active:
            image = tag(self.pages[f"cards/{item_id}/index.html"], "og:image").removeprefix(ASSET_BASE_URL)
            self.assertIn(image, self.published)
            self.assertTrue(image == SHARE_IMAGE or re.fullmatch(r"images/previews/SPEC-\d+\.webp", image), image)

    def test_dataset_states_the_pages_own_values(self):
        record, licensor = structured(self.home), json.loads(DECISIONS.read_text(encoding="utf-8"))["licensor"]
        self.assertEqual((record["@type"], record["url"]), ("Dataset", ASSET_BASE_URL))
        self.assertEqual((record["dateModified"], record["creator"]["name"]), (self.meta["meta"]["dataAsOf"], licensor))
        self.assertIn(f"data as of {record['dateModified']}", re.sub(r"\s+", " ", self.home))
        self.assertTrue(50 <= len(record["description"]) <= 5000)  # Google's bounds for a dataset description
        self.assertIn("not covered by the licence", record["description"])
        for download in record["distribution"]:
            self.assertIn(download["contentUrl"].removeprefix(ASSET_BASE_URL), self.published)

    def test_card_breadcrumbs_lead_from_the_collection_to_the_page(self):
        for item_id in self.active:
            steps = structured(self.pages[f"cards/{item_id}/index.html"])["itemListElement"]
            self.assertEqual([step["position"] for step in steps], list(range(1, len(steps) + 1)))
            self.assertEqual((steps[0]["item"], steps[-1]["item"]),
                             (ASSET_BASE_URL, f"{ASSET_BASE_URL}cards/{item_id}/"))

    def test_structured_data_cannot_end_its_script(self):
        self.assertEqual(breadcrumbs([("</script>", "https://a.example/")]).count("</script>"), 1)


if __name__ == "__main__":
    unittest.main()

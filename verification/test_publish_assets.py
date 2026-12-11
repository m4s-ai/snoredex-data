"""Published pages link each site/ stylesheet and script with its content digest (cache busting)."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from publish import asset_version, filter_previews, stale_asset_links, version_assets


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


class AssetVersionTests(unittest.TestCase):
    def test_links_carry_the_current_digest_and_stale_ones_are_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "site").mkdir()
            write(out / "site/app.css", "body{}")
            write(out / "site/app.js", "1")
            page = out / "index.html"
            write(page, '<link href="site/app.css"><script src="site/app.js?v=0123abcd"></script>'
                        '<a href="https://example.org/site/x.css">x</a>')
            self.assertEqual(len(stale_asset_links(out)), 2)
            version_assets(out)
            text = page.read_text(encoding="utf-8")
            self.assertIn(f'site/app.css?v={asset_version(out, "site/app.css")}"', text)
            self.assertIn(f'site/app.js?v={asset_version(out, "site/app.js")}"', text)
            self.assertIn('href="https://example.org/site/x.css"', text)
            self.assertEqual(stale_asset_links(out), [])
            write(out / "site/app.css", "body{color:red}")
            self.assertEqual(stale_asset_links(out), ["index.html links site/app.css without its current content digest"])


class PreviewFilterTests(unittest.TestCase):
    def test_only_previews_a_published_page_names_are_published(self):
        paths = ["images/previews/SPEC-0001.png", "images/previews/SPEC-0002.png", "images/gallery/a.webp"]
        pages = {"cards/x.html": '<img src="../images/previews/SPEC-0001.png">'}
        self.assertEqual(filter_previews(paths, pages), ["images/previews/SPEC-0001.png", "images/gallery/a.webp"])


if __name__ == "__main__":
    unittest.main()

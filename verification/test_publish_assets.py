"""Published pages link each site/ stylesheet and script with its content digest (cache busting)."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from publish import asset_version, stale_asset_links, version_assets


class AssetVersionTests(unittest.TestCase):
    def test_links_carry_the_current_digest_and_stale_ones_are_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "site").mkdir()
            (out / "site/app.css").write_text("body{}", encoding="utf-8", newline="
")
            (out / "site/app.js").write_text("1", encoding="utf-8", newline="
")
            page = out / "index.html"
            page.write_text('<link href="site/app.css"><script src="site/app.js?v=0123abcd"></script>'
                            '<a href="https://example.org/site/x.css">x</a>', encoding="utf-8", newline="
")
            self.assertEqual(len(stale_asset_links(out)), 2)
            version_assets(out)
            text = page.read_text(encoding="utf-8")
            self.assertIn(f'site/app.css?v={asset_version(out, "site/app.css")}"', text)
            self.assertIn(f'site/app.js?v={asset_version(out, "site/app.js")}"', text)
            self.assertIn('href="https://example.org/site/x.css"', text)
            self.assertEqual(stale_asset_links(out), [])
            (out / "site/app.css").write_text("body{color:red}", encoding="utf-8", newline="
")
            self.assertEqual(stale_asset_links(out), ["index.html links site/app.css without its current content digest"])


if __name__ == "__main__":
    unittest.main()

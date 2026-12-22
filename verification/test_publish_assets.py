"""Published pages link each site/ stylesheet and script with its content digest (cache busting)."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import publish  # noqa: E402
from publish import filter_previews  # noqa: E402


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


class PublishedBytesTests(unittest.TestCase):
    def test_links_carry_the_digest_and_any_changed_file_is_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, out = Path(tmp) / "checkout", Path(tmp) / "_site"
            for base in (root, out):
                (base / "site").mkdir(parents=True)
                (base / "cards").mkdir()
            write(root / "site/app.css", "body{}")
            write(root / "site/app.js", "1")
            write(root / "index.html", '<link href="site/app.css"><script src="site/app.js?v=0123abcd"></script>'
                                       '<a href="https://example.org/site/x.css">x</a>')
            write(root / "README.md", "[code](scripts/x.py)")
            pages = {"cards/a.html": "<p>card</p>"}
            published = {"index.html", "README.md", "site/app.css", "site/app.js", *pages}
            with patch.object(publish, "ROOT", root):
                for name in published:
                    (out / name).write_bytes(publish.published_bytes(name, pages, published))
                text = (out / "index.html").read_text(encoding="utf-8")
                self.assertIn(f'site/app.css?v={publish.asset_version(root, "site/app.css")}"', text)
                self.assertIn(f'site/app.js?v={publish.asset_version(root, "site/app.js")}"', text)
                self.assertIn('href="https://example.org/site/x.css"', text)
                self.assertIn(publish.REPO_BLOB + "scripts/x.py", (out / "README.md").read_text(encoding="utf-8"))
                self.assertEqual(publish.changed_files(out, pages, published), [])
                for name in sorted(published):  # a script changed after the build, its digest updated or not
                    kept = (out / name).read_bytes()
                    (out / name).write_bytes(kept + b" ")
                    self.assertEqual(publish.changed_files(out, pages, published),
                                     [f"{name}: not what this commit publishes"])
                    (out / name).write_bytes(kept)


class PreviewFilterTests(unittest.TestCase):
    def test_only_previews_a_published_page_names_are_published(self):
        paths = ["images/previews/SPEC-0001.png", "images/previews/SPEC-0002.png", "images/gallery/a.webp"]
        pages = {"cards/x.html": '<img src="../images/previews/SPEC-0001.png">'}
        self.assertEqual(filter_previews(paths, pages), ["images/previews/SPEC-0001.png", "images/gallery/a.webp"])


if __name__ == "__main__":
    unittest.main()

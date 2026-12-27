"""Published pages link each site/ stylesheet and script with its content digest (cache busting)."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import publish  # noqa: E402
from counter import CLAIM, with_counter  # noqa: E402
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


class CounterTests(unittest.TestCase):
    """The visitor count (#1762) is off by default and never starts without a privacy notice."""
    COUNT, PRIVACY = "https://stats.example.org/count", "https://example.org/privacy"
    HOME = f"<head></head><body>{CLAIM}</body>"
    CARD = "<head></head><body></body>"

    def test_off_changes_nothing(self):
        self.assertEqual(with_counter(self.HOME, "index.html", "", ""), self.HOME)

    def test_on_replaces_the_claim_and_loads_the_script(self):
        home = with_counter(self.HOME, "index.html", self.COUNT, self.PRIVACY)
        card = with_counter(self.CARD, "cards/item-x/index.html", self.COUNT, self.PRIVACY)
        self.assertNotIn("No analytics", home)
        self.assertIn('src="site/count.js"', home)
        self.assertIn('src="../../site/count.js"', card)
        for page in (home, card):
            self.assertIn(f'data-counter="{self.COUNT}"', page)
            self.assertIn(f'href="{self.PRIVACY}"', page)

    def test_uncounted_pages_stay_as_they_are(self):
        for name in ("wanted.html", "404.html", "gallery.html"):
            self.assertEqual(with_counter(self.HOME, name, self.COUNT, self.PRIVACY), self.HOME)

    def test_half_a_setup_or_a_changed_footer_fails(self):
        for addresses in ((self.COUNT, ""), ("", self.PRIVACY), ("http://stats.example.org/count", self.PRIVACY)):
            with self.assertRaises(ValueError):
                with_counter(self.HOME, "index.html", *addresses)
        with self.assertRaises(ValueError):
            with_counter(self.CARD, "index.html", self.COUNT, self.PRIVACY)


class SymbolicLinkTests(unittest.TestCase):
    def test_a_link_is_refused_and_a_plain_file_is_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "checkout"
            root.mkdir()
            write(Path(tmp) / "outside.png", "secret")
            write(root / "a.png", "image")
            with patch.object(publish, "ROOT", root):
                publish.refuse_links(["a.png"])
                try:
                    (root / "b.png").symlink_to(Path(tmp) / "outside.png")
                except OSError:
                    self.skipTest("this Windows account may not create symbolic links")
                with self.assertRaisesRegex(SystemExit, "b.png"):
                    publish.refuse_links(["a.png", "b.png"])


class PreviewFilterTests(unittest.TestCase):
    def test_only_previews_a_published_page_names_are_published(self):
        paths = ["images/previews/SPEC-0001.webp", "images/previews/SPEC-0002.webp", "images/gallery/a.webp"]
        pages = {"cards/x.html": '<img src="../images/previews/SPEC-0001.webp">'}
        self.assertEqual(filter_previews(paths, pages), ["images/previews/SPEC-0001.webp", "images/gallery/a.webp"])

    def test_previews_only_the_table_rows_name_are_published(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, preview = Path(tmp), "images/previews/SPEC-0001.webp"
            write(root / publish.ROW_FILES[0], f'x = [{{"image":"{preview}"}}];')
            with patch.object(publish, "ROOT", root):
                self.assertEqual(filter_previews([publish.ROW_FILES[0], preview], {}), [publish.ROW_FILES[0], preview])


class HomepageFileTests(unittest.TestCase):
    """#1749: what a crawler reads for the homepage stays below its 2 MB cut and names only published images."""

    def artifact(self, tmp, rows):
        out, name = Path(tmp), publish.ROW_FILES[0]
        write(out / "index.html", f'<script src="{name}?v=0"></script>')
        write(out / name, rows)
        return out

    def test_a_row_file_over_the_limit_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.artifact(tmp, "x" * publish.MAX_PAGE_FILE_BYTES)
            self.assertEqual(publish.page_file_problems(out), [])
            write(out / publish.ROW_FILES[0], "x" * (publish.MAX_PAGE_FILE_BYTES + 1))
            self.assertEqual(len(publish.page_file_problems(out)), 1)
            self.assertLess(publish.MAX_PAGE_FILE_BYTES, 2_000_000)

    def test_an_image_only_the_rows_name_must_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.artifact(tmp, '[{"image":"images/a.webp"}]')
            self.assertEqual(publish.row_image_problems(out), ["the table names a missing image: images/a.webp"])
            (out / "images").mkdir()
            write(out / "images/a.webp", "x")
            self.assertEqual(publish.row_image_problems(out), [])


if __name__ == "__main__":
    unittest.main()

"""Active catalogue totals and the owner-closed Italian KSS gallery regression."""
import json
import re
import sqlite3
from contextlib import closing
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import goal_links, item_counts, page_counts, proxy_image, schema_sql, unindexed_foreign_keys, write_outputs
from collection import VIEW


class SummaryTests(unittest.TestCase):
    def test_downloadable_sqlite_omits_local_specimen_provenance(self):
        local = [r"C:\synthetic-private\scan.png", "/synthetic-private/scan.png",
                 r"\\synthetic-private\share\scan.png", "file:///synthetic-private/scan.png",
                 "~/synthetic-private/scan.png"]
        public = ["https://example.org/scan.png", "Owner scan"]
        specimens = [{"specimenId": f"SPEC-{n:04d}", "heldBy": "collection owner", "setEditionId": None, "collectorNumber": "1",
                      "collectorNumberDenominator": None, "inspectedFrom": "scan", "observed": "card",
                      "recordedAt": "2026-12-26", "citedBy": [],
                      "photograph": f"verification/specimens/SPEC-{n:04d}.png",
                      "photographSha256": "a" * 64, "photographSource": source}
                     for n, source in enumerate(local + public)]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            source_register = out / "specimens.json"
            original = json.dumps({"specimens": specimens})
            source_register.write_text(original, encoding="utf-8", newline="\n")
            with patch("build.SPECIMENS", source_register):
                write_outputs(out)
            catalogue = out / "snoredex.sqlite"
            db = sqlite3.connect(catalogue)
            try:
                rows = db.execute("SELECT specimen_id, photograph_source FROM specimens ORDER BY specimen_id").fetchall()
            finally:
                db.close()
            self.assertEqual(source_register.read_text(encoding="utf-8"), original)
            self.assertFalse(b"synthetic-private" in catalogue.read_bytes(), "local source reached the SQLite file")
        self.assertEqual(rows, [(s["specimenId"], s["photographSource"] if s["photographSource"] in public else None)
                                for s in specimens])

    def test_schema_refuses_unknown_values_and_finds_unindexed_keys(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(schema_sql())
            self.assertEqual(unindexed_foreign_keys(db), [])
            insert = "INSERT INTO rarity_finish_rules VALUES ('A', ?, '[]', '[]', NULL, NULL, NULL, NULL, '', '', '', '', '[]')"
            db.execute(insert, ("promo",))
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute(insert, ("no-such-class",))
            db.execute("DROP INDEX printings_local_set_id")
            self.assertEqual(unindexed_foreign_keys(db), [("printings", "local_set_id")])

    def test_research_panel_uses_separate_populations(self):
        document = {"counts": {"activeItems": 2}}
        claims = {"languageClaims": [], "sourcePrintings": [], "releaseRows": [],
                  "finishUnits": [{"availabilityStatus": status} for status in
                                  ("confirmed", "marketplace-claimed", "owner-attested", "not-applicable")]}
        counts = page_counts(document, claims, {"providers": [], "printingEvidence": []})
        self.assertEqual({key: counts[key] for key in
                          ("finishUnits", "confirmedFinishUnits", "activeItems")},
                         {"finishUnits": 3, "confirmedFinishUnits": 1, "activeItems": 2})

    def test_collecting_goals_count_their_printings_and_refuse_an_empty_one(self):
        rows = [{"cameo": cameo, "edition": edition, "errorClass": error, "sizes": [size]} for cameo, edition, error, size in (
            (False, "1st Edition", None, "standard"), (False, "1st Edition", "misprint", "jumbo"), (True, "none", None, "standard"))]
        counts = re.findall(r'href="([^"]+)">([^<]+) <span class="goal-count">(\d+)', goal_links(rows))
        self.assertEqual(counts, [("?#collection", "All printings", "3"), ("?cameo=no#collection", "Snorlax cards", "2"),
                                  ("?cameo=only#collection", "Cameos", "1"),
                                  ("?edition=1st+Edition#collection", "1st Edition", "1"),
                                  ("?size=jumbo#collection", "Jumbo cards", "1")])
        with self.assertRaisesRegex(AssertionError, "'Jumbo cards' matches no printing"):
            goal_links(rows[:1] + rows[2:])

    def test_documented_japanese_queries(self):
        text = (ROOT / "DATABASE.md").read_text(encoding="utf-8")
        queries = re.findall(r"-- Active Japanese[^\n]*\n(SELECT[^;]+;)", text)
        self.assertEqual(len(queries), 2)
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript("""
                CREATE TABLE items (item_id TEXT, language TEXT, active INTEGER, progress_class TEXT,
                                    card_name TEXT, set_code TEXT, collector_number TEXT, finish TEXT,
                                    release_date TEXT);
                CREATE VIEW app_checklist AS SELECT * FROM items;
                CREATE TABLE collection_state (item_id TEXT, have INTEGER, wanted INTEGER, quantity INTEGER,
                                               notes TEXT, updated_at TEXT);
                INSERT INTO items VALUES
                  ('needed', 'Japanese', 1, 'current-known', 'Snorlax', 'T', '1', 'holo', '2000'),
                  ('held', 'Japanese', 1, 'current-known', 'Snorlax', 'T', '2', 'holo', '2001'),
                  ('retired', 'Japanese', 0, 'current-known', 'Snorlax', 'T', '3', 'holo', '2002'),
                  ('other-language', 'English', 1, 'current-known', 'Snorlax', 'T', '4', 'holo', '2003'),
                  ('research', 'Japanese', 1, 'research', 'Snorlax', 'T', '5', 'holo', '2004');
                INSERT INTO collection_state
                SELECT item_id, item_id = 'held', 1, item_id = 'held', '', NULL FROM items;
            """)
            db.executescript(VIEW)
            self.assertEqual([row[0] for row in db.execute(queries[0])], ["needed", "held"])
            self.assertEqual([row[0] for row in db.execute(queries[1])], ["needed"])

    def test_proxy_uses_only_exact_gallery_or_own_preview(self):
        sizes = [{"path": "thumb.webp"}, {"path": "full.webp"}]
        preview = {"imageScope": "exact-printing", "preview": "own.png"}
        self.assertEqual(proxy_image({"scope": "exact-printing", "images": sizes}, preview),
                         {"path": "full.webp", "source": "gallery"})
        self.assertEqual(proxy_image({"scope": "representative", "images": sizes}, preview),
                         {"path": "own.png", "source": "preview"})
        self.assertIsNone(proxy_image({}, {"imageScope": "card-release", "preview": "reference.png"}))
        self.assertIsNone(proxy_image({"scope": "representative", "images": sizes}, {}))
        render = {"scope": "representative", "mediaKind": "render", "source": "spec.png", "images": sizes}
        self.assertEqual(proxy_image(dict(render, stamp="Reverse Holo"), {"imageScope": "card-release", "path": "spec.png"}),
                         {"path": "full.webp", "source": "render", "stamp": "Reverse Holo"})
        self.assertIsNone(proxy_image(render, {"imageScope": "legacy-product", "path": "other.jpg"}))

    def test_active_totals_keep_retained_items(self):
        items = [
            {"active": active, "itemKind": kind, "progressClass": progress} for active, kind, progress in (
                (True, "verified-printing", "current-known"),
                (True, "finish-candidate", "research"),
                (False, "verified-printing", "current-known"),
                (False, "finish-candidate", "research"))]
        document = {name: [] for name in ("localizations", "localSets", "setEditions", "works", "artworks", "assets")}
        document["items"] = items
        for active in (True, False):
            for item in items[:2]:
                item["active"] = active
            self.assertEqual(item_counts(document), {
                "localizations": 0, "localSets": 0, "setEditions": 0, "works": 0, "artworks": 0, "items": 4,
                "activeItems": 2 * active, "inactiveItems": 4 - 2 * active,
                "verifiedPrintings": int(active), "finishCandidates": int(active),
                "researchPlaceholders": 0, "currentKnown": int(active), "research": int(active), "assets": 0})

    def test_italian_kss_wave_hypothesis_respects_closed_finish_list(self):
        images = json.loads((ROOT / "data/images.json").read_text(encoding="utf-8"))
        owner = json.loads((ROOT / "data/owner_adjudications.json").read_text(encoding="utf-8"))
        decision = next(row for row in owner["finishDecisions"]
                        if row["adjudicationId"] == "OAF-20261101-KSS-26-it")
        self.assertEqual(decision["availableFinishes"], ["non-holo"])
        self.assertNotIn("research-kss-26-it-wave-holo", {row["id"] for row in images["placeholders"]})


if __name__ == "__main__":
    unittest.main()

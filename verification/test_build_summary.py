"""Active catalogue totals and the owner-closed Italian KSS gallery regression."""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import proxy_image, quality_summary, write_outputs


class SummaryTests(unittest.TestCase):
    def test_downloadable_sqlite_omits_local_specimen_provenance(self):
        local = [r"C:\synthetic-private\scan.png", "/synthetic-private/scan.png",
                 r"\\synthetic-private\share\scan.png", "file:///synthetic-private/scan.png",
                 "~/synthetic-private/scan.png"]
        public = ["https://example.org/scan.png", "Owner scan"]
        specimens = [{"specimenId": f"SPEC-{n:04d}", "heldBy": "owner",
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
                rows = db.execute("SELECT specimen_id, specimen_json FROM specimens ORDER BY specimen_id").fetchall()
            finally:
                db.close()
            self.assertEqual(source_register.read_text(encoding="utf-8"), original)
            self.assertFalse(b"synthetic-private" in catalogue.read_bytes(), "local source reached the SQLite file")
        expected = [(s["specimenId"], {k: v for k, v in s.items()
                     if k != "photographSource" or s["photographSource"] in public}) for s in specimens]
        self.assertEqual([(spec_id, json.loads(record)) for spec_id, record in rows], expected)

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

    def test_active_totals_keep_retained_items_and_legacy_accounting(self):
        items = [
            {"active": active, "itemKind": kind, "progressClass": progress,
             "legacyChecklistIds": [str(index)], "cardReleaseId": str(index),
             "physicalPrintingId": str(index) if kind == "verified-printing" else None}
            for index, (active, kind, progress) in enumerate([
                (True, "verified-printing", "current-known"),
                (True, "finish-candidate", "research"),
                (False, "verified-printing", "current-known"),
                (False, "finish-candidate", "research")])]
        document = {name: [] for name in ("localizations", "localSets", "setEditions", "works", "assets")}
        document["items"] = items
        for active in (True, False):
            for item in items[:2]:
                item["active"] = active
            summary = quality_summary({"predecessor": {}}, document)
            self.assertEqual(summary["counts"], {
                "localizations": 0, "localSets": 0, "setEditions": 0, "works": 0, "items": 4,
                "activeItems": 2 * active, "inactiveItems": 4 - 2 * active,
                "verifiedPrintings": int(active), "finishCandidates": int(active),
                "researchPlaceholders": 0, "currentKnown": int(active), "research": int(active), "assets": 0})
            self.assertEqual(summary["graphAccounting"], {"cardReleases": 2 * active,
                                                        "physicalPrintings": int(active)})
            self.assertEqual(summary["legacyCompatibility"]["counts"]["legacyRows"], 4)

    def test_italian_kss_wave_hypothesis_respects_closed_finish_list(self):
        images = json.loads((ROOT / "data/images.json").read_text(encoding="utf-8"))
        owner = json.loads((ROOT / "verification/owner_adjudications.json").read_text(encoding="utf-8"))
        decision = next(row for row in owner["finishDecisions"]
                        if row["adjudicationId"] == "OAF-20261101-KSS-26-it")
        self.assertEqual(decision["availableFinishes"], ["non-holo"])
        self.assertNotIn("research-kss-26-it-wave-holo", {row["id"] for row in images["placeholders"]})


if __name__ == "__main__":
    unittest.main()

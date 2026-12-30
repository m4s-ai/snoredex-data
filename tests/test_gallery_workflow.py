#!/usr/bin/env python3
"""Regression tests for gallery identity, replay and native crop geometry."""
import json
import sys
import unittest
from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
from gallery_apply import (face_width, item_citations, merge, merge_asset, specimen_matches,
                           validate_targets, write_round_outputs)
from gallery_prepare import coefficients, output, resize, webp_renditions
from gallery_workflow import (IMAGES, REGISTER, ROOT, confirmed_associations, file_artifact, gallery_cards,
                              gallery_inventory, local_path, read, sign_off, verification_basis, write)


class GalleryWorkflowTests(unittest.TestCase):
    def test_preparation_is_confined_to_cache_and_preserves_canonical_images(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            retained = root / "images/gallery/retained.webp"
            retained.parent.mkdir(parents=True)
            retained.write_bytes(b"retained")
            stage = root / "verification/cache/intake/SPEC-9999"
            prepared = output(root, stage, None, b"new", (600, 840))
            self.assertEqual((root / prepared["stagingPath"]).read_bytes(), b"new")
            self.assertEqual(list(retained.parent.iterdir()), [retained])
            self.assertEqual(retained.read_bytes(), b"retained")
            with self.assertRaisesRegex(ValueError, "cache"):
                output(root, root, None, b"new", (600, 840))
            with self.assertRaisesRegex(ValueError, "Unsafe path"):
                output(root, stage, "images/../../escaped.png", b"new", (360, 500))

    def test_encoders_refuse_upscaling_and_undersized_gallery_faces(self):
        face = SimpleNamespace(width=300)
        with self.assertRaisesRegex(ValueError, "enlarge"):
            resize(face, 360)
        for width in (300, 480):
            with self.assertRaisesRegex(ValueError, "at least 481"):
                webp_renditions(SimpleNamespace(width=width))

    def test_apply_appends_specimens_without_reordering_or_changing_prior_records(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            prior = [{"specimenId": "SPEC-0002"}, {"specimenId": "SPEC-0001"}]
            register = {"specimens": prior}
            registry = {row["specimenId"]: row for row in reversed(prior)}
            registry["SPEC-0003"] = {"specimenId": "SPEC-0003"}
            write_round_outputs(root, root / "review", 1, [], register, registry, {}, {}, {}, {})
            self.assertEqual(read(root / REGISTER)["specimens"], prior + [registry["SPEC-0003"]])
            for damaged in (None, {"specimenId": "SPEC-0002", "changed": True}):
                with self.subTest(damaged=damaged):
                    invalid = dict(registry)
                    del invalid["SPEC-0002"]
                    if damaged is not None:
                        invalid["SPEC-0002"] = damaged
                    target = root / "images/gallery/must-not-be-written.webp"
                    with self.assertRaisesRegex(ValueError, "Existing specimen"):
                        write_round_outputs(root, root / "review", 1, [(target, b"new")],
                                            register, invalid, {}, {}, {}, {})
                    self.assertFalse(target.exists())

    def test_artifact_accepts_stamped_assets_and_share_pages_but_rejects_other_changes(self):
        from publish import versioned_asset_links

        with TemporaryDirectory() as directory:
            root = Path(directory)
            artifact = root / "_site"
            (artifact / "site").mkdir(parents=True)
            (root / "index.html").write_text('<script src="site/app.js"></script>', encoding="utf-8", newline="\n")
            (root / "site").mkdir()
            for base in (root, artifact):
                (base / "site/app.js").write_bytes(b"1")
            page = artifact / "index.html"
            page.write_text(versioned_asset_links((root / "index.html").read_text(encoding="utf-8"), artifact),
                            encoding="utf-8", newline="\n")
            (artifact / "cards").mkdir()
            (artifact / "cards/one.html").write_bytes(b"share page")
            with patch("gallery_workflow.check_command"), patch("publish.rendered_pages", return_value={"cards/one.html": "share page"}):
                file_artifact(root, artifact)
                page.write_bytes(b"modified page")
                with self.assertRaisesRegex(ValueError, "Artifact differs"):
                    file_artifact(root, artifact)

    def test_inventory_uses_canonical_data_without_a_generated_gallery(self):
        # A redirect (or a missing generated page) must not hide research from internal review.
        # The data may hold no open hypothesis, so the test adds one.
        images = read(ROOT / IMAGES)
        base = next(r["itemId"] for r in read(ROOT / "data/printings.json")["printings"] if r["active"])
        images["placeholders"].append({
            "id": "research-test", "baseItemId": base, "finish": "holo", "foilPattern": None,
            "distribution": "Test prerelease", "status": "needs-evidence", "note": None, "sources": []})
        original = Path.read_text

        def with_hypothesis(path, *args, **kwargs):
            return json.dumps(images) if path == ROOT / IMAGES else original(path, *args, **kwargs)

        with patch.object(Path, "read_text", autospec=True, side_effect=with_hypothesis) as reading:
            cards = gallery_inventory(ROOT)
            self.assertEqual(list(cards.values()), gallery_cards(ROOT))
        self.assertEqual(cards["research-test"]["kind"], "research-placeholder")
        self.assertTrue(all(call.args[0].suffix == ".json" for call in reading.call_args_list))

    def test_retained_registry_supports_legacy_and_source_first_citations(self):
        legacy = {"sourcePrintingId": "F0074-P03", "finishUnitId": "F0074",
                  "sourceClaimRefs": ["CLAIM:legacy:U0761"]}
        self.assertIn("U0761", item_citations(legacy))
        self.assertIn("F0074-P03", item_citations(legacy))
        source_first = {"sourcePrintingId": None, "sourceClaimRefs": ["CLAIM:positive:observed"]}
        self.assertEqual(item_citations(source_first), {"CLAIM:positive:observed"})

    def test_same_archive_keeps_existing_asset_description(self):
        prior = {"assetId": "a", "path": "verification/specimens/SPEC-0688.jpg",
                 "sha256": "original", "imageScope": "exact-printing", "preview": "images/previews/SPEC-0688.webp",
                 "altTextBasis": "Existing description"}
        assets = {"a": prior}
        merge_asset(assets, dict(prior, altTextBasis="New description"))
        self.assertEqual(assets["a"], prior)
        with self.assertRaisesRegex(ValueError, "conflicts"):
            merge_asset(assets, dict(prior, sha256="Different bytes"))

    def test_unnumbered_printing_needs_an_unnumbered_source(self):
        editions = {"EDITION:JP:ja:PRG": {"languageCode": "ja", "localSetCode": "PRG"}}
        item = {"setEditionId": "EDITION:JP:ja:PRG", "collectorNumber": None,
                "collectorNumberDenominator": None}
        row = {"scope": "representative", "setEditionId": item["setEditionId"], "localSetCode": "PRG",
               "number": "unnumbered", "languageCode": "ja"}
        validate_targets(row, ["a"], {"a": {}}, {"a": item}, editions)
        with self.assertRaisesRegex(ValueError, "Printed number mismatch"):
            validate_targets(dict(row, number="74"), ["a"], {"a": {}}, {"a": item}, editions)

    def test_swsh_printed_number_matches_canonical_specimen(self):
        editions = {"EDITION:WEST:en:SWSH": {"languageCode": "en", "localSetCode": "SWSH"},
                    "EDITION:WEST:de:SWSH": {"languageCode": "de", "localSetCode": "SWSH"}}
        item = {"setEditionId": "EDITION:WEST:en:SWSH", "collectorNumber": "068",
                "collectorNumberDenominator": None}
        row = {"scope": "exact-printing", "setEditionId": item["setEditionId"], "localSetCode": "SWSH",
               "number": "SWSH068", "languageCode": "en"}
        specimen = {"collectorNumber": "068", "collectorNumberDenominator": None, "setEditionId": "EDITION:WEST:en:SWSH"}
        validate_targets(row, ["a"], {"a": {}}, {"a": item}, editions)
        self.assertTrue(specimen_matches(specimen, row, editions))
        self.assertFalse(specimen_matches(specimen, dict(row, localSetCode="XY"), editions))
        self.assertFalse(specimen_matches(dict(specimen, setEditionId="EDITION:WEST:de:SWSH"), row, editions))
        self.assertFalse(specimen_matches(dict(specimen, collectorNumber="069"), row, editions))
        row.update(localSetCode="VIV", number="131/185")
        self.assertTrue(specimen_matches(dict(specimen, collectorNumber="131"), row, editions))
        self.assertTrue(specimen_matches(dict(specimen, collectorNumber="131", collectorNumberDenominator="185"), row,
                                         editions))
        self.assertFalse(specimen_matches(dict(specimen, collectorNumber="131", collectorNumberDenominator="198"), row,
                                          editions))

    def test_signoff_rejects_replaced_preview(self):
        with TemporaryDirectory() as directory, patch("gallery_workflow.git", return_value=b"head"):
            root = Path(directory).resolve()
            for name in ("card.html", REGISTER, IMAGES):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            previews = ["images/previews/registered.webp", "images/previews/second.webp"]
            (root / previews[0]).parent.mkdir(parents=True)
            write(root / IMAGES, {"assets": [{"preview": path} for path in previews]})
            for preview in previews:
                (root / preview).write_bytes(b"audited bytes")
            before = verification_basis(root)
            report = root / "audit.json"
            write(report, {"basis": before, "visualAcceptance": "pending"})
            for preview in previews:
                with self.subTest(preview=preview):
                    (root / preview).write_bytes(b"changed bytes")
                    with self.assertRaisesRegex(ValueError, "older state"):
                        sign_off(Namespace(repo=root, report=report))
                    (root / preview).write_bytes(b"audited bytes")
                    self.assertEqual(verification_basis(root), before)

    def test_ready_to_resume_from_canonical_rows_without_receipt(self):
        expected = {"source": "verification/specimens/SPEC-0099.png", "scope": "representative", "mediaKind": "photo"}
        self.assertEqual(confirmed_associations({}, {"card": expected}, {"card": dict(expected)}), {"card"})
        self.assertEqual(confirmed_associations(
            {}, {"card": expected}, {"card": dict(expected, scope="exact-printing")}), set())
        rows = {"card": expected.copy()}
        merge(rows, "card", expected.copy())
        with self.assertRaisesRegex(ValueError, "conflicts"):
            merge(rows, "card", dict(expected, source="another specimen"))
        self.assertEqual(rows, {"card": expected})

    def test_intake_rejects_set_code_in_language_field(self):
        editions = {"EDITION:WEST:en:VIV": {"languageCode": "en", "localSetCode": "VIV"}}
        item = {"setEditionId": "EDITION:WEST:en:VIV", "collectorNumber": "131",
                "collectorNumberDenominator": "185", "markings": []}
        targets = {"a": {}, "b": {}}
        items = {"a": item, "b": dict(item, markings=["store stamp"])}
        row = {"scope": "representative", "setEditionId": item["setEditionId"], "localSetCode": "VIV",
               "number": "131/185", "languageCode": "VIV"}
        with self.assertRaisesRegex(ValueError, "language mismatch"):
            validate_targets(row, ["a"], targets, items, editions)
        row["languageCode"] = "en"
        validate_targets(row, ["a"], targets, items, editions)
        with self.assertRaisesRegex(ValueError, "marks|markings"):
            validate_targets(row, ["a", "b"], targets, items, editions)

    def test_native_crop_width_and_corner_mapping(self):
        points = [(10, 8), (629, 25), (620, 890), (19, 890)]
        stage = {"source": {"nativeDimensions": [640, 900]}, "faceExtraction": {
            "sourceCornersClockwiseTLTRBRBL": points, "outputDimensions": [601, 860]}}
        self.assertEqual(face_width(stage), 601)
        a, b, c, d, e, f, g, h = coefficients(points, (601, 860))
        for (x, y), (u, v) in zip([(0, 0), (600, 0), (600, 859), (0, 859)], points):
            divisor = g*x + h*y + 1
            self.assertAlmostEqual((a*x + b*y + c) / divisor, u)
            self.assertAlmostEqual((d*x + e*y + f) / divisor, v)
        stage["faceExtraction"]["outputDimensions"][0] = 602
        with self.assertRaisesRegex(ValueError, "exceeds"):
            face_width(stage)

    def test_image_path_cannot_escape_allowed_subdirectory(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            with self.assertRaisesRegex(ValueError, "Unsafe path"):
                local_path(root, "images/gallery/../any.webp", "images/gallery/")


if __name__ == "__main__":
    unittest.main()

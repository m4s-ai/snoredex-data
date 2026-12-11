"""The Instagram selection must reach one exact, owned archive photo."""
import copy
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import headline_stats, owner_photo_items
from check import load
from owner_photo import owner_specimen, verified_owner_photo


class OwnerPhotoTests(unittest.TestCase):
    def test_pilot_printings_and_unapproved_sources(self):
        model = load()
        for key, expected in (
            ("SPEC-0774", "item-bbea2621-c8f4-5647-b576-e309aa29d24a"),
            ("SPEC-0779", "item-b26a638d-ed89-538b-ab49-a5c879572f60"),
            ("SPEC-0780", "item-a2f8335e-94ff-54d2-8b10-5bdf55349451"),
        ):
            with self.subTest(specimen=key):
                self.assertEqual(owner_specimen(model, key)[1]["itemId"], expected)
        for key in ("SPEC-0641", "SPEC-0489"):
            with self.assertRaisesRegex(ValueError, "no documented"):
                owner_specimen(model, key)

    def test_collection_counts_and_exact_photo_badge(self):
        digest = "sha256:" + "a" * 64
        sample = {"heldBy": "collection owner", "recordedAt": "2026-12-07",
                  "citedBy": [], "photographSha256": digest}
        own = dict(sample, specimenId="SPEC-0001", photograph="SPEC-0001.jpg",
                   photographedBy="collection owner", photographedByBasis="owner attestation")
        unknown = dict(sample, specimenId="SPEC-0002", photograph="SPEC-0002.jpg")
        specimens = {row["specimenId"]: row for row in (own, unknown)}
        assets = [{"assetId": spec["specimenId"], "path": "verification/specimens/" + spec["photograph"],
                   "sha256": digest} for spec in (own, unknown)]
        cases = [("own-photo", "exact", own, ["CLAIM:specimen:SPEC-0001"]),
                 ("owner-held", "exact", unknown, ["CLAIM:specimen:SPEC-0002"]),
                 ("reused-image", "reference", own, []),
                 ("unmatched-asset", "exact", own, [])]
        printings = {"printings": [
            {"itemId": key, "imageAssetId": spec["specimenId"], "active": True, "sourcePrintingId": None,
             "itemKind": "verified-printing", "sourceClaimRefs": citations}
            for key, _, spec, citations in cases
        ]}
        rows = [{"rowId": key, "imageKind": kind, "image": "shown.png", "languageLabel": "English"}
                for key, kind, _, _ in cases]
        photos = owner_photo_items(rows, printings, {"assets": assets}, specimens)
        self.assertEqual(set(photos), {"own-photo"})
        self.assertEqual(headline_stats(rows, photos, specimens)[-2:],
                         [(2, "registered owner-held specimens"), (1, "documented owner photos shown")])

    def test_wrong_bytes_and_multiple_matches(self):
        model = load()
        specimen, item = owner_specimen(model, "SPEC-0774")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "verification/specimens" / specimen["photograph"]
            path.parent.mkdir(parents=True)
            content = b"synthetic archive fixture"
            path.write_bytes(content)
            with self.assertRaisesRegex(ValueError, "does not match"):
                verified_owner_photo(model, "SPEC-0774", root)
            model = copy.deepcopy(model)
            model["specimens"]["SPEC-0774"]["photographSha256"] = "sha256:" + sha256(content).hexdigest()
            self.assertEqual(verified_owner_photo(model, "SPEC-0774", root)[2], content)
        model["printings"]["printings"].append(dict(item, itemId="another-printing"))
        with self.assertRaisesRegex(ValueError, "found 2"):
            owner_specimen(model, "SPEC-0774")


if __name__ == "__main__":
    unittest.main()

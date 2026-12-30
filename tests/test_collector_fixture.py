"""Gate the published sample and the generated catalogue against the versioned schema and production fingerprint."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import fingerprint  # noqa: E402
from json_schema import errors  # noqa: E402


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def verify_catalogue(document, schema):
    if broken := list(errors(document, schema, schema, "catalogue")):
        raise ValueError("; ".join(broken[:5]))
    if document["meta"]["catalogueFingerprint"] != fingerprint(document):
        raise ValueError("catalogue: fingerprint does not match contents")


class CollectorFixtureTests(unittest.TestCase):
    def setUp(self):
        self.document = read("collector_catalogue.fixture.json")["catalogue"]
        self.schema = read("collector_catalogue.schema.json")

    def test_valid_document(self):
        verify_catalogue(self.document, self.schema)

    def test_generated_catalogue(self):
        verify_catalogue(read("collector_catalogue.json"), self.schema)

    def test_rejects_schema_valid_mutation(self):
        changed = copy.deepcopy(self.document)
        changed["meta"]["dataAsOf"] = "2026-08-25"
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            verify_catalogue(changed, self.schema)

    def test_rejects_invalid_structure_even_with_matching_fingerprint(self):
        changed = copy.deepcopy(self.document)
        del changed["meta"]["dataAsOf"]
        changed["meta"]["catalogueFingerprint"] = fingerprint(changed)
        with self.assertRaisesRegex(ValueError, "'dataAsOf' is a required property"):
            verify_catalogue(changed, self.schema)


if __name__ == "__main__":
    unittest.main()


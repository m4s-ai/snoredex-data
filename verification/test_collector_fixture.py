"""Gate the published sample and the generated catalogue against the versioned schema and production fingerprint."""
import copy
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import fingerprint  # noqa: E402

TYPE_NAMES = {dict: "object", list: "array", str: "string", bool: "boolean", int: "integer",
              float: "number", type(None): "null"}
# Draft 2020-12 default: format is an annotation. Fail if the contract introduces a new assertion.
KEYWORDS = {"$schema", "$id", "$defs", "$ref", "title", "description", "format", "type", "const",
            "enum", "minLength", "maxLength", "pattern", "uniqueItems", "items", "properties",
            "required", "additionalProperties", "allOf", "if", "then"}


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def encode(value):
    return json.dumps(value, sort_keys=True)


def check_scalar(value, rule, path):
    types = rule.get("type", tuple(TYPE_NAMES.values()))
    if isinstance(types, str):
        types = (types,)
    if TYPE_NAMES[type(value)] not in types:
        raise ValueError(f"{path}: expected {types}")
    if "const" in rule and encode(rule["const"]) != encode(value):
        raise ValueError(f"{path}: unexpected constant")
    if "enum" in rule and encode(value) not in map(encode, rule["enum"]):
        raise ValueError(f"{path}: not an allowed value")
    if isinstance(value, str) and not (
        rule.get("minLength", 0) <= len(value) <= rule.get("maxLength", len(value))
        and re.search(rule.get("pattern", ""), value)
    ):
        raise ValueError(f"{path}: invalid string length or pattern")


def check_children(value, rule, schema, path):
    if isinstance(value, dict):
        properties = rule.get("properties", {})
        missing = set(rule.get("required", ())) - value.keys()
        if missing:
            raise ValueError(f"{path}: missing keys {sorted(missing)}")
        if rule.get("additionalProperties") is False and value.keys() - properties.keys():
            raise ValueError(f"{path}: unexpected keys {sorted(value.keys() - properties.keys())}")
        for key in value.keys() & properties.keys():
            check_rule(value[key], properties[key], schema, f"{path}.{key}")
    if isinstance(value, list):
        if rule.get("uniqueItems") and len(set(map(encode, value))) != len(value):
            raise ValueError(f"{path}: duplicate items")
        if "items" in rule:
            for index, child in enumerate(value):
                check_rule(child, rule["items"], schema, f"{path}[{index}]")


def check_rule(value, rule, schema, path):
    if unsupported := rule.keys() - KEYWORDS:
        raise AssertionError(f"{path}: unsupported contract keywords {sorted(unsupported)}")
    if "$ref" in rule:
        ref = rule["$ref"]
        assert ref.startswith("#/$defs/") and ref.count("/") == 2, ref
        check_rule(value, schema["$defs"][ref.rsplit("/", 1)[1]], schema, path)
    check_scalar(value, rule, path)
    check_children(value, rule, schema, path)
    for branch in rule.get("allOf", []):
        check_rule(value, branch, schema, path)
    if "if" in rule:
        try:
            check_rule(value, rule["if"], schema, path)
        except ValueError:
            return
        if "then" in rule:
            check_rule(value, rule["then"], schema, path)


def verify_catalogue(document, schema):
    check_rule(document, schema, schema, "catalogue")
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
        with self.assertRaisesRegex(ValueError, "missing keys"):
            verify_catalogue(changed, self.schema)


if __name__ == "__main__":
    unittest.main()


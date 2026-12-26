"""The JSON Schemas of data/ and the records beside it, and the small validator that reads them.

It covers the Draft 2020-12 keywords the repository's schemas use and refuses any other, so a schema
cannot state something nothing checks. `format` is an annotation, as in the default dialect.
"""

from __future__ import annotations

import functools
import json
import re
from pathlib import Path

SCHEMAS = Path(__file__).resolve().parents[1] / "data" / "schemas"
TYPE_NAMES = {dict: "object", list: "array", str: "string", bool: "boolean", int: "integer",
              float: "number", type(None): "null"}
KEYWORDS = {"$schema", "$id", "$defs", "$ref", "title", "description", "format", "type", "const",
            "enum", "minLength", "maxLength", "minItems", "maxItems", "pattern", "uniqueItems", "items",
            "properties", "required", "additionalProperties", "allOf", "anyOf", "if", "then"}


@functools.lru_cache(maxsize=None)
def read_schema(name: str) -> dict:
    return json.loads((SCHEMAS / f"{name}.schema.json").read_text(encoding="utf-8"))


def vocabulary(name: str) -> frozenset:
    """The values one closed list of vocabularies.schema.json allows."""
    return frozenset(read_schema("vocabularies")["$defs"][name]["enum"])


def encode(value) -> str:
    return json.dumps(value, sort_keys=True)


def resolve(ref: str, root: dict) -> tuple[dict, dict]:
    """The rule a reference names and the document it stands in."""
    file, _, name = ref.partition("#/$defs/")
    if file:
        root = read_schema(file.removesuffix(".schema.json"))
    return root["$defs"][name], root


def allowed_types(rule: dict) -> tuple:
    types = rule.get("type", tuple(TYPE_NAMES.values()))
    types = (types,) if isinstance(types, str) else tuple(types)
    return (*types, "integer") if "number" in types else types


def scalar_errors(value, rule: dict, path: str):
    if TYPE_NAMES[type(value)] not in allowed_types(rule):
        yield f"{path}: {value!r} is not {rule['type']}"
    if "const" in rule and encode(rule["const"]) != encode(value):
        yield f"{path}: {value!r} is not {rule['const']!r}"
    if "enum" in rule and encode(value) not in map(encode, rule["enum"]):
        yield f"{path}: {value!r} is not an allowed value"
    if isinstance(value, str):
        yield from text_errors(value, rule, path)


def text_errors(value: str, rule: dict, path: str):
    if not rule.get("minLength", 0) <= len(value) <= rule.get("maxLength", len(value)):
        yield f"{path}: {value!r} has the wrong length"
    if "pattern" in rule and not re.search(rule["pattern"], value):
        yield f"{path}: {value!r} does not match {rule['pattern']}"


def object_errors(value: dict, rule: dict, root: dict, path: str):
    properties, extra = rule.get("properties", {}), rule.get("additionalProperties", True)
    yield from (f"{path}: missing {key}" for key in rule.get("required", ()) if key not in value)
    for key, child in value.items():
        if key in properties:
            yield from errors(child, properties[key], root, f"{path}.{key}")
        elif extra is False:
            yield f"{path}: unknown field {key}"
        elif isinstance(extra, dict):
            yield from errors(child, extra, root, f"{path}.{key}")


def array_errors(value: list, rule: dict, root: dict, path: str):
    if not rule.get("minItems", 0) <= len(value) <= rule.get("maxItems", len(value)):
        yield f"{path}: wrong number of items"
    if rule.get("uniqueItems") and len(set(map(encode, value))) != len(value):
        yield f"{path}: duplicate items"
    if "items" in rule:
        for index, child in enumerate(value):
            yield from errors(child, rule["items"], root, f"{path}[{index}]")


def branch_errors(value, rule: dict, root: dict, path: str):
    for branch in rule.get("allOf", ()):
        yield from errors(value, branch, root, path)
    if "anyOf" in rule and all(any(errors(value, branch, root, path)) for branch in rule["anyOf"]):
        yield f"{path}: {value!r} fits none of the allowed forms"
    if "if" in rule and not any(errors(value, rule["if"], root, path)):
        yield from errors(value, rule.get("then", {}), root, path)


def errors(value, rule: dict, root: dict, path: str = "$"):
    """Every way `value` breaks `rule`, a part of the schema document `root`."""
    if unsupported := rule.keys() - KEYWORDS:
        raise AssertionError(f"{path}: unsupported schema keywords {sorted(unsupported)}")
    if "$ref" in rule:
        yield from errors(value, *resolve(rule["$ref"], root), path)
    yield from scalar_errors(value, rule, path)
    if isinstance(value, dict):
        yield from object_errors(value, rule, root, path)
    elif isinstance(value, list):
        yield from array_errors(value, rule, root, path)
    yield from branch_errors(value, rule, root, path)

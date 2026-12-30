"""The JSON Schemas of data/ and the records beside it, read with the jsonschema package.

`format` is an annotation, as in the default dialect. The package (requirements-check.txt) is loaded only to
validate, so building and publishing run without it.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path

SCHEMAS = Path(__file__).resolve().parents[1] / "data" / "schemas"
VALIDATORS = {}  # id(root) -> its validator, which keeps the document alive and so the id its own


@functools.lru_cache(maxsize=None)
def read_schema(name: str) -> dict:
    return json.loads((SCHEMAS / f"{name}.schema.json").read_text(encoding="utf-8"))


def vocabulary(name: str) -> frozenset:
    """The values one closed list of vocabularies.schema.json allows."""
    return frozenset(read_schema("vocabularies")["$defs"][name]["enum"])


@functools.lru_cache(maxsize=None)
def registry():
    """The schemas of data/schemas/ by their `$id`, so a reference between them needs no network."""
    from referencing import Registry
    names = [path.name.removesuffix(".schema.json") for path in SCHEMAS.glob("*.schema.json")]
    return Registry().with_contents((schema["$id"], schema) for schema in map(read_schema, names))


def validator(root: dict):
    if id(root) not in VALIDATORS:
        from jsonschema import Draft202012Validator
        Draft202012Validator.check_schema(root)
        VALIDATORS[id(root)] = Draft202012Validator(root, registry=registry())
    return VALIDATORS[id(root)]


def errors(value, rule: dict, root: dict, path: str = "$"):
    """Every way `value` breaks `rule`, a part of the schema document `root`."""
    for error in validator(root).evolve(schema=rule).iter_errors(value):
        yield f"{path}{error.json_path[1:]}: {error.message}"

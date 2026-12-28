# Test model

`python scripts/check.py --selftest` breaks this small model once per rule and expects that rule to fire. It is
a fixed excerpt of `data/`, so a new card, photograph or date never disturbs the selftest. It is no evidence, is
never published and is not updated when `data/` changes.

- A schema or format change migrates these files with `data/`; the selftest first checks that the untouched model
  satisfies every rule.
- A new rule needs a record here that its negative case can break. Copy one from `data/` with what it references.
- The photographs and evidence files it names are not here; the selftest counts them as present.

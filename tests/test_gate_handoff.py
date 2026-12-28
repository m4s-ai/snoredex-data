#!/usr/bin/env python3
"""The gate manifest binds the published artifact to the checked commit, and dispatched runs stay findable."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
from gate_manifest import build_manifest, manifest_fingerprint, validate_directory, validate_manifest
from test_inbox_ci import pull_request_paths, starts


ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    with tempfile.TemporaryDirectory() as directory:
        temp = Path(directory)
        linux = build_manifest(
            commit=commit, gate_level="L4", runner_os="Linux", workflow="test", run_id="test-run",
            generated_at="2026-01-01T00:00:00Z",
        )
        windows = build_manifest(
            commit=commit, gate_level="L4", runner_os="Windows", workflow="test", run_id="test-run",
            generated_at="2026-01-01T00:00:01Z",
        )
        expected = {"expected_commit": commit, "expected_gate": "L4"}
        assert not validate_manifest(linux, **expected)
        other_commit = ("1" if commit[0] == "0" else "0") + commit[1:]
        assert validate_manifest(linux, **(expected | {"expected_commit": other_commit})) == [
            "commit differs from the checked-out publication commit",
        ]
        assert validate_manifest(linux, **(expected | {"expected_gate": "L3"})) == [
            "gateLevel differs from expected L3",
        ]

        (temp / "gate-manifest-Linux.json").write_text(json.dumps(linux), encoding="utf-8", newline="\n")
        assert validate_directory(temp, **expected, minimum=2) == ["expected at least 2 gate manifests, found 1"]
        (temp / "gate-manifest-Windows.json").write_text(json.dumps(windows), encoding="utf-8", newline="\n")
        assert not validate_directory(temp, **expected, minimum=2)

        tampered = dict(linux, gateResult="failed")
        assert "manifestFingerprint does not match the manifest bytes" in validate_manifest(tampered, **expected)
        tampered["manifestFingerprint"] = manifest_fingerprint(tampered)
        assert validate_manifest(tampered, **expected) == ["gateResult is not passed"]

        tampered = dict(linux, catalogueFingerprint="sha256:stale")
        tampered["manifestFingerprint"] = manifest_fingerprint(tampered)
        assert validate_manifest(tampered, **expected) == [
            "catalogueFingerprint differs from the catalogue this checkout builds",
        ]

        tampered = dict(linux, catalogueDigest="sha256:other-bytes")  # same content, other bytes
        tampered["manifestFingerprint"] = manifest_fingerprint(tampered)
        assert validate_manifest(tampered, **expected) == [
            "catalogueDigest differs from the catalogue this checkout builds",
        ]

    # #673: the photo inbox's intake run finds its own dispatched run by the request token in its title
    for name, title in (("pages.yml", "Publish site"), ("yourls-pilot.yml", "Provision Snoredex short links")):
        workflow = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
        assert f"\nrun-name: {title} ${{{{ inputs.request }}}}\n" in workflow, title
    # the browser suite starts for its own modules and for the scripts the pages are built with (#1276)
    ui_paths = pull_request_paths("ui-pr.yml")
    suite = (ROOT / "tests" / "test_site.py").read_text(encoding="utf-8")
    modules = set(re.findall(r"^\s*from (\w+) import", suite, re.M))
    for path in (f"{folder}/{module}.py" for folder in ("tests", "scripts") for module in modules):
        assert not (ROOT / path).exists() or starts(ui_paths, [path]), path
    assert not starts(ui_paths, ["README.md", "tests/test_prose.py"])
    assert starts(ui_paths, ["README.md", "scripts/wanted.py"])
    print("gate handoff passed: tampered, stale and missing manifests are refused")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

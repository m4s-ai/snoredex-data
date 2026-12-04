#!/usr/bin/env python3
"""Regression tests for the CI-to-Pages gate and artifact handoff contract."""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path

from gate_manifest import build_manifest, manifest_fingerprint, validate_directory, validate_manifest


ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    with tempfile.TemporaryDirectory() as directory:
        temp = Path(directory)
        committed_catalogue = temp / "collector_catalogue.json"
        committed_catalogue.write_bytes(subprocess.check_output(
            ["git", "show", f"{commit}:collector_catalogue.json"], cwd=ROOT,
        ))
        linux = build_manifest(
            commit=commit, gate_level="L4", runner_os="Linux", workflow="test", run_id="test-run",
            generated_at="2026-01-01T00:00:00Z", catalogue=committed_catalogue,
        )
        windows = build_manifest(
            commit=commit, gate_level="L4", runner_os="Windows", workflow="test", run_id="test-run",
            generated_at="2026-01-01T00:00:01Z", catalogue=committed_catalogue,
        )
        assert not validate_manifest(
            linux, catalogue=committed_catalogue, expected_commit=commit, expected_gate="L4"
        )
        (temp / "gate-manifest-Linux.json").write_text(json.dumps(linux), encoding="utf-8", newline="\n")
        (temp / "gate-manifest-Windows.json").write_text(json.dumps(windows), encoding="utf-8", newline="\n")
        assert not validate_directory(
            temp, catalogue=committed_catalogue,
            expected_commit=commit, expected_gate="L4", minimum=2,
        )

        tampered = dict(linux)
        tampered["gateResult"] = "failed"
        assert "gateResult is not passed" in validate_manifest(
            tampered, catalogue=committed_catalogue, expected_commit=commit
        )
        # re-signed after the change, so the catalogue check alone must catch it
        tampered = dict(linux, catalogueFingerprint="sha256:stale")
        tampered["manifestFingerprint"] = manifest_fingerprint(tampered)
        assert validate_manifest(tampered, catalogue=committed_catalogue, expected_commit=commit,
                                 expected_gate="L4") == ["catalogueFingerprint differs from the checked-out catalogue"]

    release = (ROOT / ".github" / "workflows" / "release-gate.yml").read_text(encoding="utf-8")
    pages = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
    assert "push:" in release and "branches: [main]" in release
    assert "github.event_name != 'pull_request'" in release
    assert "python scripts/regen.py --check" in release
    # Data PRs keep live-data checks; L4 and the weekly run execute every selftest.
    assert "--memo" not in release and release.count("path: .git/snoredex-memo") == 2, "release gate memo scope"
    gate, post_push = release.split("\n  post-push:\n", 1)
    steps = gate.split("\n      - ")

    def step_with(command):
        step, = (part for part in steps if command in part)
        return step

    assert "if: runner.os == 'Linux' && env.GATE_LEVEL == 'L4'" in step_with("python -m pip install")
    assert "matrix:\n        os: [ubuntu-latest, windows-latest]" in release
    assert "runner.os == 'Linux' && github.event_name != 'pull_request'" in release
    assert "post-push" in release and "P6/P7" in release
    assert "python verification/publication_audit.py --published 2>&1" in release
    assert 'python scripts/regen.py --check --base "${PR_BASE}"' in release
    assert "  schedule:\n" in release
    assert "steps.scanner.outputs.key" in release and "hashFiles('verification/sensitive_scan.py')" not in release
    assert "steps.scanner.outputs.key }}-${{ runner.os }}" in release, "a tree-only Windows cache cannot win the Linux history save"
    history = step_with('python verification/publication_audit.py --candidate')
    assert "if: runner.os == 'Linux'\n" in history
    assert "python verification/publication_audit.py --published" in history
    assert 'python verification/publication_audit.py --candidate "${PR_HEAD}"' in history
    manifest = step_with("python verification/gate_manifest.py")
    upload_manifest = step_with("path: _gate/gate-manifest-")
    for step in (manifest, upload_manifest):
        assert "if: env.GATE_LEVEL == 'L4'\n" in step
    assert steps.index(history) < steps.index(manifest) < steps.index(upload_manifest)
    # #467: audit GitHub's published PR heads after fetching them.
    fetch = "git fetch --no-tags origin '+refs/pull/*/head:refs/remotes/origin/pull/*/head'"
    assert post_push.index(fetch) < post_push.index("python verification/publication_audit.py --published")
    assert "actions/upload-artifact@v7" in release
    assert "name: pages-artifact\n          path: _site\n          include-hidden-files: true" in release
    assert "actions/download-artifact@v8" in pages
    # #681: one generation of each artifact action across every workflow, so the gate, Pages and the
    # YOURLS run hand over artifacts the same way (ZIP, dotfiles, digest check on download)
    every = "".join(path.read_text(encoding="utf-8") for path in (ROOT / ".github" / "workflows").glob("*.yml"))
    for action in ("upload-artifact", "download-artifact"):
        versions = set(re.findall(rf"actions/{action}@(v[0-9.]+)", every))
        assert len(versions) == 1, (action, versions)
    # Finishing the artifact job before deploying also lets a deploy-only retry reuse its output.
    assert "\n  package:\n" in pages, "the Pages artifact must be uploaded in a separate job"
    package, deploy = pages.split("\n  package:\n", 1)[1].split("\n  deploy:\n", 1)
    assert "    needs: gate\n" in package and "    needs: package\n" in deploy
    assert "    env:\n      PAGES_ARTIFACT: github-pages-${{ github.run_attempt }}" in package
    assert "    outputs:\n      artifact_name: ${{ env.PAGES_ARTIFACT }}" in package
    upload = "actions/upload-pages-artifact@v5\n        with:\n          name: ${{ env.PAGES_ARTIFACT }}"
    assert upload + "\n          path: _site\n          include-hidden-files: true" in package
    assert package.index("python verification/gate_manifest.py") < package.index(upload)
    assert "actions/upload-pages-artifact" not in deploy
    assert "actions/deploy-pages@v5\n        with:\n          artifact_name: ${{ needs.package.outputs.artifact_name }}" in deploy
    assert "pages-artifact" in pages
    assert "--check-dir" in pages and "--expected-gate L4" in pages
    assert "python scripts/build.py" not in package and "python scripts/regen.py" not in package
    assert "collector_deployment.py" in pages and "publication_gate.py" in pages
    # #673: the photo inbox's intake run finds its own dispatched run by the request token in its title
    yourls = (ROOT / ".github" / "workflows" / "yourls-pilot.yml").read_text(encoding="utf-8")
    for workflow, title in ((pages, "Publish site"), (yourls, "Provision Snoredex short links")):
        assert f"\nrun-name: {title} ${{{{ inputs.request }}}}\n" in workflow, title
        assert "      request:\n" in workflow.split("\npermissions:", 1)[0], title
    # #679: a failed neighbour must not discard successful per-item results.
    assert re.search(r"- uses: actions/upload-artifact@v7\n        if: always\(\)", yourls)
    ui = (ROOT / ".github" / "workflows" / "ui-pr.yml").read_text(encoding="utf-8")
    assert "ui-browser (chromium)" in ui
    assert "python verification/test_site.py" in ui
    # the browser suite's own modules start it too (#1276 added test_comparison.py and comparison.html)
    suite = (ROOT / "verification" / "test_site.py").read_text(encoding="utf-8")
    for module in re.findall(r"^\s*from (\w+) import", suite, re.M):
        if (ROOT / "verification" / f"{module}.py").exists():
            assert f"      - verification/{module}.py\n" in ui, module
    assert "      - comparison.html\n" in ui
    print("gate handoff contract passed: PR=L3, push=P6/P7, Pages=L4 artifact handoff")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

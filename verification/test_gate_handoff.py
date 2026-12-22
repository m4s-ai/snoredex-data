#!/usr/bin/env python3
"""Regression tests for the CI-to-Pages gate and artifact handoff contract."""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path

from gate_manifest import build_manifest, manifest_fingerprint, validate_directory, validate_manifest
from test_inbox_ci import pull_request_paths, starts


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
        expected = {"catalogue": committed_catalogue, "expected_commit": commit, "expected_gate": "L4"}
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
            "catalogueFingerprint differs from the checked-out catalogue",
        ]

        # Preserve the JSON and its semantic fingerprint while changing the downloaded bytes.
        downloaded_catalogue = temp / "downloaded-catalogue.json"
        downloaded_catalogue.write_bytes(committed_catalogue.read_bytes() + b"\n")
        assert validate_manifest(linux, **(expected | {"catalogue": downloaded_catalogue})) == [
            "catalogueDigest differs from the checked-out catalogue",
            "checked commit does not contain the exact collector catalogue bytes",
        ]

    release = (ROOT / ".github" / "workflows" / "release-gate.yml").read_text(encoding="utf-8")
    pages = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
    assert "push:" in release and "branches: [main]" in release
    # Data PRs keep live-data checks; L4 and the weekly run execute every selftest.
    gate, post_push = release.split("\n  post-push:\n", 1)
    assert "--memo" not in release
    assert all("path: .git/snoredex-memo" in job for job in (gate, post_push))
    steps = gate.split("\n      - ")

    def step_with(steps, command):
        step, = (part for part in steps if command in part)
        return step

    for command in ("python -m pip install", "python verification/test_site.py"):
        assert "if: runner.os == 'Linux' && env.GATE_LEVEL == 'L4'" in step_with(steps, command)
    assert "matrix:\n        os: [ubuntu-latest, windows-latest]" in release
    assert "runner.os == 'Linux' && github.event_name != 'pull_request'" in release
    regen = step_with(steps, "python scripts/regen.py --check")
    assert 'python scripts/regen.py --check --base "${PR_BASE}"' in regen
    assert "python scripts/regen.py --check" in {line.strip() for line in regen.splitlines()}
    # #1481: only a Windows PR gate is shallow, and it fetches the real PR base before regen.py diffs it;
    # L4, the weekly run and Linux (the history audit) keep the full history.
    checkout = step_with(steps, "uses: actions/checkout@")
    assert ("fetch-depth: ${{ (github.event_name == 'pull_request' && matrix.os == 'windows-latest') && 1 || 0 }}"
            in checkout)
    base = step_with(steps, 'git fetch --no-tags --depth=1 origin "${PR_BASE}"')
    assert "if: github.event_name == 'pull_request' && runner.os == 'Windows'" in base
    assert steps.index(checkout) < steps.index(base) < steps.index(regen)
    assert "  schedule:\n" in release
    assert "steps.scanner.outputs.key" in release and "hashFiles('verification/sensitive_scan.py')" not in release
    assert "steps.scanner.outputs.key }}-${{ runner.os }}" in release, "a tree-only Windows cache cannot win the Linux history save"
    history = step_with(steps, "python verification/publication_audit.py --candidate")
    assert "if: runner.os == 'Linux'" in {line.strip() for line in history.splitlines()}
    assert "python verification/publication_audit.py --published" in history
    assert 'python verification/publication_audit.py --candidate "${PR_HEAD}"' in history
    manifest = step_with(steps, "python verification/gate_manifest.py")
    upload_manifest = step_with(steps, "path: _gate/gate-manifest-")
    for step in (manifest, upload_manifest):
        assert "if: env.GATE_LEVEL == 'L4'" in {line.strip() for line in step.splitlines()}
    assert steps.index(history) < steps.index(manifest) < steps.index(upload_manifest)
    # #467: audit GitHub's published PR heads after fetching them, but only this repository's own: a
    # stranger's fork PR must not block the owner's publication.
    assert "+refs/pull/*/head" not in release, "a wildcard would fetch fork heads too"
    own = "select(.head.repo.full_name == env.GITHUB_REPOSITORY)"
    fetch = 'git fetch --no-tags --stdin origin < "${RUNNER_TEMP}/own-pull-heads.txt"'
    release_fetch = step_with(steps, fetch)
    assert own in release_fetch and steps.index(release_fetch) < steps.index(history)
    assert post_push.index(own) < post_push.index(fetch) < post_push.index("python verification/publication_audit.py --published")
    release_upload = step_with(steps, "name: pages-artifact")
    assert "uses: actions/upload-artifact@" in release_upload
    assert {"path: _site", "include-hidden-files: true"} <= {line.strip() for line in release_upload.splitlines()}
    # #681: one generation of each artifact action across every workflow, so the gate, Pages and the
    # YOURLS run hand over artifacts the same way (ZIP, dotfiles, digest check on download)
    every = "".join(path.read_text(encoding="utf-8") for path in (ROOT / ".github" / "workflows").glob("*.yml"))
    for action in ("upload-artifact", "download-artifact"):
        versions = set(re.findall(rf"actions/{action}@(v[0-9.]+)", every))
        assert len(versions) == 1, (action, versions)
    approval, gate_and_delivery = pages.split("\n  gate:\n", 1)
    pages_gate, delivery = gate_and_delivery.split("\n  package:\n", 1)
    assert 'python verification/publication_gate.py --actual-visibility "${actual}"' in approval
    assert {"needs: approval", "uses: ./.github/workflows/release-gate.yml"} <= {
        line.strip() for line in pages_gate.splitlines()
    }
    # Finishing the artifact job before deploying also lets a deploy-only retry reuse its output.
    package, deploy = delivery.split("\n  deploy:\n", 1)
    package_lines = {line.strip() for line in package.splitlines()}
    assert {"needs: gate", "PAGES_ARTIFACT: github-pages-${{ github.run_attempt }}",
            "artifact_name: ${{ env.PAGES_ARTIFACT }}"} <= package_lines
    package_steps = package.split("\n      - ")
    download = step_with(package_steps, "name: pages-artifact")
    manifests = step_with(package_steps, "pattern: gate-manifest-*")
    assert "uses: actions/download-artifact@" in download and "path: _site" in download
    assert "uses: actions/download-artifact@" in manifests and "path: _gate" in manifests
    verify = step_with(package_steps, "python verification/gate_manifest.py")
    assert all(argument in verify for argument in (
        "--check-dir _gate", '--commit "${GITHUB_SHA}"', "--expected-gate L4", "--minimum 2",
        "python scripts/publish.py --out _site --verify", "collector_deployment.py", "publication_gate.py",
    ))
    upload = step_with(package_steps, "uses: actions/upload-pages-artifact@")
    assert {"name: ${{ env.PAGES_ARTIFACT }}", "path: _site", "include-hidden-files: true"} <= {
        line.strip() for line in upload.splitlines()
    }
    assert max(map(package_steps.index, (download, manifests))) < package_steps.index(verify) < package_steps.index(upload)
    assert "needs: package" in deploy
    assert "actions/upload-pages-artifact" not in deploy
    deploy_step = step_with(deploy.split("\n      - "), "uses: actions/deploy-pages@")
    assert "artifact_name: ${{ needs.package.outputs.artifact_name }}" in deploy_step
    assert "python scripts/build.py" not in package and "python scripts/regen.py" not in package
    # #673: the photo inbox's intake run finds its own dispatched run by the request token in its title
    yourls = (ROOT / ".github" / "workflows" / "yourls-pilot.yml").read_text(encoding="utf-8")
    for workflow, title in ((pages, "Publish site"), (yourls, "Provision Snoredex short links")):
        assert f"\nrun-name: {title} ${{{{ inputs.request }}}}\n" in workflow, title
        assert "      request:\n" in workflow.split("\npermissions:", 1)[0], title
    # #679: a failed neighbour must not discard successful per-item results.
    assert re.search(r"- uses: actions/upload-artifact@[^\n]+\n\s+if: always\(\)", yourls)
    ui = (ROOT / ".github" / "workflows" / "ui-pr.yml").read_text(encoding="utf-8")
    assert "ui-browser (chromium)" in ui
    assert "python verification/test_site.py" in ui
    # the browser suite's own modules start it too (#1276 added test_comparison.py and comparison.html)
    suite = (ROOT / "verification" / "test_site.py").read_text(encoding="utf-8")
    for module in re.findall(r"^\s*from (\w+) import", suite, re.M):
        if (ROOT / "verification" / f"{module}.py").exists():
            assert f"      - verification/{module}.py\n" in ui, module
    ui_paths = pull_request_paths("ui-pr.yml")
    assert ui_paths, "the browser gate filters its pull requests"
    for path in (
        "comparison.html", "scripts/cardcorpus_snapshot.py", "scripts/check.py", "scripts/collection.py",
        "scripts/expect.py", "scripts/owner_photo.py", "scripts/wanted.py", "templates/schema.sql",
        ".github/ISSUE_TEMPLATE/config.yml", ".github/workflows/ui-pr.yml",
    ):
        assert starts(ui_paths, [path]), path
    assert not starts(ui_paths, ["README.md", "verification/test_prose.py"])
    assert starts(ui_paths, ["README.md", "scripts/wanted.py"])
    print("gate handoff contract passed: PR=L3, push=P6/P7, Pages=L4 artifact handoff")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

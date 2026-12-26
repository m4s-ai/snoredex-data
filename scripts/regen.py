#!/usr/bin/env python3
"""Build and check the data, selected code selftests and publication tree before committing.

    python scripts/regen.py          # write the outputs with build.py, then run every check
    python scripts/regen.py --check  # observational: build.py --check instead of writing (what CI calls)
    python scripts/regen.py --photos DIR  # its model check also verifies the photo archive (intake, #677)
    python scripts/regen.py --check --base origin/main  # retain every live-data gate; skip unchanged-code tests

Exit code is non-zero when any step fails. The browser suite (verification/test_site.py) and the
Pages artifact steps (publish.py, gate_manifest.py, publication_gate.py) stay in the workflows.
P6/P7 run once on the final commit with verification/publication_audit.py. With no --base, all
selftests run. CI uses --base only for PRs; the weekly and L4 publication runs always use the full suite.
"""
from __future__ import annotations

import argparse
import fnmatch
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = (
    ("scripts/check.py",),
    ("scripts/check.py", "--selftest"),
    ("scripts/collection.py", "selftest"),
    ("scripts/expect.py", "--selftest"),
    ("scripts/expect.py", "--baseline"),  # data-dependent: every catalogued finish is expected or known
    ("scripts/build.py",),  # --check is appended under --check
    ("verification/test_build_summary.py",),
    ("verification/test_collector_fixture.py",),
    ("verification/test_wanted.py",),
    ("verification/test_owner_photo.py",),
    ("verification/test_publish_assets.py",),
    ("verification/test_yourls.py",),
    ("verification/test_complexity.py",),
    ("verification/test_gallery_workflow.py",),
    ("verification/test_sensitive_scan.py",),
    ("verification/test_gate_handoff.py",),
    ("verification/test_regen.py",),
    ("verification/test_inbox_ci.py",),
    ("verification/photo_inbox/test_posting.py",),
    ("verification/test_links.py",),
    ("verification/test_prose.py",),
    ("verification/publication_audit.py", "--tree-only"),
)

CORE_STEPS = {("scripts/check.py",), ("scripts/build.py",), ("verification/test_links.py",),
              ("verification/test_prose.py",), ("scripts/expect.py", "--baseline"),
              ("verification/publication_audit.py", "--tree-only")}
DATA_ONLY_PATHS = ("data/*.json", "images/**", "verification/specimens.json",
                   "verification/owner_adjudications.json", "verification/wanted_log.json",
                   "verification/evidence/**", "*.md",
                   "collector_catalogue.json", "index.html", "gallery.html", "wanted.html", "snoredex.sqlite",
                   "snoredex-tracker-template.sqlite", "publication-decisions.json")


def changed_paths(base: str) -> list[str]:
    """Include staged, unstaged, deleted and new files; a missing base fails rather than skipping tests."""
    commands = (["git", "diff", "--no-renames", "--name-only", "-z", base, "--"],
                ["git", "ls-files", "--others", "--exclude-standard", "-z"])
    return [path.decode("utf-8", errors="surrogateescape") for command in commands
            for path in subprocess.check_output(command, cwd=ROOT).split(b"\0") if path]


def selected_steps(paths: list[str] | None) -> tuple:
    code = (".py", ".sql", ".js", ".css", ".yaml", ".yml", ".toml", ".lock", ".schema.json")
    data_only = paths is not None and not any(path.endswith(code) for path in paths) and all(
        any(fnmatch.fnmatchcase(path, pattern) for pattern in DATA_ONLY_PATHS) for path in paths)
    return tuple(step for step in STEPS if not data_only or step in CORE_STEPS)


def step_command(step: tuple, check: bool, photos: Path | None) -> list[str]:
    """One step as it runs: build.py observational under --check, the model check with the archive."""
    if check and step == ("scripts/build.py",):
        return [*step, "--check"]
    if photos and step == ("scripts/check.py",):
        return [*step, "--photos", str(photos)]
    return list(step)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="write nothing; fail if an output is stale")
    parser.add_argument("--photos", type=Path, metavar="DIR", help="also verify the originals in a photo checkout")
    parser.add_argument("--base", metavar="REF", help="skip code selftests for a purely data/documentation change against REF")
    args = parser.parse_args()
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "GIT_OPTIONAL_LOCKS": "0"}
    try:
        steps = selected_steps(changed_paths(args.base) if args.base else None)
    except subprocess.CalledProcessError:
        print("regen.py: cannot establish changed paths; run without --base for the full suite", file=sys.stderr)
        return 1
    print(f"gate: {len(steps)}/{len(STEPS)} steps; history is checked once after commit", flush=True)
    for step in steps:
        command = step_command(step, args.check, args.photos)
        print(f"=== {' '.join(command)}", flush=True)
        if subprocess.run([sys.executable, *command], cwd=ROOT, env=env).returncode:
            print(f"regen.py: FAILED at {' '.join(command)}")
            return 1
    print("regen.py: OK. Outputs, selected checks and publication tree pass; P6/P7 require the final commit audit.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

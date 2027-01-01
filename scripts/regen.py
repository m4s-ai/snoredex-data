#!/usr/bin/env python3
"""Build and check the data, selected code selftests and publication tree before committing.

    python scripts/regen.py          # build the outputs, then run every check (what CI calls)
    python scripts/regen.py --photos DIR  # its model check also verifies the photo archive (intake, #677)
    python scripts/regen.py --base origin/main  # retain every live-data gate; skip unchanged-code tests

Exit code is non-zero when any step fails. The browser suite (tests/test_site.py) and the
Pages artifact steps (publish.py, gate_manifest.py, publication_gate.py) stay in the workflows.
P6, P7 and P9 run once on the final commit with verification/publication_audit.py. With no --base, all
selftests run. CI uses --base only for PRs; the weekly and L4 publication runs always use the full suite.
"""
from __future__ import annotations

import argparse
import fnmatch
import importlib.util
import os
import shutil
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
    ("scripts/build.py",),  # the outputs Git ignores; the later steps read them
    ("tests/test_build_summary.py",),
    ("tests/test_collector_fixture.py",),
    ("tests/test_wanted.py",),
    ("tests/test_owner_photo.py",),
    ("tests/test_publish_assets.py",),
    ("tests/test_card_pages.py",),
    ("tests/test_discovery.py",),
    ("tests/test_language_pages.py",),
    ("tests/test_name_page.py",),
    ("tests/test_artwork_pages.py",),
    ("tests/test_news.py",),
    ("tests/test_site_frame.py",),
    ("tests/test_yourls.py",),
    ("-m", "ruff", "check", "--no-cache", "."),
    ("-m", "ty", "check"),  # ty.toml: scripts/ only; skipped with a note where ty is not installed
    ("scripts/check_site_types.py",),  # jsconfig.json: site/ only; skipped with a note where Node.js is missing
    ("tests/test_gallery_workflow.py",),
    ("tests/test_sensitive_scan.py",),
    ("tests/test_gate_handoff.py",),
    ("tests/test_regen.py",),
    ("tests/test_inbox_ci.py",),
    ("tests/test_shared_colours.py",),
    ("apps/photo_inbox/test_posting.py",),
    ("tests/test_links.py",),
    ("tests/test_prose.py",),
    ("tests/test_agent_rules.py",),
    ("verification/publication_audit.py", "--tree-only"),
)

# What reads the live data runs whenever the data changes, so a conflict shows in that pull request and not
# first in the publication run, which always takes every step.
CORE_STEPS = {("scripts/check.py",), ("scripts/build.py",), ("tests/test_links.py",),
              ("tests/test_prose.py",), ("tests/test_agent_rules.py",), ("scripts/expect.py", "--baseline"),
              ("tests/test_build_summary.py",), ("tests/test_collector_fixture.py",), ("tests/test_wanted.py",),
              ("tests/test_owner_photo.py",), ("tests/test_card_pages.py",), ("tests/test_discovery.py",),
              ("tests/test_language_pages.py",), ("tests/test_name_page.py",), ("tests/test_artwork_pages.py",), ("tests/test_news.py",),
              ("tests/test_site_frame.py",), ("tests/test_yourls.py",),
              ("verification/publication_audit.py", "--tree-only")}
DATA_ONLY_PATHS = ("data/*.json", "images/**", "verification/evidence/**", "*.md", "publication-decisions.json")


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


def step_command(step: tuple, photos: Path | None) -> list[str]:
    """One step as it runs: the model check with the photo archive, where one is given."""
    if photos and step == ("scripts/check.py",):
        return [*step, "--photos", str(photos)]
    return list(step)


def not_installed(step: tuple) -> str:
    """What a type check lacks. Only those may be missing: building and checking the data work without them, and CI runs them itself."""
    if step[:2] == ("-m", "ty") and importlib.util.find_spec("ty") is None:
        return "ty is not installed (pip install -r requirements-check.txt)"
    if step == ("scripts/check_site_types.py",) and not shutil.which("npx"):
        return "Node.js is not installed, so there is no npx"
    return ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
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
        if missing := not_installed(step):
            print(f"=== SKIPPED type check: {missing}", flush=True)
            continue
        command = step_command(step, args.photos)
        print(f"=== {' '.join(command)}", flush=True)
        if subprocess.run([sys.executable, *command], cwd=ROOT, env=env).returncode:
            print(f"regen.py: FAILED at {' '.join(command)}")
            return 1
    print("regen.py: OK. Outputs, selected checks and publication tree pass; P6, P7 and P9 require the final commit audit.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

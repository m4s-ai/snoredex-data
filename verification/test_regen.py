"""The data fast path retains every live-data gate and defaults unknown changes to all selftests."""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import regen


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, stderr=subprocess.DEVNULL)


def selection_checks():
    assert regen.selected_steps(None) == regen.STEPS, "no comparison means the full suite"
    assert set(regen.selected_steps(["data/printings.json", "collector_catalogue.json"])) == regen.CORE_STEPS
    assert set(regen.selected_steps(["README.md", "images/new.webp"])) == regen.CORE_STEPS
    for path in ("scripts/check.py", "collector_catalogue.schema.json", "data/schemas/sets.schema.json",
                 "templates/schema.sql", ".github/workflows/release-gate.yml", "new-file", "images/unexpected.py"):
        assert regen.selected_steps([path]) == regen.STEPS, path
    assert ("scripts/check.py",) in regen.CORE_STEPS
    assert ("scripts/build.py",) in regen.CORE_STEPS
    assert ("verification/test_links.py",) in regen.CORE_STEPS
    assert ("verification/test_prose.py",) in regen.CORE_STEPS
    assert ("verification/publication_audit.py", "--tree-only") in regen.CORE_STEPS


def working_tree_checks():
    original = regen.ROOT
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        git(root, "init", "-q")
        git(root, "config", "user.name", "test")
        git(root, "config", "user.email", "test@users.noreply.github.com")
        (root / "active.py").write_text("old\n", encoding="utf-8", newline="\n")
        git(root, "add", ".")
        git(root, "commit", "-qm", "base")
        base = git(root, "rev-parse", "HEAD").decode().strip()
        try:
            regen.ROOT = root
            (root / "active.py").rename(root / "explanation.md")
            git(root, "add", "-A")
            (root / "new.py").write_text("new\n", encoding="utf-8", newline="\n")
            paths = regen.changed_paths(base)
            assert {"active.py", "explanation.md", "new.py"} <= set(paths), paths
            assert regen.selected_steps(paths) == regen.STEPS
        finally:
            regen.ROOT = original


def main():
    selection_checks()
    working_tree_checks()
    print("regen selection: live-data checks retained; code, unknown paths, renames and untracked files covered")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

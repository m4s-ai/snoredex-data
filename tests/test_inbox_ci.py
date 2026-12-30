"""The inbox's CI starts for the changes it tests and skips documentation (#677), and the image builds
the accepted tools (#681).

`.github/workflows/inbox-image.yml` builds the image and runs the inbox's suites; its `paths` filter
decides which pull requests start it. GitHub reads the patterns in order, a `!` pattern excludes what
the earlier ones matched, `*` stays inside one directory and `**` crosses them. The release gate has no
filter: it is the required check and must run on every pull request.

    python tests/test_inbox_ci.py
"""

from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import re
import sys
from unittest.mock import patch

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"

STARTS = [
    "apps/photo_inbox/intake.py",           # intake
    "apps/photo_inbox/runner.py",           # the intake run
    "apps/photo_inbox/static/inbox.js",     # the page's JavaScript
    "apps/photo_inbox/templates/index.html",
    "apps/photo_inbox/docker/Dockerfile",   # the container
    "apps/photo_inbox/docker/Dockerfile.dockerignore",
    "apps/photo_inbox/docker/compose.yaml",
    "apps/photo_inbox/docker/env.example",
    "apps/photo_inbox/requirements.txt",
    "apps/photo_inbox/requirements.lock",   # what the image installs
    "apps/photo_inbox/test_app.py",         # the suites themselves
    "apps/photo_inbox/test_night_batch.py",
    "apps/photo_inbox/test_backup_restore.py",  # recovery code stays in scope
    "verification/instagram_package.py",            # the exporter
    "tests/test_instagram_package.py",
    "verification/gallery_prepare.py",             # shared photo processing
    "verification/publication_audit.py",            # intake's pre-push audit
    "verification/sensitive_scan.py",
    "images/previews/SPEC-1125.webp",                 # retained intake colour profile
    "data/schemas/vocabularies.schema.json",         # read when scripts/check.py is imported
    "scripts/build.py",                             # imported by intake and the exporter
    "scripts/card_pages.py",
    "scripts/regen.py",                             # intake runs the local gate
    "scripts/yourls_cards.py",                      # nightly batch provisions links
    "requirements.txt",                             # Playwright for test_app.py
    ".github/workflows/inbox-image.yml",            # the workflow itself
]
SKIPS = [
    "README.md",
    "tests/test_links.py",
    "tests/test_prose.py",
    "apps/photo_inbox/README.md",            # documentation alone
    "apps/photo_inbox/PUBLISHING.md",
    "data/social.json",                              # data: the release gate checks it
    ".github/workflows/release-gate.yml",
]


def pull_request_paths(workflow):
    """The `paths` list under `on: pull_request:`, or None when the trigger has none."""
    lines = (WORKFLOWS / workflow).read_text(encoding="utf-8").splitlines()
    start = lines.index("  pull_request:")
    paths, inside = [], False
    for line in lines[start + 1:]:
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        if not line.startswith("    "):
            break  # the next trigger or key of `on`
        if entry == "paths:":
            inside = True
        elif inside and entry.startswith("- "):
            paths.append(entry[2:].strip("\"'"))
        elif inside:
            inside = False
    return paths or None


def pattern(glob):
    out, i = "", 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif glob.startswith("**", i):
            out, i = out + ".*", i + 2
        elif glob[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif glob[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(glob[i]), i + 1
    return re.compile(out + r"\Z")


def starts(paths, changed):
    """Whether a pull request changing only `changed` starts the workflow."""
    def matched(path):
        hit = False
        for glob in paths:
            negative = glob.startswith("!")
            if pattern(glob.lstrip("!")).match(path):
                hit = not negative
        return hit
    return any(matched(path) for path in changed)


def toolchain_checks():
    """#681, D04: the Dockerfile builds what toolchain.json and requirements.lock record, and toolchain.py
    tells every difference of a running inbox from it."""
    inbox = WORKFLOWS.parents[1] / "apps/photo_inbox"
    sys.path.insert(0, str(inbox))
    import toolchain

    want = toolchain.accepted()
    dockerfile = (inbox / "docker" / "Dockerfile").read_text(encoding="utf-8")
    assert f"FROM {want['base']} AS packages" in dockerfile.splitlines(), "the image builds FROM the accepted base"
    assert re.fullmatch(r"[^@\s]+@sha256:[0-9a-f]{64}", want["base"]), "the base is fixed by its digest"
    minor = want["python"].rpartition(".")[0]
    assert want["base"].startswith(f"python:{minor}-"), "the accepted Python is the accepted base's"
    workflow = (WORKFLOWS / "inbox-image.yml").read_text(encoding="utf-8")
    assert f'python-version: "{minor}"' in workflow, "the inbox suites run on the image's Python"
    others = {path.name: re.findall(r'python-version: "([^"]+)"', path.read_text(encoding="utf-8"))
              for path in WORKFLOWS.glob("*.yml")}
    assert all(set(found) <= {minor} for found in others.values()), ("every workflow runs the inbox's Python", others)
    assert re.search(r"^FROM debian:trixie-slim@sha256:[0-9a-f]{64} AS sync$", dockerfile, re.M)
    assert "pip install --no-cache-dir -r apps/photo_inbox/requirements.lock" in dockerfile
    pins = [line for line in toolchain.LOCK.read_text(encoding="utf-8").splitlines() if line and line[0] != "#"]
    assert all(re.fullmatch(r"[A-Za-z0-9_.-]+==[0-9][0-9A-Za-z.+-]*", pin) for pin in pins), pins
    chosen = [re.split(r"[<>=!~ ]", line)[0].lower() for line in
              (inbox / "requirements.txt").read_text(encoding="utf-8").splitlines() if line and line[0] != "#"]
    locked = {name.lower() for name in want["packages"]}
    assert set(chosen) <= locked, ("every chosen package is locked", set(chosen) - locked)
    gate = (WORKFLOWS.parents[1] / "requirements-check.txt").read_text(encoding="utf-8").splitlines()
    gate = {line for line in gate if line and line[0] != "#" and ";" not in line and not line.startswith(("ruff==", "ty=="))}
    assert gate <= set(pins), ("the inbox validates the data with the gate's versions", gate - set(pins))

    have = {"python": want["python"], "tesseract": want["tesseract"], "languages": ["osd", *want["languages"]],
            "packages": dict(want["packages"])}
    assert toolchain.drift(want, have) == [], "the accepted tools match themselves"
    missing_language = dict(have, languages=have["languages"][:-1])
    output = StringIO()
    with patch.object(toolchain, "running", return_value=missing_language), redirect_stdout(output):
        assert toolchain.main(["--check"]) == 1, "an otherwise accepted image fails with a missing OCR language"
    assert f"Tesseract-Sprache fehlt: {want['languages'][-1]}" in output.getvalue()

    moved = dict(have, packages=dict(have["packages"], pillow="12.0.0"), languages=want["languages"][1:])
    assert toolchain.drift(want, moved) == [f"Tesseract-Sprache fehlt: {want['languages'][0]}",
                                            f"pillow: 12.0.0 statt {want['packages']['pillow']}"]
    configured = os.environ.get("TESSERACT")
    try:  # the check inspects the Tesseract the number guard runs: TESSERACT first, as number_check does
        os.environ["TESSERACT"] = str(Path(__file__).with_name("no-such-tesseract"))
        assert toolchain.binary() == os.environ["TESSERACT"] and toolchain.tesseract() == (None, [])
    finally:
        if configured is None:
            del os.environ["TESSERACT"]
        else:
            os.environ["TESSERACT"] = configured
    gone = dict(have, tesseract=None, languages=[], packages=dict(have["packages"], numpy=None))
    assert toolchain.drift(want, gone) == [f"tesseract: fehlt statt {want['tesseract']}",
                                           f"numpy: fehlt statt {want['packages']['numpy']}"]


def main():
    toolchain_checks()
    workflow = (WORKFLOWS / "inbox-image.yml").read_text(encoding="utf-8")
    for entry_point in (
        "apps/photo_inbox/toolchain.py --check",
        "apps/photo_inbox/test_runner.py",
        "apps/photo_inbox/test_night_batch.py",
        "apps/photo_inbox/docker/smoke.py",
    ):
        assert entry_point in workflow, entry_point
    paths = pull_request_paths("inbox-image.yml")
    assert paths, "the inbox image workflow filters its pull requests"
    wrong = [p for p in STARTS if not starts(paths, [p])] + [p for p in SKIPS if starts(paths, [p])]
    assert not wrong, f"inbox-image.yml paths decide wrongly for: {wrong}"
    assert starts(paths, ["apps/photo_inbox/README.md", "apps/photo_inbox/app.py"]), \
        "documentation beside code still starts it"
    assert not starts(paths, ["tests/test_prose.py", "AGENTS.md"])
    assert starts(paths, ["tests/test_prose.py", "scripts/regen.py"])
    assert starts(paths, ["tests/test_links.py", ".github/workflows/inbox-image.yml"])
    assert pattern("**/*.md").match("README.md") and not pattern("scripts/*").match("scripts/a/b.py")
    assert pull_request_paths("release-gate.yml") is None, "the required release gate runs on every pull request"
    print(f"inbox CI filter: {len(STARTS)} changes start it, {len(SKIPS)} do not; the release gate is unfiltered; "
          "the image builds the accepted tools")
    return 0


if __name__ == "__main__":
    sys.exit(main())

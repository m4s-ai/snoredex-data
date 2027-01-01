#!/usr/bin/env python3
"""Working rules that agents used to follow from prose alone (AGENTS.md), held by code.

Every rule has a seeded violation in `selftest`. Exit 1 lists each finding with what to do about it.

    python tests/test_agent_rules.py
"""
from __future__ import annotations

import ast
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "verification")]
import check  # noqa: E402
from sensitive_scan import private_links  # noqa: E402
from test_prose import PROSE_EXEMPT  # noqa: E402

# `git ls-files -s verification/archive`, hashed. The archive is immutable: restore the file instead of renewing this.
ARCHIVE = "1a95771f61c24204487ebfbe3df69ddbbc8230a6fdde0eb3da1fd00d1e6523f0"
OLD_EVIDENCE_NAMES = 365  # entries older than the naming rule; lower it when one is removed, never raise it
EVIDENCE_NAME = re.compile(r"\d{4}-\d{2}-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*")

RULE_ID = re.compile(r"\b([A-Z]{1,3})([1-9]\d?)\b")
RULE_MENTION = re.compile(r"\brules? [\"“]?([A-Z]{1,3}[1-9]\d?)\b|\(([A-Z]{1,3}[1-9]\d?)\)")
RECORDS = ("verification/archive/", "verification/evidence/", "verification/history/")  # not active code
NO_RULE = {"L3", "L4", "P0", "A4"}  # gate levels, a review priority and a paper size
FENCE = re.compile(r"```.*?```", re.S)
SPAN = re.compile(r"`[^`\n]*`")
COMMAND = re.compile(r"\bpython ((?:[\w.-]+/)*[\w-]+\.py)\b([^\n`#]*)")
PATH_SPAN = re.compile(r"`((?:[\w.-]+/)+[\w.-]+\.(?:py|sh|json|md|css|js|html|sql|ya?ml|toml|lock))`")

EXCEPTION = re.compile(r"#\s*(noqa: *C901|ty: *ignore\[[^\]]*\])(.*)")
OPENERS = {"Path", "pathlib.Path", "open", "io.open", "os.listdir", "sqlite3.connect"}
BOM = b"\xef\xbb\xbf"
TEXT = (".md", ".py", ".js", ".css", ".html", ".sql", ".sh", ".yml", ".yaml", ".toml", ".json", ".txt")
MIXED = re.compile(r"color-mix\([^()]*(?:\([^()]*\)[^()]*)*\)")  # shades a variable with plain black or white
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
# Literal colours older than the check. Give a new colour a variable instead of a line here.
OLD_COLOURS = {("site/app.css", "#1d5a65"), ("site/app.css", "#3d3417"), ("site/card.css", "#14363d"),
               ("site/card.css", "#8fe3b6")}


def git(*args: str) -> str:
    return subprocess.check_output(["git", "-c", "core.quotepath=off", *args], cwd=ROOT, text=True, encoding="utf-8")


def shims(files: dict[str, str]) -> list[str]:
    """.claude/skills holds one pointer per canonical skill, with the same name and description."""
    found = []
    header = lambda text: text.split("---\n")[1] if text.startswith("---\n") else None  # noqa: E731
    skills = {side: {name.split("/")[2] for name in files if re.fullmatch(rf"\.{side}/skills/[^/]+/SKILL\.md", name)}
              for side in ("agents", "claude")}
    for name in sorted(skills["agents"] ^ skills["claude"]):
        found.append(f"skill {name}: needs both .agents/skills/{name}/SKILL.md and its pointer in .claude/skills")
    for name in sorted(skills["agents"] & skills["claude"]):
        canonical, shim = (files[f".{side}/skills/{name}/SKILL.md"] for side in ("agents", "claude"))
        if header(canonical) is None or header(canonical) != header(shim):
            found.append(f".claude/skills/{name}/SKILL.md: copy the front matter of the canonical skill")
        if f"(../../../.agents/skills/{name}/SKILL.md)" not in shim or len(shim.splitlines()) > 15:
            found.append(f".claude/skills/{name}/SKILL.md: only points to the canonical skill")
    if re.sub(r"<!--.*?-->", "", files["CLAUDE.md"], flags=re.S).split() != ["@AGENTS.md"]:
        found.append("CLAUDE.md: holds only @AGENTS.md; a rule belongs in AGENTS.md")
    return found


def known_rules(audit: str) -> set[str]:
    """The rule ids of check.py, its notes and the publication audit."""
    return ({"".join(hit) for hit in RULE_ID.findall(" ".join(check.RULES))}
            | set(re.findall(r"note ([A-Z]+\d+):", Path(check.__file__).read_text(encoding="utf-8")))
            | set(re.findall(r'check\(\s*"([A-Z]\d+)"', audit)) | {"P1", "P2", "P3"})  # P1 to P3 are numbered in a loop


def rule_mentions(files: dict[str, str], known: set[str]) -> list[str]:
    """A document names a rule as "rule X1", as "(X1)" or by a prefix the rules use; each must exist."""
    prefixes = {RULE_ID.fullmatch(rule)[1] for rule in known}
    found = []
    for name, text in files.items():
        prose = SPAN.sub("", FENCE.sub("", text))
        named = {a or b for a, b in RULE_MENTION.findall(prose)}
        named |= {prefix + number for prefix, number in RULE_ID.findall(prose) if prefix in prefixes}
        found += [f"{name}: rule {rule} does not exist in the code (a set code goes in backticks)" for rule in sorted(named - known - NO_RULE)]
    return found


def commands(files: dict[str, str], sources: dict[str, str], tracked: set[str]) -> list[str]:
    """Every documented `python x.py --flag` names a tracked script that knows the flag; every path in a code span
    below a tracked folder exists."""
    folders = {path.split("/")[0] for path in tracked if "/" in path}
    found = []
    for name, text in files.items():
        for script, rest in COMMAND.findall(text):
            if script not in sources:
                found.append(f"{name}: python {script} does not exist")
                continue
            found += [f"{name}: {script} has no {flag}" for flag in re.findall(r"(?<!\S)--[a-z][\w-]*", rest)
                      if flag != "--help" and f'"{flag}"' not in sources[script]]
        found += [f"{name}: {path} does not exist" for path in PATH_SPAN.findall(text)
                  if path.split("/")[0] in folders and path not in tracked]
    return found


def code_rules(sources: dict[str, str]) -> list[str]:
    """Exceptions state their reason; scripts never open a path relative to the working directory."""
    found = []
    for name, text in sources.items():
        for number, line in enumerate(text.splitlines(), 1):
            hit = EXCEPTION.search(line)
            if hit and not re.search(r"\w{3}", hit[2]):
                found.append(f"{name}:{number}: state the reason beside `{hit[1]}`")
        if Path(name).name.startswith("test_"):
            continue
        found += [f"{name}:{node.lineno}: derive the path from Path(__file__)" for node in ast.walk(ast.parse(text))
                  if isinstance(node, ast.Call) and opens_relative(node)]
    return found


def opens_relative(call: ast.Call) -> bool:
    """Path("x"), open(f"x/{y}"), sqlite3.connect("x") and the like, or the working directory itself."""
    called = ast.unparse(call.func)
    if called.endswith("Path.cwd") or called == "os.getcwd":
        return True
    if called not in OPENERS or not call.args:
        return False
    first = call.args[0]
    if isinstance(first, ast.JoinedStr):
        first = first.values[0] if first.values else first
    return isinstance(first, ast.Constant) and isinstance(first.value, str) and not first.value.startswith(("/", ":"))


def byte_order_marks(starts: dict[str, bytes]) -> list[str]:
    return [f"{name}: starts with a UTF-8 BOM; save it without" for name, start in starts.items() if start == BOM]


def without_print(css: str) -> str:
    """The stylesheet without comments and without its @media print blocks, which use plain black and white."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    while (start := css.find("@media print")) >= 0:
        depth, end = 0, css.index("{", start)
        while True:
            depth += {"{": 1, "}": -1}.get(css[end], 0)
            end += 1
            if not depth:
                break
        css = css[:start] + css[end:]
    return css


def literal_colours(sheets: dict[str, str]) -> list[str]:
    """A colour stands in a variable (STYLEGUIDE.md), so that dark mode and print follow."""
    return [f"{name}: {colour} is a literal colour; use a variable" for name, css in sheets.items()
            for declaration in re.split(r"[{};]", MIXED.sub("", without_print(css)))
            if ":" in declaration and not declaration.lstrip().startswith("--")
            for colour in HEX.findall(declaration.partition(":")[2]) if (name, colour.lower()) not in OLD_COLOURS]


def evidence_names(paths: list[str], old: int) -> list[str]:
    entries = {path.split("/")[2] for path in paths} - {"README.md"}
    other = sorted(entry for entry in entries if not EVIDENCE_NAME.fullmatch(entry))
    return [] if len(other) == old else [
        f"verification/evidence: {len(other)} entries are not named <YYYY-MM-DD>-<topic> in lower case, {old} are "
        "recorded. Rename the new one, or lower OLD_EVIDENCE_NAMES after a removal"]


def archive_state() -> str:
    """The index entries of the archive plus anything uncommitted there."""
    pending = git("status", "--porcelain", "--", "verification/archive")
    return hashlib.sha256((git("ls-files", "-s", "--", "verification/archive") + pending).encode()).hexdigest()


def selftest() -> None:
    skill = "---\nname: a\ndescription: x\n---\n"
    pointer = skill + "[the skill](../../../.agents/skills/a/SKILL.md)\n"
    good = {".agents/skills/a/SKILL.md": skill, ".claude/skills/a/SKILL.md": pointer, "CLAUDE.md": "@AGENTS.md\n"}
    assert shims(good) == []
    for change in ({".claude/skills/a/SKILL.md": pointer.replace("x", "y", 1)}, {"CLAUDE.md": "@AGENTS.md\nPush.\n"},
                   {".agents/skills/b/SKILL.md": skill}, {".claude/skills/a/SKILL.md": skill}):
        assert len(shims(good | change)) == 1, change
    assert [line.split(" does")[0] for line in rule_mentions({"a.md": "Rule S13, rule AR1, (ZZ9), S99. `S98` MA6 L4"}, {"S13"})] == [
        "a.md: rule AR1", "a.md: rule S99",
        "a.md: rule ZZ9"]
    seeded = commands({"a.md": "`python x/a.py --ok --no` `python gone.py` `x/gone.json` `other/file.json`"},
                      {"x/a.py": 'add("--ok")'}, {"x/a.py"})
    assert seeded == ["a.md: x/a.py has no --no", "a.md: python gone.py does not exist", "a.md: x/gone.json does not exist"], seeded
    marks = "a = 1  # noqa: " + "C901\nb = 1  # ty: " + "ignore[x]\nc = 1  # noqa: " + "C901  (routes inside)\n"
    assert [line.split(": ")[0] for line in code_rules({"a.py": marks})] == ["a.py:1", "a.py:2"]
    assert len(code_rules({"a.py": 'Path("data/x.json")\nopen(f"y/{z}")\nio.open("y")\nPath.cwd()\n'
                                    'Path(__file__)\nopen(name)\nsqlite3.connect(":memory:")\np.open("w")\n'})) == 4
    assert len(byte_order_marks({"a.md": BOM, "b.md": b"# A"})) == 1
    css = ":root { --a: #123456; }\n/* #124 */ a { color: #abcdef; background: color-mix(in srgb, var(--a), #000 16%); }\n@media print { a { color: #000; } }\n#fab { top: 0; }"
    assert literal_colours({"a.css": css}) == ["a.css: #abcdef is a literal colour; use a variable"]
    assert evidence_names(["verification/evidence/2026-12-30-a-b/x", "verification/evidence/old_1/x"], 1) == []
    assert evidence_names(["verification/evidence/Bad 1/x"], 0)
    session = "https://claude." + "ai/code/session_01AbC"
    assert private_links(f"see {session}\nRequested" + " by **Someone**\nClaude-" + "Session: x") and not private_links(
        "sorted, as\nrequested by the owner. Generated with [Claude Code](https://claude.com/claude-code), https://claude." + "ai/code")


def main() -> int:
    selftest()
    # New files count before they are added, as in regen.py; deleted ones do not.
    tracked = {name for name in git("ls-files", "-co", "--exclude-standard").splitlines() if (ROOT / name).is_file()}
    read = lambda names: {name: (ROOT / name).read_text(encoding="utf-8")  # noqa: E731
                          for name in sorted(names)}
    documents = read(name for name in tracked if name.endswith(".md") and not name.startswith(PROSE_EXEMPT))
    scripts = read(name for name in tracked if name.endswith(".py"))
    sources = {name: text for name, text in scripts.items() if not name.startswith(RECORDS)}
    texts = documents | sources | read(name for name in tracked if name.startswith((".github/", "templates/", "site/", "tests/"))
                                       and name.endswith((".yml", ".html", ".js", ".css", ".json", ".txt")))
    found = shims(documents)
    found += rule_mentions(documents, known_rules(sources["verification/publication_audit.py"]))
    found += commands(documents, scripts, tracked)
    found += code_rules(sources)
    starts = {name: (ROOT / name).read_bytes()[:3] for name in tracked if name.endswith(TEXT) and not name.startswith(RECORDS)}
    found += byte_order_marks(starts)
    found += literal_colours(read(("site/app.css", "site/card.css")))
    found += evidence_names([name for name in tracked if name.startswith("verification/evidence/")], OLD_EVIDENCE_NAMES)
    found += [f"{name}: a built or ignored file is tracked; git rm --cached it" for name in
              git("ls-files", "-ci", "--exclude-standard").splitlines()]
    found += [f"{name}: names a claude.ai project or session, or who asked" for name, text in texts.items()
              if private_links(text)]
    if archive_state() != ARCHIVE:
        found.append("verification/archive: the archive is immutable; restore it (git checkout origin/main -- verification/archive)")
    for finding in found:
        print(finding)
    print(f"agent rules: {len(documents)} documents and {len(sources)} scripts checked, {len(found)} findings")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())

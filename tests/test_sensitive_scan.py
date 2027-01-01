#!/usr/bin/env python3
"""Regression checks for the P4/P6 sensitive scanner and its blob memo (#460).

Sample expressions are assembled at run time so this file itself never matches P4.
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "verification"))
import sensitive_patterns  # noqa: E402
import sensitive_scan as scan  # noqa: E402

AT = "@"
MAIL = "someone" + AT + "example.org"
HOME = "/" + "home/someone/"
TOKEN = "Bear" + "er abcdefghijk"
TOKEN_FINDING = TOKEN[:10] + "..."
ENDPOINT = b"10." + b"77.0.12:3002"
GITHUB = "gh" + "p_" + "a1B2" * 9
EXEMPT = "verification/history/PUBLIC-READINESS-AUDIT.md"
KEY = "-----BEGIN OPENSSH " + "PRIVATE" + " KEY-----"


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL).stdout


def make_repo(root: Path) -> None:
    git(root, "init", "-q")
    git(root, "config", "user.email", "test" + AT + "users.noreply.github.com")
    git(root, "config", "user.name", "test")
    (root / "notes.txt").write_text(f"contact {MAIL}\n", encoding="utf-8", newline="\n")
    (root / "clean.txt").write_text("nothing to see\n", encoding="utf-8", newline="\n")
    (root / "big.txt").write_text(MAIL + "\n" + "x" * 5_000_000, encoding="utf-8", newline="\n")
    exempt = root / EXEMPT
    exempt.parent.mkdir(parents=True)
    exempt.write_text(f"{MAIL}\n{GITHUB}\n", encoding="utf-8", newline="\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "fixture")


def verify_findings() -> None:
    assert scan.blob_findings(f"a {MAIL} b".encode()) == [MAIL]
    assert scan.blob_findings(("x " + "123+bot" + AT + "users.noreply.github.com").encode()) == []
    assert scan.blob_findings(("Author" + f"ization: {TOKEN}").encode())
    assert scan.blob_findings(f"path {HOME}x".encode())
    assert scan.blob_findings(b"\0" + MAIL.encode()) == []
    assert scan.blob_findings(("img/S10a_F" + AT + "4x.png").encode()) == []
    header = "Author" + "ization: Bearer "
    placeholder = "`" + header + "<upload code>`"
    assert scan.blob_findings(placeholder.encode()) == [], "the exact documentation placeholder is safe"
    assert scan.blob_findings((header + "<upload code>").encode()), "only the quoted example is accepted"
    assert scan.blob_findings(("`" + header + "realToken12345`").encode()), "a real value still fails"
    assert scan.blob_findings((placeholder + "\n" + TOKEN).encode()), "a neighbouring credential still fails"


def verify_credentials_and_binaries() -> None:
    """A credential is found by its format alone, in any file, and never printed whole."""
    assert scan.blob_findings(f"x={GITHUB}".encode()) == [f"credential {GITHUB[:10]}..."]
    assert not any(GITHUB in found for found in scan.blob_findings(f"Bear{'er'} {GITHUB}".encode()))
    assert scan.blob_findings(KEY.encode()) == [f"credential {KEY[:10]}..."]
    assert scan.blob_findings(GITHUB[:20].encode()) == [], "a prefix in prose is no token"
    assert scan.blob_findings(b"SQLite\0" + GITHUB.encode()) == [f"credential {GITHUB[:10]}..."]
    assert scan.blob_findings(KEY.encode("utf-16")) == [f"credential {KEY[:10]}..."]
    slash = chr(92)
    for width in (1, 2, 4):
        profile = f"C:{slash * width}Users{slash * width}"
        assert scan.blob_findings(f"{profile}someone".encode()) == [profile]
        assert scan.blob_findings(f"\0{profile}someone".encode()) == [profile]


def verify_messages(root: Path) -> None:
    """A commit message is as public as a file; ordinary words and the signatures of Codex and Dependabot are not findings."""
    git(root, "commit", "-q", "--allow-empty", "-m", "Rotate the pass" + "word\n\nCo-Authored-By: Codex <codex" + AT + "openai.com>\n"
        "Signed-off-by: dependabot[bot] <support" + AT + "github.com>")
    assert scan.message_findings(root, ["HEAD"]) == []
    for prose in ("Shorten bear" + "er findings.", "Bear" + "er credentials"):
        assert scan.blob_findings(scan.BEARER_PROSE.sub(b"", prose.encode())) == [], prose
    for token in ("abcdefgh1", "abcdefgh.ijkl", "abcdefgh-ijkl"):
        assert scan.blob_findings(scan.BEARER_PROSE.sub(b"", f"Bear{'er'} {token}".encode())), token
    git(root, "commit", "-q", "--allow-empty", "-m", f"Use {GITHUB}", "-m", f"ask {MAIL}")
    sha = git(root, "rev-parse", "HEAD").strip()[:10]
    expected = [f"{sha}:(commit message): {found}" for found in (f"credential {GITHUB[:10]}...", MAIL)]
    assert scan.message_findings(root, ["HEAD"]) == expected
    assert set(expected) <= set(scan.scan_history(root)[2])
    git(root, "reset", "-q", "--hard", "HEAD~2")
    git(root, "tag", "-a", "v1", "-m", f"Use {GITHUB}")
    assert any(f":v1: credential {GITHUB[:10]}..." in hit for hit in scan.scan_history(root, ["refs/tags/v1"])[2])
    git(root, "tag", "-d", "v1")


def verify_parallel_read(root: Path) -> None:
    """Many unread blobs are scanned in several processes, with the same result."""
    single = scan.scan_history(root)
    scan.memo_path(root).unlink()
    with patch.object(scan, "PARALLEL_FROM", 1):
        assert scan.scan_history(root) == single


def verify_one_digest_per_blob() -> None:
    """A blob of many matches is hashed once, so a small upload cannot stall the audit."""
    with patch.object(sensitive_patterns.hashlib, "sha256", wraps=hashlib.sha256) as digest:
        assert len(scan.blob_findings(("pass" + "word ").encode() * 1000)) == 1000
    assert digest.call_count == 1, digest.call_count


def verify_policy_fingerprint() -> None:
    policy = '"""One docstring."""\nPATTERN = "first"\n\ndef rule(value):\n    """Description."""\n    return value == PATTERN\n'
    documentation = policy.replace("One docstring.", "A changed explanation.").replace("Description.", "Other words.")
    assert scan.policy_fingerprint(policy) == scan.policy_fingerprint("# harmless comment\n" + documentation)
    assert scan.policy_fingerprint(policy) != scan.policy_fingerprint(policy.replace('"first"', '"second"'))
    assert scan.policy_fingerprint(policy) != scan.policy_fingerprint(policy.replace("==", "!="))


def verify_ref_scopes(root: Path) -> None:
    """Only the candidate is local; published audits include real PR heads and exclude synthetic merges."""
    import publication_audit
    original = publication_audit.ROOT
    base = git(root, "rev-parse", "HEAD").strip()
    branch = git(root, "symbolic-ref", "HEAD").strip()
    (root / "private-note.txt").write_text(TOKEN, encoding="utf-8", newline="\n")
    git(root, "add", "private-note.txt")
    git(root, "-c", "user.email=" + MAIL, "commit", "-q", "--allow-empty", "-m", "personal PR author")
    personal = git(root, "rev-parse", "HEAD").strip()
    for ref in ("refs/heads/private-work", "refs/remotes/origin/pull/42/merge"):
        git(root, "update-ref", ref, personal)
    git(root, "update-ref", branch, base)
    try:
        publication_audit.ROOT = root
        git(root, "update-ref", branch, personal)
        assert publication_audit.commit_emails(scan.history_refs(root, candidate=base)) == [], "explicit real head can omit a synthetic CI merge"
        git(root, "update-ref", branch, base)
        assert publication_audit.commit_emails() == [], "unpublished branches do not contaminate the candidate"
        assert not any(TOKEN_FINDING in hit for hit in scan.scan_history(root)[2]), "private blob excluded from candidate"
        assert publication_audit.commit_emails(scan.history_refs(root, published=True)) == [], "synthetic merge excluded"
        git(root, "update-ref", "refs/remotes/origin/pull/42/head", personal)
        assert publication_audit.commit_emails(scan.history_refs(root, published=True)) == [MAIL], "real PR head included"
        assert any(TOKEN_FINDING in hit for hit in scan.scan_history(root, scan.history_refs(root, published=True))[2])
        git(root, "update-ref", "refs/remotes/origin/pull/42/head", base)
        git(root, "update-ref", "refs/pull/43/head", personal)
        assert publication_audit.commit_emails(scan.history_refs(root, published=True)) == [MAIL], "native pull head included"
        git(root, "update-ref", branch, base)
        for message in ("Plain\n\nGenerated with Claude Code", "Work\n\nClaude-" + "Session: x"):
            git(root, "commit", "-q", "--allow-empty", "-m", message)
        found = scan.new_message_links(root, "HEAD", base)
        assert len(found) == 1 and found[0].endswith("Claude-" + "Session:"), found
        assert scan.new_message_links(root, base, base) == [], "a message already on the base is not new"
    finally:
        publication_audit.ROOT = original
    git(root, "update-ref", branch, base)


def counting_reads(counter: list[int]):
    original = scan.read_blobs

    def wrapper(root, shas):
        counter.append(len(shas))
        return original(root, shas)
    return original, wrapper


def verify_history(root: Path) -> None:
    counter: list[int] = []
    original, wrapper = counting_reads(counter)
    scan.read_blobs = wrapper
    try:
        shallow, scanned, hits = scan.scan_history(root)
        assert not shallow and scanned == 4, (scanned, hits)  # large and exempt files are read too
        expected = {"notes.txt": MAIL, "big.txt": MAIL, EXEMPT: f"credential {GITHUB[:10]}..."}
        assert hits == sorted(f"{git(root, 'rev-parse', 'HEAD:' + path).strip()[:10]}:{path}: {found}"
                              for path, found in expected.items()), hits
        assert counter[-1] == 4
        assert scan.scan_history(root) == (shallow, scanned, hits) and counter[-1] == 0, \
            "a second run must answer every blob from the memo"
        scan.memo_path(root).write_text("{broken", encoding="utf-8", newline="\n")
        assert scan.scan_history(root) == (shallow, scanned, hits) and counter[-1] == 4
    finally:
        scan.read_blobs = original


def verify_tree(root: Path) -> None:
    scanned, hits = scan.scan_tree(root)
    assert scanned == 4 and hits == [
        f"big.txt: {MAIL}", f"notes.txt: {MAIL}", f"{EXEMPT}: credential {GITHUB[:10]}..."], (scanned, hits)
    (root / "clean.txt").write_text(f"now {HOME}x\n", encoding="utf-8", newline="\n")
    scanned, hits = scan.scan_tree(root)
    assert f"clean.txt: {HOME}" in hits, "a dirty tracked file is read from the working tree"


def verify_endpoint_findings() -> None:
    """A private network endpoint in a tracked file is a P4 finding, address and port included."""
    assert scan.blob_findings(b"route: firecrawl http://" + ENDPOINT + b" via a host") == [ENDPOINT.decode()]
    assert scan.blob_findings(b"asset revision 10.508.02.148") == [], \
        "a three-digit segment is a version string, not an address"
    assert scan.blob_findings(b"serving on 127.0.0.1") == [], \
        "loopback names no real host, and every test server uses it"
    assert scan.blob_findings(b"version 1.2.3 on port 8080") == []


def verify_unportable_paths() -> None:
    """X6: every tracked path must be checkoutable on Windows (#465 shipped `s?-mirror…`)."""
    import publication_audit
    paths = [b"raw/s?-mirror.jpg", b"a/b:c.txt", b"docs/con.txt", b"dir./x", b"ok/name.jpg", b""]
    assert publication_audit.unportable_paths(paths) == [
        "raw/s?-mirror.jpg", "a/b:c.txt", "docs/con.txt", "dir./x"], publication_audit.unportable_paths(paths)


def verify_crlf_prone_writers() -> None:
    """X7: a text write without newline= writes CRLF on Windows and dirties every regenerated file."""
    import publication_audit
    nl = 'newline="' + chr(92) + 'n"'
    source = chr(10).join([
        'p.write_text(s, encoding="utf-8")',
        f'p.write_text(s, encoding="utf-8", {nl})',
        'open(p, "w", encoding="utf-8")',
        'open(p, "a")',
        f'open(p, "w", {nl})',
        'open(p, "wb")',
        'open(p)',
        'p.open("w")',
        'p.open(mode="r")',
        'tempfile.NamedTemporaryFile(mode="w", delete=False)',
        'tempfile.NamedTemporaryFile(mode="wb", delete=False)',
        'io.open(p, "w", **options)',
        'webbrowser.open("http://localhost:8000/")',
        'zipfile.ZipFile(p).open("data.json", "w")',
    ])
    found = publication_audit.crlf_prone_writers({"seed.py": source})
    assert found == ["seed.py:1", "seed.py:3", "seed.py:4", "seed.py:8", "seed.py:10"], found


def verify_reviewed_history(root: Path) -> None:
    """#467: only the owner-accepted finding in the exact pinned blob is accepted."""
    profile = "C:" + "\\" + "Users" + "\\"
    path = root / "old.ps1"
    path.write_text(f"Set-Location {profile}someone\\x\n# contact {MAIL}\n", encoding="utf-8", newline="\n")
    other = root / "other.ps1"
    other.write_text(f"Push-Location {profile}else\n", encoding="utf-8", newline="\n")
    git(root, "add", "old.ps1", "other.ps1")
    git(root, "commit", "-q", "-m", "old passes")
    pinned = git(root, "rev-parse", "HEAD:old.ps1").strip()
    original = scan.REVIEWED_PULL_HEAD_BLOBS
    scan.REVIEWED_PULL_HEAD_BLOBS = frozenset({pinned})
    try:
        hits = scan.scan_history(root)[2]
    finally:
        scan.REVIEWED_PULL_HEAD_BLOBS = original
    assert scan.REVIEWED_PULL_HEAD_PROFILE_PATH == profile
    assert not any(hit.startswith(pinned[:10]) and hit.endswith(profile) for hit in hits), hits
    assert any(hit.startswith(pinned[:10]) and hit.endswith(MAIL) for hit in hits), \
        "another finding in an accepted blob still fails"
    assert any("other.ps1" in hit and hit.endswith(profile) for hit in hits), \
        "the same path in any other blob still fails"


def verify_reviewed_escaped_path() -> None:
    """Only this finding in this blob is accepted, not another one in it nor the path elsewhere."""
    sha, finding = scan.REVIEWED_ESCAPED_PATH
    slash = chr(92) * 2
    assert finding == f"C:{slash}Users{slash}" and scan.reviewed_history_finding(sha, finding)
    assert not scan.reviewed_history_finding(sha, MAIL)
    assert not scan.reviewed_history_finding("0" * 40, finding)


def verify_shallow(source: Path, target: Path) -> None:
    git(target.parent, "clone", "-q", "--depth", "1", source.as_uri(), str(target))
    assert scan.scan_history(target) == (True, 0, [])


def verify_commit_emails(root: Path) -> None:
    """P7: a personal commit email fails, a noreply one passes, and unreadable history fails, not passes."""
    import publication_audit
    original = publication_audit.ROOT
    try:
        publication_audit.ROOT = root
        assert publication_audit.commit_emails() == [], "the fixture commits under a noreply address"
        git(root, "-c", "user.email=" + MAIL, "commit", "-q", "--allow-empty", "-m", "personal")
        assert publication_audit.commit_emails() == [MAIL]
        publication_audit.ROOT = root / "missing"
        assert publication_audit.commit_emails() == ["commit metadata unavailable"]
    finally:
        publication_audit.ROOT = original


def main() -> int:
    verify_findings()
    verify_credentials_and_binaries()
    verify_reviewed_escaped_path()
    verify_one_digest_per_blob()
    verify_policy_fingerprint()
    verify_endpoint_findings()
    verify_unportable_paths()
    verify_crlf_prone_writers()
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) / "repo"
        root.mkdir()
        make_repo(root)
        verify_history(root)
        verify_tree(root)
        verify_messages(root)
        verify_parallel_read(root)
        verify_reviewed_history(root)
        verify_shallow(root, Path(folder) / "shallow")
        verify_ref_scopes(root)
        verify_commit_emails(root)
    print("sensitive scan passed: findings, credentials, binaries, commit messages, memo reuse, corrupt memo, large and exempt files, "
          "dirty tree files, shallow clone, private endpoints, Windows paths, owner-accepted history blobs, commit emails")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

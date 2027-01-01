"""Sensitive-expression scanner for the P4 (tree) and P6 (history) publication checks.

The executable matching policy fingerprints a blob memo (#460): immutable blobs this policy has
already read need no reread. Comments, docstrings and Git/cache implementation changes retain it.
The memo lives in
`<git-common-dir>/snoredex-memo/`, outside the working tree (CI caches it); deleting it only costs
time.
"""
from __future__ import annotations

import ast
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
import re
import subprocess
import threading
from pathlib import Path
from typing import Iterator

import sensitive_patterns
from sensitive_patterns import CREDENTIAL_FINDING, blob_findings

# Files that quote the sensitive-expression patterns themselves, so P4 and P6 would otherwise
# match on the check's own vocabulary. Both paths of the readiness audit are listed on purpose:
# P6 walks *history*, where blobs carry the path the file had at the time, and #102 moved it to
# verification/history/. Rewriting the old path out is what broke P6 in that PR.
# A credential in one of them still counts: the check's vocabulary never looks like one.
SENSITIVE_SCAN_EXEMPT = frozenset({
    "verification/PUBLIC-READINESS-AUDIT.md",          # pre-#102 path, still in history
    "verification/history/PUBLIC-READINESS-AUDIT.md",  # current path
    "verification/review_findings.py",
    "verification/sensitive_scan.py",                  # #460: the patterns moved here
    "verification/sensitive_patterns.py",              # pure matching rules
})

# Owner decision 2026-11-02 (#467): these exact blobs are old `verification/passes/*.ps1` versions that
# GitHub still serves through `refs/pull/N/head` of early pull requests. They carry the owner's
# Windows profile path, not a credential. The branches were rewritten long ago, but pull-request
# heads cannot be rewritten from the repository. The owner accepted this exposure instead of a
# GitHub Support removal. Only the profile-path finding in these exact bytes is accepted. Any other
# finding in them, and the same path in any other blob, still fails P6.
REVIEWED_PULL_HEAD_PROFILE_PATH = "C:\\Users\\"
REVIEWED_PULL_HEAD_BLOBS = frozenset({
    "037952dfb4f3273a483ebf2746e4e1fc1d31dc19",
    "0767f443436aae02bbec642a543983eada696a63",
    "09784f3d9624a005f091ec1b319c9b33bec7acb1",
    "0aa4d18e19f94be215662a9b27a94eacc56e9098",
    "0acbbf5d6b5da22f428ce8fb6fe1b012ec7a0ddb",
    "0d6791bc2e35efb947d9a9ff3060865cf8bd4a16",
    "0d9dba0e8849916e6e9abdc6a0ec159d616d2dc1",
    "0faf388e221fcbff9568b357d7b0ed03dc3ed497",
    "14ab2fca2e49dcd754fdbdd98f31d6d6c9188ccc",
    "2448b4c3812e304041e159339b0e3073559ab914",
    "2458569a942327774e26877d0aa785b0fe0ba4e1",
    "297757e141c6b5e705f48daef4819d2e2e994818",
    "2cc9481247eb3365320c3478b1a06eafeab0fce9",
    "2f24d952405bc5937ac0b828c611e3cb9b1269f1",
    "3199cf048b069a67475184d8e215434764011800",
    "37a2d3ccb1b26cd90d0918752fbc50045cc7961e",
    "38327362afbbd7dfdc22ae0dfd24a0841be0d1e1",
    "39317494367b19b39dc4dd6809b7b658bef40500",
    "3aa17cda40c3a963731320f4591d2293d5a1a701",
    "3de12e618a77a27e987f306c397a12b94055728a",
    "3f1a543b770e02a7d42c52eb9d22cb553261e0e6",
    "3f53ca860fdcabbc668dcb71ba2e2f995868d4df",
    "3fa811591a953df83bbfbcbcee15923e799a0aba",
    "411c8dcf0428f56d9269c59fe72c9da549785857",
    "46bb103182c9a8516df9657356e9b26319f776da",
    "4bb58e77fda22aac6824b5df43af1d63375900bd",
    "4d501b0294c0635618dba28545cebc6c37d252e5",
    "4ddbe389f9d43a0a7b8160b57fb65d58dc4e06bf",
    "53083e4874609c42ac89b845b09f13c84d7046d3",
    "61ada73c1ce6fc14e1b8297933d10013c63fea2f",
    "68085351871cd724ee001dc38992dd6db0a01775",
    "693ab4247ec7753b84e1a314a867d619a34bc687",
    "6b0255fd3c1b99ee578a5d9defe0c65408bb2130",
    "709fc0d3b3284dc9a8b38b697707e64f7c3aa56f",
    "73a9ed9b45b3ddb6815e0607113514efdba4d87d",
    "798f120d7c204ff8b4aecd1b2e272db0470f3e59",
    "7b4bcce1b8a306709703cd2a1b715f0ca00f69f2",
    "7fc8481a2dcea468f0529e1259d3d4efdaa558bb",
    "80a0e907f5bf55f87ab3757746967ec8ca75996d",
    "826799fc49db98488df687689dfbbda7b5e56015",
    "84dbd498bfe48d55dcd1657bd31daef4ce596496",
    "853982371941d67f86dc8f15eddfd6b81e398f3c",
    "8621e92bad1c6015ff746417c3692cbfb4004126",
    "887380c30ee25cbf0da3c3c4bd5c4938e0646c76",
    "8f75223d3a8d1871d7d867bbf337997404dd17da",
    "91561ed763bf9e4428b4dd4a5b99bf72032f78d6",
    "91a7e6bc5546e01fb7dabda7bad25719ac6a62af",
    "9496c0df1402377d03c72c1adfb2baa97070370c",
    "9627c87f2ed968186d71187c100f6a6a6e8a8a14",
    "9cea82d1e8b791687c1503fede2ed460cdbc303a",
    "9db898064813d37d854c7f0a69f385bdd27767e0",
    "a06fdb07724a1b4a296c215318185bce811a5522",
    "a489b252602a29ab6a8b5373de98e330990d654f",
    "a9e1b075ac66f4baa892bbd833794fd311d8d188",
    "ac288e6536c35b3ff4cc67022ac001c188cc2850",
    "b57167b29484bc4bc9b6a88cce42f58122ba2c5e",
    "b5ac3ac069bbb37e9b7d0444621d1a3118395876",
    "b62901f557c45d814ef27b37d4c7f653d1763026",
    "be378ab294177473dedc3c6c09b76d3d91694f92",
    "c748e977d4cc13059cbdc90ea3e1aba89cbdcd54",
    "c7fae5c789a35d6ce84fd894c61fdcbda54524bb",
    "c9d1dcecadf7dc896f7e9e0fbcf83cd6286f7d6f",
    "cbfb60e9835c05e8a912dd53f8ec88b15547d317",
    "cc13b2ed3336aa80ed7739bfe13207a75fa582b4",
    "ccbb2f368f888b8b71f3644fad279248d6adf35f",
    "cd6698a26a36dd4d6efcc0727078772a311782c8",
    "d445b93e024b35ffe8c04f50cc48e340bd3fa113",
    "d4d51d41e0344579c2ba70b9f3833e4b87e6b8b6",
    "d5055a4a21adf0088e866ad72ec613ec63922365",
    "d8ac9e5b515a7eafb52ce0fc3047e578fe74c7f8",
    "da34281efe25611e153d30cb9111d841f0d60daa",
    "e4797e641aab2a2cf2e6f4606f4f2e96dbd2eed9",
    "e77b8f992d4d3872efb2ff83b9d67a3c4a367830",
    "e8deb6be564f2996f1568b5d6c7f22016c7b9607",
    "ecdebc3d6913f07b0550315a9855eed464294364",
    "ede58eee843edeacace19566d7d95b830aed404b",
    "eff6ecaad01edf263968c7127a4568433a58f624",
    "f1d625b8cd6db79ac0c2080c5e423c95ec4a8893",
    "f1dbdf31833fbd208e3851ef2772c218f3403801",
    "fbe8e74a482b542f6e668618c76a2d0871f70146",
    "fd088df4bdfe2ce4f5b4c3d9fae40ce42e4f5b12",
    "ff7c8dd5c03b492c46f2cb57bf826a33a7ec4b7b",
})


# Owner decision 2026-12-22: the version of verification/workflow_runtime_baseline.json of 2026-08-24
# carries the same profile path in JSON-escaped form, no credential. It was redacted the next day, but
# most pull-request heads keep it, so rewriting history would not remove it.
REVIEWED_ESCAPED_PATH = ("fc6c90ea5893e96f40ebe20340851fcd6e706429", "C:\\\\Users\\\\")


# Two ordinary phrases in one version of this scanner's own test file, read as tokens: no secret.
REVIEWED_TEST_PHRASES = frozenset({("f58b9245b048b0ca2def490f81b18ff09c188697", "Bearer cre..."), ("f58b9245b048b0ca2def490f81b18ff09c188697", "bearer fin...")})


def reviewed_history_finding(sha: str, finding: str) -> bool:
    """Whether this exact finding in this exact blob was accepted by the owner (#467) or is no secret."""
    return ((sha, finding) == REVIEWED_ESCAPED_PATH or (sha, finding) in REVIEWED_TEST_PHRASES
            or finding == REVIEWED_PULL_HEAD_PROFILE_PATH and sha in REVIEWED_PULL_HEAD_BLOBS)


PARALLEL_FROM = 2000  # blobs; below that, starting processes costs more than it saves


def reportable(path: str, findings: list[str]) -> list[str]:
    """The findings that count under a path: in an exempt file only a credential does."""
    if path not in SENSITIVE_SCAN_EXEMPT:
        return findings
    return [finding for finding in findings if finding.startswith(CREDENTIAL_FINDING)]


def policy_fingerprint(source: str) -> str:
    """Only executable matching policy invalidates blob results; comments and docstrings do not."""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant):
                if isinstance(node.body[0].value.value, str):
                    node.body.pop(0)
    return hashlib.sha256(ast.dump(tree, include_attributes=False).encode()).hexdigest()


SCANNER_FINGERPRINT = policy_fingerprint(Path(sensitive_patterns.__file__).read_text(encoding="utf-8"))
MEMO_SCHEMA = "snoredex-sensitive-scan-memo"


def _git(root: Path, *args: str, data: bytes | None = None) -> bytes:
    return subprocess.run(["git", *args], cwd=root, input=data, check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout


def memo_path(root: Path) -> Path | None:
    """The fingerprinted memo file outside the working tree, or None outside a Git repository."""
    try:
        common = _git(root, "rev-parse", "--git-common-dir").decode().strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    folder = (root / common).resolve() / "snoredex-memo" / "v1" / "sensitive-scan"
    return folder / f"{SCANNER_FINGERPRINT[:20]}.json"


def load_memo(path: Path | None) -> dict[str, list[str]]:
    """A missing, corrupt or foreign memo is an empty memo: the scan simply reads more."""
    if path is None:
        return {}
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if (not isinstance(document, dict) or document.get("schema") != MEMO_SCHEMA
            or document.get("fingerprint") != SCANNER_FINGERPRINT
            or not isinstance(document.get("blobs"), dict)):
        return {}
    return document["blobs"]


def save_memo(path: Path | None, memo: dict[str, list[str]]) -> None:
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f".{os.getpid()}.tmp")
    temporary.write_text(json.dumps(
        {"schema": MEMO_SCHEMA, "fingerprint": SCANNER_FINGERPRINT, "blobs": memo},
        sort_keys=True, separators=(",", ":")), encoding="utf-8", newline="\n")
    os.replace(temporary, path)


def read_blobs(root: Path, shas: list[str]) -> Iterator[tuple[str, bytes]]:
    """Stream blob contents through one `git cat-file --batch`, fed by a writer thread.

    Writing one SHA and then waiting for its response turned 3,900 tiny pipe round-trips into
    minutes on Windows; the producer keeps the constant-memory protocol busy in both directions.
    """
    process = subprocess.Popen(["git", "cat-file", "--batch"], cwd=root,
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    assert process.stdin is not None and process.stdout is not None

    def feed() -> None:
        try:
            process.stdin.writelines((sha + "\n").encode("ascii") for sha in shas)
        except BrokenPipeError:
            pass  # The return-code check below reports a failed git process.
        finally:
            process.stdin.close()

    writer = threading.Thread(target=feed)
    writer.start()
    for sha in shas:
        header = process.stdout.readline().decode("ascii", errors="replace").split()
        if len(header) < 3 or header[1] == "missing":
            continue
        data = process.stdout.read(int(header[2]))
        process.stdout.read(1)  # protocol newline
        yield sha, data
    writer.join()
    if process.wait(timeout=10) != 0:
        raise subprocess.CalledProcessError(process.returncode, "git cat-file --batch")


def _object_info(root: Path, shas: list[str]) -> dict[str, str]:
    output = _git(root, "cat-file", "--batch-check=%(objectname) %(objecttype)",
                  data="".join(sha + "\n" for sha in shas).encode("ascii"))
    return dict(line.split(" ", 1) for line in output.decode("ascii", errors="replace").splitlines())


def _scan_blobs(root: Path, shas: list[str]) -> dict[str, list[str]]:
    return {sha: blob_findings(data) for sha, data in read_blobs(root, shas)}


def fill_memo(root: Path, memo: dict[str, list[str]], shas: list[str]) -> bool:
    """Scan every SHA the memo does not know yet; return whether the memo grew. A caller that orders
    the SHAs by path keeps a file's versions together, which Git unpacks from one another."""
    missing = [sha for sha in dict.fromkeys(shas) if sha not in memo]
    print(f"P6 blob cache: {len(shas) - len(missing)} reused, {len(missing)} to read", flush=True)
    if len(missing) < PARALLEL_FROM:
        memo.update(_scan_blobs(root, missing))
        return bool(missing)
    parts = [missing[start:start + 250] for start in range(0, len(missing), 250)]
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        for found in pool.map(_scan_blobs, [root] * len(parts), parts):
            memo.update(found)
    return True


def history_refs(root: Path, published: bool = False, candidate: str = "HEAD") -> list[str]:
    """The candidate, plus fetched origin refs and tags for a published-repository audit."""
    if not published:
        return [candidate]
    refs = _git(root, "for-each-ref", "--format=%(refname)", "refs/remotes/origin", "refs/tags", "refs/pull").decode().splitlines()
    synthetic = re.compile(r"^refs/(?:remotes/origin/)?pull/\d+/merge$")
    return [candidate, *(ref for ref in refs if not synthetic.fullmatch(ref))]


def _history_candidates(root: Path, refs: list[str]) -> list[tuple[str, str]]:
    """Every reachable file and annotated tag, ordered by path or tag name, typed without reading content."""
    objects = [line.partition(" ") for line in
               _git(root, "rev-list", "--objects", "--stdin", data=("\n".join(refs) + "\n").encode())
               .decode("utf-8", "surrogateescape").splitlines()]
    info = _object_info(root, [sha for sha, _, _ in objects])
    return sorted(((sha, path) for sha, _, path in objects if info.get(sha) in ("blob", "tag")), key=lambda row: row[1])


# In a commit message these are ordinary words, and Codex and Dependabot sign their commits with a public address.
MESSAGE_VOCABULARY = re.compile(r"api[_-]?key|passwd|password|authorization:|cookie:|codex@openai\.com|support@github\.com",
                                re.IGNORECASE)
# "Bearer" before a word of letters alone is prose; a token holds digits or signs.
BEARER_PROSE = re.compile(rb"\bbearer\s+[a-z]+(?![a-z0-9_-]|\.[a-z0-9])", re.IGNORECASE)
# This message quotes the P6 output of its day: the bare pattern, no path and no name.
QUOTING_MESSAGE = "2a6ea97c0bf5b7b25caa8cd22b495e3831c63180"


def message_findings(root: Path, refs: list[str]) -> list[str]:
    """What the selected commits' messages carry, by commit; GitHub shows them like files."""
    log = _git(root, "log", "-z", "--format=%H%n%B", "--stdin", data=("\n".join(refs) + "\n").encode())
    messages = (entry.partition(b"\n") for entry in log.split(b"\0") if entry)
    return [f"{sha.decode()[:10]}:(commit message): {finding}"
            for sha, _, text in messages if sha.decode() != QUOTING_MESSAGE
            for finding in blob_findings(BEARER_PROSE.sub(b"", text)) if not MESSAGE_VOCABULARY.fullmatch(finding)]


def scan_history(root: Path, refs: list[str] | None = None) -> tuple[bool, int, list[str]]:
    """P6: scan the selected refs' files and commit messages, reading only blobs not yet in the memo."""
    try:
        if _git(root, "rev-parse", "--is-shallow-repository").decode().strip() == "true":
            return True, 0, []  # P6 fails on a shallow clone anyway; do not spend minutes first
        refs = refs if refs is not None else history_refs(root)
        candidates = _history_candidates(root, refs)
        messages = message_findings(root, refs)
        location = memo_path(root)
        memo = load_memo(location)
        if fill_memo(root, memo, [sha for sha, _ in candidates]):
            save_memo(location, memo)
    except (OSError, subprocess.CalledProcessError):
        return True, 0, ["Git history could not be read"]
    hits = {f"{sha[:10]}:{path or '(unknown path)'}: {finding}"
            for sha, path in candidates for finding in reportable(path, memo.get(sha, []))
            if not reviewed_history_finding(sha, finding)}
    return False, len(candidates), sorted(hits.union(messages))


# The repository is public: no link to a claude.ai project, session or chat, and no line naming who asked (owner
# decision, 2026-12-26). Apart from the blob policy above, because commits older than the decision still carry them.
PRIVATE_LINK = re.compile(r"(?i:claude\.ai/(?:code/)?(?:session|project|chat|share)[_s/]|^\W*Claude-Session:)"
                          r"|^[\W_]*(?:<\w+>)?[\W_]*Requested by\b", re.MULTILINE)


def private_links(text: str) -> list[str]:
    return [match.group(0).strip() for match in PRIVATE_LINK.finditer(text)]


def new_message_links(root: Path, candidate: str, base: str = "origin/main") -> list[str]:
    """The commits `candidate` adds to `base` whose message carries one; GitHub shows messages like files."""
    log = _git(root, "log", "-z", "--format=%H%n%B", f"{base}..{candidate}").decode("utf-8", errors="replace")
    entries = (entry.partition("\n") for entry in log.split("\0") if entry)
    return [f"{sha[:10]}: {link}" for sha, _, text in entries for link in private_links(text)]


def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def _index_entries(root: Path) -> list[tuple[str, str, str, str]]:
    entries = []
    for raw in _git(root, "ls-files", "-s", "-z").split(b"\0"):
        if raw:
            meta, _, name = raw.partition(b"\t")
            mode, sha, stage = meta.decode("ascii").split()
            entries.append((mode, sha, stage, name.decode("utf-8", errors="surrogateescape")))
    return entries


def _scan_worktree_file(root: Path, relative: str, index_sha: str, memo: dict) -> list[str] | None:
    try:
        data = (root / relative).read_bytes()
    except OSError:
        return None
    findings = blob_findings(data)
    if git_blob_sha(data) == index_sha:
        memo[index_sha] = findings
    return findings


def _tree_entry_findings(root: Path, entry: tuple[str, str, str, str], dirty: set[str],
                         memo: dict[str, list[str]]) -> list[str] | None:
    mode, sha, stage, relative = entry
    clean = relative not in dirty and stage == "0" and mode in {"100644", "100755"}
    findings = memo.get(sha) if clean else None
    return findings if findings is not None else _scan_worktree_file(root, relative, sha, memo)


def scan_tree(root: Path) -> tuple[int, list[str]]:
    """P4: scan the tracked tree; clean files are answered from the blob memo by their index SHA."""
    dirty = {raw.decode("utf-8", errors="surrogateescape")
             for raw in _git(root, "diff-files", "--name-only", "-z").split(b"\0") if raw}
    location = memo_path(root)
    memo = load_memo(location)
    known = len(memo)
    scanned, hits = 0, []
    for entry in _index_entries(root):
        relative = entry[3]
        findings = _tree_entry_findings(root, entry, dirty, memo)
        if findings is None:
            continue
        scanned += 1
        hits.extend(f"{relative}: {finding}" for finding in reportable(relative, findings))
    if len(memo) != known:
        save_memo(location, memo)
    return scanned, hits


if __name__ == "__main__":
    print(SCANNER_FINGERPRINT)

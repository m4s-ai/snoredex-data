"""The sync service's status and what the inbox makes of it (#1799): docker/sync.sh against throwaway clones, and
sync_status.py on what it wrote.

    python apps/photo_inbox/test_sync.py
"""

from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

import sync_status

SCRIPT = Path(__file__).resolve().parent / "docker" / "sync.sh"
GIT = ["git", "-c", "user.name=t", "-c", "user.email=test", "-c", "init.defaultBranch=main"]
DATA, PHOTOS = sync_status.FOLDERS["data"], sync_status.FOLDERS["photos"]


def git(folder, *args):
    return subprocess.run([*GIT, "-C", str(folder), *args], check=True, capture_output=True, text=True).stdout


class Homelab:
    """Two origins, a writer for each, and the clones the sync service pulls."""

    def __init__(self, temp):
        self.temp, self.status = Path(temp), Path(temp) / "status"
        for name in (DATA, PHOTOS):
            origin = self.temp / "origin" / name
            subprocess.run([*GIT, "init", "-q", "--bare", str(origin)], check=True)
            subprocess.run([*GIT, "clone", "-q", str(origin), str(self.temp / "writer" / name)],
                           check=True, capture_output=True)
            self.push(name, "one.txt", "one\n")
            self.push(name, "two.txt", "two\n")
            subprocess.run([*GIT, "clone", "-q", str(origin), str(self.checkout(name))], check=True)

    def checkout(self, name=DATA):
        return self.temp / "checkouts" / name

    def push(self, name, path, text):
        writer = self.temp / "writer" / name
        (writer / path).write_text(text, encoding="utf-8", newline="\n")
        git(writer, "add", "-A")
        git(writer, "commit", "-q", "-m", path)
        git(writer, "push", "-q", "origin", "HEAD:main")

    def sync(self):
        """One round, and the status row of the data checkout."""
        done = subprocess.run(["sh", str(SCRIPT), str(self.status), "600", str(self.checkout(DATA)),
                               str(self.checkout(PHOTOS))], capture_output=True, text=True)
        self.log = done.stderr
        assert done.returncode == 0, done
        return sync_status._read(self.status)[1][DATA]

    def current(self):
        return git(self.checkout(), "rev-parse", "HEAD") == git(self.temp / "writer" / DATA, "rev-parse", "HEAD")


def dirty_same(lab):
    (lab.checkout() / "one.txt").write_text("changed here\n", encoding="utf-8")
    lab.push(DATA, "one.txt", "changed on main\n")


def dirty_same_content(lab):
    (lab.checkout() / "one.txt").write_text("changed on main\n", encoding="utf-8")
    lab.push(DATA, "one.txt", "changed on main\n")


def untracked(lab):
    (lab.checkout() / "new.txt").write_text("new\n", encoding="utf-8")
    lab.push(DATA, "new.txt", "new\n")


def branch_without_upstream(lab):
    git(lab.checkout(), "switch", "-q", "-c", "mine")


def branch_that_pulls(lab):
    git(lab.checkout(), "switch", "-q", "-c", "mine", "--track", "origin/main")


def detached(lab):
    git(lab.checkout(), "checkout", "-q", "--detach")


def own_commit(lab):
    git(lab.checkout(), "commit", "-q", "--allow-empty", "-m", "mine")
    lab.push(DATA, "one.txt", "changed on main\n")


def locked(lab):
    (lab.checkout() / ".git/index.lock").touch()
    lab.push(DATA, "one.txt", "changed on main\n")


def merging(lab):
    """Stopped before Git fetches at all, in a clone that has never fetched."""
    (lab.checkout() / ".git/FETCH_HEAD").unlink()
    (lab.checkout() / ".git/MERGE_HEAD").write_text(git(lab.checkout(), "rev-parse", "HEAD"), encoding="utf-8")


def unreachable(lab):
    shutil.move(lab.temp / "origin" / DATA, lab.temp / "origin" / "away")


def unreachable_and_dirty(lab):
    (lab.checkout() / "one.txt").write_text("changed here\n", encoding="utf-8")
    unreachable(lab)


def no_checkout(lab):
    shutil.rmtree(lab.checkout())


FAILURES = ((dirty_same, "changed", 1), (dirty_same_content, "changed", 1), (untracked, "changed", 1),
            (branch_without_upstream, "branch", 0), (branch_that_pulls, "branch", 0), (detached, "branch", 0),
            (own_commit, "branch", 0), (locked, "other", 0), (merging, "other", 0), (unreachable, "fetch", 0),
            (unreachable_and_dirty, "fetch", 1), (no_checkout, "other", None))


def snapshot(folder):
    """Every file of a checkout outside .git, and Git's index: what a round must not touch when it cannot pull."""
    return {path.relative_to(folder): path.read_bytes() for path in folder.rglob("*")
            if path.is_file() and (".git" not in path.relative_to(folder).parts or path.name == "index")}


def failure_checks():
    for break_it, cause, changed in FAILURES:
        with TemporaryDirectory() as temp:
            lab = Homelab(temp)
            assert lab.sync()["cause"] is None and lab.sync()["failures"] == 0
            good = lab.sync()["success"]
            break_it(lab)
            before = snapshot(lab.checkout())
            first, second = lab.sync(), lab.sync()
            assert (first["cause"], first["changed"]) == (cause, changed), (break_it.__name__, first, lab.log)
            assert (first["failures"], second["failures"]) == (1, 2), (break_it.__name__, second)
            assert second["since"] == first["since"] and second["success"] == good, (break_it.__name__, second)
            assert snapshot(lab.checkout()) == before, (break_it.__name__, "the checkout stays as it is")
            assert f"pull failed for {lab.checkout()} ({cause})" in lab.log, lab.log
            assert sync_status._read(lab.status)[1][PHOTOS]["cause"] is None, "the other checkout is judged alone"
            text = lab.status.read_text(encoding="utf-8")
            assert re.fullmatch(r"seconds 600\n(snoredex-(data|photos)( (\d+|-)){4} (changed|branch|fetch|other|-) (\d+|-)\n){2}",
                                text), ("the status names no path, address or message", text)


def recovery_checks():
    with TemporaryDirectory() as temp:
        lab = Homelab(temp)
        (lab.checkout() / "one.txt").write_text("changed here\n", encoding="utf-8")
        lab.push(DATA, "two.txt", "changed on main\n")
        row = lab.sync()
        assert lab.current() and (row["cause"], row["failures"], row["changed"]) == (None, 0, 1), row
        assert sync_status.report(lab.status)["state"] == "changed", "the warning comes before the first failure"
        lab.push(DATA, "one.txt", "changed on main\n")
        lab.sync()
        assert sync_status.report(lab.status)["state"] == "changed", "one failure is no hanging sync yet"
        lab.sync()
        found = sync_status.report(lab.status)
        assert found["state"] == "stuck" and found["checkouts"]["photos"]["state"] == "ok", found
        git(lab.checkout(), "checkout", "-q", "--", "one.txt")
        assert lab.sync()["since"] is None and lab.current()
        assert sync_status.report(lab.status)["state"] == "ok", "a good pull clears the warning"
        lab.status.write_text(f"seconds 600\n{DATA} 5 5 5 x other 0\n{PHOTOS} 5\n", encoding="utf-8")
        assert lab.sync()["failures"] == 0 and sync_status.report(lab.status)["state"] == "ok", "a damaged status heals"
        # a status folder that is gone must not stop the pulls
        lab.push(DATA, "one.txt", "again\n")
        done = subprocess.run(["sh", str(SCRIPT), str(Path(temp) / "gone" / "status"), "600", str(lab.checkout())],
                              capture_output=True)
        assert done.returncode != 0 and lab.current()


def written(path, data, photos="1000 1000 - 0 - 0"):
    path.write_text(f"seconds 600\n{DATA} {data}\n{PHOTOS} {photos}\n", encoding="utf-8")


def report_checks():
    with TemporaryDirectory() as temp:
        path = Path(temp) / "status"
        cases = (("1000 1000 - 0 - 0", 1000, "ok"), ("1000 1000 - 0 - 0", 2800, "ok"),
                 ("1000 1000 - 0 - 0", 2801, "silent"), ("1000 1000 - 0 - 3", 1000, "changed"),
                 ("1000 400 1000 1 other 0", 1000, "ok"), ("1000 400 900 2 other 0", 1000, "stuck"),
                 ("9000 400 5401 7 fetch 0", 9000, "ok"), ("9000 400 5400 7 fetch 0", 9000, "stuck"),
                 ("9000 - 5400 7 fetch -", 9000, "stuck"))
        for row, now, state in cases:
            written(path, row, row if now == 9000 else "1000 1000 - 0 - 0")
            assert sync_status.report(path, now)["state"] == state, (row, now, sync_status.report(path, now))
        for text in ("", "seconds 600\n", "seconds x\n", f"seconds 600\n{DATA} 1000 1000 - 0 - 0\n",
                     f"seconds 600\n{DATA} 1000\n", f"seconds 600\n{DATA} 1 1 1 2 /srv/path 0\n{PHOTOS} 1 1 - 0 - 0\n"):
            path.write_text(text, encoding="utf-8")
            assert sync_status.report(path, 1000)["state"] == "unknown", text
        path.unlink()
        assert sync_status.report(path)["state"] == "unknown", "a missing status is never in order"
        assert sync_status.report(None) is None, "an inbox without a sync service says nothing"


def main():
    failure_checks()
    recovery_checks()
    report_checks()
    print(f"sync: {len(FAILURES)} ways to fail named, the early warning, recovery and every state of the report")


if __name__ == "__main__":
    main()

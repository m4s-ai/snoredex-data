"""Whether the sync service keeps the mounted checkouts current (#1799): reads what docker/sync.sh wrote
after its last round and says what the page warns about. Nothing here changes a checkout."""
from datetime import datetime, timezone
import time

FOLDERS = {"data": "snoredex-data", "photos": "snoredex-photos"}
CAUSES = {"changed", "branch", "fetch", "other"}
SILENT_ROUNDS = 3        # a status older than this many intervals: sync has stopped or hangs in a pull
STUCK_FAILURES = 2       # a blocked pull does not clear up by itself
FETCH_SECONDS = 60 * 60  # a network failure usually does


def _number(text):
    return None if text == "-" else int(text)


def _at(seconds):
    return None if seconds is None else datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec="seconds")


def _read(path):
    """The interval and one tuple per checkout; ValueError or OSError when there is no whole status."""
    lines = [line.split() for line in path.read_text(encoding="utf-8").splitlines()]
    head = lines[0] if lines else []
    if len(head) != 2 or head[0] != "seconds":
        raise ValueError("no sync status")
    rows = {}
    for name, checked, success, since, failures, cause, changed in lines[1:]:
        if cause != "-" and cause not in CAUSES:
            raise ValueError("unknown cause")
        rows[name] = {"checked": int(checked), "success": _number(success), "since": _number(since),
                      "failures": int(failures), "cause": None if cause == "-" else cause,
                      "changed": _number(changed)}
    if not set(FOLDERS.values()) <= rows.keys():
        raise ValueError("a checkout is missing")
    return int(head[1]), rows


def _state(row, now):
    """One checkout: "stuck", "changed" (the pull still works, the changed files may block the next one) or "ok"."""
    if row["cause"] == "fetch":
        stuck = now - row["since"] >= FETCH_SECONDS
    else:
        stuck = row["failures"] >= STUCK_FAILURES
    if row["failures"] and stuck:
        return "stuck"
    return "changed" if row["changed"] else "ok"


def report(path, now=None):
    """What /version says under `sync`; None where no sync service belongs to this inbox. `state` is the worst
    of: "unknown" without a readable status, "silent", "stuck", "changed", "ok"."""
    if path is None:
        return None
    now = time.time() if now is None else now
    try:
        seconds, rows = _read(path)
        checked = min(rows[folder]["checked"] for folder in FOLDERS.values())
        checkouts = {}
        for name, folder in FOLDERS.items():
            row = rows[folder]
            checkouts[name] = {"state": _state(row, now), "checkedAt": _at(row["checked"]),
                               "lastSuccess": _at(row["success"]), "failingSince": _at(row["since"]),
                               "cause": row["cause"], "changedFiles": row["changed"]}
    except (OSError, ValueError, TypeError, OverflowError):
        return {"state": "unknown", "seconds": None, "checkedAt": None, "checkouts": {}}
    found = {checkout["state"] for checkout in checkouts.values()}
    state = next((worst for worst in ("stuck", "changed") if worst in found), "ok")
    if now - checked > SILENT_ROUNDS * seconds:
        state = "silent"
    return {"state": state, "seconds": seconds, "checkedAt": _at(checked), "checkouts": checkouts}

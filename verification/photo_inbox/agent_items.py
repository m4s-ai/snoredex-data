"""Printings suggested by an agent from its app for inbox photos without one, without an API key (#710).

    python verification/photo_inbox/agent_items.py pending --out DIR
    python verification/photo_inbox/agent_items.py find WORD [WORD ...]
    python verification/photo_inbox/agent_items.py submit JOB --by Claude --reading TEXT ITEM [ITEM ...]

`pending` saves every photo that has neither a printing nor an agent's suggestion as DIR/JOB.jpg. The agent
reads the card (number, set code or symbol, language, name, visible stamp or edition mark), finds the
catalogue's candidates with `find`, and `submit`s one to five itemIds, the best first, with what it read.
The inbox shows them; assigning stays the owner's "Speichern". The inbox address comes from `--inbox` or
SNOREDEX_INBOX (http://host:8765), never from a file in the repository.
"""

import argparse
import json
import os
import sys
import unicodedata
from pathlib import Path

from agent_corners import call

FIND_LIMIT = 30


def fold(text):
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c)).casefold()


def pending(base, out):
    out.mkdir(parents=True, exist_ok=True)
    jobs = json.loads(call(base, "/jobs"))["jobs"]
    waiting = [job for job in jobs if not (job.get("itemId") or job.get("filedAs") or job.get("itemSuggestion"))]
    for job in waiting:
        (out / f"{job['id']}.jpg").write_bytes(call(base, f"/jobs/{job['id']}/preview?size=1600"))
        print(job["id"], job.get("specimenHint") or "", job.get("note") or "", sep="\t", flush=True)
    print(f"{len(waiting)} photos to identify in {out}", file=sys.stderr)


def matches(rows, words):
    """The rows whose label holds every word, accents and case ignored, as the inbox's own picker does."""
    words = [fold(word) for word in words]
    return [row for row in rows if all(word in fold(f"{row['label']} {row.get('language', '')}") for word in words)]


def find(base, words):
    hits = matches(json.loads(call(base, "/overview"))["rows"], words)
    for row in hits[:FIND_LIMIT]:
        print(row["itemId"], row["label"], sep="\t")
    if len(hits) > FIND_LIMIT:
        print(f"... and {len(hits) - FIND_LIMIT} more: add a word", file=sys.stderr)


def submit(base, job, by, reading, items):
    found = json.loads(call(base, f"/jobs/{job}/item/agent", {"candidates": items, "by": by, "reading": reading}))
    print(job, *found["itemSuggestion"]["candidates"])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--inbox", default=os.environ.get("SNOREDEX_INBOX"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("pending").add_argument("--out", type=Path, required=True)
    commands.add_parser("find").add_argument("words", nargs="+")
    sending = commands.add_parser("submit")
    sending.add_argument("job")
    sending.add_argument("--by", required=True, help="the agent, as the owner sees it: Claude, Codex")
    sending.add_argument("--reading", required=True, help="what the card shows, up to 240 characters")
    sending.add_argument("items", nargs="+", help="one to five itemIds, the best first")
    args = parser.parse_args()
    if not args.inbox:
        parser.error("the inbox address: --inbox or SNOREDEX_INBOX")
    if args.command == "pending":
        pending(args.inbox, args.out)
    elif args.command == "find":
        find(args.inbox, args.words)
    else:
        submit(args.inbox, args.job, args.by, args.reading, args.items)


if __name__ == "__main__":
    main()

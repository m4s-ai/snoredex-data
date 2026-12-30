"""Carry a planned post over to the photo that replaces its picture (owner decision, 2026-12-30).

"Neues nehmen" for a photo whose post has not gone out holds that order: `.posts/SPEC-nnnn` becomes
`.posts/.swap-SPEC-nnnn`, which the queue never reads, with a `swap.json` naming the new photo's job. Once
the catalogue shows the new photo, its own draft is ordered for the same time and accounts. A time that has
passed by then sends nothing: the post waits for the owner. A choice taken back puts the order back while its
time is still to come.
"""

from datetime import datetime, timedelta, timezone
import json
import shutil
import threading
import time

import posting

PREFIX = ".swap-"
RECORD = "swap.json"
RETRY = timedelta(minutes=10)  # a draft that cannot be built is not tried every round
ERRORS = (posting.UploaderError, OSError, ValueError, KeyError, TypeError, AttributeError)


def held_folder(root, specimen):
    folder = posting.order_folder(root, specimen)
    return folder.with_name(PREFIX + folder.name)


def read_held(root, specimen):
    """A held order with its swap record, or None."""
    folder = held_folder(root, specimen)
    if not (folder / RECORD).is_file():
        return None
    record = json.loads((folder / RECORD).read_text(encoding="utf-8"))
    return dict(record, order=json.loads((folder / "order.json").read_text(encoding="utf-8")))


def held_orders(root):
    found = []
    for path in sorted((root / posting.POSTS).glob(f"{PREFIX}SPEC-*/{RECORD}")):
        try:
            found.append(read_held(root, path.parent.name.removeprefix(PREFIX)))
        except ERRORS as error:
            print(f"Bildtausch {path.parent.name}: {type(error).__name__}: {error}", flush=True)
    return found


def by_item(root):
    return {held["order"]["itemId"]: held for held in held_orders(root)}


def due(held):
    return datetime.fromisoformat(held["order"]["dueAt"])


def ahead(held, now=None):
    return due(held) > (now or datetime.now(timezone.utc))


def write_record(root, held, **changes):
    record = {key: value for key, value in held.items() if key != "order"}
    posting.write_json(held_folder(root, held["specimen"]) / RECORD, dict(record, **changes))


def hold(root, specimen, job):
    """Take a post that has not gone out off the queue for the photo of `job`; any other order stays."""
    order = posting.read_order(root, specimen)
    if posting.order_state(order) in ("planned", "failed"):
        drop(root, specimen)
        folder = posting.order_folder(root, specimen)
        posting.write_json(folder / RECORD, {"specimen": specimen, "job": job})
        folder.rename(held_folder(root, specimen))
    elif held := read_held(root, specimen):
        write_record(root, held, job=job)  # another new photo of the same printing takes the post over


def drop(root, specimen):
    shutil.rmtree(held_folder(root, specimen), ignore_errors=True)


def release(root, specimen, now=None):
    """Back on the queue as it was planned; one whose time has passed is dropped, never sent late."""
    held = read_held(root, specimen)
    if held is None:
        return
    folder = posting.order_folder(root, specimen)
    if ahead(held, now) and not folder.exists():
        (held_folder(root, specimen) / RECORD).unlink()
        held_folder(root, specimen).rename(folder)
    else:
        drop(root, specimen)


def old_post(root, specimen):
    """What the page says about the post of a photo that is to be replaced, or None without one."""
    try:
        order = posting.read_order(root, specimen)
        held = None if order else read_held(root, specimen)
        if held:
            return {"specimen": specimen, "state": "held" if ahead(held) else "missed", "dueAt": held["order"]["dueAt"]}
        state = posting.order_state(order)
    except ERRORS:
        return {"specimen": specimen, "state": "unreadable", "dueAt": None}
    return state and {"specimen": specimen, "state": state, "dueAt": order.get("dueAt")}


def waiting(order, held):
    """Whether the post shown is the held one, which goes out with the new photo and not with a draft of now."""
    return bool(held) and order is None and ahead(held)


def post_fields(row, order, held, replaced_by):
    """The swap as the Posts tab shows it, and the order to show: the held one while its time is ahead."""
    fields = {"replacedBy": replaced_by, "swap": None}
    if held and order is None:
        fields["swap"] = {"job": held["job"], "dueAt": held["order"]["dueAt"], "problem": held.get("problem")}
        order = held["order"] if waiting(order, held) else None
    return dict(row, **fields, order=posting.order_view(order))


def settle_one(root, lock, inbox, held):
    """One held order. `inbox` gives the draft SPEC of each shared printing (`drafts`), the photos a waiting
    job replaces (`replaced`), the SPEC a job was filed as (`filed`), and orders a draft (`place`)."""
    old, item = held["specimen"], held["order"]["itemId"]
    new = inbox.drafts().get(item)
    if new is None or held.get("missed"):
        return
    if new == old:  # the new photo is not in the catalogue yet
        with lock:
            # the catalogue may move on between the two reads: only still showing the old photo means taken back
            if old not in inbox.replaced() and inbox.drafts().get(item) == old:
                release(root, old)
        return
    if ahead(held) and inbox.filed(held["job"]) == new:
        inbox.place(new, held)  # builds the draft, then orders it and drops the held one under the lock
    else:
        with lock:
            if read_held(root, old):
                write_record(root, held, missed=True, problem=None)


def settle(root, lock, inbox, waits=None):
    """One round over every held order; one that fails says why at its post and is tried again later."""
    waits = {} if waits is None else waits
    for held in held_orders(root):
        specimen, now = held["specimen"], datetime.now(timezone.utc)
        if ahead(held, now) and waits.get(specimen, now) > now:
            continue
        waits.pop(specimen, None)
        try:
            settle_one(root, lock, inbox, held)
        except ERRORS as error:
            waits[specimen] = now + RETRY
            print(f"Bildtausch {specimen}: {type(error).__name__}: {error}", flush=True)
            with lock:
                if current := read_held(root, specimen):
                    write_record(root, current, problem=str(error))


def run(one_round, every=30):
    waits = {}

    def loop():
        while True:
            try:
                one_round(waits)
            except ERRORS as error:
                print(f"Bildtausch: {error}", flush=True)
            time.sleep(every)

    threading.Thread(target=loop, name="post-swaps", daemon=True).start()

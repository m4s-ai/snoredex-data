"""Post an approved draft through the owner's uploader, now or at a chosen time (#646).

Only the owner's click creates an order. An order freezes the draft the owner saw (images, caption,
alt texts) beside it in the private data folder, so a later catalogue change never alters what goes
out. Each target account gets one uploader job; a target that failed before publishing can be sent
again on request, under a new attempt. Every request carries a `clientRef` the uploader deduplicates
on, so a restart between sending and recording a job never posts twice. Orders live on disk, so a
scheduled post survives a restart of the service.
"""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import threading
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

POSTS = ".posts"
ACTIVE = ("queued", "container_created", "processing", "publishing")
PLATFORMS = {"ig": "instagramPosts", "fb_page": "facebookPosts", "threads": "threadsPosts"}
SLIDE = re.compile(r"post(?:-([0-9]+))?\.jpg")


class UploaderError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    """A redirect is an error: urllib would send the key on to its target."""

    def redirect_request(self, *args, **kwargs):
        return None


OPENER = build_opener(NoRedirect)


class Uploader:
    """The owner's upload service; the API key comes from the environment, never from a file here."""

    def __init__(self, base, key, timeout=60):
        self.base, self.key, self.timeout = base.rstrip("/"), key, timeout

    def call(self, method, path, body=None, content_type="application/json"):
        data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
        request = Request(self.base + path, data=data, method=method,
                          headers={"Authorization": f"Bearer {self.key}", "Content-Type": content_type})
        try:
            with OPENER.open(request, timeout=self.timeout) as response:
                return json.loads(response.read())
        except HTTPError as error:
            try:
                message = json.loads(error.read()).get("error")
            except ValueError:
                message = None
            detail = f": {message}" if message else ""
            raise UploaderError(f"Uploader {method} {path}: HTTP {error.code}{detail}") from error
        except (OSError, ValueError) as error:  # URLError is an OSError
            raise UploaderError(f"Uploader {method} {path} nicht erreichbar: {error}") from error

    def accounts(self):
        return self.call("GET", "/api/v1/accounts")["accounts"]

    def media(self, jpeg):
        return self.call("POST", "/api/v1/media", jpeg, "image/jpeg")["media"]["url"]

    def upload(self, body):
        return self.call("POST", "/api/v1/upload", body)["job"]

    def job(self, job_id):
        return self.call("GET", f"/api/v1/jobs/{job_id}")["job"]


def write_json(path, data):
    """Replace a JSON record in one step, so a crash leaves the old or the new one: the inbox's jobs
    (app.py) and orders here share it. runner.write_state keeps its own, with its Windows retry."""
    temporary = path.with_name(f"{path.name}.{os.getpid()}-{threading.get_ident()}.tmp")  # one per writer (#1470)
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    os.replace(temporary, path)


def slides(folder):
    """The draft's images in carousel order: post.jpg, then post-2.jpg, post-3.jpg, ..."""
    numbered = [(int(match[1] or 1), path.name) for path in folder.iterdir() if (match := SLIDE.fullmatch(path.name))]
    return [name for _, name in sorted(numbered)]


def alt_name(image):
    return image.replace("post", "alt-text").replace(".jpg", ".txt")


def order_folder(root, specimen):
    if not re.fullmatch(r"SPEC-[0-9]{4,8}", str(specimen)):
        raise LookupError(specimen)
    return root / POSTS / specimen


def read_order(root, specimen):
    path = order_folder(root, specimen) / "order.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def due_time(value):
    if not value:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError("Gib Datum und Uhrzeit für den Post an.") from error
    if moment.tzinfo is None:
        raise ValueError("Die Uhrzeit braucht eine Zeitzone.")
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds")


def place_order(root, specimen, row, draft, accounts, known, at=None):
    """Freeze the draft the owner approved and queue it for the chosen accounts."""
    folder = order_folder(root, specimen)
    if folder.exists():
        raise PermissionError("Für diesen Entwurf gibt es schon einen Auftrag.")
    chosen = list(dict.fromkeys(accounts or []))
    if not chosen or any(account not in known for account in chosen):
        raise ValueError("Wähle mindestens ein verbundenes Konto.")
    images = slides(draft)
    order = {"specimen": specimen, "itemId": row["itemId"], "draft": draft.name, "id": secrets.token_hex(6),
             "createdAt": datetime.now(timezone.utc).isoformat(timespec="seconds"), "dueAt": due_time(at),
             "caption": (draft / "caption-draft.txt").read_text(encoding="utf-8").strip(),
             "images": [{"file": name, "alt": (draft / alt_name(name)).read_text(encoding="utf-8").strip()}
                        for name in images],
             "targets": {account: {"attempt": 1, "status": "pending"} for account in chosen}}
    staged = folder.with_name(".staged-" + folder.name)  # the queue reads SPEC-* folders only
    shutil.rmtree(staged, ignore_errors=True)
    staged.mkdir(parents=True)
    for name in images:
        shutil.copyfile(draft / name, staged / name)
    write_json(staged / "order.json", order)
    staged.rename(folder)
    return order


def cancel_order(root, specimen):
    order = read_order(root, specimen)
    if order is None:
        raise LookupError
    # a send that was started may have reached the uploader, even if the inbox never heard back or
    # stopped on the way: only a plan that was never tried goes back
    if any(target.get("tried") or target["status"] != "pending" for target in order["targets"].values()):
        raise PermissionError("Der Post ist schon unterwegs und lässt sich nicht mehr zurücknehmen.")
    shutil.rmtree(order_folder(root, specimen))


def retry_target(root, specimen, account):
    order = read_order(root, specimen)
    target = (order or {}).get("targets", {}).get(account)
    if target is None:
        raise LookupError
    if target["status"] != "failed":
        raise PermissionError("Nur ein gescheiterter Auftrag lässt sich erneut senden.")
    order["targets"][account] = {"attempt": target["attempt"] + 1, "status": "pending"}
    write_json(order_folder(root, specimen) / "order.json", order)
    return order


def media_urls(order, folder, uploader, cache):
    """The images under public URLs Meta can fetch, uploaded once per round: the uploader drops an
    image an hour after upload unless a running job uses it, so a later retry uploads it again."""
    if "urls" not in cache:
        cache["urls"] = [uploader.media((folder / image["file"]).read_bytes()) for image in order["images"]]
    return cache["urls"]


def request_body(order, account, urls):
    target = order["targets"][account]
    body = {"accountId": account, "caption": order["caption"],
            "clientRef": f"snoredex:{order['specimen']}:{order['id']}:{account}:{target['attempt']}"}
    if len(urls) == 1:
        return dict(body, imageUrl=urls[0], altText=order["images"][0]["alt"])
    return dict(body, images=[{"imageUrl": url, "altText": image["alt"]} for url, image in zip(urls, order["images"])])


def advance(order, folder, uploader, account, cache):
    """One step for one target: send it once, then follow its job until it is published or failed."""
    target = order["targets"][account]
    if target["status"] == "pending":
        job = uploader.upload(request_body(order, account, media_urls(order, folder, uploader, cache)))
    elif target["status"] in ACTIVE:
        job = uploader.job(target["jobId"])
    else:
        return
    target.update(jobId=job["id"], status=job["status"], permalink=job.get("permalink"), error=job.get("error"))
    if job["status"] == "published":  # the calendar day it went live, also after a later retry
        target.setdefault("publishedAt", datetime.now(timezone.utc).isoformat())
    target.pop("problem", None)


def withdrawn(path, assignments):
    """A never-tried order whose photo now belongs to another printing, or to none, is taken back, so a
    corrected assignment never posts the old printing's caption and link. A tried one may have arrived."""
    order = json.loads(path.read_text(encoding="utf-8"))
    if assignments.get(order["specimen"]) == order["itemId"]:
        return False
    if any(target.get("tried") or target["status"] != "pending" for target in order["targets"].values()):
        return False
    shutil.rmtree(path.parent)
    print(f"Post-Auftrag {path.parent.name} zurückgezogen: das Foto gehört nicht mehr zu {order['itemId']}.",
          flush=True)
    return True


def current_assignments(assignments):
    """Each shared photo's printing now; None when unchecked (no `assignments`), False when the catalogue
    cannot be read: then nothing new is sent, and running jobs are still followed (#1469)."""
    if assignments is None:
        return None
    try:
        current = assignments()
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"Post-Warteschlange: Katalog nicht lesbar ({type(error).__name__}), nichts Neues gesendet.", flush=True)
        return False
    return False if current is None else current


def stale(order, current):
    """Why a new send of `order` would be stale, or None. Only the printing the owner approved may go out:
    a first send and a new attempt both need its photo still assigned to it (#1469)."""
    if current is None:
        return None
    if current is False:
        return "Nicht gesendet: der Katalog ist gerade nicht lesbar. Nächster Versuch beim nächsten Durchlauf."
    if current.get(order["specimen"]) != order["itemId"]:
        return "Nicht gesendet: das Foto gehört nicht mehr zu diesem Druck. Der Post braucht eine neue Freigabe."
    return None


def tick(root, uploader, now=None, assignments=None):
    """Send every due order and follow its jobs; a failure to reach the uploader is retried next time.
    An order that cannot be read or processed is reported under its name, and the next one goes on (#676).
    `assignments` gives each shared photo's current printing (specimenId to itemId): an untried order whose
    photo moved is withdrawn, and in a partly sent one no further account is sent (#1469)."""
    moment = now or datetime.now(timezone.utc)
    current = current_assignments(assignments)
    for path in sorted((root / POSTS).glob("SPEC-*/order.json")):
        try:
            if isinstance(current, dict) and withdrawn(path, current):
                continue
            process(path, uploader, moment, current)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            print(f"Post-Auftrag {path.parent.name}: {type(error).__name__}: {error}", flush=True)


def process(path, uploader, moment, current=None):
    """One order: only its pending and running targets are sent or followed, and the order is written
    only when a target changed. A published or failed target costs no call and no write (#676).
    A target never sent waits while the order is stale; a tried one is resent under its old clientRef,
    which the uploader answers with the job it already has, and a running one is followed (#1469)."""
    order = json.loads(path.read_text(encoding="utf-8"))
    if datetime.fromisoformat(order["dueAt"]) > moment:
        return
    cache, held = {}, stale(order, current)
    for account, target in order["targets"].items():
        if target["status"] == "pending" or target["status"] in ACTIVE:
            step(path, order, uploader, account, cache, held)


def step(path, order, uploader, account, cache, held):
    """One pending or running target; `held` says why it may not be sent for the first time now."""
    target = order["targets"][account]
    before = dict(target)
    fresh = target["status"] == "pending" and not target.get("tried")
    if fresh and held:
        target["problem"] = held  # shown at the account; written once, cleared by the next good send
    else:
        if fresh:
            target["tried"] = True  # recorded before the uploader is called, so a crash cannot hide it
            write_json(path, order)
            before = dict(target)
        try:
            advance(order, path.parent, uploader, account, cache)
        except UploaderError as error:
            target["problem"] = str(error)
    if target != before:
        write_json(path, order)


def run_scheduler(root, uploader, lock, every=20, assignments=None):
    def loop():
        while True:
            with lock:
                try:
                    tick(root, uploader, assignments=assignments)
                except (OSError, ValueError, KeyError) as error:  # one broken order must not stop the queue
                    print(f"Post-Warteschlange: {error}", flush=True)
            time.sleep(every)

    threading.Thread(target=loop, name="post-queue", daemon=True).start()


def order_view(order):
    """What the page shows of an order: never the media URLs."""
    if order is None:
        return None
    return {"dueAt": order["dueAt"], "createdAt": order["createdAt"],
            "targets": {account: {key: target.get(key) for key in ("status", "permalink", "error", "problem",
                                                                    "attempt", "tried", "publishedAt")}
                        for account, target in order["targets"].items()}}


def target_state(target):
    """published, failed, pending or sending; one tried but still pending may have reached the uploader."""
    status = target["status"]
    return "sending" if status in ACTIVE or (status == "pending" and target.get("tried")) else status


def order_state(order):
    """How far an order has come: "planned" (never tried), "sending", "failed" on every account, "partial",
    "posted", or None without one. Only a planned or failed one certainly shows nothing online."""
    if not order:
        return None
    states = {target_state(target) for target in order["targets"].values()}
    if "sending" in states or {"published", "pending"} <= states:
        return "sending"
    if "published" in states:
        return "partial" if "failed" in states else "posted"
    return "failed" if "failed" in states else "planned"


def order_stage(order, item_id):
    """The posting stage after at least one of this order's selected targets has published."""
    if not order or order.get("itemId") != item_id:
        return None
    statuses = {target["status"] for target in order["targets"].values()}
    if "published" in statuses:
        return "posted" if statuses == {"published"} else "partial"
    return None


def saved_stages(root, shares):
    stages = {}
    for share in shares:
        try:
            item_id = share["itemId"]
            stage = order_stage(read_order(root, share["draftSpecimen"]), item_id)
        except (OSError, ValueError, LookupError, TypeError, AttributeError):
            continue  # the Posts tab reports unreadable orders at their own card
        if stage:
            stages[item_id] = stage
    return stages


def published_links(root):
    """Every permalink a published order reports, by item and data field, for the data PR."""
    links = {}
    for path in sorted(Path(root, POSTS).glob("SPEC-*/order.json")):
        try:
            order = json.loads(path.read_text(encoding="utf-8"))
            for account, target in order["targets"].items():
                field = PLATFORMS.get(account.split(":", 1)[0])
                if field and target["status"] == "published" and target.get("permalink"):
                    links.setdefault(order["itemId"], {}).setdefault(field, []).append(target["permalink"])
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            print(f"Post-Permalinks {path.parent.name}: {type(error).__name__}: {error}", flush=True)
    return links

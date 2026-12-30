"""Receive the owner's own JPEG or DNG photos in a private local inbox, then describe them.

Upload and card assignment are separate (#639): photos arrive without details, and a dashboard
lists every job with a preview and saves its SPEC number, note or exact printing. A job that has not
been filed as a specimen can be moved to a trash, restored from it, or deleted for good; the trash
empties itself after 30 days. With a catalogue checkout, an overview shows every printing and how
far its own photo has come (#641). Every photo here is the owner's own; images found elsewhere go
through the regular specimen intake, never through this inbox.
"""

from argparse import ArgumentParser
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
from ipaddress import ip_address
import json
import logging
from math import dist
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
import tempfile
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from urllib.parse import urlsplit

from flask import Flask, abort, jsonify, render_template, request, send_file
from PIL import Image, ImageOps
from waitress import serve

import corners as card_corners
from dng import dng_preview
import number_check
from overview import ITEM_ID, SHORT_BASE, Catalogue
import posting
from posting import write_json  # one atomic JSON writer for jobs and orders (#676)
import runner as intake_runner
import swaps
import sync_status
import toolchain

# an iPhone ProRAW DNG at 48 megapixels is often 75-100 MB
MAX_UPLOAD = 200 * 1024 * 1024
CHUNK = 64 * 1024
CONNECTIONS = 30
# free space no photo takes: every open connection may be spooling a full upload, and 2 GB stay for the
# job and order records and the intake run
RESERVE = CONNECTIONS * MAX_UPLOAD + 2 * 1024 ** 3
MAX_PIXELS = 60_000_000
# names no stranger can register on the internet; any other name must be listed in INBOX_HOSTS
HOME_SUFFIXES = (".local", ".lan", ".home", ".home.arpa", ".internal", ".localhost", ".fritz.box")
DNG_VERSION_TAG = 50706
JOB_ID = re.compile(r"[0-9a-f]{64}")
PREVIEW_SIZES = (400, 1600)
CLOSEUP_SIZE = 3200  # the longer side of the corner review's picture
# hidden, and never read by intake: it takes job folders named by their hash only
TRASH = ".trash"
DRAFTS = ".drafts"  # Instagram drafts, rebuilt from the checkout; intake reads hash folders only
SPOOL = ".spool"  # upload bodies while they arrive
KEEP_DELETED = timedelta(days=30)
TRASH_SWEEP = timedelta(hours=1)  # how often the running inbox expires the trash (#1477)
BUSY = ("queued", "running", "done")  # an intake run in these states gets no new start (#659)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def private_directory(directory):
    root = directory.resolve()
    if any((ancestor / ".git").exists() for ancestor in (root, *root.parents)):
        raise ValueError("Der Eingang muss außerhalb aller Git-Checkouts liegen.")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    return root


def field(form, key):
    """One text field of a JSON form, trimmed; absent, null and blank all read as ""."""
    return str(form.get(key) or "").strip()


def known_item(item, items):
    """Whether an itemId names a printing of the loaded catalogue (none is known without one)."""
    return bool(ITEM_ID.fullmatch(item)) and items is not None and item in items


def specimen_hint(form):
    """The SPEC number the owner typed, or "" for none."""
    specimen = field(form, "specimen").upper()
    if specimen and not re.fullmatch(r"SPEC-[0-9]{4,8}", specimen):
        raise ValueError("Gib die SPEC-Nummer im Format SPEC-0774 ein.")
    return specimen


def description(form, items=None):
    """The card details for one job, checked like the single upload always was, plus its printing."""
    specimen, note, item = specimen_hint(form), field(form, "note"), field(form, "itemId")
    if item and not known_item(item, items):
        raise ValueError("Wähle den Druck aus der Liste des Katalogs.")
    if not (specimen or note or item) or len(note) > 240:
        raise ValueError("Gib die SPEC-Nummer, den Druck oder eine kurze Notiz zur Karte an (bis 240 Zeichen).")
    return {"specimenHint": specimen or None, "note": note, "itemId": item or None}


def distinct_printings(candidates, items):
    """One to five different printings of the catalogue, as a list of itemIds."""
    return (isinstance(candidates, list) and 1 <= len(candidates) <= 5
            and all(isinstance(candidate, str) and candidate in items for candidate in candidates)
            and len(set(candidates)) == len(candidates))


def item_suggestion(form, items):
    """An agent's candidate printings, best first, and what it read off the card (#710)."""
    candidates = form.get("candidates")
    by, reading = field(form, "by")[:40], field(form, "reading")
    if not distinct_printings(candidates, items):
        raise ValueError("Nenne ein bis fünf verschiedene Drucke aus dem Katalog, den besten zuerst.")
    if not by:
        raise ValueError("Gib an, welcher Agent den Druck vorschlägt.")
    if not reading or len(reading) > 240:
        raise ValueError("Gib an, was auf der Karte zu lesen ist (bis 240 Zeichen).")
    return {"candidates": candidates, "by": by, "reading": reading}


def home_name(netloc, hosts, public_address=False):
    """Whether a Host header or an Origin names a device at home.

    A website can point its own domain at a home address (DNS rebinding), but not an IP address or a
    name nobody can register. As a Host any IP address is fine; as an Origin a public one is a website."""
    try:
        name = (urlsplit("//" + netloc).hostname or "").rstrip(".")
    except ValueError:
        return False
    if not name:
        return False
    try:
        return ip_address(name).is_private or public_address
    except ValueError:
        return "." not in name or name.endswith(HOME_SUFFIXES) or name in hosts


def refuse_foreign_site(hosts):
    """The inbox has no access code, so a website open in a browser at home must not reach it."""
    origin = request.headers.get("Origin")
    if not home_name(request.host, hosts, public_address=True):
        return jsonify(error="Unter diesem Namen antwortet der Eingang nicht. Ist es deiner, trage ihn "
                             "in INBOX_HOSTS ein."), 403
    if origin is not None and origin.partition("://")[2] != request.host and not home_name(
            origin.partition("://")[2], hosts):
        return jsonify(error="Diese Anfrage kommt von einer fremden Webseite."), 403
    return None


def check_size(pixels):
    if pixels > MAX_PIXELS:
        raise ValueError("Das Foto darf bis zu 60 Megapixel groß sein.")


def check_jpeg(path):
    try:
        with Image.open(path, formats=("JPEG",)) as image:
            check_size(image.width * image.height)
            image.load()
    except (OSError, Image.DecompressionBombError) as error:
        raise ValueError("Bitte wähle ein vollständiges JPEG-Foto.") from error


def is_dng(photo):
    """A TIFF whose first IFD carries DNGVersion, as the DNG specification requires."""
    order = {b"II*\0": "<", b"MM\0*": ">"}.get(photo.read(4))
    if not order:
        return False
    try:
        photo.seek(struct.unpack(order + "I", photo.read(4))[0])
        count = struct.unpack(order + "H", photo.read(2))[0]
        entries = photo.read(12 * count)
        if len(entries) < 12 * count:
            return False
        tags = {struct.unpack_from(order + "H", entries, 12 * index)[0] for index in range(count)}
    except (struct.error, OSError, ValueError):
        return False
    # ponytail: header-level check only; a raw decoder at intake proves the pixel data
    return DNG_VERSION_TAG in tags


def check_dng_preview(path):
    """The size limit for the embedded JPEG; a DNG without a readable one is kept as before."""
    try:
        with Image.open(BytesIO(dng_preview(path.read_bytes())), formats=("JPEG",)) as image:
            pixels = image.width * image.height
    except Image.DecompressionBombError:
        pixels = MAX_PIXELS + 1
    except (OSError, ValueError, KeyError, struct.error):
        return
    check_size(pixels)


def photo_kind(path):
    with path.open("rb") as photo:
        if photo.read(3) == b"\xff\xd8\xff":
            check_jpeg(path)
            return "jpg"
        photo.seek(0)
        if is_dng(photo):
            check_dng_preview(path)
            return "dng"
    raise ValueError("Bitte wähle ein JPEG- oder DNG-Foto.")


def write_photo(stream, folder):
    digest = sha256()
    upload = folder / "upload"
    with upload.open("xb") as photo:
        for chunk in iter(lambda: stream.read(CHUNK), b""):
            digest.update(chunk)
            photo.write(chunk)
    name = "photo." + photo_kind(upload)
    upload.rename(folder / name)
    return digest.hexdigest(), name


def receive(root, stream):
    """Store one photo as its own job; the job is the bytes, so a repeat is the same job."""
    if shutil.disk_usage(root).free < RESERVE:
        raise ValueError("Der Speicher des Eingangs ist fast voll. Bitte erst Platz schaffen.")
    with TemporaryDirectory(prefix=".incoming-", dir=root) as temp:
        staged = Path(temp) / "job"
        staged.mkdir(mode=0o700)
        digest, name = write_photo(stream, staged)
        receipt = {"id": digest, "status": "received", "file": name, "sha256": digest, "ownPhoto": True,
                   "specimenHint": None, "note": "", "receivedAt": now()}
        write_json(staged / "job.json", receipt)
        try:
            staged.rename(root / digest)
        except OSError:
            if not (root / digest).is_dir():
                raise
            return {"id": digest, "status": "received", "existing": True}
    # the photo is back, so its deleted copy is no longer needed
    shutil.rmtree(root / TRASH / digest, ignore_errors=True)
    return {"id": digest, "status": "received", "existing": False}


def job_folder(root, job_id):
    folder = root / job_id
    if not JOB_ID.fullmatch(job_id) or not (folder / "job.json").is_file():
        abort(404)
    return folder


JOB_LOCK = threading.RLock()  # ponytail: one lock for every job record; per-job locks if saves ever queue up


def read_job(folder):
    with JOB_LOCK:  # never while it is replaced: Windows refuses to replace a file open for reading
        return json.loads((folder / "job.json").read_text(encoding="utf-8"))


STALE_VIEW = "Das Foto wurde inzwischen geändert. Bitte die Seite neu laden."
PRINTING_BOUND = ("corners", "cornersApprovedAt", "numberCheck", "numberConfirmedAt", "ownerPhoto")


def update_job(folder, change):
    """Apply `change` to the job as it is on disk now and write it, unless `change` returns False. Every
    writer goes through here, so none replaces a newer edit with the snapshot it read earlier (#1470)."""
    with JOB_LOCK:
        job = read_job(folder)
        if change(job) is not False:
            write_json(folder / "job.json", job)
        return job


def edited(details, base, job):
    """The fields this view changed from what it showed (`base`); refused if one of them changed meanwhile."""
    seen, current = ({key: record.get(key) or ("" if key == "note" else None) for key in details}
                     for record in (base, job))
    if any(value != seen[key] and current[key] not in (seen[key], value) for key, value in details.items()):
        raise PermissionError("Das Foto wurde inzwischen anders beschrieben. Bitte die Seite neu laden.")
    return {key: value for key, value in details.items() if value != seen[key]}


def describe_job(folder, job, details, base=None):
    """The owner's form on the job as it is now. With `base`, the values that view showed, only the fields
    the owner changed are applied, and one someone else changed meanwhile is refused, not overwritten (#1470);
    without it (an older page, an agent) every field is the form's."""
    changed = edited(details, base, job) if isinstance(base, dict) else details
    if changed.get("itemId", job.get("itemId")) != job.get("itemId"):
        refuse_if_locked(folder)  # the note and the SPEC hint stay open
        for key in PRINTING_BOUND:  # corners and their check belong to the old printing
            job.pop(key, None)
    # an older job keeps the upload time it is listed by once its record is rewritten
    job.update(changed, receivedAt=received_at(folder, job), describedAt=now())


def received_at(folder, job):
    """When the photo arrived; a job from before receivedAt was recorded counts from its record's time."""
    return job.get("receivedAt") or datetime.fromtimestamp(
        (folder / "job.json").stat().st_mtime, timezone.utc).isoformat(timespec="seconds")


def job_summary(folder, catalogue=None):
    job = read_job(folder)
    received = received_at(folder, job)
    filed = catalogue.filed_as(folder) if catalogue else None
    if filed:
        job = adopt_filing(folder, filed, catalogue.filed_item(filed))
    described = bool(job.get("specimenHint") or job.get("note") or job.get("itemId"))
    agent = folder / "corners-agent.json"
    frame = json.loads(agent.read_text(encoding="utf-8")) if agent.is_file() else {}
    by = frame.get("by")
    printing = folder / "item-agent.json"
    suggestion = json.loads(printing.read_text(encoding="utf-8")) if printing.is_file() else None
    shown = None if filed else catalogue and catalogue.owner_photo(job.get("itemId"))
    return dict(job, receivedAt=received, described=described, filedAs=filed, cornersBy=by, cornersAgent=frame.get("corners"), itemSuggestion=suggestion,
                ownerPhotoOf=shown, oldPost=shown and swaps.old_post(folder.parent, shown["specimen"]))


def swap_rounds(root, queue, catalogue, place, scheduled):
    """One round over the planned posts that wait for a new photo (swaps.py), as a call, and with `scheduled`
    its thread; `place` orders one."""
    inbox = SimpleNamespace(
        drafts=lambda: {row["itemId"]: row["draftSpecimen"] for row in catalogue.shares()},
        replaced=lambda: replaced_photos(root, catalogue), place=place,
        filed=lambda job: (root / job / "job.json").is_file() and catalogue.filed_as(root / job))
    one_round = lambda waits=None: swaps.settle(root, queue, inbox, waits)
    if scheduled:
        swaps.run(one_round)
    return one_round


def replaced_photos(root, catalogue):
    """SPEC -> the waiting job whose photo the owner chose to replace it with; its post waits for that photo."""
    found = {}
    for folder in job_folders(root):
        try:
            choice = read_job(folder).get("ownerPhoto") or {}
            if choice.get("decision") == "replace" and not catalogue.filed_as(folder):
                found[choice["specimen"]] = folder.name
        except (OSError, ValueError, KeyError, AttributeError) as error:  # one broken job hides no post
            print(f"Bildtausch: Auftrag {folder.name[:12]} nicht lesbar ({type(error).__name__}).", flush=True)
    return found


def adopt_filing(folder, specimen, item_id):
    """A filed job takes its SPEC and printing from the catalogue, again whenever the catalogue
    reassigns them; a printing the catalogue cannot name unambiguously keeps the job's own pick.
    Only those two fields change, on the job as it is now, and the checks of an old printing go (#1470)."""
    adopted = {"specimenHint": specimen, **({"itemId": item_id} if item_id else {})}

    def adopt(job):
        if all(job.get(key) == value for key, value in adopted.items()):
            return False
        if job.get("itemId") != adopted.get("itemId", job.get("itemId")):
            for key in PRINTING_BOUND:
                job.pop(key, None)
        job.update(adopted, receivedAt=received_at(folder, job), describedAt=now())
        return None

    return update_job(folder, adopt)


def job_folders(root):
    return (path for path in root.iterdir() if JOB_ID.fullmatch(path.name) and (path / "job.json").is_file())


def record_problem(folder):
    """Why this job cannot be listed (the error's class), or None: one broken record hides no other job."""
    try:
        job = read_job(folder)
        if job["id"] != folder.name or not isinstance(job["file"], str) or not isinstance(received_at(folder, job), str):
            raise ValueError("Invalid job identity or receipt date")
        for name in ("corners-agent.json", "item-agent.json", intake_runner.STATE):
            if (folder / name).is_file() and not isinstance(json.loads((folder / name).read_text(encoding="utf-8")), dict):
                raise ValueError(f"{name} is no record")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        return type(error).__name__
    return None


def sound_jobs(root):
    return (folder for folder in job_folders(root) if record_problem(folder) is None)


def unreadable_jobs(root):
    """The jobs the lists leave out, for the page to name; their files stay as they are."""
    return sorted(folder.name for folder in job_folders(root) if record_problem(folder))


def all_jobs(root, catalogue=None):
    jobs = (job_summary(folder, catalogue) for folder in sound_jobs(root))
    return sorted(jobs, key=lambda job: job["receivedAt"], reverse=True)


def keep_filed(folder, catalogue):
    """The one guard of every way a job is lost: a filed job keeps its private original."""
    if catalogue is None:
        raise PermissionError("Ohne Katalog kann der Eingang nicht prüfen, ob das Foto schon übernommen ist.")
    filed = catalogue.filed_as(folder)
    if filed:
        raise PermissionError(f"Das Foto ist schon als {filed} übernommen und bleibt erhalten.")


def empty_trash(trash, catalogue):
    """Delete for good what has lain in the trash for longer than 30 days, except a filed job."""
    limit = datetime.now(timezone.utc) - KEEP_DELETED
    for job_id in unreadable_jobs(trash):
        print(f"Papierkorb: Auftrag {job_id[:12]} nicht lesbar, er bleibt liegen.", flush=True)
    for job in all_jobs(trash):
        try:
            expired = datetime.fromisoformat(job.get("deletedAt") or job["receivedAt"]) < limit
        except (ValueError, TypeError):  # no usable date: nothing is deleted on a guess
            print(f"Papierkorb: Auftrag {job['id'][:12]} hat kein lesbares Datum, er bleibt liegen.", flush=True)
            continue
        if expired:
            try:
                keep_filed(trash / job["id"], catalogue)
            except PermissionError:
                continue
            shutil.rmtree(trash / job["id"])


def sweep_trash(trash, catalogue, every=TRASH_SWEEP):
    """Expire the trash on a schedule, so listing it stays a plain read (#1477); retention is unchanged."""
    def loop():
        while True:
            time.sleep(every.total_seconds())
            try:
                empty_trash(trash, catalogue)
            except (OSError, ValueError, KeyError) as error:  # one unreadable job must not stop the sweep
                print(f"Papierkorb: {error}", flush=True)

    threading.Thread(target=loop, name="trash-sweep", daemon=True).start()


def to_trash(root, folder, catalogue):
    """Move one job out of the inbox, unless intake may already have filed it."""
    keep_filed(folder, catalogue)
    update_job(folder, lambda job: job.update(receivedAt=received_at(folder, job), deletedAt=now()))
    trash = root / TRASH
    trash.mkdir(mode=0o700, exist_ok=True)
    shutil.rmtree(trash / folder.name, ignore_errors=True)
    folder.rename(trash / folder.name)


def preview(folder, size):
    """A small JPEG of the job's photo: upright, without Exif or XMP, kept beside the job."""
    cached = folder / f"preview-{size}.jpg"
    if not cached.is_file():
        with Image.open(BytesIO(source_photo(folder))) as image:
            upright = ImageOps.exif_transpose(image).convert("RGB")
            profile = image.info.get("icc_profile")
        upright.thumbnail((size, size), Image.Resampling.LANCZOS)
        out = BytesIO()
        upright.save(out, "JPEG", quality=85, icc_profile=profile)
        cached.with_suffix(".tmp").write_bytes(out.getvalue())
        os.replace(cached.with_suffix(".tmp"), cached)
    return cached


def closeup(folder, box):
    """A part of the upright photo at close to full resolution, its shadows lifted: a dark card border before
    a dark backdrop shows its edge (owner, 2026-12-24). For judging a frame only; never filed or published."""
    with Image.open(BytesIO(source_photo(folder))) as image:
        part = ImageOps.exif_transpose(image).convert("RGB").crop(box)
        profile = image.info.get("icc_profile")
    part.thumbnail((CLOSEUP_SIZE, CLOSEUP_SIZE), Image.Resampling.LANCZOS)
    out = BytesIO()
    part.point([round(255 * (value / 255) ** 0.55) for value in range(256)] * 3).save(
        out, "JPEG", quality=88, icc_profile=profile)
    return out.getvalue()


def photo_box(text, size):
    """`x0,y0,x1,y1` inside the photo, else None."""
    values = [int(value) for value in text.split(",") if value.strip().isdecimal()]
    if len(values) != 4 or not (values[0] < values[2] <= size[0] and values[1] < values[3] <= size[1]):
        return None
    return values


def source_photo(folder):
    """The photo the archive copy is made of: a DNG's embedded full-size preview, or the JPEG itself."""
    photo = next(folder.glob("photo.*"))
    data = photo.read_bytes()
    try:
        return dng_preview(data) if photo.suffix == ".dng" else data
    except (ValueError, KeyError, struct.error):
        abort(404)


def suggested_corners(folder):
    """Card quads in the upright full-size photo, the coordinates intake uses; cached beside the job."""
    cached = folder / "corners-suggested.json"
    if not cached.is_file():
        with Image.open(BytesIO(source_photo(folder))) as image:
            upright = ImageOps.exif_transpose(image)
            found = {"size": list(upright.size), "candidates": card_corners.suggest(upright)}
        write_json(cached, found)
    found = json.loads(cached.read_text(encoding="utf-8"))
    agent = folder / "corners-agent.json"
    if agent.is_file():  # an agent's frame comes first: the editor starts from it (#710)
        found["agent"] = json.loads(agent.read_text(encoding="utf-8"))
        found["candidates"] = [found["agent"]["corners"], *found["candidates"]]
    return found


def corners_in_photo(value, size):
    """Four [x, y] pixel pairs, all inside the photo."""
    try:
        quad = [[int(x), int(y)] for x, y in value]
    except (TypeError, ValueError):
        quad = []
    if len(quad) != 4 or any(not (0 <= x < size[0] and 0 <= y < size[1]) for x, y in quad):
        raise ValueError("Die Ecken müssen alle vier im Foto liegen.")
    return quad


def approved_corners(value, size):
    """Four [x, y] pairs clockwise from top left inside the photo, framing a card wide enough for the gallery."""
    quad = corners_in_photo(value, size)
    turn = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(quad, quad[1:] + quad[:1]))
    if turn <= 0:
        raise ValueError("Die Ecken stehen nicht im Uhrzeigersinn ab oben links.")
    # the face as gallery_prepare.extract measures it, so an approval is one intake can crop
    width = int(min(dist(quad[0], quad[1]), dist(quad[3], quad[2])))
    height = int(min(dist(quad[0], quad[3]), dist(quad[1], quad[2])))
    if width < 600:
        raise ValueError("Die Karte ist im Foto schmaler als 600 Pixel. Bitte näher fotografieren.")
    if height <= width:
        raise ValueError("Die Ecken ergeben keine hochkant stehende Karte. Bitte die Ecken prüfen.")
    return quad


def snapped_corners(folder, rough, size):
    """An agent's rough frame snapped to the card's edges. The editor starts from it, so it must be one the
    owner can approve unchanged; otherwise the rough frame stays."""
    with Image.open(BytesIO(source_photo(folder))) as image:
        quad = card_corners.refine(ImageOps.exif_transpose(image).convert("RGB"), rough)
    try:
        return approved_corners(quad, size)
    except ValueError:
        return approved_corners(rough, size)


def repository_modules():
    root = Path(__file__).resolve().parents[2]
    for path in (root / "scripts", root / "verification"):
        if str(path) not in sys.path:
            sys.path.append(str(path))


def cover(folder, quad, repo=None):
    """The post's title image from these corners, as the Instagram exporter makes it; toned towards the
    printing's render when the catalogue checkout is known."""
    repository_modules()
    from card_pages import read_social
    from instagram_package import cover_tone, post_image

    target = None
    if repo:
        item_id = read_job(folder).get("itemId")
        rows = json.loads((Path(repo) / "data/images.json").read_text(encoding="utf-8"))["galleryImages"]
        try:
            target = cover_tone(rows, item_id, read_social(Path(repo)).get(item_id), Path(repo))
        except Exception:  # noqa: BLE001  any unreadable render costs the preview its exact tone, never the preview
            logging.getLogger(__name__).exception("cover tone of %s: the median render tone instead", item_id)
            from gallery_prepare import RENDER_TONE
            target = RENDER_TONE
    return post_image(source_photo(folder), [tuple(pair) for pair in quad], target)[0]


def card_face(folder, job, repo=None):
    """The new photo as the gallery would show it: the approved corners' card face, toned like the filed one,
    to compare with the printing's present photo. Kept beside the job, one per frame and printing."""
    quad = [tuple(pair) for pair in job["corners"]]
    name = sha256(json.dumps([quad, job.get("itemId")]).encode()).hexdigest()[:16]
    cached = folder / f"face-{name}.webp"
    if not cached.is_file():
        repository_modules()
        from gallery_prepare import RENDER_TONE, extract, render_tone, tone, webp_renditions
        target = RENDER_TONE
        if repo:
            rows = json.loads((Path(repo) / "data/images.json").read_text(encoding="utf-8"))["galleryImages"]
            target = render_tone(rows, job.get("itemId"), repo)[0]
        with Image.open(BytesIO(source_photo(folder))) as image:
            face, _ = extract(ImageOps.exif_transpose(image).convert("RGB"), quad)
        staged = cached.with_suffix(f".{threading.get_ident()}.tmp")  # the list and the comparison may both ask
        staged.write_bytes(webp_renditions(tone(face, target))[-1][0])
        os.replace(staged, cached)
    return cached


def number_reading(folder, quad, item, language):
    """The collector number read from the card face these corners frame, against the printing (#658)."""
    repository_modules()
    from gallery_prepare import extract

    with Image.open(BytesIO(source_photo(folder))) as image:
        face, _ = extract(ImageOps.exif_transpose(image).convert("RGB"), [tuple(pair) for pair in quad])
    found = number_check.check(face, item.get("collectorNumber"), item.get("collectorNumberDenominator"), language)
    return dict(found, itemId=item["itemId"], checkedAt=now())


def restore(root, folder):
    if (root / folder.name).exists():
        raise PermissionError("Dieses Foto ist schon wieder im Eingang.")
    update_job(folder, lambda job: [job.pop("deletedAt", None)])
    folder.rename(root / folder.name)


def exporter(repo):
    """The checkout's own Instagram exporter, which reads that checkout's data (#625)."""
    return [sys.executable, str(Path(repo) / "verification" / "instagram_package.py")]


def code_stamp(command):
    """When the exporter's code last changed, its own folder and the repository's scripts included. With the
    catalogue's stamp it says when a draft's fingerprint must be asked for again (#678)."""
    script = Path(command[-1])
    files = [*script.parent.glob("*.py"), *(script.parents[1] / "scripts").glob("*.py")]
    return max(path.stat().st_mtime_ns for path in files)


def fingerprint(command, photos, specimen):
    """What the exporter says this SPEC's draft is made of (#678): one hash over its photographs, its
    printing, its share row and the exporter's code. Building nothing, it stays cheap."""
    try:
        done = subprocess.run([*command, specimen, "--photos", str(photos), "--fingerprint"],
                              capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError(f"Der Entwurf ließ sich nicht prüfen: {error}") from error
    lines = (done.stdout if done.returncode == 0 else done.stderr or done.stdout).strip().splitlines()
    if done.returncode or not lines or not re.fullmatch(r"[0-9a-f]{64}", lines[-1]):
        raise ValueError(lines[-1] if lines else "Der Entwurf ließ sich nicht prüfen.")
    return lines[-1]


def draft(cache, command, photos, specimen, key):
    """The post draft of one specimen, built once per fingerprint into the private data folder (#678)."""
    folder = cache / f"{specimen}-{key[:16]}"
    if not (folder / "manifest.json").is_file():
        try:
            done = subprocess.run([*command, specimen, "--photos", str(photos), "--out", str(folder)],
                                  capture_output=True, text=True, timeout=180)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ValueError(f"Der Entwurf ließ sich nicht bauen: {error}") from error
        if done.returncode:
            lines = (done.stderr or done.stdout).strip().splitlines()
            raise ValueError(lines[-1] if lines else "Der Entwurf ließ sich nicht bauen.")
        for old in cache.glob(f"{specimen}-*"):  # drafts from older inputs
            if old != folder:
                shutil.rmtree(old, ignore_errors=True)
    return folder


def post_view(row, folder):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    image = f"/posts/{row['draftSpecimen']}/image"
    slides = [{"image": f"{image}?n={number}",
               "alt": (folder / posting.alt_name(name)).read_text(encoding="utf-8").strip()}
              for number, name in enumerate(posting.slides(folder), start=1)]
    return dict(row, caption=(folder / "caption-draft.txt").read_text(encoding="utf-8"),
                alt=slides[0]["alt"], slides=slides, draft=folder.name,
                open=manifest["requiredBeforePosting"], image=image)


def frozen_view(row, order):
    """An ordered post as it goes out: the caption, images and alt texts its order froze."""
    image = f"/posts/{row['draftSpecimen']}/image"
    slides = [{"image": f"{image}?n={number}", "alt": frozen["alt"]}
              for number, frozen in enumerate(order["images"], start=1)]
    return dict(row, caption=order["caption"] + "\n", alt=slides[0]["alt"], slides=slides, draft=order["draft"],
                open=[], image=image)


def security_headers(response, image_origin):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    images = " ".join(filter(None, ("'self'", image_origin)))
    response.headers["Content-Security-Policy"] = (
        f"default-src 'self'; img-src {images}; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    )
    return response


# what the image copies of the repository: a change here on main needs a rebuild (#666)
CODE_PATHS = ("scripts", "apps/photo_inbox", ":(glob)verification/*.py")


def git_output(checkout, *args):
    """git's exit code and output in a checkout; None when git cannot run there."""
    try:
        done = subprocess.run(["git", "-C", str(checkout), *args], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.returncode, done.stdout


def head(checkout):
    """A checkout's HEAD commit and its date; None when it is no readable checkout."""
    done = git_output(checkout, "log", "-1", "--format=%H %cI") if checkout else None
    parts = done[1].split() if done and done[0] == 0 else []
    return {"commit": parts[0], "date": parts[1]} if len(parts) == 2 else None


def code_version():
    """The code this process runs, read once at start (#666): the image names the commit it was built
    from (INBOX_COMMIT); run from a checkout, it is that checkout's HEAD at start. Unknown stays None."""
    built = os.environ.get("INBOX_COMMIT")
    if built:
        return {"commit": built, "date": os.environ.get("INBOX_BUILT_AT") or None, "source": "image"}
    return dict(head(Path(__file__).resolve().parents[2]) or {"commit": None, "date": None}, source="checkout")


def running_version(code, repo, photos, tools=None, sync=None):
    """The running code, its tools against the accepted ones (#681), the mounted checkouts now (#666) and
    whether `sync` keeps them current (#1799)."""
    changed = None  # whether the synced catalogue checkout carries other inbox code than is running
    if repo and code["commit"]:
        done = git_output(repo, "diff", "--quiet", code["commit"], "HEAD", "--", *CODE_PATHS)
        changed = {0: False, 1: True}.get(done[0]) if done else None
    return {"code": code, "codeChanged": changed, "tools": tools, "data": head(repo), "photos": head(photos),
            "sync": sync_status.report(sync)}


def intake_blocked(folder, job):
    """Why the job cannot be filed now, or None when it can (#659): the intake script's own rules, the
    owner's choice for a printing that already shows an owner photo included."""
    if job["filedAs"]:
        return f"Schon übernommen als {job['filedAs']}."
    import intake  # loads the repository's modules only where a runner is set up
    try:
        record, _corners = intake.job_input(folder)
        intake.owner_photo_guard(record, (job.get("ownerPhotoOf") or {}).get("specimen"), folder)
    except intake.Refused as error:
        return str(error)
    return None


def run_blocked(folder, job, run):
    """Why no run may start now, or None. A run that failed after its filing resumes although the
    catalogue already names the job's SPEC: only publishing and the alias are left."""
    if run.get("status") in BUSY:
        return None  # the page shows the run itself
    if run.get("status") == "failed" and "intake" in run.get("done", []):
        return None
    return intake_blocked(folder, job)


def with_intake(job, folder, runner):
    """A job as the page lists it, with its intake run and whether the button may start one."""
    if runner is None:
        return dict(job, intake=None)
    run = intake_runner.read_state(folder)
    return dict(job, intake={"run": run or None, "blocked": run_blocked(folder, job, run),
                             "locked": intake_runner.assignment_lock(run)})


RUN_FIELDS = ("status", "step", "done", "error", "specimen", "pr", "aliasPr", "alias", "origin", "queuedAt",
              "startedAt", "finishedAt", "updatedAt", "batch", "batchExcluded", "publishRun", "aliasRun", "aliasReused")
PULL_URL = f"https://github.com/{intake_runner.REPO}/pull/"
RUN_URL = f"https://github.com/{intake_runner.REPO}/actions/runs/"


def run_view(job, run):
    """One intake run as the Läufe tab shows it (#685): what the run records for the page and its links,
    never its approval, its pushed commits or its workflow request tokens."""
    view = {key: run.get(key) for key in RUN_FIELDS}
    links = {"prUrl": view["pr"] and f"{PULL_URL}{view['pr']}",
             "aliasPrUrl": view["aliasPr"] and f"{PULL_URL}{view['aliasPr']}",
             "publishUrl": view["publishRun"] and f"{RUN_URL}{view['publishRun']}",
             "aliasRunUrl": view["aliasRun"] and f"{RUN_URL}{view['aliasRun']}",
             "shortUrl": view["alias"] and SHORT_BASE + view["alias"]}
    return dict(view, **links, jobId=job["id"], file=job["file"], itemId=job.get("itemId"))


def all_runs(root, catalogue):
    """Every job's run, the newest first (#685); a job that never ran has none, and is not read (#1477)."""
    runs = [run_view(job_summary(folder, catalogue), run) for folder in job_folders(root)
            if (folder / intake_runner.STATE).is_file() and record_problem(folder) is None
            and (run := intake_runner.read_state(folder)).get("status")]
    return sorted(runs, key=lambda run: run["updatedAt"] or "", reverse=True)


def refuse_if_locked(folder):
    """D01 (#672): an approval holds for one printing, so a run's printing and corners stay as approved."""
    locked = intake_runner.assignment_lock(intake_runner.read_state(folder))
    if locked:
        raise PermissionError(locked)


def ready_jobs(root, catalogue):
    """The nightly round: every job that may start a run, a failed one included."""
    ready = []
    for folder in job_folders(root):
        try:
            job = job_summary(folder, catalogue)
            if job["id"] != folder.name or not isinstance(job["receivedAt"], str):
                raise ValueError("Invalid job identity or receipt date")
            run = intake_runner.read_state(folder)
            if run.get("status") not in BUSY and not run_blocked(folder, job, run):
                ready.append((job["receivedAt"], folder.name))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            print(f"Nachtlauf: Auftrag {folder.name[:12]} übersprungen ({type(error).__name__}).", flush=True)
    ready.sort(key=lambda entry: entry[0], reverse=True)
    return [job_id for _, job_id in ready]


def create_app(directory, repo=None, fetch=None, photos=None, command=None, uploader=None, schedule=True,  # noqa: C901  (ruff counts the routes defined inside)
               runner=None, hosts=(), sync=None):
    root = private_directory(directory)
    (root / posting.POSTS).mkdir(mode=0o700, exist_ok=True)
    queue = threading.Lock()  # the scheduler and the order routes never change an order at once
    trash = root / TRASH
    trash.mkdir(mode=0o700, exist_ok=True)
    drafts = root / DRAFTS
    drafts.mkdir(mode=0o700, exist_ok=True)
    catalogue = Catalogue(repo, **({"fetch": fetch} if fetch else {})) if repo else None
    empty_trash(trash, catalogue)
    if schedule:
        sweep_trash(trash, catalogue)
    posting_runs = uploader and schedule
    if posting_runs:  # after the catalogue: the queue checks each order against it
        posting.run_scheduler(root, uploader, queue, assignments=catalogue.assignments if catalogue else lambda: None)
    # catalogue thumbnails come from the published site; the page loads nothing else from outside
    image_origin = "/".join(catalogue.base.split("/")[:3]) if catalogue else ""
    code = code_version()  # a later pull into the checkout does not change the code already imported
    tools = toolchain.report()  # installed once, so read once (#681)
    if runner and schedule:
        runner.start()
        runner.nightly(lambda: ready_jobs(root, catalogue))
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD

    @app.before_request
    def home_only():
        return refuse_foreign_site(hosts)

    @app.after_request
    def private_response(response):
        return security_headers(response, image_origin)

    @app.get("/")
    def index():
        return render_template("index.html", version=running_version(code, repo, photos, tools, sync))

    @app.get("/health")
    def health():
        """The container's probe (#1477): the inbox answers and can write its jobs, without the page or Git."""
        ready = root.is_dir() and trash.is_dir() and os.access(root, os.W_OK)
        return jsonify(ok=ready), 200 if ready else 503

    @app.get("/version")
    def version():
        return jsonify(running_version(code, repo, photos, tools, sync))

    @app.errorhandler(413)
    def upload_limit(_error):
        return jsonify(error="Bitte wähle ein Foto bis 200 MB."), 413

    @app.errorhandler(404)
    def not_found(_error):
        return jsonify(error="Diesen Auftrag gibt es nicht."), 404

    @app.errorhandler(PermissionError)
    def refused(error):
        return jsonify(error=str(error)), 409

    @app.post("/uploads")
    def upload():
        if request.mimetype != "application/octet-stream":
            return jsonify(error="Bitte wähle ein JPEG- oder DNG-Foto."), 415
        try:
            receipt = receive(root, request.stream)
        except ValueError as error:
            return jsonify(error=str(error)), 400
        return jsonify(receipt), 200 if receipt["existing"] else 201

    @app.get("/jobs")
    def jobs():
        listed = [with_intake(job, root / job["id"], runner) for job in all_jobs(root, catalogue)]
        return jsonify(jobs=listed, unreadable=unreadable_jobs(root), catalogue=catalogue is not None,
                       intake=runner is not None)

    @app.get("/runs")
    def runs():
        """Every intake run the jobs record and the last nightly round (#685); it reads, it starts nothing."""
        return jsonify(runner=runner is not None, runs=all_runs(root, catalogue),
                       night=intake_runner.read_night(root))

    @app.post("/jobs/<job_id>/intake")
    def start_intake(job_id):
        """The owner's "Übernehmen" (#659): queue the job for the intake run."""
        folder = job_folder(root, job_id)
        if runner is None:
            return jsonify(error="Die Übernahme ist hier nicht eingerichtet."), 503
        job = with_intake(job_summary(folder, catalogue), folder, runner)
        if job["intake"]["blocked"]:
            return jsonify(error=job["intake"]["blocked"]), 409
        if (job["intake"]["run"] or {}).get("status") in BUSY or not runner.submit(job_id):
            return jsonify(error="Die Übernahme läuft schon oder ist fertig."), 409
        return jsonify(with_intake(job_summary(folder, catalogue), folder, runner)), 202

    @app.get("/<any(jobs, trash):place>/<job_id>/preview")
    def job_preview(place, job_id):
        size = request.args.get("size", type=int)
        if size not in PREVIEW_SIZES:
            abort(404)
        folder = job_folder(root if place == "jobs" else trash, job_id)
        # bytes, not a path: no open handle outlives the response (Windows cannot delete an open file)
        return send_file(BytesIO(preview(folder, size).read_bytes()), mimetype="image/jpeg")

    @app.post("/jobs/<job_id>")
    def describe(job_id):
        folder = job_folder(root, job_id)
        form = request.get_json(silent=True) or {}
        try:
            details = description(form, catalogue.active_items() if catalogue else None)
        except ValueError as error:
            return jsonify(error=str(error)), 400
        update_job(folder, lambda job: describe_job(folder, job, details, form.get("base")))
        return jsonify(with_intake(job_summary(folder, catalogue), folder, runner))

    @app.get("/jobs/<job_id>/corners")
    def corner_suggestion(job_id):
        folder = job_folder(root, job_id)
        job = read_job(folder)
        return jsonify(dict(suggested_corners(folder), approved=job.get("corners")))

    @app.post("/jobs/<job_id>/corners")
    def approve_corners(job_id):
        """The owner's approval of the card corners intake crops and frames the post with (#657)."""
        folder = job_folder(root, job_id)
        if catalogue and catalogue.filed_as(folder):
            raise PermissionError("Das Foto ist schon übernommen; seine Ecken stehen im Katalog.")
        refuse_if_locked(folder)
        job = read_job(folder)
        if not job.get("itemId"):
            return jsonify(error="Ordne dem Foto zuerst einen Druck zu."), 400
        printing = job["itemId"]
        try:
            quad = approved_corners((request.get_json(silent=True) or {}).get("corners"),
                                    suggested_corners(folder)["size"])
        except ValueError as error:
            return jsonify(error=str(error)), 400
        item = catalogue.active_items().get(printing) if catalogue else None
        reading = item and number_reading(folder, quad, item, catalogue.languages.get(item.get("localizationId")))

        def approve(job):  # read off the face for the printing shown; refused if it changed meanwhile
            if job.get("itemId") != printing:
                raise PermissionError("Der Druck hat sich inzwischen geändert. Bitte die Ecken neu prüfen.")
            refuse_if_locked(folder)  # again: a run may have started while the number was read
            job.update(corners=quad, cornersApprovedAt=now())
            job.pop("numberConfirmedAt", None)  # a new frame is read again, and confirmed again if it must be
            if reading:
                job["numberCheck"] = reading

        update_job(folder, approve)
        return jsonify(with_intake(job_summary(folder, catalogue), folder, runner))

    @app.post("/jobs/<job_id>/corners/agent")
    def agent_corners(job_id):
        """An agent's card frame as fractions of the upright photo, snapped to the card's edges and offered
        first; never an approval, which stays the owner's (#710). With `exact` the agent has checked the
        frame on the photo and it stays as sent: on a dark or holo border the snap takes the inner edge."""
        folder = job_folder(root, job_id)
        form = request.get_json(silent=True) or {}
        size = suggested_corners(folder)["size"]
        try:
            rough = [[float(x) * size[0], float(y) * size[1]] for x, y in form.get("corners")]
        except (TypeError, ValueError):
            return jsonify(error="Die Ecken sind vier [x, y]-Paare als Anteil von Breite und Höhe."), 400
        by = field(form, "by")[:40]
        if not by:
            return jsonify(error="Gib an, welcher Agent die Ecken vorschlägt."), 400
        exact = form.get("exact") is True
        try:
            quad = approved_corners(rough, size)  # the same frame rules as an approval
        except ValueError as error:
            return jsonify(error=str(error)), 400
        if not exact:
            quad = snapped_corners(folder, rough, size)
        write_json(folder / "corners-agent.json", {"corners": quad, "by": by, "exact": exact, "at": now()})
        return jsonify(suggested_corners(folder))

    @app.post("/jobs/<job_id>/item/agent")
    def agent_item(job_id):
        """An agent's candidate printings for a photo without one, best first, with what it read off the card;
        never an assignment, which stays the owner's "Speichern" (#710)."""
        folder = job_folder(root, job_id)
        if catalogue is None:
            return jsonify(error="Vorschläge brauchen einen Katalog (--repo)."), 503
        job = read_job(folder)
        if job.get("itemId") or catalogue.filed_as(folder):
            return jsonify(error="Das Foto hat schon einen Druck."), 409
        try:
            suggestion = item_suggestion(request.get_json(silent=True) or {}, catalogue.active_items())
        except ValueError as error:
            return jsonify(error=str(error)), 400
        write_json(folder / "item-agent.json", dict(suggestion, at=now()))
        return jsonify(with_intake(job_summary(folder, catalogue), folder, runner))

    @app.post("/jobs/<job_id>/number")
    def confirm_number(job_id):
        """The owner confirms the assignment although the number read differs: intake may go on. It holds
        for the reading that view showed, its printing and time; another one is refused, not confirmed (#1470)."""
        folder = job_folder(root, job_id)
        seen = request.get_json(silent=True) or {}

        def confirm(job):
            check = job.get("numberCheck") or {}
            if check.get("result") != "mismatch":
                return False
            if not seen.get("itemId") or (job.get("itemId"), check.get("itemId"), check.get("checkedAt")) != (
                    seen["itemId"], seen["itemId"], seen.get("checkedAt")):
                raise PermissionError(STALE_VIEW)
            job["numberConfirmedAt"] = now()
            return None

        if (update_job(folder, confirm).get("numberCheck") or {}).get("result") != "mismatch":
            return jsonify(error="Es gibt keine abweichende Nummer zu bestätigen."), 400
        return jsonify(with_intake(job_summary(folder, catalogue), folder, runner))

    @app.post("/jobs/<job_id>/owner-photo")
    def decide_owner_photo(job_id):
        """The owner's choice for a printing that already shows their own photo: "replace" makes this photo
        its image and takes a post along that has not gone out (swaps.py), "keep" files it as further
        evidence only. It holds for that very photo."""
        folder = job_folder(root, job_id)
        refuse_if_locked(folder)
        seen = request.get_json(silent=True) or {}
        decision = seen.get("decision")
        if decision not in ("replace", "keep"):
            return jsonify(error="Wähle „ersetzen“ oder „nur als Beleg“."), 400
        summary = job_summary(folder, catalogue)
        shown = summary["ownerPhotoOf"]
        if not shown:
            return jsonify(error="Der Druck zeigt noch kein eigenes Foto."), 400

        def decide(job):  # for the printing and photo that view showed; refused if either changed (#1470)
            if (job.get("itemId"), summary.get("itemId"), shown["specimen"]) != (
                    seen.get("itemId"), seen.get("itemId"), seen.get("specimen")):
                raise PermissionError(STALE_VIEW)
            job["ownerPhoto"] = {"decision": decision, "specimen": shown["specimen"], "decidedAt": now()}

        with queue:  # the queue sends nothing of the old photo between the choice and the swap
            update_job(folder, decide)
            if decision == "replace":
                swaps.hold(root, shown["specimen"], job_id)
            elif shown["specimen"] not in replaced_photos(root, catalogue):
                swaps.release(root, shown["specimen"])
        return jsonify(with_intake(job_summary(folder, catalogue), folder, runner))

    @app.get("/jobs/<job_id>/owner-photo")
    def shown_owner_photo(job_id):
        """The photo the printing shows now, for the comparison; only the one that view names."""
        shown = job_summary(job_folder(root, job_id), catalogue)
        if (shown["ownerPhotoOf"] or {}).get("specimen") != request.args.get("specimen"):
            raise PermissionError(STALE_VIEW)
        picture = catalogue.owner_photo_file(shown["itemId"]) if shown["ownerPhotoOf"] else None
        if picture is None:
            abort(404)
        return send_file(BytesIO(picture.read_bytes()), mimetype="image/webp")

    @app.get("/jobs/<job_id>/face")
    def new_card_face(job_id):
        folder = job_folder(root, job_id)
        job = read_job(folder)
        if not job.get("corners"):
            abort(404)
        return send_file(BytesIO(card_face(folder, job, repo).read_bytes()), mimetype="image/webp")

    @app.get("/jobs/<job_id>/closeup")
    def corner_closeup(job_id):
        folder = job_folder(root, job_id)
        box = photo_box(request.args.get("box", ""), suggested_corners(folder)["size"])
        if box is None:
            return jsonify(error="Der Ausschnitt liegt nicht im Foto."), 400
        return send_file(BytesIO(closeup(folder, box)), mimetype="image/jpeg")

    @app.get("/jobs/<job_id>/cover")
    def cover_preview(job_id):
        folder = job_folder(root, job_id)
        values = [int(v) for v in request.args.get("c", "").split(",") if v.strip().isdigit()]
        try:
            quad = approved_corners(list(zip(values[::2], values[1::2])), suggested_corners(folder)["size"])
        except ValueError as error:
            return jsonify(error=str(error)), 400
        return send_file(BytesIO(cover(folder, quad, repo)), mimetype="image/jpeg")

    @app.delete("/jobs/<job_id>")
    def delete(job_id):
        folder = job_folder(root, job_id)
        if intake_runner.read_state(folder).get("status") in ("queued", "running"):
            raise PermissionError("Die Übernahme dieses Fotos läuft gerade.")
        to_trash(root, folder, catalogue)
        return jsonify(id=job_id, status="deleted")

    @app.get("/trash")
    def trashed():
        return jsonify(jobs=all_jobs(trash, catalogue), unreadable=unreadable_jobs(trash), keepDays=KEEP_DELETED.days)

    @app.post("/trash/<job_id>/restore")
    def restore_job(job_id):
        restore(root, job_folder(trash, job_id))
        return jsonify(id=job_id, status="received")

    @app.delete("/trash/<job_id>")
    def delete_for_good(job_id):
        folder = job_folder(trash, job_id)
        keep_filed(folder, catalogue)
        shutil.rmtree(folder)
        return jsonify(id=job_id, status="gone")

    @app.get("/overview")
    def overview():
        if catalogue is None:
            return jsonify(error="Die Übersicht braucht einen Katalog (--repo)."), 404
        view = catalogue.overview(all_jobs(root, catalogue))
        stages = posting.saved_stages(root, catalogue.shares())
        for row in view["rows"]:
            row["stage"] = stages.get(row["itemId"], row["stage"])
        view["stages"] = (*view["stages"][:-1], "partial", view["stages"][-1])
        return jsonify(view)

    building = threading.Lock()
    keys = {}  # SPEC -> (catalogue and code stamp, fingerprint): asked again only after a change (#678)

    def key_of(specimen, ask):
        """The SPEC's fingerprint while nothing changed since it was asked for; else asked anew, or None."""
        built_by = command or exporter(repo)
        catalogue.refresh()
        stamp = (catalogue.stamp, code_stamp(built_by))
        if keys.get(specimen, (None,))[0] != stamp:
            if not ask:
                return None
            keys[specimen] = (stamp, fingerprint(built_by, photos, specimen))
        return keys[specimen][1]

    def current_draft(specimen):
        # one build at a time: two requests for an unbuilt draft would race for the same folder
        with building:
            return draft(drafts, command or exporter(repo), photos, specimen, key_of(specimen, ask=True))

    def built_draft(specimen):
        """The draft as already built for the current inputs, or None; it starts no exporter (#678)."""
        key = key_of(specimen, ask=False)
        folder = drafts / f"{specimen}-{key[:16]}" if key else None
        return folder if folder and (folder / "manifest.json").is_file() else None

    def draft_view(row, order, folder):
        # an ordered post shows what it froze, which is what goes out, never a newer draft
        if order:
            stage = posting.order_stage(order, row["itemId"]) or row["stage"]
            return frozen_view(dict(row, stage=stage), order)
        return post_view(row, folder) if folder else dict(row, opened=False)

    @app.get("/posts")
    def posts():
        """The drafts of every printing ready for Instagram or posted, each with its order (#646)."""
        if catalogue is None:
            return jsonify(error="Die Posts brauchen einen Katalog (--repo)."), 404
        if photos is None:
            return jsonify(error="Für die Entwürfe fehlt das Fotoarchiv (--photos)."), 404
        views, held, replaced = [], swaps.by_item(root), replaced_photos(root, catalogue)
        for row in catalogue.shares():
            order = None
            try:  # an order.json that cannot be read shows at its own post and blocks no other (#676)
                order = posting.read_order(root, row["draftSpecimen"])
                # the list starts no exporter: a draft is built when it is opened (#678)
                swap = held.get(row["itemId"])
                built = None if order or swaps.waiting(order, swap) else built_draft(row["draftSpecimen"])
                views.append(swaps.post_fields(draft_view(row, order, built), order, swap,
                                               replaced.get(row["draftSpecimen"])))
            except (ValueError, OSError, KeyError) as error:
                views.append(dict(row, error=str(error), order=posting.order_view(order)))
        return jsonify(posts=views, canPost=uploader is not None)

    @app.get("/posts/<specimen>")
    def post_detail(specimen):
        """One post opened (#678): its draft, built now unless it is built for the current inputs already."""
        row = shared_specimen(specimen)
        order = None
        try:
            order = posting.read_order(root, specimen)
            swap = swaps.by_item(root).get(row["itemId"])
            built = None if order or swaps.waiting(order, swap) else current_draft(specimen)
            return jsonify(swaps.post_fields(draft_view(row, order, built), order, swap,
                                             replaced_photos(root, catalogue).get(specimen)))
        except (ValueError, OSError, KeyError) as error:
            return jsonify(dict(row, error=str(error), order=posting.order_view(order)))

    def shared_row(specimen):
        rows = catalogue.shares() if catalogue and photos else []
        return next((row for row in rows if row["draftSpecimen"] == specimen), None)

    def shared_specimen(specimen):
        return shared_row(specimen) or abort(404)

    @app.get("/posts/<specimen>/image")
    def post_image(specimen):
        shared_specimen(specimen)
        folder = posting.order_folder(root, specimen)
        if not (folder / "order.json").is_file():
            try:
                folder = current_draft(specimen)
            except ValueError:
                abort(404)
        names = posting.slides(folder)
        number = request.args.get("n", 1, type=int)
        if not 1 <= number <= len(names):
            abort(404)
        return send_file(BytesIO((folder / names[number - 1]).read_bytes()), mimetype="image/jpeg",
                         download_name=f"{specimen}-{names[number - 1]}")

    # the inbox posts only as SnoreDex on Instagram, its Facebook page and Threads, never to the
    # uploader's other accounts (owner decision 2026-11-25)
    def snoredex_accounts():
        return [account for account in uploader.accounts()
                if account.get("platform") in ("instagram", "facebook_page", "threads")
                and (account.get("displayName") or "").casefold() == "snoredex"]

    @app.get("/accounts")
    def accounts():
        if uploader is None:
            return jsonify(error="Zum Posten fehlt der Uploader (--uploader)."), 404
        try:
            return jsonify(accounts=[{key: account.get(key) for key in ("id", "platform", "displayName")}
                                     for account in snoredex_accounts()])
        except posting.UploaderError as error:
            return jsonify(error=str(error)), 502

    @app.post("/posts/<specimen>/order")
    def place_order(specimen):
        """Only the owner's click lands here: post now, or at the time they chose."""
        row = shared_specimen(specimen)
        if uploader is None:
            return jsonify(error="Zum Posten fehlt der Uploader (--uploader)."), 404
        body = request.get_json(silent=True) or {}
        try:
            folder = current_draft(specimen)
            if body.get("draft") != folder.name:
                raise PermissionError("Der Entwurf hat sich geändert. Bitte die neue Fassung prüfen.")
            known = {account["id"] for account in snoredex_accounts()}
            with queue:
                if specimen in replaced_photos(root, catalogue):
                    raise PermissionError("Ein neues Foto ersetzt dieses Bild. Sobald es übernommen ist, lässt sich "
                                          "der Post einplanen.")
                order = posting.place_order(root, specimen, row, folder, body.get("accounts"), known, body.get("at"))
                if held := swaps.by_item(root).get(row["itemId"]):
                    swaps.drop(root, held["specimen"])  # planned anew by the owner
        except (ValueError, posting.UploaderError) as error:
            return jsonify(error=str(error)), 400
        return jsonify(order=posting.order_view(order)), 201

    @app.delete("/posts/<specimen>/order")
    def cancel_order(specimen):
        with queue:
            try:
                posting.cancel_order(root, specimen)
            except LookupError:
                held = swaps.by_item(root).get(shared_specimen(specimen)["itemId"])
                if held is None:
                    abort(404)
                swaps.drop(root, held["specimen"])
        return jsonify(status="cancelled")

    @app.post("/posts/<specimen>/retry")
    def retry(specimen):
        with queue:
            try:
                order = posting.retry_target(root, specimen, (request.get_json(silent=True) or {}).get("account"))
            except LookupError:
                abort(404)
        return jsonify(order=posting.order_view(order))

    def place_swapped(specimen, held):
        """The new photo's post for the time and accounts the owner planned the old one for (2026-12-30)."""
        folder = current_draft(specimen)
        known = {account["id"] for account in snoredex_accounts()}
        with queue:
            if swaps.read_held(root, held["specimen"]) is None or not swaps.ahead(held):
                return  # taken back or passed meanwhile
            if posting.read_order(root, specimen) is None:
                posting.place_order(root, specimen, shared_row(specimen), folder, held["order"]["targets"], known,
                                    held["order"]["dueAt"])
            swaps.drop(root, held["specimen"])

    app.extensions["swap_round"] = swap_rounds(root, queue, catalogue, place_swapped, posting_runs)
    return app


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True, help="private persistent folder outside Git")
    parser.add_argument("--host", default="127.0.0.1", help="0.0.0.0 makes it reachable in the home network")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--repo", type=Path, help="checkout of snoredex-data main for the overview and the trash")
    parser.add_argument("--photos", type=Path, help="checkout of snoredex-photos for the Instagram drafts")
    parser.add_argument("--sync-status", type=Path, help="the status file of the sync service (docker/sync.sh)")
    parser.add_argument("--uploader", help="base URL of the owner's uploader; its key comes from UPLOADER_KEY")
    args = parser.parse_args()
    key = os.environ.get("UPLOADER_KEY")
    if args.uploader and not key:
        parser.error("--uploader braucht den Schlüssel in UPLOADER_KEY")
    # the intake run only with both accesses (#659); compose mounts /dev/null where no key is set
    token, deploy_key = os.environ.get("INTAKE_GITHUB_TOKEN"), os.environ.get("PHOTOS_DEPLOY_KEY")
    deploy_key = deploy_key if deploy_key and Path(deploy_key).is_file() else None
    try:
        app = create_app(args.data_dir, args.repo, photos=args.photos,
                         uploader=posting.Uploader(args.uploader, key) if args.uploader else None,
                         runner=intake_runner.Runner(args.data_dir, intake_runner.GitHub(token), deploy_key,
                                                     photos_reference=args.photos)
                         if token and deploy_key else None,
                         hosts=os.environ.get("INBOX_HOSTS", "").lower().split(), sync=args.sync_status)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    # waitress spools a large body into the temporary folder: on the data volume, as the container's
    # /tmp is memory, so parallel uploads cannot use it up
    spool = args.data_dir.resolve() / SPOOL
    spool.mkdir(mode=0o700, exist_ok=True)
    tempfile.tempdir = str(spool)
    serve(app, host=args.host, port=args.port, threads=2, connection_limit=CONNECTIONS, max_request_body_size=MAX_UPLOAD)


if __name__ == "__main__":
    main()

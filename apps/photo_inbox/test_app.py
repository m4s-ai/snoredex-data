"""Acceptance checks for the private photo inbox (#626, #639, #641): bulk upload of JPEG and DNG, the
dashboard that describes each job, the trash, the overview of every printing, restart, the German
mobile page and the derived archive copy.

Needs the inbox and browser requirements:
    pip install -r requirements.txt -r apps/photo_inbox/requirements.lock
    python apps/photo_inbox/test_app.py
"""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import time
import tracemalloc
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image, ImageChops, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
from waitress.server import create_server

import agent_corners
import agent_items
import corners as card_corners
import app as inbox
from app import create_app, read_job, ready_jobs
from derive import carries_location, derive
from dng import dng_preview
import night_batch
from overview import Catalogue, STAGES, unique_labels
from permalinks import add_links, record as import_links
import posting
import runner
import toolchain


def jpeg(colour=(200, 40, 40), size=(64, 48), gps=False):
    exif = Image.Exif()
    if gps:  # synthetic coordinates: the inbox keeps the raw bytes, GPS included, private
        exif.get_ifd(0x8825).update({1: "N", 2: (10.0, 20.0, 30.0), 3: "E", 4: (10.0, 20.0, 30.0)})
    out = BytesIO()
    Image.new("RGB", size, colour).save(out, "JPEG", exif=exif)
    return out.getvalue()


CARD = [[300, 400], [1380, 410], [1370, 1910], [310, 1900]]  # a card's corners in card_photo(), upright


def off_card(quad):
    """The largest distance, in pixels along x or y, of a corner of `quad` from the card's own."""
    return max(abs(a - b) for p, q in zip(quad, CARD) for a, b in zip(p, q))


def card_photo(number=None, woven=False, border=False):
    """A phone photo stored sideways (orientation 6): one light card on a dark wall, as on its stand,
    with its collector number printed at the bottom right when given; `woven` gives the wall the hard
    pixel-scale texture of the owner's fabric backdrop; `border` gives the card a dark border."""
    upright = Image.new("RGB", (1700, 2300), (20, 20, 24))
    draw = ImageDraw.Draw(upright)
    for x in range(0, 1700, 8) if woven else ():
        draw.line([(x, 0), (x, 2300)], fill=(150, 150, 150), width=2)
        draw.line([(0, x), (1700, x)], fill=(150, 150, 150), width=2)
    draw.polygon([tuple(p) for p in CARD], fill=(48, 48, 56) if border else (225, 205, 60))
    if border:
        inner = [(x + (45 if x < 850 else -45), y + (45 if y < 1150 else -45)) for x, y in CARD]
        draw.polygon(inner, fill=(225, 205, 60))
    if number:
        draw.text((1080, 1800), number, fill=(10, 10, 10), font=ImageFont.load_default(size=56))
    exif = Image.Exif()
    exif[274] = 6
    out = BytesIO()
    upright.transpose(Image.Transpose.ROTATE_90).save(out, "JPEG", exif=exif, quality=92)
    return out.getvalue()


def dng(order=b"II", tag=50706):
    """The smallest TIFF whose first IFD holds one tag; 50706 (DNGVersion) makes it a DNG."""
    end = "<" if order == b"II" else ">"
    entry = struct.pack(end + "HHI", tag, 1, 4) + bytes([1, 4, 0, 0])
    return order + struct.pack(end + "HI", 42, 8) + struct.pack(end + "H", 1) + entry + bytes(68)


def post(client, body, content_type="application/octet-stream"):
    return client.post("/uploads", data=body, headers={"Content-Type": content_type})


def jobs(root):
    return sorted(path.name for path in root.iterdir() if path.name not in (".trash", ".drafts", ".posts"))


def upload_checks(root, app, client):
    """Photos arrive without details: each is its own job, all of them the owner's own (#639)."""
    photo = jpeg(gps=True)
    digest = sha256(photo).hexdigest()
    first = post(client, photo)
    assert first.status_code == 201 and first.json == {"id": digest, "status": "received", "existing": False}
    stored = root / digest
    assert (stored / "photo.jpg").read_bytes() == photo, "raw bytes kept unchanged"
    with Image.open(stored / "photo.jpg") as kept:
        assert kept.getexif().get_ifd(0x8825), "GPS stays in the private original"
    receipt = read_job(stored)
    assert receipt["ownPhoto"] is True and receipt["sha256"] == digest and receipt["receivedAt"]
    assert receipt["specimenHint"] is None and receipt["note"] == ""
    assert b"\r\n" not in (stored / "job.json").read_bytes()
    assert post(client, photo).json["existing"] is True, "double tap is the same job"

    raw = dng(b"MM")
    taken = post(client, raw)
    assert taken.status_code == 201 and (root / taken.json["id"] / "photo.dng").read_bytes() == raw, "a DNG is kept"
    assert post(client, dng(b"II")).status_code == 201, "little-endian DNG"
    kept = jobs(root)
    with patch.object(inbox.shutil, "disk_usage", lambda _path: SimpleNamespace(free=inbox.RESERVE - 1)):
        full = post(client, jpeg((7, 7, 7)))
    assert full.status_code == 400 and "voll" in full.json["error"], "an almost full disk takes no photo"

    tiff = BytesIO()
    huge = [dng_with_preview(claiming(jpeg((4, 4, 4)), *size)) for size in ((65000, 65000), (8000, 8000))]
    Image.new("RGB", (8, 8)).save(tiff, "TIFF")
    big = BytesIO()
    Image.new("L", (7800, 7800)).save(big, "JPEG")
    refused = [(tiff.getvalue(), 400), (dng(tag=305), 400), (dng()[:12], 400), (b"not a photo", 400),
               (jpeg((1, 2, 3))[:300], 400), (big.getvalue(), 400), *((body, 400) for body in huge)]
    for body, expected in refused:
        response = post(client, body)
        assert response.status_code == expected and response.json["error"], (expected, response.status_code)
    assert post(client, jpeg((1, 2, 3)), "image/jpeg").status_code == 415
    assert jobs(root) == kept, "a refused upload leaves nothing behind"
    app.config["MAX_CONTENT_LENGTH"] = 1024
    too_big = post(client, bytes(2048))
    assert too_big.status_code == 413 and "200 MB" in too_big.json["error"]
    app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024
    return photo, digest


def dashboard_checks(root, client, digest):
    """The list, the previews and the description, saved like the single workflow saved it."""
    listed = client.get("/jobs").json["jobs"]
    assert {job["id"] for job in listed} == set(jobs(root))
    assert [job["receivedAt"] for job in listed] == sorted((job["receivedAt"] for job in listed), reverse=True)
    assert all(not job["described"] for job in listed)

    with_preview = post(client, dng_with_preview(camera_jpeg())).json["id"]
    for job_id in (digest, with_preview):
        picture = client.get(f"/jobs/{job_id}/preview?size=400")
        assert picture.status_code == 200 and picture.mimetype == "image/jpeg"
        with Image.open(BytesIO(picture.data)) as small:
            assert max(small.size) <= 400 and not small.getexif(), "small, upright, no Exif or GPS"
            assert not carries_location(picture.data)
    with Image.open(BytesIO(client.get(f"/jobs/{with_preview}/preview?size=1600").data)) as large:
        assert large.size == (48, 64), "the DNG's preview, turned upright by its orientation"
    plain_dng = next(job["id"] for job in listed if job["file"] == "photo.dng")
    assert client.get(f"/jobs/{plain_dng}/preview?size=400").status_code == 404, "no embedded preview"
    assert client.get(f"/jobs/{digest}/preview?size=999").status_code == 404
    assert client.get("/jobs/../../etc/preview?size=400").status_code == 404

    for bad in ({}, {"specimen": "SPEC-12"}, {"note": "x" * 241}, {"itemId": ITEMS["none"]}):
        assert client.post(f"/jobs/{digest}", json=bad).status_code == 400, bad
    assert client.post(f"/jobs/{'0' * 64}", json={"note": "x"}).status_code == 404
    saved = client.post(f"/jobs/{digest}", json={"specimen": "spec-0774", "note": " Relaxo "})
    assert saved.status_code == 200 and saved.json["described"] is True
    record = read_job(root / digest)
    assert record["specimenHint"] == "SPEC-0774" and record["note"] == "Relaxo" and record["describedAt"]
    fixed = client.post(f"/jobs/{digest}", json={"note": "Relaxo, korrigiert"}).json
    assert fixed["specimenHint"] is None and fixed["note"] == "Relaxo, korrigiert", "a description can be corrected"
    assert (root / digest / "photo.jpg").read_bytes() == jpeg(gps=True), "describing never touches the photo"
    assert post(client, jpeg(gps=True)).json["existing"] is True, "a described photo uploads as the same job"


def api_checks(root):
    app = create_app(root)
    client = app.test_client()
    photo, digest = upload_checks(root, app, client)
    dashboard_checks(root, client, digest)
    page = client.get("/")
    assert page.status_code == 200 and page.headers["Cache-Control"] == "no-store"
    assert "frame-ancestors 'none'" in page.headers["Content-Security-Policy"]
    assert client.get("/health").json == {"ok": True}, "the container's probe reads no page and no Git (#1477)"
    restarted = create_app(root).test_client()
    again = [job for job in restarted.get("/jobs").json["jobs"] if job["id"] == digest]
    assert again and again[0]["note"] == "Relaxo, korrigiert", "jobs and descriptions survive a restart"
    refused = restarted.delete(f"/jobs/{digest}")
    assert refused.status_code == 409 and "Katalog" in refused.json["error"], "no deleting blind"
    assert restarted.get("/overview").status_code == 404
    return photo, digest


ITEMS = {stage: f"item-{index:08d}-0000-0000-0000-000000000000" for index, stage in enumerate(STAGES)}
BASE = "https://example.test/snoredex/"
OWNER_STAGES = ("filed", "online", "ready", "posted")


def item(stage):
    language = "LOCALIZATION:WEST:en" if stage == "none" else "LOCALIZATION:WEST:de"
    return {"itemId": ITEMS[stage], "active": True, "localSetCode": "JU", "collectorNumber": str(STAGES.index(stage) + 1),
            "collectorNumberDenominator": "64", "localizationId": language, "finish": "holo",
            "edition": "1st Edition", "cardName": "Snorlax", "localCardName": "Relaxo", "imageAssetId": f"asset-{stage}",
            "sourcePrintingId": f"P-{stage}",
            "markings": [{"text": "Prerelease stamp", "role": "distribution-promo"}] if stage == "online" else []}


# the build of a test checkout: its catalogue is a file of the fixture
BUILD_STUB = ("import pathlib, sys\n"
              "source = pathlib.Path(__file__).resolve().parents[1] / 'data/catalogue.json'\n"
              "pathlib.Path(sys.argv[2]).write_bytes(source.read_bytes())\n")


def catalogue_repo(folder, filed_photo):
    """A checkout of main with one printing at every stage; `filed` holds the inbox photo `filed_photo`."""
    assets = [{"assetId": f"asset-{stage}", "path": f"verification/specimens/SPEC-0{900 + index}.jpg"}
              for index, stage in enumerate(STAGES)]
    specimens = [{"specimenId": f"SPEC-0{900 + STAGES.index(stage)}", "photographedBy": "collection owner",
                  "photographSha256": filed_photo if stage == "filed" else f"sha256:{stage}"} for stage in OWNER_STAGES]
    # the printings without an own photo show a third party's photo
    specimens += [{"specimenId": f"SPEC-0{900 + index}", "photographedBy": "third party", "photographSha256": None}
                  for index in range(2)]
    files = {
        "data/catalogue.json": {
            "meta": {"assetBaseUrl": BASE, "dataAsOf": "2026-11-24"},
            "items": [item(stage) for stage in STAGES] + [dict(item("none"), itemId="item-retired", active=False)],
            "localizations": [{"localizationId": "LOCALIZATION:WEST:de", "displayName": "German"},
                              {"localizationId": "LOCALIZATION:WEST:en", "displayName": "English"}],
            "assets": assets},
        "data/specimens.json": {"specimens": specimens},
        "data/social.json": {"shares": [{"itemId": ITEMS["ready"], "specimenId": "SPEC-0904", "instagramPosts": [],
                              "shortAlias": "sdready"},
                             {"itemId": ITEMS["posted"], "specimenId": "SPEC-0905", "shortAlias": "sdposted",
                              "instagramPosts": ["https://www.instagram.com/p/test/"]}]},
        "data/images.json": {"galleryImages": []},
    }
    for name, data in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(json.dumps(data), encoding="utf-8", newline="\n")
    (folder / "scripts").mkdir(exist_ok=True)
    (folder / "scripts/build.py").write_text(BUILD_STUB, encoding="utf-8", newline="\n")
    return folder


def published(_url):
    """The site as Pages serves it: the online stages show their own photo, `filed` still an older one."""
    return {"items": [{"itemId": ITEMS[stage], "imageAssetId": "asset-old" if stage == "filed" else f"asset-{stage}"}
                      for stage in STAGES]}


def unreachable(_url):
    raise OSError("offline")


def rewrite(path, change):
    """Change a JSON file in place, as a pulled commit, the passing days or a crash leave it."""
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data), encoding="utf-8", newline="\n")


def mark_filed(repo, folder, specimen_id):
    """Intake files this job: the checkout now names its archive copy as a specimen's photograph."""
    photo = "sha256:" + sha256(derive(folder)[0]).hexdigest()
    rewrite(repo / "data/specimens.json", lambda data: data["specimens"].append(
        {"specimenId": specimen_id, "photographedBy": "collection owner", "photographSha256": photo}))


def age(record):
    old = (datetime.now(timezone.utc) - timedelta(days=31)).isoformat(timespec="seconds")
    rewrite(record, lambda job: job.update(deletedAt=old))


def broken_record_checks(temp):
    """One damaged record stops neither the start nor a list; the page names it and its files stay."""
    root = Path(temp) / "broken-records"
    client = create_app(root).test_client()
    sound, torn, unlisted = (post(client, jpeg((n, 40, 9))).json["id"] for n in (20, 120, 220))
    (root / torn / "job.json").write_text('{"id": "', encoding="utf-8")
    (root / unlisted / "item-agent.json").write_text("[", encoding="utf-8")
    trashed, dateless = "e" * 64, "f" * 64
    for name, text in ((trashed, '{"id'), (dateless, json.dumps({"id": dateless, "file": "a.jpg", "receivedAt": "gestern"}))):
        (root / ".trash" / name).mkdir()
        (root / ".trash" / name / "job.json").write_text(text, encoding="utf-8")
    client = create_app(root, schedule=False).test_client()  # it starts, and the sweep at start keeps both
    listed = client.get("/jobs").json
    assert [job["id"] for job in listed["jobs"]] == [sound] and listed["unreadable"] == sorted((torn, unlisted)), listed
    trash = client.get("/trash").json
    assert [job["id"] for job in trash["jobs"]] == [dateless] and trash["unreadable"] == [trashed], trash
    (root / torn / "intake-run.json").write_text('{"status": "done"}', encoding="utf-8")
    assert client.get("/runs").json["runs"] == [], "a run of an unreadable job is left out"
    assert (root / torn / "photo.jpg").is_file() and (root / ".trash" / trashed / "job.json").is_file()


def guard_checks(root, repo):
    """A filed job is never lost, however it is deleted, and the checkout is read as it is now."""
    client = create_app(root, repo, published).test_client()
    late = post(client, jpeg((11, 22, 33))).json["id"]
    mark_filed(repo, root / late, "SPEC-0950")  # no overview call in between
    assert client.delete(f"/jobs/{late}").status_code == 409, "a job filed since the last overview stays"
    trashed = post(client, jpeg((44, 55, 66))).json["id"]
    assert client.delete(f"/jobs/{trashed}").status_code == 200
    mark_filed(repo, root / ".trash" / trashed, "SPEC-0951")  # filed after it was trashed
    assert client.delete(f"/trash/{trashed}").status_code == 409, "no deleting a filed job for good"
    age(root / ".trash" / trashed / "job.json")
    listed = client.get("/trash").json["jobs"]
    assert [(job["id"], job["filedAs"]) for job in listed] == [(trashed, "SPEC-0951")], "the sweep keeps it"
    assert client.post(f"/trash/{trashed}/restore").status_code == 200

    blind = post(client, jpeg((77, 88, 99))).json["id"]
    client.delete(f"/jobs/{blind}")
    age(root / ".trash" / blind / "job.json")
    create_app(root)  # a restart without catalogue cannot tell, so it keeps the trash
    assert (root / ".trash" / blind).is_dir()
    assert blind in {job["id"] for job in client.get("/trash").json["jobs"]}, "listing expires nothing (#1477)"
    create_app(root, repo, published, schedule=False)  # the sweep at start expires it
    assert not (root / ".trash" / blind).exists()
    swept = post(client, jpeg((12, 34, 56))).json["id"]
    client.delete(f"/jobs/{swept}")
    age(root / ".trash" / swept / "job.json")
    inbox.sweep_trash(root / ".trash", inbox.Catalogue(repo, fetch=published), every=timedelta(seconds=0.05))
    for _ in range(100):  # the running inbox's own sweep expires it, with no one listing the trash
        if not (root / ".trash" / swept).exists():
            break
        time.sleep(0.05)
    assert not (root / ".trash" / swept).exists(), "the scheduled sweep empties the trash after 30 days"

    rewrite(repo / "data/catalogue.json",
            lambda doc: doc["items"].append(dict(item("none"), itemId="item-99999999-0000-0000-0000-000000000000")))
    added = client.post(f"/jobs/{late}", json={"itemId": "item-99999999-0000-0000-0000-000000000000"})
    assert added.status_code == 200, "a printing added to the checkout is offered at once"
    adoption_checks(client, repo, root / late)

    broken = post(client, dng_with_preview(b"\xff\xd8\xff\xe0\x00\x10garbage")).json["id"]
    assert client.get("/jobs").status_code == 200, "a job intake cannot derive does not break the list"
    assert not (root / broken / "archive.sha256").exists(), "a failed derivation is tried again later"
    # one stored before the upload checked its size: the list, the nightly round and the trash still work
    (root / broken / "photo.dng").write_bytes(dng_with_preview(claiming(jpeg((4, 4, 4)), 65000, 65000)))
    assert client.get("/jobs").status_code == client.get("/overview").status_code == 200
    assert isinstance(ready_jobs(root, Catalogue(repo, published)), list), "the nightly round goes on"
    assert client.delete(f"/jobs/{broken}").status_code == 200, "the job can be deleted"
    assert client.delete(f"/trash/{broken}").status_code == 200, "for good too"


def cite(repo, specimen_id, printings):
    def recited(data):
        for row in data["specimens"]:
            if row["specimenId"] == specimen_id:
                row["citedBy"] = printings
    rewrite(repo / "data/specimens.json", recited)


def adoption_checks(client, repo, folder):
    """A filed job shows its SPEC and printing, and follows the catalogue when it reassigns them."""
    record = lambda: read_job(folder)
    picked = "item-99999999-0000-0000-0000-000000000000"
    client.get("/jobs")
    assert (record()["specimenHint"], record()["itemId"]) == ("SPEC-0950", picked), "uncited: the pick stays"
    cite(repo, "SPEC-0950", ["P-ready"])
    client.get("/jobs")
    assert (record()["specimenHint"], record()["itemId"]) == ("SPEC-0950", ITEMS["ready"])
    cite(repo, "SPEC-0950", ["P-assigned"])
    client.get("/jobs")
    assert record()["itemId"] == ITEMS["assigned"], "a reassignment is adopted"
    cite(repo, "SPEC-0950", ["P-assigned", "P-none"])
    client.post(f"/jobs/{folder.name}", json={"specimen": "SPEC-0001", "itemId": ITEMS["none"]})
    assert (record()["specimenHint"], record()["itemId"]) == ("SPEC-0950", ITEMS["none"]), \
        "the SPEC is the catalogue's; an ambiguous citation keeps the pick"
    received = record()["receivedAt"]
    cite(repo, "SPEC-0950", ["P-ready"])  # #1470: the catalogue corrects the printing ...
    original, saves = inbox.Catalogue.filed_item, []

    def racing(catalogue, specimen):  # ... while the owner's note is saved between reading and adopting
        if specimen == "SPEC-0950" and not saves:  # one save, of this job
            saves.append(rewrite(folder / "job.json", lambda job: job.update(note="newer")))
        return original(catalogue, specimen)

    with patch.object(inbox.Catalogue, "filed_item", racing):
        client.get("/jobs")
    assert (record()["note"], record()["itemId"], record()["receivedAt"]) == ("newer", ITEMS["ready"], received), \
        "adopting a filing changes its two fields on the job as it is now, and keeps the newer note"


def concurrent_edit_checks(root, repo):
    """Two views of one job (#1470): each save applies only what its view changed; an edit of a field someone
    else changed meanwhile is refused, never overwritten. Parallel writers lose no update and leave no
    temporary file or partial JSON."""
    client = create_app(root, repo, published).test_client()
    job = post(client, jpeg((5, 6, 7))).json["id"]
    record = lambda: read_job(root / job)
    save = lambda base, **form: client.post(f"/jobs/{job}", json=dict({"specimen": "", "note": "", "itemId": ""},
                                                                      **form, base=base))
    opened = {"specimenHint": None, "note": "", "itemId": None}
    assert save(opened, note="first view").status_code == 200
    assert save(opened, itemId=ITEMS["none"]).status_code == 200, "the second view changed only the printing"
    assert (record()["note"], record()["itemId"]) == ("first view", ITEMS["none"]), "both edits are kept"
    refused = save(opened, note="third view")
    assert refused.status_code == 409 and record()["note"] == "first view", "a stale note never wins"
    rewrite(root / job / "job.json", lambda data: data.update(corners=CARD, cornersApprovedAt="2026-12-14T10:00:00+00:00"))
    shown = {"specimenHint": None, "note": "first view", "itemId": ITEMS["none"]}
    assert save(dict(shown, note=""), itemId=ITEMS["assigned"]).status_code == 200
    assert record()["itemId"] == ITEMS["assigned"] and "corners" not in record(), \
        "the other order: a printing changed from a view with an older note drops the old printing's corners"
    assert record()["note"] == "first view"

    def bump(_):
        lister = create_app(root, repo, published).test_client()  # one client per thread
        for _ in range(25):
            inbox.update_job(root / job, lambda data: data.update(count=data.get("count", 0) + 1))
            lister.get("/jobs")
    threads = [threading.Thread(target=bump, args=(n,)) for n in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert record()["count"] == 100, "no lost update"
    assert not list((root / job).glob("*.tmp")), "no temporary file is left or shared"


FAKE_EXPORTER = """import hashlib, json, pathlib, sys, time
spec, here = sys.argv[1], pathlib.Path(__file__)
if "--fingerprint" in sys.argv:  # what the draft is made of: this code and the SPEC's own input file
    own = here.with_name(f"inputs-{spec}.txt")
    print(hashlib.sha256(here.read_bytes() + (own.read_bytes() if own.exists() else b"")).hexdigest())
    sys.exit(0)
out = pathlib.Path(sys.argv[sys.argv.index("--out") + 1])
with here.with_suffix(".log").open("a") as log:
    log.write(spec + "\\n")
if spec == "SPEC-0905":
    sys.exit("Entwurf zurückgestellt: kein Foto im Archiv")
time.sleep(0.5)  # long enough for a second request to arrive meanwhile
out.mkdir(parents=True)
(out / "post.jpg").write_bytes(here.with_suffix(".jpg").read_bytes())
(out / "caption-draft.txt").write_text(f"Caption {spec}\\n", encoding="utf-8")
(out / "alt-text.txt").write_text(f"Alt {spec}\\n", encoding="utf-8")
(out / "manifest.json").write_text(json.dumps({"requiredBeforePosting": ["Owner review"]}), encoding="utf-8")
"""


def fake_exporter(temp):
    """Stands in for the checkout's instagram_package.py: one draft per SPEC, SPEC-0905 refused."""
    script = Path(temp) / "exporter.py"
    script.write_text(FAKE_EXPORTER, encoding="utf-8", newline="\n")
    script.with_suffix(".jpg").write_bytes(jpeg((20, 20, 20), size=(40, 50)))
    return [sys.executable, str(script)], script.with_suffix(".log")


def pull_change(repo, temp, spec=None):
    """A pulled catalogue change; with `spec`, one that changes that SPEC's own inputs (#678)."""
    if spec:
        path = Path(temp) / f"inputs-{spec}.txt"
        path.write_text((path.read_text() if path.exists() else "") + "changed\n", encoding="utf-8", newline="\n")
    social = repo / "data/social.json"
    later = social.stat().st_mtime_ns + 10**9
    os.utime(social, ns=(later, later))


def posts_checks(root, repo, temp):
    """Drafts of every shared printing, built when opened and once per input (#678); nothing is posted."""
    refused = create_app(root, repo, published).test_client().get("/posts")
    assert refused.status_code == 404 and "--photos" in refused.json["error"]
    command, log = fake_exporter(temp)
    builds = lambda spec="SPEC-0904": log.read_text().split().count(spec) if log.exists() else 0
    client = create_app(root, repo, published, photos=Path(temp), command=command).test_client()
    posts = {post["draftSpecimen"]: post for post in client.get("/posts").json["posts"]}
    assert set(posts) == {"SPEC-0904", "SPEC-0905"}, "only printings with a short link"
    assert posts["SPEC-0904"]["opened"] is False and "caption" not in posts["SPEC-0904"]
    assert builds() == builds("SPEC-0905") == 0, "a cold list starts no exporter"
    ready = client.get("/posts/SPEC-0904").json
    assert (ready["stage"], ready["caption"], ready["alt"], ready["open"]) == (
        "ready", "Caption SPEC-0904\n", "Alt SPEC-0904", ["Owner review"])
    assert builds() == 1, "opening a draft builds it"
    assert client.get("/posts/SPEC-0904").json["draft"] == ready["draft"] and builds() == 1, "and opening it again reuses it"
    listed = {post["draftSpecimen"]: post for post in client.get("/posts").json["posts"]}
    assert listed["SPEC-0904"]["caption"] == "Caption SPEC-0904\n", "the list shows a draft built already"
    assert "kein Foto" in client.get("/posts/SPEC-0905").json["error"], "a failed draft shows its reason"
    image = client.get(ready["image"])
    assert image.status_code == 200 and image.mimetype == "image/jpeg" and builds() == 1
    assert client.get("/posts/SPEC-0905/image").status_code == 404
    assert client.get("/posts/SPEC-0001/image").status_code == 404, "only shared printings"
    assert client.get("/posts/SPEC-0001").status_code == 404
    change = lambda spec=None: pull_change(repo, temp, spec)
    change("SPEC-0905")  # another printing's data
    assert client.get("/posts/SPEC-0904").json["draft"] == ready["draft"] and builds() == 1, \
        "a change to another printing builds nothing for this one"
    change("SPEC-0904")
    moved = client.get("/posts/SPEC-0904").json["draft"]
    assert moved != ready["draft"] and builds() == 2, "a change to its own inputs rebuilds it"
    assert len(list((root / ".drafts").glob("SPEC-0904-*"))) == 1, "the older draft goes"
    script = Path(command[-1])
    script.write_text(script.read_text(encoding="utf-8") + "# a pulled change to the cover\n", encoding="utf-8",
                      newline="\n")
    change()
    assert client.get("/posts/SPEC-0904").json["draft"] != moved and builds() == 3, "a changed exporter rebuilds it"
    change("SPEC-0904")
    app = client.application
    replies = []
    requests = [threading.Thread(target=lambda: replies.append(app.test_client().get(ready["image"]).status_code))
                for _ in range(2)]
    for request in requests:
        request.start()
    for request in requests:
        request.join()
    assert replies == [200, 200], "two requests for an unbuilt draft both get it"
    assert builds() == 4, "and it is built once"
    assert all(job["id"] != ".drafts" for job in client.get("/jobs").json["jobs"])
    return command


class FakeUploader:
    """Stands in for the owner's uploader: records every call and deduplicates on clientRef like it."""
    ACCOUNTS = [{"id": "ig:snoredex", "platform": "instagram", "displayName": "SnoreDex", "externalId": "secret"},
                {"id": "fb_page:1", "platform": "facebook_page", "displayName": "SnoreDex"},
                {"id": "threads:snoredex", "platform": "threads", "displayName": "SnoreDex"},
                {"id": "ig:other", "platform": "instagram", "displayName": "other.page"}]
    SNOREDEX = ["ig:snoredex", "fb_page:1", "threads:snoredex"]  # what the inbox may post to

    def __init__(self, failing_account_lists=0):
        self.media_calls, self.uploads, self.jobs, self.down, self.crash = [], [], {}, False, False
        self.failing_account_lists, self.held = failing_account_lists, None

    def accounts(self):
        if self.held:  # a slow uploader: the next account list waits until the test lets it go
            held, self.held = self.held, None
            held.wait(30)
        if self.failing_account_lists:
            self.failing_account_lists -= 1
            raise posting.UploaderError("Uploader nicht erreichbar")
        return self.ACCOUNTS

    def media(self, jpeg):
        if self.down:
            raise posting.UploaderError("Uploader nicht erreichbar")
        self.media_calls.append(jpeg)
        return f"https://uploader.test/media/{len(self.media_calls)}.jpg"

    def upload(self, body):
        if self.crash:  # the inbox stops while the request is on its way
            raise SystemExit("stopped")
        same = [job for job in self.jobs.values() if job["clientRef"] == body["clientRef"] and job["status"] != "failed"]
        if same:
            return same[0]
        self.uploads.append(body)
        job = {"id": f"job-{len(self.uploads)}", "status": "queued", "clientRef": body["clientRef"]}
        self.jobs[job["id"]] = job
        return job

    def job(self, job_id):
        return self.jobs[job_id]


def posting_checks(root, repo, temp, command):
    """Only the owner's order posts: now or at a time, once per account, a failure sent again on request."""
    uploader = FakeUploader()
    client = create_app(root, repo, published, photos=Path(temp), command=command, uploader=uploader,
                        schedule=False).test_client()
    assert client.get("/accounts").json["accounts"][0] == {"id": "ig:snoredex", "platform": "instagram",
                                                           "displayName": "SnoreDex"}, "no account internals"
    assert [account["id"] for account in client.get("/accounts").json["accounts"]] == FakeUploader.SNOREDEX, \
        "only SnoreDex on Instagram, Facebook and Threads, never the uploader's other accounts"
    listing = client.get("/posts").json
    mine = lambda: next(row for row in client.get("/posts").json["posts"] if row["draftSpecimen"] == "SPEC-0904")
    assert listing["canPost"] and mine()["opened"] is False, "a new inbox has built nothing yet"
    ready = client.get("/posts/SPEC-0904").json  # opened: built, or reused from the data folder
    assert ready["order"] is None and len(ready["slides"]) == 1
    accounts = FakeUploader.SNOREDEX
    order = lambda **body: client.post("/posts/SPEC-0904/order", json=dict(draft=ready["draft"], accounts=accounts) | body)
    assert order(draft="SPEC-0904-stale").status_code == 409, "only the draft the owner saw"
    pull_change(repo, temp, "SPEC-0904")  # #678: its own inputs change after the owner looked
    refused = order()
    assert refused.status_code == 409 and "geändert" in refused.json["error"], "a stale draft is never approved unseen"
    ready = client.get("/posts/SPEC-0904").json  # the owner opens the new version
    assert order(accounts=[]).status_code == 400 and order(accounts=["ig:unknown"]).status_code == 400
    assert order(accounts=["ig:other"]).status_code == 400, "the uploader knows it, but it is not SnoreDex"
    assert order(at="2026-12-01T18:00").status_code == 400, "a time needs its zone"
    assert client.post("/posts/SPEC-0001/order", json={}).status_code == 404, "only shared printings"

    later = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    assert order(at=later).status_code == 201
    posting.tick(root, uploader)
    assert not uploader.uploads, "a scheduled post waits for its time"
    assert mine()["order"]["dueAt"], "the page shows the plan"
    posting.tick(root, uploader, datetime.now(timezone.utc) + timedelta(hours=3))
    assert len(uploader.uploads) == 3, "it goes out at its time, also after a restart: the order is on disk"
    shutil.rmtree(root / ".posts" / "SPEC-0904")

    assert order(at=later).status_code == 201
    soon = datetime.now(timezone.utc) + timedelta(hours=3)
    posting.tick(root, uploader, assignments=lambda: {"SPEC-0904": ITEMS["ready"]})
    assert (root / ".posts" / "SPEC-0904").is_dir(), "an order whose photo keeps its printing stays"
    posting.tick(root, uploader, soon, assignments=lambda: {"SPEC-0904": "item-elsewhere"})
    assert not (root / ".posts" / "SPEC-0904").exists() and len(uploader.uploads) == 3, \
        "a photo moved to another printing withdraws its untried order instead of posting the old caption"
    assert order(at=later).status_code == 201
    posting.tick(root, uploader, soon, assignments=lambda: {})
    assert not (root / ".posts" / "SPEC-0904").exists(), "and so does a photo no longer shared at all"

    assert order(at=later).status_code == 201 and client.delete("/posts/SPEC-0904/order").status_code == 200
    assert order(at=later).status_code == 201
    uploader.crash = True
    try:
        posting.tick(root, uploader, datetime.now(timezone.utc) + timedelta(hours=3))
    except SystemExit:
        pass
    uploader.crash = False
    assert client.delete("/posts/SPEC-0904/order").status_code == 409, "a send cut off on its way may have arrived"
    shutil.rmtree(root / ".posts" / "SPEC-0904")

    assert order().status_code == 201 and order().status_code == 409, "one order per draft"
    frozen = root / ".posts" / "SPEC-0904" / "post.jpg"
    frozen.write_bytes(b"frozen")  # stands for the approved image, against a later draft
    pull_change(repo, temp)
    shown = mine()
    assert (shown["draft"], shown["open"]) == (ready["draft"], []), "an ordered post shows what it froze"
    assert client.get(shown["image"]).data == b"frozen", "and its image is the frozen one"
    uploader.uploads.clear()
    uploader.down = True
    posting.tick(root, uploader)
    targets = mine()["order"]["targets"]
    assert targets["ig:snoredex"]["status"] == "pending" and "erreichbar" in targets["ig:snoredex"]["problem"]
    assert client.delete("/posts/SPEC-0904/order").status_code == 409, "a tried send may have arrived: no take-back"
    uploader.down = False
    posting.tick(root, uploader)
    assert len(uploader.media_calls) == 3 and len(uploader.uploads) == 3, "one image upload per round"
    first = uploader.uploads[0]
    assert (first["imageUrl"], first["altText"], first["caption"]) == (
        "https://uploader.test/media/3.jpg", "Alt SPEC-0904", "Caption SPEC-0904"), first
    assert client.delete("/posts/SPEC-0904/order").status_code == 409, "a sent post cannot be taken back"

    record = root / ".posts" / "SPEC-0904" / "order.json"
    rewrite(record, lambda crashed: crashed["targets"].update(  # sent, but not recorded
        {"ig:snoredex": {"attempt": 1, "status": "pending"}}))
    posting.tick(root, uploader)
    assert len(uploader.uploads) == 3, "a resend after a crash finds the same job: no double post"
    uploader.jobs["job-1"].update(status="published", permalink="https://www.instagram.com/p/new/")
    uploader.jobs["job-2"].update(status="failed", error="Seite gesperrt")
    posting.tick(root, uploader)
    partial = mine()
    assert partial["stage"] == client.get("/posts/SPEC-0904").json["stage"] == "partial"
    view = partial["order"]["targets"]
    assert view["ig:snoredex"]["permalink"] == "https://www.instagram.com/p/new/"
    assert view["ig:snoredex"]["publishedAt"] and view["fb_page:1"]["publishedAt"] is None
    assert view["fb_page:1"]["error"] == "Seite gesperrt" and "media" not in json.dumps(view)
    assert client.post("/posts/SPEC-0904/retry", json={"account": "ig:snoredex"}).status_code == 409
    assert client.post("/posts/SPEC-0904/retry", json={"account": "fb_page:1"}).status_code == 200
    posting.tick(root, uploader)
    assert uploader.uploads[-1]["clientRef"].endswith("fb_page:1:2"), "a resend is a new attempt"
    assert all(job["id"] != ".posts" for job in client.get("/jobs").json["jobs"])
    assert posting.published_links(root) == {ITEMS["ready"]: {"instagramPosts": ["https://www.instagram.com/p/new/"]}}
    assert import_links(root, repo) == 1 and import_links(root, repo) == 0
    overview = lambda: next(row for row in client.get("/overview").json["rows"] if row["itemId"] == ITEMS["ready"])
    assert mine()["stage"] == overview()["stage"] == "partial", "the first imported link does not complete the order"
    uploader.jobs["job-3"].update(status="published", permalink="https://www.threads.com/@snoredex/post/new")
    uploader.jobs["job-4"].update(status="published", permalink="https://www.facebook.com/1/posts/2")
    posting.tick(root, uploader)
    assert len(uploader.uploads) == 4, "only the failed target is sent again"
    assert mine()["stage"] == overview()["stage"] == "posted"
    assert import_links(root, repo) == 2 and import_links(root, repo) == 0
    kept = record.read_text(encoding="utf-8")
    record.write_text("{not json", encoding="utf-8", newline="\n")  # #676: a broken order stays at its own post
    listing = client.get("/posts")
    assert listing.status_code == 200 and "error" in mine() and mine()["order"] is None, listing.json
    record.write_text(kept, encoding="utf-8", newline="\n")
    return uploader


def swap_page(app, root, job):
    """The page tells the owner where the post went, and links the photo and its post both ways."""
    server = create_server(app, host="127.0.0.1", port=0)
    threading.Thread(target=server.run, daemon=True).start()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 375, "height": 812})
            page.goto(f"http://127.0.0.1:{server.effective_port}/#post-SPEC-0904")
            shown = page.locator("#posts li.post", has_text="SPEC-0904")
            shown.locator(".sent", has_text="mit dem neuen Foto").wait_for()
            assert shown.locator(".badge").text_content() == "eingeplant" and shown.locator(".cancel").is_visible()
            assert shown.locator(".send").is_hidden() and shown.locator(".open-draft").is_hidden()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "no sideways scroll"
            shown.get_by_text("Zum neuen Foto").click()
            photo = page.locator(f'li.job[data-job="{job}"]')
            photo.locator(".duplicate-status", has_text="geht mit dem neuen Foto raus").wait_for()
            order = root / ".posts/SPEC-0904/order.json"  # as another view sees it: being sent
            order.parent.mkdir()
            order.write_text(json.dumps({"dueAt": "2026-01-01T00:00:00+00:00", "itemId": ITEMS["ready"], "draft": "d",
                                         "caption": "c", "images": [{"file": "post.jpg", "alt": "a"}], "createdAt": None,
                                         "targets": {"ig:snoredex": {"status": "processing"}}}), encoding="utf-8", newline="\n")
            assert app.test_client().get("/jobs").json["jobs"][0]["oldPost"]["state"] == "sending"
            shutil.rmtree(order.parent)
            browser.close()
    finally:
        server.close()


def swap_checks(temp):
    """"Neues nehmen" takes a planned post along (owner, 2026-12-30): the old photo's order is held, the new
    photo's is placed for the same time and accounts once the catalogue shows it, and a passed time sends nothing."""
    temp = Path(temp) / "swap"
    temp.mkdir()
    root, repo = temp / "inbox", catalogue_repo(temp / "repo", "sha256:none")
    command, _log = fake_exporter(temp)
    uploader = FakeUploader()
    client = create_app(root, repo, published, photos=temp, command=command, uploader=uploader,
                        schedule=False).test_client()
    settle = client.application.extensions["swap_round"]
    social = repo / "data/social.json"
    share = lambda spec: (rewrite(social, lambda data: data["shares"][0].update(specimenId=spec)), pull_change(repo, temp))
    mine = lambda: next(row for row in client.get("/posts").json["posts"] if row["itemId"] == ITEMS["ready"])
    due = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(timespec="seconds")
    accounts = FakeUploader.SNOREDEX[:2]

    def plan(spec, at=due):
        draft = client.get(f"/posts/{spec}").json["draft"]
        return client.post(f"/posts/{spec}/order", json={"draft": draft, "accounts": accounts, "at": at})

    def photo(colour):
        job = post(client, jpeg(colour)).json["id"]
        client.post(f"/jobs/{job}", json={"itemId": ITEMS["ready"]})
        return job

    decide = lambda job, decision: client.post(f"/jobs/{job}/owner-photo", json={
        "decision": decision, "itemId": ITEMS["ready"], "specimen": "SPEC-0904"})
    job = photo((90, 10, 10))
    assert plan("SPEC-0904").status_code == 201 and decide(job, "replace").status_code == 200
    posting.tick(root, uploader, datetime.now(timezone.utc) + timedelta(hours=3))
    assert not uploader.uploads, "the old photo never goes out"
    shown = mine()
    assert shown["order"]["dueAt"] == due and shown["swap"]["job"] == shown["replacedBy"] == job, shown
    assert shown["opened"] is False, "the old draft is not shown as what goes out"
    settle()
    assert mine()["order"] and not (root / ".posts/SPEC-0904").exists(), "it waits while the photo is not filed"

    swap_page(client.application, root, job)

    # deleted: the plan is back; restored, the choice holds but asks for the swap again
    client.delete(f"/jobs/{job}")
    settle()
    assert (root / ".posts/SPEC-0904/order.json").is_file() and mine()["swap"] is None, "taken back with its photo"
    client.post(f"/trash/{job}/restore")
    assert decide(job, "replace").status_code == 200 and mine()["swap"]

    # filed: the new photo's draft goes out at the same time to the same accounts
    mark_filed(repo, root / job, "SPEC-0970")
    share("SPEC-0970")
    uploader.failing_account_lists = 1
    waits = {}
    settle(waits)
    assert "erreichbar" in mine()["swap"]["problem"] and "SPEC-0904" in waits, "a failure is shown and retried later"
    settle(waits)
    assert mine()["swap"], "not every round"
    settle()
    order = posting.read_order(root, "SPEC-0970")
    assert (order["dueAt"], list(order["targets"]), order["caption"]) == (due, accounts, "Caption SPEC-0970"), order
    assert mine()["swap"] is None and not list((root / ".posts").glob(".swap-*"))
    settle()
    posting.tick(root, uploader, datetime.now(timezone.utc) + timedelta(hours=3),
                 lambda: {"SPEC-0970": ITEMS["ready"]})
    assert [body["accountId"] for body in uploader.uploads] == accounts, "sent once per account"
    assert {body["caption"] for body in uploader.uploads} == {"Caption SPEC-0970"}
    shutil.rmtree(root / ".posts/SPEC-0970")

    # its time passes before the photo is filed: nothing is sent, the post waits for the owner
    share("SPEC-0904")
    late = photo((10, 90, 10))
    assert plan("SPEC-0904").status_code == 201 and decide(late, "replace").status_code == 200
    rewrite(root / ".posts/.swap-SPEC-0904/order.json", lambda order: order.update(dueAt="2026-01-01T00:00:00+00:00"))
    settle()
    missed = mine()
    assert missed["order"] is None and missed["swap"] and missed["replacedBy"] == late
    assert "neues Foto" in plan("SPEC-0904").json["error"], "the old photo is not planned again meanwhile"
    mark_filed(repo, root / late, "SPEC-0971")
    share("SPEC-0971")
    settle()
    uploads = len(uploader.uploads)
    posting.tick(root, uploader)
    assert mine()["order"] is None and mine()["swap"] and len(uploader.uploads) == uploads, "a passed time sends nothing"
    assert plan("SPEC-0971").status_code == 201 and mine()["swap"] is None, "planned anew by the owner"
    client.delete("/posts/SPEC-0971/order")

    # taken back in the Posts tab while it waits
    share("SPEC-0904")
    third = photo((10, 10, 90))
    assert plan("SPEC-0904").status_code == 201 and decide(third, "replace").status_code == 200
    assert client.delete("/posts/SPEC-0904/order").status_code == 200 and mine()["order"] is None
    assert client.delete("/posts/SPEC-0904/order").status_code == 404
    decide(third, "keep")
    assert plan("SPEC-0904").status_code == 201, "with the old photo kept, its post is planned as before"


def runs_checks(temp):
    """#685: the Läufe tab shows every run in its group with its links, retries a failed one exactly once,
    names the last nightly round, and says so when no runner is set up; no sideways scroll on a phone."""
    root, repo = Path(temp) / "runs-inbox", catalogue_repo(Path(temp) / "runs-repo", "sha256:none")
    client = create_app(root, repo, published).test_client()
    ids = [post(client, jpeg(colour)).json["id"]
           for colour in ((11, 0, 0), (0, 11, 0), (0, 0, 11), (11, 11, 0), (0, 11, 11), (11, 0, 11), (5, 5, 5))]
    at = "2026-11-26T03:00:05+00:00"
    states = [{"status": "queued", "done": [], "origin": "night", "queuedAt": at},
              {"status": "running", "step": "merge", "done": ["intake"], "specimen": "SPEC-0101", "pr": 101,
               "origin": "button", "startedAt": at},
              {"status": "failed", "step": "publish", "done": ["intake", "merge"], "specimen": "SPEC-0102", "pr": 102,
               "error": "pages.yml endete mit failure", "startedAt": at, "publishRun": 9000,
               "finishedAt": at, "approval": {"itemId": "x"}, "runs": {"pages.yml": {"request": "inbox-secret"}}},
              {"status": "done", "done": list(runner.STEPS), "specimen": "SPEC-0103", "pr": 103, "aliasPr": 104,
               "alias": "sdabc", "startedAt": at, "finishedAt": at, "publishRun": 9001, "aliasRun": 9002},
              # failed before filing, and its job has no printing now: a retry is refused (409)
              {"status": "failed", "step": "intake", "done": [], "origin": "night", "finishedAt": at,
               "error": "https://example.invalid/a-very-long-unbreakable-token-" + "x" * 80},
              # a nightly batch stopped by one GitHub answer: one entry, one retry, its jobs folded in (#679)
              *({"status": "failed", "step": "alias", "done": done, "origin": "night", "batch": "b" * 32,
                 "finishedAt": at, "error": "GitHub GET /actions/runs/9: 404 Not Found"}
                for done in (["intake", "merge", "publish", "alias"], ["intake", "merge", "publish"]))]
    for job_id, state in zip(ids, states):
        runner.write_state(root / job_id, state)
    post(client, jpeg((3, 3, 3)))  # a job that never ran: the Läufe tab does not read it (#1477)
    reads = []
    with patch.object(inbox, "read_job", lambda folder: reads.append(folder.name) or read_job(folder)):
        assert len(client.get("/runs").json["runs"]) == len(states)
    assert set(reads) == set(ids), "only the jobs with a run are read"
    (root / runner.WORK).mkdir(exist_ok=True)
    (root / runner.WORK / runner.NIGHT).write_text(json.dumps({"at": at, "jobs": [ids[0]]}),
                                                                 encoding="utf-8", newline="\n")
    run = runner.Runner(root, None)  # queues for real; schedule=False never starts it, nothing leaves
    listed = create_app(root, repo, published, runner=run, schedule=False).test_client().get("/runs").json
    assert "inbox-secret" not in json.dumps(listed) and "approval" not in json.dumps(listed), "no internals"
    servers = [create_server(create_app(root, repo, published, runner=chosen, schedule=False), host="127.0.0.1",
                             port=0)
               for chosen in (run, None)]
    for server in servers:
        threading.Thread(target=server.run, daemon=True).start()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 375, "height": 812})
            page.goto(f"http://127.0.0.1:{servers[0].effective_port}/#laeufe")
            page.locator("#runs-done li").wait_for()
            group = lambda name: page.locator(f"#runs-{name} > li").evaluate_all(
                "items => items.map(i => i.dataset.job || 'batch:' + i.dataset.batch)")
            groups = {name: sorted(group(name)) for name in ("active", "failed", "done")}
            assert groups == {"active": sorted(ids[:2]), "failed": sorted([ids[2], ids[4], "batch:" + "b" * 32]),
                              "done": [ids[3]]}, groups
            batch = page.locator("#runs-failed > li.batch")
            own = lambda part: batch.locator(f":scope > .body > {part}").text_content()
            assert own(".label") == "Nachtlauf mit 2 Aufträgen · angehalten bei Kurzlink · 1 Kurzlink schon bestätigt", \
                own(".label")
            assert own(".error") == "GitHub GET /actions/runs/9: 404 Not Found"
            assert batch.locator(".retry:visible").count() == 1, "one retry for the whole batch"
            assert batch.locator("details li.run").count() == 2 and batch.locator("details .error:visible").count() == 0
            failed = page.locator(f'#runs-failed li[data-job="{ids[2]}"]')
            assert failed.get_by_role("link", name="Veröffentlichung").get_attribute("href") == (
                "https://github.com/m4s-ai/snoredex-data/actions/runs/9000")
            done = page.locator("#runs-done li .links a").evaluate_all("links => links.map(a => a.href)")
            assert done == ["https://github.com/m4s-ai/snoredex-data/pull/103",
                            "https://github.com/m4s-ai/snoredex-data/actions/runs/9001",
                            "https://github.com/m4s-ai/snoredex-data/actions/runs/9002",
                            "https://github.com/m4s-ai/snoredex-data/pull/104", "https://go.m4s.eu/sdabc"], done
            # a wide font, as the Linux runner's fallback, must not push the page sideways either
            page.evaluate("""() => { document.body.style.fontFamily = 'Verdana, "DejaVu Sans", sans-serif'; }""")
            assert page.evaluate("document.documentElement.scrollWidth") <= 375, "no sideways scroll on a phone"
            refused = page.locator(f'#runs-failed li[data-job="{ids[4]}"]')
            refused.locator(".retry").click()
            page.locator(f'#runs-failed li[data-job="{ids[4]}"] .error >> text=Nicht neu gestartet').wait_for()
            reason = refused.locator(".error").text_content()
            assert "Nicht neu gestartet: Dem Foto ist noch kein Druck zugeordnet." in reason, reason
            assert run.jobs.qsize() == 0, "a refused retry queues nothing"
            failed = page.locator(f'#runs-failed li[data-job="{ids[2]}"]')
            assert "pages.yml endete mit failure" in failed.locator(".error").text_content()
            assert failed.locator(".photo").get_attribute("href") == f"#job-{ids[2]}", "a jump to the photo"
            assert "Veröffentlichen" in failed.locator(".steps").text_content()
            assert "1 Auftrag" in page.locator("#runs-night").text_content()
            assert page.locator("#count-laeufe").text_content() == "5", "waiting, running and failed runs, a batch once"
            assert page.evaluate("document.documentElement.scrollWidth") <= 375, "no sideways scroll on a phone"
            failed.locator(".retry").click()
            failed.wait_for(state="detached")
            assert sorted(group("active")) == sorted(ids[:3]) and run.jobs.qsize() == 1, "queued exactly once"
            assert "Nicht neu gestartet" in refused.locator(".error").text_content(), "and survives a refresh"
            assert runner.read_state(root / ids[2])["status"] == "queued"
            # a nightly round while the page is open shows once the tab is opened again, without a reload
            (root / runner.WORK / runner.NIGHT).write_text(
                json.dumps({"at": at, "jobs": ids[:2]}), encoding="utf-8", newline="\n")
            page.click("#tab-posts")
            page.click("#tab-laeufe")
            page.locator("#runs-night >> text=2 Aufträge").wait_for(timeout=5000)  # well before the 15 s poll
            page.goto(f"http://127.0.0.1:{servers[1].effective_port}/#laeufe")
            page.locator("#runs-done li").wait_for()
            assert "nicht eingerichtet" in page.locator("#runs-status").text_content(), "without a runner it says so"
            assert page.locator("#runs-active .retry:visible, #runs-failed .retry:visible").count() == 0
            browser.close()
    finally:
        for server in servers:
            server.close()


def batch_retry_endpoint(temp):
    root = Path(temp) / "batch-retry"
    upload = create_app(root).test_client()
    jobs = [post(upload, jpeg(colour)).json["id"] for colour in ((70, 0, 0), (0, 70, 0))]
    run = runner.Runner(root, None)
    batch = night_batch.create(run, jobs)
    for job in jobs:
        runner.write_state(root / job, {"status": "failed", "step": "merge", "done": ["intake"],
                                        "batch": batch, "specimen": "SPEC-0001"})
    client = create_app(root, runner=run, schedule=False).test_client()
    run.waiting.add(jobs[1])
    assert client.post(f"/jobs/{jobs[0]}/intake").status_code == 409
    run.waiting.clear()
    assert client.post(f"/jobs/{jobs[0]}/intake").status_code == 202
    assert run.jobs.get_nowait() == "night:" + batch and run.jobs.empty()
    assert client.post(f"/jobs/{jobs[1]}/intake").status_code == 409
    assert all(runner.read_state(root / job)["done"] == ["intake"] for job in jobs)


def queue_checks(temp):
    """#676: a finished target costs no call and no write; a broken order blocks no other one."""
    root = Path(temp) / "queue"
    uploader, calls, writes = FakeUploader(), [], []
    for name in ("media", "upload", "job"):
        setattr(uploader, name, lambda *args, call=getattr(uploader, name), name=name: calls.append(name) or call(*args))
    written = posting.write_json
    posting.write_json = lambda path, data: writes.append(path.parent.name) or written(path, data)

    def place(specimen, **targets):
        folder = root / posting.POSTS / specimen
        folder.mkdir(parents=True)
        (folder / "post.jpg").write_bytes(jpeg())
        order = {"specimen": specimen, "itemId": "item-x", "id": "abc", "createdAt": "2026-11-26T09:00:00+00:00",
                 "dueAt": "2026-11-26T09:00:00+00:00", "caption": "Caption", "images": [{"file": "post.jpg", "alt": "Alt"}],
                 "targets": targets}
        written(folder / "order.json", order)

    def target(specimen, account):
        return posting.read_order(root, specimen)["targets"][account]

    try:
        done = {"attempt": 1, "status": "published", "tried": True, "jobId": "job-0", "permalink": "https://x.test/p"}
        place("SPEC-0001", **{account: dict(done) for account in FakeUploader.SNOREDEX})
        posting.tick(root, uploader)
        posting.tick(root, uploader)
        assert (calls, writes) == ([], []), ("three published targets, two rounds: no call, no write", calls, writes)

        uploader.jobs["job-9"] = {"id": "job-9", "status": "processing", "clientRef": "x"}
        place("SPEC-0002", **{"ig:snoredex": dict(done), "fb_page:1": {"attempt": 1, "status": "processing",
                                                                        "tried": True, "jobId": "job-9"}})
        posting.tick(root, uploader)  # the running target is followed; its first answer adds its fields
        calls.clear(), writes.clear()
        posting.tick(root, uploader)
        assert (calls, writes) == (["job"], []), ("only the running target is followed; unchanged, not written",
                                                  calls, writes)
        uploader.jobs["job-9"].update(status="published", permalink="https://x.test/q")
        posting.tick(root, uploader)
        assert writes == ["SPEC-0002"] and target("SPEC-0002", "fb_page:1")["permalink"] == "https://x.test/q"
        assert target("SPEC-0002", "ig:snoredex") == done, "the published target stays as it was"

        broken = root / posting.POSTS / "SPEC-0000"
        broken.mkdir(parents=True)
        (broken / "order.json").write_text("{not json", encoding="utf-8", newline="\n")
        place("SPEC-0003", **{"ig:snoredex": {"attempt": 1, "status": "pending"}})
        calls.clear(), writes.clear()
        posting.tick(root, uploader)  # SPEC-0000 sorts first and cannot be read
        assert calls == ["media", "upload"] and target("SPEC-0003", "ig:snoredex")["status"] == "queued", calls
        assert writes == ["SPEC-0003", "SPEC-0003"], ("marked as tried before the send, then the job", writes)
    finally:
        posting.write_json = written


def permalink_checks(temp):
    """The data PR's input: each published permalink once, in its platform's field, nothing else."""
    repo, inbox = Path(temp) / "links-repo", Path(temp) / "links-inbox"
    (repo / "data").mkdir(parents=True)
    social = [{"itemId": ITEMS["ready"], "specimenId": "SPEC-0904", "instagramPosts": []}]
    (repo / "data/social.json").write_text(json.dumps({"shares": social}) + "\n", encoding="utf-8", newline="\n")
    (inbox / ".posts/SPEC-0904").mkdir(parents=True)
    targets = {"ig:snoredex": {"status": "published", "permalink": "https://www.instagram.com/p/abc/"},
               "fb_page:1": {"status": "published", "permalink": "https://www.facebook.com/1/posts/2"},
               "threads:snoredex": {"status": "failed", "permalink": None}}
    (inbox / ".posts/SPEC-0904/order.json").write_text(json.dumps({"itemId": ITEMS["ready"], "targets": targets}),
                                                          encoding="utf-8", newline="\n")
    assert import_links(inbox, repo) == 2 and import_links(inbox, repo) == 0, "each link once"
    row = json.loads((repo / "data/social.json").read_text(encoding="utf-8"))["shares"][0]
    assert row == dict(social[0], instagramPosts=["https://www.instagram.com/p/abc/"],
                       facebookPosts=["https://www.facebook.com/1/posts/2"]), row
    # A malformed order stays local; the other published orders still return through the PR.
    broken = inbox / ".posts/SPEC-0000/order.json"
    broken.parent.mkdir()
    broken.write_text("{", encoding="utf-8", newline="\n")
    assert import_links(inbox, repo) == 0
    path = repo / "data/social.json"
    before = path.read_bytes()
    bad = [
        {ITEMS["ready"]: {"instagramPosts": ["https://example.invalid/p/secret/"]}},
        {ITEMS["none"]: {"instagramPosts": ["https://www.instagram.com/p/other/"]}},
        {ITEMS["ready"]: {"caption": ["unexpected"]}},
    ]
    for links in bad:
        try:
            add_links(repo, links)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid permalink input must fail")
        assert path.read_bytes() == before, "failed validation must leave the original bytes"
    repeated = {ITEMS["ready"]: {"threadsPosts": ["https://www.threads.com/@snoredex/post/new"] * 2}}
    assert add_links(repo, repeated) == 1 and add_links(repo, repeated) == 0, "deduplicate within a batch too"


def corner_checks(root, repo):
    """Corners are suggested, approved only for an assigned printing, and dropped when it changes (#657)."""
    client = create_app(root, repo, published).test_client()
    job = post(client, card_photo()).json["id"]
    found = client.get(f"/jobs/{job}/corners").json
    assert found["size"] == [1700, 2300] and found["approved"] is None, "the upright photo's pixels"
    assert found["candidates"] and off_card(found["candidates"][0]) <= 0.02 * 1080, found["candidates"]
    agent_checks(client, job)
    item_agent_checks(client, root)
    approve = lambda corners: client.post(f"/jobs/{job}/corners", json={"corners": corners})
    assert approve(CARD).status_code == 400, "no printing, no corners"
    client.post(f"/jobs/{job}", json={"itemId": ITEMS["none"]})
    assert approve(CARD[::-1]).status_code == 400, "clockwise from top left"
    assert approve([[0, 0], [500, 0], [500, 700], [0, 700]]).status_code == 400, "too narrow for the gallery"
    assert approve([[0, 0], [1800, 0], [1800, 2000], [0, 2000]]).status_code == 400, "inside the photo"
    collapsed = [CARD[0], CARD[2], [CARD[2][0], CARD[2][1] + 1], CARD[3]]  # top right dragged onto bottom right
    assert approve(collapsed).status_code == 400, "a quad the gallery crop cannot use"
    approved = approve(CARD)
    assert approved.status_code == 200 and approved.json["corners"] == CARD and approved.json["cornersApprovedAt"]
    cover = client.get(f"/jobs/{job}/cover?c=" + ",".join(str(v) for p in CARD for v in p))
    with Image.open(BytesIO(cover.data)) as image:
        assert cover.status_code == 200 and image.size == (1080, 1350), "the post's title image"
    assert client.get(f"/jobs/{job}/cover?c=1,2,3").status_code == 400
    with patch("instagram_package.cover_tone", side_effect=OSError("render unreadable")):
        broken = client.get(f"/jobs/{job}/cover?c=" + ",".join(str(v) for p in CARD for v in p))
    assert broken.status_code == 200, "an unreadable render costs the preview its tone, never the preview"
    record = lambda: read_job(root / job)
    client.post(f"/jobs/{job}", json={"itemId": ITEMS["none"], "note": "same printing"})
    assert record()["corners"] == CARD, "a new note keeps the approval"
    client.post(f"/jobs/{job}", json={"itemId": ITEMS["assigned"]})
    assert "corners" not in record() and "cornersApprovedAt" not in record(), "another printing drops it"
    mark_filed(repo, root / job, "SPEC-0960")
    assert approve(CARD).status_code == 409, "a filed job's corners are the catalogue's"
    number_checks(client, root)
    owner_photo_checks(client, root)
    comparison_checks(client, root, repo)


def owner_photo_checks(client, root):
    """A photo of a printing that already shows the owner's own photo is flagged as a duplicate and waits
    for the owner's choice: replace that photo or file this one as evidence only."""
    job = post(client, jpeg((70, 80, 90))).json["id"]
    decide = lambda decision, item=ITEMS["filed"], specimen="SPEC-0902": client.post(
        f"/jobs/{job}/owner-photo", json={"decision": decision, "itemId": item, "specimen": specimen})
    listed = client.post(f"/jobs/{job}", json={"itemId": ITEMS["none"]}).json
    assert listed["ownerPhotoOf"] is None and decide("keep").status_code == 400, "no owner photo, nothing to decide"
    listed = client.post(f"/jobs/{job}", json={"itemId": ITEMS["filed"]}).json
    assert listed["ownerPhotoOf"] == {"specimen": "SPEC-0902", "preview": None, "recordedAt": None}, listed["ownerPhotoOf"]
    rewrite(root / job / "job.json", lambda record: record.update(corners=CARD))  # as approved
    summary = lambda: next(row for row in client.get("/jobs").json["jobs"] if row["id"] == job)
    assert "SPEC-0902" in inbox.intake_blocked(root / job, summary()), "flagged until the owner decides"
    assert decide("both").status_code == 400, "replace or keep"
    chosen = decide("replace").json
    assert chosen["ownerPhoto"]["decision"] == "replace" and chosen["ownerPhoto"]["specimen"] == "SPEC-0902"
    assert inbox.intake_blocked(root / job, summary()) is None, "decided: intake may file it"
    order = root / ".posts" / "SPEC-0902" / "order.json"
    order.parent.mkdir(parents=True)
    targets = lambda *states: order.write_text(json.dumps(
        {"itemId": ITEMS["filed"], "dueAt": "2099-01-01T19:00:00+00:00",
         "targets": {f"ig:{number}": state for number, state in enumerate(states)}}), encoding="utf-8", newline="\n")
    blocked = lambda: inbox.intake_blocked(root / job, summary()) or ""
    live, gone, open_, tried = ({"status": "published"}, {"status": "failed", "tried": True}, {"status": "pending"},
                                {"status": "pending", "tried": True})
    for states, reason in (((open_, open_), "mit dem alten Foto geplant"), ((gone, gone), "gescheitert"),
                           ((tried, open_), "wird gerade gesendet"), ((live, {"status": "processing"}), "wird gerade gesendet"),
                           ((live, gone), "erst teilweise veröffentlicht")):
        targets(*states)
        assert reason in blocked(), (states, blocked())
        assert "Storniere" not in blocked()
    order.write_text("{not json", encoding="utf-8", newline="\n")
    assert "nicht lesbar" in blocked() and summary()["oldPost"]["state"] == "unreadable"
    targets(live, live)
    assert not blocked() and summary()["oldPost"]["state"] == "posted", "a published post stops nothing (SPEC-1266)"
    decide("replace")
    assert order.is_file(), "a published post stays as it is"
    targets(tried)
    decide("replace")
    assert order.is_file(), "a post being sent is never taken off the queue"
    decide("keep")
    assert not blocked(), "as evidence the post is no matter"
    targets(open_)
    decide("replace")
    held = root / ".posts" / ".swap-SPEC-0902"
    assert not order.exists() and held.is_dir() and not blocked(), "a planned one waits for the new photo"
    assert summary()["oldPost"] == {"specimen": "SPEC-0902", "state": "held", "dueAt": "2099-01-01T19:00:00+00:00"}
    decide("replace")
    assert held.is_dir(), "choosing it again changes nothing"
    decide("keep")
    assert order.is_file() and not held.exists() and not (order.parent / "swap.json").exists(), "taken back: as planned"
    shutil.rmtree(order.parent)
    client.post(f"/jobs/{job}", json={"itemId": ITEMS["online"]})
    assert "ownerPhoto" not in read_job(root / job), "a choice holds for the printing it was made for"
    shown = client.get("/jobs").json["jobs"]
    online = next(row for row in shown if row["id"] == job)["ownerPhotoOf"]["specimen"]
    # #1470: a view still showing SPEC-0902 of the old printing decides nothing for the new one
    stale = decide("replace")
    assert stale.status_code == 409 and "ownerPhoto" not in read_job(root / job), "a stale view's choice is refused"
    assert decide("replace", item=ITEMS["online"], specimen="SPEC-0902").status_code == 409, "the photo it showed counts"
    assert client.post(f"/jobs/{job}/owner-photo", json={"decision": "keep"}).status_code == 409, "a choice names what it saw"
    chosen = decide("keep", item=ITEMS["online"], specimen=online).json
    assert chosen["ownerPhoto"]["specimen"] == online, "the current view decides"


def gallery_picture(repo, stage, colour):
    """The printing's present photo as the gallery keeps it: a small and a large picture in the checkout."""
    images = []
    for width in (240, 1200):
        path = f"images/gallery/{stage}-{width}.webp"
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (width, round(width * 1.4)), colour).save(repo / path, "WEBP")
        images.append({"width": width, "path": path})
    rewrite(repo / "data/images.json", lambda data: data["galleryImages"].append(
        {"itemId": ITEMS[stage], "mediaKind": "photo", "images": images}))


def comparison_checks(client, root, repo):
    """The two pictures the comparison shows: the printing's present photo from the checkout, only the one
    that view names, and the new photo's card face from its approved corners."""
    job = post(client, card_photo(number="8/64")).json["id"]
    client.post(f"/jobs/{job}", json={"itemId": ITEMS["online"]})
    old = lambda specimen: client.get(f"/jobs/{job}/owner-photo?specimen={specimen}")
    assert old("SPEC-0903").status_code == 404, "no gallery picture in the checkout"
    gallery_picture(repo, "online", (30, 60, 200))
    with Image.open(BytesIO(old("SPEC-0903").data)) as image:
        assert image.size == (1200, 1680), "the largest picture, not the thumbnail"
    assert old("SPEC-0902").status_code == 409, "another photo than the view names is refused"
    face = lambda: client.get(f"/jobs/{job}/face")
    assert face().status_code == 404, "no approved corners, no face"
    client.post(f"/jobs/{job}/corners", json={"corners": CARD})
    for _ in range(2):  # made, then kept beside the job
        with Image.open(BytesIO(face().data)) as image:
            red, green, blue = image.convert("RGB").getpixel((40, 40))
            assert image.width >= 1000 and min(red, green) > blue + 60, "the card fills the picture, no backdrop"
    kept = list((root / job).glob("face-*"))
    client.post(f"/jobs/{job}/corners", json={"corners": [[x + 30, y + 30] for x, y in CARD]})
    face()
    assert len(kept) == 1 and len(list((root / job).glob("face-*.webp"))) == 2, "another frame, another face"


def agent_checks(client, job):
    """An agent's frame, off by about 2 % as measured on owner photos, snaps to the card's edges and is
    offered first, never approved (#710)."""
    suggest = lambda corners, by="Claude": client.post(f"/jobs/{job}/corners/agent", json={"corners": corners, "by": by})
    rough = [[(x + dx) / 1700, (y + dy) / 2300] for (x, y), (dx, dy) in zip(CARD, [(-20, 15), (18, -12), (15, 20), (-18, -15)])]
    assert suggest(rough, by=" ").status_code == 400, "the agent names itself"
    assert suggest(rough[:3]).status_code == 400 and suggest("frame").status_code == 400, "four pairs"
    assert suggest(rough[::-1]).status_code == 400, "the approval's frame rules"
    found = suggest(rough).json
    assert off_card(found["candidates"][0]) <= 0.01 * 1080, found["candidates"][0]
    assert found["agent"]["by"] == "Claude" and found["agent"]["corners"] == found["candidates"][0]
    assert len(found["candidates"]) == 2, "the inbox's own suggestion stays a choice"
    found = client.get(f"/jobs/{job}/corners").json
    assert found["agent"]["by"] == "Claude" and found["approved"] is None, "a suggestion, never an approval"
    listed = next(row for row in client.get("/jobs").json["jobs"] if row["id"] == job)
    assert listed["cornersBy"] == "Claude", "the photo list names the agent, for the photos tab's view"
    woven = post(client, card_photo(woven=True)).json["id"]
    low = [[x / 1700, (y - (60 if index > 1 else 0)) / 2300] for index, (x, y) in enumerate(CARD)]
    found = client.post(f"/jobs/{woven}/corners/agent", json={"corners": low, "by": "Claude"}).json
    assert off_card(found["candidates"][0]) <= 0.01 * 1080, \
        ("a bottom read 5.5 % high snaps past the fabric's texture", found["candidates"][0])
    bordered = post(client, card_photo(border=True)).json["id"]
    outline = [[(x + 0.5) / 1700, (y + 0.5) / 2300] for x, y in CARD]
    send = lambda **more: client.post(f"/jobs/{bordered}/corners/agent", json={"corners": outline, "by": "Claude", **more})
    found = send().json
    assert off_card(found["candidates"][0]) > 0.02 * 1080 and found["agent"]["exact"] is False, \
        ("a dark border on a dark backdrop: the snap takes its inner edge", found["candidates"][0])
    found = send(exact=True).json
    assert found["candidates"][0] == CARD and found["agent"]["exact"] is True, "a checked frame stays as sent"
    assert client.get(f"/jobs/{bordered}/corners").json["approved"] is None, "still a suggestion"
    assert send(exact=True, corners=outline[::-1]).status_code == 400, "the approval's frame rules hold for it too"
    with patch.object(agent_corners, "call", lambda *_: json.dumps({"agent": {"corners": CARD}})):
        try:
            agent_corners.submit("http://inbox", bordered, "Claude", [0] * 8, exact=True)
        except SystemExit as error:
            assert "update" in str(error)
        else:
            raise AssertionError("an inbox that ignores --exact is named, not taken for a success")
    frame = [[int(x * 1700), int(y * 2300)] for x, y in rough]
    with patch.object(card_corners, "refine", lambda image, quad: [[-5, 0], [1800, 0], [1800, 2000], [-5, 2000]]):
        assert suggest(rough).json["candidates"][0] == frame, "only a frame the owner can approve unchanged"
    with patch.dict(sys.modules, cv2=None):  # an inbox without OpenCV keeps the agent's frame, as it then suggests nothing
        assert card_corners.refine(Image.new("RGB", (1700, 2300)), [[x + 0.4, y] for x, y in CARD]) == CARD


def item_agent_checks(client, root):
    """An agent's candidate printings are offered for a photo without one, never assigned (#710)."""
    job = post(client, card_photo(number="7/64")).json["id"]
    suggest = lambda body: client.post(f"/jobs/{job}/item/agent", json=body)
    good = {"candidates": [ITEMS["none"], ITEMS["assigned"]], "by": "Claude", "reading": "JU 1/64, Snorlax, English"}
    for broken, why in ((dict(good, candidates=[]), "at least one"), (dict(good, candidates=[ITEMS["none"]] * 2), "distinct"),
                        (dict(good, candidates=[ITEMS["none"]] * 6), "at most five"),
                        (dict(good, candidates=["item-retired"]), "an active printing"),
                        (dict(good, candidates=[{"itemId": ITEMS["none"]}]), "itemIds, not objects"),
                        (dict(good, by=" "), "the agent names itself"), (dict(good, reading=""), "what it read"),
                        (dict(good, reading="x" * 241), "a short reading")):
        assert suggest(broken).status_code == 400, why
    listed = suggest(good).json
    assert listed["itemSuggestion"]["candidates"] == good["candidates"] and listed["itemSuggestion"]["by"] == "Claude"
    assert listed.get("itemId") is None and not listed["described"], "a suggestion, never an assignment"
    assert json.loads((root / job / "item-agent.json").read_text(encoding="utf-8"))["reading"] == good["reading"]
    client.post(f"/jobs/{job}", json={"itemId": ITEMS["assigned"]})  # the owner picks the second
    assert suggest(good).status_code == 409, "a photo with a printing needs no suggestion"
    rows = [{"label": "JU 1/64 · English · Holo", "language": "English"}, {"label": "JU 2/64 · Deutsch", "language": "German"}]
    assert agent_items.matches(rows, ["ju", "ENGLISH"]) == rows[:1] and agent_items.matches(rows, ["déutsch"]) == rows[1:]
    for forged in ("../../evil", "C:/evil", job.upper(), job + "\n"):  # an id names a file at the agent
        with patch.object(agent_corners, "call", lambda _base, _path, forged=forged: json.dumps({"jobs": [{"id": forged}]})):
            try:
                agent_corners.listed("http://inbox")
            except SystemExit:
                continue
        raise AssertionError(f"a forged job id must be refused: {forged!r}")


def number_checks(client, root):
    """The number read at approval guards the assignment; without Tesseract it is only marked (#658)."""
    job = post(client, card_photo("1/64")).json["id"]  # ITEMS["none"] is 1/64
    record = lambda: read_job(root / job)
    client.post(f"/jobs/{job}", json={"itemId": ITEMS["none"]})
    check = client.post(f"/jobs/{job}/corners", json={"corners": CARD}).json["numberCheck"]
    assert check["itemId"] == ITEMS["none"] and check["expected"] == "1/64"
    assert client.post(f"/jobs/{job}/number").status_code == 400, "nothing to confirm without a mismatch"
    if check["result"] == "unavailable":
        print("note: Tesseract not installed, the number readings were not exercised")
        return
    assert check["result"] == "match", check
    client.post(f"/jobs/{job}", json={"itemId": ITEMS["assigned"]})  # 2/64: the wrong printing
    assert "numberCheck" not in record(), "a check of another printing goes with it"
    check = client.post(f"/jobs/{job}/corners", json={"corners": CARD}).json["numberCheck"]
    assert (check["result"], check["expected"], check["read"]) == ("mismatch", "2/64", ["1/64"]), check
    confirmed = client.post(f"/jobs/{job}/number", json={"itemId": ITEMS["assigned"], "checkedAt": check["checkedAt"]})
    assert confirmed.status_code == 200 and confirmed.json["numberConfirmedAt"]
    client.post(f"/jobs/{job}/corners", json={"corners": CARD})
    assert "numberConfirmedAt" not in record(), "a new frame is read and confirmed again"


def stale_number_checks(root, repo):
    """#1470: a confirmation holds for the reading its view showed. A view of the old printing, or of an
    older reading of this one, confirms nothing. Needs no Tesseract: the readings are written as approval would."""
    client = create_app(root, repo, published).test_client()
    job = post(client, jpeg((15, 25, 35))).json["id"]
    record = lambda: read_job(root / job)
    reading = lambda item, at: rewrite(root / job / "job.json", lambda data: data.update(
        corners=CARD, numberCheck={"itemId": ITEMS[item], "expected": "x", "read": ["y"], "result": "mismatch",
                                   "checkedAt": at}))
    confirm = lambda body: client.post(f"/jobs/{job}/number", json=body)
    client.post(f"/jobs/{job}", json={"itemId": ITEMS["none"]})
    reading("none", "2026-12-15T10:00:00+00:00")
    seen_a = {"itemId": ITEMS["none"], "checkedAt": "2026-12-15T10:00:00+00:00"}
    client.post(f"/jobs/{job}", json={"itemId": ITEMS["assigned"]})  # another view picks another printing
    reading("assigned", "2026-12-15T10:05:00+00:00")
    assert confirm(seen_a).status_code == 409 and "numberConfirmedAt" not in record(), "the old printing's view"
    assert confirm({}).status_code == 409 and "numberConfirmedAt" not in record(), "a confirmation names its reading"
    seen_b = {"itemId": ITEMS["assigned"], "checkedAt": "2026-12-15T10:05:00+00:00"}
    reading("assigned", "2026-12-15T10:07:00+00:00")  # the frame approved again meanwhile
    assert confirm(seen_b).status_code == 409 and "numberConfirmedAt" not in record(), "an older reading's view"
    assert confirm(dict(seen_b, checkedAt="2026-12-15T10:07:00+00:00")).status_code == 200 and record()["numberConfirmedAt"]


def label_checks():
    """The picker maps a label back to its printing, so no two printings may share one."""
    languages = {"LOCALIZATION:WEST:de": "German", "LOCALIZATION:WEST:en": "English"}
    base = item("none")
    twins = {"item-a": dict(base, foilPattern="poke-ball"), "item-b": dict(base, foilPattern="master-ball"),
             "item-c": dict(base, cardSize="jumbo"),
             "item-d": dict(base, markings=[{"kind": "staff", "text": "Staff", "role": "distribution-promo"}]),
             "item-e": dict(base), "item-f": dict(base)}
    labels = unique_labels(twins, languages)
    assert len(set(labels.values())) == len(twins), labels
    assert "poke-ball" in labels["item-a"] and "jumbo" in labels["item-c"] and "Staff" in labels["item-d"]
    assert labels["item-e"].endswith("item-e") and labels["item-f"].endswith("item-f"), "true twins carry their id"
    prerelease = dict(base, localSetCode="CL", collectorNumber="33", collectorNumberDenominator="95",
                      edition=None, localCardName="Snorlax",
                      markings=[{"kind": "set-logo", "text": "Call of Legends", "role": "distribution-promo"}],
                      distribution={"kind": "prerelease", "name": "Call of Legends Prerelease"})
    variants = {"english": prerelease,
                "german": dict(prerelease, localizationId="LOCALIZATION:WEST:de", localCardName="Relaxo", finish="unknown"),
                "staff": dict(prerelease, distribution={"kind": "prerelease-staff", "name": None})}
    labels = unique_labels(variants, languages)
    assert "Call of Legends Prerelease" in labels["english"], "the printed set logo alone does not name Prerelease"
    assert "German" in labels["german"] and "Prerelease" in labels["german"], labels["german"]
    assert "prerelease-staff" in labels["staff"], "a missing distribution name retains its kind"
    assert len(set(labels.values())) == 3 and not labels["english"].endswith("english"), labels


def overview_checks(root, temp):
    """Every printing at the furthest stage it reached; jobs land on their printing."""
    label_checks()
    filed = post(create_app(root).test_client(), jpeg((30, 60, 90))).json["id"]
    copy = "sha256:" + sha256(derive(root / filed)[0]).hexdigest()
    repo = catalogue_repo(Path(temp) / "repo", copy)
    client = create_app(root, repo, published).test_client()
    assigned = post(client, jpeg((60, 30, 90))).json["id"]
    assert client.post(f"/jobs/{assigned}", json={"itemId": "item-unknown"}).status_code == 400
    assert client.post(f"/jobs/{assigned}", json={"itemId": ITEMS["assigned"]}).json["described"] is True
    jobs = {job["id"]: job for job in client.get("/jobs").json["jobs"]}
    assert jobs[filed]["filedAs"] == "SPEC-0902" and jobs[assigned]["filedAs"] is None
    assert (jobs[filed]["specimenHint"], jobs[filed]["itemId"]) == ("SPEC-0902", ITEMS["filed"]), \
        "a filed job takes the printing whose image its SPEC is"
    view = client.get("/overview").json
    rows = {row["itemId"]: row for row in view["rows"]}
    assert set(rows) == set(ITEMS.values()), "retired printings stay out"
    assert {stage: rows[ITEMS[stage]]["stage"] for stage in STAGES} == {stage: stage for stage in STAGES}
    assert rows[ITEMS["filed"]]["jobs"] == [filed] and rows[ITEMS["assigned"]]["jobs"] == [assigned]
    assert rows[ITEMS["filed"]]["specimen"] == "SPEC-0902" and rows[ITEMS["none"]]["specimen"] is None
    assert rows[ITEMS["ready"]]["shortUrl"] == "https://go.m4s.eu/sdready"
    assert rows[ITEMS["posted"]]["posts"] == ["https://www.instagram.com/p/test/"]
    assert rows[ITEMS["none"]]["label"] == "JU 1/64 · English · holo · 1st Edition · Relaxo"
    assert rows[ITEMS["filed"]]["card"] == BASE + f"cards/{ITEMS['filed']}/" and view["siteError"] is None
    assert "img-src 'self' https://example.test;" in client.get("/").headers["Content-Security-Policy"]
    offline = create_app(root, repo, unreachable).test_client().get("/overview").json
    stages = {row["itemId"]: row["stage"] for row in offline["rows"]}
    assert stages[ITEMS["online"]] == "filed" and "nicht lesbar" in offline["siteError"], "an unread site is not online"
    assert all(row["online"] is None for row in offline["rows"])
    publication_refresh_checks(repo)
    return repo, filed


def publication_refresh_checks(repo):
    from unittest.mock import patch
    from overview import Catalogue, SITE_TTL

    original = published("")
    recovered = {"items": [dict(row, imageAssetId="new-asset")
                           if row["itemId"] == ITEMS["online"] else row for row in original["items"]]}
    responses = iter((original, OSError("fixture outage"), recovered))

    def fetch(_):
        response = next(responses)
        if isinstance(response, OSError):
            raise response
        return response

    catalogue = Catalogue(repo, fetch)
    with patch("overview.time.monotonic", side_effect=[1, 1, SITE_TTL + 2, SITE_TTL + 2,
                                                      SITE_TTL + 3, 2 * SITE_TTL + 4, 2 * SITE_TTL + 4]):
        snapshots = [catalogue.overview([]) for _ in range(4)]
    states = [{row["itemId"]: (row["stage"], row["online"]) for row in snapshot["rows"]}
              for snapshot in snapshots]
    assert [state[ITEMS["online"]] for state in states] == [
        ("online", True), ("filed", None), ("filed", None), ("filed", False)]
    assert states[1][ITEMS["posted"]] == ("posted", None)
    assert [bool(snapshot["siteError"]) for snapshot in snapshots] == [False, True, True, False]


def trash_checks(root, client, digest, filed):
    """Only an unfiled job goes to the trash; it can come back, or go for good."""
    refused = client.delete(f"/jobs/{filed}")
    assert refused.status_code == 409 and "SPEC-0902" in refused.json["error"], refused.json
    assert client.delete(f"/jobs/{digest}").json["status"] == "deleted"
    assert digest not in {job["id"] for job in client.get("/jobs").json["jobs"]} and not (root / digest).exists()
    trashed = client.get("/trash").json
    assert trashed["keepDays"] == 30 and [job["id"] for job in trashed["jobs"]] == [digest]
    assert trashed["jobs"][0]["deletedAt"]
    assert client.get(f"/trash/{digest}/preview?size=400").status_code == 200
    assert client.post(f"/trash/{digest}/restore").status_code == 200 and (root / digest / "photo.jpg").is_file()
    assert "deletedAt" not in read_job(root / digest)
    client.delete(f"/jobs/{digest}")
    assert post(client, jpeg(gps=True)).status_code == 201, "a deleted photo uploaded again is a new job"
    assert not (root / ".trash" / digest).exists() and client.get("/trash").json["jobs"] == []
    client.delete(f"/jobs/{digest}")
    assert client.delete(f"/trash/{digest}").json["status"] == "gone" and not (root / ".trash" / digest).exists()
    assert client.delete(f"/trash/{digest}").status_code == 404
    post(client, jpeg(gps=True))
    client.delete(f"/jobs/{digest}")
    age(root / ".trash" / digest / "job.json")
    assert [job["id"] for job in client.get("/trash").json["jobs"]] == [digest], "the sweep, not the list, expires"
    assert client.delete(f"/trash/{digest}").json["status"] == "gone"
    post(client, jpeg(gps=True))


def wait_until(locator, script, what, tries=50):
    """Poll `script` on the element until it holds, every 100 ms; an image's load fires no event to wait for."""
    for _ in range(tries):
        if locator.evaluate(script):
            return
        locator.page.wait_for_timeout(100)
    raise AssertionError(what)


def api(page, path, body):
    """A request to the page's own inbox as its script makes it: a photo as bytes, anything else as JSON."""
    photo = isinstance(body, bytes)
    return page.request.post(page.url.split("#")[0] + path, data=body if photo else json.dumps(body),
                             headers={"Content-Type": "application/octet-stream" if photo else "application/json"})


def two_views(page, item, job_id):
    """Another view saves a note; this one then saves its SPEC and shows the stored note, so its next save
    does not take the old note it displayed for an edit (#1470)."""
    def stored(wanted=None):
        for _ in range(50):
            job = next(job for job in page.request.get(page.url.split("#")[0] + "jobs").json()["jobs"]
                       if job["id"] == job_id)
            if wanted is None or (job["note"], job["specimenHint"]) == wanted:
                return job
            page.wait_for_timeout(100)
        raise AssertionError(f"the job never stored {wanted}: {job}")

    other = stored()
    shown = {key: other.get(key) for key in ("specimenHint", "note", "itemId")}
    assert api(page, f"/jobs/{job_id}", {"specimen": "", "note": "aus Ansicht B", "itemId": other["itemId"],
                                          "base": shown}).ok
    note, spec, save = item.locator("textarea"), item.locator('input[name="specimen"]'), item.locator('button[type="submit"]')
    spec.fill("SPEC-0998")
    save.click()
    wait_until(note, "area => area.value === 'aus Ansicht B'", "the saved view shows the note stored meanwhile")
    save.click()  # unchanged: it keeps the other view's note
    page.wait_for_timeout(300)
    stored(("aus Ansicht B", "SPEC-0998"))
    note.fill(other["note"])  # back to this view's description for the checks after it
    spec.fill(other["specimenHint"] or "")
    save.click()
    stored((other["note"], other["specimenHint"]))


def refuses_checkout():
    with TemporaryDirectory() as temp:
        subprocess.run(["git", "init", "-q", temp], check=True)
        try:
            create_app(Path(temp) / "inbox")
        except ValueError:
            return
    raise AssertionError("an inbox inside a Git checkout must be refused")


def pick_printing(item):
    """The picker matches every typed word, German language names and "Stempel" included."""
    picker, hits = item.locator('input[name="item"]'), item.locator(".picks button")
    picker.fill("ju stempel")
    assert hits.count() == 1 and "Prerelease stamp" in hits.first.text_content(), "Stempel finds the marked print"
    picker.fill("english 1/64")
    assert hits.count() == 1, "the English words match as well"
    picker.fill("relaxo englisch 1/64")
    assert hits.count() == 1 and "JU 1/64 · Englisch" in hits.first.text_content(), "words in any order, in German"
    picker.press("Tab")
    assert hits.first.evaluate("button => button === document.activeElement"), "Tab reaches the first hit"
    hits.first.press("ArrowUp")
    assert picker.evaluate("input => input === document.activeElement"), "ArrowUp goes back to the field"
    picker.press("ArrowDown")
    assert hits.first.evaluate("button => button === document.activeElement"), "ArrowDown enters the hits"
    hits.first.press("Enter")
    assert picker.input_value() == "JU 1/64 · English · holo · 1st Edition · Relaxo"
    assert item.locator(".picks").is_hidden(), "a pick closes the list"
    assert picker.evaluate("input => input === document.activeElement"), "the focus goes back to the field"


def browser_checks(root, files, repo, command, photos):
    """Bulk upload with one bad file, describe a job, the overview and the trash, on a phone-sized page."""
    uploader = FakeUploader()
    idle = type("IdleRunner", (), {"submit": lambda self, job_id: True})()  # the intake box, no runs
    server = create_server(create_app(root, repo, published, photos=photos, command=command,
                                      uploader=uploader, schedule=False, runner=idle), host="127.0.0.1", port=0)
    threading.Thread(target=server.run, daemon=True).start()
    url = f"http://127.0.0.1:{server.effective_port}/"
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 375, "height": 812})
            problems = []  # script errors and CSP refusals; the bad file's own 400 line is expected
            page.on("pageerror", lambda error: problems.append(str(error)))
            page.on("console", lambda message: message.type == "error"
                    and "Failed to load resource" not in message.text and problems.append(message.text))
            page.goto(url)
            page.set_input_files("#photos", [str(path) for path in files])
            assert page.locator("#chosen").text_content() == "4 Fotos gewählt."
            page.evaluate("""() => { window.shown = []; new MutationObserver(() => window.shown.push(
                ...[...document.querySelectorAll('#transfers li')].map(line => line.textContent)))
                .observe(document.getElementById('transfers'), {childList: true, subtree: true}); }""")
            page.click("#upload button")
            # every file has its line once the last one has answered
            page.locator("#transfers li.ok, #transfers li.error").nth(len(files) - 1).wait_for()
            lines = page.locator("#transfers li").all_text_contents()
            assert sum("neu im Eingang" in line for line in lines) == 2, lines
            assert sum("JPEG- oder DNG-Foto" in line for line in lines) == 1, lines
            assert lines[0] == "again.jpg: schon vorhanden", lines
            assert lines[1] == "new.dng: neu im Eingang", "the line names the real format, not the phone's ending"
            shown = page.evaluate("window.shown")  # every text a line ever had, progress included
            assert "new.dng: wird hochgeladen …" in shown and "new.dng: 100 %" in shown, shown
            assert not any(line.startswith(("new.jpeg", "again.dng")) for line in shown), shown
            assert lines[2].startswith("notes.txt: ") and lines[3] == "new.jpg: neu im Eingang", lines

            new = sha256(files[1].read_bytes()).hexdigest()
            page.click("#tab-fotos")
            item = page.locator(f'li.job[data-job="{new}"]')
            item.wait_for()
            wait_until(item.locator(".photo img"), "image => image.complete && image.naturalWidth > 0",
                       "the preview of the new DNG did not load")
            assert item.locator(".state").text_content() == "ohne Angabe"
            item.locator("textarea").fill("Relaxo, Sammel-Upload")
            pick_printing(item)
            item.locator('button[type="submit"]').click()
            item.locator(".saved.ok").wait_for()
            assert item.locator(".state").text_content() == "beschrieben"
            two_views(page, item, new)
            page.click("#tab-uebersicht")
            none_row = page.locator(f'li.row[data-item="{ITEMS["none"]}"]')
            none_row.locator(f'a[href="#job-{new}"]').click()
            item.wait_for()
            assert page.url.endswith(f"#job-{new}") and item.is_visible(), "a row's photo link opens the photos tab"
            header = page.locator(".top").bounding_box()
            assert item.bounding_box()["y"] >= header["y"] + header["height"], "the job stops below the header"
            page.locator("#tab-uebersicht").click()
            assert none_row.locator(".badge").text_content() == "hochgeladen, zugeordnet"

            page.reload()
            assert page.locator("#panel-uebersicht").is_visible(), "a reload keeps the open tab"
            page.click("#tab-fotos")
            page.select_option("#job-view", "open")
            page.locator(f'li.job[data-job="{new}"]').wait_for(state="detached")
            page.select_option("#job-view", "all")
            page.locator(f'li.job[data-job="{new}"] textarea').wait_for()
            assert page.locator(f'li.job[data-job="{new}"] textarea').input_value() == "Relaxo, Sammel-Upload"
            assert page.locator(f'li.job[data-job="{new}"] input[name="item"]').input_value().startswith("JU 1/64")
            locked_job(page, root, new)
            overview_page(page)
            trash_page(page, new)
            corner_page(page, root)
            agent_view(page)
            corner_check_view(page)
            corner_review_view(page, root)
            comparison_view(page, root, repo)
            item_agent_view(page)
            blocked_view(page)
            posts_page(page, root, uploader)
            assert page.evaluate("document.documentElement.scrollWidth") <= 375, "no sideways scroll on a phone"
            tab_checks(page, url)
            assert not problems, problems
            lost_connection(browser, url)
            enlarged_tabs(browser, url)
            browser.close()
    finally:
        server.close()


def lost_connection(browser, url):
    """#1738: photos a lost or silent connection kept from arriving stay selected for one more tap; a
    refused file does not. A save without a connection says so in German and keeps the text."""
    page = browser.new_page(viewport={"width": 375, "height": 812})
    page.clock.install()
    page.goto(url)
    photos = [{"name": name, "mimeType": "image/jpeg", "buffer": body}
              for name, body in (("a.jpeg", dng_with_preview(jpeg((91, 0, 0)))), ("b.jpg", jpeg((0, 91, 0))),
                                 ("bad.jpg", b"not a photo"), ("cut.dng", jpeg((1, 2, 3))[:300]),
                                 ("scan.jpg", dng(b"MM", tag=305)), ("big.jpg", dng(b"MM")))]
    button, lines = page.locator("#upload button"), page.locator("#transfers li")
    selected = lambda: page.evaluate("[...document.getElementById('photos').files].map(file => file.name)")
    held = []  # the second upload is never answered: the connection hangs
    answers = iter([lambda route: route.abort(), held.append])
    page.route("**/uploads", lambda route: next(answers, lambda late: late.continue_())(route))
    page.set_input_files("#photos", photos)
    button.click()
    lines.nth(1).wait_for()
    assert button.is_disabled() and page.locator("#photos").is_disabled(), "no second selection meanwhile"
    page.clock.fast_forward(50_000)
    assert lines.count() == 2, "a silence shorter than the limit is no failure"
    page.clock.fast_forward(15_000)
    page.locator("#upload button:enabled").wait_for()
    said = lines.all_text_contents()
    assert "Keine Verbindung" in said[0] and "Verbindung hängt" in said[1] and "JPEG- oder DNG-Foto" in said[2], said
    assert [line.split(":")[0] for line in said] == ["a.dng", "b.jpg", "bad.jpg", "cut.jpg", "scan.jpg", "big.dng"], said
    assert selected() == ["a.jpeg", "b.jpg"], "only what did not arrive stays selected"
    assert button.text_content() == "Erneut versuchen"
    assert page.locator("#chosen").text_content() == "2 Fotos gewählt."
    button.click()
    page.locator("#transfers li.ok").nth(1).wait_for()
    page.locator("#upload button:enabled").wait_for()
    assert all("neu im Eingang" in line for line in lines.all_text_contents()), lines.all_text_contents()
    assert selected() == [] and button.text_content() == "Hochladen"

    page.click("#tab-fotos")
    item = page.locator(f'li.job[data-job="{sha256(photos[0]["buffer"]).hexdigest()}"]')
    item.locator("textarea").fill("ohne Netz getippt")
    page.route("**/jobs/*", lambda route: route.abort())
    item.locator('button[type="submit"]').click()
    item.get_by_text("Keine Verbindung").wait_for()
    assert item.locator("textarea").input_value() == "ohne Netz getippt"
    page.close()


def enlarged_tabs(browser, url):
    """#1740: at 200 % text the bar scrolls sideways; no label leaves its tab and the page stays put."""
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.goto(url)
    bar = page.locator(".tabs")
    assert bar.evaluate("bar => bar.scrollWidth <= bar.clientWidth"), "at normal size all seven fit"
    page.evaluate("""() => [...document.querySelectorAll('body, body *')]
        .map(node => [node, parseFloat(getComputedStyle(node).fontSize)])
        .forEach(([node, size]) => { node.style.fontSize = size * 2 + 'px'; })""")
    outside = page.locator('[role="tab"] span:not(.count)').evaluate_all("""labels => labels.filter(label => {
        const own = label.getBoundingClientRect(), tab = label.parentElement.getBoundingClientRect();
        return own.left < tab.left - 1 || own.right > tab.right + 1; }).map(label => label.textContent)""")
    assert not outside, outside
    page.evaluate("location.hash = 'papierkorb'")
    page.locator("#panel-papierkorb").wait_for()
    box = page.locator("#tab-papierkorb").bounding_box()
    assert box["x"] >= 0 and box["x"] + box["width"] <= 391, ("the open tab is in view", box)
    assert page.evaluate("document.documentElement.scrollWidth") <= 390, "no sideways scroll"
    page.close()


def locked_job(page, root, job_id):
    """D01 (#672): while a run holds the approval, the printing field and the corners are closed, with why."""
    state = root / job_id / "intake-run.json"
    state.write_text(json.dumps({"status": "queued", "done": []}), encoding="utf-8", newline="\n")
    try:
        page.reload()
        item = page.locator(f'li.job[data-job="{job_id}"]')
        item.wait_for()
        assert item.locator('input[name="item"]').is_disabled(), "the printing stays as approved"
        assert "läuft" in item.locator(".locked").text_content() and item.locator(".locked").is_visible()
        assert item.locator(".corners-open").is_hidden(), "so do the corners"
        item.locator("textarea").fill("Relaxo, Sammel-Upload")
        item.locator('button[type="submit"]').click()
        item.locator(".saved.ok").wait_for()  # the note still saves: the disabled field sends the same printing
    finally:
        state.unlink()
    page.reload()
    page.locator(f'li.job[data-job="{job_id}"] input[name="item"]:not([disabled])').wait_for()


def tab_checks(page, url):
    """One tab bar: at the bottom within thumb reach on a phone, under the title on a wide screen."""
    page.goto("about:blank")  # a fresh load, not a jump within the page already open
    page.goto(url + "#papierkorb")
    assert page.locator("#panel-papierkorb").is_visible() and not page.locator("#panel-hochladen").is_visible()
    assert page.locator("#tab-papierkorb").get_attribute("aria-selected") == "true"
    assert page.evaluate("window.scrollY === 0 && document.activeElement === document.body"), "a tab link jumps nowhere"
    tabs = page.locator('[role="tab"]')
    for index in range(tabs.count()):
        box = tabs.nth(index).bounding_box()
        assert box["width"] >= 44 and box["height"] >= 44, ("target size", index, box)
        assert box["y"] + box["height"] >= 812 - 1, "the phone tab bar sits at the bottom"
    labels = page.locator('[role="tab"] span:not(.count)')
    # every label in its selected (bold) weight, in the system font and in a wide one, as a phone may have (#677)
    selected = page.evaluate("""() => [...document.querySelectorAll('[role="tab"]')].map(tab => {
        const was = tab.getAttribute("aria-selected"); tab.setAttribute("aria-selected", "true"); return was; })""")
    for font in ("", 'Verdana, "DejaVu Sans", sans-serif'):
        page.evaluate("font => document.querySelectorAll('.tabs button').forEach(b => b.style.fontFamily = font)", font)
        for width in (320, 375):
            page.set_viewport_size({"width": width, "height": 812})
            for index in range(labels.count()):
                assert labels.nth(index).evaluate("label => label.scrollWidth <= label.parentElement.clientWidth"), \
                    ("a tab label fits its tab", width, font, labels.nth(index).text_content())
    page.evaluate("""selected => document.querySelectorAll('[role="tab"]').forEach((tab, i) => {
        tab.setAttribute("aria-selected", selected[i]); tab.style.fontFamily = ""; })""", selected)
    page.locator("#tab-papierkorb").focus()
    page.keyboard.press("ArrowRight")
    assert page.evaluate("document.activeElement.id") == "tab-hochladen", "arrows wrap around"
    assert page.locator("#panel-hochladen").is_visible() and page.url.endswith("#hochladen")
    page.keyboard.press("End")
    assert page.evaluate("document.activeElement.id") == "tab-papierkorb"
    page.keyboard.press("Home")
    page.keyboard.press("ArrowLeft")
    assert page.locator("#tab-papierkorb").get_attribute("tabindex") == "0"
    assert [tabs.nth(index).get_attribute("tabindex") for index in range(5)] == ["-1"] * 5, "one tab stop"
    page.set_viewport_size({"width": 1280, "height": 800})
    page.click("#tab-uebersicht")
    assert page.locator("#tab-uebersicht").bounding_box()["y"] < 80, "the wide tab bar sits at the top"
    assert page.evaluate("document.documentElement.scrollWidth") <= 1280
    line = page.locator("#version").bounding_box()
    assert 720 <= line["y"] and line["y"] + line["height"] <= 800, ("the version line stays in view on a wide screen", line)
    page.set_viewport_size({"width": 375, "height": 812})


def choose_view(page, view, job):
    """Choose a photo view and count what it lists once re-rendered. `job` is in the previous list too,
    so waiting for it alone races the re-render: the old items are marked and must be gone. After a reload
    the first list may still be on its way; marking before it arrives would let it pass as the new one."""
    page.locator("#jobs li.job").first.wait_for(timeout=10000)
    page.evaluate("document.querySelectorAll('#jobs li.job').forEach((li) => { li.dataset.stale = '1'; })")
    page.select_option("#job-view", view)
    page.wait_for_function("(job) => !document.querySelector('#jobs li.job[data-stale]')"
                           " && Boolean(document.querySelector(`#jobs li.job[data-job='${job}']`))", arg=job, timeout=10000)
    return page.locator("#jobs li.job").count()


def agent_view(page):
    """An agent's frame waiting for the owner has its own view and counts on the photos tab (#710)."""
    base = page.url.split("#")[0]
    job = api(page, "uploads", card_photo()).json()["id"]
    api(page, f"jobs/{job}", {"itemId": ITEMS["none"]})
    api(page, f"jobs/{job}/corners/agent", {"corners": [[x / 1700, y / 2300] for x, y in CARD], "by": "Claude"})
    page.goto(base + "#fotos")
    page.reload()
    shown = choose_view(page, "agent", job)
    assert shown == 1 and page.locator("#count-fotos").text_content() != "0", ("described, yet the owner's", shown)
    page.select_option("#job-view", "all")


def corner_check_view(page):
    """An agent's frame is checked on its title image right under the photo and approved in one tap (owner,
    2026-12-21); the editor only opens to adjust it."""
    base = page.url.split("#")[0]
    job = api(page, "uploads", card_photo()).json()["id"]
    api(page, f"jobs/{job}", {"itemId": ITEMS["none"]})
    api(page, f"jobs/{job}/corners/agent", {"corners": [[x / 1700, y / 2300] for x, y in CARD], "by": "Claude"})
    page.goto(base + "#fotos")
    page.reload()
    item = page.locator(f'li.job[data-job="{job}"]')
    check = item.locator(".corners-check")
    check.wait_for()
    assert "Ecken von Claude vorgeschlagen" in check.locator(".corners-check-status").text_content()
    assert item.locator(".corners-open").is_hidden(), "the check has its own buttons"
    assert check.bounding_box()["y"] < item.locator("input[name=specimen]").bounding_box()["y"], "right under the photo"
    wait_until(check.locator("img"), "image => image.complete && image.naturalWidth === 1080",
               "the title image from the agent's corners did not load", tries=100)
    listed = lambda: next(row for row in page.request.get(base + "jobs").json()["jobs"] if row["id"] == job)
    frame = listed()["cornersAgent"]
    check.locator(".corners-check-approve").click()
    item.locator(".corners-open", has_text="Ecken freigegeben am").wait_for()
    assert check.is_hidden() and listed()["corners"] == frame, "one tap approves the frame the title image showed"


def corner_review_view(page, root):
    """The corner review (owner, 2026-12-24): four magnified corners and the approval on one phone screen, then
    the next waiting frame; a number that does not match is asked right there."""
    base = page.url.split("#")[0]
    ids = [api(page, "uploads", card_photo(number=f"{number}/64")).json()["id"] for number in (21, 22)]
    for job in ids:
        api(page, f"jobs/{job}", {"itemId": ITEMS["none"]})
        api(page, f"jobs/{job}/corners/agent",
            {"corners": [[(x + 0.5) / 1700, (y + 0.5) / 2300] for x, y in CARD], "by": "Claude", "exact": True})
    page.goto(base + "#fotos")
    page.reload()
    choose_view(page, "agent", ids[0])
    assert page.request.get(f"{base}jobs/{ids[0]}/closeup?box=0,0,1701,20").status == 400, "outside the photo"
    waiting = page.locator("#jobs li.job").count()
    assert str(waiting) in page.locator("#review-start").text_content()
    others = lambda url: "/closeup" in url and ids[0] not in url
    page.route(others, lambda route: route.abort())
    page.locator(f'li.job[data-job="{ids[0]}"] .corners-check-review').click()
    corners = page.locator("#review-corners canvas")
    corners.first.wait_for()
    assert page.locator("#review-title").text_content() == f"Noch {waiting} Rahmen"
    for part in (*corners.all(), page.locator("#review-approve"), page.locator("#review-skip")):
        box = part.bounding_box()
        assert box["y"] >= 0 and box["y"] + box["height"] <= 812 and box["height"] >= 44, ("no scrolling", box)
    # the card's corner 30 % into its quarter: backdrop on one side of it, the card on the other
    tone = lambda canvas, share: canvas.evaluate("""(canvas, share) => [...canvas.getContext("2d")
        .getImageData(canvas.width * share, canvas.height * share, 1, 1).data].slice(0, 3)""", share)
    assert max(tone(corners.first, .25)) < 120 and min(tone(corners.first, .35)[:2]) > 180, "the frame's corner is the card's"
    box = corners.first.bounding_box()
    page.mouse.move(box["x"] + 60, box["y"] + 60)
    page.mouse.down()
    page.mouse.move(box["x"] + 50, box["y"] + 60, steps=3)
    page.mouse.up()
    assert int(corners.first.get_attribute("aria-label").split(": ")[1].split(",")[0]) > CARD[0][0], \
        "the photo pushed left moves the corner right on it"
    page.keyboard.press("r")
    assert corners.first.get_attribute("aria-label").endswith("300, 400"), "back to the agent's frame"
    place = lambda: corners.first.get_attribute("aria-label").split(": ")[1]
    page.keyboard.press("ArrowLeft")
    assert place() == "300, 400" and corners.first.evaluate("canvas => canvas === document.activeElement"), \
        "an arrow key without a corner picks the first one and moves nothing"
    page.keyboard.press("t")
    page.keyboard.press("1")
    assert corners.first.is_visible(), "a corner's key leads back from the title image"
    page.keyboard.press("ArrowLeft")
    assert place() == "296, 400"
    page.keyboard.press("t")
    wait_until(page.locator("#review-cover"), "image => image.complete && image.naturalWidth === 1080",
               "the title image did not load", tries=100)
    # the answer to an approval comes late: the next frame shows meanwhile, then the number is asked
    answer = threading.Event()
    read = lambda *_: answer.wait(20) and {"result": "mismatch", "read": ["99/64"], "expected": "1", "itemId": ITEMS["none"], "checkedAt": inbox.now()}
    with patch.object(inbox, "number_reading", read):
        page.keyboard.press("Enter")
        page.locator("#review-title", has_text="Letzter Rahmen" if waiting == 2 else f"Noch {waiting - 1} Rahmen").wait_for()
        assert "corners" not in read_job(root / ids[0]), "the next frame did not wait for the reading"
        page.locator("#review-error:not(:empty)").wait_for()
        assert page.locator("#review-approve").is_hidden() and page.locator("#review-skip").is_enabled(), \
            "a photo that did not load is never approved with the frame of the one before it"
        page.keyboard.press("Enter")  # nothing to approve: the key does nothing
        answer.set()
        page.wait_for_function("() => !review.sending.size")
    page.keyboard.press("s")
    page.locator("#review-number-ok").wait_for()
    assert "gelesen 99/64" in page.locator("#review-asked").text_content()
    wait_until(page.locator("#review-strip"), "image => image.complete && image.naturalWidth > 0", "no number strip")
    page.keyboard.press("j")
    page.locator("#review-number-ok").wait_for(state="hidden")
    stored = read_job(root / ids[0])
    assert stored["corners"][0] == [296, 400] and stored["numberConfirmedAt"], "the corrected frame, the number confirmed"
    if waiting == 2:  # both frames had their turn: the review closed on its own
        page.locator("#review").wait_for(state="hidden")
    else:
        page.locator("#review-close").click()
    page.unroute(others)
    assert "corners" not in read_job(root / ids[1]), "closing approves nothing"
    page.select_option("#job-view", "all")


def comparison_view(page, root, repo):
    """A photo of a printing that shows the owner's own photo already (owner, 2026-12-24): approving its corners
    asks nothing, it waits as "doppelt", and old and new are decided side by side on one phone screen."""
    base = page.url.split("#")[0]
    gallery_picture(repo, "online", (30, 60, 200))
    ids = [api(page, "uploads", card_photo(number=number)).json()["id"] for number in ("4/64", "04/64")]
    for job in ids:
        api(page, f"jobs/{job}", {"itemId": ITEMS["online"]})
        api(page, f"jobs/{job}/corners/agent",
            {"corners": [[x / 1700, y / 2300] for x, y in CARD], "by": "Claude", "exact": True})
    page.goto(base + "#fotos")
    page.reload()
    choose_view(page, "duplicate", ids[0])
    page.locator("#job-view").focus()  # as after choosing the view: the keys act from there too
    item = page.locator(f'li.job[data-job="{ids[0]}"]')
    assert item.locator(".state").text_content() == "doppelt"
    assert item.locator(".duplicate-compare").is_hidden(), "corners first: they make the face to compare"
    page.keyboard.press("p")
    for left in ("Noch 2 Rahmen", "Letzter Rahmen"):
        page.locator("#review-title", has_text=left).wait_for()
        page.locator("#review-approve").wait_for()
        page.wait_for_timeout(400)  # a new picture takes no answer in its first moment
        if left == "Letzter Rahmen":
            break
        page.keyboard.press("Enter")
    page.wait_for_function("() => !review.sending.size")
    answer = threading.Event()
    with patch.object(inbox, "number_reading", lambda *_: answer.wait(20) and None):
        page.keyboard.press("Enter")
        page.locator("#review-title", has_text="Alle Rahmen geprüft").wait_for()
        page.keyboard.press("?")
        page.locator("#hotkeys").wait_for()
        answer.set()
        page.locator("#compare").wait_for()
    assert page.locator("#hotkeys").is_hidden(), "the overview does not keep the keys below the comparison"
    assert page.locator("#review").is_hidden(), "after the last frame the duplicates follow by themselves"
    page.keyboard.press("Escape")
    assert all("ownerPhoto" not in read_job(root / job) for job in ids), "no choice was asked for or made"
    assert page.locator("#compare-start").text_content() == "2 doppelte Fotos vergleichen"
    assert item.locator(".intake").is_hidden() and item.locator(".duplicate-compare").is_visible()
    page.keyboard.press("?")
    listed = set(page.locator("#hotkeys kbd").all_text_contents())
    used = set(page.locator("[data-key]").evaluate_all("(parts) => parts.map((part) => part.dataset.key)"))
    assert page.locator("#hotkeys").is_visible() and used <= listed, ("the overview names every key", used - listed)
    page.keyboard.press("v")
    assert page.locator("#compare").is_hidden(), "below the overview no key acts"
    page.keyboard.press("?")
    assert page.locator("#hotkeys").is_hidden()
    page.keyboard.press("v")
    for left in ("Noch 2 doppelte Fotos", "Alt und neu vergleichen"):
        page.locator("#compare-title", has_text=left).wait_for()
        page.locator("#compare-later").wait_for()
        page.keyboard.press("s")
    page.locator("#compare").wait_for(state="hidden")
    page.locator(f'li.job[data-job="{ids[0]}"] .duplicate-compare').click()  # one photo's button: the others follow
    pictures = page.locator(".compare-pane img")
    pictures.nth(1).wait_for()
    old, new = (picture.bounding_box() for picture in pictures.all())
    assert abs(old["width"] - new["width"]) < 2 and old["x"] + old["width"] <= new["x"], ("side by side, one size", old, new)
    page.evaluate("""field("compare-replace-hint").textContent +=
        swapText({state: "planned", dueAt: "2026-12-30T19:00:00Z"})""")  # the longest line, for a planned post
    for part in ("#compare-old", "#compare-new", "#compare-keep", "#compare-replace", "#compare-later"):
        box = page.locator(part).bounding_box()
        assert box["y"] >= 0 and box["y"] + box["height"] <= 812 and box["height"] >= 44, ("no scrolling", part, box)
    page.locator("#compare-new").click(position={"x": 60, "y": 200})
    old, new = (picture.bounding_box() for picture in pictures.all())
    panes = [page.locator(pane).bounding_box() for pane in ("#compare-old", "#compare-new")]
    assert old["width"] > 2 * panes[0]["width"], "a tap magnifies"
    assert abs((old["x"] - panes[0]["x"]) - (new["x"] - panes[1]["x"])) < 4, "both at the same spot"
    page.keyboard.press("ArrowRight")
    assert pictures.first.bounding_box()["x"] < old["x"], "the arrow keys move the detail"
    page.keyboard.press("?")
    page.keyboard.press("n")
    page.keyboard.press("Escape")
    assert page.locator("#compare").is_visible() and page.locator("#hotkeys").is_hidden(), "Esc closes the overview only"
    page.keyboard.press("z")
    page.wait_for_timeout(400)
    first = page.evaluate("compare.job.id")
    order = root / ".posts" / page.evaluate("compare.job.ownerPhotoOf.specimen") / "order.json"
    order.parent.mkdir(parents=True, exist_ok=True)
    order.write_text(json.dumps({"targets": {"ig": {"status": "processing"}}, "dueAt": "2026-01-01T00:00:00+00:00"}),
                     encoding="utf-8", newline="\n")  # a post of the old photo being sent stops the intake
    page.keyboard.press("n")
    page.locator("#compare-title", has_text="Alt und neu vergleichen").wait_for()
    assert read_job(root / first)["ownerPhoto"]["decision"] == "replace"
    other = next(job for job in ids if job != first)
    pictures.nth(1).wait_for()
    page.wait_for_timeout(400)
    page.keyboard.press("a")
    page.locator("#compare").wait_for(state="hidden")
    assert read_job(root / other)["ownerPhoto"]["decision"] == "keep"
    decided = page.locator(f'li.job[data-job="{first}"]')
    assert decided.locator(".state").text_content() == "beschrieben"
    assert page.locator("#compare-start").is_hidden()
    notes = page.locator("#compare-notes li")
    assert notes.count() == 1 and "wird gerade gesendet" in notes.first.text_content(), "it moved on, and says what is left to do"
    assert notes.first.get_by_text("Zum Post").get_attribute("href") == f"#post-{order.parent.name}", "and leads to that post"
    shutil.rmtree(order.parent)
    missing = lambda url: "/owner-photo?" in url
    page.route(missing, lambda route: route.abort())
    decided.locator(".duplicate-compare", has_text="Entscheidung ändern").click()
    page.locator("#compare-keep").wait_for()
    assert page.locator("#compare-replace").is_disabled(), "an old photo that is not shown is never replaced"
    page.locator("#compare-close").click()
    page.unroute(missing)
    page.fill(f'li.job[data-job="{first}"] textarea', "v und p")
    assert page.locator("dialog[open]").count() == 0, "typing presses no button"
    page.select_option("#job-view", "all")


def item_agent_view(page):
    """An agent's printing waits in its own view; never prefilled, a tap on a candidate saves it (#710)."""
    base = page.url.split("#")[0]
    job = api(page, "uploads", card_photo(number="9/64")).json()["id"]
    api(page, f"jobs/{job}/item/agent",
        {"candidates": [ITEMS["none"], ITEMS["assigned"]], "by": "Claude", "reading": "JU 1/64, Snorlax"})
    page.goto(base + "#fotos")
    page.reload()
    assert choose_view(page, "item-agent", job) == 1
    card = page.locator(f'li.job[data-job="{job}"]')
    assert "Von Claude vorgeschlagen" in card.locator(".item-agent-status").text_content()
    picks = card.locator(".item-agent-picks button")
    assert picks.count() == 2 and card.locator("input[name=item]").input_value() == "", "never prefilled: a saved note assigns nothing"
    assert picks.nth(1).locator("img").count() == 1, "a candidate shows the printing's picture"
    assert picks.first.bounding_box()["y"] < card.locator("input[name=specimen]").bounding_box()["y"], \
        "the candidates sit right under the photo, above the fields"
    card.locator("input[name=specimen]").press("Enter")
    card.locator(".saved:not(:empty)").wait_for()
    listed = page.request.get(base + "jobs").json()["jobs"]
    assert next(row for row in listed if row["id"] == job).get("itemId") is None, "Enter never assigns a candidate"
    picks.nth(1).click()
    card.locator(".item-agent").wait_for(state="hidden")
    assert not page.evaluate("document.activeElement.matches('input, textarea')"), "a tap opens no keyboard"
    listed = page.request.get(base + "jobs").json()["jobs"]
    assert next(row for row in listed if row["id"] == job)["itemId"] == ITEMS["assigned"]
    page.select_option("#job-view", "all")


def blocked_view(page):
    """The owner sees unfinished jobs once each, even if a filed photo also has a block reason."""
    base = page.url.split("#")[0]
    job = api(page, "uploads", jpeg((31, 62, 93))).json()["id"]
    api(page, f"jobs/{job}", {"itemId": ITEMS["none"]})  # assigned, still needs approved corners
    fresh = api(page, "uploads", jpeg((32, 63, 94))).json()["id"]  # open and blocked
    reply = page.request.get(base + "jobs").json()
    filed = next(row for row in reply["jobs"] if row["filedAs"] == "SPEC-0902")
    assert filed["intake"]["blocked"], "the runner also prevents a second intake for a filed photo"

    # Use these three real server responses so the expected list and badge are independent of
    # other browser scenarios and of the implementation's filter.
    ids = {job, fresh, filed["id"]}
    rows = [row for row in reply["jobs"] if row["id"] in ids]
    page.route(base + "jobs", lambda route: route.fulfill(json={**reply, "jobs": rows}))
    try:
        page.goto(base + "#fotos")
        page.reload()
        choose_view(page, "filed", filed["id"])
        choose_view(page, "blocked", job)
        shown = page.locator("#jobs li.job").evaluate_all("(items) => items.map(item => item.dataset.job)")
        assert set(shown) == {job, fresh}, shown
        assert page.locator("#count-fotos").text_content() == "2", "only the two unfinished jobs need attention"
        status = page.locator(f'li.job[data-job="{job}"] .intake-status').text_content()
        assert "Noch nicht bereit" in status and "Kartenecken" in status, status
    finally:
        page.unroute(base + "jobs")
        page.select_option("#job-view", "all")


def corner_page(page, root):
    """On the phone: the suggested frame, handles a thumb can hit, keyboard and drag, then approval."""
    base = page.url.split("#")[0]
    job = api(page, "uploads", card_photo()).json()["id"]
    api(page, f"jobs/{job}", {"itemId": ITEMS["none"]})
    page.goto(base + "#fotos")
    page.reload()
    item = page.locator(f'li.job[data-job="{job}"]')
    item.locator(".corners-open").click()
    handles = item.locator(".handle")
    handles.nth(3).wait_for()
    assert item.locator(".corners-status").text_content().startswith("Karte erkannt")
    assert item.locator(".choices").is_hidden(), "one card, no choice to make"
    for index in range(4):
        box = handles.nth(index).bounding_box()
        assert box["width"] >= 44 and box["height"] >= 44, ("target size", index, box)
    label = lambda: handles.nth(0).get_attribute("aria-label")
    suggested = label()
    before = int(label().split(": ")[1].split(",")[0])
    handles.nth(0).focus()
    page.keyboard.press("Shift+ArrowRight")
    assert int(label().split(": ")[1].split(",")[0]) == before + 40, label()
    assert item.locator(".loupe").is_visible(), "the loupe shows the corner under the thumb"
    # the photo gives the frame its height: until it has loaded, the lower handles still move down
    wait_until(item.locator(".frame-photo"), "image => image.complete && image.naturalWidth > 0",
               "the photo under the frame did not load", tries=100)
    # a thumb drags a handle it sees: in view first, else the mouse lands outside the viewport, where
    # what it hits depends on timing and the browser version (#681, seen with Chromium 159)
    handles.nth(2).scroll_into_view_if_needed()
    box = handles.nth(2).bounding_box()
    assert 0 <= box["y"] and box["y"] + box["height"] <= 812, ("the handle is in view", box)
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] / 2 + 10, box["y"] + box["height"] / 2 + 10, steps=4)
    page.mouse.up()
    photo = item.locator(".frame-photo").bounding_box()
    assert photo["height"] <= 812 * .6 + 1, ("the photo leaves room for the approval", photo)
    approve = item.locator(".approve").bounding_box()
    assert approve["y"] + approve["height"] <= 812, ("approval in view while dragging", approve)
    approved(item)
    stored = read_job(root / job)["corners"]
    assert stored[0][0] == before + 40 and stored[2][0] > CARD[2][0] - 40, stored
    number = item.locator(".number-status")
    assert number.is_visible() and "hält nichts auf" in number.text_content(), "a card without a number stops nothing"
    assert item.locator(".number-confirm").is_hidden()
    wait_until(item.locator(".cover"), "image => image.complete && image.naturalWidth === 1080",
               "the title image from the corners did not load", tries=100)
    assert page.evaluate("document.documentElement.scrollWidth") <= 375, "no sideways scroll"
    item.locator(".corners-open").click()
    assert item.locator(".corners-status").text_content().startswith("Ecken freigegeben am"), "reopened, it says so"
    item.locator(".reset").click()
    assert label() == suggested, "the suggestion comes back unchanged after dragging"
    reopened_editor(page, root, item, job)


def approved(item):
    """The answer to an approval shows where the owner looks: the editor below the fold closes onto its button."""
    item.locator(".approve").click()
    opener = item.locator(".corners-open", has_text="Ecken freigegeben am")
    opener.wait_for()
    assert item.locator(".corners").is_hidden(), "the editor closes, so what follows comes into view"
    assert opener.evaluate("button => button === document.activeElement"), "the focus lands on the result"
    assert item.locator(".approve").is_enabled() and item.locator(".approve").text_content() == "Ecken freigeben"


def reopened_editor(page, root, item, job):
    """Another printing resets the editor; built again, one click still approves once."""
    item.locator('input[name="item"]').fill(ITEMS["assigned"])
    item.locator('button[type="submit"]').click()
    item.locator(".saved.ok").wait_for()
    assert item.locator(".corners").is_hidden() and item.locator(".corners-open").text_content() == "Ecken festlegen"
    assert "corners" not in read_job(root / job)
    item.locator(".corners-open").click()
    item.locator(".handle").nth(3).wait_for()
    assert item.locator(".handle").count() == 4, "the handles are built once"
    sent = []
    page.on("request", lambda request: request.method == "POST" and request.url.endswith("/corners")
            and sent.append(request.url))
    approved(item)
    page.wait_for_timeout(300)
    assert len(sent) == 1, "one click approves once"


def posts_page(page, root, uploader):
    """The draft of a printing ready for Instagram: image, caption, alt text, open points, and the order form."""
    held = uploader.held = threading.Event()
    page.reload()
    page.click("#tab-posts")
    post = page.locator("#posts li.post")
    post.wait_for(timeout=3000)
    assert page.locator("#count-posts").text_content() == "1", "the drafts and their count never wait for the uploader"
    assert post.locator(".send").is_hidden()
    # #678: the list built nothing; opening the draft builds it and shows it in place
    assert post.locator(".caption").count() == 0 and post.locator(".open-draft button").is_visible()
    post.locator(".open-draft button").click()
    post.locator(".caption").wait_for()
    held.set()
    post.locator(".send").wait_for()  # the send form follows once the uploader names the accounts
    uploader.failing_account_lists = 1
    page.reload()
    page.click("#tab-posts")
    post.wait_for()
    assert post.locator(".send").is_hidden(), "no accounts, no form"
    page.select_option("#post-view", "all")
    page.select_option("#post-view", "ready")
    post.nth(1).wait_for(state="detached")  # the view has switched back: the posted draft is gone again
    post.locator(".send").wait_for()  # the accounts are asked for again once the uploader answers
    assert page.locator("#count-posts").text_content() == "1"
    assert post.count() == 1 and post.locator(".badge").text_content() == "bereit für Instagram"
    wait_until(post.locator("img"), "image => image.complete && image.naturalWidth > 0", "the post image did not load")
    assert post.locator(".caption").input_value() == "Caption SPEC-0904\n"
    assert post.locator(".alt").input_value() == "Alt SPEC-0904"
    assert post.locator(".todo").text_content() == "Vor dem Posten: Abnahme durch dich"
    assert post.get_by_role("link", name="Bild laden").get_attribute("download") == "SPEC-0904-post.jpg"
    boxes = post.locator("input[name=account]")
    assert boxes.count() == 3 and all(boxes.nth(index).is_checked() for index in range(3)), \
        "SnoreDex on Instagram, Facebook and Threads, all preselected; the uploader's other accounts never show"
    assert post.locator(".accounts").text_content().startswith("Instagram SnoreDex")
    send = post.get_by_role("button", name="Einplanen", exact=True)
    assert post.locator("input[name=postTime]").input_value() == "20:00"
    assert post.locator("input[name=postDay]").input_value() == page.evaluate("postDay(new Date())")
    post_planner_checks(page)
    assert page.evaluate("""() => [
        berlinPostTime("2099-01-01", "20:00"),
        berlinPostTime("2099-07-01", "20:00"),
        berlinPostTime("2026-03-29", "02:30"),
        berlinPostTime("2026-10-25", "02:30"),
    ]""") == ["2099-01-01T19:00:00.000Z", "2099-07-01T18:00:00.000Z", None, None]
    page.once("dialog", lambda dialog: dialog.dismiss())
    post.get_by_role("button", name="Jetzt posten", exact=True).click()
    assert not list((root / ".posts").glob("SPEC-*")), "a dismissed confirmation posts nothing"
    post.locator("input[name=postDay]").fill("2099-07-01")
    boxes.nth(1).uncheck()
    dialogs = []
    def reject_dialog(dialog):
        dialogs.append(dialog.message)
        dialog.dismiss()
    page.on("dialog", reject_dialog)
    send.click()
    page.locator("#posts-planned li").first.wait_for()
    page.remove_listener("dialog", reject_dialog)
    assert not dialogs, "scheduling needs no confirmation dialog"
    assert page.locator("#posts li.post").count() == 0, "a planned post leaves the open view"
    page.select_option("#post-view", "planned")
    post.locator(".targets li").first.wait_for()
    assert post.locator(".targets").text_content().count("wartet") == 2, "only the chosen accounts"
    assert post.locator(".sent").text_content().startswith("Eingeplant für")
    path = root / posting.POSTS / "SPEC-0904" / "order.json"
    planned = posting.read_order(root, "SPEC-0904")
    assert planned["dueAt"] == "2099-07-01T18:00:00+00:00"
    assert "20:00 Uhr (Deutschland)" in post.locator(".sent").text_content()
    # a planned post shows above every view, soonest first, and has a view and a badge of its own
    page.locator("#posts-planned li").first.wait_for()
    line = page.locator("#posts-planned li").all_text_contents()
    assert len(line) == 1 and line[0].startswith("01.07.2099, 20:00 Uhr · ") and "Threads SnoreDex" in line[0], line
    # Clicking the agenda opens the exact frozen post, even from a different draft filter.
    page.select_option("#post-view", "ready")
    page.locator("#posts-planned button").click()
    assert page.locator("#post-view").input_value() == "planned"
    post.locator(".sent").wait_for()
    assert post.locator(".badge").text_content() == "eingeplant"
    page.select_option("#post-view", "planned")
    post.locator(".badge", has_text="eingeplant").wait_for()
    assert post.count() == 1
    page.select_option("#post-view", "posted")
    assert page.locator("#posts-planned li").count() == 1, "the planned posts stay in sight in every view"
    page.select_option("#post-view", "ready")
    post.first.wait_for(state="detached")
    assert page.locator("#count-posts").is_hidden(), "a planned post is no longer open, nor counted as open"
    partial = json.loads(json.dumps(planned))
    partial["targets"]["ig:snoredex"].update(status="published", permalink="https://www.instagram.com/p/new/")
    partial["targets"]["threads:snoredex"].update(status="failed", error="Versand fehlgeschlagen")
    posting.write_json(path, partial)
    page.select_option("#post-view", "all")
    page.select_option("#post-view", "ready")
    partial_post = post.filter(has_text="Teilweise veröffentlicht")
    partial_post.locator(".badge").wait_for()
    assert partial_post.get_by_role("link", name="Post öffnen").is_visible()
    assert partial_post.get_by_role("button", name="Erneut senden").count() == 1
    posting.write_json(path, planned)
    held = uploader.held = threading.Event()  # the plan is taken back while the page still waits for the accounts
    page.reload()
    page.click("#tab-posts")
    page.select_option("#post-view", "planned")
    page.once("dialog", lambda dialog: dialog.accept())
    post.locator(".cancel").click()
    page.locator("#agenda-empty").wait_for()
    page.select_option("#post-view", "ready")  # taken back, the post is open again
    post.locator(".send").wait_for()
    assert not list((root / ".posts").glob("SPEC-*")), "a plan can be taken back before it goes"
    assert page.locator("#posts-planned li").count() == 0, "nothing planned, the calendar stays available"
    held.set()
    page.wait_for_timeout(1000)
    assert post.locator(".send").is_visible() and not post.locator(".sent").text_content(), \
        "accounts that arrive late never bring back a plan that was taken back"
    page.select_option("#post-view", "posted")
    post.locator(".open-draft button").click()  # a draft that cannot be built says why once opened (#678)
    assert "kein Foto" in page.locator("#posts li.post .todo.error").text_content()
    assert post.locator(".photo").text_content() == "Keine Bildvorschau verfügbar."
    assert post.locator(".open-draft").is_hidden(), "a build error offers no unavailable open action"


def post_planner_checks(page):
    """Berlin calendar days, daily defaults, one visible post, retained edits, swiping and keyboard controls."""
    defaults = page.evaluate("""() => {
      const waiting = (dueAt, status = 'pending') => ({order: {dueAt, targets: {ig: {status}}}});
      return [
        nextPostDay([], new Date('2026-11-30T23:30:00Z')),
        nextPostDay([waiting('2026-11-29T19:00:00Z')], new Date('2026-11-30T10:00:00Z')),
        nextPostDay([waiting('2026-12-31T19:00:00Z')], new Date('2026-11-30T10:00:00Z')),
        nextPostDay([waiting('2028-02-28T19:00:00Z')], new Date('2028-02-01T10:00:00Z')),
        nextPostDay([waiting('2026-03-29T18:00:00Z')], new Date('2026-03-28T10:00:00Z')),
        nextPostDay([waiting('2026-12-31T19:00:00Z', 'failed')], new Date('2026-11-30T10:00:00Z')),
        nextPostDay([waiting('2026-12-07T19:00:00Z'), waiting('2026-12-01T19:00:00Z')], new Date('2026-11-30T10:00:00Z')),
      ];
    }""")
    assert defaults == ["2026-12-01", "2026-11-30", "2027-01-01", "2028-02-29", "2026-03-30", "2026-11-30", "2026-12-08"], defaults
    original = page.evaluate("postPlanner.posts")
    page.evaluate("""() => {
      const first = postPlanner.posts.find(post => post.stage === 'ready');
      const clone = {...first, itemId: 'planner-second', draftSpecimen: 'SPEC-9998'};
      const planned = {...first, itemId: 'planner-planned', draftSpecimen: 'SPEC-9999',
        order: {dueAt: '2099-12-31T23:30:00Z', targets: {'ig:snoredex': {status: 'pending'}}}};
      postPlanner.month = '2100-01';
      listPosts([first, clone, planned]);
    }""")
    assert page.locator("#posts .post").count() == 1 and page.locator("#post-position").text_content() == "1 von 2"
    assert page.locator("#posts input[name=postDay]").input_value() == "2100-01-02"
    day = page.locator('[data-day="2100-01-01"]')
    assert day.get_attribute("class") == "has-post", "the calendar uses the Berlin date at midnight"
    day.click()
    assert day.get_attribute("aria-pressed") == "true" and page.locator("#posts-planned li").count() == 1
    assert day.evaluate("button => button === document.activeElement"), "redrawing keeps calendar focus"
    page.locator('[data-day="2100-01-02"]').click()
    assert page.locator("#agenda-empty").is_visible() and page.locator("#posts-planned li").count() == 0
    page.locator("#agenda-all").click()
    page.locator("#month-prev").click()
    assert page.locator("#calendar-month").text_content() == "Dezember 2099"
    page.locator("#month-next").click()
    assert page.locator("#calendar-month").text_content() == "Januar 2100"
    post = page.locator("#posts .post")
    # Changing time/accounts must not freeze an untouched computed day when another draft is planned.
    post.locator("input[name=postTime]").fill("18:15")
    post.locator("input[name=account]").first.uncheck()
    page.evaluate("""() => {
      const planned = postPlanner.posts.find(post => post.order);
      const added = {...planned, itemId: 'planner-added', order: {...planned.order, dueAt: '2100-01-02T19:00:00Z'}};
      listPosts([...postPlanner.posts, added]);
    }""")
    assert post.locator("input[name=postDay]").input_value() == "2100-01-03", "an untouched date follows the updated plan"
    assert post.locator("input[name=postTime]").input_value() == "18:15"
    assert not post.locator("input[name=account]").first.is_checked()
    post.locator("input[name=postDay]").fill("2100-01-05")
    post.locator("input[name=postTime]").fill("18:15")
    post.locator("input[name=account]").first.uncheck()
    page.locator("#post-next").focus()
    page.keyboard.press("Enter")
    assert page.locator("#post-position").text_content() == "2 von 2" and page.locator("#post-next").is_disabled()
    assert post.locator("input[name=postDay]").input_value() == "2100-01-03"
    post.locator(".photo").evaluate("""photo => {
      const touch = (clientX, clientY) => new Touch({identifier: 1, target: photo, clientX, clientY});
      photo.dispatchEvent(new TouchEvent('touchstart', {touches: [touch(30, 50)]}));
      photo.dispatchEvent(new TouchEvent('touchend', {changedTouches: [touch(180, 55)], cancelable: true}));
    }""")
    assert page.locator("#post-position").text_content() == "1 von 2"
    assert post.locator("input[name=postDay]").input_value() == "2100-01-05"
    assert post.locator("input[name=postTime]").input_value() == "18:15"
    assert not post.locator("input[name=account]").first.is_checked(), "blättern preserves the account choice"
    page.locator("#panel-posts").focus()
    page.keyboard.press("ArrowLeft")
    assert page.locator("#post-position").text_content() == "1 von 2", "no wrap at the first post"
    page.keyboard.press("ArrowRight")
    assert page.locator("#post-position").text_content() == "2 von 2"
    assert post.evaluate("item => item === document.activeElement"), "keyboard browsing keeps focus on the post"
    page.keyboard.press("ArrowRight")
    assert page.locator("#post-position").text_content() == "2 von 2", "no wrap at the last post"
    for selector in (".caption", ".alt", "input[name=postDay]", "input[name=postTime]", "input[name=account]"):
        post.locator(selector).first.focus()
        page.keyboard.press("ArrowLeft")
        assert page.locator("#post-position").text_content() == "2 von 2", "editing never changes the post"
    for selector in ("#post-view", "#month-prev"):
        page.locator(selector).focus()
        page.keyboard.press("ArrowLeft")
        assert page.locator("#post-position").text_content() == "2 von 2", "native controls keep arrow keys"
    page.locator("#panel-posts").focus()
    page.keyboard.press("Shift+ArrowLeft")
    assert page.locator("#post-position").text_content() == "2 von 2"
    page.keyboard.press("ArrowLeft")
    assert page.locator("#post-position").text_content() == "1 von 2"
    assert post.locator("input[name=postDay]").input_value() == "2100-01-05"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "phone layout fits"
    page.set_viewport_size({"width": 1440, "height": 1100})
    image, body = post.locator(".photo").bounding_box(), post.locator(".body").bounding_box()
    assert image["width"] > 400 and body["x"] > image["x"] + image["width"], "large image left, details right"
    footer = page.locator(".version").bounding_box()
    assert abs(footer["y"] + footer["height"] - 1100) < 1, "desktop version line stays at the window bottom"
    page.set_viewport_size({"width": 375, "height": 812})
    post.scroll_into_view_if_needed()
    tabs = page.locator(".tabs").bounding_box()
    assert abs(tabs["y"] + tabs["height"] - 812) < 1, "mobile navigation stays at the window bottom after scrolling"
    published_day_checks(page)
    page.evaluate("""posts => {
      postPlanner.inputs.clear(); postPlanner.day = null; postPlanner.month = null;
      listPosts(posts);
    }""", original)


def published_day_checks(page):
    """A day with a live post is marked apart from planned days; its links open each platform's post."""
    page.evaluate("""() => {
      const first = postPlanner.posts.find(post => post.stage === 'ready');
      const live = {...first, itemId: 'planner-live', stage: 'posted', order: {dueAt: '2100-02-03T18:00:00Z', targets: {
        'ig:snoredex': {status: 'published', permalink: 'https://www.instagram.com/p/live/'},
        'fb_page:1': {status: 'published', permalink: 'https://www.facebook.com/1/posts/2'},
        'threads:snoredex': {status: 'published', permalink: 'https://www.threads.com/@snoredex/post/live'},
        'threads:other': {status: 'published', permalink: 'javascript:alert(1)'},
        'fb_page:2': {status: 'published', permalink: 'https://www.facebook.com/2/posts/3',
                      publishedAt: '2100-02-05T09:00:00Z'},
        'ig:retry': {status: 'processing'}}}};
      const planned = {...first, itemId: 'planner-later', order: {dueAt: '2100-02-04T18:00:00Z',
        targets: {'ig:snoredex': {status: 'pending'}}}};
      postPlanner.month = '2100-02'; postPlanner.day = null;
      listPosts([first, live, planned]);
    }""")
    day, later = page.locator('[data-day="2100-02-03"]'), page.locator('[data-day="2100-02-04"]')
    assert day.get_attribute("class") == "has-post has-published" and later.get_attribute("class") == "has-post"
    assert day.evaluate("b => getComputedStyle(b).backgroundColor") != later.evaluate("b => getComputedStyle(b).backgroundColor")
    assert "Veröffentlicht" in page.locator(".calendar-key").text_content()
    day.click()
    links = page.locator("#posts-planned li.published a")
    assert links.all_text_contents() == ["Instagram", "Facebook", "Threads"], links.all_text_contents()
    assert links.first.get_attribute("href") == "https://www.instagram.com/p/live/"
    assert all(links.nth(i).get_attribute("target") == "_blank"
               and links.nth(i).get_attribute("rel") == "noopener noreferrer" for i in range(3))
    assert page.locator("#posts-planned li").count() == 1 and page.locator("#agenda-empty").is_hidden(),         "the published day shows its live posts once, in place of a planned card"
    retried = page.locator('[data-day="2100-02-05"]')
    assert retried.get_attribute("class") == "has-published", "a retry is dated by when it published"
    retried.click()
    assert page.locator("#posts-planned li.published a").all_text_contents() == ["Facebook"]


def overview_page(page):
    """Views, stage filter, search, counts and statistics come from the same rows."""
    page.click("#tab-uebersicht")
    counts = page.locator("#stage-counts li").all_text_contents()
    assert counts == ["kein eigenes Foto: 0", "hochgeladen, zugeordnet: 2", "verarbeitet: 1", "online: 1",
                      "bereit für Instagram: 1", "Teilweise veröffentlicht: 0", "gepostet: 1"], counts
    page.select_option("#view", "own")
    assert page.locator("#rows li").count() == 4
    page.select_option("#view", "missing")
    assert page.locator("#rows li").count() == 2
    page.select_option("#view", "all")
    page.select_option("#stage", "posted")
    assert page.locator("#rows li .badge").all_text_contents() == ["gepostet"]
    assert page.locator("#rows li a", has_text="Instagram 1").count() == 1
    page.select_option("#stage", "")
    page.fill("#search", "english")
    assert page.locator("#rows li").count() == 1
    page.fill("#search", "")
    page.click("#tab-statistik")
    stats = page.locator("#stats tr").all_text_contents()
    assert stats == ["SpracheDruckemit Owner-Fotoonlinegepostet", "German5431", "English1000"], stats
    page.select_option("#group-by", "set")
    assert page.locator("#stats tr").nth(1).text_content() == "JU6431"


def trash_page(page, job):
    """Delete after confirming, restore, delete again and purge for good; a filed job has no delete."""
    accept = lambda dialog: dialog.accept()
    page.on("dialog", accept)
    page.click("#tab-fotos")
    open_jobs = page.locator("#count-fotos").text_content()
    card = page.locator(f'#jobs li[data-job="{job}"]')
    card.locator(".delete").click()
    card.wait_for(state="detached")
    # the visible photo list shows first and the trash is read after it (#1477): wait for its count
    page.wait_for_function("() => document.querySelector('#count-papierkorb').textContent === '1'", timeout=10000)
    assert open_jobs, "the tabs show what waits"
    page.click("#tab-papierkorb")
    trashed = page.locator(f'#trash li[data-job="{job}"]')
    assert "endgültig gelöscht am" in trashed.locator(".when").text_content()
    trashed.locator(".restore").click()
    card.wait_for(state="attached")
    assert page.locator("#count-papierkorb").is_hidden()
    page.click("#tab-fotos")
    card.locator(".delete").click()
    page.click("#tab-papierkorb")
    trashed.locator(".purge").click()
    trashed.wait_for(state="detached")
    assert page.locator("#trash-status").text_content() == "Der Papierkorb ist leer."
    page.click("#tab-fotos")
    filed = page.locator("#jobs li", has_text="übernommen als SPEC-0902")
    assert filed.count() == 1 and filed.locator(".delete").is_hidden(), "a filed job offers no delete"
    specimen, printing = filed.locator('input[name="specimen"]'), filed.locator('input[name="item"]')
    assert specimen.input_value() == "SPEC-0902" and printing.input_value().startswith("JU 3/64"), \
        "a filed job shows its SPEC and printing"
    specimen.fill("SPEC-0001")
    filed.locator('button[type="submit"]').click()
    filed.locator(".saved.ok").wait_for()
    assert specimen.input_value() == "SPEC-0902", "after saving the form shows what was stored"
    page.remove_listener("dialog", accept)


def camera_jpeg():
    """A phone-like JPEG: GPS, maker and XMP data, an ICC profile, orientation 6 and a second frame."""
    exif = Image.Exif()
    exif.update({271: "TestMaker", 274: 6})
    exif.get_ifd(0x8825).update({1: "N", 2: (10.0, 20.0, 30.0), 3: "E", 4: (10.0, 20.0, 30.0)})
    out, extra = BytesIO(), BytesIO()
    Image.new("RGB", (64, 48), (90, 140, 60)).save(out, "JPEG", exif=exif, icc_profile=b"test-icc",
                                                   xmp=b"<x:xmpmeta>GPSLatitude 10,20</x:xmpmeta>")
    Image.new("L", (8, 8), 128).save(extra, "JPEG")
    return out.getvalue() + extra.getvalue()


def dng_with_preview(preview, compression=7):
    """A DNG whose IFD0 stores the preview as one strip, as an iPhone ProRAW file does."""
    entries = [(254, 4, 1), (259, 3, compression), (273, 4, 74), (279, 4, len(preview))]
    ifd = struct.pack("<H", 5) + b"".join(struct.pack("<HHII", tag, kind, 1, value) for tag, kind, value in entries)
    ifd += struct.pack("<HHI", 50706, 1, 4) + bytes([1, 6, 0, 0]) + bytes(4)
    return b"II*\0" + struct.pack("<I", 8) + ifd + preview


def claiming(photo, width, height):
    """The JPEG with another size in its frame header, as a crafted file claims it."""
    at = photo.index(b"\xff\xc0") + 5
    return photo[:at] + struct.pack(">HH", height, width) + photo[at + 4:]


def dng_claim_checks():
    """The counts in a DNG are the file's claims: they cost no memory beyond the file's own size."""
    head = b"II*\0" + struct.pack("<I", 8)
    values = head + struct.pack("<HHHII", 1, 273, 4, 50_000_000, 8)
    offsets, lengths = struct.pack("<1000I", *[0] * 1000), struct.pack("<1000I", *[9000] * 1000)
    strips = head + struct.pack("<HHHIIHHII", 2, 273, 4, 1000, 34, 279, 4, 1000, 34 + len(offsets)) + offsets + lengths
    for body, error in ((values, struct.error), (strips, ValueError)):
        tracemalloc.start()
        try:
            dng_preview(body)
        except error:
            assert tracemalloc.get_traced_memory()[1] < 1_000_000, "a small file stays small in memory"
        else:
            raise AssertionError("a DNG claiming more than it holds must be refused")
        finally:
            tracemalloc.stop()


def foreign_site_checks(temp):
    """Without an access code, only a name or an origin at home reaches the inbox, never a website's."""
    client = create_app(Path(temp) / "names", hosts=["inbox.example.org"]).test_client()
    for host in ("127.0.0.1:8765", "192.0.2.5:8765", "[::1]:8765", "homelab:8765", "[2606:4700::1]:8765", "nas.fritz.box", "NAS.local",
                 "inbox.example.org"):
        assert client.get("/health", headers={"Host": host}).status_code == 200, host
        same = client.delete("/trash/" + "0" * 64, headers={"Host": host, "Origin": "http://" + host})
        assert same.status_code == 404, host
    for host in ("evil.example", "192.0.2.5.evil.example:8765", "evil.example.", "local.evil.example"):
        assert client.get("/jobs", headers={"Host": host}).status_code == 403, host
    for origin in ("https://evil.example", "http://8.8.8.8", "null", ""):
        refused = client.post("/uploads", data=jpeg((1, 1, 1)), headers={
            "Host": "homelab:8765", "Origin": origin, "Content-Type": "application/octet-stream"})
        assert refused.status_code == 403, origin
    assert not jobs(Path(temp) / "names")


def derive_checks(temp):
    source = camera_jpeg()
    copies = {}
    for name, body in (("photo.dng", dng_with_preview(source)), ("photo.jpg", source)):
        job = Path(temp) / name.replace(".", "-")
        job.mkdir()
        (job / name).write_bytes(body)
        copies[name] = derive(job)[0]
    copy = copies["photo.dng"]
    assert copies["photo.jpg"] == copy, "a DNG preview and the same JPEG derive the same copy"
    with Image.open(BytesIO(source)) as before, Image.open(BytesIO(copy)) as after:
        assert ImageChops.difference(before.convert("RGB"), after.convert("RGB")).getbbox() is None
        assert dict(after.getexif()) == {274: 6} and after.info["icc_profile"] == b"test-icc"
    assert not carries_location(copy) and b"TestMaker" not in copy and b"xmpmeta" not in copy
    assert copy.count(b"\xff\xd8") == 1, "the second frame is dropped"
    flat = Path(temp) / "flat"
    flat.mkdir()
    (flat / "photo.dng").write_bytes(dng_with_preview(source, compression=1))
    try:
        derive(flat)
    except ValueError:
        return
    raise AssertionError("a DNG without a JPEG preview must be refused")


def commit_file(repo, name, text):
    (repo / name).parent.mkdir(parents=True, exist_ok=True)
    (repo / name).write_text(text, encoding="utf-8", newline="\n")
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=test"]
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", name], check=True)
    return subprocess.run([*git, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()


def version_checks(temp):
    """#666: the page and /version name the image's commit and the checkouts; a data commit keeps the
    code current, an inbox-code commit asks for a rebuild, anything unreadable stays unknown."""
    repo = catalogue_repo(Path(temp) / "version-repo", "sha256:none")
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    built = commit_file(repo, "apps/photo_inbox/app.py", "one\n")
    os.environ.update(INBOX_COMMIT=built, INBOX_BUILT_AT="2026-11-25T10:00:00Z")
    try:
        client = create_app(Path(temp) / "version-inbox", repo, published).test_client()
        found = client.get("/version").get_json()
        assert found["code"] == {"commit": built, "date": "2026-11-25T10:00:00Z", "source": "image"}, found
        assert found["data"]["commit"] == built and found["photos"] is None and found["codeChanged"] is False
        page = client.get("/").get_data(as_text=True)
        assert built[:7] in page and "Code aktuell" in page and "Fotos: unbekannt" in page, page
        # #681: the running tools against the accepted ones, in /version and the line
        assert found["tools"] == toolchain.report(), found["tools"]
        assert ("Werkzeuge wie abgenommen" if found["tools"]["matches"] else "Werkzeuge weichen ab") in page
        data = commit_file(repo, "data/printings.json", "{}\n")
        found = client.get("/version").get_json()
        assert found["data"]["commit"] == data and found["codeChanged"] is False, "a data commit needs no rebuild"
        commit_file(repo, "verification/check.py", "two\n")
        assert client.get("/version").get_json()["codeChanged"] is True, "a code commit needs a rebuild"
        assert "neu bauen" in client.get("/").get_data(as_text=True)
        os.environ.update(INBOX_COMMIT="0" * 40, INBOX_BUILT_AT="")
        assert client.get("/version").get_json()["code"]["commit"] == built, "the code is read once at start"
        unknown = create_app(Path(temp) / "version-inbox", repo, published).test_client()
        assert unknown.get("/version").get_json()["codeChanged"] is None, "an unknown commit is unknown"
        page = unknown.get("/")
        assert page.status_code == 200 and "0000000</a>" in page.get_data(as_text=True), "no build date is no error"
    finally:
        os.environ.pop("INBOX_COMMIT", None)
        os.environ.pop("INBOX_BUILT_AT", None)
    assert create_app(Path(temp) / "version-inbox").test_client().get("/version").get_json()["code"]["source"] == "checkout"


def sync_page_checks(temp):
    """#1799: a hanging sync shows on every tab and in the version line; /version names no path or address."""
    repo = catalogue_repo(Path(temp) / "sync-repo", "sha256:none")
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    built = commit_file(repo, "apps/photo_inbox/app.py", "one\n")
    status, now = Path(temp) / "sync-status", int(time.time())
    fine = f"{now} {now} - 0 - 0"

    def write(data, photos=fine):
        status.write_text(f"seconds 600\nsnoredex-data {data}\nsnoredex-photos {photos}\n", encoding="utf-8")

    with patch.dict(os.environ, INBOX_COMMIT=built):
        app = create_app(Path(temp) / "sync-inbox", repo, published, sync=status)
    client = app.test_client()
    page = client.get("/").get_data(as_text=True)
    assert "Sync unbekannt" in page and "Sync aktuell" not in page and "Code aktuell" not in page, "no status yet is not in order"
    write(fine)
    page = client.get("/").get_data(as_text=True)
    assert "Sync aktuell" in page and "Code aktuell" in page and "Sync unbekannt" not in page
    write(f"{now} 1 {now - 700} 2 changed 1")
    page = client.get("/").get_data(as_text=True)
    assert "Sync hängt" in page and "Code nicht prüfbar" in page and "Code aktuell" not in page, page
    write(fine, f"{now} 1 {now - 700} 2 changed 1")
    page = client.get("/").get_data(as_text=True)
    assert "Sync hängt" in page and "Code aktuell" not in page and "Code nicht prüfbar" not in page, \
        "a hanging photo archive says nothing about the code"
    write(f"{now} 1 {now - 700} 2 changed 1")
    answer = client.get("/version").get_data(as_text=True)
    assert str(temp) not in answer and json.loads(answer)["sync"]["state"] == "stuck", answer
    assert client.get("/health").status_code == 200, "a hanging sync leaves the inbox usable"
    server = create_server(app, host="127.0.0.1", port=0)
    threading.Thread(target=server.run, daemon=True).start()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 390, "height": 844}, timezone_id="Europe/Berlin")
            sync_page_views(page, f"http://127.0.0.1:{server.effective_port}/", write, now)
            browser.close()
    finally:
        server.close()


def sync_page_views(page, url, write, now):
    fine, alert = f"{now} {now} - 0 - 0", page.locator("#sync-alert")
    returned = "document.dispatchEvent(new Event('visibilitychange'))"
    page.goto(url)
    text = alert.text_content()
    assert re.fullmatch(r"Katalog wird seit (gestern, )?\d\d:\d\d nicht aktualisiert: veränderte Dateien im Checkout\.", text), text
    assert alert.get_attribute("role") == "status"
    for tab in page.locator('[role="tab"]').all():
        tab.click()
        assert alert.is_visible(), tab.get_attribute("id")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), tab.get_attribute("id")
    write(f"{now} 1 {now - 3 * 86400} 9 branch 0", f"{now} {now} - 0 - 3")
    page.evaluate(returned)
    wait_until(alert, "alert => alert.childElementCount === 2", "both checkouts warn")
    lines = alert.locator("p").all_text_contents()
    assert re.match(r"Katalog wird seit \d+\. \S+, \d\d:\d\d nicht", lines[0]), lines
    assert lines[1] == "Foto-Archiv-Checkout enthält 3 veränderte Dateien. Der Sync kann daran scheitern.", lines
    write(fine)
    page.evaluate(returned)
    wait_until(alert, "alert => alert.childElementCount === 0", "the warning goes without a restart")
    assert alert.evaluate("alert => getComputedStyle(alert).display") == "block", "the empty live region stays known"
    assert alert.bounding_box()["height"] == 0 and "Sync aktuell" in page.locator("#version").text_content()
    write(f"{now - 9000} {now - 9000} - 0 - 0")
    page.evaluate(returned)
    wait_until(alert, "alert => alert.childElementCount === 1", "a stopped sync is reported")
    assert re.match(r"Der Sync meldet sich seit .+ nicht\.", alert.text_content()), alert.text_content()


def main():
    refuses_checkout()
    with TemporaryDirectory() as temp:
        version_checks(temp)
        sync_page_checks(temp)
    with TemporaryDirectory() as temp:
        derive_checks(temp)
        dng_claim_checks()
        foreign_site_checks(temp)
        root = Path(temp) / "inbox"
        photo, digest = api_checks(root)
        repo, filed = overview_checks(root, temp)
        broken_record_checks(temp)
        guard_checks(Path(temp) / "guard", catalogue_repo(Path(temp) / "guard-repo", "sha256:none"))
        concurrent_edit_checks(Path(temp) / "edits", catalogue_repo(Path(temp) / "edits-repo", "sha256:none"))
        stale_number_checks(Path(temp) / "stale", catalogue_repo(Path(temp) / "stale-repo", "sha256:none"))
        trash_checks(root, create_app(root, repo, published).test_client(), digest, filed)
        corner_checks(Path(temp) / "corners", catalogue_repo(Path(temp) / "corners-repo", "sha256:none"))
        command = posts_checks(root, repo, temp)
        names = ("again.dng", "new.jpeg", "notes.txt", "new.jpg")  # an iPhone can name a DNG .jpeg
        bodies = (photo, dng_with_preview(jpeg((5, 6, 7), size=(48, 64))), b"not a photo", jpeg((9, 9, 9)))
        files = []
        for name, body in zip(names, bodies):
            files.append(Path(temp) / name)
            files[-1].write_bytes(body)
        browser_checks(root, files, repo, command, Path(temp))
        posting_checks(root, repo, temp, command)
        with TemporaryDirectory() as started:  # the service as deployed: uploader and its queue thread
            create_app(Path(started) / "data", repo, published, uploader=FakeUploader())
        queue_checks(temp)
        batch_retry_endpoint(temp)
        swap_checks(temp)
        runs_checks(temp)
        permalink_checks(temp)
    print("photo inbox: all checks passed")


if __name__ == "__main__":
    main()

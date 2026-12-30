"""Checks for the inbox intake script (#656): a job filed without an agent, claiming identity only.

    python apps/photo_inbox/test_intake.py [--photos ../snoredex-photos]

With a photo-archive checkout it also rebuilds SPEC-1125's gallery and preview from its
archived photograph and approved corners. The gallery matches byte for byte and the preview
in dimensions and ICC profile.
"""

from io import BytesIO
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image, ImageDraw

from derive import carries_location
import intake
import card_pages  # noqa: E402  (intake puts scripts/ on the path)
from intake import Refused
import runner

sys.path.insert(0, str(intake.ROOT / "scripts"))
import check  # noqa: E402
import regen  # noqa: E402

CORNERS = [[300, 400], [1380, 410], [1370, 1910], [310, 1900]]


def phone_jpeg():
    """A portrait phone photo stored sideways (orientation 6) with GPS, a light card on a dark wall."""
    upright = Image.new("RGB", (1700, 2300), (20, 20, 24))
    ImageDraw.Draw(upright).polygon([tuple(p) for p in CORNERS], fill=(225, 205, 60))
    stored = upright.transpose(Image.Transpose.ROTATE_90)
    exif = Image.Exif()
    exif[274] = 6
    exif.get_ifd(0x8825).update({1: "N", 2: (10.0, 20.0, 30.0), 3: "E", 4: (10.0, 20.0, 30.0)})
    out = BytesIO()
    stored.save(out, "JPEG", exif=exif, quality=92)
    return out.getvalue()


def make_job(folder, item_id, corners=CORNERS, photo=None):
    folder.mkdir(parents=True)
    (folder / "photo.jpg").write_bytes(photo or phone_jpeg())
    job = {"id": "f" * 64, "file": "photo.jpg", "ownPhoto": True, "specimenHint": None, "note": "private words",
           "receivedAt": "2026-11-25T10:00:00+00:00", "describedAt": "2026-11-25T10:05:00+00:00",
           "itemId": item_id, **({"corners": corners} if corners else {})}
    (folder / "job.json").write_text(json.dumps(job), encoding="utf-8", newline="\n")
    return folder


def items(data):
    """An active verified printing never shared, so without a short link, whose image is not an owner photo,
    and one whose image is."""
    shared = {row["itemId"] for row in data["social"]["shares"]}
    active = [p for p in data["printings"]["printings"] if p["active"] and p["itemKind"] == "verified-printing"]
    plain = next(p for p in active if not intake.owner_image(data, p) and p.get("imageAssetId")
                 and p.get("sourcePrintingId") and p["itemId"] not in shared)
    owned = next(p for p in active if intake.owner_image(data, p))
    return plain["itemId"], owned["itemId"]


def checked(files):
    """The changed documents pass every check.py rule, read as check.py reads them."""
    model = check.load()
    for name in check.FILES:
        path = f"data/{name}.json"
        if path in files:
            model[name] = json.loads(files[path])
            model["raw"][name] = files[path].encode("utf-8")
    for key, name in check.SIDE_FILES.items():
        path = f"data/{name}.json"
        if path in files:
            model[key] = model["side"][key] = json.loads(files[path])
            model["side_raw"][name] = files[path].encode("utf-8")
    assert b"private words" not in files["data/specimens.json"].encode(), "the inbox note stays private"
    specimens = json.loads(files["data/specimens.json"])["specimens"]
    model["specimens"] = {row["specimenId"]: row for row in specimens}
    model["photographs"] = {check.PHOTO_DIR + row["photograph"]: row.get("photographSha256")
                            for row in specimens if row.get("photograph")}
    changed = {name: content is not None for name, content in files.items() if name.startswith("images/")}
    for known in ("files", "derivatives"):  # what the intake writes and takes away, without touching the disk
        model[known] = {name for name in model[known] if changed.get(name, True)} | {n for n, new in changed.items() if new}
    fired = check.fired(model)
    assert not fired, fired


def choose(folder, decision, specimen):
    """The owner's choice in the inbox for a printing that already shows an owner photo."""
    path = folder / "job.json"
    job = json.loads(path.read_text(encoding="utf-8"))
    job["ownerPhoto"] = {"decision": decision, "specimen": specimen, "decidedAt": "2026-12-11T10:00:00+00:00"}
    path.write_text(json.dumps(job), encoding="utf-8", newline="\n")


def replace_checks(temp, owned, kept):
    """The owner chose to replace the printing's owner photo: the new one becomes its image and, while the
    old one is not posted, its draft; the short link stays the printing's."""
    folder = make_job(temp / "replace", owned)
    choose(folder, "replace", kept)
    job_record, corners, data, facts, archive, summary = intake.plan(intake.ROOT, folder, temp)
    before = next((dict(r) for r in data["social"]["shares"] if r["itemId"] == owned), None)
    files, still, replaced = intake.changes(data, "SPEC-9999", job_record, corners, facts, summary, archive)
    assert still is None and replaced == kept, (still, replaced)
    gallery = [g for g in json.loads(files["data/images.json"])["galleryImages"] if g["itemId"] == owned]
    assert [g["recipe"] for g in gallery] == ["intake-spec-9999"], "the new photo is the printing's image"
    row = next(r for r in json.loads(files["data/social.json"])["shares"] if r["itemId"] == owned)
    if before and before["instagramPosts"]:
        assert row == before, "a posted card keeps its post's photo"
    else:
        assert row["specimenId"] == "SPEC-9999" and row["postCorners"] == CORNERS, row
        assert row.get("shortAlias") == (before or {}).get("shortAlias"), "the short link stays the printing's"
    assert intake.outcome("b", "SPEC-9999", owned, still, replaced)["replaces"] == kept
    checked(files)
    unlinked = intake.model(intake.ROOT)  # published by the inbox, its permalinks not yet in the data
    shares = unlinked["social"]["shares"]
    shares[:] = [r for r in shares if r["itemId"] != owned] + [
        {"itemId": owned, "specimenId": kept, "instagramPosts": [], "shortAlias": "sd"}]
    order = temp / ".posts" / kept / "order.json"
    order.parent.mkdir(parents=True)
    states = {"published": True, "processing": True, "pending": False}
    for status, posted in states.items():
        order.write_text(json.dumps({"itemId": owned, "targets": {"ig:1": {"status": status}}}), encoding="utf-8",
                         newline="\n")
        assert intake.already_posted(unlinked, owned, folder) is posted, status
    order.write_text(json.dumps({"itemId": "item-before", "targets": {"ig:1": {"status": "published"}}}),
                     encoding="utf-8", newline="\n")
    assert not intake.already_posted(unlinked, owned, folder), "posted for the printing the photo showed before"
    shutil.rmtree(temp / ".posts")
    facts = intake.printing_facts(unlinked, owned)
    files, _, _ = intake.changes(unlinked, "SPEC-9999", job_record, corners, facts, summary, archive, posted=True)
    assert next(r for r in json.loads(files["data/social.json"])["shares"] if r["itemId"] == owned)["specimenId"] == kept, \
        "a published post is never offered again with the new photo"


def filing_checks(temp):
    data = intake.model(intake.ROOT)
    plain, owned = items(data)
    job = make_job(temp / "job", plain)
    job_record, corners, data, facts, archive, summary = intake.plan(intake.ROOT, job, temp)
    assert not carries_location(archive), "the archive copy carries no GPS"
    files, kept, _ = intake.changes(data, "SPEC-9999", job_record, corners, facts, summary, archive)
    assert kept is None and {"data/images.json", "data/social.json", "images/previews/SPEC-9999.webp"} <= set(files)
    assert sum(name.startswith("images/thumbs/") and data is not None for name, data in files.items()) == 1
    record = json.loads(files["data/specimens.json"])["specimens"][-1]
    observation = record["physicalObservation"]
    assert observation["ownerAttestedFields"] == ["identity"] and set(observation) == {
        "ownerAttestedFields", "ownerAttestedAt", "basis"}, "identity only: nothing read, nothing copied"
    assert record["recordedAt"] == observation["ownerAttestedAt"] == "2026-11-25", "the assignment's date"
    assert "tone-matched to" in record["inspectedFrom"] and "photograph is unchanged" in record["inspectedFrom"]
    assert record["photographSha256"] == f"sha256:{summary['sha256']}" and record["citedBy"] == [
        facts["item"]["sourcePrintingId"]]
    claims = json.loads(files["data/claims.json"])
    source = next(r for r in claims["sourcePrintings"] if r["sourcePrintingId"] == facts["item"]["sourcePrintingId"])
    assert source["sources"][0]["providerId"] == "owner-attestation" and source["sources"][0]["source"][
        "sourceRef"] == "specimen:SPEC-9999"
    social = json.loads(files["data/social.json"])["shares"]
    row = next(r for r in social if r["itemId"] == plain)
    assert {key: row[key] for key in ("specimenId", "instagramPosts", "postCorners")} == {
        "specimenId": "SPEC-9999", "instagramPosts": [], "postCorners": CORNERS}
    assert len(row["toneTarget"]) == 3 and row["toneTarget"] == [round(v, 4) for v in row["toneTarget"]], row
    card_pages.checked_tone(row["toneTarget"], plain)
    for bad in ([0.9, 0.1, 0.2], [0, 1], [0, 1.5, 0.2], ["0", 1, 0.2]):
        try:
            card_pages.checked_tone(bad, plain)
        except ValueError:
            continue
        raise AssertionError(f"tone target {bad} passed")
    gallery = [g for g in json.loads(files["data/images.json"])["galleryImages"] if g["itemId"] == plain]
    assert len(gallery) == 1 and gallery[0]["recipe"] == "intake-spec-9999", "the owner photo replaces the image"
    widths = [image["width"] for image in gallery[0]["images"]]
    assert widths[:2] == [240, 480] and 600 <= widths[2] <= 1200, widths
    checked(files)

    owned_job = make_job(temp / "owned", owned)
    try:
        intake.plan(intake.ROOT, owned_job, temp)
    except intake.Refused as error:
        assert "ersetzen oder nur als Beleg" in str(error), error
    else:
        raise AssertionError("a second owner photo of a printing waits for the owner's choice")
    kept = intake.owner_image(intake.model(intake.ROOT), next(
        p for p in intake.model(intake.ROOT)["printings"]["printings"] if p["itemId"] == owned))
    choose(owned_job, "replace", "SPEC-0001")
    try:
        intake.plan(intake.ROOT, owned_job, temp)
    except intake.Refused:
        pass
    else:
        raise AssertionError("a choice made against another photo does not hold")
    replace_checks(temp, owned, kept)
    choose(owned_job, "keep", kept)
    job_record, corners, data, facts, archive, summary = intake.plan(intake.ROOT, owned_job, temp)
    files, kept, replaced = intake.changes(data, "SPEC-9999", job_record, corners, facts, summary, archive)
    assert kept and replaced is None and "data/images.json" not in files, "kept as the owner chose"
    assert "data/social.json" not in files, "a further piece of evidence opens no share row (D03, #675)"
    checked(files)
    # what the run takes from intake.py (#675): a further piece of evidence ends after the merge
    state = {}
    runner.filed(state, json.loads(json.dumps(intake.outcome("intake/SPEC-9999", "SPEC-9999", owned, kept))),
                 sorted(files))
    assert state == {"specimen": "SPEC-9999", "keeps": kept, "replaces": None, "publish": True}, state
    runner.filed(state, intake.outcome("intake/SPEC-9999", "SPEC-9999", plain, None), ["data/social.json"])
    assert state["keeps"] is None and state["publish"] is True, "a first owner photo goes on to its draft"

    data = intake.model(intake.ROOT)
    source_first = next(p for p in data["printings"]["printings"] if p["active"] and not p.get("sourcePrintingId")
                        and p["itemKind"] == "verified-printing")
    job_record, corners, data, facts, archive, summary = intake.plan(
        intake.ROOT, make_job(temp / "source-first", source_first["itemId"]), temp)
    files, _, _ = intake.changes(data, "SPEC-9999", job_record, corners, facts, summary, archive)
    key = next(r.removeprefix("CLAIM:source-first:") for r in source_first["sourceClaimRefs"]
               if r.startswith("CLAIM:source-first:"))
    item = next(p for p in json.loads(files["data/printings.json"])["printings"] if p["itemId"] == source_first["itemId"])
    record = json.loads(files["data/specimens.json"])["specimens"][-1]
    assert record["citedBy"] == [key] and "CLAIM:specimen:SPEC-9999" in item["sourceClaimRefs"], \
        "a source-first printing names the specimen among its own claims"
    assert "data/claims.json" not in files
    checked(files)


def refusal_checks(temp, photos):
    data = intake.model(intake.ROOT)
    plain, _ = items(data)
    cases = {"Druck": make_job(temp / "no-item", None), "Kartenecken sind noch": make_job(temp / "no-corners", plain,
                                                                                       corners=[]),
             "ungültig": make_job(temp / "bad-corners", plain, corners=[[1, 2]] * 3)}
    for reason, folder in cases.items():
        try:
            intake.plan(intake.ROOT, folder, temp)
        except Refused as error:
            assert reason in str(error), (reason, str(error))
        else:
            raise AssertionError(f"not refused: {reason}")
    if photos:
        filed = (photos / intake.PHOTO_DIR / "SPEC-1125.jpg").read_bytes()
        try:
            intake.plan(intake.ROOT, make_job(temp / "again", plain, photo=filed), temp)
        except Refused as error:
            assert "SPEC-1125" in str(error), "the same bytes reuse their SPEC"
        else:
            raise AssertionError("a filed photo was filed again")


def orphan_checks(temp):
    """A copy an interrupted run pushed is found again by its bytes, not filed a second time."""
    data = intake.model(intake.ROOT)
    archive = temp / "archive" / intake.PHOTO_DIR
    archive.mkdir(parents=True)
    (archive / "SPEC-9998.jpg").write_bytes(b"pushed, never recorded")
    (archive / "SPEC-1125.jpg").write_bytes(b"pushed, never recorded")  # named by a record: not an orphan
    digest = intake.sha256(b"pushed, never recorded").hexdigest()
    assert intake.orphan(data, temp / "archive", digest) == "SPEC-9998"
    assert intake.orphan(data, temp / "archive", "0" * 64) is None


def race_checks(temp):
    """Two intakes at once: the one whose push the archive refuses takes the next free number."""
    git = lambda cwd, *args: intake.git(cwd, *args)
    remote, ours, theirs = temp / "remote.git", temp / "ours", temp / "theirs"
    git(temp, "init", "-q", "--bare", "-b", "main", str(remote))
    seed = temp / "seed"
    git(temp, "clone", "-q", str(remote), str(seed))
    (seed / intake.PHOTO_DIR).mkdir(parents=True)
    (seed / intake.PHOTO_DIR / "README").write_text("archive\n", encoding="utf-8", newline="\n")
    git(seed, "add", "-A")
    git(seed, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "seed")
    git(seed, "push", "-q", "origin", "HEAD:main")
    for clone in (ours, theirs):
        git(temp, "clone", "-q", "-b", "main", str(remote), str(clone))
        git(clone, "config", "user.name", "t")
        git(clone, "config", "user.email", "t@t")
    # main as this checkout's register has it: free_number counts the specimens of origin/main
    upstream, root = temp / "main", temp / "data"
    (upstream / "data").mkdir(parents=True)
    (upstream / "data/specimens.json").write_bytes((intake.ROOT / "data/specimens.json").read_bytes())
    git(upstream, "init", "-q", "-b", "main")
    git(upstream, "add", "-A")
    git(upstream, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "main")
    git(temp, "clone", "-q", str(upstream), str(root))
    first = intake.free_number(root, ours)
    (theirs / intake.PHOTO_DIR / f"{first}.jpg").write_bytes(b"another intake")
    git(theirs, "add", "-A")
    git(theirs, "commit", "-q", "-m", "another intake")
    git(theirs, "push", "-q")
    data = intake.model(intake.ROOT)
    git_pull = intake.git

    def stale_pull(cwd, *args, check=True):  # ours pulls before the other intake pushes
        if args[:1] == ("pull",) and not hasattr(stale_pull, "done"):
            stale_pull.done = True
            return git_pull(cwd, "status", check=check)
        return git_pull(cwd, *args, check=check)
    intake.git = stale_pull
    try:
        got = intake.reserve(root, ours, b"our photo", intake.sha256(b"our photo").hexdigest(), data)
    finally:
        intake.git = git_pull
    number = int(first.removeprefix("SPEC-"))
    assert got == f"SPEC-{number + 1:04d}", (first, got)
    files = sorted(p.name for p in (ours / intake.PHOTO_DIR).iterdir())
    assert files == ["README", f"{first}.jpg", f"{got}.jpg"] and (ours / intake.PHOTO_DIR / f"{first}.jpg").read_bytes() \
        == b"another intake", "the other intake's photo stays untouched"

    assert intake.reserve(root, ours, b"our photo", intake.sha256(b"our photo").hexdigest(),
                          data, expected=got) == got
    try:
        intake.reserve(root, ours, b"our photo", intake.sha256(b"our photo").hexdigest(),
                       data, expected=first)
    except Refused as error:
        assert first in str(error)
    else:
        raise AssertionError("a different orphan was used in place of the frozen SPEC")
    assert len(list((ours / intake.PHOTO_DIR).iterdir())) == 3

    (ours / "unrelated.txt").write_text("someone's work\n", encoding="utf-8", newline="\n")
    try:
        intake.reserve(root, ours, b"next photo", intake.sha256(b"next photo").hexdigest(), data)
    except Refused as error:
        assert "ungesicherte" in str(error)
    else:
        raise AssertionError("a dirty photo checkout was used")
    assert (ours / "unrelated.txt").read_text(encoding="utf-8") == "someone's work\n", "nothing in it is touched"
    (ours / "unrelated.txt").unlink()

    git(ours, "remote", "set-url", "--push", "origin", str(temp / "missing.git"))  # e.g. no write access
    try:
        intake.reserve(root, ours, b"next photo", intake.sha256(b"next photo").hexdigest(), data)
    except intake.Unreached as error:  # exit 3: the runner retries it as an outage
        assert "abgelehnt" in str(error), "a refused push says why, not that another intake was faster"
    else:
        raise AssertionError("a refused push was taken as reserved")
    assert git(ours, "status", "--porcelain").stdout == "" and len(list((ours / intake.PHOTO_DIR).iterdir())) == 3


def batch_mode(temp):
    repo = temp / "data"
    repo.mkdir(parents=True)
    intake.git(repo, "init", "-q", "-b", "main")
    intake.git(repo, "config", "user.name", "tester")
    intake.git(repo, "config", "user.email", "t@t")
    intake.git(repo, "commit", "-q", "--allow-empty", "-m", "base")
    branch = "intake/night-" + "a" * 32
    intake.git(repo, "switch", "-q", "-c", branch)
    job = {"itemId": "item"}
    # a source-first printing: the commit names it by its key, never as None (SPEC-1211 to SPEC-1229 did)
    facts = {"item": {"sourcePrintingId": None}, "cites": "source-first-key", "language": "English",
             "setCode": "SSH", "number": "140"}
    with (patch.object(intake, "ROOT", repo), patch.object(intake, "gate") as gate,
          patch.object(intake, "plan", return_value=(job, [], {"social": {"shares": []}}, facts, b"image", {"sha256": "hash"})),
          patch.object(intake, "reserve", side_effect=["SPEC-0001", "SPEC-0002"]) as reserve,
          patch.object(intake, "changes", side_effect=[({"one.txt": "one"}, None, None), ({"two.txt": "two"}, None, None)])):
        for n in (1, 2):
            result = temp / f"result-{n}.json"
            assert intake.main(["job", "--photos", "photos", "--batch", "--result", str(result),
                                "--expected-specimen", f"SPEC-{n:04d}"]) == 0
            outcome = json.loads(result.read_text())
            assert outcome["branch"] == branch and outcome["specimen"] == f"SPEC-{n:04d}"
        gate.assert_not_called()
        assert [call.args[-1] for call in reserve.call_args_list] == ["SPEC-0001", "SPEC-0002"]
    assert intake.git(repo, "branch", "--show-current").stdout.strip() == branch
    assert len(intake.git(repo, "log", "--format=%s", "main..HEAD").stdout.splitlines()) == 2
    assert "assignment to source-first-key;" in intake.git(repo, "log", "-1", "--format=%B").stdout


def gate_checks(temp):
    """#677: intake checks the model once, through regen.py, together with the photo archive; an invalid
    model row or an archive copy with another SHA-256 stops it, and regen.py's own runs stay as they were."""
    calls = []

    class Done:
        def __init__(self, code, out=""):
            self.returncode, self.stdout, self.stderr = code, out, ""

    intake.gate(intake.ROOT, temp / "photos", run=lambda command, **_: calls.append(command) or Done(0))
    assert [command[1:] for command in calls] == [["scripts/regen.py", "--photos", str(temp / "photos"),
                                                 "--base", "origin/main"]], calls
    failed = ("=== scripts/check.py --photos P\nFAIL originals in P match their SHA-256 and carry no GPS: 1 of 1\n"
              "regen.py: FAILED at scripts/check.py --photos P\n")
    try:
        intake.gate(intake.ROOT, temp / "photos", run=lambda command, **_: Done(1, failed))
    except Refused as error:
        assert str(error) == ("scripts/check.py --photos P schlägt fehl: FAIL originals in P match their SHA-256 "
                              "and carry no GPS: 1 of 1"), str(error)
    else:
        raise AssertionError("a failing gate filed the job")
    assert regen.step_command(("scripts/check.py",), Path("P")) == ["scripts/check.py", "--photos", "P"]
    assert regen.step_command(("scripts/check.py",), None) == ["scripts/check.py"], "no archive, no --photos"
    assert regen.step_command(("scripts/build.py",), Path("P")) == ["scripts/build.py"]
    # what the single model check finds: an archive copy with another SHA-256, and an invalid row
    copy = temp / "photos" / check.PHOTO_DIR / "SPEC-9999.jpg"
    copy.parent.mkdir(parents=True)
    copy.write_bytes(b"another photo")
    _, problems, _ = check.photo_problems(temp / "photos", {f"{check.PHOTO_DIR}SPEC-9999.jpg": "sha256:" + "0" * 64})
    assert problems == [f"{check.PHOTO_DIR}SPEC-9999.jpg: SHA-256 differs"], problems
    data = intake.model(intake.ROOT)
    plain, _ = items(data)
    job_record, corners, data, facts, archive, summary = intake.plan(intake.ROOT, make_job(temp / "job", plain), temp)
    files, _, _ = intake.changes(data, "SPEC-9999", job_record, corners, facts, summary, archive)
    register = json.loads(files["data/specimens.json"])
    del register["specimens"][-1]["photographSha256"]
    files["data/specimens.json"] = json.dumps(register)
    try:
        checked(files)
    except AssertionError:
        pass
    else:
        raise AssertionError("a specimen row without its SHA-256 passed the model check")


def encoder_checks():
    """#680: intake and the gallery workflow encode a card face with one encoder, so the same photo gives
    the same bytes either way, at 240, 480 and up to 1200 px and a 360 px preview that keeps
    the source's ICC profile."""
    from PIL import Image

    import gallery_prepare

    icc = Image.open(intake.ROOT / "images/previews/SPEC-1125.webp").info["icc_profile"]  # fixed bytes
    upright = Image.new("RGB", (1700, 2300), (20, 20, 24))  # the size CORNERS are measured in
    ImageDraw.Draw(upright).polygon([tuple(p) for p in CORNERS], fill=(225, 205, 60))
    ImageDraw.Draw(upright).ellipse((600, 900, 1000, 1300), fill=(30, 90, 200))
    out = BytesIO()
    upright.save(out, "JPEG", quality=92, icc_profile=icc)
    renditions, preview = intake.faces(out.getvalue(), CORNERS)
    # the gallery path as render() takes it: the upright source, white under alpha, the same face
    with Image.open(BytesIO(out.getvalue())) as image:
        rgba = image.convert("RGBA")
        rgb = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba).convert("RGB")
        face, _ = gallery_prepare.extract(rgb, [tuple(pair) for pair in CORNERS])
        source_icc = image.info["icc_profile"]
    gallery = gallery_prepare.webp_renditions(face)
    assert list(renditions.values()) == [data for data, _ in gallery], "the same WebP bytes on both paths"
    assert preview == gallery_prepare.webp_preview(face, source_icc)[0], "the same preview on both paths"
    assert list(renditions) == [240, 480, min(1200, face.width)], list(renditions)
    with Image.open(BytesIO(preview)) as image:
        assert (image.format, image.width) == ("WEBP", 360) and image.info["icc_profile"] == icc
    tiny = Image.new("RGB", (200, 280), "white")
    preview, dimensions = gallery_prepare.webp_preview(tiny, None)
    with Image.open(BytesIO(preview)) as image:
        assert image.size == dimensions == (200, 280), "a preview must never enlarge a small original"


def tone_checks():
    """2026-12-10, variant B: a hazy, pale face is stretched to the render's levels and gains saturation;
    without a target the face is untouched (the gallery-workflow parity above)."""
    from PIL import Image

    from gallery_prepare import RENDER_TONE, render_tone, tone, tone_target

    hazy = Image.new("RGB", (630, 880), (150, 140, 120))
    ImageDraw.Draw(hazy).rectangle((100, 100, 530, 500), fill=(200, 170, 110))
    ImageDraw.Draw(hazy).rectangle((100, 600, 530, 780), fill=(70, 75, 90))
    before = tone_target(hazy)
    after = tone_target(tone(hazy, RENDER_TONE))
    assert after[0] < before[0] and after[1] > before[1], (before, after)
    assert after[2] > before[2] * 1.1, ("saturation rises", before, after)
    data = intake.model(intake.ROOT)
    rendered = next(g["itemId"] for g in data["images"]["galleryImages"] if g.get("mediaKind") == "render")
    target, towards = render_tone(data["images"]["galleryImages"], rendered, intake.ROOT)
    assert towards.startswith("the printing's render images/gallery/") and 0 <= target[0] < target[1] <= 1
    assert render_tone(data["images"]["galleryImages"], "item-none", intake.ROOT) == (RENDER_TONE,
                                                                 "the median of the gallery's renders")


def reproduction_checks(photos):
    """The archived original and approved corners give the retained gallery bytes and a preview of the same shape."""
    data = intake.model(intake.ROOT)
    row = next(g for g in data["images"]["galleryImages"] if g["recipe"] == "intake-spec-1125")
    corners = next(r["postCorners"] for r in data["social"]["shares"] if r["specimenId"] == "SPEC-1125")
    specimen = next(s for s in data["specimens"]["specimens"] if s["specimenId"] == "SPEC-1125")
    original = (photos / intake.PHOTO_DIR / specimen["photograph"]).read_bytes()
    assert "sha256:" + intake.sha256(original).hexdigest() == specimen["photographSha256"]
    renditions, preview = intake.faces(original, corners)
    assert ["sha256:" + intake.sha256(d).hexdigest() for d in renditions.values()] == [i["sha256"] for i in row["images"]]
    with Image.open(BytesIO(preview)) as made, Image.open(intake.ROOT / "images/previews/SPEC-1125.webp") as retained:
        assert (made.size, made.info["icc_profile"]) == (retained.size, retained.info["icc_profile"])


def delivery_history_guard():
    facts = {"language": "English", "setCode": "TEST", "number": "1", "cites": "printing"}
    done = type("Done", (), {"returncode": 1, "stdout": "history rejected", "stderr": ""})()
    with patch.object(intake, "git") as commands, patch.object(intake.subprocess, "run", return_value=done):
        try:
            intake.deliver(Path("unused"), "SPEC-0001", facts, None, True)
        except Refused as error:
            assert "history rejected" in str(error)
        else:
            raise AssertionError("a rejected commit was pushed")
        assert all("push" not in call.args for call in commands.call_args_list)


def main():
    delivery_history_guard()
    photos = Path(sys.argv[sys.argv.index("--photos") + 1]) if "--photos" in sys.argv else None
    with TemporaryDirectory() as temp:
        temp = Path(temp)
        filing_checks(temp / "filing")
        refusal_checks(temp / "refusals", photos)
        orphan_checks(temp / "orphans")
        (temp / "race").mkdir()
        race_checks(temp / "race")
        gate_checks(temp / "gate")
        batch_mode(temp / "batch")
    encoder_checks()
    tone_checks()
    if photos:
        reproduction_checks(photos)
    print("intake: all checks passed" + ("" if photos else " (without the photo archive)"))


if __name__ == "__main__":
    main()

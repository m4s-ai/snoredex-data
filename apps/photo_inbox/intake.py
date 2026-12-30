"""File one described photo-inbox job as an owner specimen, without an agent and without an AI service (#656).

The owner's assignment of the photo to a printing in the inbox is an owner attestation of that
printing's identity (owner decision, 2026-11-24, #654). The record claims that identity and nothing
read from the face: no finish, edition or marking is copied from the printing or read from the photo.

    python apps/photo_inbox/intake.py I:\\<job> --photos ../snoredex-photos [--pr]

Steps: refuse a job without printing or approved card corners; derive the archive copy (derive.py);
reuse a SPEC whose archived bytes are the same; else take the next free SPEC after the catalogue on
origin/main and the photo archive, and push the copy to the photo archive, which reserves the number
(a copy pushed by an interrupted run is found again by its bytes and reused); then write the specimen,
its citation, preview, gallery images and share row on a new branch, run regen.py --photos (one model
check, with the photo archive), and commit. `--pr` pushes the branch and opens the pull request; `--batch`
instead appends the commit to the current nightly branch, whose run gates the whole batch once (#679);
`--dry-run` writes nothing and prints what it would file. The branch is printed; `--result FILE` also
writes what was filed as JSON (`outcome`), which the inbox's intake run reads (#675).
"""

from argparse import ArgumentParser
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "verification")]
from card_pages import checked_corners  # noqa: E402
from check import dump  # noqa: E402
from derive import derive  # noqa: E402
import posting  # noqa: E402
from gallery_prepare import extract, webp_preview, render_tone, tone, webp_renditions  # noqa: E402
from table_images import thumb_path, thumb_sources  # noqa: E402
from table_thumbs import webp_thumb  # noqa: E402

PHOTO_DIR = "verification/specimens"
ASSET_NAMESPACE = "https://github.com/m4s-ai/snoredex-data/asset/v1/"
SPEC = re.compile(r"SPEC-([0-9]{4,8})")
OWNER_BASIS = ("Owner decision of 2026-11-23: every photograph in the private photo inbox is the collection "
               "owner's own.")


class Refused(Exception):
    """The job cannot be filed as it is; the message says why, in the inbox's language."""


class Unreached(Refused):
    """The photo archive refused a push for a reason the photo does not give (exit 3): an outage the
    nightly batch retries, not a refusal of the photo (2026-12-10, a night batch dropped one so)."""


def git(cwd, *args, check=True):
    done = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    if check and done.returncode:
        raise Refused(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done


def today():
    return datetime.now(timezone.utc).date().isoformat()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def job_input(folder, corners=None):
    """The job's printing and approved corners; a job missing either is not ready."""
    job = read_json(Path(folder) / "job.json")
    if not job.get("itemId"):
        raise Refused("Dem Foto ist noch kein Druck zugeordnet.")
    corners = corners or job.get("corners")
    if not corners:
        raise Refused("Die Kartenecken sind noch nicht freigegeben.")
    try:
        corners = [[int(x), int(y)] for x, y in corners]
        checked_corners(corners, job["itemId"])
    except (TypeError, ValueError) as error:
        raise Refused("Die freigegebenen Kartenecken sind ungültig.") from error
    number_guard(job)
    return job, corners


def number_guard(job):
    """A collector number read from the face that contradicts the printing stops intake until the owner
    confirms the assignment (#658); an unreadable or unchecked number stops nothing."""
    check = job.get("numberCheck") or {}
    if check.get("itemId") == job["itemId"] and check.get("result") == "mismatch" and not job.get("numberConfirmedAt"):
        read = ", ".join(check.get("read") or [])
        raise Refused(f"Gelesen wurde {read}, der Druck hat {check.get('expected')}. "
                      "Bitte die Zuordnung prüfen oder im Eingang bestätigen.")


def model(root):
    data = {name: read_json(root / f"data/{name}.json") for name in ("printings", "claims", "images", "sets")}
    data["specimens"] = read_json(root / "data/specimens.json")
    data["social"] = read_json(root / "data/social.json")
    return data


def printing_facts(data, item_id):
    """What identifies the assigned printing, with its labels for people."""
    item = next((p for p in data["printings"]["printings"] if p["itemId"] == item_id and p["active"]), None)
    if item is None or item["itemKind"] != "verified-printing":
        raise Refused("Der zugeordnete Druck ist kein aktiver, geprüfter Druck des Katalogs.")
    number = "/".join(filter(None, (item["collectorNumber"], item.get("collectorNumberDenominator"))))
    return {"item": item, **set_labels(data["sets"], item["setEditionId"]), "number": number,
            "cites": cited_as(data, item)}


def set_labels(sets, edition_id):
    """The set code a card prints (the legacy local code where none is recorded), its set name and its language's name."""
    edition = next(e for e in sets["setEditions"] if e["setEditionId"] == edition_id)
    local_set = next(s for s in sets["localSets"] if s["localSetId"] == edition["localSetId"])
    language = next(loc["displayName"] for loc in sets["localizations"]
                    if loc["localizationId"] == edition["localizationId"])
    printed = next((c["printedSetCode"] for c in sets["setEditionCodes"]
                    if c["setEditionId"] == edition_id and c.get("printedSetCode")), None)
    return {"setCode": printed or local_set["localSetCode"], "language": language,
            "setName": local_set["localSetName"]}


def cited_as(data, item):
    """How a specimen names this printing: a legacy printing by its finish-store row, a source-first
    printing by its source-first key. Resolved before anything is written or pushed."""
    if item.get("sourcePrintingId"):
        if not any(r["sourcePrintingId"] == item["sourcePrintingId"] for r in data["claims"]["sourcePrintings"]):
            raise Refused(f"Zum Druck fehlt die Zeile {item['sourcePrintingId']} im Katalog.")
        return item["sourcePrintingId"]
    keys = [ref.removeprefix("CLAIM:source-first:") for ref in item["sourceClaimRefs"]
            if ref.startswith("CLAIM:source-first:")]
    if len(keys) != 1:
        raise Refused("Der Druck lässt sich keiner Katalogquelle eindeutig zuordnen.")
    return keys[0]


def registered(data):
    return {row["photographSha256"]: row["specimenId"] for row in data["specimens"]["specimens"]
            if row.get("photographSha256")}


def free_number(root, photos):
    """The next SPEC after every id on origin/main and every file in the photo archive."""
    git(root, "fetch", "-q", "origin")
    main = json.loads(git(root, "show", "origin/main:data/specimens.json").stdout)
    ids = [int(SPEC.fullmatch(row["specimenId"])[1]) for row in main["specimens"]]
    ids += [int(m[1]) for path in (photos / PHOTO_DIR).glob("SPEC-*.*") if (m := SPEC.match(path.stem))]
    return f"SPEC-{max(ids) + 1:04d}"


def orphan(data, photos, digest):
    """A copy an interrupted run pushed but never recorded: found again by its bytes."""
    named = {row.get("photograph") for row in data["specimens"]["specimens"]}
    for path in sorted((photos / PHOTO_DIR).glob("SPEC-*.jpg")):
        if path.name not in named and sha256(path.read_bytes()).hexdigest() == digest:
            return path.stem
    return None


def reserve(root, photos, archive, digest, data, expected=None):
    """Push the archive copy, which reserves its number; a lost race takes the next one."""
    # a retry resets this run's own commit: nothing else in the checkout may be at stake
    if git(photos, "status", "--porcelain").stdout.strip():
        raise Refused("Der Checkout des Fotoarchivs hat ungesicherte Änderungen.")
    git(photos, "pull", "-q", "--ff-only")
    found = orphan(data, photos, digest)
    if expected and found != expected:
        raise Refused(f"Das archivierte Foto stimmt nicht mit der reservierten {expected} überein.")
    if found:
        return found
    for _ in range(3):
        specimen = free_number(root, photos)
        path = photos / PHOTO_DIR / f"{specimen}.jpg"
        with path.open("xb") as file:
            file.write(archive)
        git(photos, "add", f"{PHOTO_DIR}/{path.name}")
        git(photos, "commit", "-q", "-m", f"Add {specimen}: owner photograph from the private photo inbox (#656)")
        pushed = git(photos, "push", "-q", check=False)
        if pushed.returncode == 0:
            return specimen
        git(photos, "reset", "-q", "--hard", "HEAD~1")  # only this run's own commit, not yet pushed
        git(photos, "pull", "-q", "--ff-only")
        if not path.exists():  # nobody took the number: the push failed for another reason
            raise Unreached(f"Der Push ins Fotoarchiv wurde abgelehnt: {pushed.stderr.strip()}")
    raise Refused("Das Fotoarchiv hat dreimal eine andere Übernahme zuerst angenommen. Bitte erneut starten.")


def faces(archive, corners, target=None):
    """Gallery renditions and preview, exactly as the specimen-intake skill and gallery_prepare make them;
    with a target, the face is toned towards it first."""
    from PIL import Image, ImageOps

    with Image.open(io.BytesIO(archive)) as image:
        upright = ImageOps.exif_transpose(image)
        icc = image.info.get("icc_profile")
        rgba = upright.convert("RGBA")
        rgb = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba).convert("RGB")
    try:
        face, _ = extract(rgb, [tuple(pair) for pair in corners])
    except ValueError as error:
        raise Refused(f"Die Karte ist zu klein oder die Ecken passen nicht: {error}") from error
    if target:
        face = tone(face, target)
    # the gallery's own encoder (#680): the same face gives the same bytes as the gallery workflow
    return {size[0]: data for data, size in webp_renditions(face)}, webp_preview(face, icc)[0]


def specimen_record(specimen, job, facts, summary):
    attested = (job.get("describedAt") or job["receivedAt"])[:10]
    item = facts["item"]
    kind = "DNG, whose embedded full-size preview JPEG was extracted byte for byte" if summary["file"].endswith(
        ".dng") else "JPEG, whose image data was filed unchanged"
    return {
        "specimenId": specimen, "photographedBy": "collection owner",
        "photographedByBasis": f"{OWNER_BASIS} Uploaded through the private photo inbox on "
                               f"{job['receivedAt'][:10]}, job {job['id']}.",
        "setEditionId": item["setEditionId"], "collectorNumber": item["collectorNumber"],
        "collectorNumberDenominator": item["collectorNumberDenominator"], "heldBy": "collection owner",
        "inspectedFrom": f"Owner photograph uploaded through the private photo inbox as a {kind}; metadata reduced "
                         "to the orientation tag and the ICC colour profile (Exif including GPS, XMP and maker data "
                         "removed); the filed image decodes pixel-identical to its source. Filed by the inbox intake "
                         f"script (#656): {summary['width']}x{summary['height']} stored, Exif orientation "
                         f"{summary['orientation'] or 1}.",
        "photograph": f"{specimen}.jpg", "photographSource": None, "photographSha256": f"sha256:{summary['sha256']}",
        "observed": "Not read from the face: filed by the inbox intake script. The photograph's identity rests on "
                    f"the owner's assignment to printing {facts['cites']} ({facts['language']} "
                    f"{facts['setCode']} {facts['number']}); no finish, edition or marking is recorded from it.",
        "recordedAt": attested, "citedBy": [facts["cites"]],
        "physicalObservation": {
            "ownerAttestedFields": ["identity"], "ownerAttestedAt": attested,
            "basis": f"The owner assigned this photograph to {item['itemId']} (printing {facts['cites']}) "
                     f"in the private photo inbox on {attested}."},
        "listingUrl": None,
    }


def citation(specimen, facts, attested):
    return {"providerId": "owner-attestation", "source": {
        "claimFields": ["identity"],
        "evidence": f"The owner assigned the photograph {specimen} to this printing ({facts['language']} "
                    f"{facts['setCode']} {facts['number']}) in the private photo inbox. Identity only; no finish, "
                    "edition or marking is asserted from the photograph.",
        "checkedAt": attested, "sourceRef": f"specimen:{specimen}",
        "sourceType": "Owner assignment in the private photo inbox"}}


def gallery_row(item_id, specimen, path, renditions):
    from PIL import Image

    images = []
    for data in renditions.values():
        with Image.open(io.BytesIO(data)) as image:
            digest = sha256(data).hexdigest()
            images.append({"width": image.width, "height": image.height,
                           "path": f"images/gallery/{digest}.webp", "sha256": f"sha256:{digest}"})
    return {"itemId": item_id, "recipe": f"intake-{specimen.lower()}", "mediaKind": "photo",
            "scope": "exact-printing", "source": path, "images": images}


def owner_image(data, item):
    """The specimen an item's image already is, when the collection owner photographed it."""
    asset = next((a for a in data["images"]["assets"] if a["assetId"] == item.get("imageAssetId")), {})
    owners = {f"{PHOTO_DIR}/{row['photograph']}": row["specimenId"] for row in data["specimens"]["specimens"]
              if row.get("photographedBy") == "collection owner" and row.get("photograph")}
    return owners.get(asset.get("path"))


# why a post of the photo to be replaced stops the filing; "Neues nehmen" takes a planned one along (swaps.py)
POST_STOPS = {
    "planned": "Der Post von {} ist noch mit dem alten Foto geplant. Wähle noch einmal „Neues nehmen“, dann geht "
               "er mit dem neuen Foto raus, Zeit und Konten bleiben.",
    "failed": "Der Post von {} ist gescheitert und hat noch das alte Foto. Wähle noch einmal „Neues nehmen“, "
              "dann wartet er mit dem neuen Foto auf dich.",
    "sending": "Der Post von {} wird gerade gesendet. Sobald er veröffentlicht ist, geht es hier weiter.",
    "partial": "Der Post von {} ist erst teilweise veröffentlicht. Sende die gescheiterten Konten im Post erneut, "
               "dann geht es hier weiter.",
    "unreadable": "Der Post-Auftrag von {} ist nicht lesbar.",
}


def old_post_state(folder, specimen):
    """How far the inbox's post of a photo has come, for a job in the inbox's data folder; None without one."""
    if not folder or not specimen:
        return None
    try:
        return posting.order_state(posting.read_order(Path(folder).parent, specimen))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return "unreadable"


def already_posted(data, item_id, folder):
    """Whether the inbox published the printing's post, by the photo its share row names. An order that photo
    got for another printing, before it was moved to this one, is not this printing's post."""
    share = next((row for row in data["social"]["shares"] if row["itemId"] == item_id), None)
    if not share or old_post_state(folder, share["specimenId"]) not in ("posted", "partial", "sending"):
        return False
    return posting.read_order(Path(folder).parent, share["specimenId"])["itemId"] == item_id


def owner_photo_guard(job, kept, folder=None):
    """A printing that already shows the owner's own photo `kept` takes another one only by the owner's
    decision in the inbox, made against that very photo: "replace" makes the new photo its image, "keep"
    files it as further evidence (D03). Returns the decision, None for a printing without an owner photo.
    With the job's folder in the inbox, a post of `kept` that may still go out stops a replacement: the
    printing would be posted twice, once with each photo. A published one stops nothing."""
    if not kept:
        return None
    decision = job.get("ownerPhoto") or {}
    if decision.get("specimen") != kept or decision.get("decision") not in ("replace", "keep"):
        raise Refused(f"Der Druck zeigt schon dein Foto {kept}. Bitte im Eingang entscheiden: "
                      "ersetzen oder nur als Beleg ablegen.")
    if decision["decision"] == "replace" and (reason := POST_STOPS.get(old_post_state(folder, kept))):
        raise Refused(reason.format(kept))
    return decision["decision"]


def changes(data, specimen, job, corners, facts, summary, archive, posted=False):
    """Every file the filing writes, by repository path; an item with an owner photo keeps it unless the
    owner chose to replace it. Returns the files, the SPEC kept and the SPEC replaced. `posted` says that the
    inbox published the replaced photo, whose permalinks may not have reached the data yet."""
    item, attested = facts["item"], (job.get("describedAt") or job["receivedAt"])[:10]
    data["specimens"]["specimens"].append(specimen_record(specimen, job, facts, summary))
    out = {}
    if item.get("sourcePrintingId"):  # a legacy printing: its finish-store row cites the specimen
        row = next(r for r in data["claims"]["sourcePrintings"] if r["sourcePrintingId"] == item["sourcePrintingId"])
        row["sources"].insert(0, citation(specimen, facts, attested))
        out["data/claims.json"] = dump(data["claims"])
    else:  # a source-first printing names its specimens among its own claim references
        item["sourceClaimRefs"].append(f"CLAIM:specimen:{specimen}")
        out["data/printings.json"] = dump(data["printings"])
    kept = owner_image(data, item)
    replaced = kept if owner_photo_guard(job, kept) == "replace" else None
    if replaced:
        kept = None
    if not kept:
        out.update(imaging(data, specimen, item, facts, corners, archive, posted))  # notes the toning in the record
    out["data/specimens.json"] = dump(data["specimens"])
    return out, kept, replaced


def rendition_paths(images):
    return {size["path"] for row in images["galleryImages"] for size in row["images"]}


def imaging(data, specimen, item, facts, corners, archive, posted=False):
    path = f"{PHOTO_DIR}/{specimen}.jpg"
    target, towards = render_tone(data["images"]["galleryImages"], item["itemId"], ROOT)
    target = tuple(round(value, 4) for value in target)  # as data/social.json keeps it for the cover
    renditions, preview = faces(archive, corners, target)
    record = next(r for r in data["specimens"]["specimens"] if r["specimenId"] == specimen)
    record["inspectedFrom"] += (f" Preview and gallery images are tone-matched to {towards} (black "
                                f"{target[0]:.3f}, white {target[1]:.3f}, saturation {target[2]:.3f}); the filed "
                                "photograph is unchanged.")
    asset_id = f"asset-{uuid.uuid5(uuid.NAMESPACE_URL, ASSET_NAMESPACE + path)}"
    images = data["images"]
    before = rendition_paths(images) | thumb_sources(data["printings"], images).keys()
    images["assets"] = sorted(images["assets"] + [{
        "assetId": asset_id, "path": path, "sha256": f"sha256:{sha256(archive).hexdigest()}",
        "imageScope": "exact-printing", "altTextBasis": f"{item['cardName']} — {facts['setName']}; exact-printing",
        "preview": f"images/previews/{specimen}.webp"}], key=lambda a: a["assetId"])
    images["galleryImages"] = sorted([g for g in images["galleryImages"] if g["itemId"] != item["itemId"]] +
                                     [gallery_row(item["itemId"], specimen, path, renditions)],
                                     key=lambda g: g["itemId"])
    item["imageAssetId"] = asset_id
    data["printings"]["meta"].update(dataAsOf=today())
    share = next((r for r in data["social"]["shares"] if r["itemId"] == item["itemId"]), None)
    if share is None:
        data["social"]["shares"].append({"itemId": item["itemId"], "specimenId": specimen, "instagramPosts": [],
                               "postCorners": corners, "toneTarget": list(target)})
    elif not posted and not any(share.get(field) for field in posting.PLATFORMS.values()):
        # a replaced photo not posted yet: the draft follows the new one
        share.update(specimenId=specimen, postCorners=corners, toneTarget=list(target))
    files = {f"images/gallery/{sha256(d).hexdigest()}.webp": d for d in renditions.values()}
    files[f"images/previews/{specimen}.webp"] = preview
    smallest, medium, *_ = renditions.values()
    files[thumb_path(sha256(smallest).hexdigest())] = webp_thumb(medium)  # as verification/table_thumbs.py makes it
    needed = rendition_paths(images) | thumb_sources(data["printings"], images).keys()
    files.update(dict.fromkeys(before - needed))  # no printing shows these any more
    return {"data/images.json": dump(images), "data/printings.json": dump(data["printings"]),
            "data/social.json": dump(data["social"]), **files}


def write_files(root, files):
    """Write each file by its repository path; None removes it."""
    for name, content in files.items():
        path = root / name
        if content is None:
            path.unlink(missing_ok=True)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8", newline="\n")


def gate(root, photos, run=subprocess.run):
    """regen.py once (#677): it builds the outputs and checks the model a single time, with the photo
    archive's originals and their SHA-256 (check.py --photos as its first step)."""
    done = run([sys.executable, "scripts/regen.py", "--photos", str(photos), "--base", "origin/main"],
               cwd=root, capture_output=True, text=True)
    if done.returncode:
        lines = [line for line in (done.stdout + done.stderr).strip().splitlines() if not line.startswith("===")]
        failed = next((line for line in reversed(lines) if line.startswith("regen.py: FAILED at ")), "")
        reason = next((line for line in reversed(lines) if not line.startswith("regen.py:")), done.returncode)
        raise Refused(f"{failed.removeprefix('regen.py: FAILED at ') or 'regen.py'} schlägt fehl: {reason}")


def deliver(root, specimen, facts, kept, open_pr, branch=None, replaced=None):
    branch = branch or f"intake/{specimen}"
    git(root, "add", "-A")
    message = (f"File {specimen}: owner photograph of {facts['language']} {facts['setCode']} {facts['number']} "
               f"(#656)\n\nFiled by the inbox intake script from the owner's assignment to "
               f"{facts['cites']}; identity only."
               + (f" The item keeps its owner photograph {kept}." if kept else "")
               + (f" It replaces the owner photograph {replaced} as the item's image, by the owner's decision "
                  "in the inbox." if replaced else ""))
    git(root, "commit", "-q", "-m", message)
    if open_pr:
        audit = subprocess.run([sys.executable, "verification/publication_audit.py"], cwd=root,
                               capture_output=True, text=True)
        if audit.returncode:
            raise Refused("Publikationsprüfung des Commits schlägt fehl: " +
                          ((audit.stdout + audit.stderr).strip().splitlines() or ["?"])[-1])
        git(root, "push", "-q", "-u", "origin", branch)
        subprocess.run(["gh", "pr", "create", "--base", "main", "--head", branch, "--title",
                        f"File {specimen} from the photo inbox (#656)", "--body",
                        f"{message.splitlines()[0]}\n\nOpened by `apps/photo_inbox/intake.py`."],
                       cwd=root, check=True)
    return branch


def outcome(branch, specimen, item_id, kept, replaced=None):
    """What a filing hands its caller: `keeps` names the owner photo the printing keeps as its image, so
    the new SPEC is a further piece of evidence only (owner decision D03, #675), else it is None;
    `replaces` names the owner photo the new one replaced by the owner's decision, else None."""
    return {"branch": branch, "specimen": specimen, "itemId": item_id, "keeps": kept, "replaces": replaced}


def plan(root, folder, photos, corners=None):
    """Everything up to the archive copy; refuses before anything is written."""
    job, corners = job_input(folder, corners)
    data = model(root)
    facts = printing_facts(data, job["itemId"])
    owner_photo_guard(job, owner_image(data, facts["item"]), folder)  # refused before anything is pushed
    archive, summary = derive(Path(folder))
    if job.get("sha256") and job["sha256"] != summary["jobSha256"]:
        raise Refused("Die Fotodatei stimmt nicht mit der Freigabe überein.")
    known = registered(data).get(f"sha256:{summary['sha256']}")
    if known:
        raise Refused(f"Das Foto ist schon als {known} übernommen.")
    return job, corners, data, facts, archive, summary


def file_job(root, args, planned):
    job, corners, data, facts, archive, summary = planned
    if git(root, "status", "--porcelain").stdout.strip():
        raise Refused("Der Checkout hat ungesicherte Änderungen.")
    branch = current_batch_branch(root) if args.batch else None
    specimen = reserve(root, args.photos, archive, summary["sha256"], data, args.expected_specimen)
    if branch is None:
        git(root, "switch", "-q", "-c", f"intake/{specimen}", "origin/main")
        data = model(root)
        facts = printing_facts(data, job["itemId"])
    posted = already_posted(data, job["itemId"], args.job)
    files, kept, replaced = changes(data, specimen, job, corners, facts, summary, archive, posted)
    write_files(root, files)
    if branch is None:
        gate(root, args.photos)
    branch = deliver(root, specimen, facts, kept, args.pr, branch, replaced)
    return outcome(branch, specimen, job["itemId"], kept, replaced)


def current_batch_branch(root):
    branch = git(root, "branch", "--show-current").stdout.strip()
    if not re.fullmatch(r"intake/night-[0-9a-f]{32}", branch):
        raise Refused("Sammelübernahme braucht einen eigenen Nachtlauf-Branch.")
    return branch


def parse_args(argv):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path, help="the job folder in the inbox's data folder or its share")
    parser.add_argument("--photos", type=Path, required=True, help="checkout of m4s-ai/snoredex-photos")
    parser.add_argument("--corners", type=int, nargs=8, metavar="PX", help="instead of the job's approved corners")
    delivery = parser.add_mutually_exclusive_group()
    delivery.add_argument("--pr", action="store_true", help="push the branch and open the pull request")
    delivery.add_argument("--batch", action="store_true", help="append one SPEC commit to the current nightly branch")
    parser.add_argument("--expected-specimen", help="reuse only this reserved SPEC, verified by the archive hash")
    parser.add_argument("--dry-run", action="store_true", help="write nothing, print what would be filed")
    parser.add_argument("--result", type=Path, help="also write what was filed to this JSON file")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    corners = [args.corners[i:i + 2] for i in range(0, 8, 2)] if args.corners else None
    try:
        planned = plan(ROOT, args.job, args.photos, corners)
        if args.dry_run:
            job, corners, data, facts, archive, summary = planned
            posted = already_posted(data, job["itemId"], args.job)
            files, kept, replaced = changes(data, "SPEC-DRYRUN", job, corners, facts, summary, archive, posted)
            print(json.dumps({"item": job["itemId"], "archiveSha256": summary["sha256"], "keeps": kept,
                              "replaces": replaced,
                              "files": sorted(files)}, indent=1))
            return 0
        result = file_job(ROOT, args, planned)
        if args.result:
            args.result.write_text(json.dumps(result) + "\n", encoding="utf-8", newline="\n")
        print(result["branch"])
    except Refused as error:
        print(f"Übernahme zurückgestellt: {error}", file=sys.stderr)
        return 3 if isinstance(error, Unreached) else 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

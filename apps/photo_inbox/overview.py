"""Every printing of the catalogue and how far its own photo has come on the way to Instagram (#641).

The catalogue comes from a checkout of `main` (`--repo`), whether a printing is online from the
published site. Nothing here writes to the repository, the photo archive or the site. Every number
the page shows is counted from these rows.
"""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.request import urlopen

from PIL import Image

from derive import derive

# the furthest stage reached wins, earlier ones count as done
STAGES = ("none", "assigned", "filed", "online", "ready", "posted")
SHORT_BASE = "https://go.m4s.eu/"
SITE_TTL = 600
SPEC_PATH = re.compile(r"verification/specimens/(SPEC-\d+)\.\w+")
ITEM_ID = re.compile(r"item-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def fetch_json(url):
    with urlopen(url, timeout=20) as response:  # noqa: S310  (the site's own https URL)
        return json.load(response)


def archive_digest(folder):
    """The SHA-256 of the archive copy intake makes from this job, cached beside the job.

    A job is filed as SPEC-nnnn exactly when its archive copy is that specimen's photograph. Only a
    digest is cached: a failure may be passing (a read error on the share), so it is tried again."""
    cached = folder / "archive.sha256"
    if cached.is_file():
        return cached.read_text(encoding="utf-8").strip()
    try:
        digest = "sha256:" + sha256(derive(folder)[0]).hexdigest()
    except (ValueError, KeyError, IndexError, struct.error, OSError, StopIteration,
            Image.DecompressionBombError):
        return None  # no archive copy can be made now, so nothing can be matched against it
    cached.write_text(digest + "\n", encoding="utf-8", newline="\n")
    return digest


def label(item, languages):
    """The printing as the owner picks it: every fact that tells two variants apart is named."""
    number = "/".join(filter(None, (item.get("collectorNumber"), item.get("collectorNumberDenominator"))))
    size = item.get("cardSize") if item.get("cardSize") != "standard" else None
    marks = ", ".join(mark["text"] for mark in item.get("markings") or [])
    distribution = item.get("distribution") or {}
    parts = (" ".join(filter(None, (item.get("localSetCode"), number))), languages.get(item["localizationId"], ""),
             item.get("finish"), item.get("foilPattern"), item.get("edition"), size, marks,
             distribution.get("name") or distribution.get("kind"),
             item.get("localCardName") or item["cardName"])
    return " · ".join(str(part) for part in parts if part)


def unique_labels(items, languages):
    """itemId -> label, distinct for every printing: the page maps the picked label back to its item."""
    labels = {item_id: label(item, languages) for item_id, item in items.items()}
    counts = Counter(labels.values())
    return {item_id: text if counts[text] == 1 else f"{text} · {item_id}" for item_id, text in labels.items()}


def source_index(items):
    """Legacy printing id or source-first key -> the itemIds citing it."""
    by_source = {}
    for item_id, item in items.items():
        keys = [ref.removeprefix("CLAIM:source-first:") for ref in item.get("sourceClaimRefs") or []
                if ref.startswith("CLAIM:source-first:")]
        for key in [item.get("sourcePrintingId"), *keys]:
            by_source.setdefault(key, set()).add(item_id)
    return by_source


def built_catalogue(repo):
    """The catalogue the checkout's own build makes from its data; Git holds no copy of it."""
    with TemporaryDirectory(prefix="snoredex-catalogue-") as folder:
        out = Path(folder) / "catalogue.json"
        done = subprocess.run([sys.executable, "-B", str(repo / "scripts/build.py"), "--catalogue", str(out)],
                              capture_output=True, text=True, timeout=120)
        if done.returncode:
            reason = (done.stderr.strip().splitlines() or ["?"])[-1]
            raise ValueError(f"Der Katalog lässt sich nicht bauen: {reason}")
        return read_json(out)


def source_stamp(repo, files):
    """When each file the catalogue and its overview are made of last changed."""
    sources = {*(repo / name for name in files), *(repo / "data").glob("*.json")}
    return {path: path.stat().st_mtime_ns for path in sources}


class Catalogue:
    """The data of one `main` checkout, re-read whenever a file changes, and the published site."""

    FILES = ("scripts/build.py", "data/specimens.json", "data/social.json", "data/images.json")

    def __init__(self, repo, fetch=fetch_json):
        self.repo = Path(repo).resolve()
        missing = [name for name in self.FILES if not (self.repo / name).is_file()]
        if missing:
            raise ValueError(f"Im Katalog fehlt {missing[0]}.")
        self.fetch, self.stamp, self.site, self.site_at, self.site_error = fetch, None, None, 0.0, None
        self.refresh()

    def refresh(self):
        stamp = source_stamp(self.repo, self.FILES)
        if stamp == self.stamp:
            return
        doc = built_catalogue(self.repo)
        specimens, social, images = (read_json(self.repo / name) for name in self.FILES[1:])
        self.doc, self.stamp = doc, stamp
        self.base = doc["meta"]["assetBaseUrl"]
        self.items = {item["itemId"]: item for item in doc["items"] if item["active"]}
        self.languages = {row["localizationId"]: row["displayName"] for row in doc["localizations"]}
        self.labels = unique_labels(self.items, self.languages)
        self.asset_paths = {asset["assetId"]: asset["path"] for asset in doc["assets"]}
        self.social = {row["itemId"]: row for row in social["shares"]}
        self.thumbs = {row["itemId"]: min(row["images"], key=lambda image: image["width"])["path"]
                       for row in images["galleryImages"] if row.get("images")}
        self.largest = {row["itemId"]: max(row["images"], key=lambda image: image["width"])["path"]
                        for row in images["galleryImages"] if row.get("images")}
        self.index_specimens(specimens["specimens"])

    def index_specimens(self, specimens):
        self.owner = {row["specimenId"]: row for row in specimens
                      if row.get("photographedBy") == "collection owner"}
        self.by_photo = {row["photographSha256"]: row["specimenId"] for row in specimens
                         if row.get("photographSha256")}
        self.specimen_items = self.printings_of(specimens)

    def printings_of(self, specimens):
        """SPEC -> the one printing it shows: the printing whose image it is, else the one its claims
        cite, by its legacy printing or its source-first key, as intake cites them. A specimen cited by
        several printings and the image of none stays unassigned."""
        by_source = source_index(self.items)
        mapping = {}
        for row in specimens:
            cited = set().union(*(by_source.get(printing, set()) for printing in row.get("citedBy") or []))
            if len(cited) == 1:
                mapping[row["specimenId"]] = cited.pop()
        for item_id, item in self.items.items():
            if specimen := self.owner_specimen(item):
                mapping[specimen] = item_id
        return mapping

    def filed_item(self, specimen):
        self.refresh()
        return self.specimen_items.get(specimen)

    def published(self):
        """Map item IDs to published images, or return None until a refresh succeeds."""
        if time.monotonic() - self.site_at > SITE_TTL or not self.site_at:
            try:
                doc = self.fetch(self.base + "collector_catalogue.json")
                self.site = {item["itemId"]: item.get("imageAssetId") for item in doc["items"]}
                self.site_error = None
            except (OSError, ValueError, KeyError, TypeError) as error:
                self.site = None
                self.site_error = f"Die Website war nicht lesbar: {error}"
            self.site_at = time.monotonic()
        return self.site

    def active_items(self):
        self.refresh()
        return self.items

    def filed_as(self, folder):
        """The SPEC this job was filed as, read against the checkout as it is now."""
        self.refresh()
        digest = archive_digest(folder)
        return self.by_photo.get(digest) if digest else None

    def owner_specimen(self, item):
        match = SPEC_PATH.fullmatch(self.asset_paths.get(item.get("imageAssetId"), ""))
        return match[1] if match and match[1] in self.owner else None

    def owner_photo(self, item_id):
        """The owner's own photo a printing already shows, with its gallery thumbnail, else None."""
        self.refresh()
        item = self.items.get(item_id)
        specimen = item and self.owner_specimen(item)
        if not specimen:
            return None
        thumb = self.thumbs.get(item_id)
        return {"specimen": specimen, "preview": self.base + thumb if thumb else None,
                "recordedAt": self.owner[specimen].get("recordedAt")}

    def owner_photo_file(self, item_id):
        """That photo's largest gallery picture in the checkout, which may be ahead of the site, else None."""
        path = self.owner_photo(item_id) and self.largest.get(item_id)
        return self.repo / path if path and (self.repo / path).is_file() else None

    def stage(self, social, specimen, jobs, online):
        reached = [bool(jobs), bool(specimen), online,
                   bool(social.get("shortAlias")), bool(social.get("instagramPosts"))]
        return STAGES[max((index + 1 for index, done in enumerate(reached) if done), default=0)]

    def row(self, item, jobs, site):
        specimen = self.owner_specimen(item)
        social = self.social.get(item["itemId"]) or {}
        thumb = self.thumbs.get(item["itemId"])
        online = None if site is None else bool(specimen and site.get(item["itemId"]) == item.get("imageAssetId"))
        return {"itemId": item["itemId"], "label": self.labels[item["itemId"]],
                "set": item["localSetCode"], "language": self.languages.get(item["localizationId"], ""),
                "marks": [mark["text"] for mark in item.get("markings") or []],
                "stage": self.stage(social, specimen, jobs, online), "online": online,
                "specimen": specimen, "jobs": jobs,
                "preview": self.base + thumb if thumb else None, "card": self.base + f"cards/{item['itemId']}/",
                "shortUrl": SHORT_BASE + social["shortAlias"] if social.get("shortAlias") else None,
                "posts": social.get("instagramPosts", [])}

    def assignments(self):
        """Each shared owner photo's current printing, the one a placed post order must still match."""
        self.refresh()
        return {share["specimenId"]: item_id for item_id, share in self.social.items()}

    def shares(self):
        """The printings with a verified short link, ready for Instagram or posted, newest SPEC first."""
        self.refresh()
        site = self.published()
        rows = [dict(self.row(self.items[item_id], [], site), draftSpecimen=share["specimenId"])
                for item_id, share in self.social.items() if share.get("shortAlias") and item_id in self.items]
        return sorted(rows, key=lambda row: row["draftSpecimen"], reverse=True)

    def overview(self, jobs):
        """One row per active printing, with the inbox jobs that belong to it."""
        self.refresh()
        site = self.published()
        by_item = {}
        for job in jobs:
            item_id = self.specimen_items.get(job.get("filedAs")) or job.get("itemId")
            if item_id:
                by_item.setdefault(item_id, []).append(job["id"])
        rows = [self.row(item, by_item.get(item_id, []), site) for item_id, item in self.items.items()]
        return {"dataAsOf": self.doc["meta"]["dataAsOf"], "siteError": self.site_error, "stages": STAGES,
                "rows": sorted(rows, key=lambda row: row["label"].casefold())}

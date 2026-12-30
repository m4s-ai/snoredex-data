"""Which picture the collection table shows for a printing, and the path of its small copy."""
from __future__ import annotations

from pathlib import Path

SPECIMEN_DIR = "verification/specimens/"
THUMB_DIR = "images/thumbs/"
THUMB_WIDTH = 120  # the table shows 40 px (58 px on a phone), so this stays sharp at double density


def row_image(asset: dict):
    """A specimen original is published as its preview derivative."""
    return asset.get("preview") if str(asset.get("path")).startswith(SPECIMEN_DIR) else asset.get("path")


def shows_face(image: str | None, face: dict | None) -> bool:
    """A prepared gallery face from the same original replaces the uncropped preview (2026-12-10)."""
    return bool(image and face and Path(face["source"]).stem == Path(image).stem)


def thumb_path(source: str) -> str:
    return f"{THUMB_DIR}{Path(source).stem}.webp"


def thumb_sources(printings: dict, images: dict) -> dict[str, str]:
    """Every small copy the table needs, with the retained picture it is made from."""
    assets = {row["assetId"]: row for row in images["assets"]}
    faces = {row["itemId"]: row for row in images["galleryImages"]}
    sources = {}
    for item in printings["printings"]:
        if not item["active"] or item["itemKind"] != "verified-printing":
            continue
        image, face = row_image(assets.get(item["imageAssetId"]) or {}), faces.get(item["itemId"])
        if shows_face(image, face):
            sources[thumb_path(face["images"][0]["path"])] = face["images"][1]["path"]
        elif image:
            sources[thumb_path(image)] = image
    return sources

"""Make the small pictures of the collection table that are missing, and remove those no row shows.

    python verification/table_thumbs.py

Needs Pillow. An existing file is kept as it is; delete it first to make it again."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from table_images import THUMB_DIR, THUMB_WIDTH, thumb_sources  # noqa: E402


def webp_thumb(data: bytes) -> bytes:
    """The small copy of a retained WebP, PNG or JPEG picture, in sRGB and without a colour profile."""
    from PIL import Image, ImageCms

    with Image.open(io.BytesIO(data)) as image:
        icc = image.info.get("icc_profile")
        picture = image.convert("RGBA" if image.has_transparency_data else "RGB")
    if icc and picture.mode == "RGB":
        picture = ImageCms.profileToProfile(picture, ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                                            ImageCms.createProfile("sRGB"))
    width = min(THUMB_WIDTH, picture.width)
    small = picture.resize((width, round(picture.height * width / picture.width)), Image.Resampling.LANCZOS)
    small.info.clear()
    buffer = io.BytesIO()
    small.save(buffer, "WEBP", quality=80, method=6)
    return buffer.getvalue()


def sync(root: Path) -> tuple[int, int]:
    printings, images = (json.loads((root / "data" / name).read_text(encoding="utf-8"))
                         for name in ("printings.json", "images.json"))
    sources = thumb_sources(printings, images)
    present = {path.relative_to(root).as_posix() for path in (root / THUMB_DIR).glob("*")}
    (root / THUMB_DIR).mkdir(parents=True, exist_ok=True)
    missing, unused = sorted(sources.keys() - present), sorted(present - sources.keys())
    for path in missing:
        (root / path).write_bytes(webp_thumb((root / sources[path]).read_bytes()))
    for path in unused:
        (root / path).unlink()
    return len(missing), len(unused)


if __name__ == "__main__":
    print("Table pictures: {} made, {} removed.".format(*sync(ROOT)))

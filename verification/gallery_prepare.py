"""Create reproducible gallery and preview files from an inspected local original."""
from __future__ import annotations

import io
import math
from pathlib import Path

from gallery_workflow import REGISTER, digest, local_path, read, read_optional, require, save, write


def coefficients(corners, size):
    w, h = size
    rows = []
    for (x, y), (u, v) in zip(((0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1)), corners):
        rows.extend(([x, y, 1, 0, 0, 0, -u*x, -u*y, u],
                     [0, 0, 0, x, y, 1, -v*x, -v*y, v]))
    for j in range(8):
        pivot = max(range(j, 8), key=lambda k: abs(rows[k][j]))
        rows[j], rows[pivot] = rows[pivot], rows[j]
        require(abs(rows[j][j]) > 1e-9, "Degenerate card corners.")
        rows[j] = [a / rows[j][j] for a in rows[j]]
        for k in set(range(8)) - {j}:
            rows[k] = [a - rows[k][j]*b for a, b in zip(rows[k], rows[j])]
    return [row[-1] for row in rows]


# 600 px is what a gallery face should have; one below it is for an item without a better picture (specimen
# intake skill). This is the hard limit: the full size stays wider than the 480 px one and is never enlarged.
MIN_FACE_WIDTH = 481


def extract(image, corners):
    from PIL import Image

    if not corners:
        return image, {}
    require(all(0 <= x < image.width and 0 <= y < image.height for x, y in corners),
            "Card corners fall outside the image.")
    top_left, top_right, bottom_right, bottom_left = corners
    width = math.floor(min(math.dist(top_left, top_right), math.dist(bottom_left, bottom_right)))
    height = math.floor(min(math.dist(top_left, bottom_left), math.dist(top_right, bottom_right)))
    require(width >= MIN_FACE_WIDTH and height > width, "Insufficient or invalid native card dimensions.")
    options = coefficients(corners, (width, height))
    face = image.transform((width, height), Image.Transform.PERSPECTIVE, options, Image.Resampling.BICUBIC)
    return face, {"sourceCornersClockwiseTLTRBRBL": corners, "outputDimensions": [width, height],
                  "outputToSourceHomographyCoefficients": options, "faceRGBPixelSha256": digest(face.tobytes())}


def resize(face, width):
    require(0 < width <= face.width, "Never enlarge a card face.")
    from PIL import Image

    return face.resize((width, round(face.height * width / face.width)), Image.Resampling.LANCZOS)


# The median of every render in the gallery (2026-12-10): black and white point of the luminance at its
# 1st and 99th percentile, and the mean HSV saturation. An item without a render of its own is toned
# towards these.
RENDER_TONE = (0.086, 0.995, 0.212)


def percentile(histogram, share):
    total, seen = sum(histogram), 0
    for level, count in enumerate(histogram):
        seen += count
        if seen >= share * total:
            return level / 255
    return 1.0


def tone_target(face):
    """Black point, white point and saturation of a card face, as tone() matches them."""
    luminance = face.convert("L").histogram()
    saturation = face.convert("HSV").getchannel("S").histogram()
    mean = sum(level * count for level, count in enumerate(saturation)) / max(sum(saturation), 1) / 255
    return percentile(luminance, 0.01), percentile(luminance, 0.99), mean


def tone(image, target, measured=None):
    """Owner decision 2026-12-10 (variant B): stretch the photo's levels to the render's black and white
    point, raise its saturation towards the render's (by 1.15 to 1.6, never lower) and clear the haze
    with a wide, light unsharp mask. Brightness is not matched: a render has no foil. `measured` is the
    card face's own tone_target when the image is more than the face (the Instagram cover)."""
    from PIL import ImageEnhance, ImageFilter

    low, high, saturation = measured or tone_target(image)
    goal_low, goal_high, goal_saturation = target
    scale = (goal_high - goal_low) / max(high - low, 1e-3)
    levels = [min(255, max(0, round(((v / 255 - low) * scale + goal_low) * 255))) for v in range(256)]
    stretched = image.convert("RGB").point(levels * 3)
    gain = min(max(goal_saturation / max(saturation, 1e-3), 1.15), 1.6)
    return ImageEnhance.Color(stretched).enhance(gain).filter(ImageFilter.UnsharpMask(radius=30, percent=35,
                                                                                       threshold=0))


def render_tone(gallery_rows, item_id, root):
    """The tone target of the item's own render and what it is, else the gallery's median render."""
    from PIL import Image

    row = next((g for g in gallery_rows if g["itemId"] == item_id and g.get("mediaKind") == "render"), None)
    if not row:
        return RENDER_TONE, "the median of the gallery's renders"
    path = max(row["images"], key=lambda image: image["width"])["path"]
    with Image.open(Path(root) / path) as render:
        return tone_target(render.convert("RGB")), f"the printing's render {path}"


# one encoder for the card face, used by the gallery workflow and the inbox intake alike (#680): the same
# face gives the same bytes on the same package versions, whichever way it came
WEBP_OPTIONS = {"quality": 90, "method": 6}
PREVIEW_WIDTH = 360


def encode(image, fmt, **options):
    buffer = io.BytesIO()
    image.save(buffer, fmt, **options)
    return buffer.getvalue(), image.size


def webp_renditions(face):
    """The gallery's WebP renditions of an upright card face: 240 and 480 px wide and the face's own width
    up to 1200 px, each as (bytes, size)."""
    require(face.width >= MIN_FACE_WIDTH, f"A gallery face must be at least {MIN_FACE_WIDTH} pixels wide.")
    return [encode(resize(face, width), "WEBP", **WEBP_OPTIONS) for width in (240, 480, min(1200, face.width))]


def webp_preview(face, icc):
    """The WebP preview up to 360 px wide, carrying the source's ICC profile; as (bytes, size)."""
    profile = {"icc_profile": icc} if icc else {}
    return encode(resize(face, min(PREVIEW_WIDTH, face.width)), "WEBP", quality=85, method=6, **profile)


def output(root, stage, name, data, size):
    require(stage.resolve().is_relative_to((root / "verification/cache").resolve()),
            "Prepare images only in verification/cache/.")
    sha = digest(data)
    target = name or f"images/gallery/{sha}.webp"
    path = local_path(stage, target, "images/")
    save(path, data)
    return {"canonicalPath": target, "stagingPath": path.relative_to(root).as_posix(), "sha256": sha,
            "width": size[0], "height": size[1], "dimensions": list(size)}


def preview_output(root, stage, row, face, icc):
    from PIL import Image

    specimen = row["specimenId"]
    target = f"images/previews/{specimen}.webp"
    existing = local_path(root, target, "images/previews/")
    if existing.is_file():
        registry = read(root / REGISTER)["specimens"]
        require(any(spec["specimenId"] == specimen and
                    spec.get("photographSha256") == "sha256:" + row["photoRepositorySha256"]
                    for spec in registry), f"Existing preview belongs to another original: {specimen}")
        data = existing.read_bytes()
        with Image.open(io.BytesIO(data)) as image:
            require(image.format == "WEBP" and image.width == PREVIEW_WIDTH, f"Invalid retained preview: {specimen}")
            return output(root, stage, target, data, image.size)
    return output(root, stage, target, *webp_preview(face, icc))


def render(root, folder, candidate, specimen, photo, corners):
    from PIL import Image

    plan = read(folder / "intake.json")
    row = next(entry for entry in plan["intake"] if entry["candidateId"] == candidate)
    require(row["specimenId"] == specimen, "Specimen ID differs from the intake plan.")
    manifest_path = folder / "preparation.json"
    manifest = read_optional(manifest_path, {"round": plan["round"], "specimens": []})
    stage = local_path(root, f"verification/cache/gallery-workflow/{plan['round']}/{specimen}", "verification/cache/")
    data = photo.read_bytes()
    require(digest(data) == row["originalSourceSha256"], "Input bytes differ from the reviewed original.")
    with Image.open(io.BytesIO(data)) as image:
        require(image.getexif().get(274, 1) == 1, "Use an upright source for its recorded pixel coordinates.")
        rgba = image.convert("RGBA")
        rgb = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba).convert("RGB")
        face, geometry = extract(rgb, corners)
        icc = image.info.get("icc_profile")
        source = {"sha256": digest(data), "nativeDimensions": list(image.size),
                  "rgbPixelReconstructionSha256": digest(rgb.tobytes()), "imageUrl": row["sourceUrl"]}
    require(face.width >= MIN_FACE_WIDTH, f"The native face must be at least {MIN_FACE_WIDTH} pixels wide.")
    renders = [output(root, stage, None, data, size) for data, size in webp_renditions(face)]
    preview = preview_output(root, stage, row, face, icc)
    record = {"candidateId": candidate, "targetIds": row["itemIds"], "source": source, "scope": row["scope"],
              "mediaKind": row["mediaKind"], "galleryRenders": renders, "preview": preview,
              "faceExtraction": geometry}
    other = [entry for entry in manifest["specimens"] if entry["candidateId"] != candidate]
    manifest["specimens"] = other + [record]
    write(manifest_path, manifest)
    row.update(previewPath=preview["canonicalPath"], previewSha256=preview["sha256"])
    write(folder / "intake.json", plan)
    print("Prepared three WebP renditions and one WebP preview. Inspect the final card face before applying.")

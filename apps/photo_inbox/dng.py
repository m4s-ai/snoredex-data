"""Read the first IFD of a DNG and its embedded full-size JPEG preview (standard library only)."""

import struct

FORMATS = {3: "H", 4: "I"}  # SHORT and LONG, the only types read
TAGS = {259, 273, 274, 279}  # compression, strip offsets, orientation, strip lengths: the only tags used


def first_ifd(data):
    """The used TAGS of a TIFF/DNG's IFD0 as {tag: [values]}.

    The counts are the file's own claims: struct checks each against the data before it reads."""
    order = {b"II": "<", b"MM": ">"}[data[:2]]
    offset = struct.unpack_from(order + "I", data, 4)[0]
    tags = {}
    for index in range(struct.unpack_from(order + "H", data, offset)[0]):
        tag, kind, count, raw = struct.unpack_from(order + "HHI4s", data, offset + 2 + 12 * index)
        if tag not in TAGS or tag in tags or kind not in FORMATS:
            continue
        values = f"{order}{count}{FORMATS[kind]}"
        where = offset + 10 + 12 * index if struct.calcsize(values) <= 4 else struct.unpack(order + "I", raw)[0]
        tags[tag] = list(struct.unpack_from(values, data, where))
    return tags


def dng_preview(data):
    """The JPEG stream IFD0 of a DNG stores, byte for byte."""
    tags = first_ifd(data)
    lengths = tags.get(279, [])
    if sum(lengths) > len(data):
        raise ValueError("this DNG claims more preview data than the file holds")
    stream = b"".join(data[o:o + n] for o, n in zip(tags.get(273, []), lengths))
    if tags.get(259) != [7] or not stream.startswith(b"\xff\xd8"):
        raise ValueError("this DNG stores no full-size JPEG preview in its first IFD")
    return stream

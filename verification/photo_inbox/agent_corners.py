"""Card corners suggested by an agent from its app, without an API key in the Homelab (#710).

    python verification/photo_inbox/agent_corners.py pending --out DIR
    python verification/photo_inbox/agent_corners.py submit JOB --by Claude [--exact] X1 Y1 X2 Y2 X3 Y3 X4 Y4

`pending` saves every photo still waiting for its corners and without an agent's frame as DIR/JOB.png,
with a grid in per cent of width and height. The agent reads the card's four corners off that grid,
clockwise from top left, and `submit`s them as per cent values; the inbox snaps them to the card's
edges and offers them first. With `--exact` it keeps them as sent, for a frame the agent has checked on
the photo where the snap went wrong. Approving stays the owner's. The inbox address comes from `--inbox` or
SNOREDEX_INBOX (http://host:8765), never from a file in the repository.
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WAITING = "Die Kartenecken sind noch nicht freigegeben."


def call(base, path, body=None):
    request = urllib.request.Request(base.rstrip("/") + path, method="POST" if body else "GET",
                                     data=json.dumps(body).encode() if body else None,
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        sys.exit(f"{path}: {error.code} {error.read().decode('utf-8', 'replace')}")


def gridded(jpeg):
    """The photo at 1000 px high with lines every 5 % and labels every 10 %."""
    image = Image.open(BytesIO(jpeg)).convert("RGB")
    image.thumbnail((1000, 1000))
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=14)
    for step in range(1, 20):
        x, y = image.width * step / 20, image.height * step / 20
        colour = (255, 0, 255) if step % 2 == 0 else (0, 255, 255)
        draw.line([(x, 0), (x, image.height)], fill=colour)
        draw.line([(0, y), (image.width, y)], fill=colour)
        if step % 2 == 0:
            draw.text((x + 2, 2), str(step * 5), fill=colour, font=font)
            draw.text((2, y + 2), str(step * 5), fill=colour, font=font)
    return image


def listed(base):
    """The inbox's jobs; an id names a file here, so any other shape than the inbox's own is refused."""
    jobs = json.loads(call(base, "/jobs"))["jobs"]
    if not all(re.fullmatch(r"[0-9a-f]{64}", job["id"]) for job in jobs):
        raise SystemExit("the reply holds a job id the inbox never makes")
    return jobs


def pending(base, out):
    out.mkdir(parents=True, exist_ok=True)
    jobs = listed(base)
    waiting = [job["id"] for job in jobs if (job.get("intake") or {}).get("blocked") == WAITING]
    count = 0
    for job in waiting:
        if json.loads(call(base, f"/jobs/{job}/corners")).get("agent"):
            continue
        gridded(call(base, f"/jobs/{job}/preview?size=1600")).save(out / f"{job}.png")
        count += 1
        print(job, flush=True)
    print(f"{count} photos to frame in {out}", file=sys.stderr)


def submit(base, job, by, values, exact=False):
    corners = [[values[i] / 100, values[i + 1] / 100] for i in range(0, 8, 2)]
    found = json.loads(call(base, f"/jobs/{job}/corners/agent", {"corners": corners, "by": by, "exact": exact}))
    if exact and not found["agent"].get("exact"):
        raise SystemExit(f"{job}: the inbox snapped the frame; it needs its update before --exact works")
    print(job, found["agent"]["corners"])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--inbox", default=os.environ.get("SNOREDEX_INBOX"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("pending").add_argument("--out", type=Path, required=True)
    sending = commands.add_parser("submit")
    sending.add_argument("job")
    sending.add_argument("--by", required=True, help="the agent, as the owner sees it: Claude, Codex")
    sending.add_argument("--exact", action="store_true", help="keep the frame as sent, checked on the photo")
    sending.add_argument("values", type=float, nargs=8, help="x y per corner in per cent, clockwise from top left")
    args = parser.parse_args()
    if not args.inbox:
        parser.error("the inbox address: --inbox or SNOREDEX_INBOX")
    if args.command == "pending":
        pending(args.inbox, args.out)
    else:
        submit(args.inbox, args.job, args.by, args.values, args.exact)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Type check the website's JavaScript with TypeScript, which npx fetches once and then keeps in its cache.

    python scripts/check_site_types.py

jsconfig.json holds the options. The types stand as JSDoc comments in site/*.js; nothing is compiled, and
the site serves those files unchanged. Exit code is non-zero for any error.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TYPESCRIPT = "typescript@7.1.2"


def main() -> int:
    npx = shutil.which("npx")  # the full path, because Windows runs npx.cmd only by it
    if not npx:
        print("check_site_types.py: npx is missing; install Node.js", file=sys.stderr)
        return 1
    command = [npx, "--yes", "--package", TYPESCRIPT, "--", "tsc", "--project", "jsconfig.json"]
    status = subprocess.run(command, cwd=ROOT).returncode
    if not status:
        print(f"site types: OK ({TYPESCRIPT})")
    return status


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Require explicit owner approval before an irreversible public deployment (#5, #11)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DECISIONS = ROOT / "publication-decisions.json"
sys.path.insert(0, str(ROOT / "scripts"))

import collector_deployment  # noqa: E402

# The licensor the owner selected on 2026-07-26. Pinned to one exact string rather than a list of
# candidates: the name is what downstream CC BY-NC-SA attribution must reproduce and who a
# commercial exception would be sought from, so a near-miss spelling is a real defect, not a
# stylistic one. Changing the licensor is an owner decision — edit here and in LICENSE.md together.
LICENSOR = "M4S.Collection"
REQUIRED_TRUE = ("licenseGrantsApproved", "ownerAttestationsApproved", "sitePublicationApproved",
                 "thirdPartyImagesApproved")
VISIBILITIES = {"private", "public"}


def approval_problems(decision: dict) -> list[str]:
    """The recorded approvals: every flag true, the exact licensor, who approved and when."""
    problems = [f"{key} must be true" for key in REQUIRED_TRUE if decision.get(key) is not True]
    if decision.get("licensor") != LICENSOR:
        problems.append(f"licensor must be exactly {LICENSOR!r}")
    if not decision.get("approvedBy"):
        problems.append("approvedBy must identify the approving repository owner")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(decision.get("approvedAt") or "")):
        problems.append("approvedAt must be an ISO date")
    return problems


def visibility_problems(decision: dict) -> list[str]:
    """The recorded visibility, and the tracker the site's correction links lead to."""
    visibility, published = decision.get("repositoryVisibility"), decision.get("repositoryPublicationApproved")
    problems = []
    if visibility not in VISIBILITIES:
        problems.append("repositoryVisibility must be private or public")
    if visibility == "public" and published is not True:
        problems.append("repositoryPublicationApproved must be true before public visibility")
    # The site's only correction affordance is a link into this repository's issue tracker. A
    # public site in front of a private tracker asks strangers for help and then 404s them, so
    # the two decisions are not independent. Check P8 in publication_audit.py mirrors this.
    pages = [ROOT / "templates/index.html", ROOT / "templates/about.html"]
    if (any("github.com/m4s-ai/snoredex-data" in page.read_text(encoding="utf-8") for page in pages if page.exists())
            and (visibility != "public" or published is not True)):
        problems.append(
            "the site links corrections to this repository, so repositoryVisibility must be "
            "public and repositoryPublicationApproved true — otherwise every correction link "
            "on the published site is a 404 for visitors"
        )
    return problems


def actual_visibility_problems(visibility: str | None, actual: str | None) -> list[str]:
    """The recorded visibility against the one GitHub reports.

    Everything else trusts the decision file's claim, which is easy to record without performing:
    set it to "public", forget the actual toggle, and every correction link 404s. The deploy
    workflow reads the real value from the API and passes it here, so the record has to match.
    """
    if not actual:
        return []
    if actual not in VISIBILITIES:
        return [f"unrecognized actual visibility {actual!r}"]
    return [] if actual == visibility else [f"the decision file records repositoryVisibility={visibility!r}, but the "
            f"repository is actually {actual!r}. Fix whichever is wrong "
            f"before publishing — a public site in front of a private tracker is broken"]


def deployment_problems(args: argparse.Namespace) -> list[str]:
    """The collector deployment manifest, validated against the catalogue and commit it names."""
    if not args.deployment_manifest:
        return ["--catalogue/--expected-commit require --deployment-manifest"] if (
            args.catalogue or args.expected_commit) else []
    if not args.catalogue or not args.expected_commit:
        return ["--deployment-manifest requires --catalogue and --expected-commit"]
    try:
        manifest = json.loads(args.deployment_manifest.read_text(encoding="utf-8"))
        return ["collector deployment: " + problem for problem in
                collector_deployment.validate_manifest(manifest, args.catalogue, args.expected_commit)]
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        return [f"collector deployment manifest unavailable: {error}"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--actual-visibility",
        help="the repository's real visibility, read from the GitHub API by the deploy workflow. "
        "Without it this gate can only check what the decision file claims.",
    )
    parser.add_argument("--deployment-manifest", type=Path)
    parser.add_argument("--catalogue", type=Path)
    parser.add_argument("--expected-commit")
    args = parser.parse_args()

    try:
        decision = json.loads(DECISIONS.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"publication approval unavailable: {error}", file=sys.stderr)
        return 1

    problems = [*approval_problems(decision), *visibility_problems(decision),
                *actual_visibility_problems(decision.get("repositoryVisibility"), args.actual_visibility),
                *deployment_problems(args)]
    if problems:
        print("publication remains blocked:", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        return 1

    visibility = decision["repositoryVisibility"]
    print(f"publication approved by {decision['approvedBy']} on {decision['approvedAt']}")
    if args.actual_visibility:
        print(f"repository visibility: {visibility} (verified against the GitHub API)")
    else:
        print(f"repository visibility decision: {visibility} (recorded, not verified)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

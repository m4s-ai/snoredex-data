"""Pure sensitive-content rules shared by P4 and P6; no Git or cache operations."""
from __future__ import annotations

import hashlib
import re

# Reviewed 30th campaign HTML embeds public New Relic input-masking code. Its three
# password literals are a type comparison and two boolean mask settings, not secrets.
# Pin exact blobs (including the two LF-normalized versions in local commit history).
# Never exempt paths, changed bytes, or other findings in these same responses.
PUBLIC_MASKING_RESPONSE_HASHES = frozenset({
    "48636dd43d1fd020e2744e840bc9b1723f92597b265ac96a251b5d5da67852ab",  # id
    "baa1867e8814b378e29f6fb19f10a88f2ef8e05fa4482a0fbc983286c78b6e21",  # my
    "d92677a3eda4616ae93d206f80f0208a3f206b09ec2b12de30bac60d9b66ad74",  # sg
    "ced799972589624e94060523d73cef76df7cfe8b13d2c5875e2060166a49598a",  # my, LF
    "13f027aa3714b87e61d08eb0e625cd0e21d38131f4add7dd6002b5ee48ae45bb",  # sg, LF
    "b0e8cafa960da6a7066f6c2a224bbb0c6a512c9bd945ea861c38b8adec1a6695",  # SG campaign, same masking code
})

# Official Korean footer contact, reviewed in these exact retained public responses only.
PUBLIC_CONTACT_RESPONSE_HASHES = frozenset({
    "4c46c8025c6bb7f6a3b3f0d596c7ca7f39ad3d28e197bf9f735b66846ecdf3a0",  # retained provenance excerpts of the same public footer
    "698436be2fb952fc23de610391ae2168ce4a31a2f22234dc784eebe096712f83",
    "8a1e3a4a2834426213924d2342ff8843f9dee8929b243d0ca2559bcea6bde893",
    "3332426eecddfdf9641675600ae6df045c2e432bbe51a4ee1282265c59ad0432",
})

# A profile path, also with its backslashes doubled as JSON and source code write them.
_PROFILE_PATH = r"C:\\Users\\|C:\\{2,4}Users\\{2,4}|(?<![A-Za-z0-9._-])/(?:Users/[a-z]|home/[a-z]+/)"
PROFILE_PATTERN = re.compile(_PROFILE_PATH, re.IGNORECASE)
NON_EMAIL_PATTERN = re.compile(
    r"(?:api[_-]?key|passwd|password|Bearer\s+[A-Za-z0-9._-]{8,}|Authorization:|Cookie:)|" + _PROFILE_PATH,
    re.IGNORECASE,
)
# Credentials recognisable by their own format, whatever stands beside them: GitHub and Anthropic
# tokens, AWS key ids, eBay client secrets and private keys.
CREDENTIAL_PATTERN = re.compile(
    r"gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{60}|sk-ant-[A-Za-z0-9_-]{20}|AKIA[0-9A-Z]{16}"
    r"|(?:PRD|SBX)-[0-9a-f]{12}(?:-[0-9a-f]{4}){4}"
    r"|-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----"
)
CREDENTIAL_MARKERS = (b"ghp_", b"gho_", b"ghu_", b"ghs_", b"ghr_", b"github_pat_", b"sk-ant-", b"AKIA",
                      b"PRD-", b"SBX-", b"PRIVATE KEY")
CREDENTIAL_FINDING = "credential "
EMAIL_PATTERN = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}", re.IGNORECASE
)

# Private network endpoints are infrastructure detail, not documentation: a tracked file that names
# one tells every reader where the author's lab lives. P4 matched neither addresses nor ports, so a
# retained evidence README could publish the retrieval setup and still pass the gate.
_OCTET = r"(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)"
PRIVATE_ENDPOINT_PATTERN = re.compile(
    r"(?<![\d.])"
    r"(?:10(?:\.%s){3}"
    r"|192\.168(?:\.%s){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.%s){2})" % (_OCTET, _OCTET, _OCTET)
    + r"(?::\d{2,5})?"
)

EMAIL_LOCAL_CHARS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._%+-"
)
NON_EMAIL_MARKERS = (
    b"api_key", b"api-key", b"apikey", b"passwd", b"password", b"bearer",
    b"authorization:", b"cookie:", b"users\\", b"/users/", b"/home/",
)
PROFILE_MARKERS = (b"users\\", b"/users/", b"/home/")
PRIVATE_ENDPOINT_MARKERS = (b"10.", b"192.168", b"172.")

def reviewed_public_masking_literal(digest: str, found: str) -> bool:
    """Accept only the reviewed masking token in these exact public responses."""
    return found == "password" and digest in PUBLIC_MASKING_RESPONSE_HASHES


def reviewed_public_contact_literal(digest: str, found: str) -> bool:
    return found == "webmaster@pokemonkorea.co.kr" and digest in PUBLIC_CONTACT_RESPONSE_HASHES


def _email_matches(text: str) -> list[re.Match]:
    matches = []
    at = text.find("@")
    while at >= 0:
        start = at
        while start and text[start - 1] in EMAIL_LOCAL_CHARS:
            start -= 1
        match = EMAIL_PATTERN.match(text, start)
        if match is not None and match.start() <= at < match.end():
            matches.append(match)
        at = text.find("@", at + 1)
    return matches


def _is_source_asset_name(text: str, match: re.Match) -> bool:
    # Official source assets use names such as `S10a_F@4x.png`. In a URL path the segment
    # resembles an email syntactically but is an image-density filename, not contact data.
    # `SV2a F@4x.png` even contains a source-native space, so retain a short URL-context check
    # as well as the ordinary path-boundary check.
    found = match.group(0)
    preceding = text[match.start() - 1:match.start()]
    recent_url_start = text.rfind("https://", max(0, match.start() - 300), match.start())
    recent_url_prefix = text[recent_url_start:match.start()] if recent_url_start >= 0 else ""
    inside_source_url = bool(recent_url_prefix) and not any(
        delimiter in recent_url_prefix for delimiter in ('"', "'", "\n", "\r")
    )
    return ((preceding in {"/", "\\"} or inside_source_url)
            and found.lower().endswith((".png", ".jpg", ".jpeg", ".webp")))


def _binary_matches(data: bytes) -> tuple[str, list[re.Match]]:
    """An image, a database or UTF-16 text: only the formats that never occur in it by chance."""
    data = data.replace(b"\0", b"")
    lower = data.lower()
    if not any(marker in lower for marker in PROFILE_MARKERS):
        return "", []
    text = data.decode("utf-8", errors="ignore")
    return text, list(PROFILE_PATTERN.finditer(text))


def _credentials(data: bytes) -> list[str]:
    """Each credential by its first characters only: findings are printed in public CI logs."""
    data = data.replace(b"\0", b"")
    if not any(marker in data for marker in CREDENTIAL_MARKERS):
        return []
    found = CREDENTIAL_PATTERN.findall(data.decode("utf-8", errors="ignore"))
    return [f"{CREDENTIAL_FINDING}{value[:10]}..." for value in found]


def _candidate_matches(data: bytes) -> tuple[str, list[re.Match]]:
    if b"\0" in data:
        return _binary_matches(data)
    has_email_candidate = b"@" in data
    lower = data.lower()
    has_other_candidate = any(marker in lower for marker in NON_EMAIL_MARKERS)
    has_endpoint_candidate = any(marker in data for marker in PRIVATE_ENDPOINT_MARKERS)
    if not has_email_candidate and not has_other_candidate and not has_endpoint_candidate:
        return "", []
    text = data.decode("utf-8", errors="ignore")
    matches = list(NON_EMAIL_PATTERN.finditer(text)) if has_other_candidate else []
    if has_endpoint_candidate:
        matches.extend(PRIVATE_ENDPOINT_PATTERN.finditer(text))
    if has_email_candidate:
        matches.extend(_email_matches(text))
    return text, matches


def blob_findings(data: bytes) -> list[str]:
    """Return the credentials in one blob, then its other sensitive expressions in text order."""
    text, matches = _candidate_matches(data)
    digest = hashlib.sha256(data).hexdigest() if matches else ""  # once: a blob can hold many matches
    reported = _credentials(data)
    for match in sorted(matches, key=lambda row: row.start()):
        found = match.group(0)
        if reviewed_public_masking_literal(digest, found) or reviewed_public_contact_literal(digest, found):
            continue
        if documented_header(text, match):
            continue
        if "noreply" not in found.lower() and not _is_source_asset_name(text, match):
            reported.append(f"{found[:10]}..." if found.lower().startswith("bearer") else found[:80])
    return reported


def documented_header(text: str, match: re.Match) -> bool:
    """The inbox's exact, backtick-quoted upload-code placeholder contains no credential."""
    example = "`Authorization: Bearer <upload code>`"
    return text[max(0, match.start() - 1):match.start() - 1 + len(example)] == example

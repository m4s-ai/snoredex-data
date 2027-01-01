"""About Snoredex: how to read the data, its exports, how to correct it, its sources and the licence."""
from html import escape
from pathlib import Path
from string import Template

from build import (ASSET_BASE_URL, CATALOGUE_META, CORRECTION_CONTACT, STAT_LABELS, catalogue, licence_slots, licensor_contact,
                   open_claims_note, page_counts, read_model, render, stats_html)
from card_pages import page_intro, preview_meta
from check import documented
from discovery import ABOUT_PATH, breadcrumbs
from site_frame import UP, fill

TITLE = "About Snoredex"
TEXT = "How to read the data, where it comes from, how to download it and how to correct it."
SECTIONS = (("about", "How to read the data"), ("methodology", "Data exports"), ("contribute", "Help correct this"),
            ("sources", "Sources"), ("license", "License"))


def about_sections(root: Path) -> str:
    """templates/about.html with the figures counted from the data."""
    printings, sets, images, evidence, claims = read_model()
    counts = page_counts(catalogue(printings, sets, images, evidence, claims), claims, evidence)
    licence = licence_slots()
    research = [(sum(map(documented, printings["printings"])), "confirmed printings"),
                *((counts[key], label) for key, label in STAT_LABELS)]
    return render((root / "templates/about.html").read_text(encoding="utf-8"), {
        "stats": stats_html(research), "contract_version": CATALOGUE_META["schemaVersion"],
        "needs_evidence": counts["languageClaimsNeedingEvidence"],
        "open_claims_note": open_claims_note(counts["openLegacyClaims"]),
        "claims_attributed": counts["claimsAttributed"], "evidence_records": counts["evidenceRecords"],
        "unique_urls": counts["uniqueUrls"], "non_url_classes": counts["nonUrlEvidenceClasses"],
        "licensor_contact": escape(licensor_contact(licence["licensor"])), "correction_contact": CORRECTION_CONTACT, **licence})


def render_about_page(root: Path) -> dict[str, str]:
    jumps = "".join(f'<li><a href="#{anchor}">{label}</a></li>' for anchor, label in SECTIONS)
    url = ASSET_BASE_URL + ABOUT_PATH
    page = fill(
        Template((root / "templates/card.html").read_text(encoding="utf-8")), ABOUT_PATH, exact=True,
        title=TITLE, tab_title=TITLE, description=escape(TEXT), url=url,
        meta=preview_meta("", TITLE) + "\n" + breadcrumbs([("Snoredex", ASSET_BASE_URL), ("About", url)]),
        content=page_intro(TITLE, f'<p>{TEXT}</p><ul class="jumps">{jumps}</ul>') + f'<div class="card-more">{about_sections(root)}</div>')
    return {ABOUT_PATH + "index.html": page.replace(UP, "../")}  # the template serves pages two levels deep

-- snoredex.sqlite 3.0.0: the canonical model in data/ as a relational database, built by
-- scripts/build.py. This file is the database contract. JSON text columns end in _json.
-- {name} stands for the closed list of that name in data/schemas/vocabularies.schema.json; the build
-- fills it in. Tables with wide rows keep their rowid, narrow ones do without. Reading needs SQLite 3.37.
-- Absence is never encoded: `not-printed` exists only beside an owner adjudication, and no
-- column claims that a source supports absence.

-- One key/value fact about this build (schema, version, data date, fingerprints, baseline).
CREATE TABLE metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
) STRICT, WITHOUT ROWID;

-- One language of the legacy language claims (the old candidate-universe language codes).
CREATE TABLE languages (
    language_code TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    display_name TEXT NOT NULL,
    region TEXT NOT NULL CHECK (region IN ('Western', 'Southeast Asia', 'Asia')),
    display_order INTEGER NOT NULL
) STRICT, WITHOUT ROWID;

-- One locality-qualified language a printing is published in (catalogue localization).
CREATE TABLE localizations (
    localization_id TEXT PRIMARY KEY,
    locality TEXT NOT NULL,
    language_id TEXT NOT NULL,
    language TEXT NOT NULL,
    language_tag TEXT NOT NULL,
    script TEXT,
    display_name TEXT NOT NULL,
    display_order INTEGER NOT NULL
) STRICT, WITHOUT ROWID;

-- One local set or product of one locality. local_set_code is the legacy Cardmarket-derived value;
-- base_set_code is the language-independent code (null: not established), and the Cardmarket
-- columns are marketplace bookkeeping, never evidence. A set's availability group is the sets joined
-- to it by availability-merging relations; known_localization_ids_json lists the localizations an
-- edition of the group is known in, and a missing localization is unknown, not absent.
CREATE TABLE local_sets (
    local_set_id TEXT PRIMARY KEY,
    locality TEXT NOT NULL,
    local_set_code TEXT,
    local_set_name TEXT,
    product_kind TEXT NOT NULL CHECK (product_kind IN ('physical-card-set-or-product', 'promo-series')),
    identity_state TEXT NOT NULL CHECK (identity_state IN ({identity-state})),
    source_refs_json TEXT NOT NULL,
    base_set_code TEXT,
    cardmarket_set_codes_json TEXT NOT NULL,
    availability_group_id TEXT NOT NULL REFERENCES local_sets(local_set_id),
    known_localization_ids_json TEXT NOT NULL,
    sort_key TEXT NOT NULL
) STRICT;

-- One dated release of a set edition, with its source (data/sets.json releaseEvents).
CREATE TABLE release_events (
    release_event_id TEXT PRIMARY KEY,
    release_date TEXT NOT NULL,
    release_date_precision TEXT NOT NULL CHECK (release_date_precision IN ({date-precision})),
    release_approximate INTEGER NOT NULL CHECK (release_approximate IN (0, 1)),
    provider_id TEXT NOT NULL REFERENCES providers(provider_id),
    source_url TEXT,
    source_ref TEXT,
    evidence TEXT,
    checked_at TEXT
) STRICT;

-- One release of a local set in one localization, with its release date where known and the code it
-- prints. availability is established or unresolved-placeholder; not-printed is reserved for an owner
-- adjudication and is never derived from a source's silence.
CREATE TABLE set_editions (
    set_edition_id TEXT PRIMARY KEY,
    local_set_id TEXT NOT NULL REFERENCES local_sets(local_set_id),
    localization_id TEXT NOT NULL REFERENCES localizations(localization_id),
    identity_state TEXT NOT NULL CHECK (identity_state IN ({identity-state})),
    release_date TEXT,
    release_date_precision TEXT CHECK (release_date_precision IN ({date-precision})),
    release_approximate INTEGER NOT NULL CHECK (release_approximate IN (0, 1)),
    release_event_id TEXT REFERENCES release_events(release_event_id),
    printed_set_code TEXT,
    locality_marker TEXT,
    availability TEXT NOT NULL CHECK (availability IN ('established', 'unresolved-placeholder', 'not-printed')),
    sort_key TEXT NOT NULL
) STRICT, WITHOUT ROWID;

-- The set code one edition prints, with its proof (data/sets.json setEditionCodes).
CREATE TABLE set_edition_codes (
    set_edition_id TEXT PRIMARY KEY REFERENCES set_editions(set_edition_id),
    printed_set_code TEXT NOT NULL,
    printed_base_code TEXT,
    locality_marker TEXT,
    provider_id TEXT NOT NULL REFERENCES providers(provider_id),
    source_ref TEXT,
    source_url TEXT,
    evidence TEXT,
    corroborated INTEGER NOT NULL CHECK (corroborated IN (0, 1)),
    checked_at TEXT NOT NULL
) STRICT, WITHOUT ROWID;

-- The x-prefixed Cardmarket code of a base set: marketplace bookkeeping, never a printed code and never a
-- local set of its own (the x-sets are normalized into their base sets).
CREATE TABLE cardmarket_variant_sets (
    variant_of_local_set_id TEXT PRIMARY KEY REFERENCES local_sets(local_set_id),
    cardmarket_set_code TEXT NOT NULL,
    variant_prefix TEXT NOT NULL,
    checked_at TEXT NOT NULL
) STRICT, WITHOUT ROWID;

-- The locality marker a localization prints after the set code, with the specimen that shows it.
-- A localization without a row has no marker established, not none.
CREATE TABLE locality_markers (
    localization_id TEXT PRIMARY KEY REFERENCES localizations(localization_id),
    marker TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'retired')),
    source_ref TEXT NOT NULL
) STRICT, WITHOUT ROWID;

-- One kind of relation between two local sets; the registry is extensible.
CREATE TABLE set_relation_types (
    relation_type_id TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    description TEXT NOT NULL,
    symmetric INTEGER NOT NULL CHECK (symmetric IN (0, 1)),
    merges_availability INTEGER NOT NULL CHECK (merges_availability IN (0, 1)),
    requires_coverage INTEGER NOT NULL CHECK (requires_coverage IN (0, 1)),
    status TEXT NOT NULL CHECK (status IN ('active', 'retired')),
    added_at TEXT NOT NULL
) STRICT, WITHOUT ROWID;

-- One owner-decided relation between two local sets, with its source.
CREATE TABLE set_relations (
    relation_id TEXT PRIMARY KEY,
    from_local_set_id TEXT NOT NULL REFERENCES local_sets(local_set_id),
    to_local_set_id TEXT NOT NULL REFERENCES local_sets(local_set_id),
    relation_type TEXT NOT NULL REFERENCES set_relation_types(relation_type_id),
    coverage TEXT CHECK (coverage IN ('full', 'partial')),
    card_range TEXT,
    note TEXT,
    differences_json TEXT NOT NULL,
    basis TEXT NOT NULL CHECK (basis IN ({rule-basis})),
    provider_id TEXT NOT NULL REFERENCES providers(provider_id),
    source_url TEXT,
    source_ref TEXT,
    evidence TEXT NOT NULL,
    checked_at TEXT NOT NULL,
    decided_by TEXT NOT NULL
) STRICT;

-- One card text (name plus attacks), shared by printings across sets and languages.
CREATE TABLE works (
    work_id TEXT PRIMARY KEY,
    card_key TEXT NOT NULL,
    display_name TEXT
) STRICT, WITHOUT ROWID;

-- One illustration; cameo = Snorlax appears on a card that does not name it (#1452).
CREATE TABLE artworks (
    artwork_group_id TEXT PRIMARY KEY,
    cameo INTEGER NOT NULL CHECK (cameo IN (0, 1))
) STRICT, WITHOUT ROWID;

-- One retained image file; preview is the derivative pages show for a specimen original.
CREATE TABLE assets (
    asset_id TEXT PRIMARY KEY,
    path TEXT NOT NULL,
    url TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    image_scope TEXT NOT NULL CHECK (image_scope IN ('exact-printing', 'card-release', 'legacy-product')),
    alt_text_basis TEXT NOT NULL,
    attribution_json TEXT NOT NULL,
    preview TEXT
) STRICT;

-- One source provider and its evidence tier (1 strongest; 5 is not external evidence).
CREATE TABLE providers (
    provider_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL UNIQUE,
    organization TEXT,
    homepage TEXT,
    category TEXT NOT NULL CHECK (category IN ({provider-category})),
    authority_tier INTEGER NOT NULL CHECK (authority_tier IN (1, 2, 3, 5)),
    coverage TEXT NOT NULL,
    used_for_json TEXT NOT NULL,
    attribution TEXT NOT NULL,
    notes TEXT NOT NULL,
    hosts_json TEXT NOT NULL
) STRICT;

-- One catalogue item (collector_catalogue.json items, derived fields resolved); item_id is the
-- stable key collections are tracked by.
CREATE TABLE printings (
    item_id TEXT PRIMARY KEY,
    identity_anchor TEXT NOT NULL,
    active INTEGER NOT NULL CHECK (active IN (0, 1)),
    item_kind TEXT NOT NULL CHECK (item_kind IN ('verified-printing', 'finish-candidate')),
    progress_class TEXT NOT NULL CHECK (progress_class IN ('current-known', 'research')),
    work_id TEXT REFERENCES works(work_id),
    work_mapping_state TEXT NOT NULL,
    set_edition_id TEXT NOT NULL REFERENCES set_editions(set_edition_id),
    local_set_id TEXT NOT NULL REFERENCES local_sets(local_set_id),
    localization_id TEXT NOT NULL REFERENCES localizations(localization_id),
    card_release_id TEXT NOT NULL,
    artwork_group_id TEXT REFERENCES artworks(artwork_group_id),
    physical_printing_id TEXT,
    source_printing_id TEXT,
    finish_unit_id TEXT REFERENCES finish_units(finish_unit_id),
    source_claim_refs_json TEXT NOT NULL,
    card_name TEXT NOT NULL,
    local_card_name TEXT,
    local_set_code TEXT,
    local_set_name TEXT,
    collector_number TEXT,
    collector_number_denominator TEXT,
    collector_number_sort_key TEXT NOT NULL,
    edition TEXT CHECK (edition IN ({edition})),
    edition_assignment_status TEXT NOT NULL CHECK (edition_assignment_status IN ('assigned', 'not-applicable')),
    finish_verification_status TEXT NOT NULL CHECK (finish_verification_status IN ({finish-verification})),
    finish TEXT CHECK (finish IN ({finish})),
    finish_family TEXT CHECK (finish_family IN ({finish})),
    finish_group_id TEXT NOT NULL,
    foil_pattern TEXT CHECK (foil_pattern IN ({foil-pattern})),
    distribution_json TEXT,
    card_size TEXT NOT NULL CHECK (card_size IN ({card-size})),
    error_class TEXT CHECK (error_class IN ({error-class})),
    rarity_json TEXT NOT NULL,
    completeness_status TEXT CHECK (completeness_status IN ({completeness})),
    completeness_evidence_json TEXT,
    release_date TEXT,
    release_date_precision TEXT CHECK (release_date_precision IN ({date-precision})),
    release_approximate INTEGER NOT NULL CHECK (release_approximate IN (0, 1)),
    release_sort_key TEXT NOT NULL,
    image_asset_id TEXT REFERENCES assets(asset_id),
    image_scope TEXT NOT NULL CHECK (image_scope IN ('exact-printing', 'card-release', 'legacy-product', 'unknown')),
    correction_link TEXT NOT NULL,
    artist TEXT,
    language_provider_id TEXT REFERENCES providers(provider_id),
    language_corroborated INTEGER CHECK (language_corroborated IN (0, 1)),
    language_checkable INTEGER CHECK (language_checkable IN (0, 1)),
    date_source_json TEXT
) STRICT;

CREATE INDEX printings_browse ON printings(localization_id, local_set_code, collector_number_sort_key);

-- One predecessor checklist id an item carries (the old tracker key).
CREATE TABLE printing_legacy_ids (
    item_id TEXT NOT NULL REFERENCES printings(item_id),
    legacy_checklist_id TEXT NOT NULL UNIQUE,
    PRIMARY KEY (item_id, legacy_checklist_id)
) STRICT, WITHOUT ROWID;

-- One stamp or marking printed on an item, in printed order.
CREATE TABLE printing_markings (
    item_id TEXT NOT NULL REFERENCES printings(item_id),
    marking_order INTEGER NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ({marking-kind})),
    role TEXT NOT NULL CHECK (role IN ({marking-role})),
    text TEXT NOT NULL,
    PRIMARY KEY (item_id, marking_order)
) STRICT, WITHOUT ROWID;

-- One source link of an item (its evidence and source URLs).
CREATE TABLE printing_source_links (
    item_id TEXT NOT NULL REFERENCES printings(item_id),
    url TEXT NOT NULL,
    PRIMARY KEY (item_id, url)
) STRICT, WITHOUT ROWID;

-- One prepared gallery image of an item (reviewed crop recipe and its responsive sizes).
CREATE TABLE gallery_images (
    item_id TEXT PRIMARY KEY REFERENCES printings(item_id),
    recipe TEXT NOT NULL,
    media_kind TEXT NOT NULL CHECK (media_kind IN ('render', 'photo')),
    scope TEXT NOT NULL CHECK (scope IN ('exact-printing', 'representative')),
    source TEXT NOT NULL,
    images_json TEXT NOT NULL,
    stamp TEXT  -- what a representative image does not show, written onto it ("Reverse Holo")
) STRICT;

-- One card release's artwork group in the gallery.
CREATE TABLE artwork_groups (
    card_release_id TEXT PRIMARY KEY,
    artwork_group_id TEXT NOT NULL REFERENCES artworks(artwork_group_id)
) STRICT, WITHOUT ROWID;

-- One open gallery research hypothesis, shown beside the printing it varies.
CREATE TABLE gallery_placeholders (
    id TEXT PRIMARY KEY,
    base_item_id TEXT NOT NULL REFERENCES printings(item_id),
    finish TEXT NOT NULL CHECK (finish IN ({finish})),
    foil_pattern TEXT CHECK (foil_pattern IN ({foil-pattern})),
    distribution TEXT,
    status TEXT NOT NULL,
    note TEXT,
    sources_json TEXT NOT NULL
) STRICT, WITHOUT ROWID;

-- One Cardmarket product of the legacy candidate universe (marketplace context, not evidence).
CREATE TABLE legacy_products (
    product_id INTEGER PRIMARY KEY,
    card_name TEXT NOT NULL,
    set_code TEXT NOT NULL,
    collector_number TEXT,
    set_name TEXT NOT NULL,
    rarity TEXT,
    variant_token TEXT NOT NULL,
    variant_name TEXT,
    variant_name_source TEXT,
    card_key TEXT,
    market TEXT NOT NULL,
    is_code_card INTEGER NOT NULL CHECK (is_code_card IN (0, 1)),
    artist TEXT,
    artist_source TEXT,
    artist_source_url TEXT,
    image_path TEXT NOT NULL,
    image_url TEXT NOT NULL,
    cardmarket_url TEXT NOT NULL,
    axes_json TEXT NOT NULL
) STRICT;

-- One collection-owner decision; only these settle an absence (verification/owner_adjudications.json).
CREATE TABLE owner_adjudications (
    adjudication_id TEXT PRIMARY KEY,
    unit_id TEXT NOT NULL UNIQUE REFERENCES language_claims(unit_id),
    decision TEXT NOT NULL CHECK (decision IN ({claim-status})),
    authority TEXT NOT NULL,
    basis TEXT NOT NULL,
    decided_at TEXT NOT NULL,
    rationale TEXT NOT NULL,
    evidence_refs_json TEXT NOT NULL
) STRICT;

-- One legacy language claim (unit): does this product exist in this language, and on what evidence.
CREATE TABLE language_claims (
    unit_id TEXT PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES legacy_products(product_id),
    language_code TEXT NOT NULL REFERENCES languages(language_code),
    repository_verdict TEXT NOT NULL CHECK (repository_verdict IN ({claim-verdict})),
    application_status TEXT NOT NULL CHECK (application_status IN ({claim-status})),
    adjudication_id TEXT REFERENCES owner_adjudications(adjudication_id),
    provider_id TEXT REFERENCES providers(provider_id),
    corroborated INTEGER CHECK (corroborated IN (0, 1)),
    source_url TEXT,
    source_ref TEXT,
    source_type TEXT,
    evidence TEXT,
    evidence_granularity TEXT CHECK (evidence_granularity IN ({granularity})),
    evidence_inference TEXT,
    checked_at TEXT,
    editions_json TEXT NOT NULL,
    UNIQUE (product_id, language_code),
    CHECK (application_status <> 'not-printed' OR adjudication_id IS NOT NULL)
) STRICT;

-- One legacy release row: a product's edition run and its release date source.
CREATE TABLE release_rows (
    row_id TEXT PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES legacy_products(product_id),
    edition TEXT CHECK (edition IN ({edition})),
    release_date TEXT NOT NULL,
    date_precision TEXT NOT NULL CHECK (date_precision IN ({date-precision})),
    date_approximate INTEGER NOT NULL CHECK (date_approximate IN (0, 1)),
    date_sort TEXT NOT NULL,
    source_provider_id TEXT REFERENCES providers(provider_id),
    source_url TEXT,
    source_page TEXT,
    source_field TEXT
) STRICT, WITHOUT ROWID;

-- One card-number x language finish unit and its finish evidence state.
CREATE TABLE finish_units (
    finish_unit_id TEXT PRIMARY KEY,
    card_name TEXT NOT NULL,
    set_code TEXT NOT NULL,
    collector_number TEXT,
    language_code TEXT NOT NULL REFERENCES languages(language_code),
    applicability_status TEXT NOT NULL CHECK (applicability_status IN ('applicable', 'not-applicable')),
    availability_status TEXT NOT NULL CHECK (availability_status IN ({unit-availability})),
    completeness_status TEXT NOT NULL CHECK (completeness_status IN ({completeness})),
    product_mapping_status TEXT NOT NULL CHECK (product_mapping_status IN ({unit-mapping})),
    pattern_status TEXT NOT NULL,
    available_finishes_json TEXT NOT NULL,
    finish_status_json TEXT NOT NULL,
    unresolved_json TEXT NOT NULL
) STRICT, WITHOUT ROWID;

-- One legacy product a finish unit's claim names, with that claim's status.
CREATE TABLE finish_unit_products (
    finish_unit_id TEXT NOT NULL REFERENCES finish_units(finish_unit_id),
    product_id INTEGER NOT NULL REFERENCES legacy_products(product_id),
    claim_status TEXT NOT NULL CHECK (claim_status IN ({claim-verdict})),
    PRIMARY KEY (finish_unit_id, product_id)
) STRICT, WITHOUT ROWID;

-- One finish-store printing; item_id is the item that carries it, if any.
CREATE TABLE finish_printings (
    printing_id TEXT PRIMARY KEY,
    item_id TEXT UNIQUE REFERENCES printings(item_id),
    finish_unit_id TEXT NOT NULL REFERENCES finish_units(finish_unit_id),
    finish TEXT NOT NULL CHECK (finish IN ({finish})),
    finish_family TEXT CHECK (finish_family IN ({finish})),
    foil_pattern TEXT CHECK (foil_pattern IN ({foil-pattern})),
    card_size TEXT NOT NULL CHECK (card_size IN ({card-size})),
    verification_status TEXT NOT NULL CHECK (verification_status IN ({finish-verification})),
    distribution_json TEXT,
    markings_json TEXT NOT NULL,
    product_id INTEGER REFERENCES legacy_products(product_id),
    release_date TEXT,
    image_path TEXT,
    physical_printing_id TEXT
) STRICT, WITHOUT ROWID;

-- One source a finish printing cites, in recorded order; source_json is the record verbatim.
CREATE TABLE finish_printing_sources (
    printing_id TEXT NOT NULL REFERENCES finish_printings(printing_id),
    source_order INTEGER NOT NULL,
    provider_id TEXT REFERENCES providers(provider_id),
    url TEXT,
    identity_url TEXT,
    source_type TEXT NOT NULL,
    evidence TEXT NOT NULL,
    authority_class TEXT,
    coverage TEXT,
    retrieved_at TEXT,
    source_json TEXT NOT NULL,
    PRIMARY KEY (printing_id, source_order)
) STRICT;

-- One owner decision on the finishes of one card in one language, or of every card of a set that has no
-- decision of its own (number null). An empty number names an unnumbered card.
CREATE TABLE finish_adjudications (
    adjudication_id TEXT PRIMARY KEY,
    finish_unit_id TEXT REFERENCES finish_units(finish_unit_id),
    set_code TEXT NOT NULL,
    number TEXT,
    language TEXT NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('finish-complete', 'set-finish-rule')),
    available_finishes_json TEXT NOT NULL,
    rejected_finishes_json TEXT,
    authority TEXT NOT NULL,
    basis TEXT NOT NULL,
    decided_at TEXT NOT NULL,
    rationale TEXT NOT NULL,
    evidence_refs_json TEXT NOT NULL
) STRICT;

-- One owner rule that settles the finishes of a rarity class; regions, excepted sets and the release
-- dates it runs from and before limit it (null: no limit).
CREATE TABLE rarity_finish_rules (
    adjudication_id TEXT PRIMARY KEY,
    rarity_class TEXT NOT NULL CHECK (rarity_class IN ({rarity-class})),
    available_finishes_json TEXT NOT NULL,
    rejected_finishes_json TEXT NOT NULL,
    regions_json TEXT,
    except_sets_json TEXT,
    released_from TEXT,
    released_before TEXT,
    authority TEXT NOT NULL,
    basis TEXT NOT NULL,
    decided_at TEXT NOT NULL,
    rationale TEXT NOT NULL,
    evidence_refs_json TEXT NOT NULL
) STRICT;

-- One physical specimen the owner holds or inspected (verification/specimens.json). A photograph source
-- that is only a local filing path is left out.
CREATE TABLE specimens (
    specimen_id TEXT PRIMARY KEY,
    set_code TEXT NOT NULL,
    number TEXT,
    variant TEXT NOT NULL CHECK (variant IN ({specimen-variant})),
    language TEXT NOT NULL,
    held_by TEXT NOT NULL CHECK (held_by IN ({held-by})),
    held_by_note TEXT,
    inspected_from TEXT NOT NULL,
    observed TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    photograph TEXT,
    photograph_sha256 TEXT,
    photograph_source TEXT,
    photographed_by TEXT,
    photographed_by_basis TEXT,
    listing_url TEXT,
    same_card_as_specimen_id TEXT REFERENCES specimens(specimen_id),
    same_card_as_basis TEXT,
    physical_observation_json TEXT,
    observed_finish TEXT GENERATED ALWAYS AS (json_extract(physical_observation_json, '$.finish')) VIRTUAL,
    observed_foil_pattern TEXT GENERATED ALWAYS AS (json_extract(physical_observation_json, '$.foilPattern')) VIRTUAL
) STRICT;

-- One record a specimen backs, as the specimen cites it. item_id or unit_id is set where that reference
-- names a catalogue item or a language claim; with neither, no item is asserted.
CREATE TABLE specimen_citations (
    specimen_id TEXT NOT NULL REFERENCES specimens(specimen_id),
    cited_ref TEXT NOT NULL,
    item_id TEXT REFERENCES printings(item_id),
    unit_id TEXT REFERENCES language_claims(unit_id),
    PRIMARY KEY (specimen_id, cited_ref)
) STRICT, WITHOUT ROWID;

-- One index per foreign key that no key or index above already leads with; the build checks this.
CREATE INDEX local_sets_availability_group_id ON local_sets(availability_group_id);
CREATE INDEX release_events_provider_id ON release_events(provider_id);
CREATE INDEX set_editions_local_set_id ON set_editions(local_set_id);
CREATE INDEX set_editions_localization_id ON set_editions(localization_id);
CREATE INDEX set_editions_release_event_id ON set_editions(release_event_id);
CREATE INDEX set_edition_codes_provider_id ON set_edition_codes(provider_id);
CREATE INDEX set_relations_from_local_set_id ON set_relations(from_local_set_id);
CREATE INDEX set_relations_to_local_set_id ON set_relations(to_local_set_id);
CREATE INDEX set_relations_relation_type ON set_relations(relation_type);
CREATE INDEX set_relations_provider_id ON set_relations(provider_id);
CREATE INDEX printings_work_id ON printings(work_id);
CREATE INDEX printings_set_edition_id ON printings(set_edition_id);
CREATE INDEX printings_local_set_id ON printings(local_set_id);
CREATE INDEX printings_artwork_group_id ON printings(artwork_group_id);
CREATE INDEX printings_finish_unit_id ON printings(finish_unit_id);
CREATE INDEX printings_image_asset_id ON printings(image_asset_id);
CREATE INDEX printings_language_provider_id ON printings(language_provider_id);
CREATE INDEX artwork_groups_artwork_group_id ON artwork_groups(artwork_group_id);
CREATE INDEX gallery_placeholders_base_item_id ON gallery_placeholders(base_item_id);
CREATE INDEX language_claims_language_code ON language_claims(language_code);
CREATE INDEX language_claims_adjudication_id ON language_claims(adjudication_id);
CREATE INDEX language_claims_provider_id ON language_claims(provider_id);
CREATE INDEX release_rows_product_id ON release_rows(product_id);
CREATE INDEX release_rows_source_provider_id ON release_rows(source_provider_id);
CREATE INDEX finish_units_language_code ON finish_units(language_code);
CREATE INDEX finish_unit_products_product_id ON finish_unit_products(product_id);
CREATE INDEX finish_printings_finish_unit_id ON finish_printings(finish_unit_id);
CREATE INDEX finish_printings_product_id ON finish_printings(product_id);
CREATE INDEX finish_printing_sources_provider_id ON finish_printing_sources(provider_id);
CREATE INDEX finish_adjudications_finish_unit_id ON finish_adjudications(finish_unit_id);
CREATE INDEX specimens_same_card_as_specimen_id ON specimens(same_card_as_specimen_id);
CREATE INDEX specimen_citations_item_id ON specimen_citations(item_id);
CREATE INDEX specimen_citations_unit_id ON specimen_citations(unit_id);

-- One flat row per catalogue item to collect, with names resolved.
CREATE VIEW app_checklist AS
SELECT
    p.item_id, p.item_kind, p.progress_class, p.active, p.card_name, p.local_card_name,
    p.local_set_code AS set_code, p.local_set_name AS set_name, p.localization_id,
    l.display_name AS language, p.collector_number, p.collector_number_denominator,
    p.edition, p.edition_assignment_status, p.finish, p.finish_family, p.foil_pattern,
    (SELECT group_concat(m.text, '; ') FROM printing_markings m WHERE m.item_id = p.item_id) AS markings,
    json_extract(p.distribution_json, '$.name') AS distribution, p.card_size,
    json_extract(p.rarity_json, '$.display') AS rarity,
    p.finish_verification_status, p.completeness_status,
    p.release_date, p.release_date_precision, p.release_approximate,
    p.artist, a.path AS image_path, p.artwork_group_id, w.cameo
FROM printings p
JOIN localizations l USING (localization_id)
LEFT JOIN assets a ON a.asset_id = p.image_asset_id
LEFT JOIN artworks w USING (artwork_group_id);

-- One row per set edition: its set, localization, codes, availability and release with its source.
CREATE VIEW app_sets AS
SELECT
    e.set_edition_id, e.local_set_id, s.locality, e.localization_id, l.display_name AS language,
    s.local_set_code, s.local_set_name, s.base_set_code, e.printed_set_code, e.locality_marker,
    e.availability, e.release_date, e.release_date_precision, e.release_approximate,
    e.release_event_id, r.provider_id AS release_provider_id, r.source_url AS release_source_url,
    s.cardmarket_set_codes_json, s.availability_group_id,
    s.known_localization_ids_json
FROM set_editions e
JOIN local_sets s USING (local_set_id)
JOIN localizations l USING (localization_id)
LEFT JOIN release_events r USING (release_event_id);

-- One row per language claim with its product, provider grade and any owner adjudication.
CREATE VIEW app_language_claims AS
SELECT
    c.unit_id, c.product_id, lp.card_name, lp.set_code, lp.collector_number, lp.variant_token,
    lp.variant_name, lp.cardmarket_url, c.language_code, lg.source_name AS language,
    c.repository_verdict, c.application_status, pr.display_name AS provider,
    pr.authority_tier, c.corroborated, c.source_url, c.source_ref, c.source_type, c.evidence,
    c.evidence_granularity, c.evidence_inference, c.checked_at, c.adjudication_id,
    oa.decision AS adjudication_decision, oa.decided_at AS adjudication_decided_at,
    oa.rationale AS adjudication_rationale
FROM language_claims c
JOIN legacy_products lp USING (product_id)
JOIN languages lg USING (language_code)
LEFT JOIN providers pr ON pr.provider_id = c.provider_id
LEFT JOIN owner_adjudications oa ON oa.adjudication_id = c.adjudication_id;

-- One blank personal-tracker row per item; only current-known items start as wanted.
CREATE VIEW collection_tracker_seed AS
SELECT item_id, 0 AS have, CASE WHEN progress_class = 'current-known' THEN 1 ELSE 0 END AS wanted,
       0 AS quantity
FROM printings;

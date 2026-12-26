<!-- doc: role=whole-project audit snapshot; stage=history -->
# Snoredex project audit — 7 December 2026

**Verdict:** The catalogue at this revision builds reproducibly, the deployed catalogue matches it, and the registered photo originals check out. The most important problems are at the boundaries: private file locations made it into a public download, a tracker migration can report success without transferring state, and some public labels assert more than their source records do. None requires starting the catalogue over.

**Decisions first:** Review the public provenance fields before the next publication. Fix the migration’s success condition before recommending it to collectors. Then make the site use the same rules for dates, photographic attribution and counts as the catalogue. The findings below identify what would demonstrate a fix; no fix or publication was made in this audit.

**Snapshot:** Clean `main`, equal to fetched `origin/main`, at [`7d6f8e9b8282eff4e604b0c324546cdc449f2981`](https://github.com/m4s-ai/snoredex-data/commit/7d6f8e9b8282eff4e604b0c324546cdc449f2981). The public deployment manifest named that commit and `2026-12-07T16:08:09Z`; the downloaded catalogue’s byte digest matched. Photo comparisons used `m4s-ai/snoredex-photos` at `1dfedd2d30806654400023d7aa1f866e427fee35`. All numbers below describe these snapshots, not targets or claims of worldwide completeness.

**Subsequent handoff:** [Tracking issue #1349](https://github.com/m4s-ai/snoredex-data/issues/1349) links each finding and engineering follow-up to its acceptance checks. Use the tracker for current status; this report describes the pinned revision.

## Findings, in order of action

### 1. Local photo paths are in the live database — high, verified on Pages

**47 distinct absolute local paths** occur in the `photographSource` fields of 47 records in the [specimen register](../../data/specimens.json). The same count is present in `specimens.specimen_json` in the SQLite database downloaded from the public site. These are local filing details, not links a reader can use. They are intentionally not quoted here. This finding is about provenance text, not exposed credentials or GPS in a photograph.

**Why it crosses the boundary:** [The database builder](../../scripts/build.py) copies the specimen records verbatim. Omitting the register from the Pages file list therefore does not omit its contents. The existing publication audit passes; it is not a field-by-field privacy review of public downloads.

**Next decision:** Agree on a public-safe provenance identifier that preserves custody, SPEC ID and hash without publishing local storage details. Check the source register, unpacked database and public handoff together. Review existing copies and history separately: replacing a download cannot retract earlier copies. Do not silently rewrite history or discard evidence.

### 2. Tracker migration can report a transfer it did not make — high, reproduced

A collector with an older destination tracker can run `migrate` against a newer catalogue. In a disposable test, the catalogue mapped a legacy ID to a new item, but the destination tracker had not yet been synced to include it. Its legacy state was “have”, quantity 2, with a note. Migration exited **0** and reported **“1 items carried state”**. The destination contained no such row. The old file remained intact; the danger is trusting the success message and discarding the old tracker.

[The migration](../../scripts/collection.py) checks that the catalogue can map the legacy ID, then counts planned updates, not destination rows actually updated. **Acceptance:** for a stale destination, refuse the migration with no partial writes and explain that sync is needed, or sync safely as part of migration. Report success only when every claimed transfer is present. Add this case alongside the existing unknown-ID tests.

### 3. “Owner photo” sometimes means “card held by the owner” — high for attribution

The collection headline says **233 owner photos**. That is a count of verified printing rows whose asset points to an owner-*held* specimen: 229 distinct specimen IDs. On **44 of those rows** (40 distinct specimens) the structured photographer field is absent. Six of the 233 rows also use a `card-release` rather than `exact-printing` image. The grid can replace the reference badge with “Owner photo”. This does **not** establish that a third party took any particular photo; it means the label is not justified by the field used to select it.

[The builder’s `owner_photo_items` and `index_page`](../../scripts/build.py) use custody; [the exporter’s owner-photo selector](../../scripts/owner_photo.py) requires documented authorship and an exact printing. The [data guide](../../DATA-GUIDE.md) explicitly distinguishes the photographer from the holder. **Acceptance:** count and label what the owner wants measured (photographs or printings with a photograph); keep authorship and representativeness independent. Use an owner-held specimen with unknown photographer and a reused representative image as tests. Do not infer missing credits in bulk.

### 4. Detail pages invent release dates for two printings — high for catalogue accuracy

| Printing | Catalogue and list | Detail page in packaged site |
|---|---|---|
| German CL 33/95, `item-370762b3-59f8-57cd-bb87-072f8b284a85` | Explicitly unknown | 13 Apr 2011 |
| English SSH 141/202, `item-ee36f0fc-4af7-46d5-98ba-82d8182e5b1a` | Explicitly unknown | 7 Feb 2020 |

Both dates shown are launch dates of the respective **sets**, not established dates for these printings. [The builder](../../scripts/build.py) distinguishes an omitted item date (inherit) from an explicitly null item date (unknown). [The detail page](../../site/card.js) tests whether the date is truthy and inherits in both cases. Separately, filtering the grid or matrix to unknown dates displays the internal sort year **9999** in group headers; the list correctly says “Undated”.

**Acceptance:** test an omitted date, an explicit null and a dated override through the list, grid, matrix and detail page. No view should turn an ordering value or another release’s date into evidence. These are display fixes; do not change the source dates to satisfy the UI.

### 5. The public statistics and SQL example mix historical rows with current ones — medium

* The research panel calls **876** rows “current-known checklist items”. [The count](../../scripts/build.py) comes from `legacyCompatibility.counts.legacyRows`, explicitly defined as historical in the data guide. There are **924** active current-known items. Similarly, **638** “current-known finish units” includes **77** units marked `not-applicable`, and **554** “confirmed finishes” counts units with confirmed availability, not individual finishes.
* The first [database example](../../DATABASE.md) promises Japanese printings “still to collect”. Its catalogue-only query returns **86** rows, **4 inactive**. Even the 82 active rows describe what is known, not what a particular collector needs; only a personal tracker knows that.

**Acceptance:** label each statistic with the thing counted and its population. Show separate examples for active catalogue printings and active tracker rows with status `need`. Test the wording and query against a retired item; do not remove the historical rows.

### 6. The published consumer fixture fails its own fingerprint check — medium, reproduced

The real collector JSON **and** the nested `catalogue` in the [consumer fixture](../../collector_catalogue.fixture.json) validate against the published Draft 2020-12 schema. Only the real catalogue passes [the builder’s canonical fingerprint calculation](../../scripts/build.py). For the fixture, the recorded digest starts `5466755e9772`; the computed one starts `869453fd1a46`. An importer that checks integrity can reject the example while accepting production data. A schema-valid hash string is not proof of a matching hash.

**Acceptance:** run the production fingerprint function against the fixture’s **nested catalogue**, not its outer test-case envelope, as part of the gate. If an invalid example is needed for a refusal test, label it separately. Keep the versioned schema and example in consumer tests as well as validating the canonical model.

### 7. A collector cannot search by the name printed on many cards — medium, reproduced

In mobile Chromium against the Pages artifact, searches for **Relaxo** and **Ronflex** each returned **0 of 924** rows. The corresponding terms occur in `localCardName` on **100** and **99** of those printings. The generated search strings also had no match for `カビゴン`, present in 82 localized names. The detail page already knows the local name. [`row_search`](../../scripts/build.py) indexes the canonical card name but not the local one; [the UI](../../site/app.js) searches only that generated string.

**Acceptance:** search both names and keep the existing set, number and language filters. Test a Western localized name, a non-Latin name and an English name across views. This needs no new card research.

### 8. The image notice no longer describes all distributed material — medium, owner review

[The CardCorpus notice](../../THIRD_PARTY_NOTICES.md#cardcorpus-comparison-snapshot) says “No CardCorpus images are redistributed.” That is a fair distinction for the local comparison snapshot **alone**, but it reads as a project-wide assurance. The [CSV5C 115 evidence packet](../evidence/csv5c-115-master-ball-20261207/README.md) retains a CardCorpus-sourced AVIF, records the pixel-equivalent SPEC-1339 PNG, and identifies the watermark. The verified Pages artifact includes `images/previews/SPEC-1339.png`, even though the image was excluded from the prepared gallery. Keeping it out of the gallery did not keep its preview off Pages.

**Acceptance:** distinguish comparison **data** from images retained as evidence and from derivatives actually distributed. Review the intended basis, attribution and permitted surfaces for this specimen with the owner. The dataset licence and the owner’s approval are not, by themselves, a determination of image rights. This audit makes no infringement determination.

### 9. An inbox outage can leave the overview saying “online” — medium, reproduced offline

The [inbox guide](../../apps/photo_inbox/README.md) says that when the public site cannot be read, nothing counts as online. With a stand-in fetcher, a successful read followed by a failed refresh produced **both** a site error and stage `online` for the previously matched item. [`Catalogue.published`](../../apps/photo_inbox/overview.py) records the error but keeps the last good mapping, which `stage` still uses. This concerns the dashboard, not proof that the runner would publish or post incorrectly.

**Acceptance:** either show “last verified at …” with a stale marker or withhold the online stage until reverified. Test success → outage → recovery, not only an outage on first load.

### 10. The archive-backed preview regression fails on this Linux toolchain — medium, reproduced

The synthetic intake suite passed. Running `verification/photo_inbox/test_intake.py --photos` against the real public archive did not: SPEC-1125’s three gallery WebPs matched byte for byte, but its PNG preview did not. The committed PNG is 121,451 bytes; the rebuild is 123,168. Both decode to the **same 360 × 517 pixels and ICC profile**. Only the compressed PNG image-data chunk differs; even its decompressed bytes agree. This is a reproducibility failure, not a damaged photo or an incorrect crop.

This used the locked Pillow 13.0.0 on Linux x86-64, Python 3.12.13, outside the accepted container. The cause of the encoder difference was not established. **Acceptance:** rerun the archive-backed test in the accepted image and a supported contributor environment. If byte identity is required, specify and test the encoder environment that yields it. Otherwise distinguish immutable hashes of retained files from pixel-equivalent regeneration. Do not refresh committed images merely to turn one machine’s test green.

## What the rest of the audit established

| Area | Evidence and limits |
|---|---|
| Evidence model and coverage | 1,001 retained items: 924 active verified printings, one active research candidate and 76 inactive. Of 794 frozen-baseline language claims, 619 are established, 98 adjudicated not printed, 75 out of scope and two need evidence. U0469 and U0471 illustrate why consumers must not equate the raw `confirmed` verdict with established existence; U0112 links its absence to a dated owner decision. The CSV5C packet separates what is legible on a face from the source for its foil pattern. These are useful safeguards, not proof that every individual research judgement is correct. |
| Images and gallery | The 1,249 registered originals with a photograph passed the project’s hash and GPS checks. All 4,762 files under `images/` decoded; the 1,974 distinct registered gallery derivatives matched their hashes and declared dimensions. Of 924 active verified items, 371 have an exact prepared gallery image, 354 a representative one and 199 no prepared gallery association; these can still have table previews. Byte equality is not a visual sign-off on identity, cropping or finish. |
| Build and consumers | The full observational gate and its negative model tests pass on Python 3.11.15; both committed SQLite databases pass integrity and foreign-key checks. Builds compare SQLite logically rather than by platform-dependent bytes. The JSON, SQLite, local CardCorpus comparison, tracker and web UI serve different readers; their counts should not be forced to agree when they count different things. |
| Public site and performance | The packaged site verified at 5,427 files, about 408 MiB, below the 900 MiB ceiling. A single detail view fetches five complete JSON files totalling **4,034,899 uncompressed bytes** before rendering (not a measured network transfer time). The unfiltered binder also built **953 hidden table rows** on the test device viewport. Measure cold detail navigation and view switching on a real phone before optimizing. Per-card static facts in the already-generated share pages, and not building inactive views, are alternatives to adding a backend. |
| Inbox and operations | Reviewed intake, metadata reduction, picker/corners, frozen posting orders, nightly batch, retries, permalink import, Docker and update instructions. Synthetic runner and batch tests exercise interrupted work against stand-ins. The image pins its base digest and Python lock; OS packages can move. The service relies on a trusted LAN: Compose publishes the port without selecting a host interface. Host routing, access policy, private backups, connected accounts and actual owner approvals cannot be verified from this checkout. |
| CI, publication and governance | The manual publication checks owner decisions and real repository visibility; the release workflow tests the checkout on Linux and Windows and hands off a verified artifact. The audited head’s [main-push run](https://github.com/m4s-ai/snoredex-data/actions/runs/47861950659) ran the published-history job, **not** the OS matrix. Both OS jobs and deployment passed in the separate [Pages run](https://github.com/m4s-ai/snoredex-data/actions/runs/47861952998). The strict artifact list is useful; finding 1 shows why allowed **contents** matter as much as allowed filenames. |
| Documentation and maintenance | Reviewed entry points, evidence and consumer contracts, operating guides, skills, historical audit and their connections to tests. Licence texts and the correction route are present. The history and retained source packets should stay distinguishable from current instructions. The Python complexity baseline has no exceptions, but function-level scores do not bound the number of systems a change touches: the same fact is independently interpreted in Python, SQL, JS and the inbox. |

## Engineering priorities after the immediate fixes

1. **Test one fact across outputs.** Start with a small fixture containing an explicitly unknown release date, an owner-held photo with unknown photographer, a retired item and a representative image. Assert what a reader sees in JSON, SQL and each web view. The existing mutation suite is valuable; these tests cover a different failure mode.
2. **Prove recovery, not just restart.** The private data volume holds raw photos, assignment approvals, frozen orders and batch state that cannot all be recovered from Git. The operations guide covers retries and container rollback; I found no backup-and-restore drill for losing that volume. Document what to back up, who may restore it, and how to verify in isolation without sending a post. Also isolate unreadable job records: `all_jobs` currently collects the entire list before `ready_jobs` can select healthy work, and the nightly loop has no outer exception guard. This is a code-review concern, not an observed Homelab failure.
3. **Keep research debt separate from software defects.** The 807 active items marked `positive-evidence-only` need no blanket “completion” edit. Use exact evidence to close individual gaps. The open tracker work at the snapshot includes [regional dates](https://github.com/m4s-ai/snoredex-data/issues/584), [specific unresolved variants](https://github.com/m4s-ai/snoredex-data/issues/592) and the [CardCorpus handoff](https://github.com/m4s-ai/snoredex-data/issues/1271). None blocks correcting what the software says about the evidence already in hand.

## Verification record

* `scripts/regen.py --check` without path-based skipping: **17/17** steps; **79/79** model rules, one negative case per rule, and committed-output parity. `scripts/publish.py --out _site` and `--verify` ran only in a disposable checkout. No deployment was requested.
* `verification/publication_audit.py` passed on the pinned candidate and its ancestry. The separate hosted run covered the fetched published refs. These results establish compliance with the scanner’s policy, not the absence of all identifying material.
* `verification/test_site.py`: **142/142** Chromium checks with the pinned Playwright and Liberation fonts available. Before adding those fonts to the isolated runtime, the 481 px table overflowed its scroll container by 26 px and that one assertion failed. Treat this as a font-sensitive layout edge, not a failing hosted release. Separate mobile checks against the packaged artifact reproduced findings 4 and 7.
* Inbox `test_app.py`, `test_intake.py`, `test_number_check.py`, `test_runner.py`, `test_night_batch.py`, `test_posting.py` and the Instagram package tests ran locally with synthetic inputs; the real-archive intake exception is finding 10. The app suite lacked a local Tesseract executable: its real OCR readings were **not** exercised here. The earlier hosted [inbox image and suites run](https://github.com/m4s-ai/snoredex-data/actions/runs/47821970250) is separate evidence, not a live Homelab test.
* Independently checked the JSON schema and fingerprints, tracker migration with expendable databases, image hashes/dimensions, selected evidence chains, and live catalogue/database downloads. All experiments used public or synthetic inputs. No live marketplace refresh, private inbox inspection, social post, new issue, PR or deployment was performed.

**Scope limit:** This is a project-wide engineering and data-consumer audit, not a re-adjudication of every card, external source, photograph or licence. It does not certify screen-reader usability, backup recoverability, rights clearance or production infrastructure. The audit itself produced this report; tracking and remediation are separate work.

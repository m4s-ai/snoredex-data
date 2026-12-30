# Gallery gap rounds and whole-gallery acceptance

Gap rounds close selected image gaps; the whole-gallery acceptance reviews every current gallery
group. Both began as [#481](https://github.com/m4s-ai/snoredex-data/issues/481) and
[#482](https://github.com/m4s-ai/snoredex-data/issues/482), which are closed; a new round names its
own issue. Run from an isolated data checkout with a current, independent checkout of the photo
archive. Image preparation uses Pillow. Browser checks require Pillow, Playwright and Chromium.

The public gallery is integrated into the collection's grid and binder; `gallery.html` redirects
to that grid. The internal inventory comes directly from canonical data and shared card records.
It retains finish candidates and research hypotheses for contact-sheet review. Those entries do
not appear as confirmed printings in the public collection.

For the dated decisions and source packets, see the [gallery research index](evidence/issue-481-completion-20261116/README.md#round-records).

## Run or resume a round

1. Use the next frozen round directory or create its target list with
   `python verification/gallery_workflow.py freeze --out DIR/targets.json --round N ID...`.
   Select active image gaps; about twenty keep a round reviewable, more is fine when they belong together.
2. Check registered owner and third-party originals first, then research alternatives. The owner's
   own photograph of the printing always wins when it shows the complete face at gallery size
   (owner decision, 2026-11-23). Review
   the actual language, number, edition, finish cues, marks, completeness and effective face width.
   Record one decision per `itemId` in the `targets` array of `source-review.json`. Selected rows
   use `"decision": "selected"`, the reviewed `candidateId` and `"scope": "representative"` or
   `"exact-printing"`. A gap uses
   `"decision": "needs-image"` and a concrete `reason`. Keep URLs and hashes with the reviewed sources.
3. Follow [specimen intake](../.agents/skills/snoredex-specimen-intake/SKILL.md) for immutable
   archive originals, GPS handling and reserved IDs. Provide `registry-additions.json` with the
   `specimens` array. In `intake.json` provide `round`, `acceptedAssociationCount` and `intake`.
   Each intake row carries `candidateId`, `specimenId`, `itemIds`, `setEditionId`, `localSetCode`,
   `number`, `languageCode`, `scope`, `mediaKind`, `photograph`, `photoRepositoryPath`,
   `photoRepositorySha256`, `originalSourceSha256`, `originalBytesUnchanged` and `sourceUrl`.
   Intake hashes are raw SHA-256 hex. Use the complete printed number. Use existing specimen IDs
   for identical originals. For an already prepared representative image, put `itemId`,
   `specimenId` and `"scope": "representative"` in `reusedSpecimens`. The source must come
   from the same release and have matching edition, distribution, marks and size. When preparing
   new renditions for a registered specimen, supply its original register record unchanged.
   The specimen must cite the item through its printing, finish unit, or source claim. If it
   already has a canonical specimen preview, rendering preserves that preview's bytes.
4. Run `python verification/gallery_workflow.py render DIR --candidate KEY --specimen SPEC-ID --source FILE`.
   Use the whole canvas only if it holds a complete, upright face. Add
   `--corners X1 Y1 X2 Y2 X3 Y3 X4 Y4` for perspective correction, clockwise from top left in
   native pixels. Inspect the final face and derivatives before applying.
5. After authorized intake, update the photo checkout's remote-tracking `origin/main` and
   run `python verification/gallery_workflow.py status DIR --photos PHOTO_CHECKOUT`.
   `archived` refers to the recorded bytes at that fetched ref. Investigate `local-only`
   or `missing` before retrying. Add `--report REPORT` to compare a previous verification with
   the current inputs. Use
   `python verification/gallery_workflow.py apply DIR --photos PHOTO_CHECKOUT`.
   Replaying apply with the same inputs reuses identical rows and files. Conflicts stop the
   command. Apply manages gallery associations, derivatives, gallery assets and the specimen
   register. Existing specimen records and their order are preserved; new records are appended.
   Preparation writes only under `verification/cache/`; apply copies the reviewed files without
   cleaning existing image directories. Use the established specimen/evidence process for any
   primary image or claim change.
6. Run `python verification/table_thumbs.py` for the table's small pictures and regenerate with
   `python scripts/regen.py`. Then run
   `python verification/gallery_workflow.py verify DIR --photos PHOTO_CHECKOUT --report REPORT`.
   This checks the current release gate, originals, local artifact and all round targets
   on desktop and mobile in the collection grid, card details and eight binder layouts. A contact
   sheet retains the full internal inventory; `internalOnlyIds` names sampled entries that have
   no public collection tile. The report pins
   the verified checkout. Reverify after changing the inputs. Check publication history after
   committing and follow the usual authorization rules for PRs and pushes.

Use `check DIR --photos PHOTO_CHECKOUT` for a read-only round comparison with canonical
rows, image hashes and the photo archive. `--repo DATA_CHECKOUT` before the command selects a
separate checkout.

## Whole-gallery acceptance

1. Run `python verification/gallery_workflow.py audit --photos PHOTO_CHECKOUT --report REVIEW/technical.json`.
   It checks the current active inventory, separates research hypotheses, checks the release gate
   and archive, and builds and verifies the local publication artifact. It checks full grid
   membership of verified printings and samples every artwork group and available image scope.
   Public samples are checked on desktop and mobile in the grid, card details and eight binder
   layouts; research entries remain in the contact sheets. It also runs the complete browser suite.
   The report includes the exact sample IDs and leaves visual acceptance pending.
2. Review all groups in `REVIEW/contact-sheets.html` for orientation, framing, colour, sharpness,
   identity, source priority and the representative label. Keep the generated packet in
   local scratch space or a repository cache. Consult original sources for ambiguous
   cases. Regenerate the packet after corrections. Review the dependencies the round's issue links.
3. Record a JSON object with `reviewedGroups` (group IDs from `REVIEW/group-inventory.json`),
   `imageNeeds` (every remaining item or hypothesis ID mapped to a reason), `reviewer`, `checkedAt`
   and the `basis` from the technical report. Run
   `python verification/gallery_workflow.py sign-off --report REVIEW/technical.json --review REVIEW/visual.json --out REVIEW/acceptance.json`.
   A stale or incomplete report cannot record acceptance. Use the evidence to update the issue
   when authorized. Live publication is a separate owner action.

<!-- doc: role=frozen whole-gallery completion inventory and work plan; stage=task -->
# Gallery completion plan, #481 / #482

`inventory.json` is the historical freeze at `bb563f20`, before round10: 940 active physical items, 261 prepared images and 679 image needs. Twenty-five needs already had reviews in rounds05–09. The other654 stable IDs form fixed rounds10–42, at most20 targets each. Two research hypotheses are separate from physical printings.

Current item assignments resolve those frozen IDs against current canonical data. Main `2dd6af0b` is integrated; the earlier normalization of x-set metadata into base sets does not change frozen target membership. `progress.json` proves stable IDs and preserved collector identity fields.

The merged rounds05–20 checkpoint recorded source decisions and canonical integration: 262 fixed targets, 166 new gallery associations (11 exact,155 representative), and96 reviewed image needs. One clearer Russian reverse photo replaces an older gallery crop separately. At that checkpoint there were410 prepared active images and530 active physical image needs. Rounds21–42 were then given434 fixed targets. The round validation reports record the actual final checks; contact sheets alone do not establish acceptance.

`acquisition-index.json` retains the initial bounded retrieval of existing TCGdex links. Its160 native faces were visually inspected: six Dustox/TG10 routing mismatches and one soft render are rejected;153 passed preliminary identity/quality review. Initial no-image responses and server errors never establish absence. `browser-acquisition.json` records the subsequent normal-browser route for66 server failures, yielding48 further native images with preliminary visual review and18 unresolved/no-image outcomes. Actual assignments require retained-photo priority and the per-target decisions in each completed round; later-round downloads are not blanket acceptance.

`language-metadata-audit.json` records correction of26 new intake records whose helper selected the set-code segment instead of the language segment. All83 intake sources in rounds12–20 now pass an independent language/target/asset-prefix check. Original bytes and finish/ownership assertions are unchanged. All88 prepared source instances retain native face width up to1200px; the round preparation records carry reproducible pixel and encoding proof.

The checkpoint through round 20 was merged as PR593 (147a388d). Work resumed on a new branch from main 28c6e3f1. Rounds 21 through 42 add 314 gallery associations (26 exact, 288 representative) and document 120 image needs. At that checkpoint the gallery had images for 724 of 940 active physical items. All 42 fixed rounds have been reviewed. See [progress.json](progress.json) for the frozen counts and [image-needs.json](image-needs.json) for the remaining card photographs, the research hypotheses and the artwork groups covered by #482.

## Round records

Use the range links for the original round narratives. The later packets record their decisions and validation as JSON.

| Rounds | Decisions and evidence |
|---|---|
| 01–04 | [Round notes and source packets](rounds-01-04.md) |
| 05–10 | [Round notes and source packets](rounds-05-10.md) |
| 11–16 | [Round notes and source packets](rounds-11-16.md) |
| 17–26 | [Round notes and source packets](rounds-17-26.md) |
| 27–30 | [27](../issue-481-gallery-gap-27-20261116/source-review.json) · [28](../issue-481-gallery-gap-28-20261116/source-review.json) · [29](../issue-481-gallery-gap-29-20261116/source-review.json) · [30](../issue-481-gallery-gap-30-20261116/source-review.json) |
| 31–34 | [31](../issue-481-gallery-gap-31-20261116/source-review.json) · [32](../issue-481-gallery-gap-32-20261116/source-review.json) · [33](../issue-481-gallery-gap-33-20261116/source-review.json) · [34](../issue-481-gallery-gap-34-20261116/source-review.json) |
| 35–38 | [35](../issue-481-gallery-gap-35-20261116/source-review.json) · [36](../issue-481-gallery-gap-36-20261116/source-review.json) · [37](../issue-481-gallery-gap-37-20261116/source-review.json) · [38](../issue-481-gallery-gap-38-20261116/source-review.json) |
| 39–42 | [39](../issue-481-gallery-gap-39-20261116/source-review.json) · [40](../issue-481-gallery-gap-40-20261116/source-review.json) · [41](../issue-481-gallery-gap-41-20261116/source-review.json) · [42](../issue-481-gallery-gap-42-20261116/source-review.json) |

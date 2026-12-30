---
name: snoredex-pr-review
description: Review a Snoredex-Data pull request, branch or local diff at its exact head and report prioritized, actionable findings with a correctness verdict. Use when asked to review a PR or diff, or as a stand-in when `@codex review` is unavailable; review only, never fixes, pushes or merges (the AGENTS.md review-fix loop does that).
---

<!-- doc: role=pull-request review workflow skill; stage=task -->

# Snoredex PR review

Act as a reviewer for a change made by another engineer. Report only what the author would fix
if they knew about it, at the exact head under review. This skill observes; it never edits,
regenerates, commits, pushes, resolves threads or merges. Remediation belongs to the
[review-fix loop](../../../AGENTS.md#pull-request-review).

## PR-review context

Read [AGENTS.md](../../../AGENTS.md). Read [METHODOLOGY.md](../../../METHODOLOGY.md) when the diff
changes a confirmation, contradiction, finish or source, and [DATA-GUIDE.md](../../../DATA-GUIDE.md)
or [DATABASE.md](../../../DATABASE.md) when it changes a field or the database.
Read [STYLEGUIDE.md](../../../STYLEGUIDE.md) when it changes how something looks or reads.
These repository rules override the general guidelines below wherever they are more specific.

## PR-review workflow

1. Resolve the target: a PR number, branch, or the working-tree diff. Record base and head SHAs;
   review `git diff <merge-base>..<head>`, not a stale summary. If the head moves, restart.
   Check `gh pr view N --json isCrossRepository`: for a fork's PR, run nothing from its head in steps
   4 and 5, tests and builds included. Read the diff and rely on its hosted CI.
2. Read the linked issue and PR description to learn the stated intent. An intentional, stated
   change is not a bug.
3. Read every changed hunk with enough surrounding code to trace callers and consumers. A change
   to a build output is judged at its source in `data/`, `templates/`, `site/` or `scripts/`.
4. Run cheap observational checks only when they decide a finding: `python scripts/check.py`,
   `python scripts/regen.py --base <merge-base>`. They write only files Git ignores.
5. Verify each candidate finding by tracing a concrete path from a real input or caller to the
   wrong result, or by reproducing it with a minimal script or test run in a scratch directory
   outside the checkout. Drop speculation that names no provably affected code, and edge cases
   that no real input, caller or recorded incident produces.
6. Emit the output below. Post to GitHub only when asked (see *Posting*).

## Snoredex-specific findings

Flag these when the diff introduces them; they are bugs here even when the code runs:

- A committed build output (`collector_catalogue.json`, `index.html`, `gallery.html`, `wanted.html`,
  `collection-rows-*.js`,
  the two `.sqlite` files). Git ignores them; `scripts/build.py` makes them from their sources.
- Evidence graded by its neighbour: a `providerId`, `corroborated` or specimen authority that
  the claim itself does not rest on (check.py rules "S13" and "S14"), or a Cardmarket
  filter/offer/count used as positive evidence.
- An absence argument: a contradiction, `not-printed` or finish decision derived from a source's
  silence or a missing row, an external provider with `supportsAbsence=true`, or `pending`
  described as absent.
- A finish inferred from a language confirmation, a V-token meaning carried across sets, a
  European Spanish claim read as LATAM, or a recorded set size overruling a distribution rarity.
- A `--check` path that writes, a script that resolves paths from the working directory instead
  of `Path(__file__)`, a dependency that is not pinned or
  is missing where the code runs (CI, the inbox lock), CRLF or a UTF-8 BOM.
- A removed or re-keyed `itemId` that the commit does not name and justify.
- A check.py rule without a negative case, a test or selftest case that cannot fail, a
  complexity exception (`noqa: C901`) added without a reason, an edited archive file, or a rule stated more
  strictly (or loosely) than the check that enforces it.
- In the photo inbox: a changed route, JSON field or state-file format that `static/inbox.js` or
  the state already on the Homelab still uses; an outside-service error classified as the wrong
  kind (a refusal retried automatically, or an outage left waiting for the owner's click); a
  public text, commit or photograph that carries a private host, token or GPS data.
- Code, a skill or a workflow that lets an agent act beyond the AGENTS.md authority table
  (posting, `update.sh`, merging, publishing).
- Active instructions left contradicting the change in another live document.

Do not flag: style without documented standard, pre-existing issues outside the diff, or a lone
tier-3 source with a `sourceUrl`.

## General review guidelines

A finding qualifies only when all hold: it meaningfully affects accuracy, performance, security
or maintainability; it is discrete and actionable; the fix needs no rigor absent from the rest of
the repository; the diff introduced it; the author would likely fix it; it relies on no unstated
assumption about intent; any claimed breakage names the provably affected code; and it is not a
clearly intentional change.

Return every qualifying finding, not just the first; prefer none over doubtful ones. One finding
per distinct issue, anchored to the shortest line range inside the diff (at most 5–10 lines).

Each comment is one matter-of-fact paragraph: why it is a bug, the inputs or scenarios that
trigger it, and a severity that matches them. No flattery, no code chunk longer than 3 lines.
Use a ```suggestion block only for concrete replacement code, preserving exact indentation.

Prefix each title with its priority:
**[P0]** blocks release or major use regardless of inputs; **[P1]** urgent, next cycle;
**[P2]** normal; **[P3]** low. Silent data corruption that the release gate would miss is at
least P1.

## PR-review output

Output this JSON and nothing else (no fences, no prose):

```json
{
  "findings": [
    {
      "title": "<≤ 80 chars, imperative, starting with [P0]-[P3]>",
      "body": "<one Markdown paragraph; cite files, lines, functions, check codes>",
      "confidence_score": 0.0,
      "priority": 0,
      "code_location": {
        "absolute_file_path": "<path>",
        "line_range": {"start": 1, "end": 1}
      }
    }
  ],
  "overall_correctness": "patch is correct | patch is incorrect",
  "overall_explanation": "<1-3 sentences>",
  "overall_confidence_score": 0.0
}
```

"Correct" means existing code, checks and tests will not break and no blocking issue remains;
nits do not affect the verdict. `priority` is 0–3 or omitted when unknown.

## Posting

When asked to post, submit one GitHub review on the reviewed head SHA: one inline comment per
finding (`**title**` then body) and the verdict plus explanation as the review body. Use
`COMMENT`, never `APPROVE`. End every body with the repository's Claude Code attribution footer.
If no finding qualifies, post only the verdict. Report the review URL and the SHA it covers.

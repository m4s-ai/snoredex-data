<!-- doc: role=requirements and recurring history-review workflow; stage=development -->
# Requirements and history review

Priorities and task requirements live in the issue tracker. This workflow connects them to
implementation and periodically checks where development repeatedly needs repair. The authority
table in [AGENTS.md](../AGENTS.md#authority-and-task-input) applies throughout.

[Build and local checks](../CONTRIBUTING.md#commands) · [Photo inbox operations and tests](photo_inbox/OPERATIONS.md#check)

## Before implementation

Use the [engineering task template](../.github/ISSUE_TEMPLATE/engineering-task.md) for a new
engineering issue when issue creation is authorized. For an existing issue, preserve its scope
and record missing requirements there when issue maintenance is authorized; otherwise record
them in the task chat and carry them into the PR description. Small tasks need only a short
record. Do not invent a separate issue just to satisfy this workflow.

Record the problem and desired result, affected areas and explicit scope limits, supporting
sources or reproduction steps, dependencies and open decisions, and observable acceptance
criteria with the checks that can establish them. Data requirements distinguish the properties
actually supported by the evidence: identity, language/locality, finish and provenance.

Keep decisions and their reasons beside those requirements. Reconcile changed scope in the issue
and PR rather than leaving contradictory instructions. A checkbox or requirement is not evidence.

## Delivery and closure

Use the [branch, gate and review rules](../AGENTS.md). In the PR, link the owning issue when one exists,
describe the final behavior, map acceptance criteria to checks and state remaining limitations. Put lasting rules in the
document or skill that owns them; keep AGENTS.md as the short entry point.

After merge, update directly connected issues with the PR and merge commit, verified results and
remaining work; tick only demonstrated criteria and close only when all criteria are met. Update
connected tracking entries as authorized. An open PR is not a completed issue.

## Fortnightly history review

The Codex automation **Snoredex History-Review** runs every two weeks on Wednesday at 09:00
Europe/Berlin and reports in its originating chat. Its initial checkpoint is
`66e6f51c928c48131712e72a9fef970b3840c88d` (origin/main at setup on 2026-12-02).
The schedule is managed in Codex; this document defines the review procedure.

1. Read AGENTS.md and README.md. Record observation time, checkout branch/HEAD, worktree status
   and origin/main freshness. Fetch origin without switching, cleaning or modifying the owner's
   checkout. Pin the resulting origin/main SHA as the review endpoint. If fetching fails, state
   the last known source and its limits rather than claiming current coverage.
2. Read the previous complete report in the review chat. Inspect commits after its end SHA through
   the pinned endpoint. For the first run use the initial checkpoint above. Check that the start
   is an ancestor; if the checkpoint cannot be recovered or is not an ancestor, inspect the last
   14 days through the endpoint and explicitly report the coverage gap.
3. Use commit messages and diffs to identify repeated corrections, reverts, files often changed
   together and CI follow-up fixes. Inspect original commits and merge/PR context as needed;
   messages alone do not prove a defect. Separate generated outputs from their source changes.
   Change frequency is a lead, not a finding.
4. Select and name the suspect files or rules, then audit their current behavior and owning
   documentation: trace each discrepancy through its source of truth and its consumer, take counts
   from the data, the built database or the page, and keep an omitted printing unresolved. This
   review explicitly includes history; it is not a whole-repository audit. Inspect the pinned endpoint through git or a disposable snapshot if the checkout differs.
   Focus on identity/reconciliation, build/publication gates and photo inbox/intake when the
   history points there. Trace callers, tests and consumers to establish the impact.
5. Inspect directly relevant existing issues and PRs before suggesting more work. Where status
   needs reconciling, recover each issue's original cohort and criteria first: parent and child
   overlap, extra photos and duplicate references never add completed cards, and an unresolved
   field keeps its issue open. Distinguish evidence awaiting integration, a change on a PR and
   merged data, and an existing tracked defect from a new finding. Missing access is a stated limit.
6. Report demonstrated defects separately from open questions and ideas. Order defects by impact,
   reproducibility and remediation cost. Each needs a path, supporting commit/PR or reproduction,
   affected behavior, related issue if any and the smallest actionable next step. Checks remain
   observational (`--check` where available), with commands and results recorded.
7. End with the reviewed start/end SHAs, selected areas and coverage limits. A complete report,
   including one with no findings, makes its endpoint the next checkpoint. An incomplete review
   retains the last successful checkpoint and names the remaining work. Store this handoff in the
   review chat, without a recurring repository commit.

The recurring review produces concrete issue proposals in chat. It does not authorize creating
issues, editing existing issues, fixing code, merging or publishing. Those actions need their own
authorization under AGENTS.md. If no changes arrived, report the unchanged checkpoint briefly.

Keep private host details, tokens, personal collection state and photo metadata out of reports
and issue proposals.

## Publication history audit in CI

CI performs the P6/P7 history checks once on Linux against the real PR head, while model and
build checks validate the merge tree. Main pushes and the L4 publication gate add fetched
permanent PR heads and tags with `--published`, excluding only synthetic PR merge refs.
Matching-policy changes invalidate cached blob findings; comments and cache or Git code changes
do not.

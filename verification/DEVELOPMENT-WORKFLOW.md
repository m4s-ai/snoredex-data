<!-- doc: role=requirements and acceptance workflow; stage=development -->
# Requirements and acceptance

Priorities and task requirements live in the issue tracker. This workflow connects them to
implementation. The authority table in [AGENTS.md](../AGENTS.md#authority-and-task-input) applies throughout.

[Build and local checks](../CONTRIBUTING.md#commands) · [Style guide](../STYLEGUIDE.md) · [Photo inbox operations and tests](../apps/photo_inbox/OPERATIONS.md#check)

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

## Publication history audit in CI

CI performs the P6/P7 history checks once on Linux against the real PR head, while model and
build checks validate the merge tree. Main pushes, the weekly run and the L4 publication gate audit
the history in a job of its own beside the gate; a deploy waits for both. That job adds fetched
permanent PR heads and tags with `--published`, excluding only synthetic PR merge refs.
Matching-policy changes invalidate cached blob findings; comments and cache or Git code changes
do not. The pull-request gate also runs P9 over the new commit messages, branch name, title and body. An edited
title or body is read again only by the next run or a re-run.

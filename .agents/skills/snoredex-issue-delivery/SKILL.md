---
name: snoredex-issue-delivery
description: Deliver one Snoredex-Data issue through implementation and verification to a review-ready branch or pull request. Use for implementing or fixing a specific issue; not for review-only remediation or broad backlog planning.
---

<!-- doc: role=issue-delivery workflow skill; stage=task -->

# Snoredex issue delivery

Complete one issue without mixing unrelated work or weakening the repository's evidence and gate
contracts.

## Issue-delivery context

Work from the repository root. Read [AGENTS.md](../../../AGENTS.md) and
[README.md](../../../README.md). Read the full issue, every comment, linked issues and relevant
pull requests before planning. If the issue changes evidence, read
[METHODOLOGY.md](../../../METHODOLOGY.md) and [DATA-GUIDE.md](../../../DATA-GUIDE.md) first.

## Issue-delivery workflow

1. Confirm the complete requested scope and existing authorization. Use
   [issue triage](../snoredex-issue-triage/SKILL.md) when the task is choosing or reconciling
   issues. Do not infer permission to merge, publish or expand the scope.
2. Fetch `origin` and start from current `origin/main`. Reuse a branch only when it belongs to this
   issue alone; otherwise create one isolated issue branch.
3. Run `python scripts/regen.py --check --base origin/main` once as the baseline and record pre-existing failures.
4. Trace the issue to its source: a fact in `data/` (or an owner file read in place), a template in
   `templates/` or `site/`, or code in `scripts/`. The five outputs of `scripts/build.py` and
   `verification/archive/` are never edited by hand.
5. Implement the smallest complete change at that source. When behaviour changes, add the narrowest
   meaningful check (a check.py rule with its negative case, a selftest assertion, or a browser
   test for page behaviour) and show once that it fails on a seeded violation.
6. Run `python scripts/check.py` while editing data; run `python verification/test_site.py` when
   page code changed.
7. Before handing off, run `python scripts/regen.py --base origin/main` (it rebuilds outputs and
   runs all live-data checks, plus the full selftest suite for code/schema/unknown changes)
   and inspect the complete diff, preserving unrelated user changes.
8. Commit on the task branch; run `python verification/publication_audit.py` once on that final
   head before the authorized push. Repeat only for a changed head; CI audits the published refs.
9. Create or update the pull request as AGENTS.md authorizes it: a draft, marked ready once the
   local gate is green, with title and description around the final scope, the linked issue and
   the verification actually run. Close an issue only when its criteria are met.

Finish with the issue state, branch or PR, files changed, verification results, known pre-existing
failures and any required owner or source input. Merge only on explicit instruction. Once the work
is merged, document it in the issue without asking (AGENTS.md, owner decision 2026-11-26).

## Issue-delivery completion and handoff

For multipart work keep one task-local record:
`Target/evidence | accepted fields | recorded in data/ | outputs verified | commit/PR | remaining`.
Retained bytes, recorded claims, pushed changes and completed issue criteria are different
milestones; reconcile every row before reporting completion. Reuse the record for a handoff with
branch, full HEAD SHA, pre-existing failures, open review ids and the next step.

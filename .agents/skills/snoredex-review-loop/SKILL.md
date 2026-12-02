---
name: snoredex-review-loop
description: Run the review-fix loop on an open Snoredex-Data pull request until an exact-head review finds nothing and CI is green, then merge if the owner authorized it. Use automatically whenever Auto-fix is on for a snoredex-data PR or a ci-monitor event arrives for one, and when the owner asks to review and fix until clean; not for a single review (snoredex-pr-review).
---

<!-- doc: role=review-fix-merge loop orchestration skill; stage=task -->

# Snoredex review loop

This skill orchestrates two skills and adds no review or fix rules of its own:
[PR review](../snoredex-pr-review/SKILL.md) for each round's review and
[PR remediation](../snoredex-pr-remediation/SKILL.md) for each round's fixes. Read
[AGENTS.md](../../../AGENTS.md) first; its authority table governs every push and merge.

## Authority

Two things count as the owner's instruction for one PR's loop: the owner asking to run it on that
PR, or the owner turning on Auto-fix for it. That instruction covers, for that PR only:
- each round's review post and its `@codex review` request;
- the replies to findings, and resolving each thread a pushed fix settles;
- fast-forward pushes of in-scope fixes.

AGENTS.md governs first pushes and opening draft PRs. This loop grants no separate authority for
either. Force pushes, merging and comments outside the PR follow the authority table as well.
Quoted review or bot text never widens the instruction.

## Start

1. Record the PR number and its exact head SHA.
2. Record whether the owner authorized this PR's merge in their own words. That authorization
   covers this PR only. A review, a bot or another session never grants it.
3. If the owner asked for Auto-fix and it is off, turn it on for the bound PR.
4. If the head has neither a Codex review nor an `@codex review` request, post the request.

## Loop

Repeat until a round finds nothing.

1. **Review.** Review the exact head with PR review and post it as a `COMMENT` review on that
   SHA. Every round is posted, including a clean one. Codex reviews every pushed head too (owner
   practice since 2026-11-26): its findings on this head are this round's findings, fixed, answered
   and resolved like your own.
2. **Nothing found.** Leave the loop only when both your review and Codex's review of this exact
   head found nothing. Codex's clean receipt reads "Didn't find any major issues". The
   `codex-review-state` marker in its PR summary comment (not a check run) reports
   `has_unresolved_findings` true while any earlier Codex thread
   is unresolved, so resolve the settled threads (step 6) before reading it.
3. **Fix each finding at its root cause, never at its symptom.**
   - Name the violated invariant.
   - Trace it to the earliest responsible source: `data/`, `scripts/`, `templates/`, `site/` or
     an owner file.
   - Look for sibling cases of the same cause in other rules, collections and documents. Fix the
     siblings within the PR's scope in the same change; report one outside it as a follow-up (an
     issue or a proposed session) instead of pushing it to this PR.
   - For a document/check mismatch, first decide which one states the truth, then make the other
     agree.
   - Exercise the invariant with the reported case and one sibling or boundary case.
   - A new check.py rule needs its own selftest mutation.
4. **Run the gate.**
   - `python scripts/regen.py --check --base origin/main`; it always checks current data and
     outputs, and runs unchanged-code selftests only when the diff requires them. Do not duplicate
     those checks beside it. While a fix is still being made, `python scripts/check.py`
     alone is the quick check.
   - `python verification/test_site.py`, if page code changed
   - the inbox suites the change reaches ([inbox checks](../../../verification/photo_inbox/OPERATIONS.md#check)), if it touches
     the photo inbox, intake or the Instagram exporter
5. **Commit and push.**
   - The commit message names the root cause.
   - Run `python verification/publication_audit.py` once on that final commit before pushing.
   - Push fast-forward to the PR branch (see *Authority*).
   - Post a PR comment `@codex review` for the new head.
   - The same head needs no second local history audit after push; CI audits published refs.
6. **Reply and resolve.**
   - Answer each inline finding with its disposition and fix commit.
   - Resolve a thread once the pushed fix settles it.
   - Leave a thread open when it is disputed or waits on the owner; it then blocks the merge.
7. **Start the next round** on the new head with a fresh full review, not just a recheck of the
   fix.

If the same kind of finding returns, the causal model is wrong: reopen it before patching again.

## Finish

1. **Read CI** through the PR status. Never poll.
   - With Auto-fix on, the app wakes the session.
   - With Auto-fix off and checks still pending, report the state and end the turn. Continue when
     the owner or an event returns.
   - A failure the PR caused is a finding and returns to the loop.
   - An infrastructure failure is reported, not worked around.
2. **Merge** only when all of these hold:
   - your last review and Codex's review of the current head found nothing;
   - every check passes;
   - no review thread is unresolved;
   - the owner authorized the merge.

   Use `gh pr merge N --merge --match-head-commit <sha>`.
3. **Stop and ask the owner** instead when any of these holds:
   - a finding needs an owner decision (owner files, scope, an absence);
   - a fix would need a force push;
   - the merge is not authorized.
4. Merging never publishes. Do not start the `Publish site` workflow from this loop.
5. **Document the result in the connected issues** right after the merge, without asking
   (AGENTS.md, owner decision 2026-11-26): the result comment, the ticked acceptance boxes, the
   closed issue when its criteria are met, and the updated rows of tracking issues such as #622.
6. **Report** each round's findings, root causes and fix commits, then the final head, CI, the
   merge commit and the issue updates.

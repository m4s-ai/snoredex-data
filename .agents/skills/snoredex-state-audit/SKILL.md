---
name: snoredex-state-audit
description: Audit the current Snoredex-Data repository as an evidence-backed report - data truth, generators and page, the gate and CI, the photo inbox and its nightly batch, documentation and skills, or a stated combination. Use for current-state, code-quality, data-quality, architecture, dependency, documentation or consumer-readiness audits; read-only unless the owner also asks for the fixes.
---

<!-- doc: role=repository-state audit workflow skill; stage=task -->

# Snoredex state audit

Establish what the current tree actually does and where it falls short, from evidence you can
show. Read [AGENTS.md](../../../AGENTS.md) and the document that owns the audited layer
([README.md](../../../README.md), [DATA-GUIDE.md](../../../DATA-GUIDE.md),
[DATABASE.md](../../../DATABASE.md), [METHODOLOGY.md](../../../METHODOLOGY.md),
[the photo inbox README](../../../verification/photo_inbox/README.md)). Priorities come from the
issue tracker, never from prose.

## Boundary

Name the boundary before you start and keep to it: the data (`data/`, the owner files read in
place), the generators and page (`scripts/build.py`, `scripts/card_pages.py`, `scripts/publish.py`,
`templates/`, `site/`), the gate and CI (`scripts/check.py`, `scripts/regen.py`, `verification/`
gate scripts, `.github/workflows/`), the photo inbox and its nightly batch
(`verification/photo_inbox/`), the publishing tools (Instagram package, YOURLS, gallery workflow),
or the documentation and skills. "Everything" means all of these. History, other branches and
`verification/archive/` stay outside unless named.

Record branch, HEAD, `origin/main` freshness and `git status` before and after. Never switch,
clean or rewrite the owner's checkout.

## Standard

- **Every unit in the boundary gets a verdict.** For a code or documentation audit that is each
  file; for a data audit each rule or collection. "Unchanged" or "fine" needs a concrete reason
  (what you checked, what it would take to be wrong); "looks fine" is not a verdict.
- **A finding is demonstrated, not imagined.** Trace a real input, caller or recorded incident to
  the wrong result, or reproduce it with a minimal script in a scratch directory. A situation no
  real input or caller produces is not a finding; neither is a missing feature.
- **Read the code, then the claim.** Compare documents, docstrings and skill text against the
  code they describe; when they disagree, decide which states the truth before calling either a
  defect.
- **Counts come from the data, the built database or the page**, never from remembered prose.
  Bounded-input completion is not historical or all-locality completeness, and absence of a
  record is not evidence that a printing is missing (AGENTS.md rules 3-5).
- **Checks stay observational**: `python scripts/check.py`, `python scripts/build.py --check`,
  `python scripts/regen.py --check`, the test suites the boundary reaches. A check that dirties
  the tree is itself a gate defect; report it and leave no side effect. A failed invariant is a
  finding, not permission to repair data or weaken an assertion.

## Report

An executive conclusion; the boundary; findings ranked by correctness or data-loss risk, then
fan-out to consumers, reproducibility and remediation cost, each with path, evidence and the
smallest fix; the per-unit verdicts; gate evidence (commands and results, and what could not be
run); and a short ordered remediation list. Keep confirmed defects, open questions and ideas in
separate lists.

## When the owner also asks for the fixes

The audit stays the same; the fixes follow
[issue delivery](../snoredex-issue-delivery/SKILL.md) and AGENTS.md: a branch per coherent area
from current `origin/main`, root-cause fixes with the smallest regression check, refactors that
keep behaviour and every built output identical unless a named bug fix changes them, no new
features, options or invented edge-case handling, and the complexity baseline only shrinking.
Without that request, create no issues and change no files.

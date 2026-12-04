---
name: snoredex-state-audit
description: Audit the current Snoredex-Data repository as an evidence-backed report - data truth, generators and page, the gate and CI, the photo inbox and its nightly batch, documentation and skills, or a stated combination. Use for current-state, code-quality, data-quality, architecture, dependency, documentation or consumer-readiness audits; read-only unless the owner also asks for the fixes.
---

# Snoredex state audit

For a current-state audit, pin the repository SHA and record the working tree state. Use an
isolated snapshot if the owner's checkout differs. History and archived passes are separate
scopes. Use the observational commands in [AGENTS.md](../../../AGENTS.md#commands).

Trace a reported discrepancy through its source of truth and its consumer. Counts come from the
data, built database or page. The frozen legacy universe and completed source slices have bounded
coverage. An omitted printing stays unresolved. Consult [METHODOLOGY.md](../../../METHODOLOGY.md)
for evidence decisions. Identify which requested areas and checks the audit actually covered.

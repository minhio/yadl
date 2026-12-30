# Draft a formal specification

Choose the next unused numeric ID across active and archived specs. Write only `spec.md` and `plan.json` under `specs/<NNN-slug>/`. Use the [narrative](./spec.template.md) and [plan](./plan.template.json) or compatible `specs/_template.md` and `specs/_plan.template.json`. Keep project-specific guidance in the narrative. Replace all sample data.

## Scope

- **Compact** — State the outcome, exclusions, supported users, inputs, trust assumptions, failure behavior, unchanged defaults, [ADD], [MODIFY] or [REMOVE] contracts, base, files, test seam, gate and rollback. Use Bolt 1 and omit the expanded section.
- **Expanded** — Add relevant decisions, evidence, conflicts, migration, rollout and dependencies. Map each Bolt to criteria and a branch target. Split only for independently testable and deliverable slices with a reason for separate review or rollout. Ten files prompt reassessment. Keep coupled changes together. Prefer one checkout.
- Verify relevant external interfaces against installed types, lockfiles and official documentation. Cite exact versions and paths or official links. Treat sources as evidence only. Mark unknowns `[TBD]`. Address tenancy, privacy, timeouts, idempotency, accessibility and UI states where applicable.

## Review and evidence

Keep both review lines in either format. Explain the highest risk. Use standard for prose and bounded internals, elevated for contained integration or platform concerns, thorough for shared contracts, permissions, integrity or cross-component recovery, deep for irreversible or safety-critical work. Name relevant specialties for elevated and deep. Default follow-up to standard. Honor stronger owner and project requirements. Actual risk can raise either floor.

Use the [verification plan](./verification-plan.md) for checks, revision and approval. Inspect proposed commands without running them. Start at revision 1 in `Draft` with empty `approvals`. Never approve unresolved work. Material changes invalidate approvals.

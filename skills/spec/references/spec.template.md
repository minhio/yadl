# Spec <NNN> — <Outcome>

- **Intent Type:** Feature | Bugfix | Refactor
- **Status:** Draft | Approved | In-Progress (Multi-Bolt) | Shipped (Pending Merge) | Shipped
- **Revision and approval:** <revision, scope, approval source or pending>
- **Base and branch:** <base ref and SHA, branch or per-Bolt branches>
- **Outcome and non-goals:** <what changes, what stays the same>

## Decisions and frozen contracts

- **Locked One-Way Doors:** <confirmed decisions, unresolved items marked [TBD]>
- **Reversible defaults:** <implementation choices>
- **New Repo-Wide ADR Required?:** No | Yes — <title>
- **[ADD] / [MODIFY] / [REMOVE]:** <exact interfaces, schemas, compatibility and migration plan>
- **External evidence:** <dependency and version, installed type path or official URL>
- **Invariants:** <permissions, tenancy, timeout, retry, idempotency, telemetry and rollback>
- **UI if applicable:** <tokens, keyboard, labels, desktop and 375px, empty/loading/success/error/unauthorized>

## Acceptance criteria

This table is the verification plan. Keep one row per AC and use a positive Bolt number. Use `test` for a single project-root command or `qa` for reproducible live steps. Replace all placeholders.

| ID | Given / when | Observable result | Method | Command or QA steps | Evidence to capture | Bolt |
| --- | --- | --- | --- | --- | --- | --- |
| AC-01 | <starting state and action> | <measurable outcome> | test | <focused command> | <test name and assertion> | 1 |
| AC-02 | <failure case> | <expected handling> | qa | <setup and public journey> | <observed state and artifact> | 1 |

## File Touch Map and Bolts

**Topology:** Multi-PR Epic (10+ implementation files) | Parallel-Worktrees (under 10 and 3+ disjoint modules with isolation) | Single-Loop (otherwise)

- [ ] **Bolt 1** — <deliverable, AC IDs, files, test seam, shared dependencies, branch and PR target>
- <Add each further independently verifiable slice as a checkbox. Omit unused slices.>

## Verification and rollout

- **Baseline and full gate:** <commands and expected results>
- **Regression and live QA:** <commands, states and journey or reason inapplicable>
- **Pre-Merge & Production Rollout Checklist:** <configuration names only, migrations, flags, order and rollback, or None>

## Discovery & Handoff Notes

<Current phase, Bolt, checkout/branch, base, tested revision, completed ACs, failed hypotheses, evidence, blockers and next action. Link the previous PR when resuming.>

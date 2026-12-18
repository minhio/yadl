# Spec <NNN>: <Short Feature or Bugfix Title>

- **Intent Type:** Feature | Bugfix | Refactor
- **Status:** Draft | Approved | In-Progress (Multi-Bolt) | Shipped (Pending Merge) | Shipped
- **Branch:** `feat/<NNN-short-slug>`

## 1. Outcome & Non-Goals
- **Desired Outcome:** <1-3 sentences describing observable user/system behavior when complete>
- **Explicit Non-Goals:** <What is deliberately out of scope to prevent gold-plating>

## 2. One-Way-Door Decisions & Chosen Defaults
- **Locked One-Way Doors:** <Irreversible schema, public API, auth, dependency, or billing choices confirmed with human>
- **Autonomous Two-Way Defaults:** <Reversible implementation defaults chosen by agent without interrupting human>
- **New Repo-Wide ADR Required?:** `No` | `Yes — <1-line ADR title to emit in docs/decisions/>`

## 3. Frozen Contracts (Grounded Source of Truth)
- **Data / Migration Changes:** <Tables, columns, indexes, expand-and-contract rollback safety>
- **Public Interfaces & Grounded 3P SDKs:** *(verified against installed types / official docs)*
  ```text
  <[ADD | MODIFY | REMOVE] Exact types, Zod/OpenAPI/Protobuf schemas, routes, CLI flags, or public function seams>
  ```
- **UX States, Component Reuse & A11y (if UI):** <Existing primitives/tokens to reuse; empty, loading, success, error, unauthorized states; desktop + `375px` mobile + keyboard focus>

## 4. Edge Cases, Operability & Security Invariants
- **Auth & Tenancy:** <Caller permission & tenant scoping rules>
- **Timeouts, Retries & Telemetry:** <Explicit outbound timeouts, idempotency keys, PII-safe structured error logs>
- **Known Gotchas:** <Applicable `docs/gotchas.md` traps>

## 5. File Touch Map, Execution Bolts & Living Notes
- **Topology:** `Single-Loop (<3 disjoint modules or coupled <=9 files)` | `Parallel-Worktrees (>=3 disjoint modules, <=9 files; lock deps/stubs in Bolt 1)` | `Multi-PR Epic (10+ files; 1 Bolt per session)`
- [ ] **Bolt 1 (Contracts, Deps & Verification Seam):** `<paths>`
- [ ] **Bolt 2 (Core Implementation & Boundary-Only Tests):** `<paths>`
- [ ] **Bolt 3 (UI / Integration & Browser QA):** `<paths>`
- **Discovery & Handoff Notes:** _<Updated during `ship` for minor two-way adjustments, failed hypotheses to avoid repeating, or multi-Bolt handoffs>_

## 6. Deterministic Verification & Production Rollout Plan
- [ ] Failing reproduction or seam tests to write first: `<exact test file paths>`
- [ ] Full gate command: `<e.g., pnpm verify>`
- [ ] Live Browser / CLI QA flow (desktop + `375px` mobile): `<exact user journey>`
- [ ] **Pre-Merge & Production Rollout Checklist:** `<New prod secrets/env vars, DB migration order, webhook URLs, feature flags, or "None">`

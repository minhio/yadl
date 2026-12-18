---
name: spec
description: >-
  Convert a raw feature idea, bug report, or refactor goal into an approved 1-page
  executable specification in specs/<NNN-slug>/spec.md using a grounded one-way-door
  reverse interview. Activate when asked to spec, plan, or interview for work.
---

# Executable Spec Workflow (`spec` — Phase 1)

Do **not** write or modify application source code during this skill. Eliminate high-cost ambiguity upfront in one fast, grounded pass.

## Step 1: Size-0 Triage, Memory Recon & SDK Grounding
1. **Load Progressive Repo Memory First:**
   - Read `AGENTS.md` and `specs/_template.md` (fallback: [spec.template.md](./references/spec.template.md)).
   - If present, read `docs/architecture.md`, `docs/decisions/README.md` (open individual `docs/decisions/NNN-*.md` **only** when relevant), and `docs/gotchas.md`.
   - *Source-of-Truth Rule:* Never treat old specs in `specs/archive/` as current truth—trust live `src/` contracts and `docs/decisions/`.
2. **Targeted Code Inspection & Size-0 Check:**
   - Jump via `docs/architecture.md` to affected schemas, services, UI primitives, and tests.
   - **Size-0 Fast-Path Check:** If the request touches `<= 2` files with **zero** schema, shared-contract, auth/billing, or dependency changes and **zero** One-Way Doors, tell the user it qualifies for `quick` and offer to execute `quick` immediately instead of writing a spec.
3. **Ground External SDKs Before Designing Contracts:**
   - Whenever third-party libraries, cloud bindings, or external APIs are involved, inspect installed lockfile/`.d.ts` definitions in the repo and check live official docs (e.g., Context7 MCP / vendor docs) **before** drafting contract signatures. Never rely on unverified training-weight API shapes.
4. **4-Lens Silent Pressure Test:**
   - **Scope Lens:** Smallest shippable outcome + explicit Non-Goals.
   - **Architecture, ADR & Operability Lens:** Migrations, expand-and-contract rollback, idempotency, tenant scoping, settled ADRs, explicit outbound timeouts, PII-safe error telemetry, and new prod secrets/env vars.
   - **Product UI & A11y Lens (if UI):** Existing repo components/design tokens to reuse; `empty / loading / success / error / unauthorized` states; desktop + `375px` mobile layout + keyboard focus.
   - **Test Seam Lens:** Public module seams testable with boundary-only mocks.

## Step 2: One-Way-Door Reverse Interview (0 to 5 Questions)
Separate open questions into:
- **One-Way Doors (Ask Human):** Irreversible or high-blast-radius choices—DB schema/migrations, public API contracts, auth/billing rules, new external dependencies, or major product scope trade-offs.
- **Two-Way Doors (Decide Autonomously):** Reversible internal structure, naming, state wiring, and standard styling reusing existing repo tokens.

**Interview Rules:**
- Ask **at most 3 to 5 multiple-choice questions** covering **ONLY unset One-Way Doors** (use your harness's structured multiple-choice tool such as `ask_question` or `AskUserQuestion` when available, or numbered plain-text options with `(Recommended)` first for shorthand replies like `1A, 2A, 3B`).
- **Never re-grill settled ADRs** in `docs/decisions/README.md` or facts already in code.
- If **zero** One-Way Doors are ambiguous, skip the interview and emit the spec directly.

## Step 3: Emit Unified 1-Page `specs/<NNN-slug>/spec.md`
1. Determine the next 3-digit spec ID across `specs/` and `specs/archive/` (e.g., `015`).
2. Write `specs/<NNN-slug>/spec.md` including:
   - `Intent Type` (`Feature` | `Bugfix` | `Refactor`), locked One-Way Doors, autonomous Two-Way defaults, and `New Repo-Wide ADR Required?` (`Yes — <title>` only for repo-wide architectural/vendor choices; `No` otherwise).
   - Grounded frozen contracts (`[ADD]` / `[MODIFY]` / `[REMOVE]`), UI token/component reuse + mobile/a11y states, and outbound timeout/telemetry safeguards.
   - Checkboxed Execution Bolts + `Topology` (`Single-Loop`, `Parallel-Worktrees`, or `Multi-PR Epic`) + `Pre-Merge & Production Rollout Checklist`.
3. Stop for human approval (remind them to run `Ship specs/<NNN-slug>/spec.md`—or `Ship Bolt 1 of ...`—in a fresh or compacted context).

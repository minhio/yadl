---
name: ship
description: >-
  Autonomously execute an approved spec (or a specific Bolt of a Multi-PR Epic)
  in specs/<NNN-slug>/spec.md using intent-routed playbooks, hardened worktrees,
  product-grade 3-tier browser QA, 4-tier memory/archive sync, two-axis blast-radius
  verification, and rollout-ready PR creation. Activate when asked to ship a spec.
---

# Autonomous Ship Workflow (`ship` — Phase 2)

Execute the approved spec (or requested `Bolt <K>`) end-to-end without mid-flight babysitting.

## Step 1: Preflight, Memory Check & Living Contract Rule
1. Read `AGENTS.md`, target `specs/<NNN-slug>/spec.md`, and—if present—`docs/decisions/README.md` and `docs/gotchas.md` (plus any `Discovery & Handoff Notes` in `spec.md`). Stop if unapproved `[TBD]` One-Way-Door placeholders remain.
2. Checkout branch `feat/<NNN-slug>` (or `fix/<NNN-slug>`, `refactor/<NNN-slug>`) from a clean base branch. For `Multi-PR Epic` `Bolt K > 1`, either require `Bolt K-1` to merge into the base branch first or branch `feat/<NNN-slug>-bolt-<K>` directly from `feat/<NNN-slug>-bolt-<K-1>` (targeting that stacked branch in the PR) so unmerged prior-Bolt work is never lost.
3. **Living Contract Rule (Mid-Flight Reality Collisions):**
   - *Reversible Two-Way discovery* (e.g., minor internal helper/SDK parameter adjustment): update `Discovery & Handoff Notes` and the contract block in `spec.md` immediately so the spec and `verifier` never drift.
   - *Irreversible One-Way-Door contradiction* (e.g., third-party API cannot support the promised product behavior or legacy DB nulls block a constraint): **pause immediately**, report exact evidence + proposed spec amendment, get 1-line human approval, update `spec.md`, and resume.

## Step 2: Grounded Dependencies & Intent-Routed Playbooks
- **Package & SDK Grounding:** Before adding any dependency, verify the exact package name and version exist in the registry (never guess versions) and check installed `.d.ts` types / live official docs. Install new dependencies in **Bolt 1 (main workspace)** only.
- **Operability & Test Integrity Rules:** Enforce explicit timeouts + PII-safe structured error handling on all external calls. **Never weaken, `.skip`, or delete pre-existing test assertions** unless `spec.md` explicitly deprecated that behavior.
- **Playbook by Intent Type:**
  - **Bugfix Playbook:** Reproduce with a **failing behavioral test first** (confirm it fails for the expected root cause) -> minimal fix -> green.
  - **Feature Playbook:** Freeze contracts, migrations, and shared route/barrel stubs (`Bolt 1`) first -> write public-seam behavior tests (mocking **only** external network, clock, randomness) -> implement vertical Bolts reusing existing UI primitives/tokens.
  - **Refactor Playbook:** Prove untouched baseline `verify` passes first -> structure-only transformations -> zero behavioral drift.

## Step 3: Hardened Execution Topology
- **Single-Loop (`< 3` disjoint modules, or any coupled change across `<= 9` files):** Implement sequentially in the current workspace (default whenever coordination cost exceeds parallel speedup).
- **Parallel-Worktrees (`>= 3` disjoint modules and `<= 9` files total; `10+` files use `Multi-PR Epic` at 1 Bolt per session):**
  1. Complete and commit **Bolt 1** (frozen contracts, `package.json`/lockfile updates, and shared route/barrel registration stubs) in the main workspace *before* branching worktrees.
  2. **Worktree Isolation Rules:** Use your harness's isolated worktree mechanism (Antigravity `workspace: "share"`, Claude Code `isolation: "worktree"` / `--worktree`, Codex parallel worktrees, or `git worktree add`). Forbid worktree subagents from editing `package.json`/lockfiles or shared barrel files. Ensure each worktree has `.env*` copied/linked, dependencies linked/available, and distinct `PORT` / test DB isolation so concurrent runs never collide.
  3. Merge completed worktree branches **serially**, running `verify` after each merge.

## Step 4: Self-Healing Backpressure & Product-Grade Browser QA
1. Run the canonical full `verify` gate from `AGENTS.md` until exit code `0`. On failure, trace root cause before editing (no blind symptom-patching); if 3 distinct fix hypotheses fail, stop, log failed approaches in `Discovery & Handoff Notes`, and escalate to the user.
2. **Live Browser QA — 3-Tier Ladder (whenever UI files changed):**
   Reuse an already-running dev server (or start one and tear it down after QA) at the URL in `AGENTS.md` and check: (a) existing design token/component consistency, (b) `empty / loading / success / error` states, (c) **both desktop and `375px` mobile viewports** (no horizontal overflow/clipping), (d) keyboard focus & semantic labels, and (e) `0` console/page errors:
   - **Tier 1 (Native Browser Subagent — e.g., Antigravity `browser`):** Delegate interactive visual/viewport + console walkthrough to the isolated `browser` subagent.
   - **Tier 2 (Subagent-Wrapped Browser MCP — Claude / Codex / Cursor):** Run Playwright or Chrome DevTools MCP inside a subagent (`Task` / `/agents`) so DOM snapshots never bloat main context.
   - **Tier 3 (Headless Playwright CLI — Universal Fallback & CI Lock):** Run/write a scoped `npx playwright test` asserting zero `pageerror` / `console.error` across desktop and mobile viewports.
   - **QA Regression Rule:** Lock in every bug caught during Browser QA with an automated regression test before proceeding.

## Step 5: Zero-Rot 4-Tier Memory Sync & Anti-Entropy Hygiene
1. **Tier 1 (`AGENTS.md` `<80`-Line Pruning Rule / `.env.example` / `README.md`):** Sync changed commands, env vars, or glossary terms. **Tooling Over Prose:** never add style prose that linters enforce; if root `AGENTS.md` nears 80 lines, prune obsolete items or move subsystem laws to `src/<subsystem>/AGENTS.md`.
2. **Tier 2 (`docs/decisions/`):** If `spec.md` marked `New Repo-Wide ADR Required?: Yes`, write a ~15-line `docs/decisions/NNN-<slug>.md` and add 1 row to `docs/decisions/README.md`.
3. **Tier 3 (`docs/architecture.md` & `docs/gotchas.md`):** Sync entrypoint, data-store, trust-boundary, or external-service changes in `docs/architecture.md`; append 1–2 lines to `docs/gotchas.md` for any non-obvious runtime/3P trap discovered.
4. **Tier 4 (Spec Checkpoint, Rollout Sync & Pre-Verifier Commit):** Check off completed Bolts (`[x]`) in `specs/<NNN-slug>/spec.md`, record concise `Discovery & Handoff Notes` (including any rejected/failed approaches to avoid repeating; keep `Status: In-Progress (Multi-Bolt)` for partial epics), and update `specs/<NNN-slug>/spec.md`'s **`Pre-Merge & Production Rollout Checklist`** with every new prod secret/env var, migration/backfill order, webhook URL, or feature flag introduced in the build (or `None — zero manual prod actions`). Stage and commit all code, test, and 4-tier memory changes on the feature branch (confirming `git status --porcelain` is clean) **before** Step 6 so `git diff <base>...HEAD` includes every new and modified file for shell-less verifiers. Do **not** mark `Shipped` or move the spec to `specs/archive/` until Step 6's `verifier` passes.

## Step 6: Fresh-Context Two-Axis Adversarial Verification, Archive & Rollout PR
1. Spawn an independent **read-only verifier** in a fresh context using the highest available delegation tier:
   - **Tier A (Mounted `verifier` Subagent):** Invoke `verifier` / `yadl:verifier` (Antigravity, Claude, Cursor, OpenCode `.opencode/agents/verifier.md`, Codex `.codex/agents/verifier.toml`, or Copilot `verifier` via the agent picker, `/agent`, or `copilot --agent verifier`). *Note:* Codex custom roles inherit parent `apply_patch` permissions (`role.rs`)—prefer `codex exec -s read-only` (Tier C) when OS-enforced isolation is required.
   - **Tier B (Built-In Read-Only Subagent):** Spawn `research` (Antigravity), `Explore` (Claude), `/agents` read-only (Codex), `@general` subagent (OpenCode), `pi-subagents` (Pi), or Cursor subagent, passing the full rubric from [verifier-rubric.md](./references/verifier-rubric.md).
   - **Tier C (Minimal / Single-Loop CLI Harnesses — e.g., vanilla `pi`, headless `claude`, `codex`, Cline, Roo):** Spawn a fresh-context, tool-restricted read-only CLI child process (e.g., `pi --tools read,grep,find,ls --no-session -p "..."`, `codex exec -s read-only "..."`, or `claude --tools "Read,Grep,Glob,Bash" --allowedTools "Read,Grep,Glob,Bash(git diff *),Bash(git status *),Bash(git log *)" --permission-mode dontAsk -p "..."`) instructed to follow [verifier-rubric.md](./references/verifier-rubric.md)—never grade your own diff inside the builder session.
   - Provide `AGENTS.md`, `docs/decisions/README.md`, `docs/gotchas.md`, `specs/<NNN-slug>/spec.md`, and the full output of `git status` (confirming zero uncommitted/untracked files outside the committed diff) and `git diff <base>...HEAD` (so shell-less verifiers can inspect the complete diff directly).
2. Require `PASS` on both **Axis A (Spec Conformance & Pre-Existing Test Integrity)** and **Axis B (Full-Repo Caller Blast Radius, Constitution, ADRs, Operability & Memory Sync)**. Fix any `FAIL` (`file:line`), re-run `verify` to exit `0`, commit the fix on the feature branch so `git diff <base>...HEAD` stays complete, and re-verify (up to 3 rounds).
3. **Post-Verifier Archive & Final Gate:** Once `verifier` returns `PASS` and **all** Bolts in `specs/<NNN-slug>/spec.md` are `[x]`, set `Status: Shipped (Pending Merge)` and move `specs/<NNN-slug>/` to `specs/archive/<NNN-slug>/` (so active `specs/` never accumulates stale search-polluting schemas). Confirm `verify` exits `0` after the final file touch, commit the archive update cleanly, push branch, and open a PR (`gh pr create` or ready PR summary) containing:
   - Link to the spec (and any new `docs/decisions/NNN-*.md` ADR)
   - Contract / migration summary
   - Embedded **Verifier Receipt**
   - **`Pre-Merge & Production Rollout Checklist`** (exact new prod secrets/env vars to set, migration/backfill order, webhook URLs, feature flags, or `None — zero manual prod actions`)

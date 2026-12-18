---
name: quick
description: >-
  Size-0 fast-path for trivial, low-risk changes (<=2 files, zero schema/API/auth/dependency
  changes, zero one-way doors) such as copy/CSS tweaks, config tuning, or obvious
  micro-bugfixes. Skips spec ceremony while enforcing full verification and auto-escalation.
---

# Size-0 Fast-Path Workflow (`quick`)

Use this skill to ship tiny, unambiguous changes without paying full `spec` -> `ship` ceremony overhead—while keeping strict verification backpressure.

## Step 1: Hard Scope & Escalation Gate
Read `AGENTS.md` (and `docs/gotchas.md` if present), locate the target files, and verify **ALL FIVE** Size-0 conditions hold:
1. **File Count:** Touches **`<= 2` application source/test files** total (Step 3 documentation/config syncs to `README.md` or `.env.example` do not count toward this 2-file limit).
2. **Zero Contract / Schema Drift:** No DB migrations, shared API schema edits, or cross-module signature changes.
3. **Zero Security / Money Blast Radius:** Does not alter authentication, tenant isolation, permissions, or billing logic.
4. **Zero New Dependencies:** Adds no packages to `package.json` / lockfiles.
5. **Zero One-Way Doors:** Requirements and UX behavior are 100% unambiguous.

> **Auto-Escalation Circuit Breaker:** If inspection—or any mid-edit discovery—violates *any* condition above (e.g., a 3rd file needs non-trivial changes or a shared type shifts), **stop editing immediately** and switch to the `spec` skill. Never shoehorn medium tasks through `quick`.

## Step 2: Disciplined Micro-Execution
1. Create or use a clean branch (`fix/<short-slug>` or `chore/<short-slug>`).
2. **If Bugfix:** Reproduce the failure with a targeted failing test *first*, then apply the minimal fix. Never weaken or delete pre-existing test assertions.
3. **If UI Change:** Reuse existing repo UI primitives and design tokens—do not invent ad-hoc styles.

## Step 3: Mandatory Deterministic & Browser Verification
1. Sync `.env.example` or `README.md` only if a config default changed, then run the canonical full `verify` gate from `AGENTS.md` (e.g., `pnpm verify`) after the final edit until exit code `0` (trace root cause first; stop and escalate after 3 failed fix attempts).
2. **If UI Changed:** Verify live rendering across desktop and `375px` mobile viewports with `0` console/page errors using the highest available Browser QA tier (built-in `browser` subagent -> subagent-wrapped Browser MCP -> headless Playwright CLI).

## Step 4: Clean Commit & Fast Handoff
Commit cleanly and open a concise PR (or report the ready diff if local-only) listing:
- Application source/test files changed (`<= 2`, plus any `README.md` / `.env.example` sync)
- `verify` gate + Browser QA pass confirmation
- Confirmation of `0` production rollout actions required

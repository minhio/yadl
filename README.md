<img src="./assets/logo.svg" alt="YADL logo" width="64" height="64" />

# YADL (`yadl`) — Yet Another Dev Loop

[![CI](https://github.com/minhio/yadl/actions/workflows/ci.yml/badge.svg)](https://github.com/minhio/yadl/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

**Right-sized rigor from Day-0 idea to production: `quick` for micro-edits, `spec` → `ship` for real features—zero mid-flight babysitting.**

`yadl` (*Yet Another Dev Loop*) is a universal, multi-harness plugin and skill package for **Google Antigravity (`agy`)**, **Claude Code**, **OpenAI Codex**, **Cursor**, **OpenCode**, **Pi (`pi.dev`)**, **GitHub Copilot**, and any **`npx skills add`** harness (**Windsurf, Cline, Roo Code, Amp, Goose**). It replaces 25-prompt correction loops—and heavyweight 6-command spec ceremonies—with a **right-sized engineering workflow** backed by grounded contracts, live desktop/mobile Browser QA, a 4-tier progressive repo memory loop, and a fresh-context two-axis blast-radius verifier.

---

## Why YADL?

Most AI coding workflows fail at one of two extremes: unstructured **vibe prompting** that spirals into 25 fix-it prompts over guessed schemas and broken tests, or **heavyweight spec ceremonies** that force 6–8 commands and 4 Markdown files for a 3-line CSS tweak.

`yadl` distills and hardens the best mechanics from [`mattpocock/skills`](https://github.com/mattpocock/skills), [`cursor/plugins/pstack`](https://github.com/cursor/plugins/tree/main/pstack), [`garrytan/gstack`](https://github.com/garrytan/gstack), [`github/spec-kit`](https://github.com/github/spec-kit), [`obra/superpowers`](https://github.com/obra/superpowers), [`gsd-build/get-shit-done`](https://github.com/gsd-build/get-shit-done), [`Fission-AI/OpenSpec`](https://github.com/Fission-AI/OpenSpec), and [`trailofbits/skills`](https://github.com/trailofbits/skills) into **four tightly scoped skills**:

| Skill | When to Use | What It Does |
| :--- | :--- | :--- |
| **`init-repo`** | **Once per repo** *(Day-0 empty folder OR brownfield codebase)* | **Greenfield:** 3–4 stack questions -> scaffolds walking skeleton + canary test + `verify` gate + `ADR 001`.<br>**Brownfield:** Audits stack -> creates `<80`-line `AGENTS.md`, `verify` gate, and 4-tier `docs/` memory scaffold. |
| **`quick`** | **Size-0 micro-edits** *(`<= 2` source/test files, 0 schema/API/auth/dep changes)* | Skips `spec.md` & subagent verifier ceremony; enforces bug-repro-first, full `verify`, Browser QA (if UI), and **auto-escalates to `spec`** if a 3rd source/test file or contract boundary is touched. |
| **`spec`** | **Phase 1: Any feature, schema/API change, or non-trivial bug/refactor** | Reads progressive memory first, grounds external SDK types/docs, runs a silent 4-lens scan, grills **only on unset One-Way Doors**, and emits 1-page `specs/<NNN>/spec.md`. |
| **`ship`** | **Phase 2: 1-Prompt Autopilot** *(full spec or `Bolt <K>` of an epic)* | Routes Feature / Bugfix / Refactor playbook -> hardened worktrees -> `verify` + desktop/mobile Browser QA -> 4-tier memory sync -> 2-Axis Blast-Radius Verifier -> `specs/archive/` + PR + Production Rollout Checklist. |

---

## Architecture & Workflow

```mermaid
flowchart TD
    Init["Once: init-repo (AGENTS.md < 80L + verify + 4-Tier Memory)"] -.-> Triage
    Idea["Task: Feature / Bugfix / Refactor"] --> Triage{"≤2 source/test files & 0 contracts?"}

    Triage -- "Yes (Size-0)" --> Quick["quick: Repro/Edit + verify + UI QA"]
    Quick -. "3rd code file or contract hit" .-> P1

    Triage -- "No" --> P1["Phase 1 — spec: Grounded One-Way-Door Grill"]
    P1 --> Spec["Approved 1-Page Spec (specs/NNN/spec.md)"]
    Spec --> Route

    subgraph Autopilot["Phase 2 — ship (1-Prompt Autopilot in Fresh Context)"]
        direction TB
        Route["1. Playbook Router (Feature / Bugfix / Refactor)"] --> Topo["2. Single-Loop (< 3 modules) or Worktrees (≥3)"]
        Topo --> Verify["3. 3-Strike verify + Desktop & 375px Browser QA"]
        Verify --> Docs["4. 4-Tier Memory Sync + Bolt Checkpoint"]
        Docs --> Audit["5. Read-Only 2-Axis Verifier (Wiring, Tests & Blast Radius)"]
        Audit -- "FAIL (file:line, max 3x)" --> Topo
        Audit -- "PASS" --> Archive["6. Archive Spec + Final verify + Rollout PR"]
    end

    Quick --> Gate["Human Merge Gate: Preview + Prod Rollout Checklist"]
    Archive --> Gate
```

> **Zero Idle Token Overhead:** `yadl` deliberately omits always-on plugin `rules/AGENTS.md` files. Workflow instructions live in progressive-disclosure `skills/` (and deterministic pre-execution command hooks), costing **zero context tokens** until invoked.

---

## Installation

### 1. Google Antigravity (`agy`)
```bash
# Install from a local clone
git clone https://github.com/minhio/yadl.git
agy plugin install ./yadl

# Or clone directly into your global Antigravity plugins folder
git clone https://github.com/minhio/yadl.git ~/.gemini/config/plugins/yadl
```

### 2. Pi (`pi.dev`) & OpenCode (`opencode.ai`)
```bash
# Pi: installs all 4 skills + interactive TUI destructive-command extension via package.json
pi install git:github.com/minhio/yadl
# (or from a local checkout: pi install ./yadl)

# OpenCode 2.x: install skills globally + pre-execution shell guard plugin
npx skills add minhio/yadl -a opencode -g
mkdir -p ~/.config/opencode/plugins && cp ./yadl/plugins/opencode-destructive-guard.js ~/.config/opencode/plugins/yadl-guard.js
```

### 3. Universal `skills` CLI (Codex, GitHub Copilot, Windsurf, Cline, Roo)
```bash
# Install globally across auto-detected harnesses (writes ~/.agents/.skill-lock.json;
# or target one with -a github-copilot | codex | windsurf | cline | roo)
npx skills add minhio/yadl -g

# Or pin per-repository (writes project skills-lock.json for team sync)
npx skills add minhio/yadl
```

### 4. Claude Code, OpenAI Codex & Cursor Native Plugin Managers
```text
# Claude Code (one-step install on Claude Code 2.1.275+)
/plugin install yadl --marketplace minhio/yadl

# Or add marketplace then install
/plugin marketplace add minhio/yadl
/plugin install yadl

# OpenAI Codex CLI (via .claude-plugin/marketplace.json)
codex plugin marketplace add minhio/yadl
codex plugin add yadl@yadl-marketplace

# Cursor (registers .cursor-plugin/marketplace.json catalog, then install `yadl`):
#   - Cursor CLI: agent plugin marketplace add https://github.com/minhio/yadl
#   - In-chat:    /plugin marketplace add https://github.com/minhio/yadl
#   - Cursor IDE: Settings -> Plugins -> Import Marketplace (or paste https://github.com/minhio/yadl in Customize > Install)
```

### 5. Team / Monorepo Zero-Install Sharing (Antigravity)
Vendor or submodule `yadl` into `tools/yadl` and commit `.agents/plugins.json` (each `entries[].path` is scanned one level deep):
```json
{
  "entries": [
    {
      "path": "tools",
      "include_only": ["yadl"]
    }
  ]
}
```

---

## End-to-End Walkthrough

### Step 0: Initialize Any Repo (Day-0 Empty Folder or Existing App)

```text
Initialize this repo for YADL.
```

- **In an empty `git init` folder (Greenfield Mode):** Asks 3–4 stack One-Way-Door questions, scaffolds the walking skeleton + strict compiler + 1 passing canary test wired to `verify`, writes `docs/decisions/001-initial-stack.md`, and seeds the 4-tier memory files.
- **In an existing repo (Brownfield Mode):** Audits manifests and directory boundaries, wires a unified `verify` script in 1 turn, generates a `<80`-line `AGENTS.md`, `docs/architecture.md`, `docs/decisions/README.md`, `docs/gotchas.md`, and `specs/_template.md`, and runs a baseline smoke check.

---

### Fast-Path: `quick` (For Trivial `<= 2`-File Tweaks)

```text
Use quick: Fix the mobile truncation on the billing badge and add missing aria-label.
```

`quick` confirms all 5 Size-0 guardrails hold, reuses existing UI tokens, passes `verify` + `375px` mobile Browser QA, and commits cleanly—zero `specs/` ceremony.

---

### Full Path — Phase 1: `spec` (Grounded One-Way-Door Grilling)

```text
Use the spec skill: Add workspace quota alerts at 80% and 100% of monthly usage,
with an in-app billing banner and email/webhook notifications.
```

`spec` reads progressive repo memory, verifies installed SDK types/live docs, filters out reversible details, and asks **only** 3–5 multiple-choice One-Way-Door questions:

```text
1. Deduplication rule per threshold per billing cycle?
   A) (Recommended) Once per cycle per threshold (80%, 100%) in `quota_alert_events`
   B) Re-notify every 24h while above 100%
2. Email recipients?
   A) (Recommended) Workspace `owner` and `billing_admin` roles only
   B) All workspace members
3. Enforcement behavior at 100% in this spec?
   A) (Recommended) Soft alert only (hard rate-limiting as a separate spec)
   B) Hard-block non-admin writes at 100%
```

Reply in shorthand (`1A, 2A, 3A — approved`), and `spec` emits `specs/014-quota-alerts/spec.md`.

---

### Full Path — Phase 2: `ship` (1-Prompt Autopilot in Fresh Context)

Start a fresh session (or run `/compact`) and send **one prompt**:

```text
Ship specs/014-quota-alerts/spec.md.
```
*(For `10+` file Multi-PR Epics, ship one vertical slice per session with `Ship Bolt 1 of specs/014-quota-alerts/spec.md`—`ship` checkpoints progress and handoff notes inline before archiving on the final Bolt.)*

`ship` executes the playbook, runs `verify` + desktop/mobile Browser QA, syncs 4-tier memory, passes the fresh-context two-axis `verifier`, archives the completed spec to `specs/archive/014-quota-alerts/` (`Status: Shipped (Pending Merge)`), and opens a PR carrying both a **Verifier Receipt** and a **Production Rollout Checklist**:

```markdown
## Verifier Receipt
- **Verdict:** PASS
- **Axis A (Spec, UI & Test Integrity):** PASS (0 pre-existing tests weakened; boundary-only mocks verified)
- **Axis B (Blast Radius, Constitution & Operability):** PASS (all 7 untouched callers of `BillingService` checked; 5s webhook timeout enforced)

## Pre-Merge & Production Rollout Checklist
1. Set `WEBHOOK_SIGNING_SECRET` in Cloudflare Workers production secrets before merging.
2. Drizzle migration `0014_quota_alerts.sql` is additive (expand-only, safe for zero-downtime deploy).
```

---

## Built-In Production Safeguards

### 1. Grounded SDKs & Living Contracts
- **No Training-Weight Guessing:** External SDK signatures are checked against installed `.d.ts` definitions / live official docs before freezing `spec.md`, and package names/versions are verified in the registry before installation.
- **Living Contract Rule:** Minor mid-build two-way discoveries are logged in `spec.md` (`Discovery & Handoff Notes`) so `spec.md` and `verifier` never drift; unexpected One-Way-Door contradictions pause immediately for a 1-line human amendment.

### 2. Intent-Routed Playbooks & Pre-Existing Test Protection
- **`Bugfix`:** Reproduce with a failing test *first* -> minimal fix -> green.
- **`Feature`:** Freeze contracts, deps, and route stubs (`Bolt 1`) -> public-seam behavior tests (mocking *only* external network, clock, randomness) -> vertical Bolts reusing existing UI tokens/components.
- **`Refactor`:** Green baseline `verify` first -> structure-only changes -> zero behavior drift.
- **Anti-Test-Tampering & Fail-Closed Audit:** Any weakened, `.skip`ped, or deleted assertion in a pre-existing test—unless that contract is explicitly tagged `[MODIFY]` or `[REMOVE]` in `spec.md`—triggers an **automatic `verifier` FAIL**, paired with a full-repo `grep` of untouched callers and fail-open default checks (no fallback secrets like `env.X || 'dev'` or loosened auth/validation).
- **3-Strike Root-Cause Circuit Breaker:** `verify` failures require root-cause investigation before editing and hard-stop after 3 failed fix hypotheses (logging dead ends in `Discovery & Handoff Notes` before escalating), with a mandatory fresh `verify` pass after the final edit.

### 3. Hardened Parallel Worktrees (`3+` Disjoint Modules)
When `Topology: Parallel-Worktrees` is used, **Bolt 1** commits all shared contracts, `package.json`/lockfile updates, and route/barrel stubs *before* branching worktrees. Worktree workers are forbidden from touching lockfiles/barrels, get linked `.env*` + isolated `PORT`/test DBs, and merge **serially** on green `verify`.

### 4. Product-Grade 3-Tier Live Browser QA Ladder
Whenever UI files change, `ship` tests existing token reuse, `empty / loading / success / error` states, **desktop + `375px` mobile viewports**, keyboard focus/semantic labels, and `0` console/page errors:
1. **Tier 1 — Native Browser Subagent *(Antigravity `browser`)*:** Isolated visual/viewport + console walkthrough.
2. **Tier 2 — Subagent-Wrapped Browser MCP *(Claude / Codex / Cursor)*:** Runs Playwright/DevTools MCP inside a subagent so DOM snapshots never flood main context.
3. **Tier 3 — Headless Playwright CLI *(Universal Fallback & CI Lock)*:** Runs/writes scoped `npx playwright test` checks—and locks in every UI bug found in Tier 1/2 as a permanent regression test.

### 5. 4-Tier Anti-Entropy Repo Memory
| Tier | File(s) | Anti-Entropy Rule |
| :--- | :--- | :--- |
| **1. Constitution** | Root `AGENTS.md` (`<80` lines) + `src/<dir>/AGENTS.md` | **Tooling Over Prose:** Never add style prose linters enforce; prune or split subsystem rules to keep root `<80` lines. |
| **2. ADR Index** | `docs/decisions/README.md` + `NNN-slug.md` | `spec` reads the 1-line index (~150 tokens) so settled choices are never re-grilled; `ship` auto-writes ~15-line ADRs *only* for repo-wide One-Way Doors. |
| **3. Topology & Traps** | `docs/architecture.md` (~50L) + `docs/gotchas.md` | Entrypoints, trust boundaries, and 1-line runtime/3P landmines. |
| **4. Active vs. Archived Specs** | `specs/<NNN>/` -> `specs/archive/<NNN>/` | In-flight specs (and multi-Bolt epic handoffs) live in `specs/`; shipped specs auto-archive to `specs/archive/` so stale schemas never pollute search. |

### 6. Multi-Harness Pre-Execution Safety Guards & Verifier Isolation
Consistent destructive-command policies are enforced across **six runtime engines**:
- **Antigravity (`hooks.json`, or `.agents/hooks.json` via `init-repo`), Claude Code (`hooks/claude-hooks.json`), Cursor (`hooks/cursor-hooks.json` on `beforeShellExecution`), and OpenAI Codex (`hooks/claude-hooks.json` via `codex plugin add`, or `.codex/hooks.json` via `init-repo`):** Powered by `scripts/destructive-guard.sh` (requires POSIX `sh` and `python3` in `PATH` on macOS, Linux, WSL, or Windows Git Bash; emits a stderr warning and allows if `python3` is missing). Outputs nothing/`{}` on allow so normal user permission flows are never auto-bypassed. Because Codex `PreToolUse` does not support `"ask"`, confirm-tier commands on Codex return `"deny"` with an instruction to ask the user first.
- **Pi (`extensions/pi-destructive-guard.ts`):** Loaded automatically via `pi install`; intercepts `tool_call` across both `bash` and `powershell` (with dialect-aware PowerShell parsing for backtick escapes/continuations, `Remove-Item`, and Windows paths), prompts via `ctx.ui.confirm()` in TUI, and fails closed in headless `-p` runs.
- **OpenCode 2.x (`plugins/opencode-destructive-guard.js`):** Zero-dependency OpenCode 2.x plugin (`{ id, setup }` using `ctx.permission.hook("evaluate", ...)` on `"shell"` / `"bash"` / `"powershell"` for native `deny`/`ask` prompts, backed by `ctx.tool.hook("execute.before", ...)`).
- **Verifier Isolation & Harness Caveats:**
  - `agents/verifier.md` declares `subagent: true`, `mainAgent: false`, `readonly: true`, and `tools: [read_file, grep_search, find_by_name, list_dir, Read, Grep, Glob]` (further enforced at runtime on Claude Code via `hooks/claude-hooks.json` `agent_type` gating), while GitHub Copilot's verifier restricts tools directly.
  - *OpenCode 2.x:* `.opencode/agents/verifier.md` uses OpenCode 2.x `permissions:` array syntax to deny `edit` and `shell`.
  - *OpenAI Codex Roles:* When initialized via `init-repo` Self-Contained mode, `.codex/agents/verifier.toml` disables `shell_tool` and `request_permissions_tool` (and `.codex/hooks.json` matches `Bash|Write|Edit` to block `apply_patch` when `agent_type == "verifier"`), though Codex custom roles otherwise inherit the parent session's sandbox (`codex-rs/core/src/agent/role.rs`); for marketplace plugin or Lean Repo setups, use `codex exec -s read-only` (Tier C) when OS-enforced read-only isolation is required.

Protected command tiers across all active guards:
- **Hard `deny`:** Recursive force-delete (`rm -rf`, `rm -fr`, `rm -Rf`, `rm -r -f`, `rm --recursive --force`, PowerShell `Remove-Item -Recurse -Force` / `rm -Recurse -Force`, including `sudo`/`env`/`command --`/`bash -o ... -c` prefixes) targeting `/` (`/*`, `C:\`) or `~` / `$HOME` / `$env:USERPROFILE` / expanded runtime `$HOME`; force-pushes (`--force`, `-f`, `-fu`, `+main`, `HEAD:main`) or remote branch deletions (`--delete`, `-d`, `:main`) targeting `main` or `master`.
- **Interactive `ask` / `force_ask` / confirm (or `deny`-with-prompt on Codex):** `git reset --hard`, `git clean -f` / `--force`, feature-branch force-pushes, SQL `DROP` / `TRUNCATE`, ORM resets (`prisma migrate reset`, `supabase db reset`, `drizzle-kit drop`, `rails`/`rake db:drop|reset|migrate:reset`), and direct local prod deploys (`wrangler deploy` / `pages deploy` / `d1 migrations apply --remote` without `--dry-run`, `vercel ... --prod`, `fly deploy`, `supabase db push` without `--local`/`--dry-run`).

---

## Recommended Model Routing

| Phase | Google Antigravity (`agy`) | Claude Code | OpenAI Codex |
| :--- | :--- | :--- | :--- |
| **`spec` (Planning & Grilling)** | **Gemini 4 Carbon (`High`)** | Plan Mode (`Shift+Tab`) on **Claude Opus** | `model_reasoning_effort = "high"` |
| **`quick` / `ship` (Builder)** | **Gemini 4 Neon (`High`)** or **Orchestrator** (`/goal` for long runs) | **Claude Sonnet** | Default coding loop / parallel worktrees |
| **Browser QA (Tier 1 / 2)** | Built-in `browser` subagent (`Model: "flash"`) | Subagent + Playwright / DevTools MCP | `/agents` subagent + Playwright MCP / CLI |
| **`verifier` (Two-Axis Review)** | Read-only `verifier` / `research` on **Gemini 4 Carbon (`High`)** | `verifier` subagent on **Claude Opus** | Read-only `verifier` (`high` effort) |

---

## Package Layout

```text
yadl/
├── LICENSE                                         # MIT License
├── SECURITY.md                                     # Vulnerability disclosure & guard threat model
├── CONTRIBUTING.md                                 # Contributor guide & cross-harness invariants
├── plugin.json                                     # Canonical Antigravity plugin manifest (SemVer source)
├── .claude-plugin/                                 # Claude Code plugin & marketplace manifests
├── .cursor-plugin/                                 # Cursor plugin & marketplace manifests
├── .github/                                        # Hardened CI workflow, Dependabot, CODEOWNERS & templates
├── package.json                                    # Pi package manifest (`pi install`, 0 npm deps)
├── .agents/rules/maintainer.md                     # Workspace-only maintainer rules (0 plugin tokens)
├── hooks.json                                      # Antigravity PreToolUse hook manifest
├── hooks/
│   ├── claude-hooks.json                           # Claude Code PreToolUse hook manifest
│   └── cursor-hooks.json                           # Cursor beforeShellExecution hook manifest
├── scripts/
│   ├── destructive-guard.sh                        # Universal 4-protocol stdio safety guard
│   └── sync.sh                                     # Maintainer sync & parity check (`--check`)
├── extensions/pi-destructive-guard.ts              # Pi `bash` + `powershell` TUI safety guard
├── plugins/opencode-destructive-guard.js           # OpenCode 2.x (`{ id, setup }`) safety plugin
├── tests/                                          # Cross-runtime guard test suite (Python + Node)
├── assets/logo.svg                                 # Plugin icon
├── agents/verifier.md                              # Read-only Two-Axis blast-radius verifier
└── skills/
    ├── init-repo/
    │   ├── SKILL.md                                # Day-0 Greenfield & Brownfield bootstrapper
    │   ├── scripts/                                # Self-contained stdio, Pi, and OpenCode guards
    │   └── resources/                              # Self-contained templates (AGENTS, ADR, hooks, verifiers)
    ├── quick/SKILL.md                              # Size-0 fast-path (<=2 files, 0 contracts)
    ├── spec/
    │   ├── SKILL.md                                # Phase 1: Grounded One-Way-Door interview
    │   └── references/spec.template.md             # Self-contained fallback spec template
    └── ship/
        ├── SKILL.md                                # Phase 2: Playbook build, QA, memory sync & PR
        └── references/verifier-rubric.md           # Self-contained 2-axis rubric for generic subagents
```

### Customization & Maintainer Validation
- **Per-Repository Skill Override:** Workspace skills override global plugins—drop a customized `.agents/skills/ship/SKILL.md` into any repo that needs bespoke compliance or deploy steps.
- **Toggle Safety Hook:** Set `"enabled": false` under `"destructive-command-guard"` in `hooks.json` if you want to disable the `PreToolUse` command filter locally.
- **Validate Package Across Tests, Parity & Strict Validators (Local or CI):**
  ```bash
  ./scripts/sync.sh --check
  python3 tests/package_integrity_test.py && python3 tests/guard_test.py && node tests/js_guards_test.mjs
  agy plugin validate . --strict
  claude plugin validate . --strict
  ```

---

## Credits & Inspiration

`yadl` stands on the shoulders of several pioneering open-source agent workflows and software architecture guides:

- **[`mattpocock/skills`](https://github.com/mattpocock/skills) (Matt Pocock):** Inspired the human-only one-time repository bootstrap pattern (`/setup-matt-pocock-skills`), domain glossary seeding, boundary-only `/tdd` seam testing (mocking strictly external boundaries to prevent tautological tests), two-axis `/code-review` (separating Spec Conformance from Standards/Smells), and multi-session `/handoff` checkpointing.
- **[`cursor/plugins/pstack`](https://github.com/cursor/plugins/tree/main/pstack) (Lauren Tan / `@poteto`):** Inspired intent-based playbook routing (`/poteto-mode` across Feature, Bugfix reproduce-first, and Refactor), *"scaffold-before-features"* (wiring the verification harness before feature code), and the **One-Way-Door** decision filter (`/architect`) that only interrupts humans on irreversible choices.
- **[`garrytan/gstack`](https://github.com/garrytan/gstack) (Garry Tan):** Inspired multi-lens pre-code pressure testing, live browser `/qa` paired with mandatory regression-test locking, `/document-release` zero-rot documentation drift synchronization, and deterministic pre-execution destructive-command hooks.
- **[`github/spec-kit`](https://github.com/github/spec-kit) (GitHub):** Inspired Spec-Driven Development (SDD) separation between permanent project governance (*Constitution*) and per-feature executable specifications, structured `/clarify` ambiguity taxonomies, and single-trigger post-spec execution.
- **[`awslabs/aidlc-workflows`](https://github.com/awslabs/aidlc-workflows) (AWS AI-DLC):** Inspired framing AI delivery around *Inception* (front-loaded intent & decision elaboration) and *Construction Bolts* (tightly scoped, independently verifiable vertical slices) with explicit human governance gates.
- **[`obra/superpowers`](https://github.com/obra/superpowers) (Jesse Vincent) & [`gsd-build/get-shit-done`](https://github.com/gsd-build/get-shit-done) (TÂCHES):** Inspired the root-cause-first 3-strike debugging circuit breaker (`systematic-debugging`), fresh `verify` execution after the final edit (`verification-before-completion`), and goal-backward anti-stub/end-to-end wiring checks in `verifier`.
- **[`Fission-AI/OpenSpec`](https://github.com/Fission-AI/OpenSpec) & [`trailofbits/skills`](https://github.com/trailofbits/skills) (Trail of Bits):** Inspired explicit `[ADD | MODIFY | REMOVE]` contract delta tags for brownfield test-tamper gating (`OpenSpec`) and differential fail-closed security auditing against fallback secrets and loosened auth (`insecure-defaults` / `differential-review`).
- **[`ARCHITECTURE.md`](https://matklad.github.io/2021/02/06/ARCHITECTURE.md.html) (Aleksey Kladov / `matklad`) & [MADR](https://adr.github.io/madr/):** Inspired the concise, non-rotting `docs/architecture.md` bird's-eye topology map and lightweight Markdown Architecture Decision Records (`docs/decisions/`).
- **Anthropic, OpenAI & Google Antigravity Harness Engineering Guides:** Inspired multi-context session separation (fresh coding session after planning), decoupled fresh-context read-only critic/verifier loops, progressive-disclosure `AGENTS.md` / `SKILL.md` loading, and contract-first isolated git worktree execution.

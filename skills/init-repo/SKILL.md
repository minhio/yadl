---
name: init-repo
description: >-
  Bootstrap a brand-new Day-0 greenfield product or an existing brownfield
  repository for the YADL (Yet Another Dev Loop) workflow (quick / spec -> ship).
  Use ONLY when the user explicitly asks to initialize, bootstrap, or configure
  a repo for YADL.
---

# Initialize Repository (`init-repo`)

This meta-skill configures either a **Day-0 empty directory** or an **existing codebase** so future work runs on rails (`quick` for micro-edits, `spec` -> `ship` for features/bugs) with compounding 4-tier repo memory. Never invoke automatically from another skill.

## Step 1: Detect Repo Mode (Greenfield vs. Brownfield)
Inspect the workspace root:
- **Day-0 Greenfield Mode:** Empty directory (or bare `git init` / `README.md` only) with no application manifest (`package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`, etc.). Proceed to **Step 2A**.
- **Brownfield Mode:** Existing manifests and source code exist. Audit language, frameworks, DB/ORM, external integrations, entrypoints, auth/tenancy boundaries, dev URL/port, UI smoke runner, whether a unified `verify` script exists, any existing `AGENTS.md` / `agents.md` / `CLAUDE.md` instructions, and 3–6 domain glossary terms. Proceed to **Step 2B**.

## Step 2A: Day-0 Greenfield Walking-Skeleton Interview (3–4 Questions)
Ask the user to lock initial **Product Stack One-Way Doors** (use your harness's structured multiple-choice question tool such as `ask_question` or `AskUserQuestion` when available, otherwise ask numbered plain-text multiple-choice questions with `(Recommended)` defaults):
1. **Runtime & App Stack** (e.g., TypeScript + Vite/React + Hono/Cloudflare Workers, Next.js full-stack, Python FastAPI + Vite, etc.)
2. **Data & Auth Layer** (e.g., Postgres/Drizzle + Supabase/BetterAuth, Cloudflare D1, SQLite, None yet)
3. **Deployment & Preview Target** (e.g., Cloudflare Workers Previews, Vercel, Fly.io, Docker/CI)
4. **Task Source & Portability Mode** (`Local specs/` vs. `GitHub Issues` / `Linear`; `Lean Repo` vs. `Self-Contained Repo`)

Then **scaffold the Walking Skeleton + Verification Harness FIRST** (*scaffold-before-features*):
- Initialize Git (if needed), `.gitignore`, `.env.example`, package manifest, strict compiler config (`strict: true`), linter, minimal health/entrypoint skeleton, and **1 real passing canary test** wired into a single deterministic `verify` command (e.g., `pnpm verify`).
- Continue to **Step 3** (and record the chosen stack as `docs/decisions/001-initial-stack.md`).

## Step 2B: Brownfield 1-Turn Setup Confirmation (At Most 3 Questions)
Ask **only** what cannot be inferred:
1. **Verification Gate:** If no unified `verify` script exists, confirm adding one (show exact proposed command, e.g., `"verify": "tsc --noEmit && eslint . && vitest run"`).
2. **Task / Spec Source:** `(Recommended) Local specs/` | `GitHub Issues + specs/` | `Linear + specs/`.
3. **Portability Mode:**
   - `(Recommended) Lean Repo — commit AGENTS.md, specs/_template.md, and docs/ memory scaffold (use global yadl plugin)`
   - `Self-Contained Repo — also vendor quick/spec/ship skills, read-only verifier profiles, and safety guards for your team's harnesses (.claude/, .codex/, .cursor/, .opencode/, .pi/, .github/) into Git`

## Step 3: Tailored 4-Tier Memory & Template Generation
1. **Tier 1 — Constitution (`AGENTS.md`, strictly `<80` lines):** If a lowercase `agents.md` exists, normalize casing first (`git mv agents.md AGENTS.md`) so Git and case-sensitive filesystems never create duplicates. Populate [AGENTS.template.md](./resources/AGENTS.template.md) with real commands, directory paths, memory pointers, and domain glossary—preserving and merging unique rules from any existing `AGENTS.md` or `CLAUDE.md` (if an existing `CLAUDE.md` was present, replace its contents with `@AGENTS.md` even in `Lean Repo` mode so Claude Code loads `AGENTS.md` rather than a stale `CLAUDE.md`), splitting subsystem-only laws to `src/<subsystem>/AGENTS.md` (confirming first if an existing `>80`-line file needs major restructuring), and never duplicating linter style rules in prose.
2. **Tier 2 — ADR Index (`docs/decisions/`):** Create `docs/decisions/README.md` from [decisions-index.template.md](./resources/decisions-index.template.md) and `docs/decisions/_template.md` from [adr.template.md](./resources/adr.template.md) (plus `001-initial-stack.md` in Greenfield Mode, or 1–3 clear foundational ADRs in Brownfield Mode).
3. **Tier 3 — System Map & Landmines (`docs/architecture.md` + `docs/gotchas.md`):** Populate a `~50`-line `docs/architecture.md` from [architecture.template.md](./resources/architecture.template.md) and create `docs/gotchas.md` from [gotchas.template.md](./resources/gotchas.template.md) if absent.
4. **Tier 4 — Executable Spec & Archive (`specs/`):** Copy [spec.template.md](./resources/spec.template.md) to `specs/_template.md` and ensure `specs/archive/` is ready for shipped receipts.
5. **Optional Self-Contained Cross-Harness Bridges (only if selected; generate for the harnesses used in the repo):**
   - **Shared Guard Script:** Copy [destructive-guard.sh](./scripts/destructive-guard.sh) to `.agents/hooks/destructive-guard.sh` (`chmod +x`; requires POSIX `sh` and `python3` in `PATH`—macOS, Linux, WSL, or Windows with Git Bash + Python 3).
   - **Google Antigravity (`agy`):** Copy [agy-hooks.template.json](./resources/agy-hooks.template.json) to `.agents/hooks.json` and [claude-verifier.template.md](./resources/claude-verifier.template.md) to `.agents/agents/verifier.md`.
   - **Claude Code:** Ensure `CLAUDE.md` (`@AGENTS.md`) exists at repo root, copy [claude-verifier.template.md](./resources/claude-verifier.template.md) to `.claude/agents/verifier.md`, and merge/copy [claude-settings.template.json](./resources/claude-settings.template.json) into `.claude/settings.json`.
   - **OpenAI Codex & Cursor:** Copy [codex-verifier.template.toml](./resources/codex-verifier.template.toml) to `.codex/agents/verifier.toml`, [codex-hooks.template.json](./resources/codex-hooks.template.json) to `.codex/hooks.json`, [claude-verifier.template.md](./resources/claude-verifier.template.md) to `.cursor/agents/verifier.md`, and [cursor-hooks.template.json](./resources/cursor-hooks.template.json) to `.cursor/hooks.json`.
   - **OpenCode 2.x (`opencode`):** Copy [opencode-verifier.template.md](./resources/opencode-verifier.template.md) to `.opencode/agents/verifier.md` and [opencode-destructive-guard.js](./scripts/opencode-destructive-guard.js) to `.opencode/plugins/yadl-guard.js`.
   - **Pi (`pi`):** Copy [pi-destructive-guard.ts](./scripts/pi-destructive-guard.ts) to `.pi/extensions/yadl-guard.ts`.
   - **GitHub Copilot:** Copy [copilot-verifier.agent.template.md](./resources/copilot-verifier.agent.template.md) to `.github/agents/verifier.agent.md`.
   - **Shared Skills:** If sibling skills `../quick`, `../spec`, and `../ship` are present, copy them into `.agents/skills/` (and symlink `.claude/skills` -> `../.agents/skills`, or copy directly into `.github/skills/` for Copilot-only or Windows repos without Git symlinks) so the workflow travels via `git clone`; if sibling skills are absent (e.g., standalone `init-repo` install), install them into the repo via `npx skills add minhio/yadl --skill quick --skill spec --skill ship` or warn the user explicitly instead of skipping silently.

## Step 4: Baseline Smoke Test
Run the unified `verify` command once and report files created, `verify` exit status, and exact commands for `quick` (micro-edits) vs. `spec` -> `ship` (features/bugs).

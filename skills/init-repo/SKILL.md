---
name: init-repo
description: >-
  Set up YADL in a new or existing project, inspect an installation or repair
  outdated skills, hooks and reviewer profiles. Use only on explicit request.
---

# Initialize, inspect or repair

## 1. Inventory before writing

Identify the requested operation. **Inspect** is read-only. **Initialize** adds missing pieces. **Repair or upgrade** reconciles drift in existing installations. Never initialize automatically from another skill.

Locate the repository root and package boundaries. Inventory tracked and untracked paths, casing, symlinks, local changes, instruction files, custom skills, hooks, verifiers, decision IDs and existing templates. Check applicable rules. Report conflicts and proposed changes. Distinguish documented commands from observed results. Mark unrun checks as unverified. In inspect mode stop here with missing, current and conflicting components.

- **Greenfield** means empty, Git metadata or a starter README only. Ask only unsettled choices for runtime and application, data and auth, deployment and previews, task source and portability. Offer numbered options with a recommended default. Initialize Git as needed, ignore local secrets, add example configuration, appropriate strict tooling, a minimal entry point and one real passing canary wired to a deterministic full gate. Record a consequential stack choice as ADR 001 when there is a decision and rationale to preserve. Leave Git uncommitted unless authorized.
- **Brownfield** includes source-only projects, libraries, infrastructure and monorepos even without manifests. Inspect runtimes, integrations, boundaries, existing CI, tests and dev server. Reuse current commands. If a unified gate is missing, propose the exact command for confirmation and retain package-specific checks. Never scaffold over an existing app.

Infer or ask for the task source (local specs, GitHub or Linear plus specs), Lean Repo (default, global skills) or Self-Contained Repo (vendored), and only the hosts actually used.

## 2. Preserve project ownership

Apply these rules to every destination below. Create missing files, skip equivalent content and merge only missing entries. Preserve local text, custom tools, settings, comments, symlinks and unrelated changes. Never follow a symlink to write through it. When existing content differs reconcile against the last known shipped version where available. Show unresolved conflicts for a decision and leave those paths untouched. Never overwrite entire directories.

Normalize a lone lowercase `agents.md` through a unique temporary name when required by the filesystem. Use `git mv` only for tracked files, an ordinary rename for untracked files. Compare both the Git index and exact directory entries. If distinct case variants coexist, reconcile all unique rules before proposing consolidation. Preserve `CLAUDE.md` and existing imports. Add a single `@AGENTS.md` import only if needed and avoid circular imports.

## 3. Add only useful project guidance

Default to lean setup. Reuse existing documentation in place, link only files that exist and omit unused template fields. Honor explicit requests for fuller scaffolding.

- Adapt [project instructions](./resources/AGENTS.template.md) with real commands, paths and glossary. Keep new root instructions under 80 lines. Agree major restructuring of existing rules before moving subsystem instructions closer to their code.
- When recording a durable decision or maintaining an existing decision log, under `docs/decisions/` merge the [index](./resources/decisions-index.template.md) and [ADR template](./resources/adr.template.md). Preserve accepted decisions and IDs. Seed only evidenced missing foundational decisions using unused numbers. Remove placeholder rows once populated.
- Add an [architecture map](./resources/architecture.template.md) in `docs/architecture.md` only for meaningful boundaries or data flows. Record [gotchas](./resources/gotchas.template.md) in `docs/gotchas.md` only for observed surprises.
- Merge the [spec template](./resources/spec.template.md) into `specs/_template.md` when local planning is enabled. Preserve existing specs. Create the archive at first delivery.

## 4. Self-contained installations only

Install only the selected hosts. Resolve all resource links from this skill. For strict JSON use the [merge preview](./scripts/merge_hooks.py) via `python3 <script> <existing-or-new-target> <template>`. Review stdout, then apply only the intended diff. Never redirect into the input file. Preserve additional handlers on the same event. Manually reconcile JSONC, disabled hooks, custom paths or conflicting versions. Avoid registering a second active copy of an installed plugin hook.

- **Shared stdio** — Install [launcher](./scripts/destructive-guard.sh) with execute permission and [Python module](./scripts/destructive-guard.py) together under `.agents/hooks/`. Require POSIX sh and Python 3. For native Windows Antigravity use the direct Python template with `python` on PATH.
- **Antigravity** — Merge [POSIX](./resources/agy-hooks.template.json) or [Windows](./resources/agy-windows-hooks.template.json) into `.agents/hooks.json`. Install the [verifier](./resources/agy-verifier.template.md) at `.agents/agents/verifier.md`.
- **Claude Code** — Merge [settings](./resources/claude-settings.template.json) into `.claude/settings.json` and install the [verifier](./resources/claude-verifier.template.md) at `.claude/agents/verifier.md`.
- **Codex** — Merge [hooks](./resources/codex-hooks.template.json) into `.codex/hooks.json` and install the [role](./resources/codex-verifier.template.toml) at `.codex/agents/verifier.toml`.
- **Cursor** — Merge [hooks](./resources/cursor-hooks.template.json) into `.cursor/hooks.json` and install the [verifier](./resources/claude-verifier.template.md) at `.cursor/agents/verifier.md`.
- **OpenCode 2.x** — Install the [profile](./resources/opencode-verifier.template.md) at `.opencode/agents/verifier.md` and [plugin](./scripts/opencode-destructive-guard.js) at `.opencode/plugins/yadl-guard.js`.
- **Pi** — Install the [extension](./scripts/pi-destructive-guard.ts) at `.pi/extensions/yadl-guard.ts`.
- **GitHub Copilot** — Install the [profile](./resources/copilot-verifier.agent.template.md) at `.github/agents/verifier.agent.md`.

Vendor quick, spec and ship including references and scripts from the same release into the selected project skill locations, e.g. `.agents/skills/`, `.claude/skills/` or `.github/skills/`. Preserve local overrides. If sibling skills are unavailable, use the project's approved skill installer at the matching revision or explicitly report missing skills.

## 5. Verify and report

Run the project gate, then confirm another inventory and merge preview require no further changes. Report files changed, preserved conflicts and exit status. For each host separately report skill and verifier discovery, effective read/search tools, hook location, trust and a harmless smoke result. In Codex ask the owner to review new or changed hooks in `/hooks` or Settings → Hooks. Never grant trust for them. Mark pending or untested capabilities explicitly. Give the actual invocation names for quick, spec and ship.

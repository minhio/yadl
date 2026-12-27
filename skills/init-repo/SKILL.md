---
name: init-repo
description: >-
  Set up YADL in a new or existing project, inspect an installation or repair
  outdated skills and reviewer profiles. Use only on explicit request.
---

# Initialize, inspect or repair

## 1. Inventory before writing

Identify the requested operation. **Inspect** is read-only. **Initialize** (the default for a bare `init-repo` invocation) adds missing pieces and automatically refreshes unmodified, outdated YADL project verifiers, even when setup is otherwise complete. **Repair** fixes missing or outdated files in an existing setup. An explicit verifier-only request limits repair to existing project profiles. Never initialize automatically from another skill.

Locate the repository root and package boundaries. Inventory tracked and untracked paths, casing, symlinks, local changes, instruction files, custom skills, verifiers, decision IDs and existing templates. Check applicable rules. Report conflicts and proposed changes. Distinguish documented commands from observed results. Mark unrun checks as unverified.

Use the hosts the user names, otherwise the current client. Ask if the target is unclear. A directory left by another tool does not select that host. In inspect mode, use section 4 to report which reviewer each host would reuse, install, refresh or skip and any fallback. Stop without writing. For verifier-only requests, limit work to sections 1, 2, 4 and 6. Skip project setup questions and all unrelated edits.

- **Greenfield** means empty, Git metadata or a starter README only. Ask only unsettled choices for runtime and application, data and auth, deployment and previews, task source and portability. Offer numbered options with a recommended default. Initialize Git as needed, ignore local secrets, add example configuration, appropriate strict tooling, a minimal entry point and one real passing canary wired to a deterministic full gate. Record a consequential stack choice as ADR 001 when there is a decision and rationale to preserve. Leave Git uncommitted unless authorized.
- **Brownfield** includes source-only projects, libraries, infrastructure and monorepos even without manifests. Inspect runtimes, integrations, boundaries, existing CI, tests and dev server. Reuse current commands. If a unified gate is missing, propose the exact command for confirmation and retain package-specific checks. Never scaffold over an existing app.

Infer or ask for the task source (local specs, GitHub or Linear plus specs) and skill location (Lean Repo with global skills by default, or Self-Contained Repo with project copies).

## 2. Preserve project ownership

Apply these rules to every destination below. Create missing files, skip equivalent content and merge only missing entries. Preserve local text, custom tools, settings, comments, symlinks and unrelated changes. Never follow a symlink to write through it. When existing content differs reconcile against the last known shipped version where available. Show unresolved conflicts for a decision and leave those paths untouched. Never overwrite entire directories.

Normalize a lone lowercase `agents.md` through a unique temporary name when required by the filesystem. Use `git mv` only for tracked files, an ordinary rename for untracked files. Compare both the Git index and exact directory entries. If distinct case variants coexist, reconcile all unique rules before proposing consolidation. Preserve `CLAUDE.md` and existing imports. Add a single `@AGENTS.md` import only if needed and avoid circular imports.

## 3. Add only useful project guidance

During setup follow the [knowledge guide](./references/knowledge.md). Discover the project index and reuse existing sources. Only explicit setup may seed useful pointers and a matching index. Skip empty scaffolding and preserve custom paths. Inspection and verifier-only refresh never change knowledge.

Use the bundled [read-only index helper](./scripts/knowledge_index.py) from the project root. Pass `--root docs/facts` for a project that designates that directory. For authorized pointers, run `--render`, compare the complete preview against existing content and apply its exact UTF-8 bytes only after the safety and ownership checks. Run `--check` before reporting success. Prefer a short pointer without a body. Keep transient findings out of it.

Locate existing project review lessons for on-demand use. Leave creation to authorized repairs. Preserve any designated knowledge path. The default is `.agents/review/lessons.md`. Do not preload lessons into agent instructions. Default to lean setup. Reuse existing documentation in place, link only files that exist and omit unused template fields. Honor explicit requests for fuller scaffolding.

- Adapt [project instructions](./resources/AGENTS.template.md) with real commands, paths and glossary. Keep new root instructions under 80 lines. Agree major restructuring of existing rules before moving subsystem instructions closer to their code.
- When recording a durable decision or maintaining an existing decision log, under `docs/decisions/` merge the [index](./resources/decisions-index.template.md) and [ADR template](./resources/adr.template.md). Preserve accepted decisions and IDs. Seed only evidenced missing foundational decisions using unused numbers. Remove placeholder rows once populated.
- Add an [architecture map](./resources/architecture.template.md) in `docs/architecture.md` only for meaningful boundaries or data flows. Record [gotchas](./resources/gotchas.template.md) in `docs/gotchas.md` only for observed surprises.
- When local planning is enabled, merge the [spec template](./resources/spec.template.md) into `specs/_template.md` and the [example plan](./resources/plan.template.json) into `specs/_plan.template.json`. Keep project-specific fields in the narrative. Preserve existing specs. Create the archive at first delivery.

## 4. Set up independent review in either mode

Work from the project root, one selected host at a time. Global skills can use a project verifier. Limit profile changes to the selected host’s project-local YADL verifier files. Leave global profiles, plugin profiles and system services unchanged. Antigravity and Pi ship no project verifier template and default to their read-only fallbacks.

1. Inventory project, plugin and global reviewers, including custom agents. Respect opt-outs, disabled profiles and project preferences. Never infer ownership or suitability from a name. Reuse a compatible existing reviewer unless the user requests a separate YADL agent.
2. Check existing project files with the [profile helper](./scripts/refresh_verifier.py) before deciding to reuse or install. Run `python3 "<installed init-repo>/scripts/refresh_verifier.py" codex` with the selected host ID. Check the original `verifier` filename too by adding `--legacy`. During inspection, report the preview and stop without writing.
3. Leave current, customized, linked, disabled or conflicting profiles alone. If both files are YADL copies, report the duplicate and skip both. The helper matches the whole file against [known templates](./resources/verifier-history.json). If it cannot run or write, report the pending action and reason. Never substitute a manual overwrite.
   - **Initialization or repair** — For a single `outdated` result, automatically rerun the same command with `--apply` to refresh in place. Keep the path and agent name. Run the preview again to confirm `current`.
   - **Explicit repair only** — For a single `retired` result, use `--apply` to remove the retired Antigravity profile. During initialization preserve it and explain how to request removal.
4. During initialization or full repair, install a missing reviewer by default when allowed. Copy the template to its `yadl-verifier` path, creating missing parents. A fallback reader does not count as a registration. Preserve unrelated `verifier` files. Never duplicate an existing YADL registration, overwrite an occupied name or install a missing agent during a refresh-only request.
5. Check discovery and read-only search capabilities where available. Report restricted paths, reload needs, undiscovered profiles and the fallback. Never grant trust or expand permissions.

- **Antigravity** (`antigravity`) — Unless the project already provides a shell-free (`no run_command`) custom verifier with confirmed read-only file and repository search access, use the built-in `research` subagent with Terminal Sandbox (`--sandbox`) enabled and the rubric from `ship`, confirming effective read-only workspace access and working repository search (in Antigravity CLI 1.6.1 runtime checks, custom Markdown agents only received `read_file` because `grep_search`, `find_by_name` and `list_dir` were deprecated no-ops; if Terminal Sandbox is disabled for `research` or read-only search access cannot be established, review reports BLOCKED). During repair, `refresh_verifier.py antigravity` (and `--legacy`) with `--apply` removes a single unmodified retired YADL profile at `.agents/agents/yadl-verifier.md` or `.agents/agents/verifier.md` and skips duplicate, unreadable-sibling or self-aliased copies.
- **Claude Code** (`claude-code`) — Install the [verifier](./resources/claude-verifier.template.md) at `.claude/agents/yadl-verifier.md`.
- **Codex** (`codex`) — Install the [role](./resources/codex-verifier.template.toml) at `.codex/agents/yadl-verifier.toml`.
- **Cursor** (`cursor`) — Install the [verifier](./resources/claude-verifier.template.md) at `.cursor/agents/yadl-verifier.md`.
- **OpenCode 2.x** (`opencode`) — Install the [profile](./resources/opencode-verifier.template.md) at `.opencode/agents/yadl-verifier.md`.
- **Pi** — Use a separate read-only CLI session with the rubric from `ship`.
- **GitHub Copilot** (`github-copilot`) — Install the [profile](./resources/copilot-verifier.agent.template.md) at `.github/agents/yadl-verifier.agent.md`.

## 5. Copy skills only for Self-Contained Repo

For Lean Repo skip this step. Otherwise vendor quick, spec, ship and review including references, resources and scripts from the same release into the selected project skill locations, e.g. `.agents/skills/`, `.claude/skills/` or `.github/skills/`. Preserve local overrides. If sibling skills are unavailable, use the project's approved skill installer at the matching revision or explicitly report missing skills.

## 6. Verify and report

Run the project gate, then confirm another inventory requires no further changes. Report files changed, preserved conflicts and exit status. For each host give the actual invocation names for quick, spec, ship and review, the reviewer reused, installed or refreshed (name and path where known), fallback and any pending or unverified capabilities.

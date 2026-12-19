---
name: init-repo
description: >-
  Set up YADL in a new or existing project, inspect an installation or repair
  outdated skills and reviewer profiles. Use only on explicit request.
---

# Initialize, inspect or repair

## 1. Inventory before writing

Identify the requested operation. **Inspect** is read-only. **Initialize** adds missing pieces. **Repair** fixes missing or outdated files in an existing setup. Never initialize automatically from another skill.

Locate the repository root and package boundaries. Inventory tracked and untracked paths, casing, symlinks, local changes, instruction files, custom skills, verifiers, decision IDs and existing templates. Check applicable rules. Report conflicts and proposed changes. Distinguish documented commands from observed results. Mark unrun checks as unverified.

Use the hosts the user names, otherwise the current client. Ask if the target is unclear. A directory left by another tool does not select that host. In inspect mode, use section 4 to report which reviewer each host would reuse, install or skip and any fallback. Stop without writing.

- **Greenfield** means empty, Git metadata or a starter README only. Ask only unsettled choices for runtime and application, data and auth, deployment and previews, task source and portability. Offer numbered options with a recommended default. Initialize Git as needed, ignore local secrets, add example configuration, appropriate strict tooling, a minimal entry point and one real passing canary wired to a deterministic full gate. Record a consequential stack choice as ADR 001 when there is a decision and rationale to preserve. Leave Git uncommitted unless authorized.
- **Brownfield** includes source-only projects, libraries, infrastructure and monorepos even without manifests. Inspect runtimes, integrations, boundaries, existing CI, tests and dev server. Reuse current commands. If a unified gate is missing, propose the exact command for confirmation and retain package-specific checks. Never scaffold over an existing app.

Infer or ask for the task source (local specs, GitHub or Linear plus specs) and skill location (Lean Repo with global skills by default, or Self-Contained Repo with project copies).

## 2. Preserve project ownership

Apply these rules to every destination below. Create missing files, skip equivalent content and merge only missing entries. Preserve local text, custom tools, settings, comments, symlinks and unrelated changes. Never follow a symlink to write through it. When existing content differs reconcile against the last known shipped version where available. Show unresolved conflicts for a decision and leave those paths untouched. Never overwrite entire directories.

Normalize a lone lowercase `agents.md` through a unique temporary name when required by the filesystem. Use `git mv` only for tracked files, an ordinary rename for untracked files. Compare both the Git index and exact directory entries. If distinct case variants coexist, reconcile all unique rules before proposing consolidation. Preserve `CLAUDE.md` and existing imports. Add a single `@AGENTS.md` import only if needed and avoid circular imports.

## 3. Add only useful project guidance

Default to lean setup. Reuse existing documentation in place, link only files that exist and omit unused template fields. Honor explicit requests for fuller scaffolding.

- Adapt [project instructions](./resources/AGENTS.template.md) with real commands, paths and glossary. Keep new root instructions under 80 lines. Agree major restructuring of existing rules before moving subsystem instructions closer to their code.
- When recording a durable decision or maintaining an existing decision log, under `docs/decisions/` merge the [index](./resources/decisions-index.template.md) and [ADR template](./resources/adr.template.md). Preserve accepted decisions and IDs. Seed only evidenced missing foundational decisions using unused numbers. Remove placeholder rows once populated.
- Add an [architecture map](./resources/architecture.template.md) in `docs/architecture.md` only for meaningful boundaries or data flows. Record [gotchas](./resources/gotchas.template.md) in `docs/gotchas.md` only for observed surprises.
- When local planning is enabled, merge the [spec template](./resources/spec.template.md) into `specs/_template.md` and the [example plan](./resources/plan.template.json) into `specs/_plan.template.json`. Keep project-specific fields in the narrative. Preserve existing specs. Create the archive at first delivery.

## 4. Set up independent review in either mode

During initialization or repair, handle each selected host independently. Global skills still get a project verifier when needed. Keep global settings unchanged.

1. Check available agents, installed plugins and project and global profiles for a dedicated verifier, including namespaced or customized equivalents. Reuse an existing reviewer. Skip registration if the user opted out or a profile is disabled. Preserve conflicting or undiscovered profiles and report the issue. Never overwrite a custom reviewer or register a duplicate.
2. If missing and registration is allowed, copy the matching bundled profile below to its project path, creating missing parent directories. Apply the ownership rules above. Do this by default without a separate setup question. A general-purpose reader is a fallback and does not replace registration. Pi uses the fallback directly.
3. Check discovery and read-only search capabilities where the host exposes them. Distinguish a file on disk from a usable agent. If writing is restricted, discovery needs a reload, or capabilities are uncertain, report the limitation and the independent review fallback. Do not grant trust or expand permissions.

- **Antigravity** — Install the [verifier](./resources/agy-verifier.template.md) at `.agents/agents/verifier.md`.
- **Claude Code** — Install the [verifier](./resources/claude-verifier.template.md) at `.claude/agents/verifier.md`.
- **Codex** — Install the [role](./resources/codex-verifier.template.toml) at `.codex/agents/verifier.toml`.
- **Cursor** — Install the [verifier](./resources/claude-verifier.template.md) at `.cursor/agents/verifier.md`.
- **OpenCode 2.x** — Install the [profile](./resources/opencode-verifier.template.md) at `.opencode/agents/verifier.md`.
- **Pi** — Use a separate read-only CLI session with the rubric from `ship`.
- **GitHub Copilot** — Install the [profile](./resources/copilot-verifier.agent.template.md) at `.github/agents/verifier.agent.md`.

## 5. Copy skills only for Self-Contained Repo

For Lean Repo skip this step. Otherwise vendor quick, spec and ship including references and scripts from the same release into the selected project skill locations, e.g. `.agents/skills/`, `.claude/skills/` or `.github/skills/`. Preserve local overrides. If sibling skills are unavailable, use the project's approved skill installer at the matching revision or explicitly report missing skills.

## 6. Verify and report

Run the project gate, then confirm another inventory requires no further changes. Report files changed, preserved conflicts and exit status. For each host give the actual invocation names for quick, spec and ship, the reviewer reused or installed (name and path where known), fallback and any pending or unverified capabilities.

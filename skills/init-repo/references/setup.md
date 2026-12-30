# Optional setup

Apply the [inventory and preservation rules](../SKILL.md) to every destination. Select only the relevant section.

## Existing instructions

Compare the index with exact directory entries. When normalization is requested, rename a lone `agents.md` to `AGENTS.md` via a unique temporary name. Use `git mv` only for tracked files. If variants coexist, reconcile all unique rules before proposing consolidation. Keep `CLAUDE.md` and imports. Add a single `@AGENTS.md` import only if needed and avoid cycles. Agree on major reorganizations before moving instructions.

## Start a new app

Scaffold only on request in an empty directory or one containing just Git metadata or a starter README. Treat source, libraries, infrastructure and monorepos as existing projects even without manifests. Never scaffold over them.

Resolve unsettled runtime, data, authentication and deployment choices first. Offer numbered choices and a recommendation. Initialize Git when authorized, ignore secrets, add example configuration, suitable tooling and a minimal entry point. Wire one real passing test to a deterministic gate. Leave work uncommitted unless authorized.

## Formal planning

Confirm the task source when needed. For local templates merge the [spec](../resources/spec.template.md) into `specs/_template.md` and [example plan](../resources/plan.template.json) into `specs/_plan.template.json`. Keep project-specific fields in the narrative. Preserve existing plans. Create the archive at first delivery.

## Documentation

Reuse existing locations. Record meaningful boundaries in an [architecture map](../resources/architecture.template.md) and observed surprises in [gotchas](../resources/gotchas.template.md). For a consequential decision with known rationale, merge a [decision](../resources/adr.template.md) and [index](../resources/decisions-index.template.md) under `docs/decisions/` or the existing log. Preserve accepted decisions and use unused IDs. Skip empty scaffolding.

## Knowledge

Follow the [knowledge guide](./knowledge.md) for explicitly requested pointers and indexing. Prefer links to existing sources. Use the [read-only helper](../scripts/knowledge_index.py) from the project root with `--root` for a custom path. Compare `--render` to the current index, check destination safety and apply its exact UTF-8 bytes only when authorized. Run `--check`. Leave review lessons to authorized repairs. Never preload them into instructions.

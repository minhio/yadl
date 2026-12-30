---
name: init-repo
description: >-
  On explicit request, inspect readiness for YADL, add minimal project
  guidance or repair selected setup and verifier files.
---

# Set up only what the project needs

YADL can work without initialization. Never run setup implicitly from another skill.

## 1. Inspect first

Locate the root and package boundaries. Read applicable rules, CI, tests and existing docs. Inventory tracked and untracked files, local edits, exact casing, links, custom skills and reviewer profiles. Use the named hosts or the current client. Ask only if unclear. Another tool's directory does not select that host.

Identify the scoped test, full verification command (or equivalent CI checks) and any UI runner. Check whether a fresh independent reader can search symbols, read unchanged files through Git and run Standard's trusted inspector with effective read-only access. Report missing capabilities, including private storage access for shipping. Never grant trust or expand permissions.

- **Inspect** is read-only. Include available reviewers, fallbacks and proposed changes. Skip project execution and writes.
- **Initialize** is the default on bare invocation. Fill gaps in project instructions only.
- **Repair** is limited to the requested files. For verifier-only work skip unrelated setup, questions and project tests.

## 2. Preserve existing work

Reuse the project's paths. Merge missing entries, skip equivalents and preserve local rules, settings, comments and unrelated edits. Never write through links or replace directories. Compare divergent files with their last shipped versions when known. Report unresolved conflicts and leave those paths untouched.

## 3. Add minimal guidance

Adapt [project instructions](./resources/AGENTS.template.md) in place. Include actual commands, where to run them, relevant boundaries and links to existing sources. Omit unused fields. Keep new root guidance under 80 lines. If already sufficient, change nothing. If a gate is missing, propose one for confirmation. Never invent passing results.

## 4. Handle optional requests

- For casing conflicts, client imports, app scaffolding, local planning templates, architecture, decisions or [project knowledge](./references/knowledge.md), consult the relevant [setup option](./references/setup.md). Create only requested materials.
- For profile inspection or explicitly requested verifier installation, refresh or repair, follow [verifier setup](./references/verifiers.md). Prefer a compatible restricted reader. Bare initialization never installs or refreshes a profile.

## 5. Copy skills only on request

Keep installed skills in place by default. For a self-contained project copy quick, spec, ship and review including references, resources and scripts from the same release into the selected host's project skill directory. Preserve overrides. If siblings are unavailable, use an approved installer at that revision or report what is missing.

## 6. Verify and report

After project setup, run the gate when available. Repeat inventory to check idempotency. Report changes, conflicts, observed exits, unverified checks and reviewer limits. Give the actual invocation for each installed skill on the selected clients and one useful next prompt.

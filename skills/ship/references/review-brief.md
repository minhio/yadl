# Independent verifier brief

## Choose a reviewer

Check actual tools and sandbox permissions. Require a fresh context with read and search access to the diff, evidence and unchanged files, and no ability to edit the checkout. A profile or instruction alone cannot guarantee isolation. Codex roles inherit the parent sandbox.

1. Prefer an authorized project, plugin or global verifier following the [current rubric](./verifier-rubric.md) that has confirmed read-only access and working repository search, with no write or shell (`run_command`) tools. Respect project preferences and disabled profiles. If several qualify and no preference is set, prefer `yadl-verifier`. A name alone never qualifies a reviewer—in Antigravity CLI 1.6.1 runtime checks, custom Markdown subagents only received `read_file` (`grep_search`, `find_by_name` and `list_dir` were deprecated no-ops) and could not search the repository unless equipped with a strictly read-only search MCP tool (or native read-only search tools).
2. Otherwise supply the rubric to a restricted reader such as Antigravity `research` (mandatory Terminal Sandbox / `--sandbox` for `research` or any shell-backed reader, plus confirmed effective read-only workspace access and working repository search—ordinary Terminal Sandbox mounts workspaces writable by default, though Antigravity CLI 1.6.1 mounted the workspace read-only for `research`; if sandboxing is disabled or effective read-only access and search cannot be confirmed, report BLOCKED), OpenCode `@explore`, Claude Explore (starts without `CLAUDE.md` and retains `Bash` and MCP tools under parent permissions—confirm non-mutating access first), `codex exec -s read-only` or `pi --no-mcp --no-extensions --tools read,grep,find,ls --no-session -p`.
3. If neither qualifies, report BLOCKED, name the missing capability and leave the spec active for handoff. Never self-review or relax permissions.

Record the reviewer and fallback reason. Switch only for missing capabilities. Preserve findings and conflicting evidence across attempts.

## Request and check the review

Supply the reviewer with the following inputs.

- **Plan** — Project instructions, `spec.md`, `plan.json` and the revision from `plan.json`.
- **Checkout** — Base, head, inventory, complete committed diff and raw local changes including new contents. Follow [safe inspection](./reader.md#safe-inspection). Before the first commit identify the unborn branch and supply the entire project.
- **Evidence** — [Validated record](./run-plan.md#record-independent-evidence), exact `snapshot`, `spec_sha256` and `bolt` from that record, gate results and original test or QA artifacts.
- **Scope** — Separate required and deferred AC lists for a partial review. Include regressions to earlier work. Require all ACs for final delivery.

Save the entire response unchanged as `receipt.json`. Check that `review` is a single nonempty string and each criterion has three string values. Keep malformed replies as private verbatim text outside the active stage, request a corrected receipt and validate it before preparing any reader assignment. Never convert the response on the verifier’s behalf. Check contradictions, missing evidence, unresolved findings and caller citations against the checkout. Inspect tool history when available. Repeat reviews that skipped inspection or lack caller search evidence. If inspection is unavailable, report BLOCKED.

Read the `review` text even on PASS. A violated obligation or unresolved serious risk prevents clearance. Keep incidental observations private through independent discovery, then send them to [triage](./feedback.md#decide-from-evidence). The receipt alone authorizes no edits or delivery.

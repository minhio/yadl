# Independent review brief

## Choose a reviewer

Check actual tools and sandbox permissions. Require a fresh context with read and search access to the diff, evidence and unchanged files, and no ability to edit the checkout. A profile or instruction alone cannot guarantee isolation. Codex roles inherit the parent sandbox.

1. Prefer an authorized project, plugin or global verifier following the [current rubric](./verifier-rubric.md) that has working read and search tools. Respect project preferences and disabled profiles. If several qualify and no preference is set, prefer `yadl-verifier`. A name alone never qualifies a reviewer—on Antigravity 1.6+, custom Markdown subagents only receive `read_file` (`grep_search`, `find_by_name` and `list_dir` are deprecated no-ops) and cannot search unless equipped with a read-only search MCP tool.
2. Otherwise supply the rubric to a restricted reader such as Antigravity `research` (require Terminal Sandbox / `--sandbox` so `run_command` mounts the workspace read-only; if sandboxing is disabled, report BLOCKED), OpenCode `@explore`, Claude Explore (starts without `CLAUDE.md` and retains `Bash` and MCP tools under parent permissions—confirm non-mutating access first), `codex exec -s read-only` or `pi --no-mcp --no-extensions --tools read,grep,find,ls --no-session -p`.
3. If neither qualifies, report BLOCKED, name the missing capability and leave the spec active for handoff. Never self-review or relax permissions.

Record the reviewer and fallback reason. Switch only for missing capabilities. Preserve findings and conflicting evidence across attempts.

## Request and check the review

Supply the reviewer with the following inputs.

- **Plan** — Project instructions, `spec.md`, `plan.json` and the revision from `plan.json`.
- **Checkout** — Base, head, status and complete `git diff <target>...HEAD` plus local changes and new file contents. Before the first commit identify the unborn branch and supply the entire project.
- **Evidence** — [Validated record](./run-plan.md#record-independent-evidence), exact `snapshot`, `spec_sha256` and `bolt` from that record, gate results and original test or QA artifacts.
- **Scope** — Separate required and deferred AC lists for a partial review. Include regressions to earlier work. Require all ACs for final delivery.

Save the entire response unchanged as `receipt.json`. Request a replacement for malformed JSON. Check contradictions, missing evidence, unresolved findings and caller citations against the checkout. Inspect tool history when available. Repeat reviews that skipped inspection or lack caller search evidence. If inspection is unavailable, report BLOCKED.

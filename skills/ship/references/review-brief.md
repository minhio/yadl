# Independent review brief

## Choose a reviewer

At each review, use the first authorized option that can work in a fresh context, read the full diff and evidence, search and open unchanged files, and cannot modify the checkout. Check the host's actual tools and sandbox. A profile file or a read-only instruction alone cannot establish isolation. Codex roles inherit the parent sandbox.

1. Look for a dedicated project, plugin or global verifier in the host's available agents. Respect project preferences and disabled profiles. Confirm the reviewer can follow the [current rubric](./verifier-rubric.md).
2. If no dedicated verifier qualifies, supply that rubric to a restricted reader such as OpenCode `@explore`, Claude Explore or a separate CLI session. Examples include `codex exec -s read-only` in a restricted environment or `pi --no-mcp --no-extensions --tools read,grep,find,ls --no-session -p`.
3. If neither qualifies, report BLOCKED. Name the missing capability, keep the spec active and provide the handoff for a separate reviewer. Never substitute the implementing session or relax permissions.

Record the selected reviewer and any fallback reason in the handoff. Switch reviewers for missing capabilities only. Preserve findings and conflicting evidence across attempts.

## Request and check the review

Supply `spec.md` and `plan.json`, revision, exact `snapshot`, `spec_sha256` and `bolt` from validated evidence, required ACs, instructions, base and head, status, complete `git diff <target>...HEAD` or local diff including new file contents, plan, observed results and test or QA artifacts. Before the first commit supply the entire project and identify the unborn branch.

For partial review, end with separate required and deferred AC lists. Ask for deferred IDs in `review` and regression review of prior work. For final delivery require cumulative coverage of every AC.

Save the entire final response as `receipt.json` without extracting or repairing a fragment. Ask for a corrected response if malformed. Check the explanation for contradictions, missing evidence and unresolved findings even when the JSON passes. Verify caller citations against the checkout and inspect tool history when available. Repeat a review that skipped inspection, supplied no search evidence or assumed unchanged files were compatible. If inspection is unavailable, report BLOCKED.

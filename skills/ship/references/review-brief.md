# Independent review brief

Prefer the installed verifier if it can read and search the checkout without writing. Otherwise use a restricted reader such as OpenCode `@explore`, Claude Explore or an isolated CLI with [the same rubric](./verifier-rubric.md). Examples include `codex exec -s read-only` in a restricted environment or `pi --no-mcp --no-extensions --tools read,grep,find,ls --no-session -p`. Codex roles inherit parent sandbox settings. Report BLOCKED if independent read-only review is unavailable.

Supply the approved spec and revision, Bolt and ACs, instructions, base and head, status, complete `git diff <target>...HEAD` or local diff including new file contents, plan, observed results and test or QA artifacts. Before the first commit supply the entire project and identify the unborn branch.

For partial review, end with separate required and deferred AC lists. Ask for deferred IDs after the table and regression review of prior work. For final delivery require cumulative coverage of every AC.

Verify caller citations against the checkout and inspect tool history when available. Repeat a review that skipped inspection, supplied no search evidence or assumed unchanged files were compatible. If inspection is unavailable, report BLOCKED.

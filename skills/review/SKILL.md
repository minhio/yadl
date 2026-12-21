---
name: review
description: >-
  Independently review a local diff, branch, commit range or previous fixes.
  Report actionable findings and reusable lessons without changing the project.
---

# Review a local changeset

## 1. Select a target

Keep the checkout, index and refs untouched. No publication, edits, test execution or repair authority. A spec is optional. Read project rules, applicable decisions and any supplied scope. Separate unrelated edits. From the project root run [review_snapshot.py](./scripts/review_snapshot.py) using Python 3.12+ and keep its JSON outside the repository.

- Default to HEAD plus staged, unstaged and non-ignored new work. Include the entire project before the first commit.
- For a branch comparison pass `--against main` with the named local target. Include work since the merge base and local changes. For a fixed range pass `--range BASE END` (last three commits use `HEAD~3 HEAD`). Inspect unchanged files at END using Git objects, never current files in their place.
- “Review again” reuses the prior base and scope against the latest contents. Resolve the exact earlier base from the handoff, including after archival. Ask about missing or ambiguous targets. Label a recheck of specific fixes as focused.

Check each layer separately, including changes canceled in later layers. Use `git diff --no-ext-diff --no-textconv` between pinned commits, then `--cached` and the unstaged diff for local work. Read new contents, modes, links and deletions. Include executable changes even with core.filemode disabled on Unix. Use the [report protocol](./references/report.md) for external snapshots or manual checks.

## 2. Arrange independent inspection

The coordinator pins the target and issues a separate [reader brief](./references/reader.md) per role. Use fresh contexts, including for repeats. A person can invoke additional reviews without a limit. Choose the requested model when available. Report actual choices and limitations.

| Mode | Required readers |
| --- | --- |
| Standard (standalone default) | One generalist |
| Thorough (ship default) | Correctness and tests, reliability and security, architecture and integration |
| Deep | Thorough plus each requested extra specialty |

Confirm effective read-only permissions and real search in each session. Check tool grants, search for a symbol and open an unchanged caller. A label or promise is insufficient. Use a restricted reader or isolated CLI such as `codex exec -s read-only` or `pi --no-mcp --no-extensions --tools read,grep,find,ls --no-session -p`. Check inherited tools and sandbox. Disable write-capable tools and escalation. Never count a builder, verifier or prior context. Run sequentially against one pinned target or in parallel when authorized. If any required capability is missing, return BLOCKED with the limitation, completed work and next action. Never reduce coverage silently.

## 3. Review in order

1. Supply each reader only the brief, target, checkout, applicable instructions, requirements and focus. Withhold prior findings, lesson prompts, peers' work, builder conversation and verifier verdict. Preserve initial observations before releasing further material. Note unavoidable exposure. Explicitly targeted checks may name the supplied issue.
2. Apply [project lessons](./references/lessons.md). Record checks and limits.
3. Reconcile prior findings and dispositions independently. Inspect fixes, regressions and disputed conclusions. Keep evidence of disagreement. In a single-turn isolated reader, require the reader to record discovery in its trace before opening separate lesson and prior report files.

## 4. Hand off

Follow the [report protocol](./references/report.md). Recheck target identity. Preserve stale reports as historical and request a fresh assessment on drift. Report findings first with concrete evidence, exclusions, residual uncertainty and proposed lessons. A focused report cannot substitute for comprehensive review. A request to address findings belongs to the builder under approved scope. Return the target and report for that handoff.

---
name: review
description: >-
  Independently review a local diff, branch, commit range or previous fixes.
  Report actionable findings and reusable lessons without changing the project.
---

# Review a local changeset

## 1. Select a target

Skip this check inside `ship`. For standalone review, run the [read-only verifier check](./scripts/check_verifier.py) once from the project root with `python3 -I -B "<installed review>/scripts/check_verifier.py" <host>`. Use the active host (`antigravity`, `claude-code`, `codex`, `cursor`, `github-copilot` or `opencode`). Skip Pi, disabled reviewers and unavailable checks. Relay any reminder once in chat, otherwise stay silent. Continue without editing the profile.

Keep the checkout, index and refs untouched. No publication, edits, test execution or repair authority. A spec is optional. Read project rules, applicable decisions and any supplied scope. Separate unrelated edits. From the project root run [review_snapshot.py](./scripts/review_snapshot.py) using Python 3.12+ and keep its JSON outside the repository.

- Default to HEAD plus staged, unstaged and non-ignored new work. Include the entire project before the first commit.
- When the original base was unborn and the first commit now exists, use `--from-empty` for cumulative review. Retain the null base and inspect all committed paths plus local layers. Never substitute the first commit as the starting point.
- For a branch comparison use its exact local ref, such as `--against refs/heads/main` or `--against refs/remotes/origin/main`. Ask if the requested branch is missing or ambiguous. Include work since the merge base and local changes. For a pinned base use `--against` with the verified full commit ID. Compare directly against that commit even after history diverges, including local changes.
- For a fixed range pass `--range BASE END` (last three commits use `HEAD~3 HEAD`). Inspect unchanged files at END using Git objects, never current files in their place.
- “Review again” reuses the prior base and scope against the latest contents. Resolve the exact earlier base from the handoff, including after archival. Ask about missing or ambiguous targets. Label a recheck of specific fixes as focused.

Check each layer separately, including changes canceled in later layers. Follow the [safe inspection instructions](./references/reader.md#safe-inspection). Include executable changes even with core.filemode disabled on Unix. On POSIX inspect listed files whose local permissions differ from 0644 or 0755, including differences caused by a local umask. Account for mode changes, new contents, links, deleted paths, file and directory replacements, gitlinks and intent-to-add entries. Use the [report protocol](./references/report.md) for external snapshots or manual checks.

When Git reports an inaccessible directory or lists a nested repository as a single directory, stop local capture and require an independently verified external inventory including the nested contents. Also stop for path spelling mismatches, ambiguous case-folded siblings, directory junctions or unsupported reparse points. Establish the exact project boundary before external inspection. Preserve the old report as historical. A fixed commit range still uses only its pinned trees.

## 2. Arrange independent inspection

The coordinator pins the target and issues a separate [reader brief](./references/reader.md) per role. Use fresh contexts, including for repeats. A person can invoke additional reviews without a limit. Choose the requested model when available. Report actual choices and limitations.

Where supported, recommend High reasoning effort for ordinary work. Consider Extra High for consequential ambiguity, a contested severe impact or recurring material failures. Honor explicit choices and review floors. Never automatically change models, effort, roles or budgets.

| Mode | Required readers |
| --- | --- |
| Standard (standalone default) | One generalist |
| Elevated | One generalist plus one relevant specialist |
| Thorough | Correctness and tests, reliability and security, architecture and integration |
| Deep | Thorough plus each requested extra specialty |

Confirm effective read-only permissions and real search in each session. Check tool grants, search for a symbol and open an unchanged caller. A label or promise is insufficient. Use a restricted reader or isolated CLI such as `codex exec -s read-only` or `pi --no-mcp --no-extensions --tools read,grep,find,ls --no-session -p`. Check inherited tools and sandbox. Disable write-capable tools and escalation. Never count a builder, verifier or prior context. Run sequentially against one pinned target or in parallel when authorized. If any required capability is missing, return BLOCKED with the limitation, completed work and next action. Never reduce coverage silently.

## 3. Review in order

1. Supply each reader only the brief, target, checkout, applicable instructions, requirements and focus. Withhold prior findings, lesson prompts, peers' work, builder conversation and verifier verdict. Preserve initial observations before releasing further material. Note unavoidable exposure. Explicitly targeted checks may name the supplied issue.
2. Look up relevant [project knowledge](./references/knowledge.md) and apply [project lessons](./references/lessons.md). Compare each check with the saved discovery. Report what changed, what it independently confirmed and what remains unknown.
3. Reconcile prior findings and dispositions independently. Inspect fixes, regressions and disputed conclusions. Keep evidence of disagreement. In a single-turn isolated reader, require the reader to record discovery in its trace before opening separate lesson and prior report files.

## 4. Hand off

Follow the [report protocol](./references/report.md). Recheck target identity. Preserve stale reports as historical and request a fresh assessment on drift. Report findings first with concrete evidence, exclusions, residual uncertainty and proposed lessons. A standalone focused report cannot clear shipping. Only ship can combine earlier comprehensive coverage with a fresh bounded repair review. A request to address findings belongs to the builder under approved scope. Return the target and report for that handoff.

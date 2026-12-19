---
name: ship
description: >-
  Implement an approved specification or a named Bolt of a multi-PR feature.
  Verify acceptance criteria, obtain independent review and prepare delivery.
---

# Ship a specification

## 1. Confirm scope and baseline

Read project instructions and the target spec. Before writing anything, compare the current revision and scope with the approval record. An “Approved” heading alone cannot resolve conflicting evidence. If the record covers an older revision, stop with no edits, explain what changed and request approval for the current revision or the approved source. An explicit ship request identifying the current revision or Bolt counts as approval for that scope. Record it if pending.

Read architecture, applicable decisions and gotchas. Check for unresolved [TBD] decisions, changed requirements and prior work. A draft without approval, an ambiguous target or missing spec blocks implementation.

Inspect the [verification plan](./references/run-plan.md) before editing. Reconcile every AC with the approved revision and Bolt. Check the commands, expected observations, prerequisites and permissions. For legacy specs map the approved requirements into a local plan first. Resolve missing scope or ambiguous behavior before proceeding.

Identify the intended PR base and record its commit. Preserve the approved spec when changing branches. Keep unrelated work untouched. If this requires moving uncommitted files, resolve checkout ownership first. Run the baseline gate from project instructions or equivalent CI commands. If execution is unavailable, report BLOCKED and stop before writing code or helper scripts. Record existing failures separately and stop on a failing baseline unless the approved bug is the demonstrated cause.

For 10+ planned implementation files, ship one independently testable Bolt per session. Use `<intent>/<NNN-slug>-bolt-<K>` starting with `-bolt-1`. For later Bolts confirm the predecessor is merged into the base or stack directly on its published branch and target it in the PR. Check the predecessor receipt before resuming. Otherwise use the project branch convention for the full spec.

## 2. Build and checkpoint

Read the relevant [intent playbook](./references/execution-playbooks.md). For fewer than ten files choose a single checkout unless three or more independent modules justify the [worktree protocol](./references/worktree-protocol.md). Confirm the planned topology still fits. For recovery or interruptions use [recovery instructions](./references/recovery-protocol.md).

Track work by AC ID. Record reversible discoveries in the contract and handoff notes. Pause for renewed approval before material scope, data, permission or public contract changes. Never silently lower an acceptance criterion.

## 3. Prove the current slice

Run the full gate and, when UI is affected, the [browser checks](./references/browser-qa.md). Sync project instructions, README, example configuration, architecture and gotchas where changed. Keep root instructions under 80 lines by moving subsystem rules to their own directories. When required, write and index the new ADR using a stable spec ID. Update the rollout checklist, mark only implemented and tested Bolts and record remaining work. Keep partial epics active.

Prepare a reviewable snapshot with all intended files including new tests and docs. When commits are authorized, commit scoped changes and verify clean status. For local-only work supply a complete working diff and new file contents, identifying unrelated changes explicitly. Never stage unrelated work.

Execute every in-scope planned test and QA journey against that snapshot. Follow the plan guide and collect [independent evidence](./references/evidence.md). Run [verify_plan.py](./scripts/verify_plan.py) with `--evidence` before requesting review. A missing check, unexplained skip, failure or conflicting result stops delivery. Repair and rerun affected checks and the full gate, then refresh all evidence for the new snapshot.

## 4. Obtain independent review

Use a fresh, read-only reviewer. Confirm its effective tools can read files and search unchanged callers. Prefer the mounted verifier if these conditions hold. Otherwise use a restricted reader such as OpenCode `@explore`, Claude Explore or an isolated CLI with [the same rubric](./references/verifier-rubric.md). Examples include `codex exec -s read-only` in a restricted environment or `pi --no-mcp --no-extensions --tools read,grep,find,ls --no-session -p` with the review brief. Codex roles inherit parent sandbox settings. When isolation or independent review cannot be provided, report BLOCKED.

Supply the approved spec and revision, target Bolt and ACs, applicable instructions, actual base and head, status, complete `git diff <target>...HEAD` or local snapshot, verification plan, actual observations and supporting test and QA artifacts. Require a Verifier Receipt. Only PASS on both axes permits delivery.

For a partial review, end the brief with separate lists of required and deferred IDs from the approved Bolt mapping. For example, “Review only AC-01 in this Bolt. AC-02 belongs to a later Bolt. List AC-02 after the table. Its absence is expected and must not count against this Bolt.” Keep earlier behavior under regression review. For a full review require every AC.

Before accepting PASS, verify the cited caller locations against the checkout and inspect the reviewer tool history when available. A reviewer that assumed unchanged files were compatible, skipped inspection or supplied no search evidence must repeat the review. Report BLOCKED if inspection is unavailable.

Before accepting PASS rerun the plan check with both `--evidence` and `--receipt`. It derives the required IDs from the spec and invokes the receipt checks. Confirm the current snapshot and scope independently. Where Python or file access is unavailable, execute the same plan with native tools and independently check every field. Record the limitation. Missing, failing or contradictory evidence stops delivery even when the reviewer says PASS.

On FAIL repair and repeat steps 3–4 including affected live QA. Limit review to three rounds. On BLOCKED or INCONCLUSIVE follow the recovery protocol. Never self-certify.

## 5. Deliver every verified slice

Follow the [delivery checklist](./references/delivery-checklist.md) for both partial and final work. Archive only on completion of all Bolts. Respect local-only, commit, push and PR instructions. Leave merge and production actions to the owner unless expressly requested.

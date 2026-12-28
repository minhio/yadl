---
name: ship
description: >-
  Implement or resume an approved spec or named Bolt, verify its acceptance
  criteria, coordinate independent review, address findings and deliver locally.
---

# Ship a specification

Resuming between independent readers? Start with [the interrupted team](./references/recovery-protocol.md#resume-between-independent-readers). Keep the original approval and stop rules.

## 1. Check approval before running project code

Start with read-only inspection of project instructions, `spec.md` and its sibling `plan.json`. In the plan, compare the current revision and scope with the approval record and the user's actual request.

**If approval covers an older revision, stop with no edits and no project execution.** Reply in chat with the two revisions, explain what changed and request approval for the current revision or the approved source. End the turn here. Do not run tests, the project gate or implementation commands. Never change an approval record to make it match. An “Approved” status or a request to continue under the recorded approval cannot resolve a mismatch.

An explicit ship request identifying the current revision or Bolt authorizes only that scope. Confirm the source, unresolved decisions, requirements and intended base. Stop on ambiguity, missing approval or [TBD] decisions. Review the executable, arguments and permissions for every selected test.

### Check the delivery path

After approval, run the [read-only verifier check](./scripts/check_verifier.py) once from the project root with `python3 -I -B "<installed ship>/scripts/check_verifier.py" <host>`. Use the active host (`antigravity`, `claude-code`, `codex`, `cursor`, `github-copilot` or `opencode`). Skip Pi, disabled reviewers and unavailable checks. Relay any reminder once in chat, otherwise stay silent. Continue without editing the profile. Independent review still requires the current rubric.

Before project edits, tests or verifier launch, check the entire path for a new cycle. Keep existing cycles on their original tools and records. Stop at the first missing capability, identify a compatible environment and preserve the checkout.

1. Confirm Python 3.12+, Git and the project root. Resolve checkout ownership, the intended base and all working layers. Run `python3 <ship>/scripts/review_snapshot.py --against <full-base-SHA>` from the root (omit the selector on an unborn branch). Check the returned base and complete inventory. An indexed submodule blocks even a clean checkout because the final `backlog.py` comparison repeats working capture even with no deferrals. Suggest an external installation or plain vendoring where applicable. Never remove dependencies to pass.
2. Check durable owner-only POSIX storage and run `python3 <ship>/scripts/handoff.py <spec-id> --prepare` per [private handoffs](./references/recovery-protocol.md#private-handoffs). No temporary fallback. Save each attempt and checkpoint there.
3. Confirm effective independent read-only search and access to unchanged files for the verifier and required readers using the [review brief](./references/review-brief.md). Check the [evidence mode](./references/run-plan.md#inspect-before-implementation). Runner tests with `run.json` or QA-only evidence must reach `check_decision.py` and final backlog comparison. Host-native test records and external inventories permit limited inspection only. Never downgrade a failed check to manual clearance.

Record the confirmed approval if needed. Before implementation, project tests or dispatch, use the [runner](./scripts/verify_plan.py) to [preview the approved plan](./references/run-plan.md#inspect-before-implementation). Compare both reported review levels with the approved narrative and [record the effective policy](./references/feedback.md#choose-the-team) against the actual owner request and risk. Stop on unexplained differences or unclear intent.

Check applicable decisions, architecture, gotchas and pending work. Preserve unrelated changes and the approved spec across branches. Resolve checkout ownership before moving files. Record the base commit or unborn branch. Run the project gate or equivalent CI checks. Stop before code or helper edits if unavailable or failing, except for a demonstrated failure caused by the approved bug.

## 2. Implement

Consult [project knowledge](./references/knowledge.md) before implementation and test design. Check applicable guidance against live evidence. Use the [index helper](./scripts/knowledge_index.py) for local lookup and validation. During authorized work include any validated in-scope topic and index updates before verification.

Follow the [intent playbook](./references/execution-playbooks.md). Use the project branch convention. For a multi-Bolt plan implement one approved slice at a time. Default to `<intent>/<NNN-slug>-bolt-<K>` starting with `-bolt-1`. Check the previous receipt and target the integrated base or verified local predecessor. Preserve the original base for cumulative review. Use the [worktree protocol](./references/worktree-protocol.md) only for authorized, safely isolated parallel work.

Track progress by AC. Seek renewed approval before material changes to scope, data, permissions or public contracts. Never silently lower a criterion. On interruption or resumption use the [handoff and recovery protocol](./references/recovery-protocol.md).

## 3. Verify

Update affected project guidance, configuration examples, rollout steps and required ADRs. Mark only tested Bolts complete. Prepare a complete snapshot including new files. Commit scoped changes only when authorized. For local delivery preserve the working diff and new contents. Identify unrelated work separately.

Run the full gate, applicable [browser checks](./references/browser-qa.md) and every selected acceptance check on that snapshot. When shipping the final Bolt that completes a multi-Bolt plan, omit `--bolt` so verification and independent review cover all Bolts cumulatively before archiving. Supply each distinct approved argument array as JSON to `--run`. Perform `qa` steps separately. Collect [independent evidence](./references/run-plan.md#record-independent-evidence) and validate with `--evidence`. Missing, failed, skipped or conflicting checks stop delivery. After repairs repeat affected checks and the gate and refresh evidence.

## 4. Verify independently

Follow the [review brief](./references/review-brief.md) to select a fresh independent reviewer automatically. Prefer a usable dedicated verifier, then a restricted reader with the same rubric. If neither can inspect the checkout read-only, report BLOCKED and stop before delivery. Never self-certify or install agents during shipping.

Require a Verifier Receipt as a single JSON object. Save the entire reply verbatim as `receipt.json` outside the checkout. Confirm the snapshot independently, inspect caller citations and search evidence, then validate with both `--evidence` and `--receipt`. Both axes and every required AC must pass.

On FAIL repair and repeat steps 3–4 including affected live QA. Stop after three unsuccessful rounds. Resume only with a separate, explicit [verifier allowance](./references/feedback.md#verifier-recovery). On BLOCKED or INCONCLUSIVE follow the recovery protocol.

When verifier attempts run out, compare the sequence of failures with the intended benefit. If the remaining work has narrowed to a demonstrated fix, recommend a bounded extension. If repairs keep revealing new obligations before the benefit is proven, recommend reassessing scope before requesting attempts, even if the latest defect has a plausible fix. In that case, ask only for a scope decision and wait for it before offering or requesting more attempts. Failed criteria still block delivery. Scope changes require owner approval.

## 5. Review the changeset

After verifier PASS, recheck actual risk against the [kickoff policy](./references/feedback.md#choose-the-team) and launch fresh read-only readers on that snapshot. Start with comprehensive coverage. Use Standard for bounded changes, Elevated for a contained integration, [Thorough review](./review.md) with three independent fresh readers for high risk, and Deep for critical work. Honor higher requested coverage. Keep readers separate from the verifier. Supply the approved intent and local base. Use the [assignment template](./references/reader.md#initial-thorough-assignment) for the first full Thorough team. Withhold the verdict, prior feedback and lessons during discovery. Check access, search, coverage and original citations.

Withhold incidental verifier observations until independent discovery is recorded. Include them in supplied feedback and follow the [feedback protocol](./references/feedback.md) for decisions and human escalation. Reverify repairs before any fresh review. Use focused review only for a proven bounded cumulative repair. Count each complete team once. Stop when verified and clear, including with safe deferrals. Keep the [backlog](./references/recovery-protocol.md#deferred-work) available for later selection.

For incoming findings or a later authorized repair, start with [recovery](./references/recovery-protocol.md). A request for review alone only invokes the read-only review protocol. No implementation, learning writes or automatic budget extension.

## 6. Deliver

Reconcile every Bolt. Final delivery with outstanding deferrals requires a sanitized, Git-visible `review-backlog.md` beside the archived spec. Save the private locator, final inventory and exact metadata diff separately.

Follow the [delivery checklist](./references/delivery-checklist.md) for every slice. Keep partial epics active. Archive only after cumulative verification and review of all Bolts. Hand off a local diff. Commit only when explicitly requested. Publication is outside this workflow. Leave merge and production actions to the owner unless expressly requested.

After delivery, optionally [summarize the validated bundle](./references/delivery-checklist.md#optional-private-retrospective). For later reports use the [attribution and lesson guidance](./references/lessons.md). Neither step grants edits, adds a gate or starts another round.

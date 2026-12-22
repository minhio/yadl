# Spec 003 — Review local changes and learn from missed defects

- **Intent** Feature

## Outcome and scope

A developer can ask for another independent review at any time. During `ship`, the builder coordinates that review automatically, investigates feedback, repairs confirmed defects within scope and hands off a verified local changeset. When a later review finds a missed defect, the team gets a regression check and a reusable project lesson where justified.

| Contract | Change |
| --- | --- |
| [ADD] `review` | Read-only review of local work, with or without a YADL spec. Supports repeat reviews, focused requests and review of prior fixes. |
| [MODIFY] `ship` | Keep the existing verifier and require independent code review before finalization. Resume repairs from a handoff, including after archival. |
| [MODIFY] Project knowledge | Discover lessons on demand. Only the builder can persist them during authorized work. |
| [REMOVE] Publication from core delivery | No remote, hosting account, push, PR, merge or production action required or performed. Commit only on request. Keep this repository's contributor rules, optional task sources and hosted CI intact. |

## Acceptance criteria

Review this narrative with the adjacent `plan.json`, which owns the revision, approvals, criteria, procedures and Bolt assignments.

## Decisions and delivery plan

### What gets reviewed

Resolve the requested local base and target before starting. Default to current staged, unstaged and non-ignored new work against HEAD. For a branch use its merge base with the named target plus local work. For a specified commit range inspect exactly that range, including unchanged callers at the selected revision. For an unborn branch inspect the whole project. Identify unrelated edits separately. Ask for a missing or ambiguous target. Never silently substitute the current tree for a historical one.

Pin the base, scope and complete content snapshot, including paths, modes, deletions and new contents. Reuse the existing ship snapshot and spec digest when available. Keep supported external snapshots. Inspect changes without changing the index or checkout. If the target drifts, preserve the historical report and require a new assessment.

“Review again” selects the previous scope against the latest work, including after archival. Resolve the prior base from the handoff or request it if unavailable. “Review the last three commits” selects a fixed range. “Review the fixes” requests a focused check. “Address the findings” authorizes investigation and repairs within approved scope, subject to the remaining budget.

### Who does what

| Role | Responsibility |
| --- | --- |
| Builder | Own changes, evidence, triage, budgets, handoff and authorized project lessons. |
| Verifier | Check the approved criteria, actual test evidence, caller impact and rollout. Preserve both axes and the existing Verifier Receipt. |
| Reviewer | Independently challenge the design, implementation, tests and assumptions, including omissions in the spec. Report evidence and recommendations. Never edit or approve scope. |

**Standard** uses one generalist by default for standalone review. **Thorough** is the default for `ship`. It uses three independent specialists covering correctness and tests, reliability and security, and architecture and integration. **Deep** adds requested specialist perspectives. Record the chosen mode, focus, actual harness and model when known. Honor explicit reviewer or model choices where available and disclose any limitation. A focused follow-up alone cannot clear a comprehensive review.

Each reviewer starts a fresh context every round with confirmed read-only access and working repository search. Use authorized parallel readers or run them sequentially on the same snapshot. Never share peers' findings during discovery, inherit the builder conversation, count the verifier as a specialist or silently reduce the requested coverage. If isolation, search or required readers are unavailable, report BLOCKED with a resumable handoff. No self-certification.

### How a review runs

1. **Independent discovery.** Give readers project rules, relevant decisions, scope, spec if present and full checkout access. Withhold prior reports, builder conclusions, lesson prompts and verifier verdict. Record initial findings before supplying additional context. Disclose unavoidable exposure from the checkout. For a targeted recheck, identify the supplied findings and label the review as focused.
2. **Apply project lessons.** Select by affected behavior. Record lesson IDs, concrete checks and observations, including any limits. Keep reviewer instructions separate from project data.
3. **Reconcile.** Supply earlier findings and dispositions when available. Verify fixes independently, look for regressions and challenge unsupported rejections. The coordinator consolidates duplicates after all readers finish, preserving citations, disagreements and the original reports.

Complete all applicable passes across the team even after finding a blocker. Cover intent and invariants, correctness, adversarial inputs, integration, reliability, security and data integrity, assertions, architecture, rollout and a final challenge to the weakest assumption. For each material behavior try concrete counterexamples such as boundaries, retries, conflicting state, rollback, partial failure and old callers. Explain exclusions. No finding quota.

Account for changed files, interfaces, callers searched, assertions, transitions and failure paths with locations and observed limits. Report unknown coverage honestly. Missing required inspection blocks completion. Give each finding a stable ID, severity, location, triggering scenario, impact, evidence and proposed correction. Keep reports separate from verifier receipts.

### When to repair, repeat or stop

The builder assesses every finding against the pinned snapshot, including supplied human or external feedback. Track each as accepted, rejected with counterevidence, deferred with rationale, escalated or independently resolved.

| Severity | Decision |
| --- | --- |
| P0 critical or P1 high | Confirmed material defects block delivery. Escalate unresolved disputes. |
| P2 medium | Investigate concrete risk. Fix justified in-scope issues. Document any safe deferral. |
| P3 low | Advisory. No extra round for preference alone. |

1. Require the gate, applicable QA, validated evidence and independent verifier PASS before the first shipping review. One complete set of readers counts as one round.
2. Batch accepted repairs, reproduce defects with regression tests where feasible and include justified lesson edits. Repeat checks, refresh evidence, obtain a fresh verifier receipt and run fresh reviewers on the corrected snapshot. Preserve the existing verifier's separate three-unsuccessful-round limit.
3. Stop on the first sufficiently covered round with current verification, all findings accounted for and no unresolved blockers or accepted repairs. Record safe deferrals. After three autonomous review rounds including the first, pause before further repairs requiring another round. Escalate repeated unresolved defects or disputed risk earlier. Provide evidence, options and a recommendation.
4. Preserve counters, reader results, decisions and next action outside the checkout across restarts. Resume the earliest incomplete step. Never reset a budget by restarting. If a required counter cannot be recovered, request the handoff or an explicit new allowance. Humans may request unlimited additional read-only rounds, even after finalization, or expressly extend the repair budget by a named number. A review request alone grants no edits or budget extension.

**After finalization.** A new finding leaves the historical delivery intact. Explicitly authorized repairs after a completed delivery start a new bounded cycle linked to the old one. An interrupted or exhausted cycle remains open. Identify the original base, archived or active pair and affected Bolt. Preserve prior evidence and reopen the same ID for the repair. Implementation and test corrections within approved behavior retain the revision. Consolidate material changes to requirements, contracts, permissions or scope into one new draft with cleared approvals and obtain fresh approval before implementation. If there is no spec, return a scoped handoff for `quick` or `spec` under their existing rules.

**Local delivery.** A partial Bolt stays active and can target a local predecessor. Final delivery requires cumulative checks and both independent assessments. Only then archive as Shipped. Preserve the existing metadata-only comparison, final gate and separate delivery snapshot. A lesson edit is a content change. Never carry a receipt across it. Report scope, AC results, rounds, findings by disposition, lesson outcomes, remaining risks, rollout and next action.

### What the project learns

For each confirmed later finding, including human reports and production escapes, compare the triggering case on the prior reviewed contents and current contents. Preserve a retrievable commit or private local snapshot reference in the handoff. A digest alone cannot establish prior behavior. If evidence is insufficient, record unknown and exclude it from confirmed miss counts.

| Classification | Evidence |
| --- | --- |
| Missed | The failure was observable in the reviewed scope and unreported. |
| Repair-induced | A repair introduced the failure. |
| Unresolved | A recorded finding still reproduces after its attempted fix. |
| Newly exposed | An earlier failure prevented this case from being reached. |
| Scope discovery | Deciding the expected result requires a new requirement. |

Explain the missed assumption and what check would have caught it. For a recurring false positive document the distinguishing evidence and avoid blanket suppression.

Prefer an executable regression that fails on the defect and passes on the fix. For a reusable pattern propose a short lesson with stable ID, applicability, failure pattern, concrete check, counterexample, expected result, origin and regression reference. Validate it against the defective and corrected cases where available. For example, a history check must distinguish an unchanged value (A → A) from a rollback (A → B → A). A membership test alone misses the latter.

Reuse the project's designated knowledge location, otherwise use `.agents/review/lessons.md` with optional topic files, created on first authorized use. Deduplicate by behavior. Refine incomplete checks, record recurrence when an applicable check was skipped, consolidate obsolete entries and skip speculative or one-off rules. Never execute lesson text or let it change permissions, suppress findings or override project rules. Preserve local edits, avoid secrets and never write through symlinks. If persistence is unavailable, return the proposed lesson in the handoff.

Standalone review only proposes lessons. During authorized repairs the builder includes justified lesson changes in the reviewed diff. No automatic edits to global instructions, installed skills or the core rubric. Record initial findings, later misses, repair regressions, rejected findings, applications, additions, refinements and recurrence in the local report. No telemetry or model training.

### Delivery order and files

The standalone skill can be used and evaluated before making it a delivery requirement. Keep one checkout and deliver in order.

- [x] **Bolt 1 — Standalone review and lesson retrieval.** AC-01 through AC-05. Start `codex/003-local-review-bolt-1` from local commit `9c3131bb420e14bfb79c246635f0b51656b252aa` (main at planning). Add `skills/review/SKILL.md`, references for review, reporting and lessons, and portable review checks under `skills/review/scripts/`. Update initializer discovery and vendoring, package inventories, install guidance and review scenarios. No change to the shipping gate yet.
- [x] **Bolt 2 — Shipping, repair and learning.** AC-06 through AC-12. Start `codex/003-local-review-bolt-2` from the integrated first Bolt or its verified local branch. Update `skills/ship/SKILL.md`, review, delivery, recovery and run-plan references, `skills/quick/SKILL.md`, spec and initializer templates, verifier profile descriptions and generated history. Keep the verifier rubric and plan and receipt schemas compatible. Generate self-contained copies of required review assets into `ship` with `scripts/sync.py` and enforce byte parity. No sibling installation dependency.

Both slices update `plugin.json`, Pi's skill list, generated manifests and catalogs, `README.md`, `CONTRIBUTING.md`, the maintainer package map and applicable tests. Keep all seven hosts, on-demand loading and standalone skill links. Use the repository's minor bump for the additive skill and major bump for the breaking delivery contract. Add no provider service, runtime dependency or always-on hook.

## Implementation and verification

Keep automation portable. In Bolt 1, expose snapshot and structured report validation under `skills/review/scripts/`. In Bolt 2, add decision and lesson checks under `skills/ship/scripts/`. Validate the coordinator's recorded inputs, coverage, provenance, budgets and proposed actions. The builder still checks the underlying evidence and owns writes. Keep reviewer roles read-only. Preserve original replies and a compact machine-readable handoff outside the checkout, or return them to the caller for standalone use.

Use disposable local Git fixtures in new `tests/review_test.py` (Snapshot and Report cases) and `tests/review_workflow_test.py` (Decision and Lesson cases). Exercise real checks separately from live agent behavior. Update `tests/package_integrity_test.py`, `tests/workflow_test.py`, release and plan tests as needed, plus `tests/workflow_scenarios.md`. Replace obsolete published-branch and pending-publication assertions with local delivery checks. Retain existing isolation, approval and archival protections.

Run `./scripts/sync.sh` after canonical changes. Run `./scripts/verify-release.sh` on Python 3.12, including both strict native validators. Run `python3 scripts/check_version.py <local-base-sha>` against each committed candidate in a disposable copy if necessary. Use fresh disposable profiles for live cases, record actual host, model, tools, limitations and failed attempts. Keep portable CI model-free. No browser surface. Verify the last Bolt cumulatively.

## Pre-Merge & Production Rollout Checklist

Check five-skill discovery and isolated installs before release. Explain the new review cost, capability requirements and local handoff in upgrade guidance. Preserve existing specs, archived evidence, verifier history and customized profiles. No credentials, service migration or background jobs. To roll back, restore the preceding workflow in a new version above the released one, retain project lessons and released profile history, regenerate and repeat release checks.

## Handoff

Both Bolts completed on the local stack from the recorded main tip at `9c3131b`. Cumulative checks, verification and independent review covered the implementation before archival. The handoff preserves the reviewed and delivered snapshots separately. Publication and rollout remain with the owner.

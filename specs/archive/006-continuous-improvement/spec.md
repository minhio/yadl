# Spec 006 — Evidence-based learning and delivery outcomes

- **Intent** Feature

## Outcome and scope

Help maintainers decide which reviews, repairs and lessons improved a delivery. Use the established severity and recovery behavior from Spec 007, the maintenance patch scheduled first. Give future agents a useful check when the evidence supports one. Keep ordinary delivery independent of this optional retrospective.

| Contract | Change |
| --- | --- |
| [MODIFY] Attribution | Check the earlier behavior and cause before labelling a miss, failed repair, regression or rating correction. |
| [MODIFY] Project knowledge | Prefer regression coverage and improving existing guidance. Preserve the option to write nothing. |
| [ADD] Private outcome summary | Count the supplied cycles of an already validated delivery. Report the recorded outcomes and show the limits of the evidence. |
| [REMOVE] Historical policy reconstruction | Remove the in-progress summary's second review of permissions, team eligibility and earlier decisions. Keep the delivery and recovery validators intact. |
| [MODIFY] Follow-up guidance | Demonstrate what an independent reader learned and where the evidence runs out. |

No additional review or approval gate, automatic policy changes, agent scoring, telemetry, background work, global memory, transcript mining, historical backfill or restoration of deleted lessons. No new authority, event ledger, recovery format or knowledge store.

Review minimum: elevated

Review follow-up: standard

Use a generalist and a reliability specialist for interpretation of saved histories. Keep the helper read-only. Changes to shared authorization, persistent records or recovery semantics require separate scope assessment and Thorough coverage.

## Acceptance criteria

See the adjacent [verification plan](plan.json). Review both files together.

## Decisions and delivery plan

### 1. Establish what happened

Spec 003 already covers later reports and recurrence. `skills/ship/scripts/check_lesson.py` maps the supplied prior label to a classification. Its output alone cannot prove what a prior reviewer could see. Keep the helper's existing proposal and safety checks. Make the evidence decision explicit in the retrospective guide.

For a confirmed report, compare the same trigger on recoverable earlier and later contents. Check approved scope, reachability, prior reports, intervening changes and a safe control. Cite the observations privately. Use unknown when an essential link is missing. A checksum, round number or earlier green test alone cannot establish causation.

| Observation | Conclusion |
| --- | --- |
| Earlier failure was reachable, in reviewed scope and unreported | Missed defect |
| Earlier report exists and the original trigger never passed after the fix | Failed repair, or known issue if no repair was attempted |
| Earlier control passed and isolating the repair reproduces the failure | Repair regression |
| A different change introduced the defect | New defect |
| The trigger was previously unreachable | Newly exposed behavior |
| A new requirement is needed | Scope discovery, return to planning |
| Evidence disproves the claim | False positive |
| Failure is real but the established consequence changes | Severity correction, retain both ratings |

Separate cause from rating. A dismissal alone proves neither a false positive nor a rating correction. One consequential miss can justify a narrow regression. Two independent, comparable corrections justify investigating a calibration example only. Duplicate readers, amendments and replay of one occurrence count once. Test both a recoverable rejection and an unsafe clearance before recommending guidance. Keep severe risks visible.

### 2. Make useful knowledge easy to find

Reuse Spec 005's designated locations, topic IDs, index and manual fallback. Search by behavior across renames and legacy lessons. Prefer a regression test alone for a local defect. Correct existing documentation or refine a matching topic before proposing a new one. Add guidance only for a transferable check or repeated project fact supported by current sources. Include the distinguishing counterexample, limits and evidence. Claim a skipped check only with direct evidence.

Start with about three relevant topics and expand for affected components and required checks. Among equally relevant sources prefer verified active guidance. Surface conflicts and verify them against current behavior and binding decisions. Propose marking stale guidance or retiring obsolete entries with a reason and replacement when known. Preserve identity and explicit lookup. Keep the existing search algorithm.

Standalone review only proposes changes. The authorized builder applies safe, in-scope edits before verification, including the matching index and tests. If a moved pointer prevents validation, an edit conflicts, or authority is absent, preserve the files and return a private proposal or skip. Never start a round solely to store a lesson.

### 3. Summarize one delivery without replaying authority

The archived `specs/archive/005-project-knowledge/review-backlog.md` shows all eight deferrals at round three. The earlier delivery reports recorded four in Bolt 1. `backlog.py` updates the deferral round when an item is deferred again. A later rejection of a repeat can leave an original deferral open. A successful confirmation can remain valid after a disproved recurrence.

Provide an optional `python3 <ship>/scripts/review_summary.py <bundle.json>` that prints compact deterministic JSON to stdout. The maintainer supplies one private bundle after delivery has validated the original evidence under `skills/ship/references/delivery-checklist.md`. Read only that input. Never authorize work, modify records, search for attempts or reread the checkout. The report cannot clear a delivery, invalidate a receipt or change recovery.

#### Where validation belongs

Delivery and recovery validate decisions against the original scope, receipts, grants, team reports and inventories. A later close request can carry a decision and a confirmation without the linked cycle's history. Reconstructing the missing review from those fragments duplicates policy and can give a misleading assurance. The checks below define the summary's validation boundary.

| Input | What the summary checks | What it reports |
| --- | --- | --- |
| Bundle | Parse unambiguous JSON. Require a spec ID, a nonempty ordered list of distinct cycle IDs, matching records and a request list. Each record has a history array and a delivered decision with its current event exactly once. | Count only the cycles in `order`. A missing history field is an error. An empty history is valid for a first team. |
| Counted events | Reject unknown event kinds. Check the types and consistency of the fields used for counting. These are session IDs, review mode and focus, reader reports, finding IDs and levels, feedback and applicable dispositions. A reader list that disagrees with its supplied report fails. | Preserve reported ratings, assessments and outcomes separately. Count a superseded team's observations and effort without applying its discarded decisions. |
| Focused repair report | For a supplied report with repair focus, require the repair evidence and use the shared `review_policy.check_repair_evidence` check. | Count the recorded focus. Comparing the repair to the original checkout and every intervening change belongs to delivery. |
| Delivery and follow-ups | Use `backlog.reconcile` on the supplied records and `backlog.follow` on the ordered requests. Propagate their errors, including conflicting source backlogs and closures without a matching selection or confirmation. | Apply the recorded status. A linked closure can change a selected finding to repaired. Count effort only from `records`. When the linked cycle is later included there, omit the consumed requests as required by the delivery checklist. |
| Optional evidence | Allow absent receipts, owner conversations, topic observations and later review reports. | Label coverage `supplied cycles only`. Use null for unavailable facts. Never infer a verdict from a grant, reservation or budget count. |

On failure of a required check above, exit nonzero with a diagnostic on stderr and empty stdout. Reject a bare legacy decision or a counted team without the inspection needed to count it. Never publish partial totals. A wholly omitted cycle cannot be detected from the bundle alone.

The summary trusts upstream checks of authorization, retry eligibility, severity decisions, reader independence, required team depth and the validity of historical confirmations. Use the recorded assessment even when the original report had a different rating. Do not invoke `check_decision.decide` to recreate authorization or infer which teams, grants, ratings or snapshots must have existed between recorded observations. Authenticating altered private history belongs to recovery. A policy-only inconsistency outside the checks above is advisory for the summary. An actual failure of a shipping safeguard still blocks delivery under the existing rules.

**Boundary example.** A first team confirms F and a later focused team resolves G. A close request for F contains the earlier proof but no first-team report. In a copy, change only the initial minimum from Standard to Thorough and leave the follow-up floor at Standard. The linked summary must give the same recorded result. With complete history and a Thorough minimum, shipping must reject the single-reader first team and accept a valid three-reader control. Removing F's required proof from the close request must still make the summary fail.

#### Counting rules

| Measure | Counting rule |
| --- | --- |
| Findings | One per spec and consolidated ID across Bolts. Preserve reported levels and last substantiated pre-fix severity separately from effective disposition. Show repaired, deferred, rejected, dismissed and unresolved outcomes when supported. |
| Discovery and repairs | Record first actual observation by cycle and round separately from deferral. Distinguish newly observed material defects, repeat observations, repair attempts and confirmations. A retry or later observation alone proves no miss or regression. |
| Effort | Consume each source history and its current event once. Count actual completed teams by depth and focus, including superseded work, distinct reader sessions and evidenced verifier attempts. Preserve unsuccessful and unused attempts. Do not infer a verdict from a budget event. |

Walk the supplied cycle order. Count the final amendment of a team once. Treat the reconciled backlog and recorded confirmations as authoritative for effective status. Document that “repaired” describes a recorded outcome. To verify the underlying decision, recover the full records using `skills/ship/references/recovery-protocol.md`.

The builder may append a short private note using actual receipts, saved pauses, owner decisions and linked manual reports. Separate FAIL, BLOCKED and INCONCLUSIVE where known. Count distinct requests for human decisions by reason separately from grants. Report observed topic effects, confirmed later escapes, elapsed time or tokens only with direct evidence. Mark unavailable data explicitly. Keep raw evidence, paths and personal information out of shared output. Link follow-ups separately without rewriting the original.

### 4. Evaluate whether the change helped

Capture independent discovery before applying a topic, then record which check changed the conclusion or confirmed it. Distinguish an observed benefit from a lookup alone. Compare similar scopes and risk tiers using material discoveries by round, failed repairs, evidenced escapes, interruption causes and effort. Treat low finding counts as inconclusive on their own.

Use High as the normal reasoning recommendation where supported. Reserve Extra High for consequential ambiguity, contested severe impact or recurring material failures. Use deterministic checks for bookkeeping. Honor explicit choices and review floors. No automatic model, budget or team changes. Evaluate these choices on future ordinary deliveries without delaying this release.

**Lesson for spec authors.** When a feature consumes validated data, name the producer, the guarantees the consumer inherits and the specific failures it must detect. Pair an input it must reject with a nearby case it must accept or label as limited. Use the linked confirmation example above when documenting this guidance in `skills/spec/references/verification-plan.md`.

## Implementation and verification

- **Base** — Continue on `codex/006-continuous-improvement-bolt-1` from `839112b13a559e44a655ea8a7609306288aa91f3` with the integrated Spec 007 patch. Preserve the existing working delta and pinned predecessor tools. Exercise candidate behavior separately.
- **Files** — Update `skills/review/references/lessons.md`, ship feedback and delivery guidance, relevant skill entry points, the spec authoring guidance above, README and `tests/workflow_scenarios.md`. Simplify `skills/ship/scripts/review_summary.py`. Reuse `check_lesson.py`, `knowledge_index.py`, `backlog.py` and shared evidence checks in `review_policy.py`. Keep the existing receipt, decision, topic and handoff formats. No changes to the verifier rubric, severity thresholds or review budgets.
- **Tests** — Use `LessonTest` and `ReviewSummaryTest` in `tests/review_workflow_test.py`. Add the paired boundary example to `ReviewSummaryTest` using the summary CLI and the existing decision fixture. Keep accounting, error, input immutability and determinism regressions. Keep the six focused evidence cases covering drift, scope change, unbounded work, absent paths and invalid path or test citations. Move assertions about policy alone to the existing decision or recovery tests. Preserve their original safeguards and positive controls. Recreate 007's recovery fixture from synthetic inputs. Use controlled multi-Bolt histories and a single disposable project for the live checks. Verify isolated skill copies and parity in `tests/workflow_test.py`. No private records from earlier shipments are needed.
- **Gate** — Python 3.12+, `./scripts/sync.sh`, then `./scripts/verify-release.sh` before delivery and after archival. Require parity, all applicable tests, both strict native validators and clean diff checks. Check packaging for all seven hosts and record actual live coverage separately.
- **Rollout** — Target v0.4.0 for the compatible feature. Release synchronized assets together. Existing records remain usable without summaries. Roll back through a higher version restoring prior behavior, retain records read-only and rerun the gate.

- [x] **Bolt 1** — AC-01 through AC-06 on `codex/006-continuous-improvement-bolt-1` from verified 007. Deliver the optional summary and the guidance for interpreting its limits together.

## Handoff

Bolt 1 remains active. Preserve the prior attempts and approvals privately. Earlier evidence covers the earlier contract only. After renewed approval and a numbered verifier allowance, simplify the summary, repeat the checks for all six criteria on the new snapshot and obtain fresh independent verification before changeset review. No migration, backfill, configuration or additional gate is required.

# Spec 004 — Make review effort proportional to risk

- **Intent** Feature

## Outcome and scope

Catch consequential defects early. Finish as soon as the approved behavior is verified and remaining risks have defensible dispositions. A review with zero findings is valid. Keep the workflow local and independent of hosting services.

| Contract | Change |
| --- | --- |
| [MODIFY] Spec and ship | Define supported use, trust assumptions, failure behavior, compatibility and accepted limits where relevant. Choose review depth from risk. |
| [MODIFY] Review | Challenge claims before reporting. Separate consequence, confidence and the decision to spend time now. |
| [MODIFY] Repair | Require comprehensive initial coverage. Allow focused follow-ups when prior coverage demonstrably survives. |
| [ADD] Local backlog | Preserve deferred work and human choices without a separate issue tracker. |

Keep the independent verifier, full project gate and existing approval boundaries. No changes to historical deliveries, automatic publication, project knowledge storage or metrics. Specs 005 and 006 build on this work separately.

## Acceptance criteria

See the adjacent [verification plan](plan.json). Review both files together.

## Decisions and delivery plan

### Qualify before reporting

The reviewer traces a supported trigger to a concrete consequence and tries to disprove it by checking callers, safeguards, tests and recovery. Identify who is affected, exposure, what changed, evidence, and the smallest useful correction. Use a reproducer or a cited causal trace. Separate pre-existing issues from new or exposed risk. A pre-existing hazard that makes this delivery unsafe still matters.

Omit unsupported speculation, duplicate observations, future abstractions and linter preferences. Preserve supplied feedback even if dismissed. Check credible severe uncertainties explicitly and state what evidence would resolve them. Do not inflate them into confirmed defects or silently drop them. Record confidence as confirmed, likely or uncertain. The builder independently assesses the evidence and chooses repair, safe deferral, rejection with counterevidence or escalation. No score or finding quota.

| Severity after existing safeguards | Example | Default decision |
| --- | --- | --- |
| P0 critical | Irreversible loss of the only copy of user data | Stop unsafe work immediately |
| P1 high | Incorrect clearance, authorization bypass or broken core workflow | Block until repaired |
| P2 medium | Supported recovery loses a decision and needs substantial reconstruction | Repair if justified, otherwise document safe deferral |
| P3 low | Valid evidence rejected with a safe one-line workaround | Log for later |
| P4 nitpick | Optional naming preference | Omit by default, retain when supplied or requested |

For P2 compare realistic exposure, reach, recovery and remaining harm with the smallest fix, added complexity and regression risk. Favor a contained repair for repeatable material harm. Defer only with a concrete safe mitigation or bounded exposure, rationale and a trigger for reconsideration. An expensive fix alone never clears a risk. Never defer an unmet acceptance criterion or broken core guarantee. Pause for disputed material risk, unresolved credible severe harm, missing authority or expanded scope. Escalate downgrades that would clear a credible P0/P1 without disproof. Present evidence, options and a recommendation together.

Preserve original ratings, confidence, sources, final assessment and explanation. Group by cause and trigger with stable IDs independent of severity. Reuse prior decisions absent new evidence. A safe rejection of valid input and an unsafe acceptance of invalid input warrant different assessments. Record distinguishing evidence for later calibration.

### Select the first team

Record a minimum comprehensive depth and reason in the narrative when planning. Reassess the actual diff before launch. Use the highest applicable risk and honor explicit requests for more coverage. For older specs assess at kickoff. Escalate uncertain boundaries to Thorough or ask for missing domain expertise. File count alone never selects depth.

| Risk | Typical change | Comprehensive team |
| --- | --- | --- |
| Trivial or normal | Prose or bounded internal behavior | Standard, one generalist |
| Elevated | A contained integration or platform risk | Generalist and one relevant specialist |
| High | Shared contracts, permissions, data integrity or recovery across components | Thorough, correctness, reliability and architecture |
| Critical | Irreversible or safety-critical operations | Deep, Thorough plus the relevant domain specialist(s) |

Preserve standalone Standard by default, explicit modes and unlimited human read-only reviews. Each session must be fresh, independent, read-only and able to search. Every initial team covers the complete pinned diff, required passes, callers and failure paths. Preserve discovery before lesson lookup before reconciliation. Missing required coverage blocks. The verifier independently tests approved behavior and evidence. Reviewers also challenge omissions in the approved design.

### Converge after repairs

1. Batch authorized fixes. After any implementation change rerun the full gate, applicable QA, acceptance checks and fresh verifier on the current snapshot. Keep all budget, retry and authorization records.
2. Permit focused review only after a complete review in this cycle. Compare all repairs since the last comprehensive review against its retrievable contents, with the same base and approved scope. Account for every changed path, repaired ID, caller, related behavior, test and regression risk. Keep the full current inventory. Cite earlier coverage for unchanged areas. Size the team for the cumulative repair risk using the table above. Honor any explicit minimum for follow-ups. Require independent confirmation of each repair.
3. Missing prior coverage, unrelated drift, new shared contracts, architectural or trust changes, or an unbounded impact require renewed comprehensive review. Changed approved scope requires renewed approval. Report newly discovered serious defects even outside the focus. A manually requested focused review cannot clear a shipping cycle.
4. Stop immediately with current passing evidence, complete coverage, every repair confirmed, no unresolved blockers and all deferrals recorded. Advisory findings alone never start another round. Count each completed team once, including focused teams. Keep the three automatic rounds and separate three verifier failures, explicit numbered extensions and existing restart controls. Combine necessary human decisions in one request while preserving distinct grants.

### Keep follow-up small

Use one optional `review-backlog.md` beside the spec. Keep a row per deferred P2, P3 and explicitly retained P4 with stable ID, level, source round, location, impact, rationale or workaround, revisit condition and status. Keep raw evidence private. Carry pending rows in the private handoff until delivery. Permit only their exact sanitized rendering as additional delivery metadata. Preserve conflicts and links untouched, disclose a retrievable private fallback and restore owned metadata on failure. Standalone review returns suggestions without writes.

Listing is read-only. Record explicit dismissals and promotions by spec and ID. Promotion reopens assessment without granting edits. Reopen on new material evidence. Fix only explicitly selected items or groups under the usual repair rules. Close on independent confirmation. Preserve archived receipts and record later decisions in a linked follow-up handoff. Clarify ambiguous selections.

## Implementation and verification

- **Base** — Integrated Spec 003, `origin/main` at `390ad3267d794bd80ca51d9ca71ce31e336d4680`. Pin the actual integrated base at kickoff. Preserve unrelated drafts.
- **Files** — Update `skills/spec` and its template, `skills/review` reader and report guides and `scripts/check_review.py` within that skill. Update `skills/ship` instructions, feedback, recovery, delivery and `scripts/check_decision.py` within ship. Update README and workflow scenarios. Regenerate embedded copies. Keep the plan schema unchanged.
- **Compatibility** — Bind the review policy, depth, focus and supporting coverage to new cycle history. Preserve old P0–P3 reports and full-team decisions under their original rules. Require original records on ambiguous or mixed replay. No retroactive grants or reclassification. Keep existing safety tests and add explicit cases for the new policy.
- **Tests** — Extend `ReportTest` in `tests/review_test.py` and `DecisionTest` in `tests/review_workflow_test.py`, add `BacklogTest` there and cover skill parity in `tests/workflow_test.py`.
- **Gate** — Use Python 3.12+, regenerate with `./scripts/sync.sh` and run `./scripts/verify-release.sh` before delivery and after archival. Require generated parity, all applicable tests and both native validators. Check all seven harnesses for packaging parity and exercise isolated installs in disposable local repositories. Record actual live host coverage separately.
- **Rollout** — Release matching skills, helpers, documentation and synchronized manifests together. Stay on 0.x with the next minor for this feature. Preserve existing records. For rollback ship the prior behavior in a higher version, keep newer artifacts read-only and repeat the gate.
- **Version decision** — This draft proposes the same pre-1.0 minor version exception as Spec 003 for the changed shipping policy. Document the exception and compatibility impact in release guidance.

- [x] **Bolt 1** — AC-01 through AC-09 together on `codex/004-review-severity-bolt-1` from the base above. High risk, Thorough first review. Reader and builder must agree on which evidence permits clearance.

## Handoff

Local delivery on `codex/004-review-severity-bolt-1` against the integrated base above. AC-01 through AC-09 verified under the original Spec 003 safeguards. A linked follow-up addressed REL-4, REL-2 and ARCH-2. The private handoff retains snapshots, the verifier receipt, the specialist review and the rollout checklist. Specs 005 and 006 remain separate. No publication or migration.

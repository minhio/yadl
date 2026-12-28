# Spec 015 — Withhold misleading repair counts in private retrospectives

- **Intent** Bugfix for YADL v0.5.6 · stability finding B9

## Outcome and scope

A maintainer runs [review_summary.py](../../../skills/ship/scripts/review_summary.py) after delivery on an already validated private bundle. A damaged export can label both copies of an intake as an extension. On v0.5.5 this silently turns three observations and two repair attempts into two and one. All three coordinators who rejected that export still understated observations in their replacement figures.

**[MODIFY] Check the linked repair record before reporting totals.** Apply the existing [decision producer](../../../skills/ship/scripts/check_decision.py) convention to each supplied cycle in `records`. Each cycle must contain either all three items below or none of them.

- An initial history event with `kind` equal to `intake`.
- A matching `decision.intake`, itself of kind `intake`.
- The `decision.confirmations` field. Its presence counts even if the map is empty. Preserve the existing check against the recorded resolutions.

Preserve the existing event comparison, source-cycle and feedback checks. Continue to reject late or repeated intakes. An ordinary cycle can contain a grant without an intake. On conflict use the existing unavailable-summary error with no totals. Check these local relationships only. A consistently omitted history may leave no trace. The report cannot authenticate a bundle.

**[MODIFY] Clarify the [optional retrospective](../../../skills/ship/references/delivery-checklist.md#optional-private-retrospective).** Per finding, one linked intake adds one observation and one repair attempt. Its decision copy adds neither. Each team reporting the finding contributes one observation, even when several readers report it. An accepted retry adds one attempt and an independent resolution adds one confirmation. A grant alone adds none. If a copy conflicts or the summary is unavailable, rerun from the original validated bundle before quoting numbers. If the original is unavailable or its rerun fails, leave totals unreported. Preserve the original records and delivery decision.

B10 and all delivery, verification, feedback, backlog and authorization behavior stay unchanged. No new gate, schema, history reconstruction or change to valid output, including team repeats, closure-only requests and the [existing reporting deferrals](../006-continuous-improvement/review-backlog.md).

Review minimum: thorough

Review follow-up: standard

The integrity check spans history, decision and reporting contracts. Review the boundary from all three perspectives, keeping changes local to reporting.

## Acceptance criteria

See [plan.json](./plan.json) for the three checks. Recreate this 16-case matrix using disposable [ReviewSummaryTest](../../../tests/review_workflow_test.py) fixtures and the real CLI. No private handoff is needed. Counts below are observations / repair attempts / confirmations for F.

| Case | Valid input | Counts |
|---|---|---|
| V1 | One clean delivery, no F | 0 / 0 / 0 |
| V2 | One team reports F, safely deferred at P3 | 1 / 0 / 0 |
| V3 | V2 with a genuine one-round review extension, no intake | 1 / 0 / 0 |
| V4 | V2 plus a linked intake for F and independent P3 resolution without retry | 2 / 1 / 1 |
| V5 | V2 plus a linked intake, a team reporting F at P2 and accepting a separately authorized retry, then a fresh team confirming resolution | 3 / 2 / 1 |
| V6 | V5 with a genuine one-round extension after intake and before the retry grant | 3 / 2 / 1 |

For linked cycles keep selection, initial edit, retry and extension sources distinct where applicable. Include both complete cycles in order, with no follow-up requests. Mutate a fresh, independently serialized V5 per row below. Only change the named copies in the second cycle. H means `history[0]` and D means `decision.intake`. Replace only `kind` unless removing the event or field. Keep `decision.confirmations` intact throughout.

| Case | Mutation | v0.5.5 | Required |
|---|---|---|---|
| M1 | H → `extension` | Withheld | Withhold |
| M2 | D → `extension` | Withheld | Withhold |
| M3 | Both → `extension` | 2 / 1 / 1 | Withhold |
| M4 | Both → `retry-grant` | 2 / 1 / 1 | Withhold |
| M5 | Both → `verifier-extension` | 2 / 1 / 1 | Withhold |
| M6 | Both → `verifier-start` | 2 / 1 / 1 | Withhold |
| M7 | Both → `bogus` | Withheld | Withhold |
| M8 | Remove H | Withheld | Withhold |
| M9 | Remove D | Withheld | Withhold |
| M10 | Remove H and D | 2 / 1 / 1 | Withhold |

One supplemental AC-02 assertion isolates field presence. Add only `decision.confirmations = {}` to V1, which has no intake. Withhold the summary even though the map is empty. Record this separately from the 16 cases and their five silent undercounts.

## Implementation and verification

- **Bolt 1** covers AC-01 through AC-03 on `codex/015-reporting-integrity` from `main` at v0.5.5, `4c5b65a786d06ee4af7af5ce14d6ef30596c880e`. Limit edits to the summary, optional checklist section and tests linked above, plus the four version fields.
- Add discoverable `test_b9_ac01_` and `test_b9_ac02_` tests in `ReviewSummaryTest`. Use the existing linked retry fixture pattern. Check the actual script outside a Git checkout. Run new regressions against the original helper before changing it. Keep live shipping on the original tools.
- In the test fixture, capture each synthetic bundle, case ID, raw streams, exit and file comparisons before outcome assertions and temporary cleanup. Retain the serialized V5 privately for AC-03. A test-only trace captured outside the checkout is sufficient. No production logging or committed private data.
- At implementation set `plugin.json` to 0.5.6 and run `./scripts/sync.sh`. Keep catalogs versionless. Run `./scripts/verify-release.sh` for parity, the full suite, strict native validation and clean diffs. No migration. To roll back after release, revert the reporting change in a higher patch and retain all private records.

## Handoff

Review both files together. Bolt 1 needs explicit approval. Release authorization is separate.

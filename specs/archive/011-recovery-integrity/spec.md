# Spec 011 — Validate rejected findings when recovering a paused review

- **Intent** Bugfix for YADL v0.5.2 · stability finding A4

## Outcome and scope

When a checkout changes during a review pause, YADL carries the findings to a fresh review. On v0.5.1, recovery can accept a rejection that live review would block. In the A4 exercise, four invalid histories reached `deliver` and two invalid bundles produced backlog previews. All six kept the original finding open.

**[MODIFY]** In [backlog.py](../../../skills/ship/scripts/backlog.py), check each rejected finding in a superseded pause against the open deferrals **immediately before that event**. Use the [existing rejection rule](../../../skills/ship/references/feedback.md) for the same finding ID. Keep requiring a confirmed rejection and cited counterevidence. For an open deferral, `disproof: repeat` addresses only the later report. `disproof: original` requires `original_snapshot` equal to the snapshot that established the effective deferral. Block if the scope is missing or unknown, or if a claim about the original lacks the exact snapshot. An ID without an open deferral needs no disproof scope.

Check the discarded decision without applying it. Count the superseded team once. Preserve the entire backlog and its origins even for valid original disproof. Only a subsequent effective decision can change them. Keep ordinary review semantics, pre-triage handling, pending claims, permissions and both budgets unchanged.

**Boundary.** [check_decision.py](../../../skills/ship/scripts/check_decision.py) validates the team, decisions and continuation before calling `register` on the current cycle. Ordered `reconcile` checks each source backlog separately, then calls the same `fold` with deferrals carried across cycles. Only that second pass can detect a conflict with an earlier cycle. Preserve the [delivery checklist](../../../skills/ship/references/delivery-checklist.md) requirement for complete, validated records and human inspection of the evidence. No reconstruction of missing history, new schema, CLI, approval step, or separate retrospective policy. A lone delivery decision without history cannot establish this check.

Review minimum: thorough

Review follow-up: standard

Recovery decisions affect both delivery and reconciliation. Cover correctness, reliability and architecture across their shared validation.

## Acceptance criteria

[The plan](plan.json) specifies all 24 A4 cases. Each pair below uses the same rejection in a live decision and in a saved pause that has since been superseded. Unless specified, the replacement team rejects only the repeat.

| Rejection of deferred G | Live case and result | Replay case and result |
| --- | --- | --- |
| Repeat only | A4-01 pause, keep G | A4-08 deliver, keep G |
| Original with exact deferral snapshot | A4-02 pause, clear G | A4-09 deliver, keep G |
| No disproof scope | A4-03 block | A4-10 block |
| Unknown scope | A4-04 block | A4-11 block |
| Original without snapshot | A4-05 block | A4-12 block |
| Original naming the pause snapshot | A4-06 block | A4-13 block |
| Repeat without counterevidence | A4-07 block | A4-14 block |

## Implementation and verification

- **Bolt 1** covers AC-01 through AC-03 on `codex/011-recovery-integrity`. Compare with `main` at `fad28a19e1f27bea94a8a1c60f87fc5568bb2a88` (v0.5.1).
- Limit production logic to the shared rejection check in `skills/ship/scripts/backlog.py`. In [review_workflow_test.py](../../../tests/review_workflow_test.py) use the existing project fixtures and real CLIs. Use one discoverable method per A4 ID, e.g. `test_a4_ac02_10_missing_scope`. Keep paired observations in the same method. Keep fixtures synthetic and self-contained. Run the same new tests first against v0.5.1 and then against the candidate. Expect only A4-10 through A4-13 and A4-23 through A4-24 to fail on the baseline. Require all 24 named results on both trees with no skips.
- Use the existing `ReviewSummaryTest` fixture with distinct original, paused and replacement snapshots. After the first repair decision retain an unused verifier event for a lost checkout and carry the interrupted P1 report of F into round 2. Start from a valid saved pause before varying its fields for invalid replay cases. Do not use a blocked response as a saved decision.
- Record the raw child exit, stdout and relevant stderr for all variants in a method before asserting outcomes. A block requires exit 1, empty stdout and a `BLOCKED` diagnostic identifying the intended cause. A valid pause returns exit 1 **with** decision JSON. Delivery and preview return exit 0. Match retained rows to their original contents and round. Never overwrite historical evidence.
- During implementation bump `plugin.json` to 0.5.2 and run `./scripts/sync.sh` for the versioned mirrors. Keep marketplace entries versionless. Run `./scripts/verify-release.sh` with Python 3.12+, generated parity, all applicable tests and strict Antigravity and Claude validation. Follow the [release checklist](../../../CONTRIBUTING.md) before publication.
- Valid histories need no migration. For an ambiguous older pause, stop and recover the original proof. Never infer scope from the replacement decision. If rollback is necessary, revert at a higher patch version and require manual comparison against the deferral in force at each pause until the fix returns.

## Handoff

Implementation requires explicit approval of the paired plan. Release is separate.

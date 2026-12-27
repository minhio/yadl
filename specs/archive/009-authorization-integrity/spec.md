# Spec 009 — Keep selection separate from repair authority

- **Intent** Bugfix for YADL v0.4.2

## Outcome and scope

An owner can select F and G together and authorize repair in the same reply. The selection identifies the work. A separate decision in that reply grants permission to edit. A later retry needs its own grant.

v0.4.1 tracks selected IDs but leaves their references available for grants. It also accepts a linked closure whose edit authority repeats a selection. The 24-case authorization matrix reproduced nine unexpected acceptances.

- **[MODIFY] Linked decisions.** Reserve the distinct values of the intake’s `selections` map for that repair cycle. None may equal the intake’s `source`, a `retry-grant.source`, either extension’s `source`, or a superseded pause’s continuation `authorization`. Compare exact validated references across all selected IDs, including during history replay. A group may share one selection value. Keep existing grant bindings, including a verifier start citing its funding extension.
- **[MODIFY] Linked closure.** In `backlog.follow`, apply the same check to new and saved close requests. Require the supplied confirmation’s `intake.source` and every value in its `selections` map to pass the existing `text()` check. The source must differ from **all** those values. Keep the original selection match for the item being closed and its independent confirmation checks. The decision checker owns grant history. Closure need only check the evidence supplied.

Block collisions and incomplete closure evidence, including older partial inputs lacking an edit source. Preserve the originals. Obtain the full linked decision or fresh authority as appropriate. Never invent references or rewrite previous records. The coordinator still checks the actual owner message. See [deferred work](../../../skills/ship/references/recovery-protocol.md#deferred-work) and [grant handling](../../../skills/ship/references/feedback.md#prioritize-repairs).

No new prompts for valid cases, record formats, commands, budgets, cross-cycle registry or message authentication. Summary replay inherits the shared closure check without separate changes. Exclude other stability findings and the Spec 008 helper.

Review minimum: thorough

Review follow-up: standard

Authorization spans the decision checker and backlog replay. Comprehensive review needs correctness, reliability and architecture coverage.

## Acceptance criteria

[The plan](plan.json) owns all three criteria. M01–M24 follow the data rows of the v0.4.1 authorization matrix in order. The plan describes all inputs and outcomes so tests need no external files.

## Implementation and verification

- **Bolt 1** covers AC-01 through AC-03 on `codex/009-authorization-integrity`. Compare with `main` at `ea0720118252d79ed62684cd148595b6e55f8a4f` (v0.4.1).
- Limit behavioral changes to `skills/ship/scripts/check_decision.py` and `skills/ship/scripts/backlog.py`. Reuse existing grant tracking. In `tests/review_workflow_test.py`, supply distinct edit sources in the incomplete bundle and single-decision success fixtures. Keep their negative checks. Add `SelectionAuthorityTest` using disposable projects and the real CLIs.
- Use one method per row, e.g. `test_ac01_m02_intake_collision`. Keep paired mutations and replay checks within their method. Run the tests alone against v0.4.1, then against the fix. Require 24 distinct named results without skips. Each primary regression must fail on the documented baseline behavior even if another assertion would fail too.
- Check exits and parsed output. A block requires exit 1, empty stdout and `BLOCKED` on stderr. For the nine collisions check the relevant authorization conflict. Existing rejection controls keep their current diagnostics. Pause and repair also exit 1 but return JSON. Delivery and successful follow-up exit 0.
- At implementation bump `plugin.json` to 0.4.2 and run `./scripts/sync.sh` for Claude, Cursor and package mirrors. Keep marketplace entries versionless. Run `./scripts/verify-release.sh` with Python 3.12+, generated parity, all applicable tests and both strict validators. Follow the [release checklist](../../../CONTRIBUTING.md#release-checklist) before release.
- No migration. Retain existing handoffs with their original tools. If rollback is needed, revert at a higher patch version and manually check every selection against grants until the fix is restored.

## Handoff

The only Bolt covers the authorization correction, its regression tests and required release metadata. Implementation requires explicit approval of the paired plan.

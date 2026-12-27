# Spec 010 — Keep test evidence tied to one checkout

- **Intent** Bugfix for YADL v0.5.1 · stability finding A2

## Outcome and scope

A coordinator running an approved batch must be able to rely on its original Git snapshot. In v0.5.0, command A changed a feature from off to on. B required on, then restored off. B failed alone. Together they passed, and structural evidence validation accepted the record. The [runner](../../../skills/ship/scripts/verify_plan.py) checks the checkout only before and after the batch. The 19-case investigation found six false passes and two further launches on changed inputs.

**[MODIFY] Planned test execution.** Keep approval, complete command-set validation, first-requested order and exact argument-array deduplication. Capture the initial snapshot once. Move the existing final comparison into the loop in `execute()`. After each distinct command, including the last, recheck against that original snapshot with the same selector. Use `finally` so nonzero exits, timeouts and exceptions cannot bypass the check. Retain child diagnostics and cleanup. For a completed `--run` batch of N distinct commands, verify by code inspection that there are N + 1 top-level resolutions, including the initial capture. Submodule recursion is internal. Keep the separate `--evidence` recheck.

If the snapshot differs or cannot be verified, block before launching another command or emitting run JSON. Leave the changed checkout intact for inspection. Ordinary test failures on unchanged inputs still allow the remaining commands to run. Retain the [existing modes and evidence format](../../../skills/ship/references/run-plan.md#run-on-the-review-snapshot). The runner owns this check. A later evidence or receipt check cannot reconstruct intermediate states.

**Limits.** The matrix records three observations outside the guarantee. L01 passes state through an ignored file. L02 writes and restores within one command. L03 supplies an `external-*` label with no local fingerprint. These are scope boundaries, with no required pass or block result. Keep external inventory responsibilities unchanged. No isolation of services, environment, background writers or races between checks. No new command, schema, coordinator step, recovery feature or retrospective validation of earlier runs.

Review minimum: thorough

Review follow-up: standard

A false pass can reach independent verification and delivery. Cover correctness, reliability and architecture across the runner and its evidence consumers.

## Acceptance criteria

[The plan](plan.json) owns all three criteria. M01–M16 are executable cases. L01–L03 above document the remaining rows. No external matrix file is needed.

## Implementation and verification

- **Bolt 1** covers AC-01 through AC-03 on `codex/010-test-evidence-integrity`. Compare with `main` at `856a690b55c54eae3545606c649054655527c095` (v0.5.0).
- Limit behavior changes to `skills/ship/scripts/verify_plan.py`. Add regression coverage in `tests/verify_plan_test.py` using the existing `VerifyPlanTest` standalone CLI fixture. Use one named method per M row, e.g. `test_ac01_m01_tracked`, with paired checks inside it. Run the same tests first against v0.5.0, then against the candidate. Require 16 distinct named results, no skips or empty runs.
- Use a fresh Git project for each variant with synthetic approval, a tracked feature initially off and real child processes. Submit one invocation per batch with repeated `--run` flags. Each letter denotes a distinct argument array. Unless specified, pass `snapshot=None` to the fixture so it omits the selector. Its default is an external label.
- Log actual starts and relevant state outside the checkout. Capture results before asserting the corrected behavior so baseline failures remain inspectable. A block requires runner exit 1, empty stdout and `BLOCKED` on stderr with the relevant cause. For any run JSON, save stdout unchanged as `run.json` outside the project. Check runner exit, original snapshot and per-criterion child exits before completing fixture evidence and validating it separately with `--evidence`.
- During implementation bump `plugin.json` to 0.5.1 and run `./scripts/sync.sh` for the Claude, Cursor and package mirrors. Keep marketplace entries versionless. Run `./scripts/verify-release.sh` with Python 3.12+, generated parity, all applicable tests and both strict validators. Follow the [release checklist](../../../CONTRIBUTING.md#release-checklist) before publication.
- No migration or flags. Rerun suspect batches from a verified checkout. If rollback is necessary, revert at a higher patch version and check the original snapshot between commands manually until the correction returns.

## Handoff

Implementation requires explicit approval of the paired plan. Release is separate.

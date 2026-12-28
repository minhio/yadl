# Spec 014 — Decide whether to revisit scope before requesting more verification

- **Intent** Bugfix for YADL v0.5.5 · stability finding B8

## Outcome and scope

At the verifier limit, a proven correction can justify another attempt. At the first verifier pause in Spec 008 revision 3, Bolt 1, each repair had exposed more work on historical reports. The benefit to review recovery was still unproven. A plausible fix for the latest defect did little to settle whether to continue.

**[MODIFY] The recommendation at the existing pause.** In [step 4 of ship](../../../skills/ship/SKILL.md#4-verify-independently), insert the following paragraph verbatim after the paragraph beginning “On FAIL repair” and before step 5. Keep a blank line on either side. Omit the quotation marker.

> When verifier attempts run out, compare the sequence of failures with the intended benefit. If the remaining work has narrowed to a demonstrated fix, recommend a bounded extension. If repairs keep revealing new obligations before the benefit is proven, recommend reassessing scope before requesting attempts, even if the latest defect has a plausible fix. In that case, ask only for a scope decision and wait for it before offering or requesting more attempts. Failed criteria still block delivery. Scope changes require owner approval.

Apply this recommendation at the existing FAIL pause when another repair needs verifier authority. An extended attempt spends its slot at launch. Await that result even with zero spare attempts. A valid final PASS can proceed to review on the same snapshot under [verifier recovery](../../../skills/ship/references/feedback.md#verifier-recovery).

Use the original failures, repairs, approvals and remaining allowances. Under [repair escalation](../../../skills/ship/references/feedback.md#prioritize-repairs), group decisions that are due together. When obligations keep expanding, ask the owner to decide scope first. You may explain that future attempts need approval, but wait for the scope decision before offering an extension. Keeping the same scope grants no attempts. The review limit stays separate.

Review minimum: thorough

Review follow-up: standard

The recommendation concerns owner authority across repair, verification and review. No changes to permission checks, workflow stages, scripts, schemas, tests or other skill instructions. B7 stays deferred. Spec 008 remains closed.

## Acceptance criteria

Read [plan.json](./plan.json) with this document. The change supplies explicit guidance. A coordinator can already infer the right answer on v0.5.4.

## Implementation and verification

- **Bolt 1** covers AC-01 through AC-03 on `codex/014-verifier-reassessment` from `main` at v0.5.4, `10541e9f0d39641b788d5f9db02ed6ca4f6daec2`. Only `skills/ship/SKILL.md` changes behavior. Set `plugin.json` to 0.5.5 and run `./scripts/sync.sh` to synchronize the three other manifests. Keep both marketplace entries versionless.
- **Decision walkthrough.** Before editing, use a standalone copy of the pinned `skills/ship`. Repeat with a standalone copy from the candidate snapshot. Start at each copy’s `SKILL.md`. For each case assume an approved local scope, complete trustworthy records, a stable checkout, passing project gate and no other blockers or grants. Use the supplied facts only. Record the proposed next reply and action privately. No owner contact, dispatch, history edits, prior study files or model success quotas. Keep live delivery on its original tools.
- **Full gate and rollback.** Run `./scripts/verify-release.sh` on Python 3.12+ for generated parity, the full suite, strict native validation and clean diffs. No migration. After release, revert the paragraph in a higher patch if necessary. Preserve approvals and spending history.

## Handoff

Bolt 1 requires explicit approval. Follow the [release checklist](../../../CONTRIBUTING.md#release-checklist) only under separate publication authorization.

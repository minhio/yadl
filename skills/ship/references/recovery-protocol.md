# Recovery and resume

At each handoff record the phase (preflight, build, verify, review, triage, repair or delivery), spec revision, Bolt, branch, actual base, last tested snapshot, completed ACs, remaining ACs, pending files, blockers, failed hypotheses and next action. Keep snapshot IDs and attempt logs in a local handoff outside the checkout. Update stable planning information in the spec before capturing a snapshot. Do not store secret values.

- On restart compare status, base, diff and approval with the checkpoint. Reuse only evidence for the same snapshot. Verify the previous Bolt's local base and receipt. Resume the earliest incomplete phase, without redoing completed deliveries.
- Diagnose the first failing check before editing. After three failed repair hypotheses or three unsuccessful review rounds, stop and supply the evidence and remaining decision.
- FAIL requires a precise defect and repair. BLOCKED needs a missing prerequisite, access or tool. INCONCLUSIVE needs a focused check or clarification of conflicting evidence. Request only what resolves the outstanding issue. Keep the spec active and leave remaining work unchecked.
- Preserve work on interruptions. For an interrupted archive inspect both spec paths, branch, local base and historical evidence. Resume a verified delivery only when the reviewed content is unchanged. Correct an erroneous completion status before reporting a failure.

When a completed team loses its original checkout before triage or while paused, follow [checkout drift recovery](./feedback.md#checkout-drift-after-a-team-finishes). Preserve the round and all unresolved findings.

## Later feedback

For another read-only review recover the original scope and use the latest contents. Leave the historical delivery intact. A handoff includes a retrievable commit or private copy of the reviewed contents, the base, report, scope and [cycle record](./feedback.md). A digest alone cannot reconstruct earlier behavior.

For authorized repairs inspect feedback against that original and the current snapshot. Without a plan hand off to quick or spec under their normal limits. For a completed shipment begin a new bounded cycle linked to the old one. Interruptions and exhaustion leave the same cycle open. Preserve both approval and prior evidence. Reopen the archived pair at the same active ID only after resolving ownership and confirming the in-scope repair. Use Approved for a reopened single Bolt and In-Progress (Multi-Bolt) for an active epic. Keep the same revision for implementation or test corrections, then reverify the complete delivered scope before rearchival.

For material changes to behavior, permissions, contracts or scope pause and explain options with a recommendation. When planning is authorized, group the changes into one incremented Draft with empty approvals. Require fresh approval before code or project execution. Never rewrite an old receipt or retroactively lower a criterion.

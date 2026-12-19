# Recovery and resume

At each handoff record the phase (preflight, build, verify, review or delivery), spec revision, Bolt, branch, actual base, last tested snapshot, completed ACs, remaining ACs, pending files, blockers, failed hypotheses and next action. Keep snapshot IDs and attempt logs in a local handoff outside the checkout. Update stable planning information in the spec before capturing a snapshot. Do not store secret values.

- On restart compare status, base, diff and approval with the checkpoint. Reuse only evidence for the same snapshot. Verify the previous Bolt's merge or stack target. Resume the earliest incomplete phase, without redoing completed deliveries.
- Diagnose the first failing check before editing. After three failed repair hypotheses or three unsuccessful review rounds, stop and supply the evidence and remaining decision.
- FAIL requires a precise defect and repair. BLOCKED needs a missing prerequisite, access or tool. INCONCLUSIVE needs a focused check or clarification of conflicting evidence. Request only what resolves the outstanding issue. Keep the spec active and leave remaining work unchecked.
- Preserve work on failed merges and interrupted runs. For an interrupted archive or PR, inspect both spec paths, branch and existing PR first. Resume a verified delivery only when the reviewed content is unchanged. Correct an erroneous completion status before reporting a failure.

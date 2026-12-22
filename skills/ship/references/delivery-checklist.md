# Delivery after verification and independent review

Confirm the verification plan, receipt and [independent evidence](./run-plan.md#record-independent-evidence) cover this scope and snapshot. Include per-AC observations and safe artifact references in the handoff. Check the reviewed snapshot still matches the change and the local base is current and the [review decision](./feedback.md) clears delivery. Changed code or acceptance criteria require renewed checks and review.

| Scope | Spec and target |
| --- | --- |
| Partial epic | Keep both files active with `status` in `plan.json` set to `In-Progress (Multi-Bolt)`. Record completed ACs, outstanding rollout and next branch. Target the agreed base or previous verified local Bolt branch. |
| All Bolts complete | Set `status` in `plan.json` to `Shipped` and move the directory containing both files to `specs/archive/<NNN-slug>/`. Check incoming links, relative paths and ADR references. Keep a stable spec ID. |

For **both** rows keep the original receipt and evidence bound to the reviewed snapshot. Before updating the spec, preserve the reviewed tree for comparison. After the status update or move, run the complete gate, record the delivery snapshot separately and retain the exact diff between the two snapshots with the handoff. For local work compare a saved inventory of tracked and new files, including contents, file modes and paths. For commits compare the two trees. Verify every difference is limited to the status, checkpoint, archive move and necessary link adjustments above. Never relabel the old receipt or present it as covering a different snapshot.

If the comparison is unavailable, other content changed or the final gate failed, stop delivery. Restore only your own metadata changes, keep the spec active and repeat verification and independent review on the corrected snapshot. Commit scoped delivery metadata only when authorized.

Hand off a local diff or explicitly requested commit. Publication is outside the workflow. Include the actual base, spec path, ADRs, AC coverage, contract and migration summary, final test and browser results, Verifier Receipt and Pre-Merge & Production Rollout Checklist. Name settings without values and order migration, backfill, flags and rollback, or say None. Report both snapshots, both independent assessments, rounds, findings by disposition, lesson outcomes, residual risks and the next Bolt or action. Preserve the retrievable reviewed contents and private handoff for later feedback. No post-merge spec edit is needed.

# Delivery after verification and independent review

Confirm the verification plan, receipt and [independent evidence](./run-plan.md#record-independent-evidence) cover this scope and snapshot. Include per-AC observations and safe artifact references in the handoff. Check the reviewed snapshot still matches the change and the local base is current and the [review decision](./feedback.md) clears delivery. Changed code or acceptance criteria require renewed checks and review.

| Scope | Spec and target |
| --- | --- |
| Partial epic | Keep both files active with `status` in `plan.json` set to `In-Progress (Multi-Bolt)`. Record completed ACs, outstanding rollout and next branch. Target the agreed base or previous verified local Bolt branch. |
| All Bolts complete | Set `status` in `plan.json` to `Shipped` and move the directory containing both files to `specs/archive/<NNN-slug>/`. Check incoming links, relative paths and ADR references. Keep a stable spec ID. |

For **both** rows keep the original receipt and evidence bound to the reviewed snapshot. Before updating the spec, preserve the reviewed tree for comparison. After the status update or move, run the complete gate, record the delivery snapshot separately and retain the exact diff between the two snapshots with the handoff. For local work compare a saved inventory of tracked and new files, including contents, file modes and paths. For commits compare the two trees. Verify every difference is limited to the status, checkpoint, archive move, necessary link adjustments and exact optional backlog below. Never relabel the old receipt or present it as covering a different snapshot.

### Optional backlog

Keep each validated decision and its source records privately. For partial work pass the pending register forward in the handoff. For a single cycle use its original `decision.json`. For multiple Bolts reconcile the registers manually before rendering.

1. Work in delivery order within one spec. Start with an empty map keyed by stable finding ID. Record the source Bolt, cycle and round privately for each change. Check that repeated IDs denote the same cause and trigger. If identities, order or evidence are uncertain, keep the private records and report the gap.
2. Read validated events in order within each cycle, including intervening decisions absent from the final register. Carry forward IDs absent from the next cycle. For each later deferral replace the entire row with the validated row, preserving its source round. Remove a row on documented dismissal, disproof of the original finding or independently confirmed resolution. Check intervening decisions, including any reopened repair. Silence or a rejected false recurrence alone cannot close a row.
3. Copy the final delivery decision to a separate private `render.json`. Replace only its `backlog` with the reconciled map. Use this copy for preview, availability and comparison only. Never substitute it for a validated decision, receipt or follow-up record.

For example, Bolt 1 defers A and B in round 2. Bolt 2 omits A, independently confirms a repair of B and defers C in round 1. Bolt 3 updates C's mitigation in round 2. Render A from Bolt 1 round 2 and C from Bolt 3 round 2. Keep B's confirmation in the private history.

### Preview and check the companion

1. For nonempty `backlog` run `python3 <scripts>/backlog.py decision.json` to preview the deterministic Markdown. For multiple Bolts use `render.json` in place of `decision.json` throughout these steps. Verify every row against the actual decisions. Check for private material, personal data, secrets or unsafe paths before any write. The renderer escapes markup but cannot detect secrets.
2. Use a stable checkout. After the archive move and approved metadata updates, pass `--available specs/archive/<ID>/spec.md` to the [same helper](../scripts/backlog.py). Save stdout as private `before.json` outside the checkout. Use project-relative spec paths. Create the sibling `review-backlog.md` exclusively as a new ordinary UTF-8 file with the exact preview bytes and no executable bits. Never redirect over an existing path. If unsafe, conflicting or unavailable leave the destination untouched, keep the private record and give the owner its location and reason.
3. Compare the new file with `--check specs/archive/<ID>/spec.md --baseline before.json` before and after the final gate along with the full tree checks. Any unrelated diff, changed row, unexpected mode or missing file stops delivery. On failure restore only owned metadata, removing the new companion only after checking identity and exact contents. Keep conflicting edits intact. Recheck the restored inventory.

If the comparison is unavailable, other content changed or the final gate failed, stop delivery. Restore only your own metadata changes, keep the spec active and repeat verification and independent review on the corrected snapshot. Commit scoped delivery metadata only when authorized.

Hand off a local diff or explicitly requested commit. Publication is outside the workflow. Include the actual base, spec path, ADRs, AC coverage, contract and migration summary, final test and browser results, Verifier Receipt and Pre-Merge & Production Rollout Checklist. Name settings without values and order migration, backfill, flags and rollback, or say None. Report both snapshots, both independent assessments, rounds, findings by disposition, lesson outcomes, residual risks and the next Bolt or action. Preserve the retrievable reviewed contents and private handoff for later feedback. No post-merge spec edit is needed.

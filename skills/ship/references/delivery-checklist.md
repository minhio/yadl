# Delivery after independent PASS

Confirm the [verification plan](./run-plan.md), receipt and [independent evidence](./evidence.md) cover this scope and snapshot. Include per-AC observations and safe artifact references in the handoff. Check the reviewed snapshot still matches the change and the PR target is current. Changed code or acceptance criteria require renewed checks and review.

| Scope | Spec and target |
| --- | --- |
| Partial epic | Keep the active spec at `Status: In-Progress (Multi-Bolt)`. Record completed ACs, outstanding rollout and next branch. Target the agreed base or previous Bolt branch. |
| All Bolts complete | Set `Status: Shipped (Pending Merge)` and move the directory to `specs/archive/<NNN-slug>/`. Check incoming links, relative paths and ADR references. Keep a stable spec ID. |

For **both** rows run the complete gate after the last file change. Inspect the final diff and confirm only expected archival or checkpoint metadata changed after review. Repair and reverify any other change. Leave the spec active on failure. Commit scoped delivery metadata when authorized.

Deliver the requested local diff, commit or PR for this slice. Check for an existing PR before creating one. Include the actual target, spec link, ADRs, AC coverage, contract and migration summary, final test and browser results, Verifier Receipt and Pre-Merge & Production Rollout Checklist. Name settings without values and order the migration, backfill, flags and rollback steps, or say None. Include the next Bolt for partial work. Record publication failure as pending delivery. Mark Shipped only after a confirmed merge.

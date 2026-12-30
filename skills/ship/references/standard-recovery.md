# Standard exceptions and recovery

Keep original tools, private store, checkout and authority. Never restart to bypass missing proof or spent repairs. [Full recovery](./recovery-protocol.md) covers formal tasks.

## Verify inherited hazards

Before `finish` compare original and current behavior. Defer only verified inherited hazards outside required behavior. Include each in `deferred` as `{"location":"…","trigger":"…","impact":"…","mitigation":"…","revisit":"…","inherited":true}`.

## Resume after interruption

Recover ID, locator, independently retained latest digest and restrictions from trusted history. Reopen read-only at the original Git root with the same `--root` if supplied.

```sh
python3 -I -B "$ship/scripts/standard.py" "$id" resume "$pin"
```

Check phase and target. Replay checks repository, path, branch, HEAD, index, raw working files, modes and new paths. Read private JSON lines in order. Independently verify request, approval, contract, commands, results, negative cases, real sessions, findings and subsequent instructions. The digest proves continuity only.

Missing or conflicting history, stale digests, incomplete writes and unexplained changes block reuse. Preserve copies, resolve ownership and recover exact evidence and checkout independently. No automatic restore or source backup. Never run commands from evidence. Reassess authority and risk under [routing](../SKILL.md).

## Continue from a known phase

Use [Standard](./standard.md) `ID ACTION PIN` with JSON stdin for writes. Keep receipts and latest trusted digest. Nonzero exits never clear delivery.

| Phase | Next action |
| --- | --- |
| `baseline`, `retry-gate` | Repeat `gate` on the unchanged target with identical trusted commands, including focused checks. |
| `focus` | Follow [before implementation](./standard-operations.md#before-implementation). Save partial tests as below. Inspect mismatches before retrying. Require original proof on restart. |
| `baseline-failed` | Stop unless all required checks ran and the sole failure demonstrably reproduces the authorized bug. Then `confirm` with `{"reproduced_bug":"<named failure and cause>"}`. |
| `build`, `repair` | Continue authorized work. Before pausing or switching builders `save` with `{"builder":"<session>","progress":"<completed, pending, next>"}`. Independently reconcile unsaved differences first. Unknown changes block. |
| `inspect` | Inspect this target’s results and `confirm`. |
| `review` | Before delayed dispatch reopen `packet` without stdin. Obtain fresh independent review and `finish`. |
| `running`, `blocked` | No edits. Check workers, side effects and missing evidence. Use the latest gate reservation or blocked review digest. Once resolved, `retry` with `{"resolution":"<proof>"}`. Continue at `retry-gate` or `review` with a different reader. |
| `rejected` | [Repair or stop](#repair-or-stop). Stop on interruption without a confirmed issue. |
| `exhausted`, `stopped` | Halt. Preserve findings and evidence. |
| `ready` | Recheck authority and outstanding stops. After interruption or delay `check` immediately before handoff. Material findings after CLEAR end this attempt. |

## Repair or stop

**Coordinator.** Record reader REPAIR with `finish` first. Retain its PIN despite nonzero exit. Validate findings against scope, contract, callers and integration coverage. Repair defects and missing required tests. Other gaps must risk material caller harm, escape existing tests and be easy to test reliably.

On escalation, expanded scope, disputed findings or second failure, `stop` with `{"reason":"<trigger and outstanding work>"}`. Preserve progress. Explain needed decisions. No edits, automatic draft or renewed budget.

If `stop` returns no new digest, notify the owner. Carry the unresolved reason, last trusted digest and spent allowance privately. Withhold delivery across restarts even if targets match again. Never undo changes to force a match.

At `rejected` or before dispatch at candidate `inspect` or `review` (e.g. failed QA), `reserve` once with `{"reason":"<all confirmed in-scope issues>"}`. Require `repair` and `repairs_used: 1` before any edit, even tests alone. Interruption never refunds it.

**Builder.** For each confirmed finding use representative input. Derive the expected caller outcome independently. Write the smallest reliable assertion exposing the plausible mistake. Keep `before` files and modes unchanged. Add later tests separately.

- **Defect.** Run the focused test directly. Observe the intended failure before fixing production, then a pass.
- **Correct behavior.** Change tests only. Show a pass and explain which faulty result would fail. Distinguish observed from predicted failures.

**Coordinator.** Rerun the original full gate via `verify` and repeat applicable live QA. Check new tests ran. Link each finding to its assertion and result in `confirm` evidence. Send only `packet` to a different fresh reader for complete review. Reconcile prior findings after discovery. Repeat `finish`.

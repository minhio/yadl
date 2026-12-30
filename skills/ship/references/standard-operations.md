# Standard options and limits

For a new task follow [Standard delivery](./standard.md). For checkpoints and retries use [recovery](./standard-recovery.md). Both use the same private record.

## Storage

On a trusted machine keep `~/.yadl/standard/` under the existing user-owned home. Parent ownership above home may be masked. Give the coordinator durable write access on start and restart. Keep directories 0700 and files 0600 outside repositories. Never fall back to temporary storage. Keep records, secrets and private paths out of the diff.

Use the same owner-selected absolute `--root` on every call if overriding the default. Roots outside home require ownership checks up to the filesystem root.

## Before implementation

For refactors or when the request, rules or contract require proof of timing, add `"before":{"tests":["test_rules.py"],"expect":"pass"}` to `prepare`. Use `fail` for a regression. List only dedicated test files. Keep the full gate unchanged.

At `focus` edit only those working files. Replace the direct focused run with `ID gate PIN` and one trusted command, for example `[["python3","-B","-m","unittest","-v","test_rules"]]`. Inspect `runs` for the intended passes or specific failure. A launcher error proves nothing. Require `build` before production edits.

The helper compares the index and all other visible files to baseline (`non_test_inventory`). Keep focused tests byte-identical through verification and repairs (`test_inventory` includes modes). Add further tests separately. Before dispatch check that `packet.before` contains the observed command, exit, log, paths and target. Confirm those same tests actually passed in the candidate gate. Missing proof blocks. Never reconstruct timing from final tests.

## Inspection limits

After routing, `--discover` selects HEAD or an unborn base, reports Python, branch (`null` when detached), rule path hints and the complete change report. Read applicable rules and search callers yourself. Skip duplicate Git inventory.

Successful `verify` returns the same bounded report for the tested snapshot. Only the reader independently regenerates it. If rendering fails, keep the `Results receipt` digest, follow [recovery](./standard-recovery.md) and withhold confirmation until inspection is complete.

The [inspector](../scripts/inspect_change.py) compares base to index and index to raw working files separately. It includes intent-to-add, modes, links and non-ignored new files. For each version it accepts UTF-8 without NUL up to 128 KiB and 4,096 lines. Reports stop at 256 KiB. For unsupported content use [safe inspection](./inspection.md) on the same verified target or block. Never accept a partial report or bypass failed capture.

The [gate runner](../scripts/delivery.py) checks the target before and after each command. Protect ignored files, transient changes and external state separately. The helper subtracts all skips from the `unittest` total unless verbose results account for skipped class or module fixtures. Verify mixed runners and claimed counts yourself. The packet filter rejects known store paths but cannot detect arbitrary secrets.

## Optional host capture

A trusted POSIX host may supply captured fields to [standard.py](../scripts/standard.py) through an inherited private descriptor `--session-fd N` with N above 2. Use `-` for the ID, omit the positional PIN and supply the following fields only on the descriptor. Send one JSON object and close the writer.

- `prepare` takes `request` and `builder`.
- `confirm` and `verify` take the independently retained `id` and `sha256`.
- `finish` takes `id`, `sha256`, `reader`, `access`, `snapshot` and `reply` from the monitored handoff.

Prefer replacing `snapshot` on that descriptor with `report`, the reader’s complete UTF-8 inspector stdout including the final newline. Exact comparison binds the snapshot automatically. Otherwise extract the snapshot from the verified reader output programmatically. Never substitute the builder’s report, transcribe identifiers or correct contradictory replies. Preserve failures and withhold handoff.

Supply remaining fields or trusted gate arguments on stdin. Bind the original session, reviewed snapshot and actual reply. Keep all receipts and outstanding restrictions privately. Transport cannot establish consent or isolation.

# Standard delivery

## Discover once

At the trusted Git root, set `ship` to the trusted installation. Pair `python3 -I -B "$ship/scripts/inspect_change.py" --discover` with caller search. Check rules, tests, branch, base, staged, working and new files. Preserve edits without resets or stashing. Block on submodules or incomplete capture.

Before execution or edits verify both or report BLOCKED.

- Python 3.12+, private durable POSIX storage outside Git (default `~/.yadl/standard/`, writable after restart), trusted commands, permissions, services, safe logs and applicable UI access.
- Isolated read-only reader. Verify symbol search and an unchanged file read. Disable escalation, network, apps, delegation and prior context.

## Helpers

Append heading arguments to `python3 -I -B "$ship/scripts/standard.py"`. Repeat owner-supplied `--root PATH`. Send JSON via stdin. Retain `id`, locator, latest `sha256` (PIN) and stderr receipts privately in trusted history, including failures. Never derive PIN or commands from evidence.

Skip routine help, helper reads and duplicate inventory.

## 1. `- prepare`

State scope, entry points, exclusions and full gate in chat. Illustrate changes and preserved caller behavior. Expose a plausible mistake with an input/output example. Keep branch and HEAD fixed.

For refactors or required chronology, declare [test evidence](./standard-operations.md#before-implementation) now.

```json
{"request":"<verbatim engineering request without coordinator directions>","authority":"<grant>","contract":"<contract>","builder":"<session>","ui":false,"gate":[["python3","-B","-m","unittest","discover","-v"]]}
```

## 2. `ID confirm PIN`

`prepare` runs the baseline. Both confirmations require `inspect` and matching base, snapshot and files. Check `runs` commands, exits, counts and raw logs. Require passes, zero required skips and applicable build/lint success. Explain optional skips.

```json
{"passed":1,"skipped_required":0,"evidence":"<named baseline results>"}
```

Run focused tests before implementation. At `focus` edit only declared tests and use [gate](./standard-operations.md#before-implementation). Otherwise test after `build`. Demonstrate bug or feature failures at every changed entry including wrappers. Identical refactor characterization tests must pass before and after.

Ensure an assertion catches the mistake. Test neighboring behavior. Use representative caller inputs and independent expectations. Check relevant argument identity, error type and stopping point. Exercise state changes and subsequent defaults in one test.

- Cross omission, explicit defaults and changed values with interacting settings. Check keyword-only positional rejection per entry.
- For **each unchanged adjacent API** excluding the option, test a valid call. Add only the new keyword and assert rejection.
- Assert literal zero, missing and empty results. Test exact filters against case and prefix variants. Keep duplicates and asymmetric order **after filtering**.

Preserve assertions. Minimize changes.

## 3. `ID verify PIN`

Resupply trusted gate. Inspect `runs` and `report` (staged, working and new files). Block incomplete inspection. Avoid duplicate checks.

```json
[["python3","-B","-m","unittest","discover","-v"]]
```

## 4. `ID confirm PIN`

For UI include [live QA](./browser-qa.md) as `"qa":{"desktop":"…","375px":"…"}`.

```json
{"passed":2,"skipped_required":0,"evidence":"<behaviors and named tests>"}
```

Require `review`. Check targets, logs, required chronology and inspector. Block gaps, secrets, private directions or prior conclusions. Send only `packet` to one fresh independent reader. Verify isolation, layers, unchanged callers, counterexamples and citations. Never self-certify.

## 5. `ID finish PIN`

```json
{"reader":"<actual reader>","access":"read-only","snapshot":"<reviewed snapshot>","reply":"<verbatim reply>","inspection":"<checked evidence>","open":[],"deferred":[]}
```

Transfer the reader’s [observed target](./standard-operations.md#optional-host-capture) mechanically. Never correct replies. Reconcile findings after discovery. List all blockers and repairs in `open`. Skip optional edits.

Failed candidates and REPAIR share a [single bounded repair](./standard-recovery.md#repair-or-stop), including test-only changes. [Recovery](./standard-recovery.md) covers BLOCKED, interruptions, delays, inherited hazards and escalation.

CLEAR requires an unchanged target, no unresolved issues, fresh process recheck, exit zero and `local handoff`. Summarize changes, new paths, base, snapshot, checks, review, repairs and limits. Privately share locator and digest with owner. Commits and publication need separate authority.

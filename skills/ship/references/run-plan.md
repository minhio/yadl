# Execute the approved verification plan

## Check approval before implementation

Compare `spec.md` and its sibling `plan.json` with the original approval. Stop on conflicting terms, scope, revision or unresolved `[TBD]` decisions. The [runner](../scripts/verify_plan.py) checks consistency. It cannot authenticate approval or detect unrecorded changes to requirements.

Read the narrative in `spec.md`. Only `plan.json` supplies status, revision, approvals and criteria. Use exactly these fields in one UTF-8 JSON object with unique keys and positive integer revisions and Bolts. Here only Bolt 1 is approved.

```json
{
  "schema": "yadl.plan.v1",
  "revision": 2,
  "status": "Approved",
  "approvals": [
    {"revision": 2, "scope": "bolt 1", "source": "User request in planning session"}
  ],
  "criteria": {
    "AC-01": {
      "given": "Submit the same usage event twice",
      "expected": "Exactly one alert is queued",
      "method": "test",
      "procedure": ["python3", "-m", "unittest", "tests.test_quota.QuotaTests.test_duplicate"],
      "capture": "Test name and observed queue size",
      "bolt": 1
    },
    "AC-02": {
      "given": "Open billing at 375px",
      "expected": "Warning fits and dismisses by keyboard",
      "method": "qa",
      "procedure": "Tab to Dismiss and press Enter",
      "capture": "Before and after capture and focus location",
      "bolt": 2
    }
  }
}
```

Use `all` for whole-revision approval or one `bolt N` entry per approved Bolt with its actual source. Use `In-Progress (Multi-Bolt)` for later slices. Single and cumulative deliveries require approval and checks for every Bolt, including live QA for AC-02 here.

## Inspect before implementation

From the project root, set `runner` to the installed `verify_plan.py` path and `spec` to the `spec.md` path. Complete the [delivery preflight](../SKILL.md#check-the-delivery-path) before implementing. Repeat snapshot and gate checks at verification and delivery.

For standalone inspection, check plan fields, commands, evidence, scope and receipts with available native tools. Report every gap. A clean commit check can inspect initialized submodules. An independently verified external inventory can support manual review. Neither removes the local working inventory requirement for shipping. `check_decision.py` requires a local target and revalidates tests using the original `run.json` without `--native`. Native test validation requires that file to be absent. QA-only plans need no runner log. If Python, complete inspection or the required path through final comparison is unavailable, stop before implementation. Use a compatible checkout and execution environment for a new run. Never switch modes to bypass a failure.

For a preview without approval, execution or evidence, use `--draft` alone. Otherwise pass the independently confirmed `--revision` throughout. Include `--bolt N` only for partial delivery; when shipping the final Bolt that completes all slices, omit `--bolt` for cumulative verification and review.

```sh
python3 "$runner" "$spec" --revision 2 --bolt 1
```

The approved preview reports the written review levels on stderr, for example `Review floors: minimum=thorough follow-up=standard`. Compare both with the original narrative. An `unset` value means the runner found no declaration for that field. Stop if the text states a level the preview missed or the two disagree. For a genuinely absent field, use the [kickoff assessment](./feedback.md#choose-the-team).

Use separate lines such as `Review minimum: thorough` and `Review follow-up: standard` with the explanation below. The runner also reads a bold label including the colon, a `- ` list prefix or one nonempty parenthesized reason after the level. The strongest declaration for each field applies. An invalid value blocks even after a valid declaration. Preserve approved text and resolve discrepancies before work.

Compare the pending criteria with the approved scope. Confirm tooling is available. Add planned tests during implementation as needed. For bugs, reproduce the failure before fixing it.

## Run on the review snapshot

Set `out` to a fresh private directory outside the checkout per attempt. Keep snapshot IDs outside the spec. Choose one mode for execution and both validations.

- **Local changes** — Omit the snapshot as shown. Each invocation fingerprints HEAD (including an unborn branch), index, tracked files, non-ignored new files and symlink targets.
- **Clean commit** — Set `snapshot=$(git rev-parse HEAD)` once and insert `"$snapshot"` after `"$spec"` in each command. Keep the checkout clean, including submodules and non-ignored new files. The raw bytes of tracked files must match their Git blobs. Use local changes mode for line-ending conversion, filtered content or POSIX permissions outside 0644 and 0755. Keep existing contents and permissions intact. Clean commit verification checks initialized submodules recursively. For unavailable dependencies, active Git replacements or a working review involving submodules, use a separately verified external inventory that includes dependency revisions and contents. Block if complete inspection is unavailable.
- **External inputs or non-Git work** — Supply an independently verified `external-<id>` instead. Start the ID with a letter or digit and use only letters, digits, dots, underscores and hyphens. This bypasses Git checks.

Check executables, wrappers, scripts and permissions against trusted project instructions. Supply one `--run` per distinct test procedure. Quote each complete JSON array as one argument. The runner matches all arrays exactly before launching programs directly without a shell. Argument order and boundaries matter. Each command has a 300-second timeout by default (`--timeout`).

```sh
python3 "$runner" "$spec" --revision 2 --bolt 1 \
  --run '["python3", "-m", "unittest", "tests.test_quota.QuotaTests.test_duplicate"]' \
  > "$out/run.json" 2> "$out/tests.log" || exit 1
cp "$out/run.json" "$out/evidence.json"
```

Preserve `run.json` (structured results) and `tests.log` (test output and diagnostics). Inspect exits, skipped tests and assertion counts. A zero exit with no relevant tests is insufficient. Failed commands stop review. After timeouts check for leftover workers and resources. Rerun missing results. Never replace a failure with a pass.

- **Manual QA** — Perform each journey live. Missing tools mean BLOCKED. For QA-only plans, redirect the pending record directly to `evidence.json` without `--run`.
- **Host-required test execution** — Generate a pending record in a fresh directory, run approved commands with native tools and retain host logs. Record actual exits and references. Add `--native` to both validations only in this case. Never use it to bypass missing or failed runner results.

A validated verifier receipt completes verification. Before local delivery also follow the [independent changeset review](../review.md) and [feedback protocol](./feedback.md). Keep their records separate. Bind the report to this snapshot, base and scope.

## Record independent evidence

Edit only `evidence.json`. Preserve generated plan fields. Use original logs, trusted CI and direct observations. Never derive results from expectations, implementation summaries or the verifier’s receipt. Omit secrets.

For each AC, record the public behavior observed in `detail` and cite the log and assertion or QA capture in `artifact`. Compare with `expected` before setting `result`. Shared commands need separate observations. Confirm the test would catch missing wiring or fixed responses. Vary inputs when results depend on data.

Record all comparable full gate exits for this snapshot in `gate_exits`. Missing results mean BLOCKED, failures mean FAIL and mixed outcomes mean INCONCLUSIVE until explained. Confirmed defects take precedence.

| Shared check | Evidence to record in `detail` |
| --- | --- |
| `callers` | Unchanged consumers and the fields they read |
| `assertions` | Test changes against the base. Challenge doubtful assertions with wrong output in a disposable copy |
| `regression` | Bug reproduced on the original code and fixed on the candidate |
| `deadlines` | Enforced timeout at the outbound transport |
| `rollout` | Enablement, migration and rollback instructions |

Cite sources for each check. Use PASS, FAIL, BLOCKED or INCONCLUSIVE. Only `regression`, `deadlines` and `rollout` allow N/A with a reason. Unknown applicability means BLOCKED.

## Validate before and after review

Before requesting review, validate evidence against the plan, snapshot and original run where applicable. The digest covers both the narrative and full plan. Stop on any validation error. Refresh evidence after any spec or snapshot change.

```sh
python3 "$runner" "$spec" --revision 2 --bolt 1 --evidence "$out/evidence.json"
```

Follow the [review brief](./review-brief.md) to obtain and inspect `receipt.json`. Validate both files together before accepting PASS. Matching fields cannot establish that citations are genuine or a test proves its requirement. Inspect the originals.

```sh
python3 "$runner" "$spec" --revision 2 --bolt 1 --evidence "$out/evidence.json" \
  --receipt "$out/receipt.json"
```

## Example receipt for Bolt 1

This partial review covers AC-01 of revision 2. AC-02 is deferred. The snapshot and digest are illustrative. For single or cumulative delivery use `null` for `bolt` and include every criterion.

```json
{
  "schema": "yadl.receipt.v1",
  "snapshot": "<reviewed head SHA>",
  "spec_sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  "revision": 2,
  "bolt": 1,
  "axis_a": "PASS",
  "axis_b": "PASS",
  "verdict": "PASS",
  "criteria": {
    "AC-01": {
      "implementation": "quota.py:42 skips duplicate usage events",
      "evidence": "tests/test_quota.py:81 test_duplicate observed one queued alert after two identical events",
      "result": "PASS"
    }
  },
  "review": "Spec 014 against main at 84d19ae. AC-02 deferred to Bolt 2. Searched the checkout and checked both callers at billing.py:17 and jobs.py:42. External callers outside scope. Gate passed. No UI changes. Apply the migration before enabling alerts. Disable the flag to roll back."
}
```

## Standalone receipt checks

Optional diagnostic only. This compact evidence format omits plan binding. Always use the full runner checks above for delivery.

```json
{
  "snapshot": "<reviewed head SHA>",
  "gate_exits": [0],
  "checks": {
    "AC-01": {"result": "PASS", "detail": "tests/test_quota.py:81 observed one alert after two identical events"},
    "callers": {"result": "PASS", "detail": "billing.py:17 and jobs.py:42 still consume the original fields"},
    "assertions": {"result": "PASS", "detail": "Base comparison shows only added quota tests"},
    "regression": {"result": "N/A", "detail": "New feature, no bug fix"},
    "deadlines": {"result": "N/A", "detail": "Only queues a local job"},
    "rollout": {"result": "PASS", "detail": "Spec 014 lists the additive migration and alert flag rollback"}
  }
}
```

From the installed ship skill directory, provide the independently confirmed project snapshot, actual paths and exact approved AC IDs.

```sh
python3 scripts/check_receipt.py /path/to/receipt.json "$snapshot" AC-01 --evidence /path/to/evidence.json
```

Without `--evidence` this checks receipt format only. Stop on errors, resolve findings and obtain fresh evidence and review.

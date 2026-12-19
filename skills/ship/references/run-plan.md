# Execute the approved verification plan

Use the project root as the working directory. Set `runner` to the installed [verify_plan.py](../scripts/verify_plan.py), `spec` to `spec.md` beside `plan.json` and `out` to a fresh private directory outside the checkout. Use a per-attempt directory to preserve failed runs. Keep the snapshot identifier outside the spec and supply it verbatim in the review brief.

For a clean commit set `snapshot=$(git rev-parse HEAD)`. The runner requires the full current SHA and a clean checkout, including the index, submodules and non-ignored new files. It checks again after the tests and during validation. For local changes **omit the snapshot argument throughout**. The runner then fingerprints HEAD, index, tracked files and non-ignored new files at each invocation. It hashes symlink targets without following them. Before the first commit the runner fingerprints the unborn branch, index and files. For external inputs or non-Git work supply an independently verified `external-<id>` (letters, digits, dots, underscores and hyphens, starting with a letter or digit). Only this prefix opts out of Git checks. Bare labels such as `HEAD` are rejected.

## Check approval before implementation

Read the original approval source and compare its revision, scope and terms with the actual change. The runner checks consistency only. It cannot authenticate approval or detect a requirement edited without a revision bump. Resolve conflicting records before writing anything.

Read `spec.md` for the narrative. Only the sibling `plan.json` supplies status, revision, approval and acceptance checks. Use one UTF-8 JSON object with exactly the fields shown, unique keys, positive integer revisions and Bolts, and no fences or comments. The example plan has two Bolts. Approval covers only Bolt 1.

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

Use `all` only for whole-revision approval. Otherwise retain one entry per authorized `bolt N` with its actual source. For later slices use `In-Progress (Multi-Bolt)`. Cumulative verification requires coverage of every Bolt. Resolve `[TBD]` in both files before approval. With `--draft` alone inspect criteria without asserting approval, running commands or generating evidence.

## Inspect before implementation

Pass `--revision` with the independently confirmed revision throughout. The examples use revision 2. When Python or file access is unavailable, check the same fields, commands, evidence and receipt independently with native tools. Record the limitation and stop if any required check cannot be made.

```sh
python3 "$runner" "$spec" "$snapshot" --revision 2 --bolt 1
```

With no execution options this only prints a pending record. Check the selected criteria against the approved scope. Use the same `--bolt N` throughout a partial review. Omit it for a single delivery or final cumulative review so every AC is required. Confirm the toolchain and setup are available. A planned test can be added during implementation. For bugs run the regression against the old code first and record the specific failure.

For the Bolt 1 approval above, use the following sequence on a local diff. The runner writes a structured record to standard output and sends test output and diagnostics to standard error. The commands below preserve these as `run.json` and `tests.log`. Edit only the copy, `evidence.json`. For cumulative delivery obtain approval for both Bolts, omit `--bolt 1` throughout and include the live check for AC-02.

```sh
python3 "$runner" "$spec" --revision 2 --bolt 1 --run '["python3", "-m", "unittest", "tests.test_quota.QuotaTests.test_duplicate"]' \
  > "$out/run.json" 2> "$out/tests.log" || exit 1
cp "$out/run.json" "$out/evidence.json"
# Fill the record after inspecting actual results and running QA and the full gate.
python3 "$runner" "$spec" --revision 2 --bolt 1 --evidence "$out/evidence.json"
# Obtain independent review, then validate the returned receipt.
python3 "$runner" "$spec" --revision 2 --bolt 1 --evidence "$out/evidence.json" --receipt "$out/receipt.json"
```

## Run on the review snapshot

Review each executable and its arguments against trusted project instructions and the permissions available. Supply one `--run` per distinct `test` procedure. Pass the entire JSON array as one CLI value. The outer single quotes in these shell examples protect the JSON. The first element names the executable. Each following string is one literal argument, including any spaces or punctuation.

The runner checks the complete set of arrays before starting any test. Argument order and boundaries must match exactly. Identical commands run once, with separate evidence for each AC. The runner invokes the program directly without adding a shell. The program interprets its options and reports errors at execution time. A program can itself run code, so check wrappers and scripts before authorizing them. The host enforces execution permissions. Each command has a 300-second timeout by default, adjustable with `--timeout`.

```sh
python3 "$runner" "$spec" "$snapshot" --revision 2 --bolt 1 \
  --run '["python3", "-m", "unittest", "tests.test_quota.QuotaTests.test_duplicate"]' \
  > "$out/run.json" 2> "$out/tests.log" || exit 1
cp "$out/run.json" "$out/evidence.json"
```

Inspect the exit status and logs. Failed commands stop review. Never overwrite a failed exit with a pass. On timeout, check for detached workers and leftover resources before retrying. For QA-only plans omit `--run` and save the pending output as `evidence.json`. Perform all `qa` journeys with the appropriate live tools. Missing tooling is BLOCKED.

Where host policy requires running tests outside the runner, generate the pending record in a fresh directory, use native tools for each approved command and retain the original host logs. Record observed exits and references. Add `--native` to both evidence checks only for this case. Never use it to replace a failed or missing runner record. If the original output is missing, rerun the checks.

## Record, check and review

- Keep the generated plan fields intact. For each AC fill `detail` with the actual observation and `artifact` with the test log and assertion location or the live QA capture reference. Set `result` only after comparing with `expected`. Confirm selection and assertion counts. A successful process with zero relevant tests is insufficient. Shared runs still need distinct observations.
- Record `gate_exits` and the five shared checks using the [evidence rules](./evidence.md). Retain the original logs, review skipped tests, sanitize sensitive data and confirm the checkout still matches the snapshot. Use a new record after any spec or snapshot change.
- Validate the completed evidence **before requesting independent review**. Supply the reviewer with the plan revision, artifacts and validated record including `snapshot`, `bolt` and `spec_sha256`. Save the entire [verifier response](./verifier-rubric.md) unchanged as `receipt.json`. After receiving the receipt run the second command before accepting PASS.

```sh
python3 "$runner" "$spec" "$snapshot" --revision 2 --bolt 1 --evidence "$out/evidence.json"
python3 "$runner" "$spec" "$snapshot" --revision 2 --bolt 1 --evidence "$out/evidence.json" \
  --receipt "$out/receipt.json"
```

Any validation error stops delivery. The checker compares the original run with the expected scope, combined digest of the narrative and full JSON plan, snapshot, commands and passing exits. It checks the completed record and receipt separately. It cannot authenticate supplied identifiers, verify that a reference is genuine or judge whether a test proves the outcome. Inspect the original artifacts independently.

## Example receipt for Bolt 1

This partial review covers AC-01 of revision 2 above (`--bolt 1`). AC-02 belongs to Bolt 2. For a single delivery or cumulative review, use `null` for `bolt` and include every criterion.

The snapshot and digest are illustrative. The verifier copies `snapshot`, `spec_sha256` and `bolt` from the validated evidence and uses the approved plan revision. Check the explanation and citations against the original results.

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

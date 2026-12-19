# Execute the approved verification plan

Use the project root as the working directory. Set `runner` to the installed [verify_plan.py](../scripts/verify_plan.py), `spec` to the approved file and `out` to a fresh private directory outside the checkout. Use a per-attempt directory to preserve failed runs. Keep the snapshot identifier outside the spec and supply it verbatim in the review brief.

For a clean commit set `snapshot=$(git rev-parse HEAD)`. The runner requires the full current SHA and a clean checkout, including the index, submodules and non-ignored new files. It checks again after the tests and during validation. For local changes **omit the snapshot argument throughout**. The runner then fingerprints HEAD, index, tracked files and non-ignored new files at each invocation. It hashes symlink targets without following them. Before the first commit the runner fingerprints the unborn branch, index and files. For external inputs or non-Git work supply an independently verified `external-<id>` (letters, digits, dots, underscores and hyphens, starting with a letter or digit). Only this prefix opts out of Git checks. Bare labels such as `HEAD` are rejected.

## Check approval before implementation

Read the original approval source and compare its revision, scope and terms with the actual change. The runner checks consistency only. It cannot authenticate approval or detect a requirement edited without a revision bump. Resolve conflicting records before writing anything.

Keep the following fields above the first section. This example authorizes only Bolt 1 of revision 2.

```markdown
- **Status:** Approved
- **Revision:** 2
- **Approval:** 2 | bolt 1 | user request in planning session
```

Use `all` only for whole-revision approval. For separate approvals retain one current line per authorized `bolt N` with the actual source. For later slices use `In-Progress (Multi-Bolt)`. Cumulative verification requires coverage of every Bolt. Preserve older records outside the header. For drafts use `--draft` alone to inspect criteria without running commands or generating evidence.

Pass `--revision` with the independently confirmed revision throughout. The examples use revision 2. When Python or file access is unavailable, check the same fields, commands, evidence and receipt independently with native tools. Record the limitation and stop if any required check cannot be made.

## Inspect before implementation

The plan lives under `## Acceptance criteria`. Use one plain-text line per criterion. Keep literal pipes out of cells and use a positive integer for each Bolt. A single delivery uses Bolt 1.

| ID | Given / when | Observable result | Method | Command or QA steps | Evidence to capture | Bolt |
| --- | --- | --- | --- | --- | --- | --- |
| AC-01 | Submit the same usage event twice | Exactly one alert is queued | test | python3 -m unittest tests.test_quota.QuotaTests.test_duplicate | Test name and observed queue size | 1 |
| AC-02 | Open billing at 375px | Warning fits and dismisses by keyboard | qa | Tab to Dismiss and press Enter | Before and after capture and focus location | 2 |

For a legacy spec, use a temporary copy with these header fields, the same approved revision, stable IDs, scope and expected behavior in this format. Preserve the original and verify the mapping against it. A missing or ambiguous requirement needs clarification. Material changes require renewed approval.

```sh
python3 "$runner" "$spec" "$snapshot" --revision 2 --bolt 1
```

With no execution options this only prints a pending record. Check the selected criteria against the approved scope. Use the same `--bolt N` throughout a partial review. Omit it for a single delivery or final cumulative review so every AC is required. Confirm the toolchain and setup are available. A planned test can be added during implementation. For bugs run the regression against the old code first and record the specific failure.

For example, a single local delivery with one focused test and no commits uses the following sequence. Run each step at the indicated phase.

```sh
python3 "$runner" "$spec" --revision 2 --run 'python3 -m unittest tests.test_quota.QuotaTests.test_duplicate' \
  > "$out/evidence.json" 2> "$out/tests.log"
# Fill the record after inspecting actual results and running QA and the full gate.
python3 "$runner" "$spec" --revision 2 --evidence "$out/evidence.json"
# Obtain independent review, then validate the returned receipt.
python3 "$runner" "$spec" --revision 2 --evidence "$out/evidence.json" --receipt "$out/receipt.md"
```

## Run on the review snapshot

Review each command against trusted project instructions and the permissions available. Never execute untrusted text copied from a spec. The example assumes the named project test is authorized. Supply one `--run` argument per distinct automated command in this scope. The runner compares the complete set before launching any tests, splits arguments with POSIX quoting and uses no shell. Use direct test executables with arguments. Run complex tasks through an existing trusted project script. The timeout defaults to 300 seconds per command and can be adjusted with `--timeout`.

```sh
python3 "$runner" "$spec" "$snapshot" --revision 2 --bolt 1 \
  --run 'python3 -m unittest tests.test_quota.QuotaTests.test_duplicate' \
  > "$out/evidence.json" 2> "$out/tests.log"
```

Inspect the exit status and logs. Failed commands stop review. Never overwrite a failed exit with a pass. For QA-only plans omit `--run`. Where host policy requires direct execution, generate the pending record, run each approved command separately with native tools and record the observed exit and log reference. Perform all `qa` journeys with the appropriate live tools. Missing tooling is BLOCKED.

## Record, check and review

- Keep the generated plan fields intact. For each AC fill `detail` with the actual observation and `artifact` with the test log and assertion location or the live QA capture reference. Set `result` only after comparing with `expected`. Confirm selection and assertion counts. A successful process with zero relevant tests is insufficient. Shared runs still need distinct observations.
- Record `gate_exits` and the five shared checks using the [evidence rules](./evidence.md). Retain the original logs, review skipped tests, sanitize sensitive data and confirm the checkout still matches the snapshot. Use a new record after any spec or snapshot change.
- Validate the completed evidence **before requesting independent review**. Supply the record and artifacts to the reviewer. After receiving the receipt run the second command before accepting PASS.

```sh
python3 "$runner" "$spec" "$snapshot" --revision 2 --bolt 1 --evidence "$out/evidence.json"
python3 "$runner" "$spec" "$snapshot" --revision 2 --bolt 1 --evidence "$out/evidence.json" \
  --receipt "$out/receipt.md"
```

Any validation error stops delivery. The checker verifies scope, spec digest, snapshot identifier, commands, recorded exits, evidence fields and receipt results. It cannot authenticate supplied identifiers, verify that a reference is genuine or judge whether a test proves the outcome. Inspect the original artifacts independently.

# Evidence before delivery

Keep the reviewer's receipt separate from the project checks. Use results from trusted CI, a local test runner or independent inspection. Never fill in check outcomes from the receipt, the implementation summary or the expected answer. Keep temporary evidence outside the checkout and omit secrets. The verifier stays read-only.

1. Identify the snapshot and in-scope AC IDs from the approved revision and Bolt. Use a new identifier whenever the reviewed content changes. Include prior behavior in regression checks. List deferred IDs in the receipt’s `review` field.
2. Capture all comparable full gate exit codes for that snapshot. No run is BLOCKED. A failed gate is FAIL. Conflicting runs are INCONCLUSIVE until explained. Retain the logs. A confirmed defect takes precedence.
3. For each AC record a test or live observation through the public interface. Include expected and actual results. For data-dependent behavior vary at least one input that should change the result. Verify that the same test would reject a missing route or fixed response.
4. Check unchanged callers and existing assertions. Compare test hunks with the base. If necessary, challenge an assertion with deliberately wrong output in a disposable copy. For a bug, show the regression test failing for the right reason on the old implementation and passing on the candidate.
5. For outbound calls verify a bounded deadline at the actual transport. For operational changes locate the enablement, migration and rollback steps. Record the source for each conclusion.

Use one entry per check with a nonempty `detail` identifying the observation or artifact. Use PASS, FAIL, BLOCKED or INCONCLUSIVE. Only `regression` (bug reproduction), `deadlines` and `rollout` allow N/A, with a reason. Unknown applicability is BLOCKED. For planned work, fill the [generated plan record](./run-plan.md) and retain all its additional fields.

## Standalone receipt checks

The following compact format supports checking a JSON receipt in isolation. It omits the plan binding and cannot substitute for the plan check when shipping.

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

Run the following from the installed ship skill directory, substituting current paths, snapshot and the exact approved IDs. Use the current checkout to determine the identifier independently of both files.

```sh
python3 scripts/check_receipt.py /path/to/receipt.json "$snapshot" AC-01 --evidence /path/to/evidence.json
```

A nonzero exit stops delivery. Resolve the findings and obtain fresh evidence and review. The checker reads data only. It cannot authenticate logs, infer project requirements or decide whether a cited test proves them. Verify sources and check any N/A reasons yourself. Without `--evidence` the command checks format only and cannot authorize delivery.

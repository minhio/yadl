# Plan each acceptance check

Keep `spec.md` and `plan.json` together in one directory per specification. Use the [example plan](./plan.template.json) as a starting point. Replace **all** sample criteria with actual requirements. The plan is one UTF-8 JSON object with exactly the fields shown. No code fences, comments or duplicate keys. Keep project-specific notes in the narrative.

Use unique IDs beginning with `AC-` and a positive integer Bolt (1 for a single delivery). Each criterion has a starting condition and action (`given`), an observable result (`expected`), a `method` of `test` or `qa`, the exact command or steps (`procedure`) and the evidence to `capture`.

## Writing the plan

- For `test`, write `procedure` as a JSON array of strings, for example `["python3", "-m", "unittest", "tests.test_quota"]`. Put the executable first and each argument in its own element. Keep a path with spaces in one element. Choose a focused command that runs from the project root. Name new tests in the file map and prefer a project task for complex setup.
- Exercise the public entry point. Vary real inputs or fixtures. Keep internal modules real and mock only external boundaries such as clocks or network calls. For a variable result, include inputs that should produce different answers. Include a failure or boundary case where applicable. For a bug specify how the regression test will fail on the baseline and pass after repair.
- For `qa`, write `procedure` as one text string with prerequisites and reproducible steps for a browser, device or other observation. Split independently required automated and live outcomes into separate ACs. Keep environment provisioning, full gates and shared browser checks in the verification and rollout section.
- Before handoff, check that each requirement has a criterion and each criterion names its owning Bolt in `bolt`. Each observation must distinguish correct from broken behavior. If a required check cannot yet be specified, mark the decision [TBD] and keep the draft unapproved. Never replace a specific observation with “suite passes”.

## Checks on previously validated data

Name the producer, the guarantees the consumer inherits and the failures the consumer must detect. Pair a required failure with a nearby input the consumer must accept or report with a limitation.

For example, delivery verifies reviewer eligibility against the complete history. A retrospective that receives a linked closure must reject a missing confirmation. When the proof is present but the first team is absent, changing only its historical minimum from Standard to Thorough must leave the recorded result unchanged. Test the floor at delivery with the full history. Require rejection of one reader and acceptance of a valid three-reader team under Thorough.

## Revision and approval

Start at revision 1, status `Draft` with empty `approvals`. Show the user both files. After explicit approval, set `status` to `Approved` and add the revision, scope and actual approval source to `approvals`. For example, this entry covers only Bolt 1 of revision 2.

```json
{"revision": 2, "scope": "bolt 1", "source": "User request in planning session"}
```

Use `all` for the whole revision or one entry per authorized `bolt N`. Retain earlier Bolt approvals for cumulative verification of that revision. Material changes to either file require a new revision, `Draft` status and empty approvals. Preserve historical records separately.

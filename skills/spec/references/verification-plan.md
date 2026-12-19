# Plan each acceptance check

Keep one table under `## Acceptance criteria` with the seven columns below. Keep additional project fields outside it. Use unique IDs starting with `AC-`, a positive Bolt number (1 for single deliveries) and one line per row. Use plain text and avoid literal pipes in cells.

## Acceptance criteria

| ID | Given / when | Observable result | Method | Command or QA steps | Evidence to capture | Bolt |
| --- | --- | --- | --- | --- | --- | --- |
| AC-01 | Submit the same usage event twice at 80% | Exactly one alert reaches the queue | test | python3 -m unittest tests.test_quota.QuotaTests.test_duplicate | Named test and observed queue size after both submissions | 1 |
| AC-02 | View quota warnings at 375px | Warning is fully visible and dismissible by keyboard | qa | Open the seeded billing page at 375px, tab to Dismiss and press Enter | Before and after capture, focus target and console output | 2 |

## Writing the plan

- Choose a focused project-root test command supported by the repository's actual toolchain. Name any new test in the file map. Use a single executable with arguments, without shell operators, environment assignments or inline scripts. Prefer an existing project task for complex setup.
- Exercise the public entry point. Vary real inputs or fixtures. Keep internal modules real and mock only external boundaries such as clocks or network calls. For a variable result, include inputs that should produce different answers. Include a failure or boundary case where applicable. For a bug specify how the regression test will fail on the baseline and pass after repair.
- Use `qa` for a live browser, device or other observation. State prerequisites and reproducible steps. Split independently required automated and live outcomes into separate ACs. Keep environment provisioning, full gates and shared browser checks in the verification and rollout section.
- Before handoff, check each requirement has a row, each row has an owner, and each observation could distinguish correct from broken behavior. If a required check cannot yet be specified, mark the decision [TBD] and keep the draft unapproved. Never replace a specific observation with “suite passes”.

## Revision and approval

Keep the three literal header fields from the template before the first section. Begin with Draft, revision 1 and pending. Only after checking explicit approval, set the status to Approved and replace pending with the revision, scope and actual source. This example covers only Bolt 1.

```markdown
- **Status:** Approved
- **Revision:** 2
- **Approval:** 2 | bolt 1 | user request in planning session
```

Use `all` for approval of the whole revision or one line per authorized `bolt N`. Retain earlier Bolt approvals for cumulative verification of that revision. Keep historical revisions outside the header. Do not infer approval from a completed draft.

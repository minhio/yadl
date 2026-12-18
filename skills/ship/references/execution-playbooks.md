# Execution playbooks

Use the selected intent. Keep changes within the file map and trace each implementation and test to an AC ID.

- **Bugfix** — Reproduce at a public seam with a failing regression test. Confirm it fails for the intended cause, make the smallest fix, then prove it passes.
- **Feature** — Establish shared contracts, dependency changes and route registration before parallel development. Write behavior tests at public seams, then wire a complete vertical slice using existing design tokens. No placeholder route or fake data may ship.
- **Refactor** — Require a green baseline. Add characterization tests for uncovered behavior before changing structure. Compare outputs and public signatures after the change.

Verify dependency names and exact versions in the registry, then consult installed types and official docs before use. The coordinating checkout owns dependency and lockfile changes. Agree new dependencies in the first Bolt or seek an approved amendment. Mock only external boundaries such as network, clock and randomness. Preserve pre-existing assertions unless their contract is explicitly marked [MODIFY] or [REMOVE]. Enforce explicit timeouts and privacy-safe structured error handling on external calls.

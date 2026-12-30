## Summary

<!-- What changes for users, and why? -->

## Verification

- [ ] Generated assets and metadata pass `./scripts/sync.sh --check`.
- [ ] Distributed changes include a version bump in `plugin.json` and regenerated mirrors.
- [ ] The Python test suite passes.
- [ ] Skills work standalone and no always-on plugin rules were added.
- [ ] Record applicable host checks, failures and untested clients.
- [ ] For releases, run `./scripts/verify-release.sh` and the live scenarios in `tests/workflow_scenarios.md`, including Standard routing, review, repair, recovery and escalation to Full.

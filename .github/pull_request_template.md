## Summary

<!-- What changes for users, and why? -->

## Verification

- [ ] Generated assets and metadata pass `./scripts/sync.sh --check`.
- [ ] Distributed changes include a version bump in `plugin.json` and regenerated mirrors.
- [ ] Python discovery and `node tests/js_guards_test.mjs` pass. Guard changes include shared fixtures.
- [ ] Skills work standalone and no always-on plugin rules were added.
- [ ] Record any applicable host checks and known limitations. The six live smoke tests are part of release preparation.

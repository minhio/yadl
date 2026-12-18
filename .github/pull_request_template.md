## Summary

<!-- What changed and why? -->

## Verification Checklist

- [ ] `./scripts/sync.sh --check` passes (all mirrored `skills/init-repo/` assets and 6 manifests are synchronized)
- [ ] (If distributed files under `skills/`, `agents/`, `hooks*`, `scripts/destructive-guard.sh`, `extensions/`, `plugins/`, `assets/`, or manifests changed) Bumped SemVer `"version"` in `plugin.json` and ran `./scripts/sync.sh`
- [ ] `python3 tests/guard_test.py`, `python3 tests/package_integrity_test.py`, and `node tests/js_guards_test.mjs` pass
- [ ] Preserves **Zero Idle Token Cost** (no `rules/AGENTS.md` added) and **Self-Contained Skills** (no `../` path escaping any `skills/<name>/` directory)
- [ ] (If applicable) Added regression cases to `tests/guard_fixtures.json` and validated across `agy plugin validate . --strict` / `claude plugin validate . --strict`

# Contributing to YADL

Thank you for contributing to `yadl` (*Yet Another Dev Loop*). Because `yadl` runs across seven agent distribution channels from a single repository, all pull requests must preserve cross-harness parity and pass the local verification suite.

## Hard Architectural Invariants

1. **Zero Idle Token Cost:** Never add `rules/AGENTS.md` (or root `AGENTS.md` / `CLAUDE.md` plugin rules) to this package. All workflow instructions belong in progressive-disclosure `skills/` so installed users pay zero context tokens in unrelated chats.
2. **Self-Contained Skills (`npx skills add` Parity):** Every skill under `skills/{init-repo,quick,spec,ship}/` must remain self-contained without relative file links (`../`) reaching outside its own directory.
3. **Edit Canonical Files, Then Sync:** Do not hand-edit mirrored files under `skills/init-repo/` or duplicate metadata across manifests. Edit the canonical source at the repository root and run `./scripts/sync.sh`:
   - `plugin.json` (`name`, `version`, `description`) -> syncs `.claude-plugin/*`, `.cursor-plugin/*`, and `package.json`
   - `scripts/destructive-guard.sh` -> `skills/init-repo/scripts/destructive-guard.sh`
   - `extensions/pi-destructive-guard.ts` -> `skills/init-repo/scripts/pi-destructive-guard.ts`
   - `plugins/opencode-destructive-guard.js` -> `skills/init-repo/scripts/opencode-destructive-guard.js`
   - `agents/verifier.md` -> `skills/init-repo/resources/claude-verifier.template.md`
   - `skills/spec/references/spec.template.md` -> `skills/init-repo/resources/spec.template.md`
4. **Shared Guard Fixtures:** Any change to destructive-command parsing or tiers must update `tests/guard_fixtures.json` so all 6 runtime protocols (Antigravity, Claude Code, OpenAI Codex, Cursor, Pi `bash`/`powershell`, and OpenCode 2.x) are tested identically.
5. **Dual-Validator Compatibility:** Keep Claude hooks at `hooks/claude-hooks.json` and Cursor hooks at `hooks/cursor-hooks.json` (never an unprefixed `hooks/hooks.json` alongside root `hooks.json`).
6. **SemVer Bump for Distributed Assets:** Claude Code, Cursor, and Codex key their local plugin caches on manifest `version`, ignoring updates when `version` stays unchanged. Any PR modifying distributed files (`skills/`, `agents/`, `hooks.json`, `hooks/`, `scripts/destructive-guard.sh`, `extensions/`, `plugins/`, `assets/`, or manifests) must bump `"version"` (`MAJOR.MINOR.PATCH`) in `plugin.json` and run `./scripts/sync.sh` (do not add `"version"` to `marketplace.json` `plugins[]`). Repo-only changes (`README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `.github/`, `.agents/`, `scripts/sync.sh`, `tests/`) do not require a version bump.

## Pre-PR Verification Checklist

Run these commands from the repository root before opening a pull request:

```bash
# 1. Propagate (or check) mirrored skill copies & 6 harness manifests
./scripts/sync.sh --check

# 2. Run cross-runtime guard & package integrity suites (Python 3.11+ and Node 22.18+)
python3 tests/guard_test.py
python3 tests/package_integrity_test.py
node tests/js_guards_test.mjs

# 3. If installed locally, run strict native plugin validators
agy plugin validate . --strict
claude plugin validate . --strict
```

## Security Issues

If you discover a destructive-guard bypass or security bug, please follow [SECURITY.md](./SECURITY.md) and use [GitHub Private Vulnerability Reporting](https://github.com/minhio/yadl/security/advisories/new) instead of opening a public issue or PR.

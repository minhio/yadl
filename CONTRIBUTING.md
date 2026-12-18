# Contributing to YADL

Use a feature branch and a pull request. Keep each skill self-contained for standalone installs. The package ships no always-on root instructions. Keep maintainer rules in `.agents/rules/maintainer.md`.

## Edit the source and regenerate

Run `./scripts/sync.sh` after changes. The generator needs Python 3.11+ and Node 22.18+ with built-in TypeScript stripping. The distributed guards have no third-party package dependencies.

| Canonical input | Generated output |
| --- | --- |
| `plugin.json` | Name, version, author and description across the other manifests, plus owner and entry metadata in both catalogs |
| `scripts/destructive-guard.sh` and `scripts/destructive-guard.py` | Both files under `skills/init-repo/scripts/` |
| `extensions/pi-destructive-guard.ts` | Standalone Pi copy and the marked parser block inside the OpenCode plugin |
| Adapter outside the generated block in `plugins/opencode-destructive-guard.js` | Standalone OpenCode copy |
| `skills/ship/references/verifier-rubric.md` | Body of every verifier. Edit host headers in `agents/verifier.md` and the Copilot, Codex and OpenCode templates |
| `skills/spec/references/spec.template.md` | Initializer's spec template |
| `hooks.json`, `hooks/claude-hooks.json`, `hooks/cursor-hooks.json` and command mapping in `scripts/sync.py` | Five project hook templates, including native Windows Antigravity and Codex |

Keep the Claude and Cursor hook filenames explicit. An additional `hooks/hooks.json` conflicts with native validation. Update both Python and TypeScript behavior and add cases to `tests/guard_fixtures.json` for policy changes.

Bump `plugin.json` above the target version for any distributed change. Use a patch for corrections, a minor release for new compatible capabilities and a major release for breaking workflow contracts. Run sync and keep versions out of marketplace entries. [The CI check](./scripts/check_version.py) covers distributed directories, manifests and both stdio files. Documentation, maintainer tooling, tests and CI alone need no bump.

## Checks

```bash
./scripts/sync.sh --check
python3 -m unittest discover -s tests -p '*_test.py' -v
node tests/js_guards_test.mjs
```

CI runs these checks on Linux and macOS. A separate Windows job runs the project hook command under cmd.exe. To check the version locally after committing, use `python3 scripts/check_version.py origin/main`.

## Release checklist

1. Run `./scripts/verify-release.sh` with Antigravity and Claude Code installed. It includes the checks above and strict native validation. Record CLI versions and results. The native validators run locally, outside the portable CI jobs.
2. In a disposable user profile install the release candidate locally. Check Codex for four namespaced skills, the expected hook path and the owner's trust status. Check Pi for four skills and a single `tool_call` handler. Confirm OpenCode discovers the plugin and the read-only verifier. Check Cursor and Copilot with their native clients where available.
3. Run the [behavioral evaluations](./evals/README.md) and extended [workflow scenarios](./tests/workflow_scenarios.md) and record unsupported or untested hosts explicitly. A green parser suite alone establishes neither host activation nor model behavior.
4. Follow the [evaluation tiers](./evals/experiments.md) for changed skills. Report native routing, paired outcomes, costs and comparisons to the prior release separately. Keep blocked runs visible. Use the independent evidence checks before accepting a delivery.

## Security reports

Follow [SECURITY.md](./SECURITY.md) and use [private reporting](https://github.com/minhio/yadl/security/advisories/new) for security issues.

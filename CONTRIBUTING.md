# Contributing to YADL

Use a feature branch and a pull request. Keep each skill self-contained for standalone installs. The package ships no always-on root instructions. Keep maintainer rules in `.agents/rules/maintainer.md`.

## Edit the source and regenerate

Use Python 3.12 or newer for development and testing. CI runs on 3.12 to check the minimum supported version. Run `python3 scripts/sync.py` after changing a canonical input. The generator uses only the standard library.

| Canonical input | Generated output |
| --- | --- |
| `plugin.json` | Name, version, author, description, homepage and license across the other manifests (plus keywords in `package.json`), and owner and entry metadata in both catalogs |
| `skills/review/SKILL.md`, both reader briefs, safe inspection, report and lesson references, snapshot and report scripts | Standalone copies in ship, including `skills/ship/review.md`. Change the review sources and sync. |
| `skills/ship/references/verifier-rubric.md` | Body of every verifier. Edit host headers in `agents/claude/verifier.md` and the Copilot, Codex and OpenCode templates |
| `skills/spec/references/spec.template.md` and `plan.template.json` | Initializer’s narrative and plan templates |
| `skills/init-repo/scripts/check_verifier.py` and verifier history | Standalone read-only checker retained for compatibility in `quick`, `spec`, `ship` and `review`. Only approved Full delivery runs the reminder routinely. Only `init-repo` includes repair. |

Sync records project verifier fingerprints in `skills/init-repo/resources/verifier-history.json`. Keep released entries in order. A new template starts with one fingerprint. Each PR can append at most one entry per active template and none for retired templates. The last entry identifies the current profile and must match the committed template.

To restore an earlier verifier, restore its source and run sync against the latest history. Sync appends the restored fingerprint again when the current profile changes. If you ran sync on intermediate drafts, remove only the unreleased entries from the initializer history and run sync again. Matching uses LF line endings and the `yadl-verifier` name for both generations of project files. The native plugin keeps its own `verifier` name.

Bump `plugin.json` above the target version for any distributed change. Use a patch for corrections, a minor release for new compatible capabilities and a major release for breaking workflow contracts. Run sync and keep versions out of marketplace entries. [The CI check](./scripts/check_version.py) covers distributed directories and manifests. Documentation, maintainer tooling, tests and CI alone need no bump.

## Checks

Use simple inline links for local files and images. The tests check these paths even in literal code examples. They ignore query strings and heading fragments and do not parse reference definitions or HTML. Resolve paths from the document containing the link and keep skill links inside the same skill.

```bash
python3 scripts/sync.py --check
python3 -m unittest discover -s tests -p '*_test.py' -v
```

Pull requests to `main` run these checks on Ubuntu without a model or provider account. The required `verify (ubuntu-latest)` job also checks the package version against the PR base. To check the version locally after committing, use `python3 scripts/check_version.py origin/main`. On Windows use `python` in place of `python3`.

For changes to paths, permissions, installation or other platform-specific behavior, use **Actions → CI → Run workflow** and select the branch to test. This optional run checks generated files and runs the Python suite on Ubuntu, macOS and Windows. It exercises native behavior such as Windows directory junctions and macOS handoff permissions. Manual runs skip the PR version comparison.

## Release checklist

1. Run `./scripts/verify-release.sh` with Antigravity and Claude Code installed. It includes the checks above and strict native validation. Record CLI versions and results. The native validators run locally, outside the portable CI jobs.
2. In a disposable user profile install the release candidate locally. Check Codex for five namespaced skills and Pi for all five skills. Confirm the selected hosts discover the skills and any configured verifier profiles. Verify effective read-only search access independently.
3. Run the [workflow smoke tests](./tests/workflow_scenarios.md). Prefer the current session’s harness and model unless the user specifies another pair. Record the actual pair, any fallback reason, failures, blocked cases and untested hosts. Investigate failures before release. Broader model comparisons are optional research.

## Security reports

Follow [SECURITY.md](./SECURITY.md) and use [private reporting](https://github.com/minhio/yadl/security/advisories/new) for security issues.

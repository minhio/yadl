# Maintaining YADL

These instructions apply when editing YADL itself. Work on a feature or chore branch and use a pull request for `main`. Keep the repository root free of `AGENTS.md`, `agents.md`, `CLAUDE.md` and `rules/`. Installed workflows load on demand from `skills/`.

## User documentation

- Lead the [README](../../README.md) with one command that installs all five skills for the user's client. Quote `--skill '*'` so the shell passes the wildcard through. The CLI's `--all` also selects every client.
- Show a realistic `ship` request, one workflow diagram and short examples for `init-repo`, `spec`, `quick` and `review`. Keep the credits. Put release procedures in the [contributor guide](../../CONTRIBUTING.md).
- Check examples against the [routing rules](../../skills/ship/SKILL.md). Standard is the default for clear, reversible local work. Quick requires an explicit request. Existing plans, higher risk and stronger project requirements use Full. Preserve approval and repair limits on resume.

## Editing the package

- Keep each skill self-contained. Use relative links within the skill and test the installed files. Preserve support for Antigravity, Claude Code, Codex, Cursor, Pi, OpenCode and GitHub Copilot.
- Edit [review](../../skills/review/SKILL.md) and its references at the source. Sync generates the copies in `ship`. The [verifier rubric](../../skills/ship/references/verifier-rubric.md) supplies the shared verifier body. Preserve host-specific permissions and headers.
- Use [plugin.json](../../plugin.json) for shared metadata. For distributed changes to skills, agents, assets or manifests, bump the version above the PR base so clients refresh cached copies. Use a patch for fixes, a minor release for compatible additions and a major release for breaking contracts. Repository-only changes need no bump.
- Run `./scripts/sync.sh` after editing canonical inputs. Review generated manifests, profiles, templates and verifier history. Keep versions out of marketplace entries. See the [source map](../../CONTRIBUTING.md#edit-the-source-and-regenerate).

## Verification

From the repository root with Python 3.12 or newer, run the checks used by CI.

```sh
./scripts/sync.sh --check
python3 -m unittest discover -s tests -p '*_test.py' -v
```

After committing, run `python3 scripts/check_version.py origin/main`. For releases, run `./scripts/verify-release.sh` and the [live workflow scenarios](../../tests/workflow_scenarios.md) in disposable projects. The release check includes strict validation with both Antigravity and Claude Code. Report missing capabilities and skipped checks.

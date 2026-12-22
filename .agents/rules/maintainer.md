# YADL Maintainer Constitution

This file governs agent edits when `yadl/` itself is opened as the active workspace (`main` is branch-protected—always commit on a feature/chore branch and open a PR rather than pushing directly to `main`).

## Package Map
- `plugin.json`, `.claude-plugin/plugin.json`, `.cursor-plugin/plugin.json`, `package.json` (`pi`), `.claude-plugin/marketplace.json`, `.cursor-plugin/marketplace.json` — Keep `name`, `version`, `description`, `author`, `homepage` and `license` synchronized across the four manifests. Also sync `keywords` from `plugin.json` to `package.json`. Keep versions out of marketplace entries.
- `skills/{init-repo,quick,spec,ship,review}/SKILL.md` — Progressive-disclosure workflow skills shared across the seven supported harnesses (must remain self-contained when installed standalone via `npx skills add`).
- `skills/ship/references/verifier-rubric.md` — canonical verifier body, generated into `agents/claude/verifier.md` and all read-only profiles. Preserve the host headers and conditional tool restrictions.
- `scripts/sync.sh` uses `scripts/sync.py` to regenerate and check manifest metadata, reviewer profiles and the spec template. See CONTRIBUTING.md for canonical sources.
- `tests/` covers package integrity, workflows, verification plans, receipt checks and release tooling.
- `.github/` (`workflows/ci.yml`, `dependabot.yml`, `CODEOWNERS`, `ISSUE_TEMPLATE/`, `pull_request_template.md`), `SECURITY.md`, `CONTRIBUTING.md` — Public CI, supply-chain pinning, vulnerability reporting, and contributor governance.

## Canonical Verification Commands
- **Asset & Manifest Parity Check:** `./scripts/sync.sh --check` (run `./scripts/sync.sh` after editing canonical profiles, templates or `plugin.json`)
- **Workflow and package integrity suite:** `python3 -m unittest discover -s tests -p '*_test.py' -v`
- **Antigravity Strict Check:** `agy plugin validate . --strict`
- **Claude Code Strict Check:** `claude plugin validate . --strict`

## Hard Invariants
1. **On-demand workflow loading:** Never add `rules/AGENTS.md` to this plugin—keep workflow instructions inside `skills/` to limit unrelated context.
2. **True Cross-Harness Parity:** Every skill must remain self-contained across Google Antigravity, Claude Code, OpenAI Codex, Cursor, Pi, OpenCode 2.x and GitHub Copilot. Keep relative links inside the skill directory for standalone installs.
3. **Strict dual validation** — Both `agy plugin validate . --strict` and `claude plugin validate . --strict` must pass.
4. **Bump SemVer for Distributed Changes (Plugin Cache Invalidation):** Claude Code, Cursor, and Codex key local plugin caches on manifest `version` (`~/.claude/plugins/cache/<marketplace>/<plugin>/<version>/`), treating unchanged versions as a no-op on update. Whenever an update touches distributed assets (`skills/`, `agents/`, `assets/`, or manifests), bump `"version"` in `plugin.json` (`PATCH` for bugfixes/prompt/asset refinements, `MINOR` for compatible capabilities, skills, agents or harnesses, `MAJOR` for breaking workflow contracts) and run `./scripts/sync.sh` (never add `"version"` to `marketplace.json` `plugins[]`, which triggers a `claude plugin validate --strict` duplicate-version warning). Skip version bumps for repo-only changes (`README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `.github/`, `.agents/`, `scripts/sync.sh`, `tests/`).

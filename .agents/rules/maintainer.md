# YADL Maintainer Constitution

This file governs agent edits when `yadl/` itself is opened as the active workspace (`main` is branch-protected—always commit on a feature/chore branch and open a PR rather than pushing directly to `main`).

## Package Map
- `plugin.json`, `.claude-plugin/plugin.json`, `.cursor-plugin/plugin.json`, `package.json` (`pi`), `.claude-plugin/marketplace.json`, `.cursor-plugin/marketplace.json` — Multi-harness manifests & catalogs (keep `name`, `version`, `author`, and `description` synchronized).
- `skills/{init-repo,quick,spec,ship}/SKILL.md` — Progressive-disclosure workflow skills shared across all harnesses (must remain self-contained when installed standalone via `npx skills add`).
- `agents/verifier.md` — Read-only two-axis adversarial reviewer subagent (`subagent: true`, `mainAgent: false`, `readonly: true`, `tools: [read_file, grep_search, find_by_name, list_dir, Read, Grep, Glob]`, backed by `hooks/claude-hooks.json` `agent_type` gating).
- `hooks.json` (Antigravity root), `hooks/claude-hooks.json` (Claude Code & Codex `PreToolUse`), `hooks/cursor-hooks.json` (Cursor `beforeShellExecution`), `scripts/destructive-guard.sh` (4-protocol stdio guard), `extensions/pi-destructive-guard.ts` (Pi `bash` + `powershell` `tool_call` guard), and `plugins/opencode-destructive-guard.js` (OpenCode 2.x `{ id, setup }` guard) — edit canonical root files and run `./scripts/sync.sh` to propagate copies into `skills/init-repo/`.
- `scripts/sync.sh` — Syncs (or checks with `--check`) all 5 self-contained copies under `skills/init-repo/`, 3 hook template structures (`agy`, `claude`, `cursor`), and `name`/`version`/`description`/`author` (`owner`) parity across all 6 manifests and marketplace catalogs from `plugin.json`.
- `tests/` — Cross-runtime guard & package integrity test suites (`tests/guard_fixtures.json`, `tests/guard_test.py`, `tests/js_guards_test.mjs`, `tests/package_integrity_test.py`).
- `.github/` (`workflows/ci.yml`, `dependabot.yml`, `CODEOWNERS`, `ISSUE_TEMPLATE/`, `pull_request_template.md`), `SECURITY.md`, `CONTRIBUTING.md` — Public CI, supply-chain pinning, vulnerability reporting, and contributor governance.

## Canonical Verification Commands
- **Asset & Manifest Parity Check:** `./scripts/sync.sh --check` (run `./scripts/sync.sh` after editing canonical guards, templates, or `plugin.json`)
- **Cross-Runtime Guard & Package Integrity Suite:** `python3 tests/package_integrity_test.py && python3 tests/guard_test.py && node tests/js_guards_test.mjs`
- **Antigravity Strict Check:** `agy plugin validate . --strict`
- **Claude Code Strict Check:** `claude plugin validate . --strict`
- **4-Protocol Hook Smoke Test (Antigravity, Claude Code, OpenAI Codex, Cursor):**
  ```bash
  ./scripts/destructive-guard.sh <<< '{"hookEventName":"PreToolUse","toolCall":{"name":"run_command","args":{"CommandLine":"git push --force origin main"}}}'
  ./scripts/destructive-guard.sh <<< '{"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"git push --force origin main"}}'
  ./scripts/destructive-guard.sh <<< '{"hook_event_name":"PreToolUse","model":"gpt-5-codex","turn_id":"t1","tool_name":"Bash","tool_input":{"command":"git reset --hard"}}'
  ./scripts/destructive-guard.sh <<< '{"hook_event_name":"beforeShellExecution","command":"git push --force origin main","cwd":"."}'
  ```

## Hard Invariants
1. **Zero Idle Token Cost:** Never add `rules/AGENTS.md` to this plugin—keep workflow instructions inside `skills/` so installed users pay zero always-on rule tokens in unrelated chats.
2. **True Cross-Harness Parity:** Every skill must remain self-contained across Google Antigravity, Claude Code, OpenAI Codex, Cursor, Pi, OpenCode 2.x, GitHub Copilot, and `npx skills add` targets without broken relative paths outside each skill directory, and pre-execution safety guards must enforce identical command tiers across all 6 hook-capable runtimes (Antigravity, Claude Code, Codex, Cursor, Pi, and OpenCode 2.x).
3. **Strict Dual-Validator Gate:** Do not place `hooks/hooks.json` (unprefixed) alongside root `hooks.json`—use `hooks/claude-hooks.json` referenced from `.claude-plugin/plugin.json` so both `agy plugin validate . --strict` and `claude plugin validate . --strict` pass with zero warnings.
4. **Bump SemVer for Distributed Changes (Plugin Cache Invalidation):** Claude Code, Cursor, and Codex key local plugin caches on manifest `version` (`~/.claude/plugins/cache/<marketplace>/<plugin>/<version>/`), treating unchanged versions as a no-op on update. Whenever an update touches distributed assets (`skills/`, `agents/`, `hooks.json`, `hooks/`, `scripts/destructive-guard.sh`, `extensions/`, `plugins/`, `assets/`, or manifests), bump `"version"` in `plugin.json` (`PATCH` for bugfixes/prompt/guard/asset refinements, `MINOR` for new skills/agents/hooks/harnesses, `MAJOR` for breaking workflow contracts) and run `./scripts/sync.sh` (never add `"version"` to `marketplace.json` `plugins[]`, which triggers a `claude plugin validate --strict` duplicate-version warning). Skip version bumps for repo-only changes (`README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `.github/`, `.agents/`, `scripts/sync.sh`, `tests/`).

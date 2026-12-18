# Security Policy

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `1.x` (`main`) | Yes |
| `< 1.0.0` | No |

## Reporting a Vulnerability

**Do not report security vulnerabilities or destructive-guard bypasses in public GitHub issues, discussions, or pull requests.**

Please report vulnerabilities privately through **[GitHub Private Vulnerability Reporting](https://github.com/minhio/yadl/security/advisories/new)**.

Include as much of the following as possible so the issue can be reproduced and patched quickly:
1. Affected component (`scripts/destructive-guard.sh`, `extensions/pi-destructive-guard.ts`, `plugins/opencode-destructive-guard.js`, `agents/verifier.md`, or a specific harness manifest/template).
2. Target harness and version (Google Antigravity, Claude Code, OpenAI Codex, Cursor, Pi, or OpenCode 2.x).
3. Minimal reproduction payload or command string, expected decision (`deny` / `ask` / `force_ask`), and observed output.

Reports are triaged on a best-effort basis (typically within 72 hours). Once a fix and regression fixture (`tests/guard_fixtures.json`) are ready, we will coordinate disclosure through the GitHub Security Advisory.

## Threat Model & Scope Boundaries

`yadl` ships pre-execution command hooks and read-only subagent definitions across six AI coding harnesses:

- **Defense-in-Depth Guardrail, Not an OS Sandbox:** The destructive-command guards (`scripts/destructive-guard.sh`, `extensions/pi-destructive-guard.ts`, and `plugins/opencode-destructive-guard.js`) are deterministic static filters designed to prevent accidental high-blast-radius agent mistakes (recursive `/` or `$HOME` deletion, force-pushes to `main`/`master`, unconfirmed `git reset --hard`, destructive database resets, and unconfirmed production deploys). They do **not** replace OS-level sandboxing, container isolation, IAM least privilege, or remote GitHub branch protection rules when executing untrusted code or untrusted prompts.
- **No Auto-Allow Bypass:** On allowed commands, `scripts/destructive-guard.sh` emits empty output (`""`), leaving the host harness's native user permission and sandbox prompts intact.
- **POSIX `sh` + `python3` Runtime Prerequisite (Stdio Guard):** `scripts/destructive-guard.sh` requires POSIX `sh` and `python3` in `PATH` (macOS, Linux, WSL, or Windows with Git Bash + Python 3) to parse JSON payloads and tokenize shell commands. When `python3` is absent, it logs a warning to `stderr` and exits `0` rather than bricking the shell tool.
- **Harness-Specific Read-Only Verifier Caveats:**
  - **Google Antigravity, Claude Code & GitHub Copilot:** `verifier` restricts tool declarations to read-only file/search tools, backed by runtime `PreToolUse` `agent_type` gating on Claude Code (`hooks/claude-hooks.json`).
  - **OpenCode 2.x:** `.opencode/agents/verifier.md` uses OpenCode 2.x `permissions:` rules to deny `edit` and `shell`.
  - **OpenAI Codex:** `codex plugin add` loads `hooks/claude-hooks.json` for command safety; when initialized via `init-repo` Self-Contained mode, `.codex/agents/verifier.toml` disables `shell_tool` and `request_permissions_tool` and `.codex/hooks.json` denies mutating tools when `agent_type == "verifier"`, while custom roles otherwise inherit the parent session sandbox—use `codex exec -s read-only` when OS-enforced read-only isolation is required.

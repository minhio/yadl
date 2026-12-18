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

## Scope and prerequisites

Command guards are static filters for accidental destructive operations. Use operating-system isolation, least privilege and remote branch protection for enforcement. Keep the host's own permission controls active.

- The POSIX launcher needs `sh`, `python3` and the adjacent `destructive-guard.py` file. Missing Python produces a warning and skips the check. Native Windows Antigravity projects have a separate direct Python template for cmd.exe. Confirm discovery and test the actual command after installation.
- Allowed commands emit empty stdout for Antigravity, Claude Code and Codex, and `{}` for Cursor. Normal host permission checks still apply.
- Review new and changed Codex hooks using `/hooks` or Settings → Hooks. An installed hook can remain inactive pending trust. Confirmation-tier denials require a manual decision outside the retry loop. See [Codex hooks](https://developers.openai.com/codex/hooks/).

## Reviewer capabilities

All profiles use [one rubric](./skills/ship/references/verifier-rubric.md). Confirm read and search access, the complete diff and a read-only execution environment before accepting a receipt.

- Antigravity, Claude Code and Copilot profiles declare read/search tools. Additional checks on matched tool events apply when a host provides verifier identity.
- The OpenCode profile denies shell and edit actions. Use the built-in Explore reader as a fallback.
- The Codex role disables shell and permission requests. [Subagents inherit parent permissions](https://developers.openai.com/codex/subagents/). If a role cannot independently search unchanged files or lacks isolation, use a separate restricted reader such as `codex exec -s read-only` with only the required tools. Otherwise mark review BLOCKED.

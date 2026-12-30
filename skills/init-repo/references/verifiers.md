# Verifier setup

Standard needs a fresh read-only reader that can search symbols, read unchanged files through Git and run the trusted ship inspector in the checkout. A reader limited to file reads and search cannot complete Standard. Dedicated profiles carry the two-axis rubric for Full. Profile maintenance is optional. Respect the selected operation and the preservation rules in [init-repo](../SKILL.md).

## Inspect or maintain a verifier

Work from the project root, one selected host at a time. Global skills can use a project verifier. Limit profile changes to the selected host’s project-local YADL verifier files. Leave global profiles, plugin profiles and system services unchanged. Antigravity and Pi ship no project verifier template and default to their read-only fallbacks.

1. Inventory project, plugin and global reviewers, including custom agents. Respect opt-outs, disabled profiles and project preferences. Never infer ownership or suitability from a name. Reuse a compatible existing reviewer unless the user requests a separate YADL agent.
2. Check existing project files with the [profile helper](../scripts/refresh_verifier.py) before deciding to reuse or install. Run `python3 "<installed init-repo>/scripts/refresh_verifier.py" codex` with the selected host ID. Check the original `verifier` filename too by adding `--legacy`. During inspection, report the preview and stop without writing.
3. Leave current, customized, linked, disabled or conflicting profiles alone. If both files are YADL copies, report the duplicate and skip both. The helper matches the whole file against [known templates](../resources/verifier-history.json). If it cannot run or write, report the pending action and reason. Never substitute a manual overwrite.
   - **Requested refresh or repair** — For a single `outdated` result, rerun the same command with `--apply` to refresh in place. Keep the path and agent name. Run the preview again to confirm `current`.
   - **Explicit repair only** — For a single `retired` result, use `--apply` to remove the retired Antigravity profile. Otherwise preserve it.
4. Install a missing verifier only when explicitly requested and allowed. Copy the template to its `yadl-verifier` path, creating missing parents. A fallback reader does not count as a registration. Preserve unrelated `verifier` files. Never duplicate an existing YADL registration, overwrite an occupied name or install a missing agent during a refresh-only request.
5. Check discovery and read-only search capabilities where available. Report restricted paths, reload needs, undiscovered profiles and the fallback. Never grant trust or expand permissions.

- **Antigravity** (`antigravity`) — Unless the project already provides a shell-free (`no run_command`) custom verifier with confirmed read-only file and repository search access, use the built-in `research` subagent with Terminal Sandbox (`--sandbox`) enabled and the rubric from `ship`, confirming effective read-only workspace access and working repository search (in Antigravity CLI 1.6.1 runtime checks, custom Markdown agents only received `read_file` because `grep_search`, `find_by_name` and `list_dir` were deprecated no-ops). If Terminal Sandbox is disabled for `research` or read-only search access cannot be established, review reports BLOCKED. During repair, `refresh_verifier.py antigravity` (and `--legacy`) with `--apply` removes a single unmodified retired YADL profile at `.agents/agents/yadl-verifier.md` or `.agents/agents/verifier.md` and skips duplicate, unreadable-sibling or self-aliased copies.
- **Claude Code** (`claude-code`) — Install the [verifier](../resources/claude-verifier.template.md) at `.claude/agents/yadl-verifier.md`.
- **Codex** (`codex`) — Install the [role](../resources/codex-verifier.template.toml) at `.codex/agents/yadl-verifier.toml`.
- **Cursor** (`cursor`) — Install the [verifier](../resources/claude-verifier.template.md) at `.cursor/agents/yadl-verifier.md`.
- **OpenCode 2.x** (`opencode`) — Install the [profile](../resources/opencode-verifier.template.md) at `.opencode/agents/yadl-verifier.md`.
- **Pi** — Use a separate read-only CLI session with the rubric from `ship`.
- **GitHub Copilot** (`github-copilot`) — Install the [profile](../resources/copilot-verifier.agent.template.md) at `.github/agents/yadl-verifier.agent.md`.

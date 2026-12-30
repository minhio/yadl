<img src="./assets/logo.svg" alt="YADL logo" width="64" height="64" />

# YADL — Yet Another Dev Loop

[![CI](https://github.com/minhio/yadl/actions/workflows/ci.yml/badge.svg)](https://github.com/minhio/yadl/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

YADL helps your coding assistant turn a request into a tested, independently reviewed change. You get a local diff, test results and review findings, or a clear explanation of what blocked delivery.

## Install

With Git, Node.js and npm installed, run this from your project root to install **all five skills** for Codex. Before reinstalling, back up any edits inside the installed skill folders.

```sh
npx skills add minhio/yadl -a codex --skill '*'
```

For another client, replace `codex` with `claude-code`, `cursor`, `github-copilot`, `opencode`, `pi`, `antigravity` or `antigravity-cli`. Add `-g` for a user-wide install. Start a fresh session after installation.

## Use YADL

**Start with [`ship`](./skills/ship/SKILL.md)** for a feature or bug fix. Describe the behavior you want and what must keep working. Project setup with `init-repo` is optional.

> Use ship to fix the report so a count of zero displays as 0. Keep missing counts blank and leave the CSV export unchanged.

| Goal | Example prompt |
| --- | --- |
| Inspect a project | “Use [`init-repo`](./skills/init-repo/SKILL.md) to check how to run tests and flag missing setup. Leave files unchanged.” |
| Plan a change | “Use [`spec`](./skills/spec/SKILL.md) to draft a migration plan with rollback steps. Wait for my approval.” |
| Make a tiny fix | “Use [`quick`](./skills/quick/SKILL.md) to fix the typo in the report heading and run the checks.” |
| Get a read-only review | “Use [`review`](./skills/review/SKILL.md) to check my local changes for regressions and missing tests.” |

## How `ship` works

```mermaid
flowchart TD
    Request["Describe the change"] -->|Clear and reversible| Standard["Standard · Check current behavior"]
    Request -->|Existing plan or higher risk| Full["Full · Confirm scope and approval"]
    Standard --> Build["Write tests and implement"]
    Full --> Build
    Build --> Check["Project checks and independent review"]
    Check -->|Pass| Done["Local diff and results"]
    Check -->|Repair allowed| Build
    Check -->|Blocked| Stop["Pause and explain why"]
```

**[Standard](./skills/ship/references/standard.md)** is the default for clear, reversible work in one checkout. YADL checks affected callers, runs the project tests and asks a fresh reviewer to look for regressions. If a check or review fails, Standard allows one repair followed by fresh checks and review.

**[Full](./skills/ship/full.md)** applies to existing plans and higher-risk changes such as permissions, migrations, dependencies and public APIs. It requires your approval and adds independent verification. Ask `spec` for a draft, then approve the revision you want to ship.

> Use ship to implement revision 2 of `specs/014-exports/spec.md`.

YADL leaves changes uncommitted unless you ask. To [resume interrupted work](./skills/ship/references/standard-recovery.md), keep the original checkout and the private handoff details. Restarting preserves the repair limit.

## Reviewer permissions

Shipping needs Python 3.12 or newer, a working project test command, private POSIX storage outside Git (by default `~/.yadl/`) and an independent reviewer with read-only search. Standard also requires the reviewer to run YADL’s inspection script with read-only permissions. A tracked submodule blocks verification.

<details>
<summary>Client-specific checks</summary>

- [Codex skills](https://learn.chatgpt.com/docs/build-skills) can use a separate `codex exec -s read-only` session. [Subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents) inherit their parent's permissions.
- Claude Explore starts without `CLAUDE.md` and retains Bash and MCP tools under parent permissions, so confirm non-mutating access.
- Antigravity requires Terminal Sandbox (`--sandbox` or Sandbox Mode) for `research`. Confirm effective read-only workspace access and working repository search or stop with `BLOCKED`.

See [reviewer selection](./skills/ship/references/review-brief.md) and [optional verifier setup](./skills/init-repo/references/verifiers.md).

</details>

[Contributing](./CONTRIBUTING.md) · [Security](./SECURITY.md) · [MIT license](./LICENSE)

## Credits & Inspiration

- **Planning and delivery** draw on [GitHub Spec Kit](https://github.com/github/spec-kit), [AWS AI-DLC](https://github.com/awslabs/aidlc-workflows) and [OpenSpec](https://github.com/Fission-AI/OpenSpec).
- **Project setup, testing and review** draw on [Matt Pocock’s skills](https://github.com/mattpocock/skills), [Lauren Tan’s pstack](https://github.com/cursor/plugins/tree/main/pstack) and [Garry Tan’s gstack](https://github.com/garrytan/gstack).
- **Debugging and verification** draw on [Jesse Vincent’s Superpowers](https://github.com/obra/superpowers), [TÂCHES’ Get Shit Done](https://github.com/gsd-build/get-shit-done) and [Trail of Bits’ skills](https://github.com/trailofbits/skills).
- **Architecture and decision records** follow [Aleksey Kladov’s ARCHITECTURE.md](https://matklad.github.io/2021/02/06/ARCHITECTURE.md.html) and [MADR](https://adr.github.io/madr/).
- **Skill loading and independent review** draw on guidance from Anthropic, OpenAI and Google Antigravity.

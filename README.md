<img src="./assets/logo.svg" alt="YADL logo" width="64" height="64" />

# YADL (`yadl`) — Yet Another Dev Loop

[![CI](https://github.com/minhio/yadl/actions/workflows/ci.yml/badge.svg)](https://github.com/minhio/yadl/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

YADL gives coding assistants five skills for planning, implementing and reviewing changes.

**Start with [`ship`](./skills/ship/SKILL.md) for a local feature or fix.** Standard is the default for clear, reversible work in one checkout. Describe the behavior you want and what must keep working. YADL tests the change and asks a fresh reader to look for regressions. You get a verified local diff or a specific reason delivery stopped.

[Install](#installation) · [Try a feature](#ship-a-local-feature) · [Choose a skill](#choose-a-skill) · [Upgrade from 0.5.6](#upgrading-from-056) · [Resume](#resume-interrupted-work) · [Supported clients](#supported-clients)

## Installation

Already installed YADL? [Back up local changes before updating or reinstalling](#updating-skills-and-verifiers).

With Git, Node.js and npm installed, run the following command from your project. Replace `codex` with your [client name](#supported-clients). The standalone `ship` skill includes both Standard and Full delivery.

```sh
npx skills add minhio/yadl -a codex --skill ship
```

Omit `--skill ship` to select other skills, including `spec` for drafting formal plans. Add `-g` for a user-wide install. To test a particular checkout, replace `minhio/yadl` with its absolute path.

Choose one installation method per client. Start a fresh session and check that the assistant loads `ship/SKILL.md`. See [Codex skills](https://learn.chatgpt.com/docs/build-skills) and [Claude Code skills](https://code.claude.com/docs/en/skills).

### Shipping prerequisites

Use Python 3.12 or newer, a Git checkout with a complete inventory, a working project verification command and a fresh independent reader with [read-only search](#reviewer-permissions). Even a clean indexed submodule blocks working capture. Use plain files or an external installation for vendored tools.

On a trusted development machine, shipping also needs durable private POSIX storage outside repositories. In a sandbox, give the coordinator write access to `~/.yadl/` or just `~/.yadl/standard/` for ordinary work. Create the private directory first if the sandbox requires it. Keep the same access on restart. Home and store ownership are checked even when parent ownership is masked. Readers need no store access.

## Ship a local feature

For example, in a project with a local exporter and a wrapper, ask the assistant to do this.

> Use ship to add a keyword-only option to skip rows with missing counts in our internal export and its wrapper. Keep all rows by default. Keep zero counts, duplicates, order and the existing file format. Leave the changes uncommitted.

[Standard delivery](./skills/ship/references/standard.md) can span several components. You can start without running `init-repo`, writing a spec or installing a dedicated verifier. Existing plans, project rules and [Full delivery requirements](#when-work-needs-full-delivery) take precedence.

1. The assistant checks all callers, summarizes the behavior in chat and runs the baseline. For counts `[0, missing, 0]` the new option should keep both zeroes.
2. It demonstrates the missing behavior at both entry points, implements the change and runs the full project checks on the exact candidate. UI changes also need [live checks](./skills/ship/references/browser-qa.md).
3. One independent reader inspects the change, tests and unchanged callers. One recorded repair is available, followed by complete verification and fresh review.
4. The assistant checks that the evidence still matches the checkout and returns the local diff, test results, review and limitations. Commits need permission. Publishing is separate.

If a caller turns out to be external, work pauses for a decision about the contract. If a required check or reader is unavailable, delivery is **BLOCKED**. If review still finds a blocking issue after the repair, YADL preserves the work and stops without clearing it for delivery.

## Choose a skill

| What you need | Example request |
| --- | --- |
| [ship](./skills/ship/SKILL.md) · implement and verify | “Ship this change and keep the current defaults.” |
| [quick](./skills/quick/SKILL.md) · tiny fix by explicit request | “Use quick to correct the label typo and run our checks.” |
| [spec](./skills/spec/SKILL.md) · resolve a decision | “Use spec to identify which exports the retention rule covers. Reply here only.” |
| [review](./skills/review/SKILL.md) · read-only feedback | “Review my working changes against main for regressions.” |
| [init-repo](./skills/init-repo/SKILL.md) · optional setup | “Use init-repo to inspect readiness without editing anything.” |

```mermaid
flowchart TD
    Work["Implementation request"] --> Prior{"Existing plan or interrupted work?"}
    Prior -- Yes --> Resume["Check original approval, evidence and limits"]
    Prior -- No --> Risk{"Full required?"}
    Risk -- Yes --> Full["Check plan and approval before work"]
    Risk -- No --> Choice{"Explicit quick request?"}
    Choice -- No --> Standard["Standard · test, build and verify"]
    Choice -- Yes --> Eligibility{"Meets every quick condition?"}
    Eligibility -- Yes --> Quick["Fix and verify"]
    Eligibility -- No --> Stop["Stop and explain next choice"]
    Quick -. Scope grows .-> Stop
```

**Quick** covers small, reversible fixes in up to two ordinary files including tests, with narrow exceptions for incidental README and `.env.example` updates and uniform mechanical edits. It stops if the request outgrows its limits. You choose whether to continue with `ship` or request planning.

**Review** returns `CLEAR`, `REPAIR` or `BLOCKED` with evidence and limits. It leaves files untouched and cannot clear delivery. Ask for “a structured Standard report” for [`risk-v1` JSON](./skills/review/references/report.md). Full delivery, higher review levels and manual or external inspection use structured reports.

**Setup** adds only missing project guidance by default. Existing commands, rules and profiles stay in place. Request [templates, project copies, architecture notes or knowledge indexing](./skills/init-repo/references/setup.md) separately. For example, “Use init-repo to add local planning templates and keep our existing test command.”

## Upgrading from 0.5.6

In [YADL 1.5.3](./plugin.json), `ship` can start a new local change directly when it meets the [Standard routing rules](./skills/ship/SKILL.md). The intervening 1.x versions were development builds. All five skill names stay the same.

1. **Finish active work with its original tools.** Keep the checkout, approval, private records and remaining repair allowance together. If work is paused, [resume it](#resume-interrupted-work) before replacing vendored skills.
2. **Back up local changes, then update the installed skills together.** Follow the [instructions for your installation](#updating-skills-and-verifiers). Project guidance outside installed skill directories, verifier profiles and archived plans need no migration.
3. **Check project policy.** The 0.x template for `AGENTS.md` required a spec and two-axis review for non-trivial changes. If your project still has that rule, those changes use Full until the project owner revises it. A matching draft also stays with Full and needs approval before implementation.

For automation that consumes [`risk-v1` JSON](./skills/review/references/report.md), explicitly request a structured report. A standalone `review` now defaults to a concise verdict. Full delivery continues to require structured review.

## Resume interrupted work

Keep the original checkout, tools and private handoff. For Standard keep the latest digest separately from the record. Ask “Resume the same task with this private locator and digest. Check the evidence first.” The [recovery guide](./skills/ship/references/standard-recovery.md) explains what can continue. A restart preserves repair limits. Missing proof or unexplained changes block reuse.

The private record may contain sensitive logs. Keep it out of Git. It cannot restore lost source. [Full handoffs](./skills/ship/references/recovery-protocol.md#private-handoffs) use `~/.yadl/handoffs/`. Never migrate active approvals by copying evidence between workflows.

## When work needs Full delivery

Use [the routing rules](./skills/ship/SKILL.md) for changes to permissions, sensitive data, schema, public contracts, dependencies, integrations, architecture or coordinated rollout. Existing formal plans, required specialists and stronger recovery requirements also keep their original safeguards. Ask for a draft separately when one is needed.

<details>
<summary>Draft, approve and deliver a formal change</summary>

1. “Use spec to draft a migration plan for saved exports. Include rollback and checks for both retention periods.” Review `spec.md` and `plan.json` together. A compact draft and an expanded plan both require approval.
2. After resolving open decisions, name the current revision and scope. For example, “Ship Bolt 1 of specs/014-exports/spec.md revision 2.” A Bolt is an independently deliverable slice. Material changes require renewed approval.
3. [Full delivery](./skills/ship/full.md) checks approval before project execution or edits. It uses the [plan runner](./skills/ship/references/run-plan.md), a two-axis verifier and fresh structured review with coverage based on actual risk and approved minimums. Host-native test results or an external inventory alone cannot satisfy `check_decision.py` and the final `backlog.py` comparison.
4. The [delivery checklist](./skills/ship/references/delivery-checklist.md) keeps partial work active. After cumulative verification of the final Bolt, `ship` sets its status to `Shipped` and archives the plan, associated files and any outstanding deferrals locally.

```mermaid
flowchart TD
    Approval["Current revision and scope approved"] --> Check["Build and verify"]
    Check -- Pass --> Review{"Independent two-axis verifier"}
    Review -- PASS --> Team["Choose reviewers by risk and minimum"]
    Team --> Triage{"Assess findings"}
    Triage -- Repair within budget --> Repair["Repair and recheck"]
    Review -- FAIL within budget --> Repair
    Repair --> Check
    Triage -- Clear --> Complete["Check delivery and hand off"]
    Review -- Blocked or exhausted --> Pause["Preserve evidence and stop"]
    Triage -- Unresolved at limit --> Pause
```

Full pauses after three verifier failures or three review rounds with blockers remaining. The limits are independent. [Feedback and recovery](./skills/ship/references/feedback.md) cover later findings and requests to extend a limit.

</details>

## Reviewer permissions

A fresh reader must be able to search symbols, open unchanged callers and inspect the complete target without write access. Verify inherited tools and actual permissions. Missing isolation or search means **BLOCKED**. A dedicated profile is optional. Full can give a restricted reader the [same rubric](./skills/ship/references/verifier-rubric.md). See [reviewer selection](./skills/ship/references/review-brief.md) for host-specific checks.

- The Codex role [inherits its parent sandbox](https://learn.chatgpt.com/docs/agent-configuration/subagents). A separate `codex exec -s read-only` session can provide isolation.
- Claude Explore omits `CLAUDE.md` at startup and retains `Bash` and MCP tools under parent session permissions, so confirm non-mutating access first.
- Antigravity requires Terminal Sandbox (`--sandbox` or Sandbox Mode) for `research`. Confirm effective read-only workspace access and working repository search or stop with **BLOCKED**. See [custom verifier limits](./skills/init-repo/references/verifiers.md).

## Supported clients

The [CLI target](https://github.com/vercel-labs/skills/blob/main/docs/agents.md) selects the client. The project verifier column shows where `init-repo` can install a dedicated profile on request.

| Harness | Skills CLI target | Project verifier via `init-repo` | Read-only fallback | Optional native install |
| --- | --- | --- | --- | --- |
| Google Antigravity | `antigravity` (IDE), `antigravity-cli` (CLI) | No | Built-in `research` (sandboxed) | Plugin, skills only |
| Claude Code | `claude-code` | Yes | Claude Explore | Plugin with verifier |
| OpenAI Codex | `codex` | Yes | Separate Codex CLI session | Marketplace, skills only |
| Cursor | `cursor` | Yes | Restricted reader | Plugin with verifier, discovery unverified |
| Pi | `pi` | No | Separate Pi CLI session | Pi package, skills only |
| OpenCode 2.x | `opencode` | Yes | `@explore` | — |
| GitHub Copilot | `github-copilot` | Yes | Restricted reader | — |

## Updating skills and verifiers

> [!WARNING]
> **Before updating or reinstalling, copy edited and untracked files from the installed skill directories to a separate location.** Skills CLI 1.12.2 can overwrite edits and delete extra files without prompting. Keep project rules outside those directories, for example in your project's `AGENTS.md`.

Finish active deliveries with their original tools. If you installed from `minhio/yadl`, choose the matching commands below. Skills CLI 1.12.2 returns exit code `1` when `check` finds updates. Review its output before running [`update`](https://github.com/vercel-labs/skills/blob/main/docs/commands.md#skills-update).

**Project install** — Run from the project root.

```sh
npx skills check -p --source minhio/yadl
npx skills update -p --source minhio/yadl
```

**User-wide install**

```sh
npx skills check -g --source minhio/yadl
npx skills update -g --source minhio/yadl
```

**Local-path install** — Skills CLI 1.12.2 skips local paths during `skills update`. Check out the desired revision in your local YADL clone. From the original project, repeat [`npx skills add`](#installation) with the clone's absolute path, the same client and skill selection, and `-g` only for a user-wide install.

After updating, review the installed files and start a fresh session. For a Git-tracked project install, keep all skill changes, including new files and `skills-lock.json`, in one dedicated commit so you can revert the upgrade in one step.

**Optional verifier refresh** — Ask “Use init-repo to refresh only the existing YADL project verifier.” [Verifier setup](./skills/init-repo/references/verifiers.md) preserves customized or duplicate profiles. Only explicit repair can remove a retired Antigravity profile. Only approved Full delivery routinely checks for outdated profiles. Ordinary work never edits them.

<details>
<summary>Native installs and team sharing</summary>

Choose a native install if you prefer managing YADL through your client's package manager or want a bundled verifier where available. All native packages include the same five skills.

#### Google Antigravity (`agy`)

```bash
# Install from a local clone
git clone https://github.com/minhio/yadl.git
agy plugin install ./yadl

# Or clone directly into your global Antigravity plugins folder
git clone https://github.com/minhio/yadl.git ~/.gemini/config/plugins/yadl
```

#### Pi (`pi.dev`)

```bash
pi install git:github.com/minhio/yadl
```

#### Claude Code, OpenAI Codex and Cursor

In [Claude Code](https://code.claude.com/docs/en/plugins/install), run `/plugin install yadl --marketplace minhio/yadl` or use the two-step installation.

```text
/plugin marketplace add minhio/yadl
/plugin install yadl@yadl-marketplace
```

For Codex, run these commands in a terminal.

```bash
codex plugin marketplace add minhio/yadl
codex plugin add yadl@yadl-marketplace
```

Check `codex plugin list --marketplace yadl-marketplace` and confirm that `yadl:init-repo`, `yadl:quick`, `yadl:spec`, `yadl:ship` and `yadl:review` appear in a fresh session.

**Cursor** — Import `https://github.com/minhio/yadl` as a marketplace in the IDE or run `agent plugin marketplace add https://github.com/minhio/yadl` in the CLI. Then select `yadl` from the [catalog](./.cursor-plugin/marketplace.json). Native marketplace discovery remains unverified. Check that the five skills and verifier appear in your client.

#### Team and monorepo sharing (Antigravity)

For full shipping, vendor plain files into `tools/yadl` or install outside the repository. An indexed submodule works for plugin discovery but blocks shipping. For the vendored layout, commit the following `.agents/plugins.json`. Each `entries[].path` is scanned one level deep.

```json
{
  "entries": [
    {
      "path": "tools",
      "include_only": ["yadl"]
    }
  ]
}
```

</details>

## Contributing

Read the [maintainer rules](./.agents/rules/maintainer.md), [contributor guide](./CONTRIBUTING.md) and [security policy](./SECURITY.md). Run the [release gate](./scripts/verify-release.sh) and [live smoke tests](./tests/workflow_scenarios.md) before release.

## Credits & Inspiration

- **Planning and delivery** draw on [GitHub Spec Kit](https://github.com/github/spec-kit), [AWS AI-DLC](https://github.com/awslabs/aidlc-workflows) and [OpenSpec](https://github.com/Fission-AI/OpenSpec).
- **Project setup, testing and review** draw on [Matt Pocock’s skills](https://github.com/mattpocock/skills), [Lauren Tan’s pstack](https://github.com/cursor/plugins/tree/main/pstack) and [Garry Tan’s gstack](https://github.com/garrytan/gstack).
- **Debugging and verification** draw on [Jesse Vincent’s Superpowers](https://github.com/obra/superpowers), [TÂCHES’ Get Shit Done](https://github.com/gsd-build/get-shit-done) and [Trail of Bits’ skills](https://github.com/trailofbits/skills).
- **Architecture and decision records** follow [Aleksey Kladov’s ARCHITECTURE.md](https://matklad.github.io/2021/02/06/ARCHITECTURE.md.html) and [MADR](https://adr.github.io/madr/).
- **Skill loading and independent review** draw on guidance from Anthropic, OpenAI and Google Antigravity.

<img src="./assets/logo.svg" alt="YADL logo" width="64" height="64" />

# YADL (`yadl`) — Yet Another Dev Loop

[![CI](https://github.com/minhio/yadl/actions/workflows/ci.yml/badge.svg)](https://github.com/minhio/yadl/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

YADL is a set of five skills for coding assistants. It helps teams choose how much planning a change needs, connect requirements to tests and review the result before delivery.

**0.x maintenance** · [Current version](./plugin.json) · [Install](#installation) · [Walkthrough](#end-to-end-walkthrough) · [Reviewer permissions](#reviewer-permissions)

| Skill | Use it for | Expected result |
| --- | --- | --- |
| [init-repo](./skills/init-repo/SKILL.md) | Inspect, initialize or repair a project | Preserved project settings, verification commands, architecture notes and templates |
| [quick](./skills/quick/SKILL.md) | Small, reversible fixes or uniform mechanical edits | A verified diff or a planning prompt if scope grows |
| [spec](./skills/spec/SKILL.md) | Features, contract changes and larger fixes | Open questions in chat or a draft with a test or live check for every acceptance criterion |
| [ship](./skills/ship/SKILL.md) | An approved plan or one independently deliverable slice (a **Bolt**) | Verified work, independent review and a local handoff |
| [review](./skills/review/SKILL.md) | A working diff, branch, commit range or follow-up | Prioritized findings with citations, coverage and lesson proposals |

## Workflow

```mermaid
flowchart TD
    Init["init-repo"] -.-> Eligibility{"Meets every quick condition?"}
    Eligibility -- Yes --> Quick["quick · reproduce, edit and verify"]
    Quick -. Scope grows .-> Stop["Stop edits and offer a spec prompt in chat"]
    Eligibility -- No --> Stop
    Stop -- Planning requested --> Plan["spec · resolve decisions and draft criteria"]
    Plan --> Approval["Approve the revision and scope"]
    Approval --> Preflight{"Can this checkout complete delivery?"}
    Preflight -- No --> Pause
    Preflight -- Yes --> Split{"Independently deliverable slices?"}
    Split -- Yes --> Bolt["One approved Bolt per session"]
    Split -- No --> Build["Single checkout or isolated worktrees"]
    Bolt --> Check["Verify, test UI and update project memory"]
    Build --> Check
    Check --> Review{"Independent two-axis verifier"}
    Review -- FAIL with attempts left --> Repair["Repair the defect"]
    Review -- FAIL at limit --> Pause
    Repair --> Check
    Review -- Blocked or inconclusive --> Pause["Checkpoint and report outstanding work"]
    Review -- PASS --> Team["Choose fresh reviewers by risk and approved minimum"]
    Team --> Triage{"Triage findings and verifier observations"}
    Triage -- Repair within budget --> Repair
    Triage -- Escalate --> Pause
    Triage -- Clear --> Complete{"All Bolts complete?"}
    Complete -- Yes --> Archive["Archive and check links"]
    Complete -- No --> Active["Keep active and record next Bolt"]
    Active --> Gate["Final verification and local handoff"]
    Archive --> Gate
    Quick -- Checks pass --> Handoff["Requested delivery"]
```

Name the skill explicitly when the workflow matters. Choose the lightest path that covers the risk.

| Path | Use it when | What to expect |
| --- | --- | --- |
| `quick` | A small fix or uniform mechanical edit preserves contracts | Verify the diff directly |
| `spec` → `ship` with a compact plan | One reviewable change needs explicit acceptance criteria | Record the outcome, scope, checks, files and handoff |
| `spec` → `ship` with a full plan | Architecture, migration, staged rollout or separate deliveries need coordination | Add relevant decisions, dependencies and a delivery plan |

Both planning paths require approval, evidence and independent review. The plugin omits always-on project rules. Hosts can include skill names, locations and descriptions in context before loading full instructions. See [Codex skills](https://learn.chatgpt.com/docs/build-skills) and [Claude Code skills](https://code.claude.com/docs/en/skills).

## Installation

**Start with the Skills CLI.** It installs all five skills, their templates, verification scripts and review rubric. Choose one installation method per client.

Codex with a restricted read-only verifier is the reference workflow for 0.x. In v0.5.6 checks, the CLI installed all five skills for all seven clients below. Before shipping, confirm your independent reviewer can [search the repository without write access](#reviewer-permissions).

### Skills CLI

Install Git and Node.js with npm and npx. Use Python 3.12 or newer for the bundled verification scripts. Check [shipping prerequisites](#shipping-prerequisites) separately.

Replace `codex` with your [CLI target](https://github.com/vercel-labs/skills/blob/main/docs/agents.md) from the table below. Run one command and **select all five skills** when prompted.

```bash
# Install globally for your projects
npx skills add minhio/yadl -a codex -g

# Or install in this project and record the selection in skills-lock.json
npx skills add minhio/yadl -a codex
```

The CLI installs skills only. For reviewer setup, ask [`init-repo` to initialize or repair the project](#1-prepare-the-project). It reuses an existing project, plugin or global verifier. If one is missing and permissions allow, it adds a project profile even when skills are global.

| Harness | Skills CLI target | Project verifier via `init-repo` | Read-only fallback | Optional native install |
| --- | --- | --- | --- | --- |
| Google Antigravity | `antigravity` (IDE), `antigravity-cli` (CLI) | No | Built-in `research` (sandboxed) | Plugin, skills only |
| Claude Code | `claude-code` | Yes | Claude Explore | Plugin with verifier |
| OpenAI Codex | `codex` | Yes | Separate Codex CLI session | Marketplace, skills only |
| Cursor | `cursor` | Yes | Restricted reader | Plugin with verifier, discovery unverified |
| Pi | `pi` | No | Separate Pi CLI session | Pi package, skills only |
| OpenCode 2.x | `opencode` | Yes | `@explore` | — |
| GitHub Copilot | `github-copilot` | Yes | Restricted reader | — |

For example, with global Copilot skills, `init-repo` can add the [verifier profile](./skills/init-repo/resources/copilot-verifier.agent.template.md) at `.github/agents/yadl-verifier.agent.md` without copying skills into the repository. By default, Antigravity uses its built-in `research` subagent (requiring Terminal Sandbox and confirmed read-only search access) and Pi uses a separate session directly. You can skip profile setup, but `ship` still requires [independent review](#reviewer-permissions).

If the Codex sandbox blocks creation of `.codex/agents/yadl-verifier.toml`, `init-repo` reports registration as pending. You can keep using the skills and use a separate read-only reviewer for `ship`.

### Updating with the Skills CLI

**Update between shipments when possible.** Finish work in progress with its original tools and private handoff. Update vendored skills together. Editing tracked skills changes the reviewed snapshot. Even restoring the files in a new commit leaves the old receipt tied to a different revision. On rollback, keep newer records read-only. See [resuming a shipment](./skills/ship/references/recovery-protocol.md#resume-in-a-fresh-session).

Check for updates, then run the [update command](https://github.com/vercel-labs/skills/blob/main/docs/commands.md#skills-update) that matches your installation.

```bash
npx skills check --source minhio/yadl

# Global install
npx skills update -g --source minhio/yadl

# Or project install, from the repository root
npx skills update -p --source minhio/yadl
```

For a shared project, commit changes to `skills-lock.json` and any tracked skill files. The CLI updates the skills and bundled templates. Existing project verifiers stay in place.

**After updating, run `init-repo` in a fresh session in each affected project** (`$init-repo` in Codex). It automatically refreshes a single unmodified, outdated YADL verifier for the active client, keeping its path and agent name. It preserves customizations and reports conflicts such as duplicate profiles. Inspection stays read-only.

With Python 3.12 or newer, `quick`, `spec`, `review` and `ship` (after approval) check the active project verifier and remind you in chat if it is outdated or retired. They continue without editing it. Use this prompt to limit setup to an existing verifier.

```text
Use init-repo to refresh only the existing YADL project verifier.
```

Only explicit repair can remove a retired, unmodified Antigravity profile. Pi and fresh Antigravity setups using only the fallback need no profile refresh.

### Optional native installs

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

---

## End-to-End Walkthrough

A client can list a skill and still answer without loading it. For example, try `Use the Skill tool to invoke yadl:quick first` in Claude Code or `First use the read tool to load the quick skill` in Pi. Check the tool history for a successful invocation or a read of the intended `SKILL.md`.

### 1. Prepare the project

Start with a read-only inspection. It previews which reviewer each selected harness would use.

```text
Use init-repo to inspect this repository for YADL without editing it.
```

After reviewing the findings, request initialization separately.

```text
Use init-repo to initialize YADL with local specs and global skills.
Preserve our existing settings and test command.
```

By default, `init-repo` targets the current client. Name multiple harnesses to set up a shared project. It preserves custom reviewers and reports any profiles that need a reload or a permissions check. Choose Lean Repo to use global skills or Self-Contained Repo to share copies with the team.

**Do I need an `AGENTS.md`?** You can use the skills without creating one first. During setup, `init-repo` preserves existing guidance and can adapt the [project template](./skills/init-repo/resources/AGENTS.template.md) with your commands, paths and terminology. Keep the workflow in the skills.

For a new project, decide the stack, data and auth, deployment and task source. New projects get a canary test and a verification gate. YADL adds architecture notes, decisions and gotchas only when there is useful information to record. A second run on an unchanged project should produce no diff.

### 2. Take the quick path when all conditions hold

```text
Use quick to fix a typo in the README. Preserve my pending edits and leave a local diff.
```

The default limit is two source, test or configuration files, including tests. Incidental README and `.env.example` sync is exempt. A single uniform edit to prose, ordinary comments or formatting may span more files when every change can be checked mechanically. Directives, generated files, semantic whitespace and per-file judgment fall outside this exception. The change must be reversible and unambiguous, with no schema, API, shared contract, auth, tenancy, permissions, billing logic, infrastructure, dependency, lockfile or manual rollout changes. For bugs, `quick` first reproduces the failure with a regression test. It runs the full project checks after the last edit.

If the request exceeds a limit, `quick` stops, preserves pending work and any partial diff, and replies in chat with the affected files and a ready-to-use `spec` prompt. For example, a behavioral change across three modules leaves all three untouched. Creating a draft requires an explicit planning request.

### 3. Plan larger changes

```text
Use spec to draft a plan for workspace quota alerts at 80% and 100% of monthly usage,
with an in-app billing banner and email notifications.
```

For discussion only, ask `Use spec to identify open decisions. Reply here only.` The planner leaves the checkout unchanged. When categories have different rules, it asks which categories the change covers if scope is unclear. How to classify individual items is a separate decision.

To create a specification, ask for a draft. The planner reads relevant decisions, checks installed types and official sources for external dependencies, and asks up to five questions per round about costly unresolved choices. A quota feature might need these decisions.

```text
1. Deduplication rule per threshold per billing cycle?
   A) (Recommended) Once per cycle per threshold (80%, 100%) in `quota_alert_events`
   B) Re-notify every 24h while above 100%
2. Email recipients?
   A) (Recommended) Workspace `owner` and `billing_admin` roles only
   B) All workspace members
3. Enforcement behavior at 100% in this spec?
   A) (Recommended) Soft alert only (hard rate-limiting as a separate spec)
   B) Hard-block non-admin writes at 100%
```

Reply with choices such as `1A, 2A, 3A`. The planner picks the next unused number across active and archived specs in your project. This example assumes `specs/014-quota-alerts/` and revision 1. Use your draft’s path and revision in the prompts below.

Review and approve both files together.

- [`spec.md`](./skills/spec/references/spec.template.md) explains outcomes, scope and rollout.
- [`plan.json`](./skills/spec/references/plan.template.json) holds the revision, status, approvals and [acceptance criteria](./skills/spec/references/verification-plan.md). Each criterion names an input, expected outcome, test command or live QA steps, evidence to capture and owning Bolt.

A compact draft omits the full-only decisions section. Ten or more files prompt a scope review. Keep tightly coupled changes together. Split into Bolts only when each can ship independently and separate review, dependencies or rollout justify the split.

### 4. Ship the approved work

Start a fresh session with access to that checkout or the commit that includes the spec.

```text
Ship specs/014-quota-alerts/spec.md revision 1.
```

An explicit request to ship the current revision or a named Bolt approves that scope. When relying on earlier approval, `ship` compares the revision, requirements and scope with the original request. If they differ, it stops before editing files or running project code and asks for the approved source or renewed approval.

The [plan runner](./skills/ship/references/run-plan.md) checks that the recorded approval covers the requested revision and scope. That check cannot establish who approved the plan or whether someone edited the requirements without changing the revision. Use `--draft` to preview checks without running them.

For a multi-Bolt plan, request a specific Bolt, for example `Ship Bolt 1 of specs/014-quota-alerts/spec.md revision 1`. Each verified Bolt can build on its local predecessor. Only the final Bolt moves the spec into `specs/archive/` and sets its status to `Shipped`.

### Shipping prerequisites

Before edits, [ship checks the delivery path](./skills/ship/SKILL.md#check-the-delivery-path). Use Python 3.12+, a Git checkout with a complete local inventory, durable owner-only POSIX storage, independent read-only search and a working project gate. Run tests through the plan runner or use approved QA-only checks.

| What works separately | Where full shipping stops |
| --- | --- |
| Plugin installation or verification of a clean commit with initialized submodules | Even a clean indexed submodule blocks working capture. The final `backlog.py` comparison requires it even with zero deferrals. |
| [Manual inspection](./skills/ship/references/run-plan.md#inspect-before-implementation) of an independently verified external inventory or a host-native test run | `check_decision.py` requires a local target and the original runner record for tests. Manual checks cannot clear this step. |
| Installing skills without Python or on a platform without verifiable private storage | Use a compatible environment before starting a shipment. Temporary storage cannot replace the durable handoff. |

### Independent review and local delivery

The verifier checks approved behavior and evidence. After a pass, fresh read-only reviewers look for omissions, caller impact and regressions. Choose the [review team](./skills/ship/references/feedback.md#choose-the-team) based on actual risk and honor the approved minimum for each round and any higher owner request. Bounded changes need one generalist. Contained integrations add a specialist. Shared contracts, permissions and cross-component recovery need three specialists. Critical work adds domain expertise.

The first team reviews the complete diff. After repairs, rerun the checks and verifier. Fresh readers can focus on cumulative repairs when the impact is bounded and earlier coverage still applies. Broader changes reopen full review.

**When does `ship` pause?** It stops after three verifier failures or if the third review round leaves blocking work unresolved. Each complete team counts once. The two limits are independent and carry across sessions. Further repairs require an explicit extension of the exhausted allowance. If fixes keep revealing new requirements before the benefit is clear, reassess the scope before requesting more attempts. See [verifier recovery](./skills/ship/references/feedback.md#verifier-recovery).

Shipping ends with verified local changes. Request a commit explicitly if desired. Publication and merging are separate owner actions. No remote, platform account or background service is required.

### Review independently

Ask “Review my local changes”, “Review this branch against main” or “Review the last three commits”. No spec or hosting service is required. “Review again” starts fresh against the previous scope. “Review the fixes” narrows the question. Findings include triggers, locations, impact and recommended corrections. Review alone leaves the project untouched.

Standard uses one fresh read-only generalist. Elevated adds one specialist. Thorough requests three independent specialists. Deep adds requested specialties to Thorough. Each reader needs working search. They inspect the change before applying project lessons and revisiting earlier findings. If a required reader is unavailable, the report identifies the gap. See the [review skill](./skills/review/SKILL.md) for target selection and reporting.

Reviewers challenge each claim and separate severity from confidence. Confirmed P0 and P1 defects block. Fix justified P2 issues or document bounded exposure or mitigation and when to reconsider. Log P3 inconveniences and omit P4 preferences unless supplied or requested. Safe deferrals alone never trigger another round. To revisit [deferred work](./skills/ship/references/recovery-protocol.md#deferred-work), try “List deferred findings from spec 014” or “Promote F7 for reassessment.”

Read-only reviews are unlimited, including after delivery. Selecting a finding alone gives no permission to edit. To authorize a repair, name the scope, for example “I authorize repairing F7 in spec 014.” Retrying a failed P3 or P4 repair needs fresh approval for that finding. See the [feedback guide](./skills/ship/references/feedback.md) for decisions and [recovery](./skills/ship/references/recovery-protocol.md#later-feedback) for archived work.

Reviewers record independent discovery before applying project lessons and reconciling prior findings. A later report might reveal a miss, a failed repair or a new defect. [Compare the same trigger and a safe control](./skills/review/references/lessons.md) on recoverable contents before attributing cause. A local regression test may be enough. Only an authorized builder can refine reusable guidance during repair. No automatic global edits or telemetry.

Where supported, use High reasoning effort for routine work. Consider Extra High for consequential ambiguity, contested severe impact or recurring material failures. Keep the chosen review depth and budgets.

## Verification and project memory

New shipping cycles keep private attempts under `~/.yadl/handoffs/<project-key>/<spec-id>/<cycle-id>/<attempt-id>/`. The [recovery guide](./skills/ship/references/recovery-protocol.md#private-handoffs) covers owner-supplied durable storage, permission checks, listing and resume. The helper requires verifiable private POSIX access. Keep private data out of project knowledge. No automatic migration or cleanup.

At final delivery, outstanding deferrals require a sanitized `review-backlog.md` beside the archived spec. Read it in any checkout. The [delivery checklist](./skills/ship/references/delivery-checklist.md) explains reconciliation across Bolts. Later linked decisions stay private. Selecting a group or reaching a revisit date gives no permission to edit.

For the commands below, replace `<ship>` with the installed `ship` skill directory, such as `skills/ship` in a YADL clone.

To see when findings appeared and how many teams and verifier attempts were involved, run `python3 "<ship>/scripts/review_summary.py" /private/path/bundle.json` on a validated delivery bundle. This [optional private retrospective](./skills/ship/references/delivery-checklist.md#optional-private-retrospective) covers only supplied cycles. “Repaired” reflects the recorded outcome. If counts conflict, rerun it on the original validated bundle. Leave totals unreported if that fails or the original is unavailable.

Project knowledge is optional. Start with the project's topic index or `.agents/knowledge/INDEX.md`. Use tags, aliases and file patterns to find relevant guides, decisions and review lessons. Verify claims against current evidence. Missing or stale indexes fall back to scoped search. Existing documentation and custom lesson paths stay in place.

For example, run `python3 "<ship>/scripts/knowledge_index.py" --find release --path scripts/sync.py` from the project root. Use `--check` to detect drift and `--render` to preview an updated index. All modes are read-only. The [knowledge guide](./skills/ship/references/knowledge.md) explains safe authoring and standalone lookup.

Before review, `ship` [runs the approved plan](./skills/ship/references/run-plan.md). The runner matches each `--run` argument array, such as `["python3", "-m", "unittest"]`, against the plan and executes it directly. For local runs it checks the Git snapshot between commands and at the end. Ignored files, external state and changes undone within one command are outside that check. Perform manual QA separately.

| File | What to keep for a plan with automated tests |
| --- | --- |
| `run.json` | Original structured record of test commands and exit codes |
| `tests.log` | Test output and runner diagnostics captured by the guide’s shell commands |
| `evidence.json` | Editable copy of the record with observations, citations for each criterion and project check results |
| `receipt.json` | The independent verifier’s complete reply, saved unchanged |

For QA-only plans, omit `--run` and save the pending record directly as `evidence.json`. For every criterion, record what happened and cite the assertion, log or live capture. A zero exit code alone cannot prove a criterion passed.

Validate the [evidence](./skills/ship/references/run-plan.md#record-independent-evidence) before review, then check the receipt against the same spec, scope and snapshot. The [example receipt for Bolt 1](./skills/ship/references/run-plan.md#example-receipt-for-bolt-1) shows a partial review. A full review covers every criterion.

The [verifier](./skills/ship/references/verifier-rubric.md) checks behavior and tests on Axis A and caller impact and rollout on Axis B. Both must pass. A reviewer cannot override missing, conflicting or failing project checks. A PASS may include an incidental observation. After independent discovery the builder combines it with any duplicate reader report and triages it once.

Keep the **Pre-Merge & Production Rollout Checklist** and any subsequent archive or checkpoint changes in the [delivery handoff](./skills/ship/references/delivery-checklist.md). For quota alerts, apply the migration before enabling the flag. Disable the flag to roll back notifications.

### Working with the project

- [Execution playbooks](./skills/ship/references/execution-playbooks.md) cover reproduce-first bug fixes, feature tests and behavior-preserving refactors. [Recovery](./skills/ship/references/recovery-protocol.md) explains how to resume after a failed check or interrupted delivery.
- For disjoint modules, use [parallel workers](./skills/ship/references/worktree-protocol.md) only when authorized and safely isolated. Start from the same verified commit with distinct checkouts, branches, ports and test databases. Antigravity uses [branch workspaces](https://antigravity.google/docs/subagents/). Integrate serially and verify after each merge.
- [Browser checks](./skills/ship/references/browser-qa.md) cover desktop and 375px, keyboard and labels, applicable empty, loading, success, error and unauthorized states, and console errors. Recheck the changed UI after repairs.
- Keep project instructions concise. Update relevant architecture notes, decisions and gotchas where the project stores them. Separate active specs from archived records. An ADR references its spec by stable ID.

## Reviewer permissions

`ship` prefers a **dedicated verifier**, an agent with review instructions already configured. If none qualifies, it gives a **fallback reader** the same [review rubric](./skills/ship/references/verifier-rubric.md) for that session. The handoff identifies the reviewer and explains any fallback.

**Both follow the same review requirements.** Each must start in a fresh context, read the full diff and evidence, search unchanged files and open callers without being able to edit the checkout. Both must return a Verifier Receipt for the same snapshot. A profile alone cannot guarantee these permissions.

- Claude Code and Copilot profiles request read and search tools. Claude Explore omits `CLAUDE.md` at startup and retains `Bash` and MCP tools under parent session permissions, so confirm non-mutating access before using it as a fallback.
- In Antigravity CLI 1.6.1 runtime checks, custom-agent `grep_search`, `find_by_name` and `list_dir` were deprecated no-ops (leaving custom Markdown agents with `read_file` only), so YADL retires its dedicated Antigravity profile. Unless a project configures a shell-free (`no run_command`) custom verifier with confirmed read-only search (such as `read_file` plus a strictly read-only search MCP tool), `ship` routes Antigravity reviews to the built-in `research` subagent. Because `research` includes shell access and [Antigravity's sandbox documentation](https://antigravity.google/docs/sandbox/) describes ordinary sandboxed workspace mounts as writable (even though CLI 1.6.1 demoted `research` to read-only mounts), `ship` requires Terminal Sandbox (`--sandbox` or Sandbox Mode) for `research` and confirms effective read-only workspace access and working repository search before reviewing—otherwise it stops with **BLOCKED**.
- The OpenCode profile denies shell access and edits. [Explore](https://opencode.ai/docs/agents/) is an alternative reader.
- The Codex role disables shell access and permission requests, but [inherits the parent sandbox](https://learn.chatgpt.com/docs/agent-configuration/subagents). For separate isolation, use `codex exec -s read-only`.

If neither option qualifies, `ship` stops with **BLOCKED** and keeps the spec active for handoff. It never installs agents or approves its own work. A failed review requires a fix and another review. Switching to a fallback cannot clear a finding.

**How reliable is the fallback?** In a Codex exercise, `ship` chose a restricted reader when the dedicated verifier had write access and lacked search tools. It also stopped when no independent review was allowed. These checks covered [reviewer selection](./skills/ship/references/review-brief.md). We haven't compared how often the two options catch the same defects under identical conditions.

## Customization and maintenance

Project and plugin skills may coexist, for example `ship` and `yadl:ship` in Codex. Check the host's available skills and name the intended one.

**Contributing to YADL itself?** Read the [maintainer rules](./.agents/rules/maintainer.md) and [contributor guide](./CONTRIBUTING.md) for branch policy, generated files, versioning and local checks. YADL keeps its maintainer guidance separate from the skills and ships no root `AGENTS.md`. See the [security policy](./SECURITY.md) for supported versions and private reporting.

## Testing and releases

[GitHub Actions](./.github/workflows/ci.yml) runs automatically only on pull requests to `main`. Merging a PR does not start a second run. CI needs no model, provider account or LLM API key.

| Where | What runs |
| --- | --- |
| Pull request | Ubuntu checks the package version against the PR base, verifies generated files and runs the Python 3.12 test suite. |
| [Optional cross-platform run](./CONTRIBUTING.md#checks) | Ubuntu, macOS and Windows verify generated files and run the same test suite on the selected branch. |
| Local release checks | [`./scripts/verify-release.sh`](./scripts/verify-release.sh) runs the offline suites, checks the diff and validates the plugin with Antigravity and Claude Code. |

Before a release, follow the [release checklist](./CONTRIBUTING.md#release-checklist) to confirm client discovery and run [six live smoke tests](./tests/workflow_scenarios.md). Prefer the current session’s harness and model unless the user specifies another pair. Use fresh sessions and disposable Git checkouts. Explicitly load each skill, inspect tool history and file changes, and run the verifier read-only on two contrasting requirements. Record the commit, actual harness and model, any fallback reason, results and untested hosts. Broader model comparisons are optional.

## Credits & Inspiration

- **Planning and delivery** draw on [GitHub Spec Kit](https://github.com/github/spec-kit), [AWS AI-DLC](https://github.com/awslabs/aidlc-workflows) and [OpenSpec](https://github.com/Fission-AI/OpenSpec).
- **Project setup, testing and review** draw on [Matt Pocock’s skills](https://github.com/mattpocock/skills), [Lauren Tan’s pstack](https://github.com/cursor/plugins/tree/main/pstack) and [Garry Tan’s gstack](https://github.com/garrytan/gstack).
- **Debugging and verification** draw on [Jesse Vincent’s Superpowers](https://github.com/obra/superpowers), [TÂCHES’ Get Shit Done](https://github.com/gsd-build/get-shit-done) and [Trail of Bits’ skills](https://github.com/trailofbits/skills).
- **Architecture and decision records** follow [Aleksey Kladov’s ARCHITECTURE.md](https://matklad.github.io/2021/02/06/ARCHITECTURE.md.html) and [MADR](https://adr.github.io/madr/).
- **Skill loading and independent review** draw on guidance from Anthropic, OpenAI and Google Antigravity.

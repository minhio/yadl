<img src="./assets/logo.svg" alt="YADL logo" width="64" height="64" />

# YADL (`yadl`) — Yet Another Dev Loop

[![CI](https://github.com/minhio/yadl/actions/workflows/ci.yml/badge.svg)](https://github.com/minhio/yadl/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

YADL is a set of four skills for coding assistants. It helps teams choose how much planning a change needs, connect requirements to tests and review the result before delivery. The host follows Markdown instructions. Command hooks and package checks run separately.

| Skill | Use it for | Expected result |
| --- | --- | --- |
| [init-repo](./skills/init-repo/SKILL.md) | Inspect, initialize or repair a project | Preserved project settings, verification commands, architecture notes and templates |
| [quick](./skills/quick/SKILL.md) | Small, reversible fixes or uniform mechanical edits | A verified diff or a planning prompt if scope grows |
| [spec](./skills/spec/SKILL.md) | Features, contract changes and larger fixes | Open questions in chat or a draft with a test or live check for every acceptance criterion |
| [ship](./skills/ship/SKILL.md) | An approved plan or one independently deliverable slice (a **Bolt**) | Verified work, independent review and a local handoff or PR |

## Workflow

```mermaid
flowchart TD
    Init["init-repo"] -.-> Triage{"Meets every quick condition?"}
    Triage -- Yes --> Quick["quick · reproduce, edit and verify"]
    Quick -. Scope grows .-> Stop["Stop edits and offer a spec prompt in chat"]
    Triage -- No --> Stop
    Stop -- Planning requested --> Plan["spec · resolve decisions and draft criteria"]
    Plan --> Approval["Approve the revision and scope"]
    Approval --> Split{"Independently deliverable slices?"}
    Split -- Yes --> Bolt["One approved Bolt per session"]
    Split -- No --> Build["Single checkout or isolated worktrees"]
    Bolt --> Check["Verify, test UI and update project memory"]
    Build --> Check
    Check --> Review{"Independent two-axis review"}
    Review -- FAIL --> Repair["Repair the defect"]
    Repair --> Check
    Review -- Blocked or inconclusive --> Pause["Checkpoint and report outstanding work"]
    Review -- PASS --> Complete{"All Bolts complete?"}
    Complete -- Yes --> Archive["Archive and check links"]
    Complete -- No --> Active["Keep active and record next Bolt"]
    Active --> Gate["Final verification and local handoff or PR"]
    Archive --> Gate
    Quick -- Checks pass --> Handoff["Requested delivery"]
```

Name the skill explicitly when the workflow matters. Choose the lightest path that covers the risk.

| Path | Use it when | What to expect |
| --- | --- | --- |
| `quick` | A small fix or uniform mechanical edit preserves contracts | Verify the diff directly |
| `spec` → `ship` with a compact plan | One reviewable change needs explicit acceptance criteria | Record the outcome, scope, checks, files and handoff |
| `spec` → `ship` with a full plan | Architecture, migration, staged rollout or separate deliveries need coordination | Add relevant decisions, dependencies and a delivery plan |

Both planning paths require approval, evidence and independent review. The plugin omits always-on project rules. Hosts can include skill names, locations and descriptions in context before loading full instructions. See [Codex skills](https://developers.openai.com/codex/skills/) and [Claude Code skills](https://code.claude.com/docs/en/skills).

## Installation

Choose one installation method per host. Confirm discovery and permissions before relying on a hook or reviewer.

| Method | Skills | Command guard | Reviewer |
| --- | --- | --- | --- |
| Skills CLI | Selected skills | Separate setup | The `ship` skill includes a rubric for a fresh reader |
| Antigravity, Claude Code or Cursor plugin | Four | Bundled host hook | Plugin profile where supported |
| Codex marketplace | Four under `yadl:` | Bundled, requires trust | Separate project role or read-only CLI |
| Pi package | Four | Bundled extension | Fresh restricted CLI |
| OpenCode 2.x | Skills CLI | Copy the plugin below | Project profile or `@explore` |
| Self-contained initialization | Project copies of quick, spec and ship | Selected hosts with guard support | Project profiles or restricted reader |

### 1. Google Antigravity (`agy`)
```bash
# Install from a local clone
git clone https://github.com/minhio/yadl.git
agy plugin install ./yadl

# Or clone directly into your global Antigravity plugins folder
git clone https://github.com/minhio/yadl.git ~/.gemini/config/plugins/yadl
```

### 2. Pi (`pi.dev`) & OpenCode (`opencode.ai`)
```bash
# Pi: installs all 4 skills + interactive TUI destructive-command extension via package.json
pi install git:github.com/minhio/yadl
# (or from a local checkout: pi install ./yadl)

# OpenCode 2.x, from the parent directory of a fresh clone
git clone https://github.com/minhio/yadl.git ./yadl
npx skills add ./yadl -a opencode -g
mkdir -p ~/.config/opencode/plugins
cp -i ./yadl/plugins/opencode-destructive-guard.js ~/.config/opencode/plugins/yadl-guard.js
```

Reload OpenCode and confirm discovery of `yadl-guard.js` in its startup logs. [OpenCode plugin discovery](https://opencode.ai/docs/plugins/)

### 3. Universal `skills` CLI (Codex, GitHub Copilot, Windsurf, Cline, Roo)

Choose a [target client](https://github.com/vercel-labs/skills/blob/main/docs/agents.md) or let the CLI detect installed clients. Run one of these alternatives.

```bash
# Install globally for GitHub Copilot
npx skills add minhio/yadl -a github-copilot -g

# Install globally for auto-detected clients
npx skills add minhio/yadl -g

# Install in the current project and record the selection in skills-lock.json
npx skills add minhio/yadl
```

For a self-contained Copilot setup, ask `init-repo` to install the [verifier profile](./skills/init-repo/resources/copilot-verifier.agent.template.md) at `.github/agents/verifier.agent.md`. YADL supplies no Copilot command hook.

### 4. Claude Code, OpenAI Codex & Cursor Native Plugin Managers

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

**Codex activation** — Open `/hooks` in the CLI or Settings → Hooks on desktop. Review the command, script and source, then trust the intended hook. Repeat after changes when prompted. Installed and enabled hooks can still be pending review. [Codex hook trust](https://developers.openai.com/codex/hooks/)

**Cursor** — Import `https://github.com/minhio/yadl` as a marketplace in the IDE or run `agent plugin marketplace add https://github.com/minhio/yadl` in the CLI. Then select `yadl` from the [catalog](./.cursor-plugin/marketplace.json). Native marketplace discovery remains unverified. Check that the four skills and the hook appear in your client.

### 5. Team / Monorepo Sharing (Antigravity)

Vendor or submodule `yadl` into `tools/yadl` and commit the following `.agents/plugins.json`. Each `entries[].path` is scanned one level deep.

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

Start with a read-only inspection.

```text
Use init-repo to inspect this repository for YADL without editing it.
```

After reviewing the findings, request initialization separately.

```text
Use init-repo to initialize YADL with local specs and global skills.
Preserve our existing settings and test command.
```

For a new project, decide the stack, data and auth, deployment and task source. New projects get a canary test and a verification gate. YADL reuses existing guidance and adds architecture notes, decisions and gotchas only when there is useful information to record. Existing projects keep their configuration and decisions. Choose Lean Repo to use globally installed skills or Self-Contained Repo for team distribution. On upgrade, request a repair and inspect the proposed merges. A second run on an unchanged project should produce no diff.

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

To create a file, ask for a draft. The planner reads relevant decisions, checks installed types and official sources for external dependencies, and asks up to five questions per round about costly unresolved choices. A quota feature might need these decisions.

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

Reply with choices such as `1A, 2A, 3A`. Review the resulting draft at `specs/014-quota-alerts/spec.md`. Confirm the revision and scope before implementation. The [adaptive template](./skills/spec/references/spec.template.md) makes the acceptance criteria table the [verification plan](./skills/spec/references/verification-plan.md). Each row names an input, expected outcome, test command or live QA steps, evidence to capture and owning Bolt.

A compact draft omits the full-only decisions section. Ten or more files prompt a scope review. Keep tightly coupled changes together. Split into Bolts only when each can ship independently and separate review, dependencies or rollout justify the split.

### 4. Ship the approved work

Start a fresh session with access to that checkout or the commit that includes the spec.

```text
Ship specs/014-quota-alerts/spec.md revision 1 and open a draft PR.
```

An explicit request to ship the current revision or a named Bolt counts as approval for that scope. If you ask to continue under an older approval and the spec has changed, `ship` stops before editing and asks for the approved source or renewed approval. An “Approved” heading alone cannot resolve the mismatch.

The [plan runner](./skills/ship/references/run-plan.md) checks the recorded revision and approval scope before running commands or accepting evidence. Verify the original approval source yourself. A matching header cannot authenticate the approver or detect an unrecorded change to requirements. Use `--draft` to inspect a pending plan. For older specs, map the approved terms into a temporary copy using the current header and table. Preserve the original.

For a multi-PR plan, request a specific Bolt. For example, `Ship Bolt 1 of specs/014-quota-alerts/spec.md revision 1`. Each verified Bolt gets a handoff or PR. The next Bolt targets the merged base or stacks on its predecessor. Only the final Bolt moves the spec into `specs/archive/`, marked `Shipped (Pending Merge)` until merge is confirmed. For local delivery, ask for an uncommitted diff and a PR summary in chat.

## Verification and project memory

- `ship` [runs the approved plan](./skills/ship/references/run-plan.md) before requesting review. The runner only launches explicitly supplied test commands that match the plan. For each AC, record what actually happened and cite the assertion, log or live capture. A zero exit alone leaves the AC pending. After review, the runner checks the receipt against the same spec, scope and snapshot.
- [Execution playbooks](./skills/ship/references/execution-playbooks.md) cover reproduce-first bug fixes, feature tests and behavior-preserving refactors. [Recovery](./skills/ship/references/recovery-protocol.md) explains how to resume after a failed check or interrupted delivery.
- For disjoint modules, use [parallel workers](./skills/ship/references/worktree-protocol.md) only when authorized and safely isolated. Start from the same verified commit with distinct checkouts, branches, ports and test databases. Antigravity uses [branch workspaces](https://antigravity.google/docs/subagents/). Integrate serially and verify after each merge.
- [Browser checks](./skills/ship/references/browser-qa.md) cover desktop and 375px, keyboard and labels, applicable empty, loading, success, error and unauthorized states, and console errors. Recheck the changed UI after repairs.
- Keep project instructions concise. Update relevant architecture notes, decisions and gotchas where the project stores them. Separate active specs from archived records. An ADR references its spec by stable ID.
- A fresh [verifier](./skills/ship/references/verifier-rubric.md) assesses implementation and tests on Axis A and callers, project constraints and rollout on Axis B. FAIL identifies a defect, BLOCKED identifies a missing prerequisite and INCONCLUSIVE identifies unresolved evidence. [Delivery](./skills/ship/references/delivery-checklist.md) requires both axes to pass and [independent project evidence](./skills/ship/references/evidence.md) for the same snapshot and acceptance criteria. A reviewer cannot override missing, contradictory or failing checks.

### Example delivery note

The verifier's reply starts with the four lines beginning at `- Snapshot`, followed by one table row per in-scope criterion. The handoff below adds a heading and rollout checklist. Keep deferred criteria outside the table. For an uncommitted diff, use the working snapshot ID from the [plan runner](./skills/ship/scripts/verify_plan.py).

```markdown
## Verifier Receipt

- Snapshot — <reviewed head SHA>
- Axis A — PASS
- Axis B — PASS
- Verdict — PASS

| AC ID | Implementation file and line | Test or QA evidence | Result |
| --- | --- | --- | --- |
| AC-01 | quota.ts:42 queues one alert per threshold | quota.test.ts:81 repeated usage events | PASS |

Spec 014, revision 1, Bolt 1. Base main at <SHA>. Scope limited to AC-01.
AC-02 — deferred to Bolt 2.
Caller evidence — searched the checkout and inspected both consumers at
billing.ts:17 and usage.ts:31. External callers were outside the review.
Test evidence — two identical events queued one alert. The full gate passed.
No UI changed in this Bolt.

## Pre-Merge & Production Rollout Checklist
Apply the additive quota events migration before enabling the alert flag.
Disable the flag to roll back notifications.
```

## Command guards and reviewer capabilities

### Command guards

Guards inspect command text to catch accidental destructive operations. Keep host permission checks enabled and use operating system isolation, least privilege and remote branch protection to enforce access limits.

Antigravity, Claude Code, Cursor and Codex use the [shell launcher](./scripts/destructive-guard.sh) and adjacent [Python file](./scripts/destructive-guard.py). **Upgrade both files** when replacing a vendored single-file launcher. The launcher requires POSIX `sh` and `python3` on macOS, Linux or WSL. **If `python3` is missing, the launcher warns and skips the check.** The [native Windows Antigravity project template](./skills/init-repo/resources/agy-windows-hooks.template.json) uses `python` on PATH under cmd.exe.

After installation, confirm the host runs the hook. For allowed commands, Cursor receives `{}` and the other three hosts receive empty stdout.

Pi and OpenCode use their own standalone extension or plugin. [Shared fixtures](./tests/guard_fixtures.json) document examples of the policy.

- **Deny** recursive forced deletion of root or home and explicit forced pushes or remote deletions targeting main or master. A plain `HEAD:main` specifies a destination. An explicit force flag or leading `+` indicates force.
- **Request confirmation** for hard resets, forced cleaning, feature-branch force pushes, recognized destructive SQL and database resets, and recognized deployment operations. Simple Git push previews and documented CLI help examples are exempt. The filters are conservative about ambiguous options.
- Pi blocks confirmation requests without an interactive UI. Codex returns denial for confirmation-tier commands. Asking again does not authorize a retry. The owner can independently review and perform the intended operation manually.

### Reviewer permissions

Before accepting a receipt, confirm the verifier can read the full diff and search unchanged files in a read-only environment.

- Antigravity, Claude Code and Copilot profiles request read and search tools. Some hosts also identify the verifier in tool events so hooks can apply additional checks.
- The OpenCode profile denies shell access and edits. [Explore](https://opencode.ai/docs/agents/) is an alternative reader.
- The Codex role disables shell access and permission requests, but [inherits the parent sandbox](https://developers.openai.com/codex/subagents/). For separate isolation, use `codex exec -s read-only`.

If no reviewer meets these requirements, mark the review **BLOCKED**.

## Customization and maintenance

Project and plugin skills may coexist, for example `ship` and `yadl:ship` in Codex. Check the host's available skills and name the intended one. Antigravity's `enabled` setting in the root hook configuration applies only to that host.

The [contributor guide](./CONTRIBUTING.md) covers generated files, version policy and local test commands. See the [security policy](./SECURITY.md) for supported versions and private reporting.

## Testing and releases

[GitHub Actions](./.github/workflows/ci.yml) runs on pull requests to `main`, pushes to `main`, merge groups and manual dispatch. CI needs no model, provider account or LLM API key.

| Where | What runs |
| --- | --- |
| Linux and macOS | Python 3.12 and Node.js 22 check generated files, run the Python suite and exercise the Pi and OpenCode guards. Pull requests and merge groups also check the package version against the base commit. |
| Windows | Python 3.12 runs the [native Antigravity project hook test](./tests/host_smoke_test.py) through `cmd.exe`. Coverage is limited to that hook. |
| Local release checks | [`./scripts/verify-release.sh`](./scripts/verify-release.sh) runs the offline suites, checks the diff and validates the plugin with Antigravity and Claude Code. |

Before a release, follow the [release checklist](./CONTRIBUTING.md#release-checklist) to confirm client discovery and run [six live smoke tests](./tests/workflow_scenarios.md) with one available client and model. Use fresh sessions and disposable Git checkouts. Explicitly load each skill, inspect tool history and file changes, and run the verifier read-only on two contrasting requirements. Record the commit, client, model, results and untested hosts. Broader model comparisons are optional.

## Credits & Inspiration

`yadl` stands on the shoulders of several pioneering open-source agent workflows and software architecture guides:

- **[`mattpocock/skills`](https://github.com/mattpocock/skills) (Matt Pocock):** Inspired the human-only one-time repository bootstrap pattern (`/setup-matt-pocock-skills`), domain glossary seeding, boundary-only `/tdd` seam testing (mocking strictly external boundaries to prevent tautological tests), two-axis `/code-review` (separating Spec Conformance from Standards/Smells), and multi-session `/handoff` checkpointing.
- **[`cursor/plugins/pstack`](https://github.com/cursor/plugins/tree/main/pstack) (Lauren Tan / `@poteto`):** Inspired intent-based playbook routing (`/poteto-mode` across Feature, Bugfix reproduce-first, and Refactor), *"scaffold-before-features"* (wiring the verification harness before feature code), and the **One-Way-Door** decision filter (`/architect`) that only interrupts humans on irreversible choices.
- **[`garrytan/gstack`](https://github.com/garrytan/gstack) (Garry Tan):** Inspired multi-lens pre-code pressure testing, live browser `/qa` paired with mandatory regression-test locking, `/document-release` zero-rot documentation drift synchronization, and deterministic pre-execution destructive-command hooks.
- **[`github/spec-kit`](https://github.com/github/spec-kit) (GitHub):** Inspired Spec-Driven Development (SDD) separation between permanent project governance (*Constitution*) and per-feature executable specifications, structured `/clarify` ambiguity taxonomies, and single-trigger post-spec execution.
- **[`awslabs/aidlc-workflows`](https://github.com/awslabs/aidlc-workflows) (AWS AI-DLC):** Inspired framing AI delivery around *Inception* (front-loaded intent & decision elaboration) and *Construction Bolts* (tightly scoped, independently verifiable vertical slices) with explicit human governance gates.
- **[`obra/superpowers`](https://github.com/obra/superpowers) (Jesse Vincent) & [`gsd-build/get-shit-done`](https://github.com/gsd-build/get-shit-done) (TÂCHES):** Inspired the root-cause-first 3-strike debugging circuit breaker (`systematic-debugging`), fresh `verify` execution after the final edit (`verification-before-completion`), and goal-backward anti-stub/end-to-end wiring checks in `verifier`.
- **[`Fission-AI/OpenSpec`](https://github.com/Fission-AI/OpenSpec) & [`trailofbits/skills`](https://github.com/trailofbits/skills) (Trail of Bits):** Inspired explicit `[ADD | MODIFY | REMOVE]` contract delta tags for brownfield test-tamper gating (`OpenSpec`) and differential fail-closed security auditing against fallback secrets and loosened auth (`insecure-defaults` / `differential-review`).
- **[`ARCHITECTURE.md`](https://matklad.github.io/2021/02/06/ARCHITECTURE.md.html) (Aleksey Kladov / `matklad`) & [MADR](https://adr.github.io/madr/):** Inspired the concise, non-rotting `docs/architecture.md` bird's-eye topology map and lightweight Markdown Architecture Decision Records (`docs/decisions/`).
- **Anthropic, OpenAI & Google Antigravity Harness Engineering Guides:** Inspired multi-context session separation (fresh coding session after planning), decoupled fresh-context read-only critic/verifier loops, progressive-disclosure `AGENTS.md` / `SKILL.md` loading, and contract-first isolated git worktree execution.

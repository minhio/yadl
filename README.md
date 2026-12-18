<img src="./assets/logo.svg" alt="YADL logo" width="64" height="64" />

# YADL (`yadl`) — Yet Another Dev Loop

[![CI](https://github.com/minhio/yadl/actions/workflows/ci.yml/badge.svg)](https://github.com/minhio/yadl/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

YADL is a set of four skills for coding assistants. It helps teams choose how much planning a change needs, connect requirements to tests and review the result before delivery. The host follows Markdown instructions. Command hooks and package checks run separately.

| Skill | Use it for | Expected result |
| --- | --- | --- |
| [init-repo](./skills/init-repo/SKILL.md) | Inspect, initialize or repair a project | Preserved project settings, verification commands, architecture notes and templates |
| [quick](./skills/quick/SKILL.md) | Small, reversible changes | A verified diff, including live UI evidence when applicable |
| [spec](./skills/spec/SKILL.md) | Features, contract changes and larger fixes | A revisioned verification plan with a focused test or live check for every acceptance criterion |
| [ship](./skills/ship/SKILL.md) | An approved plan or one independently deliverable slice (a **Bolt**) | Verified work, independent review and a local handoff or PR |

## Workflow

```mermaid
flowchart TD
    Init["init-repo"] -.-> Triage{"Meets every quick condition?"}
    Triage -- Yes --> Quick["quick · reproduce, edit and verify"]
    Quick -. Scope grows .-> Plan
    Triage -- No --> Plan["spec · resolve decisions and write criteria"]
    Plan --> Approval["Approve the revision and scope"]
    Approval --> Size{"10+ implementation files?"}
    Size -- Yes --> Bolt["One Bolt per session"]
    Size -- No --> Build["Single checkout or isolated worktrees"]
    Bolt --> Check["Verify, test UI and update project memory"]
    Build --> Check
    Check --> Review{"Independent two-axis review"}
    Review -- Repair --> Check
    Review -- Missing evidence --> Pause["Checkpoint and report outstanding work"]
    Review -- PASS --> Complete{"All Bolts complete?"}
    Complete -- Yes --> Archive["Archive and check links"]
    Complete -- No --> Active["Keep active and record next Bolt"]
    Active --> Gate["Final verification and local handoff or PR"]
    Archive --> Gate
    Quick --> Handoff["Requested delivery"]
```

The plugin omits always-on project rules. Hosts can include skill names, locations and descriptions in context before loading full instructions. See [Codex skills](https://developers.openai.com/codex/skills/) and [Claude Code skills](https://code.claude.com/docs/en/skills).

## Installation

Choose one installation method per host. Confirm discovery and permissions before relying on a hook or reviewer.

| Method | Skills | Command guard | Reviewer |
| --- | --- | --- | --- |
| Skills CLI | Selected skills | Separate setup | Bundled rubric for a fresh reader |
| Antigravity, Claude Code or Cursor plugin | Four | Bundled host hook | Plugin profile where supported |
| Codex marketplace | Four under `yadl:` | Bundled, requires trust | Separate project role or read-only CLI |
| Pi package | Four | Bundled extension | Fresh restricted CLI |
| OpenCode 2.x | Skills CLI | Copy the plugin below | Project profile or `@explore` |
| Self-contained initialization | Project copies of quick, spec and ship | Selected hosts only | Project profiles or restricted reader |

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
```bash
# Install globally across auto-detected harnesses (writes ~/.agents/.skill-lock.json;
# or target one with -a github-copilot | codex | windsurf | cline | roo)
npx skills add minhio/yadl -g

# Or pin per-repository (writes project skills-lock.json for team sync)
npx skills add minhio/yadl
```

### 4. Claude Code, OpenAI Codex & Cursor Native Plugin Managers
```text
# Claude Code (one-step install on Claude Code 2.1.275+)
/plugin install yadl --marketplace minhio/yadl

# Or add marketplace then install
/plugin marketplace add minhio/yadl
/plugin install yadl

# OpenAI Codex CLI (via .claude-plugin/marketplace.json)
codex plugin marketplace add minhio/yadl
codex plugin add yadl@yadl-marketplace

# Cursor (registers .cursor-plugin/marketplace.json catalog, then install `yadl`):
#   - Cursor CLI: agent plugin marketplace add https://github.com/minhio/yadl
#   - In-chat:    /plugin marketplace add https://github.com/minhio/yadl
#   - Cursor IDE: Settings -> Plugins -> Import Marketplace (or paste https://github.com/minhio/yadl in Customize > Install)
```

**Codex activation** — Open `/hooks` in the CLI or Settings → Hooks on desktop. Review the command, script and source, then trust the intended hook. Repeat after changes when prompted. Installed and enabled hooks can still be pending review. [Codex hook trust](https://developers.openai.com/codex/hooks/)

### 5. Team / Monorepo Sharing (Antigravity)
Vendor or submodule `yadl` into `tools/yadl` and commit `.agents/plugins.json` (each `entries[].path` is scanned one level deep):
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

When a workflow matters, name it explicitly. A client can list a skill and still answer without loading it. For example, try `Use the Skill tool to invoke yadl:quick first` in Claude Code or `First use the read tool to load the quick skill` in Pi. Check the tool history for a successful invocation or a read of the intended `SKILL.md`. The [activation checks](./evals/experiments.md#diagnose-a-missed-activation) test named requests separately from automatic selection.

### 1. Prepare the project

```text
Inspect this repo for YADL without editing it.
Initialize YADL in this repository and preserve our existing settings.
```

For a new project, decide the stack, data and auth, deployment and task source. The initial setup includes a canary test, a verification gate and an initial architecture decision. Existing projects keep their configuration and decisions. Choose Lean Repo to use globally installed skills or Self-Contained Repo for team distribution. On upgrade, request a repair and inspect the proposed merges. A second run on an unchanged project should produce no diff.

### 2. Take the quick path when all conditions hold

```text
Use quick to fix truncation on the billing badge. Leave a local diff.
```

Limit the change to two source, test or configuration files. Incidental README and `.env.example` sync is exempt. The change must be reversible and unambiguous, with no schema, API, shared contract, auth, tenancy, permissions, billing logic, infrastructure, dependency, lockfile or manual rollout changes. If eligibility changes, preserve the partial diff and switch to planning.

### 3. Plan larger changes

```text
Use spec to plan workspace quota alerts at 80% and 100% of monthly usage,
with an in-app billing banner and email notifications.
```

The planner reads relevant decisions, checks installed types and official sources, then asks zero to five questions per round about costly unresolved choices. A quota feature might need these decisions.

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

Reply with choices such as `1A, 2A, 3A`. Review the resulting draft at `specs/014-quota-alerts/spec.md`. Confirm the revision and scope before implementation. The [template](./skills/spec/references/spec.template.md) makes the acceptance criteria table the [verification plan](./skills/spec/references/verification-plan.md). Each row names an input, expected outcome, test command or live QA steps, evidence to capture and owning Bolt.

### 4. Ship the approved work

Start a fresh session with access to that checkout or the commit that includes the spec.

```text
Ship specs/014-quota-alerts/spec.md revision 1 and open a draft PR.
```

For 10+ implementation files, request a specific Bolt. For example, `Ship Bolt 1 of specs/014-quota-alerts/spec.md revision 1`. Each verified Bolt gets a handoff or PR. The next Bolt targets the merged base or stacks on its predecessor. Only the final Bolt moves the spec into `specs/archive/`. The requested delivery can also be local-only.

## Verification and project memory

- `ship` [runs the approved plan](./skills/ship/references/run-plan.md) before requesting review. The runner only launches explicitly supplied test commands that match the plan. For each AC, record what actually happened and cite the assertion, log or live capture. A zero exit alone leaves the AC pending. After review, the runner checks the receipt against the same spec, scope and snapshot.
- [Execution playbooks](./skills/ship/references/execution-playbooks.md) cover reproduce-first bug fixes, feature tests and behavior-preserving refactors. [Recovery](./skills/ship/references/recovery-protocol.md) explains how to resume after a failed check or interrupted delivery.
- For three or more disjoint modules under ten files, [parallel workers](./skills/ship/references/worktree-protocol.md) start from the same verified coordinator commit with distinct checkouts, branches, ports and test databases. Antigravity uses [branch workspaces](https://antigravity.google/docs/subagents/). Integrate serially and verify after each merge.
- [Browser checks](./skills/ship/references/browser-qa.md) cover desktop and 375px, keyboard and labels, applicable empty, loading, success, error and unauthorized states, and console errors. Recheck the changed UI after repairs.
- Keep project instructions concise. Index architecture decisions in `docs/decisions/README.md`, maintain `docs/architecture.md` and `docs/gotchas.md`, and separate active specs from archived records. An ADR references its spec by stable ID.
- A fresh [verifier](./skills/ship/references/verifier-rubric.md) assesses implementation and tests on Axis A and callers, project constraints and rollout on Axis B. FAIL identifies a defect, BLOCKED identifies a missing prerequisite and INCONCLUSIVE identifies unresolved evidence. [Delivery](./skills/ship/references/delivery-checklist.md) requires both axes to pass and [independent project evidence](./skills/ship/references/evidence.md) for the same snapshot and acceptance criteria. A reviewer cannot override missing, contradictory or failing checks.

A partial example of a review and rollout record follows.

```markdown
## Verifier Receipt
Spec 014, revision 1, Bolt 1. Base main at <SHA>.
- Snapshot — <reviewed head SHA>
- Axis A — PASS
- Axis B — PASS
- Verdict — PASS

| AC ID | Implementation file and line | Test or QA evidence | Result |
| --- | --- | --- | --- |
| AC-01 | quota.ts:42 | quota.test.ts:81 repeated usage events | PASS |

AC-02 — deferred to Bolt 2.
Caller evidence — both quota consumers inspected, including unchanged billing.ts:17.
Test evidence — full gate passed. No UI changed in this Bolt.

## Pre-Merge & Production Rollout Checklist
Apply the additive quota events migration before enabling the alert flag.
Disable the flag to roll back notifications.
```

## Command guards and reviewer capabilities

Antigravity, Claude Code, Cursor and Codex use the [shell launcher](./scripts/destructive-guard.sh) and adjacent [Python file](./scripts/destructive-guard.py). Keep them together. Use POSIX sh and Python 3 on macOS, Linux or WSL. **Upgrade both files** when replacing a vendored single-file launcher. The separate [native Windows Antigravity project template](./skills/init-repo/resources/agy-windows-hooks.template.json) uses `python` on PATH under cmd.exe. The bundled POSIX plugin command requires a POSIX host. Windows CI exercises the project command independently of the application.

Pi and OpenCode use their own standalone extension or plugin. [Shared fixtures](./tests/guard_fixtures.json) document examples of the policy.

- **Deny** recursive forced deletion of root or home and explicit forced pushes or remote deletions targeting main or master. A plain `HEAD:main` specifies a destination. An explicit force flag or leading `+` indicates force.
- **Request confirmation** for hard resets, forced cleaning, feature-branch force pushes, recognized destructive SQL and database resets, and recognized deployment operations. Simple Git push previews and documented CLI help examples are exempt. The filters are conservative about ambiguous options.
- Pi blocks confirmation requests without an interactive UI. Codex returns denial for confirmation-tier commands. Asking again does not authorize a retry. The owner can independently review and perform the intended operation manually.

Use the named verifier only if it can search unchanged files in a read-only context. OpenCode can use [Explore](https://opencode.ai/docs/agents/). Codex roles inherit the parent sandbox. For stronger isolation use a separate restricted process. See [security and host limitations](./SECURITY.md).

## Customization and maintenance

Project and plugin skills may coexist, for example `ship` and `yadl:ship` in Codex. Check the host's available skills and name the intended one. Antigravity's `enabled` setting in the root hook configuration applies only to that host.

The [contributor guide](./CONTRIBUTING.md) lists canonical sources, generated files, version policy, tests and the native release gate. The [workflow evaluations](./tests/workflow_scenarios.md) cover behavior requiring an actual model session.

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

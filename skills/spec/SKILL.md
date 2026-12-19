---
name: spec
description: >-
  Plan a feature, bug fix or refactor with measurable acceptance criteria,
  grounded contracts and explicit approval before implementation.
---

# Plan a change

Check the requested output first. For discussion, open questions or a reply-only plan, inspect the project and answer in chat. Stop before step 3 without creating or modifying any files.

When a draft is requested, write only the specification. Aim for one page. Expand for complex contracts, migrations or independently deliverable slices (Bolts).

## 1. Ground the request

- Read project instructions, `specs/_template.md` or the [bundled template](./references/spec.template.md), architecture, gotchas and the ADR index if present. Open relevant decisions. Use live code over archived specs.
- Inspect affected entry points, callers, schemas and tests. Offer `quick` only for an unambiguous, reversible change in at most two source, test or configuration files (incidental README and `.env.example` sync exempt), with zero contract, schema, auth, tenancy, permissions, billing, infrastructure, dependency, lockfile or manual rollout changes. Preserve any partial work from escalation. Wait for agreement before switching to implementation.
- For external dependencies check installed types, lockfiles and official documentation. Record the exact version and a file location or official link beside each proposed interface. Identify unverified contracts as unresolved.
- Check scope and non-goals, migration and rollback, tenancy, timeouts, idempotency, privacy, reusable UI, accessibility and public test seams. Include only relevant concerns.

## 2. Resolve decisions

Ask only about unsettled, costly-to-reverse decisions (including migration, public API, permissions, vendor and product scope). When different rules apply to different categories and scope is unclear, state each rule and ask which categories the change should cover before choosing a policy. Treat how to classify individual items as a separate question.

Give numbered choices with a recommended default and trade-off, at most five per round. Group related decisions. If more remain, narrow the slice or continue another round. Skip questions when settled. Use existing ADRs and decide reversible details autonomously.

## 3. Write and hand off

Choose the next unused numeric ID across active and archived specs. Write `specs/<NNN-slug>/spec.md`. Preserve project fields and add any missing fields from the bundled template.

- Use the bundled acceptance table as the [verification plan](./references/verification-plan.md), including when the project template is older. Give every behavior a stable AC ID, input, observable result, runnable test or reproducible live check, evidence to capture and owning Bolt. Include failure cases. Scope contracts with [ADD], [MODIFY] or [REMOVE].
- Count planned implementation files first. For 10+ use a Multi-PR Epic with independently testable vertical slices. Otherwise use Parallel-Worktrees only for three or more disjoint modules with safe isolation, else Single-Loop.
- Record the base, paths, full gate, rollout, ADR decision and sources. Check the plan against the project test tooling without executing planned work or claiming results. Leave Draft until the user approves this revision. Never infer approval from an empty question list.
- Show the path and revision. An explicit request to ship this identified revision or Bolt counts as approval for that scope. Record approval and scope when received. On material changes increment the revision and obtain renewed approval. Do not mark unresolved work approved.
- Hand off the same checkout and path, or the specific commit containing the spec if committed with authorization. Include the revision and next prompt, e.g. `Ship Bolt 1 of specs/014-quota-alerts/spec.md revision 1`. Stop before implementation.

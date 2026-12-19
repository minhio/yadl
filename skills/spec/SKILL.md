---
name: spec
description: >-
  Clarify requirements, discuss open decisions or draft an approval-ready
  plan for a feature, bug fix or refactor. Stop before implementation.
---

# Plan a change

Check the requested output first. For discussion, open questions or a reply-only plan, inspect the project and answer in chat. Stop before step 3 without creating or modifying any files.

When a draft is requested, write only the specification. Default to a one-page compact plan. Use a full plan for complex contracts, architecture decisions, migrations, staged rollout or independently deliverable slices (Bolts).

## 1. Ground the request

- Read project instructions, `specs/_template.md` or the [bundled template](./references/spec.template.md), architecture, gotchas and the ADR index if present. Open relevant decisions. Use live code over archived specs.
- Inspect affected entry points, callers, schemas and tests. Offer `quick` only for a small reversible fix in up to two source, test or configuration files (incidental README and `.env.example` sync exempt) or a uniform mechanical prose, ordinary comment or formatting edit with no per-file judgment, with zero contract, schema, auth, tenancy, permissions, billing, infrastructure, dependency, lockfile or manual rollout changes. Preserve any partial work from escalation. Wait for agreement before switching to implementation.
- For external dependencies check installed types, lockfiles and official documentation. Record the exact version and a file location or official link beside each proposed interface. Identify unverified contracts as unresolved.
- Check scope and non-goals, migration and rollback, tenancy, timeouts, idempotency, privacy, reusable UI, accessibility and public test seams. Include only relevant concerns.

## 2. Resolve decisions

Ask only about unsettled, costly-to-reverse decisions (including migration, public API, permissions, vendor and product scope). When different rules apply to different categories and scope is unclear, state each rule and ask which categories the change should cover before choosing a policy. Treat how to classify individual items as a separate question.

Give numbered choices with a recommended default and trade-off, at most five per round. Group related decisions. If more remain, narrow the slice or continue another round. Skip questions when settled. Use existing ADRs and decide reversible details autonomously.

## 3. Write and hand off

Choose the next unused numeric ID across active and archived specs. Write `specs/<NNN-slug>/spec.md`. Preserve required project fields. Use the [adaptive template](./references/spec.template.md) header, acceptance table and handoff even with an older local template.

- **Compact** — Omit the full-only section. State outcome and exclusions, changed contracts with [ADD], [MODIFY] or [REMOVE], base, files, test seam, full gate and rollback. Use Bolt 1.
- **Full** — Add relevant decisions, sources, ADR and rollout details. Split only when slices can be tested and delivered independently and separate review, dependencies or rollout justify it. Ten files prompt a review of scope. Keep tightly coupled work together regardless of count. Map each Bolt to ACs and a branch target. Prefer one checkout unless authorized workers can safely isolate disjoint modules.
- Use the [verification plan](./references/verification-plan.md) for both formats. Give each behavior a stable AC ID, input, observable result, runnable check, evidence and owning Bolt. Include failure cases. Check against actual project tooling without executing planned work.
- Keep Draft and pending until explicit approval. Show the path, revision and next prompt, e.g. `Ship Bolt 1 of specs/014-quota-alerts/spec.md revision 1`. A request to ship an identified revision or Bolt counts only for that scope. Record it when received. On material changes increment the revision, reset approval to pending and seek renewal. Never approve unresolved work.
- Hand off the same checkout or the authorized commit containing the spec. Stop before implementation.

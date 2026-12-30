---
name: spec
description: >-
  Clarify consequential decisions in chat or, on request, draft a formal
  specification with testable acceptance criteria. Stop before implementation.
---

# Plan a change

## Decide what the user needs

**Discussion** includes open questions, estimates and reply-only plans. Inspect read-only, answer in chat and stop. A request to discuss a change or implement it gives no permission to write a spec.

**Draft** only when explicitly requested. Both compact and expanded drafts use Full delivery and require approval. Preserve partial work from other workflows. Never run project code, edit implementation files or switch to implementation here.

## Find the decisions that matter

Read project instructions. Trace affected entry points, callers, data and tests. Consult relevant architecture, decisions and gotchas directly. Use [topic lookup](./references/knowledge.md#read-on-demand) only for an existing knowledge store. Check live behavior before relying on archived plans. Identify what must stay compatible, who is affected and how to verify success and failure.

Resolve reversible details yourself. Ask only about unsettled scope, contracts, migration, permissions, vendors or other costly choices. When different rules already apply, state each rule and ask which categories are in scope before choosing a policy. Separate that decision from how to classify individual items.

Group related questions, at most five per round. Offer numbered choices, a recommendation and its trade-off. Skip settled decisions. Mark unresolved requirements explicitly. If the user wants discussion only, stop here.

## Draft and hand off

Use the [draft guide](./references/draft.md) and local planning conventions. Default to a compact single-slice plan. Expand for consequential contracts, architecture, migrations, staged rollout or independently deliverable slices (Bolts).

Show the paths to `spec.md` and `plan.json`, revision, open decisions and the next prompt. For example, “Ship Bolt 1 of specs/014-quota-alerts/spec.md revision 1.” A request to ship an identified revision or Bolt covers only that scope. Keep the same checkout or hand off an authorized commit. Stop before implementation.

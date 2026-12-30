---
name: quick
description: >-
  On explicit quick requests, verify and deliver a tiny fix or uniform
  mechanical edit locally. Stop when scope expands beyond quick.
---

# Quick

## Check the whole request

Use only for explicitly requested new work. Read project rules, pending changes and applicable gotchas first. A matching plan, including a Draft, requires Full delivery. Say so immediately and check approval there. A prior delivery, repair obligation or required independent review retains its original workflow. Stop before helpers, tests or edits in these cases. Clarify uncertain links. For new work use [topic lookup](./references/knowledge.md#read-on-demand) only for an existing knowledge store.

Inventory all affected paths including tests. Require all five conditions before editing, on every discovery and before handoff.

1. At most two source, test or configuration files including tests. Exempt only incidental README and `.env.example` sync. Beyond two files allow only one uniform behavior-preserving edit to prose, ordinary comments or formatting. Inspect every occurrence first. Exclude directives, semantic whitespace, generated files, snapshots, renames and per-file judgment.
2. No feature, schema, migration, API, shared signature or external contract change.
3. No identity, authorization, tenancy, audience, sensitive data, billing, infrastructure, platform, integration, architecture, distributed recovery or safety changes. One checkout with no source escrow or archival requirements.
4. No dependency, resolution or lockfile change.
5. Unambiguous, reversible behavior with zero manual rollout actions.

## If scope grows

Stop editing immediately. Reply in chat with the failed condition, paths, changes and observed tests. Preserve user work and any partial diff. Never reset, stash, commit, split the task or waive a limit. Wait for the user's choice.

- For a third ordinary file, small local feature or compatible optional argument with all callers known, suggest `ship` for Standard assessment.
- For migrations, permission changes or other consequential risks, name the trigger and suggest Full delivery. Offer a `spec` prompt if planning is needed. Draft only on explicit request.
- Ask for a missing decision. Report unavailable required checks as BLOCKED.

## Fix and verify

Follow branch preferences. For bugs, reproduce the intended failure with a focused test first. Protect unchanged behavior and existing assertions. Reuse UI components and tokens. Check each mechanical diff against the inventory and transformation.

Run the full gate from instructions or equivalent CI checks after the last edit. Diagnose failures and stop after three unsuccessful fixes. For UI changes verify this checkout live on desktop and at 375px. Check keyboard, labels, relevant states and console or page errors. Repeat after repairs.

Recheck scope and the final diff. Report files, observed results, browser evidence and rollout impact. Leave a local diff. Commit only on explicit request. Publication is separate.

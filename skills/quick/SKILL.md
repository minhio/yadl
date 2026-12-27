---
name: quick
description: >-
  Fix a typo, isolated UI issue or small bug, or apply a uniform mechanical
  edit. Verify the result. Escalate features, contract and rollout changes.
---

# Quick

## 1. Check scope before editing and after every discovery

From the project root run the [read-only verifier check](./scripts/check_verifier.py) once with `python3 -I -B "<installed quick>/scripts/check_verifier.py" <host>`. Use the active host (`antigravity`, `claude-code`, `codex`, `cursor`, `github-copilot` or `opencode`). Skip Pi, disabled reviewers and unavailable checks. Relay any reminder once in chat, otherwise stay silent. Continue without editing the profile.

Check applicable patterns and gotchas using [project knowledge](./references/knowledge.md) within the existing scope limits. Keep lookup read-only.

Before the first edit, read project instructions and gotchas, inspect pending work and list every file needed for the whole request, including tests. Use `quick` only if **all** conditions hold.

1. Default to at most two source, test or configuration files including tests. Exempt incidental README and `.env.example` sync. Beyond two files allow only a single uniform, behavior-preserving change to prose, ordinary comments or formatting. Check every location first. Exclude directives, generated files, snapshots, semantic whitespace, renames and edits requiring per-file judgment.
2. No new feature or change to schemas, migrations, APIs, shared signatures or external behavior contracts.
3. No auth, permissions, tenant isolation, billing or infrastructure changes.
4. No dependency additions, upgrades, removals or lockfile changes.
5. Unambiguous, reversible behavior with zero manual rollout actions.

If any condition fails, **stop editing and reply in chat only**. Leave the checkout untouched, including specs and helper files. Preserve user work and any partial diff without resetting, stashing or committing it.

Report the failed condition, affected files, partial changes and test results. Give the user a ready-to-use `spec` prompt for the full request. Never ask to waive a limit or pick a subset yourself. Offer a narrower scope only if it can ship independently and meets all five conditions. Wait for the user's choice.

Only switch to `spec` if the user explicitly requested planning. An implementation request alone does not authorize writing a draft.

## 2. Make the smallest change

Follow the user's branch and delivery preferences. Isolate the work on a clean branch when appropriate. Reproduce bugs with a targeted test first and confirm the intended failure. Test both the fix and the behavior the user explicitly asks to preserve. Keep all existing assertions. Reuse UI components and tokens. For a multi-file mechanical edit, verify each diff matches the same transformation and check the affected file set against the inventory. Stop on any exception.

## 3. Verify the actual result

Find the full gate in project instructions or CI. If no single command exists, run the equivalent project checks and name them. Report a missing gate or unavailable required tooling as BLOCKED. Diagnose failures before editing and stop after three unsuccessful fixes.

After the last edit run the full gate. For UI changes, confirm the server serves this checkout, then exercise the affected journey on desktop and at 375px, including keyboard focus, labels, applicable empty/loading/error/unauthorized states and console/page errors. Use a native browser, browser MCP or the project's headless runner. Repeat affected checks after repairs. Record evidence or report BLOCKED if unavailable.

## 4. Deliver

Recheck the five conditions and the final diff. Report files, verification evidence, applicable browser results and rollout impact. Claim passing tests only from an observed run. If unable to run them, report BLOCKED and name the missing check. Leave a ready local diff. Commit only on explicit request. Publication is outside this workflow.

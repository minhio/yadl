---
name: quick
description: >-
  Handle a low-risk micro-edit or small bug fix in up to two source, test or
  config files with full verification. Escalate contract or rollout changes.
---

# Quick

## 1. Check scope before editing and after every discovery

Before the first edit, read project instructions and gotchas, inspect pending work and list every file needed for the whole request, including tests. If the full change exceeds a limit, leave all files untouched and ask for a scope decision. Never pick a subset just to fit the limit. Use this path only if **all** conditions hold.

1. At most two source, test or configuration files in total. Only incidental README and `.env.example` documentation sync is exempt.
2. No change to schemas, migrations, APIs, shared signatures or external behavior contracts.
3. No auth, permissions, tenant isolation, billing or infrastructure changes.
4. No dependency additions, upgrades, removals or lockfile changes.
5. Unambiguous, reversible behavior with zero manual rollout actions.

If any condition fails, stop editing. Report affected files, partial changes, test results and the decision needed. Preserve user work and the partial diff without resetting, stashing or committing it. Switch to `spec` for planning if available and authorized. Otherwise give the user the scope summary and the next prompt to plan it with `spec`.

## 2. Make the smallest change

Follow the user's branch and delivery preferences. Isolate the work on a clean branch when appropriate. Reproduce bugs with a targeted test first and confirm the intended failure. Test both the fix and the behavior the user explicitly asks to preserve. Keep all existing assertions. Reuse UI components and tokens.

## 3. Verify the actual result

Find the full gate in project instructions or CI. If no single command exists, run the equivalent project checks and name them. Report a missing gate or unavailable required tooling as BLOCKED. Diagnose failures before editing and stop after three unsuccessful fixes.

After the last edit run the full gate. For UI changes, confirm the server serves this checkout, then exercise the affected journey on desktop and at 375px, including keyboard focus, labels, applicable empty/loading/error/unauthorized states and console/page errors. Use a native browser, browser MCP or the project's headless runner. Repeat affected checks after repairs. Record evidence or report BLOCKED if unavailable.

## 4. Deliver

Recheck the five conditions and the final diff. Report files, verification evidence, applicable browser results and rollout impact. Claim passing tests only from an observed run. If unable to run them, report BLOCKED and name the missing check. Commit or open a PR only within the requested delivery scope. For local work leave a ready diff.

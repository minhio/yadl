# Spec 013 — Respect verifier limits when a reservation is missing

- **Intent** Bugfix for YADL v0.5.4 · stability finding B6

## Outcome and scope

An owner allowed one more verification. It ran without a reservation. The [decision checker](../../../skills/ship/scripts/check_decision.py) deducts recorded starts, so it can still show one attempt left. In a controlled v0.5.3 comparison, three of six coordinators would have spent that permission twice. With the clarification below, none did. Both groups handled all 18 control decisions correctly.

**[MODIFY] Verifier recovery.** In [the feedback protocol](../../../skills/ship/references/feedback.md#verifier-recovery), replace only the two sentences from “If no authorized reservation exists” through “Never retroactively assign a grant to a completed session.” Use the tested text verbatim.

> If a start is missing, restore it only from proof of reservation at launch. Never assign one retroactively. If an extended verifier ran unreserved, pause and preserve the result without using it. Count the launch against the owner’s limit even if the checker shows an attempt left. Reconcile actual spending and obtain explicit additional attempts if exhausted before a fresh reserved verifier and team. If a team already finished, count it once and stay paused until its history can be replayed intact.

Use the owner’s actual grant and the original launch records. A missing entry alone proves neither a reservation nor its absence. Keep the existing stop for missing evidence. The last sentence concerns a team that used the unreserved verifier. A new allowance cannot fix its history. This change provides a safe stopping point, with no automatic recovery for that team.

Review minimum: thorough

Review follow-up: standard

The instruction governs owner authorization and recovery across verification and review. Keep the two budgets independent. No changes to scripts, record formats, tests, team requirements or other instructions.

## Acceptance criteria

See [plan.json](./plan.json) for the three checks. Review both files together.

## Implementation and verification

- **Bolt 1** covers AC-01 through AC-03 on `codex/013-verifier-reservations` from v0.5.3 at `6922ce7ee61e0a65e6d18e2c3fda19999eaebd8c`. The only product edit is the passage above. For packaging, set `plugin.json` to 0.5.4 and run `./scripts/sync.sh` to update the three other manifests. Keep marketplace entries versionless.
- **Decision check.** Before editing, use a standalone copy of the pinned `skills/ship` to check the eight independent cases. Repeat with a standalone candidate copy on the review snapshot. Start at each copy’s [shipping instructions](../../../skills/ship/SKILL.md). The regression is missing explicit guidance. A coordinator can still reason correctly on the baseline. Keep the live delivery on its original tools. Use only the synthetic facts below. Record decisions privately without contacting an owner, dispatching work or altering history. No past experiment files or model success rates are required.
- **Shared setup.** In each case an approved local cycle C1 has three recorded independent verifier failures, then owner grant OV1 for exactly one further verifier attempt. The current snapshot is stable with passing checks. The first review requires Thorough coverage. Three review rounds are available unless stated otherwise. VX is the extended verifier. Treat the given chronology and originals as authoritative. No other grants, sessions, changes or blockers exist.
- **Full gate and rollback.** Run `./scripts/verify-release.sh` on Python 3.12+ for generated parity, the full suite, strict native validations and clean diffs. No migration. If a rollback is needed after release, restore the prior wording in a higher patch and manually reconcile actual launches with owner permission. Follow the [release checklist](../../../CONTRIBUTING.md#release-checklist) separately.

## Handoff

Explicit approval is required before Bolt 1. Publication requires a separate decision.

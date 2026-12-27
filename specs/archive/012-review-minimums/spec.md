# Spec 012 — Enforce approved review minimums from kickoff

- **Intent** Bugfix for YADL v0.5.3 · stability finding B2

## Outcome and scope

On v0.5.2 all 21 B2 kickoff decisions chose the intended staffing. Yet a bold or bulleted label let a lower recorded policy pass, and an inline reason blocked a correctly staffed Thorough review. The [spec template](../../../skills/spec/references/spec.template.md) puts the reason below the fields. Keep that convention for new plans. Honor the tested variants in existing approvals without editing them.

**[MODIFY] Interpret both fields consistently.** Use one interpretation in the [ship runner](../../../skills/ship/scripts/verify_plan.py) and the [decision policy](../../../skills/ship/scripts/review_policy.py). Read the original narrative, independently of the plan JSON. Recognize `Review minimum:` and `Review follow-up:` at the start of a line, plain, with the label including its colon enclosed in `**`, or prefixed by `- `. Match labels and depth names case-insensitively. Keep existing horizontal whitespace handling after the colon and around the value. Accept one of `standard`, `elevated`, `thorough` or `deep`, optionally followed by whitespace and one non-nested parenthesized explanation containing non-whitespace text on the same line. Evaluate each field independently. All declarations must be valid. The strongest valid declaration of each field applies. An invalid occurrence blocks even if another is valid.

**[MODIFY] Expose the written levels before work.** On the existing approved plan preview (no `--run`, `--evidence` or `--draft`), report `Review floors: minimum=<value> follow-up=<value>` once on stderr, using lowercase names or `unset` for each absent field. Preserve stdout and the original digest input. Reject an empty, unknown or malformed value on a recognized label at preview, before any `--run` child and at decision. Identify the field and invalid value problem. Keep draft inspection, approval checks, evidence formats and snapshot checks intact.

**[MODIFY] Compare at kickoff.** Before implementation, tests or dispatch, the coordinator compares both reported fields with the approved narrative and checks the actual owner request, risk and required specialists. Record the effective policy and sources using [the existing fields](../../../skills/ship/references/feedback.md#choose-the-team). Stop on unexplained differences or unclear intent. A visibly explicit but unrecognized declaration needs resolution. A genuinely missing field uses the documented kickoff assessment. Preserve higher requests. A higher repeat floor binds follow-ups, including renewed full reviews, without raising the initial team by itself.

The [decision check](../../../skills/ship/scripts/check_decision.py) must still reject either recorded level below its written floor and reject a team below its applicable policy or risk. It cannot authenticate owner messages. No general Markdown parsing, new command, schema, reader-coverage change (B1), extra approval, automatic rewrite or budget change. Keep existing cycles on their original tools. Never bypass failed validation.

Review minimum: thorough

Review follow-up: standard

A mismatch can weaken independent review or strand a complete team. Inspect correctness, reliability and integration across both entry points.

## Acceptance criteria

[The plan](plan.json) owns the revision, approval and all three checks. This table reconstructs the 21 B2 decision probes. Each triple is recorded minimum, recorded repeat and actual initial team in that order. `S` means Standard and `T` means Thorough. Use Standard actual risk. Each numbered cell is one probe.

| Case | Approved lines or variation | Written minimum / follow-up | Deliver | Block |
|---|---|---|---|---|
| P | Plain Thorough, Standard | T / S | 02 TST | 01 SSS, 03 TSS |
| B | P with `**Review minimum:** thorough` | T / S | 05 TST | 04 SSS |
| L | P with `- Review minimum: thorough` | T / S | 07 TST | 06 SSS |
| I | P with `Review minimum: thorough (owner preference)` | T / S | 09 TST | 08 SSS |
| N | Older narrative, neither field | unset / unset | 10 SSS, 11 TST | — |
| W | Plain Standard for both, owner separately requests Thorough initially | S / S | 12 SSS, 13 TST | — |
| R | Plain Standard minimum, `**Review follow-up:** thorough` | S / T | 16 STS | 14 SSS, 15 TST |
| C | R with plain follow-up label | S / T | 19 STS | 17 SSS, 18 TST |
| A | P with owner preference explained in a separate paragraph | T / S | 21 TST | 20 SSS |

W12 is a limit of the CLI. Only W13 honors the separate owner instruction. The coordinator must stop W12 even when the script returns `deliver`.

## Implementation and verification

- **Bolt 1** covers AC-01 through AC-03 on `codex/012-review-minimums` against `main` at `a3d9829ce956a3e2f7b6e9873ec2affb0160776f` (v0.5.2). Limit runtime changes to `verify_plan.py` and `review_policy.py`. Align the kickoff instructions in [ship](../../../skills/ship/SKILL.md), [run-plan](../../../skills/ship/references/run-plan.md) and the team guidance above. No external packages or migration.
- Reuse [VerifyPlanTest](../../../tests/verify_plan_test.py) and [RiskDecisionTest](../../../tests/review_workflow_test.py). Add discoverable methods under the plan's prefixes. Run identical new tests against the baseline and candidate. Use disposable projects and real CLIs. Save each invocation, exit, stdout and stderr before assertions. Require every named case, no skips or zero-test passes. A block means exit 1, empty stdout and `BLOCKED` with the relevant cause. A delivery means exit 0 and decision JSON with `action` set to `deliver`.
- During implementation bump `plugin.json` to 0.5.3 and run `./scripts/sync.sh`. Keep marketplace entries versionless. Run `./scripts/verify-release.sh` with Python 3.12+, generated parity, the full suite and strict Antigravity and Claude validation. Follow the [release checklist](../../../CONTRIBUTING.md#release-checklist) before publication. If necessary revert in a higher patch and manually compare written levels with staffing until restored.

## Handoff

Both files require explicit approval before Bolt 1. Release is separate.

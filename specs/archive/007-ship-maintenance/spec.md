# Spec 007 — Resolve review disputes and catch shipping blockers early

- **Intent** Bugfix

## Outcome and scope

Phase 1 of the v0.3.0 audit. A builder can repair a genuine defect at its established severity, treat incidental findings consistently regardless of who discovered them, and identify an unusable delivery or recovery path while the evidence is still available. Deliver this maintenance change before Spec 006. The IDs reflect drafting order.

| Contract | Change |
| --- | --- |
| [MODIFY] Review decisions | Preserve original claims, established impact and resolution separately through triage and replay. |
| [MODIFY] Verification | Distinguish violations of required behavior from observations for later triage. |
| [MODIFY] Ship preflight | Check the required path through final delivery before implementation. Explain unsupported configurations. |
| [MODIFY] Recovery | Check that the saved evidence can actually support the next step before discarding staging. |
| [MODIFY] Onboarding | Align the README diagram and capability guidance with the executable workflow. |

Keep the existing approval boundaries, two budgets, review depths, local delivery, private storage protections and receipt format. No platform adapters, history migration, new storage format, learning metrics or unrelated backlog repairs.

Review minimum: thorough

Review follow-up: standard

The verifier, review decisions and recovery share a clearance contract. Use correctness, reliability and architecture specialists. Raise follow-up coverage for any remaining change to that contract.

## Acceptance criteria

See the adjacent [verification plan](plan.json). Review both files together.

## Decisions and delivery plan

### Record the consequence that the evidence supports

`skills/ship/scripts/review_policy.py` currently takes the highest report and rejects even an accepted P2 repair of an overstated P1. It also returns early for resolutions. A real failure with a proven recovery path can get stuck in escalation or appear to change severity merely because the repair worked.

- Keep every reader's original level, confidence and evidence under the same consolidated ID. Investigate the highest credible consequence. Pause for unresolved material risk. A lower rating by another reader alone settles nothing.
- Allow the narrow case of **reported P1, accepted P2** after cited counterevidence disproves the severe consequence. Require a confirmed remaining defect, explicit absence of material dispute, in-scope repair authority and the P2 tradeoff. For an escalated dispute, verify the actual owner decision and cite it in the amended rationale. Re-evaluate the same team without counting it twice. An owner decision cannot waive missing evidence, a failed criterion or a retry grant.
- Preserve P0 stops and the prohibition on deferring severe claims through a downgrade. Reject only disproved claims. Keep ordinary safe P2 and advisory handling. Batch necessary decisions in one request while retaining distinct sources for each grant.
- Use the established pre-fix level for a resolution. Require fresh independent confirmation against corrected contents. A closure cannot rerate the defect. Preserve the original report, rationale and assessment on replay, including after interruption. Keep existing fields and original tooling for earlier cycles.

### Make both discovery paths converge

The canonical `skills/ship/references/verifier-rubric.md` currently says any confirmed defect fails verification. The feedback guide permits safe advisory deferrals. Align the instructions and generated profiles.

The verifier checks the approved criteria, test integrity, callers, required operability and rollout. A confirmed violation of these obligations, a failed gate or material integrity failure remains FAIL. Keep BLOCKED for missing evidence and INCONCLUSIVE for conflicting evidence. An unresolved serious risk prevents PASS.

When every obligation passes, record an incidental, nonblocking observation in the existing receipt's `review` text. Preserve its trigger, evidence and consequence. Withhold the verdict and observation from fresh reviewers during discovery. The builder then consolidates it with reader findings through existing supplied feedback, accounts for it once and applies normal triage. A safe advisory alone spends no extra team. The verifier never authorizes delivery or repairs.

### Confirm the whole delivery path at kickoff

After approval and before implementation, verify Python and Git, then reuse `review_snapshot.py` and `handoff.py --prepare` from the Git root to check the base, inventory and durable owner-private storage. Check availability of independent read-only search. Confirm that the selected evidence mode can reach `check_decision.py` and the final `backlog.py` comparison. Repeat normal snapshot and gate checks at their existing boundaries.

| Situation | Expected guidance |
| --- | --- |
| Ordinary Git checkout, Python 3.12+, compatible POSIX storage, runner tests or QA | Proceed once all prerequisites pass. |
| Indexed submodule, even clean | Working capture rejects gitlinks and the mandatory backlog comparison calls it even for empty output. Stop early. Suggest plain vendoring or an external installation where applicable. |
| External inventory or host-native checks | Explain the supported manual checks and their limits. Native evidence lacks the runner record expected by automated triage. Never retry a failed validation by choosing a weaker mode. |
| Missing Python, unsupported private storage or incomplete inspection | Identify the missing capability and a compatible environment. Keep standalone inspection and installation guidance distinct from full shipping support. |

Do not skip dependencies, weaken permissions or guarantee delivery from a successful installation. Correct the README's reused decision node and fixed three-reader diagram.

### Prove a saved attempt is usable

`handoff.py` checks presence, identity and hashes. A manifest alone cannot demonstrate readable reviewed contents or a replayable test run. Before discarding staging, recover the exact saved attempt and apply the existing phase-appropriate checks to the saved copy. Compare archive members and modes safely against the reviewed inventory. Require the original runner output for runner-backed tests, with the existing QA-only and native evidence rules. Preserve staging and block unsafe continuation on failure. Incomplete checkpoints remain saveable for recovery. Avoid duplicating the decision validator.

## Implementation and verification

- **Base** — Merged v0.3.0 at `4c03008e2382ff5eb76a749239445176816e3d17` or its verified local equivalent. Pin those ship tools for this delivery. Exercise the candidate separately in disposable projects. Preserve the unapproved 006 draft outside the delivery diff.
- **Files** — Update `skills/ship/SKILL.md`, its `references/{verifier-rubric,review-brief,feedback,run-plan,recovery-protocol,delivery-checklist}.md` where applicable, `scripts/{review_policy,check_decision}.py` within ship, README and `tests/workflow_scenarios.md`. Reuse snapshot, handoff and backlog helpers. Follow `CONTRIBUTING.md` for profile generation and fingerprint history.
- **Tests** — Extend `RiskDecisionTest` and `HandoffTest` in `tests/review_workflow_test.py` and `WorkflowTest` in `tests/workflow_test.py`. Exercise public commands and real disposable Git inventories. Demonstrate the incorrect baseline outcomes before applying corrections. Document how to recreate the paused and recovered fixture from synthetic inputs for 006. Keep all generated evidence outside the checkout.
- **Gate** — On Python 3.12+ regenerate with `./scripts/sync.sh`. Run `./scripts/verify-release.sh` before delivery and after archival. Require parity, all applicable tests, strict Claude and Antigravity checks and clean diff checks. Check standalone packaging across all seven hosts. Record actual live hosts separately.
- **Rollout** — Target v0.3.1 for compatible corrections. Release synchronized assets together. Existing cycles finish with their original tools. Preserve customized profiles and refresh installed profiles only on request. To roll back, ship the prior behavior at a higher version, retain historical evidence and repeat the gate.

- [x] **Bolt 1** — AC-01 through AC-06 on `codex/007-ship-maintenance-bolt-1` from the verified 005 base. Deliver one consistent clearance and recovery procedure across the guides, helpers and generated profiles.

## Handoff

All six criteria passed independent verification and the Thorough team completed review under v0.3.0. Roll out the synchronized v0.3.1 assets together. Spec 006 remains a separate draft.

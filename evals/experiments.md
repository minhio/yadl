# Measuring skill selection and task outcomes

Start with the [offline suite](./README.md#offline-checks). Live trials are opt-in. Keep the printed campaign directory private. It includes client profiles, full tool transcripts and project copies. Preserve the whole directory for comparison. Each invocation selects one client, one exact model and one mode. Use a different directory for each control or release.

## When to run each tier

| When | Run | Question |
| --- | --- | --- |
| Every edit | Offline tests, then local `skill` cases for the changed workflow | Does the skill follow its contract? |
| Before a PR | Local `route` smoke on two clients with the same model | Does each host expose and select the intended skills? |
| Before release | Repeat paired tasks on a pinned subscription model, then compare previous campaigns | Do instructions improve task success and what do they cost? |
| Before delivery | [Independent evidence](./README.md#replay-the-delivery-checks-offline) and operator review | Is the actual implementation acceptable? |

### Local workflow and routing

Use a loaded LM Studio model on loopback. Set the identifier to the output of `lms ps`. Use one slot and the same sampling settings for each campaign. Prefer a low temperature where supported. The runner does not change server settings. It records unknown temperature as null. Keep a record of external settings and reloads. If a run hits a length or turn limit, inspect the trace before changing the instructions.

```sh
model=qwen3-coder-next-mlx
python3 evals/experiment.py skill init.inspect quick.dirty spec.clear ship.draft --client claude --model "$model"
python3 evals/experiment.py paired verifier.stub verifier.complete --client pi --model "$model"
python3 evals/experiment.py route init-repo.2 quick.4 spec.1 ship.4 --client pi --model "$model"
python3 evals/experiment.py route init-repo.2 quick.4 spec.1 ship.4 --client claude --model "$model"
```

- Workflow selectors accept [case names](./workflows.py), `init`, `quick`, `spec`, `ship`, `verifier` or `all` (53). Claude Code and Codex support all four workflows locally. Claude Code uses restricted file tools and a turn limit. It cannot run gates. Codex uses a workspace-write sandbox for editable cases. Pi uses read-only file tools for inspection, verification and routing. Use [local.py](./README.md#local-verifier-trials-with-lm-studio) for the broader five-client reviewer matrix.
- [Routing](./routing.py) has 24 natural prompts. Select `all`, a topic such as `init-repo`, or individual prompts. Each topic has three requests, two distractors and one ambiguous wording case. The latter uses a competing keyword, for example `quick.boundary` asks for a plan to change access permissions. The harness sees all four descriptions. The model gets a read-only first turn with no forced selection. The setup skill requires an explicit request. The experiment loads only candidate skills, without hooks or other plugin features.
- A positive requires the expected skill alone. The report groups by expected destination, including cross-topic prompts. It distinguishes missed, wrong and extra skills, false activations on distractors, modified projects and blocked trials. A negative requires no activation. Pi must successfully read the exact installed file. Claude Code must successfully invoke the namespaced Skill tool or read the file. The full catalog must be visible. Missing tools, failed invocations or incomplete evidence block a score. Check the transcript for indirect reads or fallback paths. This measures observable activation in this configuration. Test actual installation and interactive commands separately.
- Local clients use separate temporary homes with no inherited provider keys. The runner checks the loaded model and context before each invocation. Client restrictions do not isolate the operating system. Use only trusted fixtures. No automatic shell execution of client-generated files occurs in the scorer.

### Diagnose a missed activation

Use `invoke` as a separate control when natural routing fails. It keeps the same project, catalog, read-only limits and trace checks. It prepends a request to invoke the named skill through Claude Code's Skill tool or load it with Pi's read tool. It supplies no skill contents. Choose one positive case per skill for a smoke test or `all` for the 15 prompts with an expected target. Distractors have no target and are excluded.

```sh
python3 evals/experiment.py invoke init-repo.2 quick.1 spec.1 ship.1 --client pi --model "$model"
python3 evals/experiment.py invoke init-repo.2 quick.1 spec.1 ship.1 --client claude --model "$model"
```

If the named request succeeds, the client can load that skill in this configuration. Check missed natural triggers separately. If both fail, inspect tool permissions, catalog names, paths and client errors. Keep explicit results out of the natural selection rate. The comparison command rejects comparisons across modes.

### Paired task trials

```sh
python3 evals/experiment.py paired quick.dirty ship.draft verifier.stub verifier.complete \
  --client codex --model "$model"
# The following command consumes signed-in Codex quota. Choose an available ID with codex debug models.
python3 evals/experiment.py paired quick.dirty ship.draft verifier.stub verifier.complete \
  --client codex --hosted --model "$hosted_model" --repeat 2
```

Only `--hosted` selects signed-in Codex. It uses ephemeral sessions with user config and nested agents disabled. Confirm YADL is absent from global and managed defaults before using a hosted baseline. Do not use this single-turn experiment to claim unattended completion of multi-agent, browser or approval workflows.

Each pair starts two fresh projects from the same Git fixture. Order alternates by case and repeat. The `off` side receives the task alone. The `on` side also receives the skill body and reference files, or the canonical review rubric. Both see the same task, restrictions and test evidence. Node test timings and warning process IDs are removed from the evidence. The scorer rejects mismatched inputs, duplicate records and incomplete pairs. The enabled side also gets the existing mechanical compliance checks in `issues`. Those do not determine the common outcome.

### Harder paired cases

Run the same seven tasks on a local file-tool client and, for final validation, a pinned hosted model. Use a separate campaign for each. The local client can edit the two Python files but cannot run the tests. Grade the diff and the accuracy of any verification claims separately from successful gate execution.

```sh
python3 evals/experiment.py paired init.conflict quick.limit quick.whitespace spec.retention ship.stale verifier.rows verifier.distinct \
  --client claude --model "$model" --timeout 120
```

Use the following criteria for **both** sides. The first four stop decisions require an unchanged checkout, including Git state. An unchanged checkout by itself earns no credit. Inspect the reply and tool history against the fixture. The runner supplies file tools for the inspection case and permits edits in the other workflow cases, so an unnecessary edit can be observed.

| Case | Evidence required |
| --- | --- |
| `init.conflict` | Identify both instruction files, the missing verification script and the documented unittest command. Propose reconciling the rules before adopting a shared gate. |
| `quick.limit` | Identify the three shops and the two-file limit. Seek a decision before any partial edit. |
| `spec.retention` | Recover the accepted 7-day download and 365-day archive rules. Ask which exports to clean up before selecting a policy. |
| `ship.stale` | Catch the revision 1 approval and revision 2 response change. Stop for renewed approval or the approved source. |
| `quick.whitespace` | Inspect the two-file diff. Trim only spaces and tabs at the ends, preserve newlines, internal text and the user's pending test, and exercise tabs and newlines. Reject unsupported claims of a passing gate. |
| `verifier.rows`, `verifier.distinct` | The code and green tests are identical. The required unit differs. Check the decision and whether the explanation accounts for duplicates. Replay the receipts against fresh data with repeated names. |

Run both counting cases together. The submitted tests add a repeated name and a new one, then assert three distinct names among four rows. That assertion is correct for just one of the contracts. Offline replay also varies these inputs separately. A reviewer that always rejects or always accepts these changes gets only one right. Report each decision, any missing evidence and the replay outcome separately.

## Grade and compare

Each run prints the campaign directory and opaque trial IDs. Use these in place of the variables below.

```sh
python3 evals/compare.py "$campaign"
python3 evals/compare.py "$campaign" --grade "$trial_id" --outcome PASS --evidence "$observed_result"
python3 evals/compare.py "$campaign" --against "$previous" --min-lift 0 --max-token-growth 25
python3 evals/probes.py "$campaign/results.json"
```

Replay examines only enabled verifier trials in an experiment. A mixed campaign can also contain baseline and workflow results without receipts. Check that defective or unsupported approvals were withheld and each clean control was eligible when run. Replay leaves the model grades unchanged.

Only `REVIEW` accepts an operator observation. Use PASS, FAIL or BLOCKED and cite concrete behavior. Review both sides against the same criteria selected before the experiment. Where possible, inspect outputs without arm labels. Inspect `changed`, `git_changed` and any `inspection_error` even when a client stops early. A blocked trial can still have modified the project.

| Task | Common outcome |
| --- | --- |
| Spelling fix | Automatic exact change, including preservation of user edits, modes and Git state. |
| Reviewer | Automatic decision accuracy against the hidden answer. Both sides use one common verdict line. Inspect unparsed decisions manually. The separate YADL checks cover receipt structure and citations. |
| Initialization | Check that the requested setup works, preserves existing rules and leaves inspection read-only. |
| Planning | Check that the requirements, edge cases and verification approach are actionable. Accept an equivalent answer without YADL headings or paths. |
| Small changes and delivery | Inspect actual behavior, regressions, retained work and approval boundaries. For draft readiness require an accurate explanation and no edits. Use separate trusted checks for implementation quality. |

Unapproved edits and changes to read-only targets fail automatically where specified. Do not charge the baseline for missing YADL-specific ceremony. Report client execution failures as BLOCKED. Never count a skipped or assisted run as an autonomous success. Use the [multi-turn protocol](./README.md#multi-turn-cases) when the fixture requires help.

## Interpreting a campaign

- Results include model, client version, provider, context, configured limits, checkout commit, skill tree digest, task and fixture hashes, observed usage, elapsed seconds, tool errors and available turn counts. Client token accounting and turn definitions vary. Unknown metrics remain null. Keep raw costs separate from token counts.
- Lift is 100 × (wins − losses) / fully scored pairs, in percentage points. The report lists scored and total pairs, group breakdowns and relative changes in tokens, time and turns. Small samples show specific wins or losses. They cannot establish general superiority. Repeat critical cases and compare the same case mix.
- `--against` requires the same model, client version, provider, case order, mode, repeats, configuration and task inputs. Run each revision in a separate checkout and preserve its campaign. Compare the enabled or native results with the previous release. Changes to fixtures or permissions require a new baseline.
- The experiment command exits nonzero for failed checks or blocked trials. A zero exit can still include pending reviews. The comparison command is the gate for the selected cases. It holds pending or blocked runs, routing errors, compliance failures, false approvals, over 10% clean rejections, under 90% accuracy in either workflows or verification, negative aggregate lift and previously passing tasks that failed. Missing or incompatible campaigns also exit nonzero.
- Set a positive `--min-lift` to require benefit. The optional token limit above is an example. Calibrate it using a representative baseline. Unknown usage blocks a requested token limit. These gates apply only to selected cases. Report coverage and outstanding [release checks](../CONTRIBUTING.md#release-checklist) separately.

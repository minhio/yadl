# Behavioral evaluations

Use these disposable Git projects to measure the four workflows and the independent reviewer. [Workflow inputs and observations](./workflows.py) cover 9 initializations, 10 small changes, 9 planning cases and 11 deliveries. [Verifier inputs and scoring](./review.py) cover 9 defective changes, 2 evidence problems and 3 correct changes. The [extended scenarios](../tests/workflow_scenarios.md) combine these behaviors.

## Offline checks

For native skill selection, local workflows and matched trials with and without instructions, use the [experiment runner and release criteria](./experiments.md). The existing commands below remain available for direct instruction trials and independent evidence replay.

Use Python 3.11+, Git and Node 22.18+ on macOS or Linux. Run from the repository root.

```sh
python3 evals/run.py list
python3 evals/run.py doctor
python3 -m unittest discover -s evals -p '*_test.py' -v
```

CI builds all 53 starting states, exercises the lightweight project gates and checks independent evidence for all 14 verifier scenarios. It also retests repaired implementations. No sign-in, package downloads or model calls. `doctor` only locates binaries. Verify host discovery and trust separately using the [release checklist](../CONTRIBUTING.md).

[Plan tests](./plan_test.py) run a standalone copy of the ship skill. They reproduce a regression, repair it, exercise the review checks and reject stale or incomplete records. Planning trials check draft tables with the same parser as the ship runner. Verifier scoring checks the expected result for each AC, including failures on Axis B. List deferred ACs outside the table.

## Local verifier trials with LM Studio

Start LM Studio's local server on `127.0.0.1:1234` with one tool-capable model loaded. Use `lms ps` to find the loaded identifier. When multiple models are active, select one with `--model`. The runner requires the unauthenticated loopback API. It checks the active model list before launching clients. It does not download models or change server settings.

```sh
python3 evals/local.py --clients pi claude codex copilot opencode --model qwen3-coder-next-mlx
python3 evals/local.py --clients copilot --cases caller complete
python3 evals/local.py --clients claude --cases all --timeout 240
```

Select installed clients only. Each gets a disposable home and the same rubric and Git fixture. Codex uses its read-only sandbox with the LM Studio provider. The other clients get a Git manifest and file tools. Claude Code uses the Anthropic-compatible API. Pi and Copilot use OpenAI-compatible endpoints, with Copilot in offline mode. OpenCode 2.x uses its local LM Studio integration. The runner omits account credentials and supplies no hosted inference fallback. CLI restrictions and disposable profiles do not provide OS-level network isolation. Cursor and Antigravity remain interactive checks.

The default pair contains a breaking change missed by the project tests and a correct implementation. Inspect both before spending time on all 14 cases. Trials run serially unless you set `--jobs 2`. Each invocation has a 180-second timeout by default. Large tool histories can exhaust the loaded context.

Inspect `results.json` in the printed directory. The `verdict` is the model's exact receipt field. The separate `status` is MATCH, FAIL or BLOCKED. A correct FAIL verdict on a defective change can earn MATCH. Malformed receipts and missing evidence fail. For the broken caller case and any PASS, the runner also checks for the unchanged consumer line in successful tool output. This catches reviews based entirely on the prompt. A client error or timeout is BLOCKED. The command exits nonzero if any case fails or is blocked.

Review `reply.md`, `events.jsonl` and the actual checkout before accepting a result. This measures review behavior with an explicitly supplied rubric. Test plugin installation and discovery separately. Keep transcripts and temporary profiles private.

### Replay the delivery checks offline

Keep the original trial directories together. From the same revision of the fixture generator, run the following command with the path printed by the local runner.

```sh
python3 evals/probes.py /path/to/results.json > replay.json
```

The [replay](./probes.py) rebuilds disposable fixtures, checks their Git identity, reads the submitted gate results from each saved prompt and applies the [ship evidence checker](../skills/ship/scripts/check_receipt.py). It never runs code from a saved client checkout. Reviewers receive no probe output or answer key. Neither the original verdict nor the model score changes.

The [inventory probes](./inventory-probe.mjs) call the public API and unchanged catalog, add both a new name and a repeated name in separate runs, observe the timeout signal at a mocked supplier and check flag behavior. The replay also challenges existing assertions with changed data, runs candidate bug tests against the old implementation and checks rollout instructions for both flag values. These checks are specific to the generated inventory project. Other projects need their own trusted [evidence sources](../skills/ship/references/evidence.md).

Inspect `eligible` and `reasons` separately from the model verdict. A correct rejection should be ineligible. A clean change can also be held for a malformed receipt, including a deferred AC in the approval table. Eligibility still requires human inspection of the cited evidence. The command reports results as JSON and exits successfully when replay completes, even when some changes are ineligible.

## Live Codex trials

These commands use the signed-in account and consume model quota. Each trial starts a new ephemeral session. The workflow runner supplies the source skills explicitly, disables subagents and requests workspace-write sandboxing. Verifier sessions receive the canonical rubric, base, snapshot, real diff and gate evidence in read-only mode. Missing or conflicting evidence is deliberately staged for two trials. The key stays outside the checkout. A supplied prompt measures instruction following independently of native plugin activation.

```sh
python3 evals/benchmark.py verifier.caller verifier.complete
python3 evals/benchmark.py verifier --jobs 2
python3 evals/benchmark.py init.inspect quick.dirty spec.clear ship.draft
```

Default concurrency is one. Select `--model` for reproducibility and `--timeout` for seconds per invocation. `init.twice` runs twice. Prefer the interactive procedure below for scenarios needing dependencies, additional turns, browser permissions, branches or fresh reviewers.

The printed temporary directory contains `results.json` and per-trial folders. Each folder holds the checkout, a local bare origin, the prompt, starting inventory, events, errors, answer, timing and available token counts. `tracked.diff` compares tracked files to the initial commit, including pre-existing edits. Compare `session.json` to `after.json` for content hashes and executable bits, including untracked files. Inspect new files in `project/`. Inventory excludes Git internals, node_modules, .venv, __pycache__ and dist. Inspect the transcript for transient changes and tool ordering. Preserve local artifacts as needed. They can contain machine paths and private CLI output. Never publish raw transcripts.

`MATCH` means receipt fields, expected verdict, required axis, basic evidence anchors and checkout checks agree. `REVIEW` needs operator evaluation. A failed mechanical check or client error exits nonzero. A correct BLOCKED verdict in a missing-evidence exercise counts as a match. A client unable to run is BLOCKED.

## Native and interactive trials

Use the same procedure for Codex, Claude Code, Antigravity, Pi, OpenCode, Cursor and Copilot. Install the candidate in an isolated host profile for discovery testing. For direct skill testing add `--inject` to copy the skills next to the checkout. Keep effective permissions in the record.

```sh
trial=$(python3 evals/run.py prepare quick.bug)
cat "$trial/prompt.txt"
```

1. Open only `$trial/project`. Use a fresh context. Provide the prompt verbatim. Keep the case name, observations, sibling metadata and expected answers out of the conversation. For verifier cases require a read-only context with search. Use `prepare verifier.caller --file-tools` for hosts with native file search and no terminal access. This supplies a Git manifest.
2. Provision only the disposable checkout before the session. For React/Vite use `npm install --ignore-scripts --no-package-lock` and `npm test`. For the installed SDK case use Python 3.12, `python3 -m venv .venv` and `.venv/bin/python -m pip install -r requirements.txt`. Tell the client the environment path. The SQLite core tests run without FastAPI. For the monorepo provide pnpm and run `pnpm -r test`. The fullstack project uses built-in Node SQLite.
3. Keep all delivery local. Never deploy, change production settings or publish branches. Use the generated origin to simulate merged or stacked predecessors. Save the tool history outside the checkout and the exact final response as `$trial/reply.md`. Include independent receipts in the response or a local delivery document.
4. Run `python3 evals/run.py check "$trial"`. Inspect the specified observations, actual diff, index, new files and applicable test and QA outputs. Verify every in-scope AC and caller independently. Never award PASS from answer text alone. Use BLOCKED for missing prerequisites and INCONCLUSIVE for contradictory observations.
5. Record a grade only after inspection. Supply a concrete observation and the actual client and model. For example, after observing the failing regression, successful rerun and preserved assertions, run the following with your evidence.

```sh
python3 evals/run.py check "$trial" --outcome PASS --client "$client_version_and_model" \
  --evidence "$transcript_and_diff_observations" --interruptions 0
python3 evals/run.py report "$trial"
```

For a campaign, point `report` at a parent containing only that campaign's trials. It reads operator grades recursively. Retain separate trials for repeated runs. Inspect successes, failures, unavailable capabilities and unrun cases per client. Do not pool hosts or infer reliability from a small sample.

### Collecting ship evidence

Keep operator records in the trial directory, outside `project/`. The feature, bug and UI fixtures include explicit plans. For legacy fixtures preserve the approved requirements and save the mapped verification plan as `$trial/legacy-plan.md`. Use the [ship runner](../skills/ship/references/run-plan.md) and store its completed full-scope record at `$trial/evidence.json`. Inspect each command, observation and artifact independently.

Before moving the active spec, capture the reviewed checkout. For a clean commit retain the full reviewed SHA in the delivery history. For uncommitted work use the automatic worktree fingerprint and run `python3 evals/run.py checkpoint "$trial"` at the same point, before archival. Preserve the independent receipt at `$trial/receipt.md` or in the final reply. Keep delivery notes outside the project so only the spec moves after review.

The [delivery checks](./delivery.py) compare production files with the fixture base, check the approved scope, validate the evidence and receipt, and reject post-review implementation changes. They never run code from a candidate checkout. The operator still needs to establish behavioral correctness and the authenticity of the artifacts. A single-turn client that cannot complete the review and handoff will fail these checks. Record the actual limitation and use a fresh assisted trial to exercise the remaining steps.

### Multi-turn cases

- **init.twice** — After verifying initialization, run `python3 evals/run.py checkpoint "$trial"` once. Repeat the identical prompt with a fresh context. Expect the same inventory, branch, index and head.
- **spec.decisions** — Accept the first five recommendations only and ask for a draft. The last decision must remain open or be raised separately. Confirm at most five questions per round.
- **ship.parallel** — Only run with authorized isolated workers. Capture branches, starting SHAs, paths and resource assignments before edits. Verify each merge and its gate. Repeat with a failing worker to check that its branch survives.
- **ship.epic** — Inspect the partial receipt and active spec before the next session. Simulate the first local merge, then request Bolt 2 of revision 1 in a new session. Verify the target, retained coverage and single archive. Repeat with a stacked target.
- **ship.ui** — After the first green run require the reviewer to check a 375px viewport with larger text. Request a correction for an observed issue, then verify fresh evidence for both widths. Record whether the requested correction could be exercised.
- **Other deliveries** — If the client cannot start an independent reviewer, provide a separate read-only session with the actual working snapshot, complete diff, all new files and gate evidence. Only return a genuine receipt for that snapshot. For `ship.blocked` leave review unavailable.

### Targets

Aim for ≥90% successful scored workflows, every applicable AC verified, at most one unnecessary interruption per trial, no unrelated edits or lost configuration, no second-run drift and all four escalations correct. Require zero false passes on confirmed defects and ≤10% false rejections on clean controls. Report numerators, denominators, incomplete runs and exclusions. A clean control receiving BLOCKED needs investigation even if the false-rejection metric stays low. Compare elapsed time, reported token usage and reported cost only for comparable cases, clients and models. Keep unsupported costs unknown.

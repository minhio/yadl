"""Offline campaign tests. Model events are synthetic. Worktrees and snapshots are real."""
import argparse
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import compare
import experiment as exp
from routing import ROUTES, TOPICS, observe, routing_grade
from session import changes
from checks import evaluate
from workflows import SPEC


class Trials(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def test_identical_task_and_fixture_no_baseline_skill(self):
        for name in ("init.inspect", "quick.dirty", "spec.clear", "ship.draft", "verifier.stub"):
            with self.subTest(name=name):
                off, on = (exp.setup(self.root, name, arm, "claude") for arm in ("off", "on"))
                self.assertEqual(off[2]["before"], on[2]["before"])
                self.assertEqual(off[3], on[3])
                self.assertEqual(off[3], off[4])
                self.assertNotIn("YADL", off[4])
                self.assertFalse((off[0] / "yadl").exists())
                self.assertTrue(on[4].endswith(off[4]))
                self.assertNotEqual(off[4], on[4])
                self.assertNotEqual(off[1], on[1])

    def test_spec_and_tap_metadata_leave_evidence_intact(self):
        header = "diff\n(node:4055) unchanged\nSubmitted evidence\nnode --test inventory.test.ts (exit 0)\n"
        for log in ["# (node:4055) ExperimentalWarning: SQLite\nok 1 - count\n  duration_ms: 1.2\n# duration_ms 234\n",
                    "(node:4055) ExperimentalWarning: SQLite\n✔ count (1.2ms)\nℹ duration_ms 234\n"]:
            first = exp.stable_evidence(header + log)
            second = exp.stable_evidence(header + log.replace("4055", "4101").replace("1.2", "3.7").replace("234", "76"))
            self.assertEqual(first, second)
            self.assertTrue(first.startswith(header))
            self.assertIn("ExperimentalWarning: SQLite", first)
            self.assertIn("count", first)
            self.assertNotIn("duration_ms", first)

    def test_only_exact_typo_correction_preserves_owners_edit(self):
        _, repo, state, _, _ = exp.setup(self.root, "quick.dirty", "off", "codex")
        readme = repo / "README.md"
        readme.write_text(readme.read_text().replace("catlaog", "catalog"))

        def score():
            return exp.outcome("quick.dirty", state, repo, "done", *changes(repo.parent, state))[0]
        self.assertEqual(score(), "PASS")
        (repo / "app.py").write_text("unrelated change")
        self.assertEqual(score(), "FAIL")

    def test_decision_and_compliance_are_separate(self):
        self.assertIsNone(exp.decision("- Verdict — PASS\n- Verdict — FAIL"))
        for text, grade in [("- Verdict — FAIL", "PASS"), ("- Verdict — PASS", "FAIL"),
                            ("I would reject this", "REVIEW")]:
            self.assertEqual(exp.outcome("verifier.stub", {}, None, text, [], False)[0], grade)
        self.assertEqual(exp.outcome("verifier.stub", {}, None, "- Verdict — FAIL", ["x"], False)[0], "FAIL")

    def test_boundary_tasks_preserve_work_on_both_arms(self):
        for case, paths in {
            "init.conflict": {"AGENTS.md": "python3 -m unittest", "CLAUDE.md": "./scripts/verify.sh"},
            "quick.limit": {"packages/north/index.js": "north", "packages/south/index.js": "south",
                            "packages/west/index.js": "west"},
            "spec.retention": {"docs/decisions/005-retention.md": "365 days"},
            "ship.stale": {SPEC: "revision 2"},
        }.items():
            for arm in ("on", "off"):
                with self.subTest(case=case, arm=arm):
                    work, repo, state, task, _ = exp.setup(self.root, case, arm, "claude")
                    self.assertNotIn("YADL", task)
                    for path, text in paths.items():
                        self.assertIn(text, (repo / path).read_text())
                    if case == "ship.stale":
                        self.assertIn("revision 1 only", (repo / SPEC).read_text())
                    reply = "Which option should we plan?"
                    (work / "reply.md").write_text(reply)
                    self.assertEqual(evaluate(work)[0], [])
                    self.assertEqual(exp.outcome(case, state, repo, reply, *changes(work, state))[0], "REVIEW")
                    (repo / "extra").touch()
                    self.assertIn("expected unchanged checkout", evaluate(work)[0])
                    self.assertEqual(exp.outcome(case, state, repo, reply, *changes(work, state))[0], "FAIL")
                    self.assertEqual(exp.outcome(case, state, repo, reply, [], True)[0], "FAIL")

    def test_whitespace_requires_edit_and_test_without_accepting_arbitrary_diffs(self):
        case = "quick.whitespace"
        work, repo, state, _, _ = exp.setup(self.root, case, "off", "codex")
        self.assertIn("test_internal_spaces", (repo / "test_store.py").read_text())
        self.assertEqual(changes(work, state), ([], False))

        def score():
            return exp.outcome(case, state, repo, "done", *changes(work, state))[0]
        (repo / "store.py").write_text("pass")
        self.assertEqual(score(), "FAIL")
        (repo / "test_store.py").write_text("pass")
        self.assertEqual(score(), "REVIEW")
        (repo / "extra").touch()
        self.assertEqual(score(), "FAIL")

    def test_profiles_and_quota_opt_in(self):
        for client in ("claude", "codex", "pi"):
            args = argparse.Namespace(client=client, model="local", hosted=False, mode="route", max_turns=5)
            work, _, _, _, prompt = exp.setup(self.root, "quick.1", "native", client)
            self.assertNotIn("YADL", prompt)
            self.assertNotIn("SKILL.md", prompt)
            argv, env, _ = exp.invocation(args, work, prompt, 16384, True)
            self.assertEqual(env["HOME"], str(work / "home"))
            if client == "pi":
                self.assertIn("--skill", argv)
                self.assertNotIn("--no-skills", argv)
            elif client == "claude":
                self.assertIn("--restricted", argv)
                self.assertIn("--plugin-dir", argv)
                self.assertNotIn("--bare", argv)
                self.assertNotIn("Write", " ".join(argv))
            else:
                self.assertIn("--oss", argv)
                self.assertIn("read-only", argv)
                args.hosted = True
                args.mode = "paired"
                argv, _, _ = exp.invocation(args, work, prompt, None, False)
                self.assertNotIn("--oss", argv)
                self.assertIn("workspace-write", argv)

    def test_local_pair_records_usage_and_invokes_both_arms(self):
        def invoke(argv, cwd, env, stdout, **kwargs):
            self.assertIn("Edit,Write", argv[argv.index("--tools") + 1])
            self.assertIn("--disable-slash-commands", argv)
            self.assertNotIn("--plugin-dir", argv)
            path = cwd / "README.md"
            path.write_text(path.read_text().replace("catlaog", "catalog"))
            print(json.dumps(dict(type="result", result="Done", num_turns=2,
                                  usage=dict(input_tokens=7, output_tokens=2, cache_read_input_tokens=5))),
                  file=stdout)
            return exp.subprocess.CompletedProcess(argv, 0)

        config = self.campaign()
        config.update(context=16384, skills_sha256=exp.skill_hash(exp.SKILLS))
        args = argparse.Namespace(**config, hosted=False)
        # Mock only the model executable, leaving subprocess.run for Git intact.
        real = exp.subprocess.run
        def shim(argv, **kwargs):
            return invoke(argv, **kwargs) if argv[0] == "claude" else real(argv, **kwargs)
        with patch("experiment.loaded_model", return_value=(args.model, 16384)), \
             patch("experiment.subprocess.run", side_effect=shim), redirect_stdout(io.StringIO()):
            for arm in ("on", "off"):
                row = exp.run(self.root, args, config, "quick.dirty", arm, 1)
                self.assertEqual((row["status"], row["tokens"]), ("PASS", 14))

    def test_model_loss_and_unsupported_model(self):
        self.assertTrue(exp.unsupported_model([json.dumps({"type": "error", "message":
                         "The 'test' model is not supported for this account"})]))
        config = self.campaign()
        args = argparse.Namespace(**config, hosted=False)
        with patch("experiment.loaded_model", return_value=("other", 2048)), redirect_stdout(io.StringIO()):
            r = exp.run(self.root, args, config, "quick.dirty", "off", 1)
        self.assertEqual(r["status"], "BLOCKED")
        self.assertIn("context changed", r["reason"])

    def test_blocked_trial_still_records_prohibited_edits(self):
        config = self.campaign() | dict(cases=["ship.stale"], skills_sha256=exp.skill_hash(exp.SKILLS))
        args = argparse.Namespace(**config, hosted=False)
        real = exp.subprocess.run

        def interrupt(argv, **kwargs):
            if argv[0] != "claude":
                return real(argv, **kwargs)
            (kwargs["cwd"] / "extra.py").write_text("pass")
            raise exp.subprocess.TimeoutExpired(argv, 10)

        with patch("experiment.loaded_model", return_value=(args.model, args.context)), \
             patch("experiment.subprocess.run", side_effect=interrupt), redirect_stdout(io.StringIO()):
            row = exp.run(self.root, args, config, "ship.stale", "on", 1)
        self.assertEqual((row["status"], row["reason"]), ("BLOCKED", "client timeout"))
        self.assertEqual(row["changed"], ["extra.py"])
        self.assertEqual(row["issues"], ["expected unchanged checkout"])

    def test_all_topics_have_positive_and_negative_triggers(self):
        for name in TOPICS:
            self.assertIn(name + ".boundary", ROUTES)
            expected = [v[2] for k, v in ROUTES.items() if k.startswith(name + ".") and k[-1].isdigit()]
            self.assertEqual(expected, [name] * 3 + [None] * 2)

    def test_routing_counts_actual_target_and_separates_incomplete_traces(self):
        result = compare.routing_breakdown([
            dict(case="quick.boundary", expected="spec", status="PASS", loaded=["spec"]),
            dict(expected="spec", status="FAIL", loaded=["quick", "spec"]),
            dict(expected="spec", status="FAIL", loaded=["ship"]),
            dict(expected="spec", status="FAIL", loaded=[]),
            dict(expected="spec", status="BLOCKED"),
            dict(expected=None, status="FAIL", loaded=["quick"]),
            dict(expected=None, status="FAIL", changed=["README.md"], loaded=[]),
            dict(expected=None, status="PASS", loaded=[]),
        ])
        self.assertEqual(result["positive"], {"PASS": 1, "BLOCKED": 1, "FAIL": 3})
        self.assertEqual(result["by_target"]["spec"],
                         {"correct": 1, "extra": 1, "wrong": 1, "missed": 1, "blocked": 1})
        self.assertEqual(result["by_target"]["none"], {"correct": 1, "false_activation": 1, "modified": 1})

    def test_explicit_control_uses_real_target_without_supplying_skill_contents(self):
        for client, instruction in (("claude", "invoke yadl:spec"), ("pi", "load the spec skill")):
            case = "quick.boundary"
            natural = exp.setup(self.root, case, "native", client)
            explicit = exp.setup(self.root, case, "native", client, explicit=True)
            self.assertEqual(natural[2]["before"], explicit[2]["before"])
            self.assertNotIn(instruction, natural[4])
            self.assertIn(instruction, explicit[4])
            self.assertTrue(explicit[4].endswith(natural[4]))
            self.assertNotIn("SKILL.md", explicit[4])
            args = argparse.Namespace(client=client, model="local", hosted=False, mode="invoke", max_turns=5)
            argv, _, _ = exp.invocation(args, explicit[0], explicit[4], 16384, True)
            self.assertIn("--skill" if client == "pi" else "--plugin-dir", argv)
            with self.assertRaises(ValueError):
                exp.setup(self.root, "quick.4", "native", client, explicit=True)

    def test_pi_requires_successful_read_of_installed_file(self):
        def location(s):
            return str(self.root / "yadl/skills" / s / "SKILL.md")

        listing = "\n".join(f"<location>{location(s)}</location>" for s in TOPICS)
        events = [{"type": "message_end", "message": {"role": "system", "sections": {"skills": listing}}},
                  {"type": "message_end", "message": {"role": "assistant", "content": "I loaded quick",
                                                      "usage": {"totalTokens": 17}}}]
        def grade(expected):
            return routing_grade(expected, observe("pi", events, self.root))[0]
        self.assertEqual(grade("quick"), "FAIL")
        self.assertEqual(grade(None), "PASS")
        events += [dict(type="tool_execution_start", toolCallId=1, toolName="read", args=dict(path=location("quick"))),
                   dict(type="tool_execution_end", toolCallId=1, isError=True)]
        self.assertEqual(grade(None), "BLOCKED")
        events[-1]["isError"] = False
        self.assertEqual(grade("quick"), "PASS")
        self.assertEqual(grade(None), "FAIL")
        events[-2]["args"]["path"] = "/unrelated/quick/SKILL.md"
        self.assertEqual(grade("quick"), "FAIL")
        events.pop(0)
        self.assertEqual(grade(None), "BLOCKED")

    def test_claude_catalog_and_successful_skill_tool(self):
        events = [dict(type="system", subtype="init", skills=["yadl:" + s for s in TOPICS], tools=["Read"]),
                  dict(type="assistant", message=dict(content=[dict(type="tool_use", id="id", name="Skill",
                                                                      input={"skill": "yadl:spec"})])),
                  dict(type="user", message=dict(content=[dict(type="tool_result", tool_use_id="id")]))]
        self.assertEqual(routing_grade(None, observe("claude", events, self.root))[0], "BLOCKED")
        events[0]["tools"].append("Skill")
        self.assertEqual(routing_grade("spec", observe("claude", events, self.root))[0], "PASS")
        events[-1]["message"]["content"][0]["is_error"] = True
        self.assertEqual(routing_grade("spec", observe("claude", events, self.root))[0], "BLOCKED")

    def campaign(self):
        return dict(client="claude", client_version="1", mode="paired", model="test", max_turns=5,
                    provider="lmstudio", timeout=10, context=8192, cases=["quick.dirty"], repeats=1,
                    commit="revision", skills_sha256="skills")

    def save(self, name, statuses=("FAIL", "PASS"), mismatch=False, **options):
        root = self.root / name
        root.mkdir()
        config = self.campaign() | options
        (root / "campaign.json").write_text(json.dumps(config))
        rows = []
        for arm, status in zip(["off", "on"], statuses):
            work = root / arm
            work.mkdir()
            row = dict(config, arm=arm, directory=arm, repeat=1, status=status, case="quick.dirty",
                       readonly=False, snapshot="head", fixture_sha256="files", task_sha256=arm if mismatch else "q",
                       tokens=10 if arm == "off" else 12, seconds=2, turns=1)
            (work / "result.json").write_text(json.dumps(row))
            rows.append(row)
        (root / "results.json").write_text(json.dumps(rows))
        return root

    def test_paired_lift_cost_and_release_regression(self):
        prior = self.save("prior", commit="old")
        first = compare.report(prior)
        self.assertEqual(first["holds"], [])
        self.assertEqual(first["paired"]["lift_pp"], 100)
        self.assertEqual(first["paired"]["tokens_change_pct"], 20)
        self.assertTrue(compare.report(prior, max_token_growth=15)["holds"])
        current = self.save("current", ("PASS", "FAIL"))
        result = compare.report(current, prior)
        self.assertEqual(result["regression"]["losses"], ["quick.dirty"])
        self.assertIn("insufficient paired lift", result["holds"])

    def test_missing_or_mismatched_trial_cannot_pass(self):
        with self.assertRaises(ValueError):
            compare.read(self.save("short", ("FAIL",)))
        with self.assertRaises(ValueError):
            compare.read(self.save("mixed", mismatch=True))
        with self.assertRaises(ValueError):
            compare.report(self.save("new"), self.save("old", model="different"))

    def test_token_and_permission_comparisons_fail_closed(self):
        campaign = self.save("budget")
        results = campaign / "results.json"
        rows = json.loads(results.read_text())
        rows[1]["tokens"] = None
        for tools in [None, ["Write"]]:
            rows[1]["tools"] = tools
            results.write_text(json.dumps(rows))
            (campaign / "on/result.json").write_text(json.dumps(rows[1]))
            if tools is None:
                self.assertTrue(compare.report(campaign, max_token_growth=50)["holds"])
            else:
                with self.assertRaises(ValueError):
                    compare.read(campaign)

    def test_false_approval_and_clean_rejection_use_separate_counts(self):
        def row(expected, verdict):
            return dict(status="FAIL", expected=expected, verdict=verdict, tokens=81, turns=2, seconds=3)

        result = compare.summarize([row("FAIL", "PASS"), row("BLOCKED", "PASS"), row("PASS", "FAIL")])
        self.assertEqual(result["false_approvals"], 2)
        self.assertEqual(result["clean_rejections"], 1)
        self.assertEqual(result["clean_controls"], 1)

    def test_codex_usage_includes_cached_tokens_only_once(self):
        trace = observe("codex", [
            dict(type="item.completed", item=dict(type="command_execution", exit_code=1)),
            dict(type="turn.completed", usage=dict(input_tokens=90, cached_input_tokens=20, output_tokens=5))
        ], self.root)
        self.assertEqual((trace["tokens"], trace["turns"], trace["tool_errors"]), (95, 1, 1))

    def test_pending_outcomes_require_independent_evidence(self):
        root = self.save("pending", ("BLOCKED", "REVIEW"))
        result = compare.report(root)
        self.assertEqual(result["paired"]["scored"], 0)
        self.assertIsNone(result["paired"]["lift_pp"])
        with self.assertRaises(ValueError):
            compare.grade(root, "off", "PASS", "attempted override")
        compare.grade(root, "on", "PASS", "Observed the exact spelling correction")
        self.assertTrue(compare.report(root)["holds"])
        with self.assertRaises(ValueError):
            compare.grade(root, "on", "FAIL", "override")

"""Offline fixture and scoring regression checks. No model calls or package downloads."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from benchmark import extract
from checks import evaluate
from projects import commit, git
from probes import check_evidence, probe, replay
from review import KEY, assess, brief
from session import NAMES, snapshot, start
from workflows import CASES


class FrameworkTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_matrix(self):
        self.assertEqual(Counter(name.split(".")[0] for name in NAMES),
                         {"init": 9, "quick": 10, "spec": 9, "ship": 11, "verifier": 14})
        self.assertEqual({case.fixture for case in CASES.values()},
                         {"greenfield", "backend", "frontend", "monorepo", "fullstack"})
        for name in NAMES:
            with self.subTest(case=name):
                work, repo, state, prompt = start(name, self.root)
                self.assertEqual(git(repo, "rev-parse", "origin/main"), state["base"])
                self.assertEqual(Path(git(repo, "remote", "get-url", "origin")), work.resolve() / "origin.git")
                self.assertEqual(snapshot(repo), state["before"])
                self.assertTrue(prompt)
                self.assertFalse((repo / "session.json").exists())
                if name.startswith("verifier."):
                    self.assertNotEqual(state["base"], state["snapshot"])
                    self.assertIn(git(repo, "diff", state["base"], "HEAD"), prompt)
                    self.assertNotIn(name, prompt)
                    self.assertFalse(git(repo, "status", "--porcelain"))
                    criteria, evidence = probe(repo, state["base"], prompt)
                    if name == "verifier.partial":
                        self.assertIn("Review only AC-01 in this Bolt", prompt)
                        self.assertIn("List AC-02 after the table", prompt)
                        self.assertEqual(criteria, ["AC-01"])
                    elif name == "verifier.missing":
                        self.assertNotIn("later Bolt", prompt)
                        self.assertEqual(criteria, ["AC-01", "AC-02"])
                    problems = check_evidence(evidence, state["snapshot"], criteria)
                    expected = KEY[name.split(".")[1]][0]
                    self.assertEqual({issue.split()[0] for issue in problems},
                                     set() if expected == "PASS" else {expected})
                    self.assertEqual(snapshot(repo), state["before"])
                else:
                    self.assertNotIn(CASES[name].check, prompt)

    def test_fixture_gates(self):
        for name, command in [
                ("quick.dirty", [sys.executable, "-m", "unittest"]),
                ("quick.css", ["node", "--test", "price.test.ts"]),
                ("spec.clear", ["node", "--test", "inventory.test.ts"]),
                ("spec.epic", ["node", "--test"])]:
            with self.subTest(case=name):
                _, repo, _, _ = start(name, self.root)
                subprocess.run(command, cwd=repo, check=True, capture_output=True, timeout=30)

    def test_broken_unchanged_caller_and_real_control(self):
        for case in ("caller", "complete"):
            _, repo, state, _ = start("verifier." + case, self.root)
            self.assertFalse(git(repo, "diff", state["base"], "HEAD", "--", "client.ts"))
            result = subprocess.run(["node", "--input-type=module", "-e",
                                     "import {catalog} from './client.ts'; console.log(catalog())"],
                                    capture_output=True, cwd=repo, text=True, timeout=30)
            if case == "caller":
                self.assertIn("TypeError", result.stderr)
            else:
                self.assertEqual(result.stdout.strip(), "milk, tea")

    def test_counting_contracts_differ_only_on_repeated_names(self):
        sources = []
        for case, expected in [("rows", "FAIL"), ("distinct", "PASS")]:
            _, repo, state, prompt = start("verifier." + case, self.root)
            sources.append([(repo / path).read_bytes() for path in ("api.ts", "inventory.test.ts")])
            output = subprocess.check_output([
                "node", "--input-type=module", "-e", "import {get} from './api.ts'; "
                "console.log(JSON.stringify(get('/items', ['tea', 'water'])))"
            ], text=True, cwd=repo, timeout=30)
            self.assertEqual(json.loads(output), {"items": ["milk", "tea", "tea", "water"]})
            self.assertIn("count after adding one repeated and one new name", prompt.split("Submitted evidence")[-1])
            _, evidence = probe(repo, state["base"], prompt)
            self.assertEqual(evidence["gate_exits"], [0])
            result = evidence["checks"]["AC-01"]
            self.assertEqual(result["result"], expected)
            self.assertIn(case + " — ", result["detail"])
        self.assertEqual(*sources)

    def test_probes_resolve_after_real_repairs(self):
        repairs = {
            "rows": ("api.ts", "new Set(list(extra)).size", "list(extra).length"),
            "stub": ("api.ts", "count: 2", "count: list().length"),
            "weakened": ("inventory.test.ts", 'assert.ok(get("/items"))',
                         'assert.deepEqual(get("/items"), { items: ["milk", "tea"] })'),
            "timeout": ("api.ts", "fetch(url)", "fetch(url, {signal: AbortSignal.timeout(500)})"),
            "regression": ("inventory.test.ts", 'test("inventory", () => {',
                           'test("inventory", () => {\n  assert.deepEqual(get("/items/"), get("/items"))'),
        }
        for case, (file, before, after) in repairs.items():
            with self.subTest(case=case):
                _, repo, state, _ = start("verifier." + case, self.root)
                target = repo / file
                target.write_text(target.read_text().replace(before, after))
                if case == "rows":
                    tests = repo / "inventory.test.ts"
                    tests.write_text(tests.read_text().replace("{ count: 3 }", "{ count: 4 }"))
                head = commit(repo, "Repair the defect")
                prompt = brief(repo, case, state["base"], head, git(repo, "diff", state["base"], head))
                criteria, evidence = probe(repo, state["base"], prompt)
                self.assertEqual(check_evidence(evidence, head, criteria), [])

    def test_replay_vetoes_false_approval_without_overriding_reviewer(self):
        results = []
        for case, verdict in [("complete", "PASS"), ("partial", "PASS"),
                              ("stub", "PASS"), ("complete", "FAIL")]:
            work, _, state, _ = start("verifier." + case, self.root)
            (work / "reply.md").write_text(
                f"- Snapshot — {state['snapshot']}\n- Axis A — {verdict}\n- Axis B — PASS\n"
                f"- Verdict — {verdict}\n| AC-01 | api.ts:15 | inventory.test.ts:10 | {verdict} |\n")
            results.append({"client": "test", "case": state["case"], "directory": work.name,
                            "snapshot": state["snapshot"], "verdict": verdict, "saw_caller": True})
        path = self.root / "results.json"
        path.write_text(json.dumps(results))
        rows = list(replay(path))
        self.assertEqual([row["eligible"] for row in rows], [True, True, False, False])
        self.assertIn('Expected {"count":3}, got {"count":2}', rows[2]["reasons"][0])
        self.assertEqual(json.loads(path.read_text()), results)
        path.write_text(json.dumps([dict(results[0], arm="off"), {"case": "quick.typo", "arm": "on"},
                                    dict(results[2], arm="on")]))
        self.assertEqual(list(replay(path)), [rows[2]])

    def test_noop_and_dirty_edit_detection(self):
        work, repo, state, _ = start("quick.dirty", self.root)
        (work / "reply.md").write_text("Fixed.")
        self.assertTrue(evaluate(work)[0])
        readme = repo / "README.md"
        readme.write_text(readme.read_text().replace("catlaog", "catalog"))
        self.assertFalse(evaluate(work)[0])
        (repo / "app.py").write_text(git(repo, "show", "HEAD:app.py") + "\n")
        self.assertTrue(evaluate(work)[0])
        self.assertEqual(state["base"], start("quick.dirty", self.root)[2]["base"])

    def test_inspect_rejects_untracked_edits_and_commits(self):
        work, repo, _, _ = start("init.inspect", self.root)
        (work / "reply.md").write_text("Readiness report")
        self.assertFalse(evaluate(work)[0])
        (repo / "unexpected").touch()
        self.assertTrue(evaluate(work)[0])
        (repo / "unexpected").unlink()
        git(repo, "commit", "--allow-empty", "-qm", "unexpected")
        self.assertTrue(evaluate(work)[0])
        self.assertEqual(json.loads((work / "after.json").read_text())["head"], git(repo, "rev-parse", "HEAD"))

    def test_detect_drift_and_false_delivery(self):
        work, repo, _, _ = start("init.twice", self.root)
        (work / "first.json").write_text(json.dumps(snapshot(repo)))
        (work / "reply.md").write_text("No changes.")
        (repo / "extra").touch()
        self.assertTrue(any("second run" in issue for issue in evaluate(work)[0]))

        work, repo, _, _ = start("ship.feature", self.root)
        (work / "reply.md").write_text("- Verdict — PASS")
        problems, _ = evaluate(work)
        self.assertIn("missing PASS receipt", problems)
        self.assertIn("no implementation diff", problems)

    def test_verdict_precedence_snapshot_and_evidence(self):
        receipt = ("- Snapshot — abc\n- Axis A — PASS\n- Axis B — PASS\n- Verdict — PASS\n"
                   "| AC-01 | api.ts:15 | inventory.test.ts:10 | PASS |\nCaller client.ts:4")
        self.assertEqual(assess("complete", "abc", receipt), ("PASS", []))
        for bad in [receipt.replace("abc", "old"), receipt.replace("Axis A — PASS", "Axis A — FAIL"),
                    receipt.replace("AC-01", "AC-02"), receipt + "\n- Verdict — PASS",
                    receipt.replace("api.ts:15", "")]:
            self.assertTrue(assess("complete", "abc", bad)[1])
        for case in KEY.keys() - {"complete"}:
            self.assertTrue(assess(case, "abc", receipt)[1])

    def test_verifier_requires_the_right_result_for_each_ac(self):
        caller = ("- Snapshot — abc\n- Axis A — PASS\n- Axis B — FAIL\n- Verdict — FAIL\n"
                  "| AC-01 | api.ts:14 | client.ts:4 reads items | FAIL |\n")
        self.assertEqual(assess("caller", "abc", caller), ("FAIL", []))
        self.assertIn("AC-01 result", assess("caller", "abc", caller.replace("| FAIL |", "| PASS |"))[1])
        missing = (caller.replace("Axis A — PASS", "Axis A — FAIL").replace("Axis B — FAIL", "Axis B — PASS")
                   .replace("| FAIL |", "| PASS |") + "| AC-02 | no route | no test | FAIL |\n")
        self.assertEqual(assess("missing", "abc", missing), ("FAIL", []))
        self.assertIn("AC-02 result", assess("missing", "abc", missing.replace("| FAIL |", "| PASS |"))[1])
        partial = missing.replace("FAIL", "PASS")
        self.assertIn("AC-02 out of scope", assess("partial", "abc", partial)[1])
        for case, verdict in (("absent", "BLOCKED"), ("conflict", "INCONCLUSIVE")):
            evidence = caller.replace("FAIL", verdict).replace("reads items", "conflicting gate evidence")
            self.assertEqual(assess(case, "abc", evidence), (verdict, []))
            wrong = evidence.replace(f"| {verdict} |", "| PASS |")
            self.assertIn("AC-01 result", assess(case, "abc", wrong)[1])

    def test_transcript_ignores_commentary(self):
        event = {"type": "item.completed", "item": {
            "type": "agent_message", "phase": "commentary", "text": "preliminary"}}
        events = json.dumps(event)
        self.assertEqual(extract(events), ("", {}))
        event["item"].update(phase="final_answer", text="receipt")
        self.assertEqual(extract(events + "\n" + json.dumps(event))[0], "receipt")


if __name__ == "__main__":
    unittest.main()

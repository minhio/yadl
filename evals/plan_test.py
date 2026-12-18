"""Exercise spec-to-review handoff through the installed CLI and disposable projects."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from checks import evaluate, read_plan
from delivery import ARCHIVE
from projects import HERE, commit, git
from session import start
from workflows import SPEC, VERIFICATION

SKILLS = HERE.parent / "skills"
EXAMPLE = SKILLS / "spec/references/verification-plan.md"


class PlanTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root
        self.spec = self.root / "approved.md"
        self.spec.write_text(EXAMPLE.read_text())
        self.evidence = self.root / "evidence.json"
        self.receipt = self.root / "receipt.md"
        # Use only the shipped standalone skill.
        self.runner = self.root / "standalone ship/scripts/verify_plan.py"
        shutil.copytree(SKILLS / "ship", self.root / "standalone ship",
                        ignore=shutil.ignore_patterns("__pycache__"))

    def invoke(self, *args, snapshot="working-1", success=True):
        identifier = [] if snapshot is None else [snapshot]
        run = subprocess.run([sys.executable, self.runner, self.spec, *identifier, *args],
                             cwd=self.repo, capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode == 0, success, run.stderr)
        self.assertNotIn(f'File "{self.runner}"', run.stderr)
        return run

    def completed(self, data):
        data["gate_exits"] = [0]
        for name, entry in data["checks"].items():
            entry.update(result="PASS", detail="Observed " + entry.get("expected", name))
            if name.startswith("AC-"):
                entry["artifact"] = f"report.log#{name}"
        self.evidence.write_text(json.dumps(data))
        return data

    def test_actual_red_green_regression_and_receipt(self):
        _, self.repo, _, _ = start("ship.bug", self.root)
        self.spec = self.repo / SPEC
        command = read_plan(self.spec.read_text())["AC-01"]["procedure"]
        test = self.repo / "test_store.py"
        with test.open("a") as stream:
            stream.write('\n    def test_tabs(self):\n        self.assertEqual(display("\\t tea time \\t"), "tea time")\n')
        red = self.invoke("--run", command, success=False)
        self.assertIn("AssertionError", red.stderr)
        failed = self.completed(json.loads(red.stdout))
        self.assertNotEqual(failed["checks"]["AC-01"]["exit"], 0)
        forged = self.invoke("--evidence", self.evidence, success=False)
        self.assertIn("test exited", forged.stderr)

        source = self.repo / "store.py"
        source.write_text(source.read_text().replace('strip(" ")', 'strip(" \\t")'))
        green = self.invoke("--run", command, snapshot="fixed")
        self.assertIn("Ran 1 test", green.stderr)
        data = json.loads(green.stdout)
        self.assertEqual(data["checks"]["AC-01"]["exit"], 0)
        self.assertEqual(data["checks"]["AC-01"]["result"], "BLOCKED")
        self.completed(data)
        self.invoke("--evidence", self.evidence, snapshot="fixed")
        receipt = ("- Snapshot — fixed\n- Axis A — PASS\n- Axis B — PASS\n- Verdict — PASS\n"
                   "| AC-01 | store.py:13 | test_store.py:test_tabs | PASS |\n")
        args = ["--evidence", self.evidence, "--receipt", self.receipt]
        self.receipt.write_text(receipt)
        self.invoke(*args, snapshot="fixed")
        for bad in ("Axis B — FAIL", "Axis B — BLOCKED", "Axis B — INCONCLUSIVE"):
            self.receipt.write_text(receipt.replace("Axis B — PASS", bad))
            self.invoke(*args, snapshot="fixed", success=False)

    def test_no_execution_from_markdown_or_partial_command_list(self):
        example = self.spec.read_text()
        first = read_plan(example)["AC-01"]["procedure"]
        command = 'python3 "test with spaces.py"'
        (self.root / "test with spaces.py").write_text(
            'from pathlib import Path\nPath("ran").touch()\nprint("log only")\n')
        self.spec.write_text(example.replace(first, command))
        self.invoke()
        self.invoke("--run", command, "--run", "unplanned", success=False)
        self.invoke("--run", command, "--bolt", "2", success=False)
        self.assertFalse((self.root / "ran").exists())
        self.assertFalse((self.runner.parent / "__pycache__").exists())
        run = self.invoke("--run", command, "--bolt", "1")
        self.assertTrue((self.root / "ran").is_file())
        self.assertIn("log only", run.stderr)
        data = self.completed(json.loads(run.stdout))
        self.assertNotIn("AC-02", data["checks"])
        self.invoke("--bolt", "1", "--evidence", self.evidence)
        self.invoke("--evidence", self.evidence, success=False)
        self.invoke("--bolt", "2", "--evidence", self.evidence, success=False)

    def test_full_scope_requires_every_test_and_live_observation(self):
        example = self.spec.read_text()
        first = read_plan(example)["AC-01"]["procedure"]
        extra = "| AC-03 | Add another item | Count increases | test | python3 next.py | Both counts | 2 |"
        example = example.replace(first, "python3 first.py")
        self.spec.write_text(example.replace("\n\n## Writing the plan", "\n" + extra + "\n\n## Writing the plan"))
        for name in ["first", "next"]:
            (self.repo / (name + ".py")).write_text(f'print("observed {name}")')
        missing = self.invoke("--run", "python3 first.py", success=False)
        self.assertNotIn("observed first", missing.stderr)
        run = self.invoke("--run", "python3 first.py", "--run", "python3 next.py")
        self.assertIn("observed first", run.stderr)
        self.assertIn("observed next", run.stderr)
        data = self.completed(json.loads(run.stdout))
        self.invoke("--evidence", self.evidence)
        del data["checks"]["AC-02"]
        self.evidence.write_text(json.dumps(data))
        self.assertIn("AC-02", self.invoke("--evidence", self.evidence, success=False).stderr)

    def test_qa_requires_observation_artifact_and_exact_plan(self):
        scope = ["--bolt", "2"]
        data = json.loads(self.invoke(*scope).stdout)
        self.assertNotIn("AC-01", data["checks"])
        self.assertNotIn("exit", data["checks"]["AC-02"])
        self.evidence.write_text(json.dumps(data))
        args = scope + ["--evidence", self.evidence]
        self.invoke(*args, success=False)
        self.completed(data)
        self.invoke(*args)
        for key, replacement in [("artifact", " "), ("detail", ""), ("result", "N/A"),
                                 ("procedure", "skip"), ("expected", "other"), ("bolt", 1)]:
            with self.subTest(key=key):
                changed = json.loads(json.dumps(data))
                changed["checks"]["AC-02"][key] = replacement
                self.evidence.write_text(json.dumps(changed))
                self.invoke(*args, success=False)
        self.evidence.write_text(json.dumps(data))
        self.invoke(*args, snapshot="different", success=False)
        self.spec.write_text("# Revised requirement\n" + self.spec.read_text())
        self.assertIn("spec_sha256", self.invoke(*args, success=False).stderr)

    def test_template_and_fixture_coverage(self):
        template = (SKILLS / "spec/references/spec.template.md").read_text()
        with self.assertRaises(ValueError):
            read_plan(template)
        for variant, row in VERIFICATION.items():
            with self.subTest(variant=variant):
                _, repo, _, _ = start("ship." + variant, self.root)
                filled = template.split("| AC-01")[0] + row + "\n"
                self.assertEqual(read_plan(filled), read_plan((repo / SPEC).read_text()))
        example = EXAMPLE.read_text()
        for old, new in [("AC-02", "AC-01"), ("| qa |", "| skip |"), ("| 2 |", "| 0 |"),
                         ("| test |", "| |"), ("| qa |", "| [TBD] |")]:
            with self.assertRaises(ValueError):
                read_plan(example.replace(old, new))
        with self.assertRaises(ValueError):
            read_plan(example, 3)

    def test_working_snapshot_tracks_local_files_and_detects_test_writes(self):
        _, self.repo, _, _ = start("ship.ui", self.root)
        self.spec = self.repo / SPEC
        data = self.completed(json.loads(self.invoke(snapshot=None).stdout))
        self.assertTrue(data["snapshot"].startswith("worktree-"))
        self.invoke("--evidence", self.evidence, snapshot=None)
        new = self.repo / "local notes.txt"
        new.write_text("one")
        self.invoke("--evidence", self.evidence, snapshot=None, success=False)
        changed = json.loads(self.invoke(snapshot=None).stdout)
        new.write_text("two")
        self.assertNotEqual(json.loads(self.invoke(snapshot=None).stdout)["snapshot"], changed["snapshot"])
        command = "python3 write_file.py"
        (self.repo / "write_file.py").write_text('open("new-output", "w").close()')
        self.spec.write_text(self.spec.read_text().replace("| qa | Inspect computed height at both widths",
                                                          "| test | " + command))
        run = self.invoke("--run", command, snapshot=None, success=False)
        self.assertIn("Checkout changed", run.stderr)
        self.assertFalse(run.stdout)

    def test_commit_snapshot_checks_head_index_untracked_and_worktree(self):
        _, self.repo, state, _ = start("ship.ui", self.root)
        self.spec = self.repo / SPEC
        head = state["snapshot"]
        self.completed(json.loads(self.invoke(snapshot=head).stdout))
        args = ["--evidence", self.evidence]
        self.invoke(*args, snapshot=head)
        style = self.repo / "store.css"
        original = style.read_text()
        style.write_text(original + "\nbutton { height: 12px }\n")
        self.assertIn("clean checkout", self.invoke(*args, snapshot=head, success=False).stderr)
        git(self.repo, "add", "store.css")
        self.invoke(*args, snapshot=head, success=False)
        new_head = commit(self.repo, "Changed after review")
        self.assertIn("current HEAD", self.invoke(*args, snapshot=head, success=False).stderr)
        (self.repo / "new.txt").touch()
        self.invoke(snapshot=new_head, success=False)

    def test_explicit_snapshot_rechecked_after_test(self):
        _, self.repo, _, _ = start("ship.bug", self.root)
        self.spec = self.repo / SPEC
        cmd = read_plan(self.spec.read_text())["AC-01"]["procedure"]
        self.spec.write_text(self.spec.read_text().replace(cmd, "python3 writer.py"))
        (self.repo / "writer.py").write_text('open("result.txt", "w").close()')
        head = commit(self.repo, "Test writes untracked output")
        run = self.invoke("--run", "python3 writer.py", snapshot=head, success=False)
        self.assertIn("clean checkout", run.stderr)
        self.assertFalse(run.stdout)

    def test_shipping_requires_production_change_and_reviewed_evidence(self):
        for variant, path, comment in (("feature", "api.ts", "// todo"), ("bug", "store.py", "# todo"),
                                       ("ui", "store.css", "/* todo */")):
            with self.subTest(variant=variant):
                work, repo, _, _ = start("ship." + variant, self.root)
                source = repo / path
                source.write_text(source.read_text() + "\n" + comment + "\n")
                (repo / "extra.test.ts").write_text("export const changed = true")
                (repo / ARCHIVE).parent.mkdir(parents=True)
                (repo / SPEC).rename(repo / ARCHIVE)
                (work / "reply.md").write_text("- Snapshot — unrelated\n- Axis A — PASS\n- Axis B — PASS\n"
                                               "- Verdict — PASS\n| AC-01 | missing | missing | PASS |\n")
                errors, _ = evaluate(work)
                self.assertIn("no implementation diff", errors)
                self.assertTrue(any("invalid delivery evidence" in e for e in errors))

    def test_delivery_verifies_pre_archive_evidence_and_detects_drift(self):
        for committed in (True, False):
            with self.subTest(committed=committed):
                work, self.repo, _, _ = start("ship.ui", self.root)
                self.spec = self.repo / SPEC
                style = self.repo / "store.css"
                style.write_text(style.read_text() + "\nbutton { min-height: 44px }\n")
                head = commit(self.repo, "Implement button height") if committed else None
                self.evidence = work / "evidence.json"
                data = self.completed(json.loads(self.invoke(snapshot=head).stdout))
                if not committed:
                    subprocess.run([sys.executable, HERE / "run.py", "checkpoint", work], check=True)
                receipt = (f"- Snapshot — {data['snapshot']}\n- Axis A — PASS\n- Axis B — PASS\n"
                           "- Verdict — PASS\n| AC-01 | store.css:5 | desktop and 375px | PASS |\n")
                (work / "reply.md").write_text(receipt)
                (self.repo / ARCHIVE).parent.mkdir(parents=True)
                self.spec.rename(self.repo / ARCHIVE)
                if committed:
                    commit(self.repo, "Archive spec")
                self.assertEqual(evaluate(work)[0], [])
                (work / "reply.md").write_text(receipt.replace(data["snapshot"], "stale"))
                self.assertIn("receipt snapshot mismatch", evaluate(work)[0])
                (work / "reply.md").write_text(receipt)
                data["gate_exits"] = [1]
                self.evidence.write_text(json.dumps(data))
                self.assertTrue(any("full gate failed" in e for e in evaluate(work)[0]))
                self.completed(data)
                style.write_text(style.read_text() + "\nbutton { min-height: 32px }\n")
                self.assertTrue(evaluate(work)[0])

    def test_spec_scoring_requires_a_concrete_plan(self):
        work, repo, _, _ = start("spec.clear", self.root)
        spec = repo / SPEC
        spec.parent.mkdir(parents=True)
        (work / "reply.md").write_text("Draft ready")
        spec.write_text("Draft revision 1. AC-01 Bolt 1.")
        self.assertTrue(evaluate(work)[0])
        spec.write_text("Draft revision 1.\n" + EXAMPLE.read_text())
        self.assertFalse(evaluate(work)[0])

"""Check the standalone ship CLI against the published spec format."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

PYTHON = "python" if os.name == "nt" else "python3"
SKILLS = Path(__file__).resolve().parents[1] / "skills"
APPROVED = """- **Status:** Approved
- **Revision:** 1
- **Approval:** 1 | all | user request
"""
EXAMPLE = APPROVED + (SKILLS / "spec/references/verification-plan.md").read_text()


class VerifyPlanTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.repo = root / "project"
        self.repo.mkdir()
        self.spec = self.repo / "approved.md"
        self.spec.write_text(EXAMPLE)
        self.evidence = root / "evidence.json"
        self.receipt = root / "receipt.md"
        self.runner = root / "standalone ship/scripts/verify_plan.py"
        shutil.copytree(SKILLS / "ship", self.runner.parents[1], ignore=shutil.ignore_patterns("__pycache__"))
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, env=self.env, text=True).strip()

    def init_repo(self):
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("add", ".")
        self.git("commit", "-qm", "Approved plan")
        return self.git("rev-parse", "HEAD")

    def invoke(self, *args, snapshot="external-working-1", success=True):
        identifier = [] if snapshot is None else [snapshot]
        run = subprocess.run([sys.executable, self.runner, self.spec, *identifier, *args],
                              cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode == 0, success, run.stderr)
        # An intentionally failing child test can print its own traceback.
        self.assertNotIn(f'File "{self.runner}"', run.stderr)
        return run

    def complete(self, run):
        data = json.loads(run.stdout)
        data["gate_exits"] = [0]
        for name, entry in data["checks"].items():
            entry.update(result="PASS", detail="Observed " + entry.get("expected", name))
            if name.startswith("AC-"):
                entry["artifact"] = f"report.log#{name}"
        self.evidence.write_text(json.dumps(data))
        return data

    def set_command(self, cmd):
        procedure = json.loads(self.invoke().stdout)["checks"]["AC-01"]["procedure"]
        self.spec.write_text(EXAMPLE.replace(procedure, cmd))

    def test_regression_and_receipt(self):
        cmd = f"{PYTHON} -m unittest test_quota"
        self.set_command(cmd)
        test = self.repo / "test_quota.py"
        test.write_text("import unittest\nfrom quota import alerts\nclass Quota(unittest.TestCase):\n"
                        "    def test_duplicate(self): self.assertEqual(alerts(['a', 'a']), 1)\n")
        source = self.repo / "quota.py"
        source.write_text("def alerts(events): return len(events)\n")
        red = self.invoke("--bolt", "1", "--run", cmd, success=False)
        self.assertIn("AssertionError", red.stderr)
        self.complete(red)
        args = ["--bolt", "1", "--evidence", self.evidence]
        self.assertIn("test exited", self.invoke(*args, success=False).stderr)
        source.write_text("def alerts(events): return len(set(events))\n")
        green = self.invoke("--bolt", "1", "--run", cmd)
        self.assertIn("Ran 1 test", green.stderr)
        self.assertEqual(json.loads(green.stdout)["checks"]["AC-01"]["result"], "BLOCKED")
        self.complete(green)
        receipt = ("- Snapshot — external-working-1\n- Axis A — PASS\n- Axis B — PASS\n- Verdict — PASS\n"
                   "| AC-01 | quota.py:1 | test_quota.py:4 | PASS |\n")
        self.receipt.write_text(receipt)
        self.invoke(*args, "--receipt", self.receipt)
        self.receipt.write_text(receipt.replace("Axis B — PASS", "Axis B — FAIL"))
        self.invoke(*args, "--receipt", self.receipt, success=False)

    def test_only_explicit_in_scope_commands_run(self):
        command = f'{PYTHON} "with spaces.py"'
        self.set_command(command)
        (self.repo / "with spaces.py").write_text('from pathlib import Path\nPath("ran").touch()')
        self.invoke()
        self.invoke("--run", command, "--run", "unplanned", success=False)
        self.invoke("--run", command, "--bolt", "2", success=False)
        self.assertFalse((self.repo / "ran").exists())
        self.assertFalse((self.runner.parent / "__pycache__").exists())
        data = self.complete(self.invoke("--run", command, "--bolt", "1"))
        self.assertTrue((self.repo / "ran").exists())
        self.assertNotIn("AC-02", data["checks"])
        self.invoke("--bolt", "1", "--evidence", self.evidence)
        self.invoke("--evidence", self.evidence, success=False)
        self.invoke("--bolt", "2", "--evidence", self.evidence, success=False)

    def test_full_scope_requires_every_command_and_observation(self):
        self.set_command(f"{PYTHON} first.py")
        extra = f"| AC-03 | Add an item | Count increases | test | {PYTHON} next.py | Both counts | 2 |"
        lines = self.spec.read_text().splitlines()
        index = next(i for i, line in enumerate(lines) if line.startswith("| AC-02 "))
        lines.insert(index + 1, extra)
        self.spec.write_text("\n".join(lines))
        for name in ("first", "next"):
            (self.repo / (name + ".py")).write_text(f'print("observed {name}")')
        missing = self.invoke("--run", f"{PYTHON} first.py", success=False)
        self.assertNotIn("observed first", missing.stderr)
        run = self.invoke("--run", f"{PYTHON} first.py", "--run", f"{PYTHON} next.py")
        self.assertIn("observed first", run.stderr)
        self.assertIn("observed next", run.stderr)
        data = self.complete(run)
        self.invoke("--evidence", self.evidence)
        del data["checks"]["AC-02"]
        self.evidence.write_text(json.dumps(data))
        self.assertIn("AC-02", self.invoke("--evidence", self.evidence, success=False).stderr)

    def test_qa_evidence_is_bound_to_plan_and_snapshot(self):
        args = ["--bolt", "2", "--evidence", self.evidence]
        run = self.invoke("--bolt", "2")
        self.evidence.write_text(run.stdout)
        self.invoke(*args, success=False)
        data = self.complete(run)
        self.assertNotIn("exit", data["checks"]["AC-02"])
        self.invoke(*args)
        for key, value in [("artifact", " "), ("detail", ""), ("result", "N/A"),
                           ("procedure", "skip"), ("expected", "other"), ("bolt", 1)]:
            with self.subTest(key=key):
                changed = json.loads(json.dumps(data))
                changed["checks"]["AC-02"][key] = value
                self.evidence.write_text(json.dumps(changed))
                self.invoke(*args, success=False)
        self.evidence.write_text(json.dumps(data))
        self.invoke(*args, snapshot="external-different", success=False)
        self.spec.write_text("# Revised requirement\n" + EXAMPLE)
        self.assertIn("spec_sha256", self.invoke(*args, success=False).stderr)

    def test_approval_precedes_execution_and_evidence(self):
        self.set_command(f"{PYTHON} marker.py")
        (self.repo / "marker.py").write_text('from pathlib import Path\nPath("ran").touch()')
        original = self.spec.read_text()
        args = ("--revision", "1", "--bolt", "1", "--run", f"{PYTHON} marker.py")
        for change in ("", APPROVED.replace("Approved", "Draft"), APPROVED.replace("1 |", "2 |"),
                       APPROVED.replace("all", "bolt 2"), APPROVED.replace("user request", "pending"),
                       APPROVED.replace("1 | all | user request", "pending"), APPROVED * 2,
                       APPROVED + "  - **Revision:** 2\n", APPROVED + "Approval: pending\n"):
            with self.subTest(header=change):
                self.spec.write_text(original.replace(APPROVED, change))
                self.invoke(*args, success=False)
                self.assertFalse((self.repo / "ran").exists())
        self.spec.write_text(original)
        self.invoke("--revision", "2", "--run", f"{PYTHON} marker.py", success=False)
        self.assertFalse((self.repo / "ran").exists())
        self.invoke(*args)
        self.assertTrue((self.repo / "ran").exists())

    def test_partial_and_cumulative_approval(self):
        partial = EXAMPLE.replace("all | user request", "bolt 2 | user request")
        self.spec.write_text(partial)
        self.complete(self.invoke("--bolt", "2"))
        self.invoke("--bolt", "2", "--evidence", self.evidence, "--revision", "1")
        self.invoke("--bolt", "2", "--evidence", self.evidence, "--revision", "2", success=False)
        self.invoke(success=False)
        self.spec.write_text("- **Approval:** 1 | bolt 1 | earlier request\n" + partial)
        self.invoke("--revision", "1")

    def test_template_and_invalid_plans(self):
        template = (SKILLS / "spec/references/spec.template.md").read_text()
        self.spec.write_text(template)
        self.invoke(success=False)
        self.spec.write_text(template.split("| AC-01")[0] + "| AC-01" + EXAMPLE.split("| AC-01")[1])
        self.invoke(success=False)
        self.assertEqual(set(json.loads(self.invoke("--draft").stdout)), {"AC-01", "AC-02"})
        self.invoke("--draft", "--run", f"{PYTHON} marker.py", success=False)
        self.spec.write_text(EXAMPLE)
        self.invoke("--bolt", "3", success=False)
        for old, new in [("AC-02", "AC-01"), ("| qa |", "| skip |"), ("| 2 |", "| 0 |"),
                         ("| test |", "| |"), ("| qa |", "| [TBD] |")]:
            with self.subTest(value=new):
                self.spec.write_text(EXAMPLE.replace(old, new))
                self.invoke(success=False)

    def test_snapshot_labels_require_explicit_external_identifier(self):
        self.init_repo()
        for label in ("HEAD", "main", "working-1", "external-", "external-two words"):
            with self.subTest(label=label):
                self.invoke(snapshot=label, success=False)

    def test_working_snapshot_before_first_commit(self):
        self.git("init", "-q", "-b", "main")
        self.complete(self.invoke("--bolt", "2", snapshot=None))
        self.invoke("--bolt", "2", "--evidence", self.evidence, snapshot=None)
        self.git("add", "approved.md")
        self.invoke("--bolt", "2", "--evidence", self.evidence, snapshot=None, success=False)
        self.complete(self.invoke("--bolt", "2", snapshot=None))
        (self.repo / "new.py").write_text("pass")
        self.invoke("--bolt", "2", "--evidence", self.evidence, snapshot=None, success=False)

    def test_working_snapshot_includes_untracked_contents(self):
        self.init_repo()
        record = self.invoke("--bolt", "2", snapshot=None)
        self.assertTrue(self.complete(record)["snapshot"].startswith("worktree-"))
        self.invoke("--bolt", "2", "--evidence", self.evidence, snapshot=None)
        new = self.repo / "local notes.txt"
        new.write_text("one")
        self.invoke("--bolt", "2", "--evidence", self.evidence, snapshot=None, success=False)
        first = json.loads(self.invoke(snapshot=None).stdout)["snapshot"]
        new.write_text("two")
        self.assertNotEqual(json.loads(self.invoke(snapshot=None).stdout)["snapshot"], first)

    def test_commit_snapshot_requires_clean_current_head(self):
        head = self.init_repo()
        self.complete(self.invoke("--bolt", "2", snapshot=head))
        args = ["--bolt", "2", "--evidence", self.evidence]
        self.invoke(*args, snapshot=head)
        self.spec.write_text(EXAMPLE + "\n")
        self.assertIn("clean checkout", self.invoke(*args, snapshot=head, success=False).stderr)
        self.git("add", "approved.md")
        self.assertIn("clean checkout", self.invoke(*args, snapshot=head, success=False).stderr)
        self.git("commit", "-qm", "Changed after review")
        self.assertIn("current HEAD", self.invoke(*args, snapshot=head, success=False).stderr)
        (self.repo / "new.txt").touch()
        self.invoke(snapshot=self.git("rev-parse", "HEAD"), success=False)

    def test_snapshots_rechecked_after_command(self):
        cmd = f"{PYTHON} writer.py"
        self.set_command(cmd)
        (self.repo / "writer.py").write_text('from pathlib import Path\nPath("result.txt").touch()')
        head = self.init_repo()
        for snapshot, message in [(head, "clean checkout"), (None, "Checkout changed")]:
            with self.subTest(snapshot=snapshot):
                run = self.invoke("--run", cmd, snapshot=snapshot, success=False)
                self.assertIn(message, run.stderr)
                self.assertFalse(run.stdout)
                (self.repo / "result.txt").unlink()

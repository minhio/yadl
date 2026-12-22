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
TEMPLATE = (SKILLS / "spec/references/plan.template.json").read_text()
EXAMPLE = "# Quota alerts\nSee plan.json for the acceptance checks.\n"
APPROVED = {"revision": 1, "scope": "all", "source": "user request"}


class VerifyPlanTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.repo = root / "project"
        self.repo.mkdir()
        self.spec = self.repo / "spec.md"
        self.spec.write_text(EXAMPLE)
        self.plan = self.repo / "plan.json"
        self.document = dict(json.loads(TEMPLATE), status="Approved", approvals=[APPROVED])
        self.save_plan()
        self.evidence = root / "evidence.json"
        self.record = root / "run.json"
        self.receipt = root / "receipt.json"
        self.runner = root / "standalone ship/scripts/verify_plan.py"
        shutil.copytree(SKILLS / "ship", self.runner.parents[1], ignore=shutil.ignore_patterns("__pycache__"))
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, env=self.env, text=True).strip()

    def init_repo(self):
        self.git("init", "-q", "-b", "main")
        for path in self.repo.iterdir():
            if path.is_file():
                path.chmod(0o755 if path.stat().st_mode & 0o100 else 0o644)
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("add", ".")
        self.git("commit", "-qm", "Approved plan")
        return self.git("rev-parse", "HEAD")

    def invoke(self, *args, snapshot="external-working-1", success=True):
        identifier = [] if snapshot is None else [snapshot]
        cli = [json.dumps(arg) if isinstance(arg, list) else arg for arg in args]
        run = subprocess.run([sys.executable, self.runner, self.spec, *identifier, *cli],
                              cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode == 0, success, run.stderr)
        # An intentionally failing child test can print its own traceback.
        self.assertNotIn(f'File "{self.runner}"', run.stderr)
        return run

    def complete(self, run):
        self.record.write_text(run.stdout)
        data = json.loads(run.stdout)
        data["gate_exits"] = [0]
        for name, entry in data["checks"].items():
            entry.update(result="PASS", detail="Observed " + entry.get("expected", name))
            if name.startswith("AC-"):
                entry["artifact"] = f"report.log#{name}"
        self.evidence.write_text(json.dumps(data))
        return data

    def save_plan(self, **overrides):
        self.plan.write_text(json.dumps({**self.document, **overrides}))

    def set_command(self, cmd):
        self.document["criteria"]["AC-01"]["procedure"] = cmd
        self.save_plan()

    def test_regression_and_receipt(self):
        cmd = [PYTHON, "-m", "unittest", "test_quota"]
        self.set_command(cmd)
        test = self.repo / "test_quota.py"
        test.write_text("import unittest\nfrom quota import alerts\nclass Quota(unittest.TestCase):\n"
                        "    def test_duplicate(self): self.assertEqual(alerts(['a', 'a']), 1)\n")
        source = self.repo / "quota.py"
        source.write_text("def alerts(events): return len(events)\n")
        red = self.invoke("--bolt", "1", "--run", cmd, success=False)
        self.assertIn("AssertionError", red.stderr)
        failed = self.complete(red)
        args = ["--bolt", "1", "--evidence", self.evidence]
        self.assertIn("test exited", self.invoke(*args, success=False).stderr)
        failed["checks"]["AC-01"]["exit"] = 0
        self.evidence.write_text(json.dumps(failed))
        self.invoke(*args, success=False)
        source.write_text("def alerts(events): return len(set(events))\n")
        green = self.invoke("--bolt", "1", "--run", cmd)
        self.assertIn("Ran 1 test", green.stderr)
        self.assertEqual(json.loads(green.stdout)["checks"]["AC-01"]["result"], "BLOCKED")
        data = self.complete(green)
        receipt = dict(schema="yadl.receipt.v1", snapshot=data["snapshot"], spec_sha256=data["spec_sha256"],
                       revision=1, bolt=1, axis_a="PASS", axis_b="PASS", verdict="PASS",
                       criteria={"AC-01": dict(implementation="quota.py:1", evidence="test_quota.py:4",
                                               result="PASS")}, review="Quota gate passed, AC-02 deferred.")
        self.receipt.write_text(json.dumps(receipt))
        self.invoke(*args, "--receipt", self.receipt)
        self.invoke(*args, "--receipt", self.receipt, "--receipt", self.receipt, success=False)
        self.invoke(*args, "--evidence", self.evidence, success=False)
        self.invoke(*args, "--native", success=False)
        for invalid in [json.dumps(receipt) + "\n- Axis B:\n  FAIL",
                        json.dumps(receipt).replace('"axis_b":', '"axis_b":"FAIL","axis_b":'),
                        *(json.dumps({**receipt, key: value}) for key, value in
                          [("axis_b", "FAIL"), ("bolt", None), ("bolt", True), ("revision", 2),
                           ("spec_sha256", "a" * 64), ("verdict", "INCONCLUSIVE")])]:
            with self.subTest(receipt=invalid):
                self.receipt.write_text(invalid)
                self.invoke(*args, "--receipt", self.receipt, success=False)
        self.record.unlink()
        self.invoke(*args, success=False)
        self.invoke(*args, "--native")

    def test_arguments_are_literal_and_shared_commands_run_once(self):
        command = [PYTHON, "with spaces.py", "-c", "two words", "", "|", "&&", ";", "$HOME",
                   'a"quote', "line\nbreak", r"C:\tests\case", "--run", "--bolt"]
        (self.repo / "with spaces.py").write_text(
            'import json, sys\nwith open("args.json", "a") as out: json.dump(sys.argv[1:], out)\n')
        self.document["criteria"]["AC-02"].update(method="test", procedure=command)
        self.set_command(command)
        self.invoke("--draft")
        self.assertFalse((self.repo / "args.json").exists())
        data = self.complete(self.invoke("--run", json.dumps(command, separators=(",", ":"))))
        self.assertEqual(json.loads((self.repo / "args.json").read_text()), command[2:])
        for ac in ("AC-01", "AC-02"):
            self.assertEqual(data["checks"][ac]["procedure"], command)
            self.assertEqual(data["checks"][ac]["exit"], 0)
        self.invoke("--evidence", self.evidence)
        data["checks"]["AC-02"]["procedure"].pop()
        self.evidence.write_text(json.dumps(data))
        self.assertIn("changed plan", self.invoke("--evidence", self.evidence, success=False).stderr)

    def test_invalid_procedures_block_before_any_command(self):
        first = [PYTHON, "marker.py"]
        self.set_command(first)
        (self.repo / "marker.py").write_text('from pathlib import Path\nPath("ran").touch()')
        for invalid in ("test command", [], [" "], [1], ["test", None], ["test", ["nested"]],
                        ["test", "bad\0arg"], ["test", "\ud800"]):
            with self.subTest(invalid=invalid):
                self.document["criteria"]["AC-02"].update(method="test", procedure=invalid)
                self.save_plan()
                self.invoke("--draft", success=False)
                self.invoke("--run", first, "--run", json.dumps(invalid), success=False)
                self.invoke("--bolt", "1", "--run", first, success=False)
                self.assertFalse((self.repo / "ran").exists())

    def test_only_explicit_in_scope_commands_run(self):
        command = [PYTHON, "with spaces.py"]
        self.set_command(command)
        (self.repo / "with spaces.py").write_text('from pathlib import Path\nPath("ran").touch()')
        self.invoke()
        self.invoke("--run", command, "--run", ["unplanned"], success=False)
        self.invoke("--run", command, "--bolt", "2", success=False)
        for options in [("--bolt", "2", "--bolt=1"), ("--revision=2", "--revision", "1"),
                        ("--rev", "1"), ("--timeout", "1", "--timeout", "2")]:
            self.invoke(*options, "--run", command, success=False)
        for invalid in ("not JSON", '"one string"', "[]", '[null]', [PYTHON, "with", "spaces.py"],
                        [*command, ""], list(reversed(command))):
            with self.subTest(invalid=invalid):
                self.invoke("--run", invalid, success=False)
        self.assertFalse((self.repo / "ran").exists())
        self.assertFalse((self.runner.parent / "__pycache__").exists())
        data = self.complete(self.invoke("--run", command, "--bolt", "1"))
        self.assertTrue((self.repo / "ran").exists())
        self.assertNotIn("AC-02", data["checks"])
        self.invoke("--bolt", "1", "--evidence", self.evidence)
        self.invoke("--evidence", self.evidence, success=False)
        self.invoke("--bolt", "2", "--evidence", self.evidence, success=False)

    def test_full_scope_requires_every_command_and_observation(self):
        first, second = [PYTHON, "first.py"], [PYTHON, "next.py"]
        self.set_command(first)
        self.document["criteria"]["AC-03"] = dict(given="Add an item", expected="Count increases",
                                                    method="test", procedure=second,
                                                    capture="Both counts", bolt=2)
        self.save_plan()
        for name in ("first", "next"):
            (self.repo / (name + ".py")).write_text(f'print("observed {name}")')
        missing = self.invoke("--run", first, success=False)
        self.assertNotIn("observed first", missing.stderr)
        run = self.invoke("--run", first, "--run", second)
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
        for key, value in [("artifact", " "), ("artifact", "TBD"), ("artifact", "**pending**."),
                           ("detail", "pending"),
                           ("detail", ""), ("result", "N/A"),
                           ("procedure", "skip"), ("expected", "other"), ("bolt", 1)]:
            with self.subTest(key=key):
                changed = json.loads(json.dumps(data))
                changed["checks"]["AC-02"][key] = value
                self.evidence.write_text(json.dumps(changed))
                self.invoke(*args, success=False)
        self.evidence.write_text(json.dumps(data))
        self.invoke(*args, snapshot="external-different", success=False)
        self.set_command([PYTHON, "different.py"])
        self.assertIn("spec_sha256", self.invoke(*args, success=False).stderr)
        self.save_plan(criteria=json.loads(TEMPLATE)["criteria"])
        self.spec.write_text("# Revised requirement\n" + EXAMPLE)
        self.assertIn("spec_sha256", self.invoke(*args, success=False).stderr)

    def test_approval_precedes_execution_and_evidence(self):
        command = [PYTHON, "marker.py"]
        self.set_command(command)
        (self.repo / "marker.py").write_text('from pathlib import Path\nPath("ran").touch()')
        original = self.plan.read_text()
        args = ("--revision", "1", "--bolt", "1", "--run", command)
        marker = self.repo / "ran"
        hidden = ("# Legacy\n- **Status:** Approved\n- **Revision:** 1\n"
                  "- **Approval:** 1 | all | user request\n## Acceptance criteria\n<!--\n"
                  "| ID | Given / when | Observable result | Method | Command or QA steps | Evidence to capture | Bolt |\n"
                  "| --- | --- | --- | --- | --- | --- | --- |\n"
                  f"| AC-01 | Start | Ran | test | {PYTHON} marker.py | Marker | 1 |\n## Handoff\n-->\n")
        self.spec.write_text(hidden)
        self.plan.unlink()
        self.assertIn("Missing plan.json", self.invoke(*args, success=False).stderr)
        self.invoke("--draft", success=False)
        self.assertFalse(marker.exists())
        self.spec.write_text(EXAMPLE)
        for invalid in (hidden, "<!--\n" + original + "\n-->", "```json\n" + original + "\n```",
                        original + original, original.replace('"status":', '"status":"Draft","status":'),
                        original.replace('"AC-02":', '"AC-01":'),
                        original.replace('"scope":', '"scope":"bolt 2","scope":')):
            self.plan.write_text(invalid)
            self.invoke(*args, success=False)
            self.assertFalse(marker.exists())
        for changes in [dict(status="Draft"), dict(status="pending"), dict(revision=True),
                        dict(extra=True), dict(approvals=[]), dict(approvals=[APPROVED, APPROVED]),
                        dict(approvals=[APPROVED, dict(APPROVED, scope="bolt 1")]),
                        *(dict(approvals=[dict(APPROVED, **v)]) for v in
                          [dict(scope="bolt 2"), dict(scope="bolt 9"), dict(revision=2),
                           dict(source="pending"), dict(source="[TBD] later"), dict(extra=True)])]:
            with self.subTest(change=changes):
                self.save_plan(**changes)
                self.invoke(*args, success=False)
                self.assertFalse(marker.exists())
        self.save_plan()
        self.invoke("--revision", "2", "--run", command, success=False)
        self.spec.write_text(EXAMPLE + "[TBD] public response fields")
        self.invoke(*args, success=False)
        self.assertFalse(marker.exists())
        self.spec.write_text(EXAMPLE)
        self.invoke(*args)
        self.assertTrue(marker.exists())

    def test_partial_and_cumulative_approval(self):
        partial = dict(APPROVED, scope="bolt 2")
        self.save_plan(approvals=[partial])
        self.complete(self.invoke("--bolt", "2"))
        self.invoke("--bolt", "2", "--evidence", self.evidence, "--revision", "1")
        self.invoke("--bolt", "2", "--evidence", self.evidence, "--revision", "2", success=False)
        self.invoke(success=False)
        self.save_plan(approvals=[dict(APPROVED, scope="bolt 1"), partial])
        self.invoke("--revision", "1")

    def test_template_and_invalid_plans(self):
        self.spec.write_text((SKILLS / "spec/references/spec.template.md").read_text())
        self.plan.write_text(TEMPLATE)
        self.invoke(success=False)
        self.assertEqual(set(json.loads(self.invoke("--draft").stdout)), {"AC-01", "AC-02"})
        self.invoke("--draft", "--run", [PYTHON, "marker.py"], success=False)
        self.spec.write_text(EXAMPLE)
        self.save_plan()
        self.invoke("--bolt", "3", success=False)
        for shipped_status in ("Shipped", "Shipped (Pending Merge)"):
            self.save_plan(status=shipped_status)
            self.assertIn("AC-01", json.loads(self.invoke("--revision", "1").stdout)["checks"])
        self.save_plan(status="Archived")
        self.invoke("--revision", "1", success=False)
        self.save_plan(status="Draft")
        self.invoke("--draft", success=False)
        self.save_plan(criteria={})
        self.invoke(success=False)
        for fields in [dict(method="skip"), dict(bolt=0), dict(bolt=False), dict(bolt=1.0),
                       dict(procedure=""), dict(procedure=["qa"]), dict(extra=True), dict(capture="[TBD]"), dict(expected=None)]:
            with self.subTest(fields=fields):
                second = dict(self.document["criteria"]["AC-02"], **fields)
                self.save_plan(criteria={**self.document["criteria"], "AC-02": second})
                self.invoke("--bolt", "1", success=False)

    def test_snapshot_labels_require_explicit_external_identifier(self):
        self.init_repo()
        for label in ("HEAD", "main", "working-1", "external-", "external-two words"):
            with self.subTest(label=label):
                self.invoke(snapshot=label, success=False)

    def test_working_snapshot_before_first_commit(self):
        self.git("init", "-q", "-b", "main")
        self.complete(self.invoke("--bolt", "2", snapshot=None))
        self.invoke("--bolt", "2", "--evidence", self.evidence, snapshot=None)
        self.git("add", "spec.md")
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

    def test_commit_snapshot_rejects_normalized_byte_drift(self):
        (self.repo / ".gitattributes").write_bytes(b"*.sh text eol=lf\n")
        script = self.repo / "sample.sh"
        script.write_bytes(b"#!/bin/sh\n")
        script.chmod(0o755)
        head = self.init_repo()
        self.complete(self.invoke("--bolt", "2", snapshot=head))
        script.write_bytes(b"#!/bin/sh\r\n")
        self.git("add", "sample.sh")
        self.assertEqual(self.git("status", "--porcelain"), "")
        run = self.invoke("--bolt", "2", "--evidence", self.evidence, snapshot=head, success=False)
        self.assertIn("clean checkout", run.stderr)
        self.invoke("--bolt", "2", snapshot=None)

    def test_commit_snapshot_with_initialized_submodule(self):
        (self.repo / ".gitattributes").write_bytes(b"*.sh text eol=lf\n")
        (self.repo / "run.sh").write_bytes(b"#!/bin/sh\n")
        (self.repo / "run.sh").chmod(0o755)
        self.init_repo()
        origin = self.repo.parent / "local-source"
        self.git("clone", "-q", "--no-local", ".", str(origin))
        self.git("-c", "protocol.file.allow=always", "submodule", "add", "-q", str(origin), "vendor")
        (self.repo / ".gitmodules").chmod(0o644)
        for path in (self.repo / "vendor").iterdir():
            if path.name != ".git":
                path.chmod(0o755 if path.name == "run.sh" else 0o644)
        self.git("commit", "-qm", "Track local dependency")
        head = self.git("rev-parse", "HEAD")
        self.complete(self.invoke("--bolt", "2", snapshot=head))
        args = ["--bolt", "2", "--evidence", self.evidence]
        self.invoke(*args, snapshot=head)
        child = self.repo / "vendor/run.sh"
        child.write_bytes(b"#!/bin/sh\r\n")
        self.git("-C", "vendor", "add", "run.sh")
        self.assertIn("clean checkout", self.invoke(*args, snapshot=head, success=False).stderr)
        child.write_bytes(b"#!/bin/sh\n")
        self.git("-C", "vendor", "add", "run.sh")
        if os.name != "nt":
            child.chmod(0o744)
            self.assertIn("clean checkout", self.invoke(*args, snapshot=head, success=False).stderr)
            child.chmod(0o755)
        self.invoke(*args, snapshot=head)
        (self.repo / "vendor/spec.md").write_text("modified dependency")
        self.assertIn("clean checkout", self.invoke(*args, snapshot=head, success=False).stderr)

    def test_commit_snapshot_requires_clean_current_head(self):
        head = self.init_repo()
        upper = self.invoke("--bolt", "2", snapshot=head.upper())
        self.assertEqual(json.loads(upper.stdout)["snapshot"], head)
        self.complete(self.invoke("--bolt", "2", snapshot=head))
        args = ["--bolt", "2", "--evidence", self.evidence]
        self.invoke(*args, snapshot=head)
        sub = self.repo / "sub"
        sub.mkdir()
        (sub / "marker.py").write_text('from pathlib import Path\nPath("ran").touch()\n')
        (sub / "marker.py").chmod(0o644)
        self.set_command([PYTHON, "marker.py"])
        sub_head = self.git("add", ".") or self.git("commit", "-qm", "Add subdir fixture") or self.git("rev-parse", "HEAD")
        sub_run = subprocess.run(
            [sys.executable, self.runner, self.spec, sub_head, "--bolt", "1",
             "--run", json.dumps([PYTHON, "marker.py"])],
            cwd=sub, env=self.env, capture_output=True, text=True, timeout=30,
        )
        self.assertNotEqual(sub_run.returncode, 0)
        self.assertIn("Run from the repository root", sub_run.stderr)
        self.assertFalse((sub / "ran").exists())
        self.assertFalse((self.repo / "ran").exists())
        self.complete(self.invoke("--bolt", "2", snapshot=sub_head))
        self.spec.write_text(EXAMPLE + "\n")
        self.assertIn("clean checkout", self.invoke(*args, snapshot=sub_head, success=False).stderr)
        self.git("add", "spec.md")
        self.assertIn("clean checkout", self.invoke(*args, snapshot=sub_head, success=False).stderr)
        self.git("commit", "-qm", "Changed after review")
        self.assertIn("current HEAD", self.invoke(*args, snapshot=sub_head, success=False).stderr)
        (self.repo / "new.txt").touch()
        self.invoke(snapshot=self.git("rev-parse", "HEAD"), success=False)

    def test_snapshots_rechecked_after_command(self):
        cmd = [PYTHON, "writer.py"]
        self.set_command(cmd)
        (self.repo / "writer.py").write_text('from pathlib import Path\nPath("result.txt").touch()')
        head = self.init_repo()
        for snapshot, message in [(head, "clean checkout"), (None, "Checkout changed")]:
            with self.subTest(snapshot=snapshot):
                run = self.invoke("--run", cmd, snapshot=snapshot, success=False)
                self.assertIn(message, run.stderr)
                self.assertFalse(run.stdout)
                (self.repo / "result.txt").unlink()

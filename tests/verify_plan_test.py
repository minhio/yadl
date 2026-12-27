"""Check the standalone ship CLI against the published spec format."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

PYTHON = "python" if os.name == "nt" else "python3"
SKILLS = Path(__file__).resolve().parents[1] / "skills"
TEMPLATE = (SKILLS / "spec/references/plan.template.json").read_text()
EXAMPLE = "# Quota alerts\nSee plan.json for the acceptance checks.\n"
APPROVED = {"revision": 1, "scope": "all", "source": "user request"}

# A real child process for each distinct argument array. Keep observations outside Git.
BATCH_STEP = """\
from pathlib import Path
import subprocess
import sys
import time

step = sys.argv[1]
with Path("../starts").open("a") as trace:
    trace.write(step)
feature = Path("feature")
generated = Path("generated")
if step in ("A", "F"):
    feature.write_text("on")
    sys.exit(7 if step == "F" else 0)
elif step in ("B", "L"):
    value = feature.read_text()
    if step == "B":
        feature.write_text("off")
    sys.exit(value != "on")
elif step in ("C", "D"):
    sys.exit(feature.read_text() != "off")
elif step == "U":
    generated.write_text("on")
elif step == "V":
    value = generated.read_text()
    generated.unlink()
    sys.exit(value != "on")
elif step == "I":
    feature.write_text("on")
    subprocess.run(["git", "add", "feature"], check=True)
    feature.write_text("off")
elif step == "J":
    value = subprocess.check_output(["git", "show", ":feature"])
    subprocess.run(["git", "restore", "--staged", "feature"], check=True)
    sys.exit(value != b"on")
elif step == "T":
    if "--stable" not in sys.argv:
        feature.write_text("on")
    Path("../deadline").write_text(str(time.monotonic() + 3))
    time.sleep(3)
    Path("../awake").touch()
else:
    raise ValueError(step)
"""


class VerifyPlanTest(unittest.TestCase):
    def setUp(self):
        self.new_fixture()

    def new_fixture(self):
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

    def run_cli(self, *args, snapshot):
        identifier = [] if snapshot is None else [snapshot]
        cli = [json.dumps(arg) if isinstance(arg, list) else arg for arg in args]
        return subprocess.run([sys.executable, self.runner, self.spec, *identifier, *cli],
                              cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=30)

    def invoke(self, *args, snapshot="external-working-1", success=True):
        run = self.run_cli(*args, snapshot=snapshot)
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

    def b2_run(self, case, *args):
        run = self.run_cli("--revision", "1", *args, snapshot=None)
        if os.environ.get("YADL_B2_TRACE") == "1":
            marker = self.repo.parent / "started"
            print("B2 " + json.dumps(dict(case=case, narrative=self.spec.read_text(),
                                          argv=list(map(str, run.args)), exit=run.returncode, stdout=run.stdout,
                                          stderr=run.stderr, started=marker.exists())), flush=True)
        return run

    def test_b2_ac01_preview(self):
        self.init_repo()
        plain = "Review minimum: thorough"
        repeat = "Review follow-up: standard"
        standard = "Review minimum: standard"
        for case, lines, minimum, follow_up in [
            ("P", [plain, repeat], "thorough", "standard"),
            ("B", ["**Review minimum:** thorough", repeat], "thorough", "standard"),
            ("L", ["- Review minimum: thorough", repeat], "thorough", "standard"),
            ("I", [plain + " (owner preference)", repeat], "thorough", "standard"),
            ("N", [], "unset", "unset"),
            ("W", [standard, repeat], "standard", "standard"),
            ("R", [standard, "**Review follow-up:** thorough"], "standard", "thorough"),
            ("C", [standard, "Review follow-up: thorough"], "standard", "thorough"),
            ("A", [plain, repeat, "Reason for Thorough is owner preference."], "thorough", "standard"),
            ("minimum-only", [plain], "thorough", "unset"),
            ("follow-up-only", ["- Review follow-up: Deep (payments)"], "unset", "deep"),
            ("mixed", ["REVIEW minimum:\tEleVated ", "Review FOLLOW-UP: DEep"], "elevated", "deep"),
            ("descending", [plain, standard], "thorough", "unset"),
            ("ascending", [standard, plain], "thorough", "unset"),
        ]:
            with self.subTest(case=case):
                text = EXAMPLE + "\n\n".join(lines)
                self.spec.write_text(text)
                run = self.b2_run(case)
                self.assertEqual(run.returncode, 0, run.stderr)
                body = json.loads(run.stdout)
                self.assertEqual(set(body), {"snapshot", "spec_sha256", "bolt", "gate_exits", "checks"})
                original = json.dumps([text, self.document], sort_keys=True, ensure_ascii=False)
                self.assertEqual(body["spec_sha256"], hashlib.sha256(original.encode()).hexdigest())
                self.assertEqual(run.stderr.count("Review floors:"), 1)
                self.assertIn(f"Review floors: minimum={minimum} follow-up={follow_up}", run.stderr.splitlines())

    def test_b2_ac01_before_execution(self):
        command = [sys.executable, "-c", "from pathlib import Path; Path('../started').touch()"]
        self.set_command(command)
        self.init_repo()
        marker = self.repo.parent / "started"
        for case, declaration, field in [
            ("empty", "Review minimum:", "minimum"),
            ("unknown", "**Review follow-up:** custom", "follow-up"),
            ("suffix", "Review minimum: standard\nReview minimum: standard (owner requests thorough", "minimum"),
            ("blank", "Review minimum: thorough ( )", "minimum"),
            ("nested", "Review minimum: standard (one (two))", "minimum"),
            ("trailing", "- Review follow-up: thorough (reason) extra", "follow-up"),
        ]:
            self.spec.write_text(EXAMPLE + declaration)
            for args in [(), ("--run", command)]:
                with self.subTest(case=case, args=args):
                    marker.unlink(missing_ok=True)
                    run = self.b2_run(case, *args)
                    self.assertFalse(marker.exists())
                    self.assertEqual((run.returncode, run.stdout), (1, ""))
                    self.assertIn("BLOCKED", run.stderr)
                    self.assertIn(f"Invalid review {field}", run.stderr)
        marker.unlink(missing_ok=True)
        self.spec.write_text(EXAMPLE + "Review minimum: thorough (owner preference)")
        run = self.b2_run("valid-run", "--run", command)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(marker.exists())
        self.complete(run)
        validated = self.b2_run("round-trip", "--evidence", self.evidence)
        self.assertEqual(validated.returncode, 0, validated.stderr)
        for result in (run, validated, self.invoke("--draft")):
            self.assertNotIn("Review floors:", result.stderr)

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

    def check_batch_record(self, run, actual, logged, criteria, approved, snapshot, initial):
        data = json.loads(run.stdout)
        self.assertEqual(data["snapshot"], snapshot or initial)
        by_command = dict(zip(actual, logged, strict=True))
        for ac, key in zip(criteria, approved, strict=True):
            entry = data["checks"][ac]
            self.assertEqual(entry["exit"], by_command[key])
            if by_command[key]:
                self.assertEqual(entry["result"], "FAIL")
        self.complete(run)
        validation = self.run_cli("--evidence", self.evidence, snapshot=snapshot)
        self.assertEqual(validation.returncode, int(any(logged)), validation.stderr)
        if any(logged):
            self.assertIn("test exited", validation.stderr)
        return validation.returncode

    def assert_batch(self, approved, starts, exits, *, requested=None, selector=None, blocked=None,
                     modified=False, layers=False, stable_timeout=False):
        # Each variant gets a newly committed project and its own external records.
        root = self.repo.parent
        feature = self.repo / "feature"
        notes = self.repo / "notes"
        feature.write_text("base" if modified else "off")
        notes.write_text("base")
        (self.repo / "step.py").write_text(BATCH_STEP)
        commands = {key: [PYTHON, "step.py", key] for key in approved}
        if stable_timeout:
            commands["T"].append("--stable")
        criteria = {f"AC-{i:02d}": dict(given="Selected checkout", expected="Success", bolt=1,
                                          method="test", procedure=commands[key], capture="Child exit")
                    for i, key in enumerate(approved, 1)}
        self.save_plan(criteria=criteria)
        head = self.init_repo()
        if modified:
            feature.write_text("off")
        if layers:
            notes.write_text("staged")
            self.git("add", "notes")
            notes.write_text("pending")
            (self.repo / "extra").write_text("untracked")

        before = self.git("status", "--porcelain")
        initial = json.loads(self.invoke(snapshot=None).stdout)["snapshot"]
        snapshot = {"HEAD": head, "pinned": initial, None: None}[selector]
        args = ["--timeout", "2"] if "T" in approved else []
        for key in requested or approved:
            args.extend(["--run", commands[key]])
        run = self.run_cli(*args, snapshot=snapshot)
        trace = root / "starts"
        actual = trace.read_text() if trace.exists() else ""
        logged = [int(line[5:]) for line in run.stderr.splitlines() if line.startswith("Exit ")]
        after = self.git("status", "--porcelain")
        observed = dict(requested=requested or approved, starts=actual, exits=logged, runner=run.returncode,
                        feature=feature.read_text(), index=self.git("show", ":feature"), status=after,
                        json=bool(run.stdout), diagnostic=run.stderr.splitlines())
        # Inspect even a false pass on the old runner before asserting the corrected stop point.
        if run.stdout:
            observed["validation"] = self.check_batch_record(
                run, actual, logged, criteria, approved, snapshot, initial)

        self.assertEqual(actual, starts, observed)
        self.assertEqual(logged, exits, observed)
        self.assertEqual(run.returncode, int(bool(blocked) or any(exits)), observed)
        if blocked:
            self.assertEqual(run.stdout, "")
            self.assertIn("BLOCKED", run.stderr)
            self.assertIn(blocked, run.stderr)
        else:
            self.assertTrue(run.stdout, observed)
        if modified:
            self.assertIn("M feature", before)
            self.assertEqual(after, before)
        if stable_timeout:
            self.assertEqual(after, before)
        if layers:
            self.assertEqual(after, before)
            self.assertEqual(self.git("show", ":notes"), "staged")
            self.assertEqual(notes.read_text(), "pending")
            self.assertEqual((self.repo / "extra").read_text(), "untracked")
        if "T" in approved:
            self.assertIn("Test timed out", run.stderr)
            deadline = float((root / "deadline").read_text())
            time.sleep(max(0, deadline + 0.2 - time.monotonic()))
            self.assertFalse((root / "awake").exists())
        return observed

    def test_ac01_m01_tracked(self):
        for modified in (False, True):
            with self.subTest(modified=modified):
                if modified:
                    self.new_fixture()
                result = self.assert_batch("AB", "A", [0], modified=modified, blocked="Checkout changed")
                self.assertEqual(result["feature"], "on")

    def test_ac01_m02_pinned(self):
        result = self.assert_batch("AB", "A", [0], selector="pinned", blocked="Working snapshot does not match")
        self.assertEqual(result["feature"], "on")

    def test_ac01_m03_commit(self):
        result = self.assert_batch("AB", "A", [0], selector="HEAD", blocked="requires a clean checkout")
        self.assertEqual(result["feature"], "on")

    def test_ac01_m04_untracked(self):
        self.assert_batch("UV", "U", [0], blocked="Checkout changed")
        self.assertEqual((self.repo / "generated").read_text(), "on")

    def test_ac01_m05_index_only(self):
        result = self.assert_batch("IJ", "I", [0], blocked="Checkout changed")
        self.assertEqual((result["index"], result["feature"]), ("on", "off"))

    def test_ac01_m06_later_writer(self):
        result = self.assert_batch("CAB", "CA", [0, 0], blocked="Checkout changed")
        self.assertEqual(result["feature"], "on")

    def test_ac02_m07_failed_writer(self):
        result = self.assert_batch("FB", "F", [7], blocked="Checkout changed")
        self.assertEqual(result["feature"], "on")

    def test_ac02_m08_late_block(self):
        result = self.assert_batch("AL", "A", [0], blocked="Checkout changed")
        self.assertEqual(result["feature"], "on")

    def test_ac03_m09_final_writer(self):
        for commands in ("A", "CA"):
            with self.subTest(commands=commands):
                if commands == "CA":
                    self.new_fixture()
                result = self.assert_batch(commands, commands, [0] * len(commands), blocked="Checkout changed")
                self.assertEqual(result["feature"], "on")

    def test_ac03_m10_reader_alone(self):
        self.assert_batch("B", "B", [1])

    def test_ac03_m11_stable_worktree(self):
        self.assert_batch("CD", "CD", [0, 0])
        self.new_fixture()
        self.assert_batch("CD", "CD", [0, 0], selector="pinned")

    def test_ac03_m12_reverse_commit_order(self):
        self.assert_batch("CD", "DC", [0, 0], requested="DC", selector="HEAD")

    def test_ac03_m13_shared_dirty(self):
        self.assert_batch("CDC", "CD", [0, 0], requested="CCDC", layers=True)

    def test_ac03_m14_incomplete(self):
        self.assert_batch("CD", "", [], requested="C", blocked="Supply each distinct")

    def test_ac03_m15_timeout(self):
        result = self.assert_batch("TC", "T", [], blocked="Checkout changed")
        self.assertEqual(result["feature"], "on")
        self.new_fixture()
        result = self.assert_batch("TC", "T", [], stable_timeout=True, blocked="timed out")
        self.assertEqual(result["feature"], "off")

    def test_ac03_m16_stable_failure(self):
        self.assert_batch("BC", "BC", [1, 0])

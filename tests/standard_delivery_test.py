"""Standard delivery works with a standalone ship install and real Git layers."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SHIP = Path(__file__).resolve().parents[1] / "skills" / "ship"


class StandardDeliveryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.repo = root / "fixture"
        self.repo.mkdir()
        self.skill = shutil.copytree(SHIP, root / "installed" / "ship",
                                     ignore=shutil.ignore_patterns("__pycache__"))
        self.target = root / "target.json"
        self.marker = root / "ran"
        self.git("init", "-q")
        self.source = self.repo / "count.py"
        self.source.write_text("def count(): return 1\n", encoding="utf-8")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def commit(self):
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def script(self, name, *args):
        return subprocess.run([sys.executable, "-I", "-B", self.skill / "scripts" / name, *args],
                              cwd=self.repo, text=True, capture_output=True)

    def capture(self, *args):
        result = self.script("review_snapshot.py", *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.target.write_text(result.stdout, encoding="utf-8")
        return json.loads(result.stdout)

    def gate(self, base, *command):
        selector = ["--against", base] if base is not None else ["--unborn"]
        return self.script("delivery.py", "--target", self.target, *selector, "--", *command)

    def assert_not_run(self, base):
        result = self.gate(base, sys.executable, "-c",
                           "import pathlib,sys; pathlib.Path(sys.argv[1]).touch()", self.marker)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("BLOCKED", result.stderr)
        self.assertFalse(self.marker.exists())
        self.assertFalse(result.stdout)

    def test_red_green_and_confirmation_after_reader(self):
        base = self.commit()
        (self.repo / "test_count.py").write_text(
            "import unittest, count\nclass Case(unittest.TestCase):\n"
            "    def test_count(self): self.assertEqual(count.count(), 2)\n", encoding="utf-8")
        command = [sys.executable, "-B", "-m", "unittest", "discover", "-v"]
        self.capture("--against", base)
        red = self.gate(base, *command)
        self.assertNotEqual(red.returncode, 0)
        self.assertEqual(json.loads(red.stdout)["exit"], 1)
        self.assertIn("AssertionError: 1 != 2", red.stderr)
        self.source.write_text("def count(): return 2\n", encoding="utf-8")
        self.assert_not_run(base)
        target = self.capture("--against", base)
        green = self.gate(base, *command)
        self.assertEqual(green.returncode, 0, green.stderr)
        self.assertIn("test_count", green.stderr)
        self.assertIn("Ran 1 test", green.stderr)
        self.assertEqual(json.loads(green.stdout),
                         dict(command=command, exit=0, cwd=str(self.repo), confirmed=True, target=target))
        self.assertEqual(self.script("review_snapshot.py", "--check", self.target).returncode, 0)
        (self.repo / "late.py").touch()
        self.assertNotEqual(self.script("review_snapshot.py", "--check", self.target).returncode, 0)

    def test_refuses_retargeting_before_execution(self):
        base = self.commit()
        self.capture("--against", base)
        for wrong in (None, "HEAD", base[:12], "0" * len(base)):
            with self.subTest(base=wrong):
                self.assert_not_run(wrong)
        self.capture("--range", base, base)
        self.assert_not_run(base)
        self.capture("--against", base)
        self.source.write_text("different\n", encoding="utf-8")
        self.commit()
        self.capture("--against", base)
        self.assert_not_run(base)

    def test_rejects_malformed_and_incomplete_inputs(self):
        base = self.commit()
        target = self.capture("--against", base)
        for text in ("[]", "{}", '{"kind":"local","kind":"local"}', "null", "NaN",
                     json.dumps(dict(target, files=["invented"])), json.dumps(dict(target, extra=True))):
            with self.subTest(contents=text):
                self.target.write_text(text, encoding="utf-8")
                self.assert_not_run(base)
        self.assertNotEqual(self.gate(base).returncode, 0)

    def test_hidden_index_drift_before_execution(self):
        base = self.commit()
        self.capture("--against", base)
        original = self.source.read_bytes()
        self.source.write_bytes(b"staged only\n")
        self.git("add", "count.py")
        self.source.write_bytes(original)
        self.assert_not_run(base)
        self.assertEqual(self.git("show", ":count.py"), "staged only")

    def test_detects_changes_even_on_failed_command(self):
        base = self.commit()
        for exit_code in (0, 7):
            with self.subTest(code=exit_code):
                self.capture("--against", base)
                result = self.gate(base, sys.executable, "-c",
                                   f"open('count.py','a').write('# drift\\n'); exit({exit_code})")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("BLOCKED", result.stderr)
                run = json.loads(result.stdout)
                self.assertEqual(run["exit"], exit_code)
                self.assertFalse(run["confirmed"])

    def test_changed_record_during_gate_blocks(self):
        base = self.commit()
        self.capture("--against", base)
        result = self.gate(base, sys.executable, "-c", "import sys; open(sys.argv[1],'w').write('{}')",
                           self.target)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(json.loads(result.stdout)["confirmed"])
        self.assertIn("Saved target changed", result.stderr)

    def test_standalone_runner_does_not_create_project_bytecode(self):
        # A vendored helper may also be launched without Python's -B flag.
        vendor = self.repo / "tools"
        vendor.mkdir()
        for name in ("review_snapshot.py", "delivery.py"):
            shutil.copyfile(self.skill / "scripts" / name, vendor / name)
        base = self.commit()
        self.capture("--against", base)
        result = subprocess.run([sys.executable, "-I", vendor / "delivery.py",
                                 "--against", base, "--target", self.target, "--",
                                 sys.executable, "-c", "print('check complete')"],
                                cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((vendor / "__pycache__").exists())

    def test_unborn_and_literal_arguments(self):
        target = self.capture()
        self.assertIsNone(target["base"])
        arg = "a b && echo wrong > injected"
        result = self.gate(None, sys.executable, "-c", "import sys; print(sys.argv[1])", arg)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr.strip(), arg)
        self.assertFalse((self.repo / "injected").exists())
        self.assertEqual(json.loads(result.stdout)["command"][-1], arg)
        self.commit()
        self.assert_not_run(None)

    def test_ordinary_instructions_fit_budget_and_full_is_separate(self):
        entry = (SHIP / "SKILL.md").read_text(encoding="utf-8")
        standard = (SHIP / "references/standard.md").read_text(encoding="utf-8")
        # Both pages load on a first attempt. Count them together.
        self.assertLessEqual(len(entry.split()) + len(standard.split()), 1000)
        self.assertLess(entry.index("./full.md"), entry.index("./references/standard.md"))
        self.assertNotIn("verify_plan.py", entry)
        refs = SHIP / "references"
        ordinary = ["standard.md", "standard-operations.md", "standard-recovery.md",
                    "reader-brief.md", "inspection.md", "browser-qa.md"]
        self.assertLessEqual(sum(len((refs / name).read_text(encoding="utf-8").split())
                                 for name in ordinary), 2500)
        for path in (entry, standard):
            self.assertNotIn("check_decision.py", path)
        self.assertIn("scripts/standard.py", standard)
        self.assertIn("scripts/inspect_change.py", standard)

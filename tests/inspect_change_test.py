"""Read the installed Standard inspection report in disposable Git fixtures."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "ship" / "scripts"


class InspectChangeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q")
        self.git("config", "core.autocrlf", "false")
        self.source = self.repo / "a file"
        self.source.write_bytes(b"original\n")
        self.source.chmod(0o644)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def commit(self):
        self.git("add", ".")
        self.git("-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "base")
        return self.git("rev-parse", "HEAD")

    def run_python(self, *args):
        return subprocess.run([sys.executable, "-I", "-B", *args], cwd=self.repo,
                              capture_output=True, text=True)

    def report(self, *args, blocked=False):
        result = self.run_python(SCRIPTS / "inspect_change.py", *args)
        if blocked:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("BLOCKED", result.stderr)
            self.assertFalse(result.stdout)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_discovery_uses_one_complete_report_and_auto_selects_head(self):
        (self.repo / "AGENTS.md").write_bytes(b"Project rules\n")
        (self.repo / "src").mkdir()
        (self.repo / "src/CLAUDE.md").touch()
        self.git("symbolic-ref", "HEAD", "refs/heads/topic")
        initial = self.report("--discover")
        self.assertIn('branch "refs/heads/topic"\n', initial)
        self.assertIn('rule_paths ["AGENTS.md", "src/CLAUDE.md"]\n', initial)
        self.assertIn("python " + sys.version.split()[0], initial)
        self.assertTrue(initial.endswith(self.report("--unborn")))
        self.assertFalse((self.repo / ".git/index").exists())
        base = self.commit()
        self.assertTrue(self.report("--discover").endswith(self.report("--against", base)))
        self.git("checkout", "-q", "--detach", base)
        self.source.write_bytes(b"staged\n")
        self.git("add", "a file")
        self.source.write_bytes(b"original\n")
        (self.repo / "new").touch()
        index = (self.repo / ".git/index").read_bytes()
        report = self.report("--discover")
        self.assertIn("branch null\n", report)
        self.assertTrue(report.endswith(self.report("--against", base)))
        self.assertIn("-staged\n+original", report)
        self.assertIn("untracked", report)
        self.assertEqual(index, (self.repo / ".git/index").read_bytes())

    def test_discovery_blocks_branch_switch_even_at_same_commit(self):
        self.commit()
        self.git("branch", "other-topic")
        result = self.run_python("-c", """
import sys
sys.path.insert(0, sys.argv.pop(1))
import inspect_change as tool
render = tool.render
def switch(target):
    yield from render(target)
    tool.snapshot.git("symbolic-ref", "HEAD", "refs/heads/other-topic")
tool.render = switch
try:
    tool.main()
except ValueError as error:
    sys.exit(str(error))
""", SCRIPTS, "--discover")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("branch changed", result.stderr)
        self.assertFalse(result.stdout)

    def test_masked_staged_regression_and_pending_edits(self):
        base = self.commit()
        self.source.write_bytes(b"regression\n")
        self.git("add", "a file")
        self.source.write_bytes(b"original\n")
        (self.repo / "prior work").write_bytes(b"pending")
        target = json.loads(self.run_python(SCRIPTS / "review_snapshot.py", "--against", base).stdout)
        index = (self.repo / ".git/index").read_bytes()
        report = self.report("--against", base, "--snapshot", target["snapshot"],
                             "--inventory", target["inventory_sha256"])
        self.assertEqual(report, self.report("--against", "HEAD"))
        self.assertIn("Inventory", self.report("--against", base, "--snapshot", target["snapshot"],
                                               "--inventory", "0" * 64, blocked=True))
        for value in (base, target["snapshot"], target["inventory_sha256"], '"a file"',
                      "base -> index", "-original\n+regression", "index -> working",
                      "-regression\n+original", '"prior work"', "untracked", "+pending",
                      "No newline"):
            self.assertIn(value, report)
        self.assertEqual(index, (self.repo / ".git/index").read_bytes())
        self.assertEqual(self.source.read_bytes(), b"original\n")
        self.assertEqual((self.repo / "prior work").read_bytes(), b"pending")

    def test_undisclosed_drift_and_wrong_base_block(self):
        base = self.commit()
        target = json.loads(self.run_python(SCRIPTS / "review_snapshot.py").stdout)
        self.source.write_bytes(b"staged\n")
        self.git("add", ".")
        self.source.write_bytes(b"original\n")
        self.report("--against", base, "--snapshot", target["snapshot"], blocked=True)
        self.report("--against", base[:12], blocked=True)
        self.report("--unborn", blocked=True)
        self.source.write_bytes(b"committed\n")
        self.commit()
        self.report("--against", base, blocked=True)

    def test_change_during_rendering_blocks_before_output(self):
        base = self.commit()
        self.source.write_bytes(b"changed\n")
        result = self.run_python("-c", """
import sys
sys.path.insert(0, sys.argv.pop(1))
import inspect_change as tool
confirm = tool.snapshot.confirm
def drift(target):
    tool.Path('late').touch()
    confirm(target)
tool.snapshot.confirm = drift
try:
    tool.main()
except ValueError as error:
    sys.exit(str(error))
""", SCRIPTS, "--against", base)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("target changed", result.stderr)
        self.assertFalse(result.stdout)

    def test_unborn_intent_and_staged_empty_are_distinct(self):
        self.git("add", "-N", "a file")
        (self.repo / "empty").touch()
        self.git("add", "empty")
        report = self.report("--unborn")
        self.assertIn("unborn", report)
        self.assertEqual(report.count("intent-to-add"), 1)
        self.assertIn("+original", report)
        self.assertIn('"empty"', report)
        self.assertIn("absent -> 100644", report)

    def test_index_deletion_replaced_by_intent(self):
        base = self.commit()
        self.git("rm", "--cached", "a file")
        self.git("add", "-N", "a file")
        report = self.report("--against", base)
        self.assertIn("intent-to-add", report)
        self.assertIn("-original", report)
        self.assertIn("+original", report)

    def test_ignored_file_at_staged_deletion_is_excluded(self):
        base = self.commit()
        self.git("rm", "--cached", "a file")
        (self.repo / ".gitignore").write_bytes(b"a file\n")
        self.source.write_bytes(b"excluded\n")
        report = self.report("--against", base)
        self.assertIn("-original", report)
        self.assertNotIn("+excluded", report)

    @unittest.skipUnless(os.name == "posix", "POSIX modes and links")
    def test_permissions_links_and_file_replacements_without_helpers(self):
        (self.repo / ".gitattributes").write_text("* filter=trap diff=trap\n")
        (self.repo / "kept").touch()
        base = self.commit()
        self.git("config", "core.filemode", "false")
        for key in ("filter.trap.clean", "diff.trap.textconv", "diff.trap.command", "diff.external"):
            self.git("config", key, "touch invoked")
        (self.repo / "kept").chmod(0o640)
        self.source.unlink()
        self.source.mkdir()
        (self.source / "new\nfile").write_bytes(b"child\n")
        (self.repo / "link").symlink_to("/outside")
        report = self.report("--against", base)
        self.assertIn("100644 -> 100640", report)
        self.assertIn("100644 -> directory", report)
        self.assertIn(r'"a file/new\nfile"', report)
        self.assertIn("+child", report)
        self.assertIn("120000", report)
        self.assertIn("+/outside", report)
        self.assertTrue(self.report("--discover").endswith(report))
        self.assertFalse((self.repo / "invoked").exists())

    def test_incomplete_inspection_never_returns_a_report(self):
        base = self.commit()
        for data in (b"\x00binary", b"\xff", b"x\n" * 4097, b"x" * 1_000_000):
            with self.subTest(size=len(data)):
                self.source.write_bytes(data)
                self.assertIn("a file", self.report("--against", base, blocked=True))
        self.git("add", "a file")
        self.source.write_bytes(b"original\n")
        self.assertIn("a file", self.report("--against", base, blocked=True))

    def test_report_limit_applies_across_files(self):
        for name in ("first", "second", "third"):
            (self.repo / name).write_bytes(b"x" * 100_000)
        self.assertIn("Report exceeds", self.report("--unborn", blocked=True))

    def test_control_bytes_and_literal_escape_marker_are_distinct(self):
        self.source.write_bytes(b"x\r\n")
        base = self.commit()
        self.source.write_bytes(b"[escaped] 'x\\r'\n")
        report = self.report("--against", base)
        self.assertIn(r"-[escaped] 'x\r'", report)
        self.assertIn(r"""+[escaped] "[escaped] 'x\\r'""", report)

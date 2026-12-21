"""Exercise the installed review CLI with disposable local repositories."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/review/scripts"


class Local(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.repo = self.folder / "project"
        self.repo.mkdir()
        self.git("init", "-qb", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "local@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.file = self.repo / "a file"
        self.file.write_text("first")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def save(self):
        self.git("add", ".")
        self.git("commit", "-qm", "test")
        return self.git("rev-parse", "HEAD")

    def cli(self, name, *args, error=None):
        run = subprocess.run([sys.executable, SCRIPTS / name, *args],
                             cwd=self.repo, capture_output=True, text=True)
        if error:
            self.assertNotEqual(run.returncode, 0)
            self.assertIn(error, run.stderr)
        else:
            self.assertEqual(run.returncode, 0, run.stderr)
            if run.stdout:
                return json.loads(run.stdout)

    def snapshot(self, *args, **kwargs):
        return self.cli("review_snapshot.py", *args, **kwargs)

    def check(self, target, error=None):
        path = self.folder / "target.json"
        path.write_text(json.dumps(target))
        self.snapshot("--check", path, error=error)


class SnapshotTest(Local):
    def test_missing_and_repeated_inputs(self):
        self.save()
        for value in ("", "  "):
            self.snapshot("--check", value, error="Missing target path")
            self.snapshot("--against", value, error="BLOCKED")
            self.snapshot("--range", value, "HEAD", error="BLOCKED")
        self.snapshot("--check", "", "--check", "target", error="Repeated option")
        self.snapshot("--against", "missing", "--against", "HEAD", error="Repeated option")
        self.snapshot("--check", "missing", error="BLOCKED")

    def test_unborn_and_local_layers_without_mutation(self):
        self.git("add", ".")
        self.file.write_text("unstaged")
        (self.repo / ".gitignore").write_text("ignored\n")
        (self.repo / "ignored").touch()
        target = self.snapshot()
        self.assertIsNone(target["head"])
        self.assertEqual(target["files"], [".gitignore", "a file"])
        self.assertFalse(self.git("branch"))
        base = self.save()
        self.file.write_text("staged")
        self.git("add", ".")
        self.file.write_text("unstaged")
        other = self.repo / "new"
        other.write_text("1")
        index = self.repo / ".git/index"
        before = index.read_bytes()
        current = self.snapshot()
        self.assertEqual(current["files"], ["a file", "new"])
        self.assertEqual(current["base"], base)
        self.check(current)
        self.assertEqual(index.read_bytes(), before)
        self.assertEqual(self.git("rev-parse", "HEAD"), base)
        self.assertEqual(self.file.read_text(), "unstaged")
        other.write_text("2")
        self.check(current, "changed")
        other.write_text("1")
        self.git("add", "a file")
        self.check(current, "changed")
        self.file.unlink()
        self.assertIn("a file", self.snapshot()["files"])

    def test_fixed_range_and_diverged_branch(self):
        base = self.save()
        self.git("switch", "-qc", "feature")
        self.file.write_text("branch")
        end = self.save()
        self.git("switch", "-q", "main")
        (self.repo / "main").touch()
        self.save()
        self.git("switch", "-q", "feature")
        (self.repo / "later").touch()
        self.save()
        (self.repo / "new").touch()
        live = self.snapshot("--against", "main")
        self.assertEqual((live["base"], live["files"]), (base, ["a file", "later", "new"]))
        fixed = self.snapshot("--range", base, end)
        self.assertEqual((fixed["snapshot"], fixed["files"]), (end, ["a file"]))
        self.file.write_text("newer")
        self.check(fixed)
        self.check(live, "changed")
        self.check(dict(fixed, files=[]), "incomplete")
        self.snapshot("--against", "missing", error="BLOCKED")
        self.git("tag", "main")
        self.snapshot("--against", "main", error="BLOCKED")

    def test_hidden_index_changes_block_inspection(self):
        self.save()
        self.git("update-index", "--assume-unchanged", "a file")
        self.file.write_text("silent edit")
        self.snapshot(error="assume-unchanged")

    @unittest.skipIf(os.name == "nt", "Unix executable mode")
    def test_mode_and_link_drift(self):
        self.save()
        self.git("config", "core.filemode", "false")
        target = self.snapshot()
        self.file.chmod(0o755)
        self.check(target, "changed")
        self.assertEqual(self.snapshot()["files"], ["a file"])
        self.git("config", "core.filemode", "true")
        self.assertEqual(self.snapshot()["files"], ["a file"])
        link = self.repo / "alias"
        link.symlink_to("one")
        target = self.snapshot()
        link.unlink()
        link.symlink_to("two")
        self.check(target, "changed")


class ReportTest(Local):
    def setUp(self):
        super().setUp()
        self.target = self.snapshot()
        self.source = self.folder / "target"
        self.source.write_text(json.dumps(self.target))
        self.finding = dict(id="F1", severity="P1", location="a file:1", trigger="A B A",
                            impact="lost return", evidence="audit.py:4 requires ordered changes", fix="compare last")
        self.record = dict(mode="standard", focus="full", readers=[self.reader("generalist")])

    def reader(self, role):
        keys = "intent correctness adversarial integration reliability security assertions architecture rollout challenge"
        return dict(id="session-" + role, role=role, host="fixture", access="read-only rg audit",
                    status="complete", files=["a file"], target=self.target, findings=[],
                    discovery="initial trace", lessons="no lesson present", reconciliation="initial round",
                    passes={k: "trace:1 inspected " + k for k in keys.split()},
                    coverage=dict.fromkeys("interfaces callers assertions transitions failures".split(), "audit.py:4 checked ordered state handling"))

    def validate(self, error=None):
        path = self.folder / "record"
        path.write_text(json.dumps(self.record))
        return self.cli("check_review.py", self.source, path, error=error)

    def test_modes_conflicts_and_triggers(self):
        self.assertEqual(self.validate()["findings"], {})
        readers = [self.reader(k) for k in ("correctness", "reliability", "architecture")]
        self.record.update(mode="thorough", readers=readers)
        readers[0]["findings"] = [self.finding]
        readers[1]["findings"] = [dict(self.finding, severity="P2", evidence="other:3 lists missing state")]
        readers[2]["findings"] = [dict(self.finding, id="F2", trigger="empty")]
        groups = self.validate()["findings"]
        self.assertEqual([f["evidence"] for f in groups["F1"]], ["audit.py:4 requires ordered changes", "other:3 lists missing state"])
        self.assertEqual([f["severity"] for f in groups["F1"]], ["P1", "P2"])
        self.assertEqual(groups["F2"][0]["trigger"], "empty")
        self.record.update(mode="deep", extra=["privacy"])
        self.validate("Incomplete reader")
        readers.append(self.reader("privacy"))
        self.assertEqual(len(self.validate()["readers"]), 4)
        readers[1]["findings"][0]["id"] = "F3"
        self.validate("Consolidate")
        readers[1]["findings"][0]["id"] = "F1"
        readers[2]["findings"][0]["id"] = "F1"
        self.validate("Different triggers")
        readers[1]["id"] = readers[0]["id"]
        self.validate("Duplicate reader")

    def test_incomplete_or_stale_inspection(self):
        good = self.record["readers"][0]
        for key, value, reason in (
            ("status", "BLOCKED", "Incomplete inspection"), ("files", [], "file coverage"),
            ("target", dict(self.target, head="other"), "Mixed"),
            ("coverage", {}, "Incomplete coverage"), ("passes", {"intent": "audit.py:4 observed intent"}, "Incomplete coverage"),
            ("findings", [dict(self.finding, location="x")], "location"),
            ("findings", [dict(self.finding, evidence="x")], "citation"),
            ("passes", dict(good["passes"], rollout="excluded"), "citation"),
            ("coverage", dict(good["coverage"], callers="x"), "citation"),
            ("findings", [dict(self.finding, evidence="")], "Missing evidence"),
        ):
            with self.subTest(key=key):
                self.record["readers"] = [{**good, key: value}]
                self.validate(reason)
        self.record["readers"] = [good]
        self.file.write_text("drift")
        self.validate("changed")

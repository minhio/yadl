"""Exercise the installed review CLI with disposable local repositories."""
import json
from contextlib import chdir
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/review/scripts"


class Local(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.repo = self.folder / "project"
        self.repo.mkdir()
        self.git("init", "-qb", "main")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "local@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.file = self.repo / "a file"
        self.file.write_text("first")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def save(self):
        # Establish canonical controls independent of the caller's umask.
        for path in self.repo.iterdir():
            if not path.is_symlink() and path.is_file():
                path.chmod(0o755 if path.stat().st_mode & 0o100 else 0o644)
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
    def test_folded_replacement_is_not_a_deletion(self):
        parent = self.repo / "Lib"
        parent.mkdir()
        child = parent / "Config"
        child.write_text("initial")
        self.git("config", "core.ignorecase", "true")
        self.save()
        target = self.snapshot()
        sys.path.insert(0, str(SCRIPTS))
        try:
            import review_snapshot as snapshot
        finally:
            sys.path.pop(0)
        lstat = Path.lstat
        for original in (child, parent):
            replacement = original.with_name(original.name.lower())
            original.rename(replacement)
            current = replacement if original == child else replacement / child.name
            self.check(target, "spelling")

            # Use the real Git inventory, including on a case-insensitive volume
            # where lookup by the old name would still succeed.
            def exact_lookup(path):
                if path.name == original.name:
                    raise FileNotFoundError(path)
                return lstat(path)

            with chdir(self.repo), patch.object(Path, "lstat", exact_lookup):
                for value in ("first", "second"):
                    current.write_text(value)
                    with self.subTest(path=original, value=value):
                        with self.assertRaisesRegex(ValueError, "spelling"):
                            snapshot.capture()
                        with self.assertRaisesRegex(ValueError, "spelling"):
                            snapshot.confirm(target)
                        with self.assertRaisesRegex(ValueError, "spelling"):
                            list(snapshot.raw_index_changes())
            replacement.rename(original)
        child.unlink()
        self.assertEqual(self.snapshot()["files"], ["Lib/Config"])
        parent.rmdir()
        self.assertEqual(self.snapshot()["files"], ["Lib/Config"])

    def test_folded_sibling_requires_complete_inventory(self):
        self.save()
        self.git("config", "core.ignorecase", "true")
        target = self.snapshot()
        sibling = self.repo / self.file.name.upper()
        if not sibling.exists():
            sibling.write_text("separate file")
            self.check(target, "case-folded")
            self.snapshot(error="case-folded")
            self.git("config", "core.ignorecase", "false")
            self.assertIn(sibling.name, self.snapshot()["files"])
            self.git("config", "core.ignorecase", "true")
        # Also exercise both inventory paths on volumes that cannot store both spellings.
        sys.path.insert(0, str(SCRIPTS))
        try:
            import review_snapshot as snapshot
        finally:
            sys.path.pop(0)
        names = sorted(set(os.listdir(self.repo)) | {sibling.name})
        with patch.object(os, "listdir", return_value=names):
            with self.assertRaisesRegex(ValueError, "case-folded"):
                snapshot.working_snapshot(self.repo)
            with self.assertRaisesRegex(ValueError, "case-folded"):
                list(snapshot.raw_index_changes(self.repo))

    def test_original_empty_base_after_first_commit(self):
        original = self.snapshot()
        first = self.save()
        (self.repo / "second").touch()
        self.assertEqual(self.snapshot()["files"], ["second"])
        cumulative = self.snapshot("--from-empty")
        self.assertIsNone(original["base"])
        self.assertIsNone(cumulative["base"])
        self.assertEqual(cumulative["head"], first)
        self.assertEqual(cumulative["files"], ["a file", "second"])
        self.check(cumulative)
        self.check(dict(cumulative, from_empty=False), "changed")
        self.snapshot("--from-empty", "--against", first, error="not allowed")

    def test_case_only_drift_and_junction_guard(self):
        parent = self.repo / "Lib"
        parent.mkdir()
        child = parent / "Item"
        child.write_text("one")
        child.chmod(0o644)
        self.save()
        sys.path.insert(0, str(SCRIPTS))
        try:
            import review_snapshot as snapshot
        finally:
            sys.path.pop(0)
        original = snapshot.working_snapshot(self.repo)
        self.assertEqual(list(snapshot.raw_index_changes(self.repo)), [])
        for component in (parent, child):
            with self.subTest(component=component):
                with patch.object(Path, "is_junction", lambda p: p == component, create=True):
                    with self.assertRaisesRegex(ValueError, "junction"):
                        snapshot.working_snapshot(self.repo)
                    with self.assertRaisesRegex(ValueError, "junction"):
                        list(snapshot.raw_index_changes(self.repo))
                other = component.with_name(component.name.lower())
                component.rename(other)
                if component.exists():
                    self.snapshot(error="spelling")
                    with self.assertRaisesRegex(ValueError, "spelling"):
                        list(snapshot.raw_index_changes(self.repo))
                else:
                    self.assertNotEqual(snapshot.working_snapshot(self.repo), original)
                other.rename(component)
        self.assertEqual(snapshot.working_snapshot(self.repo), original)

    @unittest.skipUnless(os.name == "nt", "Windows junction")
    def test_windows_junction_replacement(self):
        parent = self.repo / "sub"
        parent.mkdir()
        (parent / "file").write_text("one")
        self.save()
        target = self.snapshot()
        outside = self.folder / "outside"
        parent.rename(outside)
        subprocess.run(["cmd", "/c", "mklink", "/J", parent, outside], check=True)
        self.addCleanup(parent.rmdir)
        self.check(target, "junction")
        (outside / "file").write_text("two")
        self.snapshot(error="junction")

    @unittest.skipIf(os.name == "nt", "POSIX directory permissions")
    def test_unreadable_directory_blocks_inventory(self):
        self.save()
        directory = self.repo / "private"
        directory.mkdir()
        (directory / "file").write_text("local")
        target = self.snapshot()
        self.assertIn("private/file", target["files"])
        directory.chmod(0)
        try:
            if os.access(directory, os.R_OK):
                self.skipTest("Account can bypass directory permissions")
            self.snapshot(error="private")
            self.check(target, "private")
        finally:
            directory.chmod(0o700)
        self.check(target)

    def test_opaque_nested_repository_blocks_capture_and_confirmation(self):
        self.save()
        before = self.snapshot()
        nested = self.repo / "nested"
        self.git("init", "-q", "nested")
        (nested / "item").write_text("one")
        self.snapshot(error="external inventory")
        (nested / "item").write_text("two")
        self.check(before, "external inventory")
        self.snapshot("--against", "HEAD", error="external inventory")
        self.assertEqual(self.snapshot("--range", "HEAD", "HEAD")["files"], [])

    def test_directory_and_file_replacements(self):
        folder = self.repo / "dir"
        folder.mkdir()
        (folder / "child").write_text("original")
        self.save()
        folder.rename(self.folder / "old")
        folder.write_text("new")
        target = self.snapshot()
        self.assertEqual(target["files"], ["dir", "dir/child"])
        folder.write_text("updated")
        self.check(target, "changed")
        self.save()
        folder.unlink()
        (self.folder / "old").rename(folder)
        reverse = self.snapshot()
        self.assertEqual(reverse["files"], ["dir", "dir/child"])
        (folder / "child").write_text("changed child")
        self.check(reverse, "changed")

    @unittest.skipIf(os.name == "nt", "POSIX Git helpers")
    def test_inventory_never_runs_clean_filter_or_monitor(self):
        (self.repo / ".gitattributes").write_bytes(b"*.demo filter=fixture\n")
        path = self.repo / "sample.demo"
        path.write_text("baseline")
        self.save()
        monitor = self.folder / "monitor"
        monitor.write_text("#!/bin/sh\necho invoked >> ../monitor-marker\nexit 1\n")
        monitor.chmod(0o755)
        self.git("config", "core.fsmonitor", str(monitor))
        self.git("config", "filter.fixture.clean", "tee ../filter-marker")
        path.write_text("unstaged change")
        before = (self.repo / ".git/index").read_bytes()
        target = self.snapshot()
        self.assertEqual(target["files"], ["sample.demo"])
        self.check(target)
        self.assertEqual((self.repo / ".git/index").read_bytes(), before)
        self.assertEqual(list(self.folder.glob("*-marker")), [])

    def test_historical_replacement_is_never_silent(self):
        base = self.save()
        self.file.write_text("approved")
        end = self.save()
        target = self.snapshot("--range", base, end)
        self.file.write_text("replacement")
        self.git("replace", end, self.save())
        self.check(target, "replacement")
        self.snapshot("--range", base, end, error="replacement")

    def test_tracked_deletion_vs_empty_modification(self):
        self.save()
        self.git("rm", "--cached", "a file")
        self.file.write_bytes(b"")
        self.git("add", "-N", "a file")
        before = self.snapshot()
        self.git("add", "a file")
        self.check(before, "changed")

    def test_historical_gitlink_survives_hidden_submodules(self):
        first = self.save()
        self.file.write_text("second")
        second = self.save()
        for oid in (first, second):
            self.git("update-index", "--add", "--cacheinfo", f"160000,{oid},vendor")
            self.git("commit", "-qm", "change dependency")
        self.git("config", "diff.ignoreSubmodules", "all")
        self.assertEqual(self.snapshot("--range", "HEAD~1", "HEAD")["files"], ["vendor"])

    def test_removed_gitlink_is_not_a_missing_original_blob(self):
        oid = self.save()
        self.git("update-index", "--add", "--cacheinfo", f"160000,{oid},vendor")
        self.git("commit", "-qm", "add dependency")
        self.snapshot(error="submodules")
        self.git("update-index", "--force-remove", "vendor")
        self.assertEqual(self.snapshot()["files"], ["vendor"])

    def test_normalized_working_bytes_still_require_review(self):
        (self.repo / ".gitattributes").write_bytes(b"*.sh text eol=lf\n")
        path = self.repo / "run.sh"
        path.write_bytes(b"#!/bin/sh\n")
        path.chmod(0o755)
        self.save()
        target = self.snapshot()
        self.assertEqual(target["files"], [])
        path.write_bytes(b"#!/bin/sh\r\n")
        self.git("-c", "core.safecrlf=false", "add", "run.sh")
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.check(target, "changed")
        self.assertEqual(self.snapshot()["files"], ["run.sh"])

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

    def test_review_recheck_detects_index_only_drift_behind_original_bytes(self):
        base = self.save()
        self.file.write_text("staged defect")
        self.git("add", "a file")
        self.file.write_text("first")
        target = self.snapshot("--against", base)
        self.assertEqual(target["files"], ["a file"])
        self.check(target)
        self.file.write_text("different staged defect")
        self.git("add", "a file")
        self.file.write_text("first")
        self.assertEqual(self.snapshot("--against", base)["files"], target["files"])
        self.check(target, "Review target changed")
        self.assertEqual(self.git("show", ":a file"), "different staged defect")
        self.assertEqual(self.file.read_text(), "first")

    def test_branch_must_exist_even_when_a_tag_resolves(self):
        base = self.save()
        self.git("switch", "-qc", "feature")
        self.file.write_text("feature")
        self.save()
        live = self.snapshot("--against", "main")
        self.git("branch", "-D", "main")
        self.git("tag", "main", base)
        self.check(live, "BLOCKED")
        self.git("tag", "-f", "main")
        self.snapshot("--against", "main", error="BLOCKED")
        self.snapshot("--against", "refs/heads/main", error="BLOCKED")
        self.assertEqual(self.snapshot("--against", base)["files"], ["a file"])
        self.assertEqual(self.snapshot("--against", base[:12])["base"], base)
        self.git("tag", base[:12], base)
        self.snapshot("--against", base[:12], error="BLOCKED")
        self.git("update-ref", "refs/remotes/origin/main", base)
        self.assertEqual(self.snapshot("--against", "refs/remotes/origin/main")["base"], base)
        self.git("branch", "main", base)
        self.snapshot("--against", "main", error="BLOCKED")
        self.assertEqual(self.snapshot("--against", "refs/heads/main")["base"], base)

    def test_fixed_range_and_diverged_branch(self):
        base = self.save()
        self.git("switch", "-qc", "feature")
        self.file.write_text("branch")
        end = self.save()
        self.git("switch", "-q", "main")
        (self.repo / "main").touch()
        pinned = self.save()
        self.git("switch", "-q", "feature")
        (self.repo / "later").touch()
        self.save()
        (self.repo / "new").touch()
        live = self.snapshot("--against", "main")
        self.assertEqual((live["base"], live["files"]), (base, ["a file", "later", "new"]))
        replay = self.snapshot("--against", pinned)
        self.assertEqual(replay["base"], pinned)
        self.assertEqual(replay["files"], ["a file", "later", "main", "new"])
        self.check(replay)
        fixed = self.snapshot("--range", base, end)
        self.assertEqual((fixed["snapshot"], fixed["files"]), (end, ["a file"]))
        self.file.write_text("newer")
        self.check(fixed)
        self.check(live, "changed")
        self.check(dict(fixed, files=[]), "incomplete")
        self.snapshot("--against", "missing", error="BLOCKED")
        self.git("tag", "main")
        self.snapshot("--against", "main", error="BLOCKED")

    def test_empty_intent_and_actual_staging_are_distinct(self):
        self.save()
        (self.repo / "empty").touch()
        self.git("add", "-N", "empty")
        before = self.snapshot()
        self.assertEqual(before["files"], ["empty"])
        self.git("add", "empty")
        self.check(before, "changed")

    def test_linked_worktree_and_redirected_inventory(self):
        self.save()
        linked = self.folder / "linked"
        self.git("worktree", "add", "-q", "--detach", str(linked))
        target = self.snapshot()
        (self.repo / "late").touch()
        self.check(target, "changed")
        with patch.dict(os.environ, GIT_DIR=str(self.repo / ".git"), GIT_WORK_TREE=str(linked)):
            self.check(target, "root")
        self.repo = linked
        self.check(self.snapshot())
        with patch.dict(os.environ, GIT_DIR=str(self.folder / "project/.git"), GIT_WORK_TREE=str(linked)):
            self.snapshot(error="Git directory")
        index = self.git("rev-parse", "--path-format=absolute", "--git-path", "index")
        with patch.dict(os.environ, GIT_INDEX_FILE=index):
            self.check(self.snapshot())
        with patch.dict(os.environ, GIT_INDEX_FILE=str(self.folder / "project/.git/index")):
            self.snapshot(error="index")

    def test_staged_deletion_and_unusual_name(self):
        self.save()
        self.git("rm", "-q", self.file.name)
        name = "stage" if os.name == "nt" else "stage\nwith\ttabs"
        (self.repo / name).write_bytes(b"\0" * 1024 * 1025)
        self.git("add", "--", name)
        target = self.snapshot()
        self.assertEqual(target["files"], ["a file", name])
        self.check(target)

    @unittest.skipIf(os.name == "nt", "Unix modes")
    def test_tracked_permission_inventory(self):
        self.file.chmod(0o644)
        self.save()
        for mode in (0o600, 0o655, 0o664):
            self.file.chmod(mode)
            self.assertEqual(self.snapshot()["files"], ["a file"])

    def test_hidden_index_changes_block_inspection(self):
        self.save()
        self.git("update-index", "--assume-unchanged", "a file")
        self.file.write_text("silent edit")
        self.snapshot(error="assume-unchanged")

    @unittest.skipIf(os.name == "nt", "Unix modes")
    def test_local_permission_changes_without_index_changes(self):
        self.file.chmod(0o755)
        target = self.snapshot()
        self.file.chmod(0o655)
        self.check(target, "changed")
        self.file.chmod(0o644)
        target = self.snapshot()
        self.file.chmod(0o600)
        self.check(target, "changed")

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
                            confidence="confirmed", exposure="normal audit on rollback",
                            challenge="no caller reconstructs a missing return",
                            impact="lost return", evidence="audit.py:4 requires ordered changes", fix="compare last")
        self.record = dict(policy="risk-v1", mode="standard", focus="full", readers=[self.reader("generalist")])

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

    def test_structured_review_requires_more_than_a_concise_verdict(self):
        self.assertEqual(self.validate()["findings"], {})
        self.record["readers"][0] = {"id": "session-generalist", "verdict": "CLEAR"}
        self.validate("Missing role")
        self.record = {"verdict": "CLEAR", "target": self.target}
        self.validate("review policy")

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

    def test_qualified_ratings_and_empty_review(self):
        self.assertFalse(self.validate()["findings"])
        self.record.update(mode="elevated", extra=["platform"])
        self.record["readers"].append(self.reader("platform"))
        first, second = self.record["readers"]
        first["findings"] = [dict(self.finding, severity="P4")]
        self.assertEqual(self.validate()["findings"]["F1"][0]["severity"], "P4")
        second["findings"] = [dict(self.finding, confidence="likely")]
        for level in ("P0", "P1", "P2", "P3", "P4"):
            first["findings"][0]["severity"] = level
            items = self.validate()["findings"]["F1"]
            self.assertEqual([(f["severity"], f["confidence"], f["reader"]) for f in items],
                             [(level, "confirmed", first["id"]), ("P1", "likely", second["id"])])
        for key in ("confidence", "impact", "exposure", "challenge"):
            first["findings"] = [{k: v for k, v in self.finding.items() if k != key}]
            self.validate(key)
        first["findings"] = [dict(self.finding, severity="P5")]
        self.validate("severity")
        del self.record["policy"]
        self.validate("policy")

    def test_same_input_and_location_can_have_distinct_causes(self):
        readers = [self.reader(k) for k in ("correctness", "reliability", "architecture")]
        self.record.update(mode="thorough", readers=readers)
        first = dict(self.finding, cause="global membership check")
        second = dict(self.finding, id="F2", cause="unbounded logging", severity="P2",
                      impact="log growth", evidence="audit.py:4 repeats full history",
                      fix="log only new transitions")
        readers[0]["findings"] = [first]
        readers[1]["findings"] = [second]
        readers[2]["findings"] = [dict(first, severity="P2")]
        groups = self.validate()["findings"]
        self.assertEqual([i["severity"] for i in groups["F1"]], ["P1", "P2"])
        self.assertEqual(groups["F2"][0]["cause"], second["cause"])
        second["id"] = "F1"
        self.validate("distinct IDs")
        second["id"] = "F2"
        second["cause"] = first["cause"]
        self.validate("Consolidate")
        second["cause"] = ""
        self.validate("Missing cause")
        del second["cause"]
        self.validate("cause")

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

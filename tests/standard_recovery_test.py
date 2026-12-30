"""Exercise Standard through fresh CLI processes, real Git layers and private stores."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SHIP = Path(__file__).resolve().parents[1] / "skills" / "ship"


@unittest.skipUnless(os.name == "posix", "Durable storage requires POSIX permission checks")
class RecoveryTest(unittest.TestCase):
    def setUp(self):
        # Match the Full handoff tests. A temporary root on /tmp must fail.
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(dir=Path.home()))).resolve()
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.repo = root / "project"
        self.repo.mkdir()
        install = shutil.copytree(SHIP, root / "ship", ignore=shutil.ignore_patterns("__pycache__"))
        self.tool = [sys.executable, "-I", "-B", install / "scripts/standard.py", "local"]
        self.git("init", "-qb", "main")
        self.source = self.repo / "count.py"
        self.source.write_text("count = 1\n")
        (self.repo / "test_count.py").write_text(
            "import unittest, count\nclass TestCount(unittest.TestCase):\n"
            "    def test_value(self): self.assertGreaterEqual(count.count, 1)\n")
        self.git("add", ".")
        self.commit()
        self.gate = [[sys.executable, "-B", "-m", "unittest", "discover", "-v"]]
        self.focus = [[sys.executable, "-B", "-m", "unittest", "-v", "test_count"]]
        self.start = dict(request="Count twice\n", contract="One entry yields 2", authority="owner request",
                          builder="builder", base=self.git("rev-parse", "HEAD"), gate=self.gate, ui=False)
        self.inspect = dict(passed=1, skipped_required=0, evidence="test_value passed")
        self.pin = None

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def commit(self):
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "fixture")

    def discovered(self, data=None, *, repo=None):
        inspector = self.tool[-2].with_name("inspect_change.py")
        report = subprocess.check_output([sys.executable, "-I", "-B", inspector, "--discover"],
                                         cwd=repo or self.repo, text=True)
        lines = report.splitlines()
        branch = next(line.removeprefix("branch ") for line in lines if line.startswith("branch "))
        snapshot = next(line.removeprefix("snapshot ") for line in lines if line.startswith("snapshot "))
        return dict(self.start if data is None else data, branch=json.loads(branch), snapshot=snapshot)

    def call(self, action, data=None, *, pin=None, repo=None, root=None, blocked=False, failed=False):
        args = [*self.tool, action]
        if action not in ("start", "prepare"):
            args.append(pin or self.pin)
        if root:
            args.extend(["--root", root])
        value = data if isinstance(data, bytes) else json.dumps(data).encode()
        result = subprocess.run(args, cwd=repo or self.repo, env=dict(os.environ, HOME=str(self.home)),
                                input=value, capture_output=True, timeout=30)
        self.stderr = result.stderr.decode()
        self.assertEqual(result.returncode != 0, blocked or failed, (action, result.stdout, result.stderr))
        if blocked:
            self.assertIn(b"BLOCKED", result.stderr)
            self.assertFalse(result.stdout)
            return result.stderr.decode()
        status = json.loads(result.stdout)
        self.path = Path(status["locator"])
        self.pin = status["sha256"]
        self.assertEqual(self.pin, hashlib.sha256(self.path.read_bytes()).hexdigest())
        self.current = status
        return status

    def build(self):
        self.call("start", self.discovered())
        self.call("gate", self.gate)
        self.call("inspect", self.inspect)
        self.source.write_text("count = 2\n")

    def candidate(self):
        self.call("gate", self.gate)
        self.call("inspect", self.inspect)

    def review(self, verdict="CLEAR", reader="generalist"):
        return dict(snapshot=self.current["snapshot"], reader=reader, access="read-only",
                    reply=verdict + "\ncount.py:1 checked against test_count.py:3\n",
                    inspection="Checked named test, inventory, independent session and caller search",
                    open=[] if verdict == "CLEAR" else ["count.py:1 loses the third entry"], deferred=[])

    def begin_focus(self, expect="pass"):
        self.tests = self.repo / "test_count.py"
        self.start["before"] = dict(tests=["test_count.py"], expect=expect)
        self.call("prepare", self.discovered())
        self.assertEqual(self.call("confirm", self.inspect)["phase"], "focus")

    def add_test(self, value):
        with self.tests.open("a") as f:
            f.write(f"    def test_exact(self): self.assertEqual(count.count, {value})\n")

    def test_before_failure_binds_original_and_candidate_across_restart(self):
        self.begin_focus("fail")
        self.add_test(2)
        self.call("verify", self.gate, blocked=True)
        old = self.pin
        observed = self.call("gate", self.focus)
        self.assertEqual(observed["phase"], "build")
        self.assertEqual(observed["runs"][0]["exit"], 1)
        self.assertIn("AssertionError: 1 != 2", observed["runs"][0]["log"])
        self.call("resume", pin=old, blocked=True)
        self.assertEqual(self.call("resume")["phase"], "build")
        self.source.write_text("count = 2\n")
        verified = self.call("verify", self.gate)
        self.assertEqual(verified["phase"], "inspect")
        packet = self.call("confirm", dict(self.inspect, passed=2))["packet"]
        self.assertEqual(packet["before"]["runs"], observed["runs"])
        self.assertEqual(packet["before"]["target"]["snapshot"], observed["snapshot"])
        self.assertEqual(packet["before"]["tests"], ["test_count.py"])
        self.assertEqual(packet["before"]["expect"], "fail")
        self.assertEqual(packet["before"]["non_test_inventory"], packet["baseline"]["non_test_inventory"])
        self.assertEqual(packet["before"]["test_inventory"], packet["candidate"]["test_inventory"])
        self.assertNotEqual(packet["before"]["test_inventory"], packet["before"]["non_test_inventory"])
        self.assertEqual(packet["candidate"]["runs"], verified["runs"])
        self.assertNotIn("test_exact", packet["baseline"]["runs"][0]["log"])
        self.assertIn("test_exact", packet["candidate"]["runs"][0]["log"])
        self.assertNotIn(self.pin, json.dumps(packet))
        raw = self.path.read_bytes()
        self.call("resume")
        self.assertEqual(packet, self.call("packet")["packet"])
        self.assertEqual(raw, self.path.read_bytes())
        self.assertEqual(self.call("finish", self.review())["decision"], "local handoff")

    def test_before_pass_keeps_existing_layers_and_repair_history(self):
        self.source.write_text("count = 2\n")
        self.git("add", "count.py")
        self.source.write_text("count = 1\n")
        self.begin_focus()
        self.add_test(1)
        run = self.call("gate", self.focus)
        self.assertEqual(run["runs"][0]["exit"], 0)
        self.source.write_text("count = 1  # refactor\n")
        inspect = dict(self.inspect, passed=2)
        self.call("verify", self.gate)
        packet = self.call("confirm", inspect)["packet"]
        self.assertEqual(packet["before"]["expect"], "pass")
        self.call("finish", self.review("REPAIR"), failed=True)
        self.call("reserve", dict(reason="fix spelling"))
        self.source.write_text("count = 1  # revised\n")
        self.call("verify", self.gate)
        repaired = self.call("confirm", inspect)["packet"]
        self.assertEqual(packet["before"], repaired["before"])
        self.assertNotEqual(packet["candidate"]["target"], repaired["candidate"]["target"])
        self.assertNotIn("fix spelling", json.dumps(repaired))
        result = self.call("finish", self.review(reader="fresh"))
        self.assertEqual(result["repairs_used"], 1)

    def test_coverage_repair_spends_the_allowance_and_preserves_before(self):
        self.start.update(request="Refactor the count calculation", contract="Return exactly one as an int")
        self.begin_focus()
        self.add_test(1)
        self.call("gate", self.focus)
        self.source.write_text("count = 2 // 2\n")
        self.call("verify", self.gate)
        first = self.call("confirm", dict(self.inspect, passed=2))["packet"]

        gap = "True equals 1 so both assertions miss a boolean count"
        review = dict(self.review("REPAIR"), reply=f"REPAIR\n{gap}. Check the exact type.", open=[gap])
        self.call("finish", dict(review, open=[]), blocked=True)
        rejected = self.call("finish", review, failed=True)
        self.assertEqual((rejected["phase"], rejected["repairs_used"]), ("rejected", 0))
        self.call("reserve", dict(reason=gap))
        resumed = self.call("resume")
        self.assertEqual((resumed["phase"], resumed["repairs_used"]), ("repair", 1))
        self.call("reserve", dict(reason=gap), blocked=True)

        (self.repo / "test_type.py").write_text(
            "import unittest, count\nclass TestType(unittest.TestCase):\n"
            "    def test_integer(self): self.assertIs(type(count.count), int)\n")
        verified = self.call("verify", self.gate)
        self.assertIn("test_integer", verified["runs"][0]["log"])
        proof = "test_integer passed and would reject True"
        second = self.call("confirm", dict(self.inspect, passed=3, evidence=proof))["packet"]
        self.assertEqual(first["before"], second["before"])
        self.assertEqual(second["before"]["tests"], ["test_count.py"])
        self.assertEqual(second["before"]["test_inventory"], second["candidate"]["test_inventory"])
        self.assertNotIn("test_integer", second["before"]["runs"][0]["log"])
        self.assertIn("test_integer", second["candidate"]["runs"][0]["log"])
        self.assertIn("test_type.py", second["candidate"]["target"]["files"])
        self.assertIn("`before.tests`", second["brief"])
        self.assertIn("Other tests (including repairs)", second["brief"])
        self.assertNotEqual(first["candidate"]["target"], second["candidate"]["target"])
        self.assertNotIn(gap, json.dumps(second))
        self.assertNotIn(proof, json.dumps(second))
        self.call("finish", self.review(), blocked=True)
        result = self.call("finish", self.review(reader="fresh"))
        self.assertEqual((result["decision"], result["repairs_used"]), ("local handoff", 1))

    def test_before_rejects_early_production_changes_and_late_test_changes(self):
        self.begin_focus()
        self.add_test(1)
        old = self.path.read_bytes()
        self.source.write_text("count = 1  # early edit\n")
        self.call("save", dict(builder="builder", progress="premature"), blocked=True)
        self.call("gate", self.focus, blocked=True)
        self.git("add", "count.py")
        self.source.write_text("count = 1\n")
        self.call("gate", self.focus, blocked=True)
        self.assertEqual(old, self.path.read_bytes())
        self.git("add", "count.py")
        self.call("gate", self.focus)
        old = self.path.read_bytes()
        self.source.write_text("count = 1  # now allowed\n")
        self.add_test(2)
        self.call("verify", self.gate, blocked=True)
        self.call("gate", self.gate, blocked=True)
        self.assertEqual(old, self.path.read_bytes())

    def test_before_mismatch_or_empty_output_cannot_enable_build(self):
        self.begin_focus("fail")
        for gate in (self.focus, [[sys.executable, "-c", "exit(1)"]],
                     [[sys.executable, "-B", "-m", "unittest", "missing_suite"]]):
            failed = self.call("gate", gate, failed=True)
            self.assertEqual(failed["phase"], "focus")
            self.assertEqual(self.call("resume")["phase"], "focus")
            self.call("verify", self.gate, blocked=True)
            self.call("packet", blocked=True)
        self.add_test(2)
        self.assertEqual(self.call("gate", self.focus)["phase"], "build")

    def test_before_interrupted_run_requires_same_target_and_command(self):
        self.begin_focus()
        self.add_test(1)
        missing = self.repo.parent / "runner"
        gate = [[str(missing)]]
        error = self.call("gate", gate, blocked=True)
        pin = error.split("Gate reservation ")[1].splitlines()[0]
        self.assertEqual(self.call("resume", pin=pin, failed=True)["phase"], "running")
        self.call("retry", dict(resolution="restored original runner"))
        self.call("gate", self.focus, blocked=True)
        self.call("verify", self.gate, blocked=True)
        missing.write_text("#!/bin/sh\necho 'two assertions passed'\n")
        missing.chmod(0o700)
        self.assertEqual(self.call("gate", gate)["phase"], "build")

    def test_before_excludes_failed_attempts_and_private_instructions(self):
        self.begin_focus()
        self.add_test(2)
        failed = self.call("gate", self.focus, failed=True)
        self.assertEqual(failed["phase"], "focus")
        self.assertIn("AssertionError", failed["runs"][0]["log"])
        self.tests.write_text(self.tests.read_text().replace("count.count, 2", "count.count, 1"))
        self.call("save", dict(builder="replacement", progress="private checkpoint"))
        self.call("resume")
        passed = self.call("gate", self.focus)
        self.source.write_text("count = 1  # refactor\n")
        self.call("verify", self.gate)
        packet = self.call("confirm", dict(self.inspect, passed=2))["packet"]
        self.assertEqual(packet["before"]["runs"], passed["runs"])
        for private in ("AssertionError", "private checkpoint"):
            self.assertIn(private, self.path.read_text())
            self.assertNotIn(private, json.dumps(packet))
        self.call("finish", self.review(reader="replacement"), blocked=True)

    def test_before_private_log_withholds_packet_after_restart(self):
        self.begin_focus()
        self.add_test(1)
        self.call("gate", [[sys.executable, "-c", "print('~/.yadl/standard/records')"]])
        self.source.write_text("count = 1  # refactor\n")
        self.call("verify", self.gate)
        error = self.call("confirm", dict(self.inspect, passed=2), blocked=True)
        pin = error.split("Inspection receipt ")[1].splitlines()[0]
        self.assertEqual(self.call("resume", pin=pin)["phase"], "review")
        self.call("packet", blocked=True)
        self.call("finish", self.review(), blocked=True)
        self.call("review", self.review(), blocked=True)
        self.call("check", blocked=True)

    def test_before_rejects_missing_or_unsafe_test_paths(self):
        for name, paths in enumerate(([], ["../hidden"], ["./test_count.py"], ["test_count.py"]*2,
                                      ["/tmp/file"], ["a//b"], ["."], [".git/config"])):
            self.tool[-1] = str(name)
            task = dict(self.start, before=dict(expect="pass", tests=paths))
            self.call("prepare", self.discovered(task), blocked=True)
        self.tool[-1] = "missing"
        self.start["before"] = dict(expect="pass", tests=["missing.py"])
        self.call("prepare", self.discovered())
        self.call("confirm", self.inspect)
        self.call("gate", self.focus, blocked=True)
        (self.repo / "missing.py").symlink_to("test_count.py")
        self.call("gate", self.focus, blocked=True)

    def test_host_can_bind_complete_reader_output_without_digest_transcription(self):
        self.build()
        verified = self.call("verify", self.gate)
        packet = self.call("confirm", self.inspect)["packet"]
        report = subprocess.check_output(packet["inspection"], cwd=self.repo).decode()
        self.assertEqual(report, verified["report"])
        snapshot = self.current["snapshot"]
        reply = self.review()
        response = {k: reply.pop(k) for k in ("reader", "access", "reply")}
        reply.pop("snapshot")
        old = self.path.read_bytes()

        def deliver(**fields):
            with tempfile.TemporaryFile() as channel:
                captured = dict(id="local", sha256=self.pin, **response, **fields)
                channel.write(json.dumps(captured).encode())
                channel.seek(0)
                fd = channel.fileno()
                return subprocess.run([*self.tool[:-1], "-", "finish", "--session-fd", str(fd)],
                                      input=json.dumps(reply).encode(), cwd=self.repo,
                                      env=dict(os.environ, HOME=str(self.home)),
                                      pass_fds=(fd,), capture_output=True, timeout=30)

        other = snapshot[:-1] + ("1" if snapshot[-1] == "0" else "0")
        for bad in (dict(report=report, snapshot=other), dict(report=report.replace(snapshot, other)),
                    dict(report=report[:-1]), dict(report=report + "extra"), dict(report=""),
                    dict(snapshot=other), {}):
            error = deliver(**bad)
            self.assertIn(b"BLOCKED", error.stderr)
            self.assertFalse(error.stdout)
            self.assertEqual(old, self.path.read_bytes())
        result = deliver(report=report)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["decision"], "local handoff")
        saved = json.loads(self.path.read_bytes().splitlines()[-1])
        self.assertEqual(saved["data"], self.review())
        self.assertNotIn("report", saved["data"])

    def test_discovery_required_before_any_new_baseline(self):
        marker = self.repo.parent / "executed"
        self.gate[:] = [[sys.executable, "-c", "import sys; open(sys.argv[1], 'w').close()", str(marker)]]
        for action in ("prepare", "start"):
            with self.subTest(action=action):
                self.tool[-1] = action
                self.call(action, self.start, blocked=True)
                self.assertFalse(marker.exists())

    def test_discovery_drift_blocks_prepare_before_execution(self):
        marker = self.repo.parent / "executed"
        self.gate[:] = [[sys.executable, "-c", "import sys; open(sys.argv[1], 'w').close()", str(marker)]]
        self.start.pop("base")
        original = self.discovered()
        late = self.repo / "test_late.py"
        late.touch()
        self.assertIn("discovery", self.call("prepare", original, blocked=True))
        self.assertFalse(marker.exists())
        late.unlink()
        self.git("switch", "-qc", "another")
        self.tool[-1] = "switched"
        self.assertEqual(self.discovered()["snapshot"], original["snapshot"])
        self.assertIn("discovery", self.call("prepare", original, blocked=True))
        self.assertFalse(marker.exists())

        self.git("switch", "--detach", "-q")
        detached = self.discovered()
        self.assertIsNone(detached["branch"])
        self.tool[-1] = "missing-branch"
        self.call("prepare", {k: v for k, v in detached.items() if k != "branch"}, blocked=True)
        self.assertFalse(marker.exists())
        self.tool[-1] = "detached"
        self.assertEqual(self.call("prepare", detached)["snapshot"], detached["snapshot"])
        self.assertTrue(marker.exists())

    def test_branch_switch_during_last_confirmation_prevents_execution(self):
        marker = self.repo.parent / "executed"
        self.gate[:] = [[sys.executable, "-c", "import sys; open(sys.argv[1], 'w').close()", str(marker)]]
        self.git("branch", "another")
        original = self.discovered()
        # Change only the branch after the gate reservation, at the end of
        # the installed runner's pre-command snapshot check.
        with self.tool[-2].with_name("review_snapshot.py").open("a") as script:
            script.write("\noriginal_confirm = confirm\n"
                         "def confirm(target):\n"
                         "    original_confirm(target)\n"
                         "    git('symbolic-ref', 'HEAD', 'refs/heads/another')\n")
        error = self.call("prepare", original, blocked=True)
        self.assertIn("Gate reservation", error)
        self.assertEqual(self.git("symbolic-ref", "HEAD"), "refs/heads/another")
        self.assertFalse(marker.exists())

    def test_five_exchanges_keep_v1_evidence_and_legacy_replay(self):
        self.tool[-1] = "-"
        base = self.start.pop("base")
        self.start["authority"] = "Private owner decision"
        self.start["builder"] = "Private worker"
        first = self.call("prepare", self.discovered())
        self.tool[-1] = first["id"]
        self.assertEqual(first["base"], base)
        self.assertEqual(first["phase"], "inspect")
        self.assertNotIn("report", first)
        self.assertIn("test_value", first["runs"][0]["log"])
        self.assertIn("Gate reservation ", self.stderr)
        self.assertNotIn("packet", self.call("confirm", self.inspect))
        self.source.write_text("count = 2\n")
        verified = self.call("verify", self.gate)
        self.assertEqual(verified["phase"], "inspect")
        self.assertNotIn("packet", verified)
        self.assertIn("+count = 2", verified["report"])
        packet = self.call("confirm", self.inspect)["packet"]
        self.assertNotIn("before", packet)
        self.assertNotIn("non_test_inventory", packet["baseline"])
        self.assertNotIn("test_inventory", packet["candidate"])
        self.assertNotIn("report", packet)
        self.assertNotIn("report", packet["candidate"])
        self.assertEqual(packet["request"], self.start["request"])
        self.assertEqual(packet["contract"], self.start["contract"])
        self.assertEqual(packet["baseline"]["target"]["snapshot"], first["snapshot"])
        self.assertEqual(packet["candidate"]["target"]["snapshot"], verified["snapshot"])
        self.assertEqual(packet["baseline"]["runs"], first["runs"])
        self.assertEqual(packet["candidate"]["runs"], verified["runs"])
        for secret in (self.pin, str(self.home), self.start["authority"], self.start["builder"],
                       self.inspect["evidence"]):
            self.assertNotIn(secret, json.dumps(packet))
        self.assertEqual(self.call("finish", self.review())["decision"], "local handoff")
        self.assertEqual(self.call("check")["decision"], "local handoff")
        events = [json.loads(line) for line in self.path.read_bytes().splitlines()]
        self.assertEqual(events[0]["binding"]["version"], "standard-v1")
        self.assertEqual([e["action"] for e in events],
                         "start gate results inspect gate results inspect review".split())
        self.assertNotIn('"report":', json.dumps(events))
        self.call("packet", blocked=True)

    def test_verify_matches_reader_on_masked_index_and_pending_files(self):
        self.build()
        self.source.write_text("count = 0\n")
        self.git("add", "count.py")
        self.source.write_text("count = 1\n")
        (self.repo / "new").write_bytes(b"raw text")
        index = (self.repo / ".git/index").read_bytes()
        verified = self.call("verify", self.gate)
        report = verified["report"]
        self.assertIn("base -> index", report)
        self.assertIn("-count = 0\n+count = 1", report)
        self.assertIn("untracked", report)
        self.assertIn("+raw text", report)
        packet = self.call("confirm", self.inspect)["packet"]
        self.assertIn(packet["candidate"]["target"]["inventory_sha256"], report)
        self.assertEqual(report.encode(), subprocess.check_output(packet["inspection"], cwd=self.repo))
        self.assertEqual(index, (self.repo / ".git/index").read_bytes())

    def test_verify_unsupported_report_preserves_results_without_partial_output(self):
        self.build()
        (self.repo / "binary").write_bytes(b"\0")
        before = self.pin
        error = self.call("verify", self.gate, blocked=True)
        self.assertIn("Binary content", error)
        latest = error.split("Results receipt ")[1].splitlines()[0]
        self.call("resume", pin=before, blocked=True)
        self.assertEqual(self.call("resume", pin=latest)["phase"], "inspect")
        last = json.loads(self.path.read_bytes().splitlines()[-1])
        self.assertEqual(last["action"], "results")
        self.assertIn("test_value", last["data"][0]["log"])
        self.call("packet", blocked=True)
        self.call("check", blocked=True)

    def test_verify_drift_during_render_withholds_report_and_preserves_pin(self):
        self.build()
        inspector = self.tool[-2].with_name("inspect_change.py")
        with inspector.open("a") as script:
            script.write("""
original = render
def render(target):
    yield from original(target)
    Path('late').touch()
""")
        error = self.call("verify", self.gate, blocked=True)
        self.assertIn("target changed", error)
        latest = error.split("Results receipt ")[1].splitlines()[0]
        self.call("resume", pin=latest, blocked=True)
        (self.repo / "late").unlink()
        self.assertEqual(self.call("resume", pin=latest)["phase"], "inspect")
        self.call("check", blocked=True)

    def test_confirm_requires_observation_and_current_target(self):
        original = self.call("prepare", self.discovered())
        self.call("verify", self.gate, blocked=True)
        self.call("confirm", dict(self.inspect, passed=2), blocked=True)
        self.source.write_text("count = 2\n")
        self.call("confirm", self.inspect, blocked=True)
        self.source.write_text("count = 1\n")
        self.call("confirm", self.inspect)
        self.source.write_text("count = 2\n")
        self.call("verify", self.gate, pin=original["sha256"], blocked=True)
        self.call("verify", [[sys.executable, "-c", "raise SystemExit(1)"]], blocked=True)
        self.call("verify", self.gate)
        self.call("packet", blocked=True)
        self.call("finish", self.review(), blocked=True)
        self.call("confirm", self.inspect)
        self.call("finish", self.review(reader="builder"), blocked=True)
        self.call("finish", dict(self.review(), open=["outstanding issue"]), blocked=True)
        self.source.write_text("count = 3\n")
        self.call("packet", blocked=True)
        self.call("finish", self.review(), blocked=True)

    def test_packet_survives_repair_and_blocked_reader_without_prior_conclusions(self):
        original = self.call("prepare", self.discovered())
        self.call("confirm", self.inspect)
        self.source.write_text("count = 0\n")
        failed = self.call("verify", self.gate, failed=True)
        self.assertEqual(failed["phase"], "rejected")
        self.assertNotIn("report", failed)
        self.assertIn("AssertionError", failed["runs"][0]["log"])
        self.call("packet", blocked=True)
        self.call("reserve", dict(reason="correct candidate error"))
        self.source.write_text("count = 3\n")
        final = self.call("verify", self.gate)
        self.assertIn("+count = 3", final["report"])
        packet = self.call("confirm", self.inspect)["packet"]
        self.assertEqual(packet["baseline"]["runs"], original["runs"])
        self.assertEqual(packet["candidate"]["runs"], final["runs"])
        self.assertNotIn("AssertionError", json.dumps(packet))
        blocked = self.call("finish", self.review("BLOCKED"), failed=True)
        self.assertNotIn("decision", blocked)
        self.assertEqual(blocked["repairs_used"], 1)
        self.call("packet", blocked=True)
        self.call("retry", dict(resolution="reader search restored"))
        raw = self.path.read_bytes()
        self.assertEqual(self.call("packet")["packet"], packet)
        self.assertEqual(self.path.read_bytes(), raw)
        self.call("finish", self.review(), blocked=True)
        done = self.call("finish", self.review(reader="different"))
        self.assertEqual((done["decision"], done["repairs_used"]), ("local handoff", 1))

    def test_existing_reproduced_baseline_and_live_qa_in_packet(self):
        self.start["ui"] = True
        self.source.write_text("count = 0\n")
        self.call("start", self.discovered())
        self.call("gate", self.gate, failed=True)
        self.call("inspect", dict(reproduced_bug="requested test_value error"))
        self.source.write_text("count = 3\n")
        self.call("gate", self.gate)
        self.call("confirm", self.inspect, blocked=True)
        qa = {"desktop": "a large page", "375px": "a small page"}
        self.call("inspect", dict(self.inspect, qa=qa))
        packet = self.call("packet")["packet"]
        self.assertTrue(packet["baseline"]["reproduced_bug"])
        self.assertEqual(packet["baseline"]["runs"][0]["exit"], 1)
        self.assertEqual(packet["candidate"]["qa"], qa)
        self.assertNotIn("requested test_value error", json.dumps(packet))
        again = self.call("finish", self.review("REPAIR"), failed=True)
        self.assertEqual(again["phase"], "rejected")
        self.assertNotIn("decision", again)

    def test_packet_uses_installed_inspector_and_lists_rule_candidates(self):
        guide = self.repo / ".agents/rules/project.md"
        guide.parent.mkdir(parents=True)
        guide.write_text("Use a focused regression test.\n")
        (self.repo / "AGENTS.md").write_text("Read the project rules.\n")
        self.build()
        shadow = self.repo / "scripts/inspect_change.py"
        shadow.parent.mkdir()
        shadow.write_text("raise AssertionError('project script invoked')\n")
        verified = self.call("verify", self.gate)
        packet = self.call("confirm", self.inspect)["packet"]
        self.assertEqual(packet["rule_paths"], [".agents/rules/project.md", "AGENTS.md"])
        canonical = SHIP.parent / "review/references/reader-brief.md"
        self.assertEqual(packet["brief"], canonical.read_text(encoding="utf-8"))
        self.assertEqual(self.call("packet")["packet"], packet)
        self.assertIn("staged", packet["brief"])
        self.assertIn("`inspection`", packet["brief"])
        self.assertIn("`candidate.target`", packet["brief"])
        self.assertIn("--no-optional-locks", packet["guide"])
        self.assertEqual(packet["inspection"][3], str(self.tool[-2].with_name("inspect_change.py")))
        report = subprocess.check_output(packet["inspection"], cwd=self.repo, text=True)
        self.assertEqual(report, verified["report"])
        self.assertIn("+count = 2", report)
        self.assertIn(packet["candidate"]["target"]["inventory_sha256"], report)

    def test_withheld_packet_preserves_inspection_receipt(self):
        for name, private in (("literal", str(self.home / ".yadl/standard")),
                              ("alias", "~/.yadl/standard")):
            self.tool[-1] = name
            self.source.write_text("count = 1\n")
            self.start["request"] = f"Private legacy directions at {private}/records"
            self.build()
            self.call("verify", self.gate)
            err = self.call("confirm", self.inspect, blocked=True)
            self.assertIn("Withhold the packet", err)
            pin = err.split("Inspection receipt ")[1].splitlines()[0]
            self.assertEqual(self.call("resume", pin=pin)["phase"], "review")
            self.call("packet", blocked=True)

    def test_prepare_missing_executable_emits_recoverable_reservation(self):
        self.gate[:] = [[str(self.repo.parent / "missing")]]
        err = self.call("prepare", self.discovered(), blocked=True)
        initial = err.splitlines()[0].split()[-1]
        reserved = err.split("Gate reservation ")[1].splitlines()[0]
        self.call("resume", pin=initial, blocked=True)
        self.assertEqual(self.call("resume", pin=reserved, failed=True)["phase"], "running")
        self.call("check", blocked=True)

    def test_finish_checks_again_in_a_new_process_and_retains_review_on_drift(self):
        self.build()
        self.candidate()
        # Only the fresh check sees this change, after a CLEAR has been recorded.
        script = self.tool[-2]
        script.write_text("import sys\nif sys.argv[2] == 'check': open('late', 'w').close()\n"
                          + script.read_text())
        err = self.call("finish", self.review(), blocked=True)
        self.assertIn("target changed", err)
        reviewed = err.split("Review receipt ")[1].splitlines()[0]
        self.assertEqual(self.path.read_bytes().count(b'"action": "review"'), 1)
        (self.repo / "late").unlink()
        self.assertEqual(self.call("resume", pin=reviewed)["phase"], "ready")
        self.call("finish", self.review(), blocked=True)

    def test_host_capture_keeps_verbatim_inputs_and_independent_pins(self):
        # The session retains receipts separately. It cannot supply the gate
        # or override an agent observation through this channel.
        self.tool[-1] = "-"
        retained = {}

        def exchange(action, data, extra=None, blocked=False):
            with tempfile.TemporaryFile() as channel:
                channel.write(json.dumps({**retained, **(extra or {})}).encode())
                channel.seek(0)
                fd = channel.fileno()
                result = subprocess.run([*self.tool, action, "--session-fd", str(fd)],
                                        input=json.dumps(data).encode(), cwd=self.repo,
                                        env=dict(os.environ, HOME=str(self.home)),
                                        pass_fds=(fd,), capture_output=True, timeout=30)
            if blocked:
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(b"BLOCKED", result.stderr)
                self.assertFalse(result.stdout)
                return result.stderr
            self.assertEqual(result.returncode, 0, result.stderr)
            record = json.loads(result.stdout)
            retained["sha256"] = record["sha256"]
            if action == "prepare":
                retained["id"] = record["id"]
            return record

        original = self.discovered()
        task = original.copy()
        captured = {name: task.pop(name) for name in ("builder", "request")}
        self.assertIn(b"Conflicting session inputs", exchange("prepare", original, captured, blocked=True))
        exchange("prepare", task, captured)
        old = retained.copy()
        exchange("confirm", self.inspect)
        self.source.write_text("count = 2\n")
        exchange("verify", self.gate, old, blocked=True)
        exchange("verify", self.gate, dict(gate=self.gate), blocked=True)
        exchange("verify", self.gate)
        self.current = exchange("confirm", self.inspect)
        self.assertEqual(self.current["packet"]["request"], captured["request"])
        decision = self.review()
        response = {name: decision.pop(name) for name in ("reader", "access", "snapshot", "reply")}
        exchange("finish", decision, dict(response, reader=captured["builder"]), blocked=True)
        ready = exchange("finish", decision, response)
        self.assertEqual(ready["decision"], "local handoff")
        rows = [json.loads(line) for line in Path(ready["locator"]).read_bytes().splitlines()]
        self.assertEqual(rows[0]["data"], self.start)
        self.assertEqual(rows[-1]["data"], self.review())

    def test_restart_after_scratch_loss_and_repeated_check_are_read_only(self):
        marker = self.repo.parent / "runs"
        self.gate.append([sys.executable, "-c", "import sys; open(sys.argv[1],'a').write('x'); print('built')",
                          str(marker)])
        self.build()
        self.call("save", dict(builder="builder", progress="Changed count, gate outstanding"))
        self.assertEqual(self.call("resume")["phase"], "build")
        self.call("gate", self.gate)
        self.assertEqual(self.call("resume")["phase"], "inspect")
        self.call("inspect", self.inspect)
        self.assertEqual(self.call("resume")["phase"], "review")
        self.call("check", blocked=True)
        reply = self.review()
        reply["deferred"] = [dict(location="board:1", trigger="zero", impact="wrong label",
                                  mitigation="use CSV", revisit="before UI changes", inherited=True)]
        self.call("review", reply)
        marker.unlink()
        raw = self.path.read_bytes()
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.path.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual(json.loads(raw.splitlines()[-1])["data"], reply)
        self.assertIn(b"test_value", raw)
        self.assertIn(b"built", raw)
        for _ in range(2):
            self.assertEqual(self.call("check")["decision"], "local handoff")
        self.assertFalse(marker.exists())
        self.assertEqual(self.path.read_bytes(), raw)
        self.assertEqual(self.git("status", "--porcelain"), "M count.py")

    def test_interrupted_repair_keeps_allowance_and_requires_new_reader(self):
        self.build()
        self.candidate()
        self.call("review", self.review("REPAIR"), failed=True)
        old = self.pin
        self.call("reserve", {"reason": "confirmed third row defect"})
        self.call("resume", pin=old, blocked=True)
        self.assertEqual(self.call("resume")["repairs_used"], 1)
        self.call("reserve", {"reason": "try again"}, blocked=True)
        self.call("gate", self.gate, blocked=True)
        self.source.write_text("count = 3\n")
        self.call("resume", blocked=True)
        self.call("save", dict(builder="second-builder", progress="repair implemented"))
        self.assertEqual(self.call("resume")["phase"], "repair")
        self.call("review", self.review(reader="fresh"), blocked=True)
        self.candidate()
        for reader in ("builder", "second-builder", "generalist"):
            self.call("review", self.review(reader=reader), blocked=True)
        self.call("review", self.review(reader="fresh"))
        self.assertEqual(self.call("check")["repairs_used"], 1)

    def test_failed_candidate_and_reader_share_one_repair(self):
        self.build()
        self.source.write_text("count = 0\n")
        self.assertEqual(self.call("gate", self.gate, failed=True)["phase"], "rejected")
        self.call("inspect", self.inspect, blocked=True)
        self.call("reserve", dict(reason="reproduced candidate failure"))
        self.source.write_text("count = 3\n")
        self.candidate()
        self.call("review", self.review("REPAIR"), failed=True)
        self.assertEqual(self.call("resume", failed=True)["phase"], "exhausted")
        self.call("reserve", dict(reason="second repair"), blocked=True)
        self.call("retry", dict(resolution="new session"), blocked=True)
        self.call("check", blocked=True)

    def test_finish_rejects_markdown_without_rewriting_reader_verdicts(self):
        self.build()
        self.candidate()
        record = self.path.read_bytes()
        for verdict in ("CLEAR", "REPAIR", "BLOCKED"):
            with self.subTest(verdict=verdict):
                reply = self.review(verdict)
                reply["reply"] = reply["reply"].replace(verdict, f"**{verdict}**", 1)
                self.assertIn("Incomplete reader reply", self.call("finish", reply, blocked=True))
                self.assertEqual(record, self.path.read_bytes())

    def test_blocked_reader_and_escalation(self):
        self.build()
        self.candidate()
        self.call("review", self.review("BLOCKED"), failed=True)
        self.call("check", blocked=True)
        self.call("reserve", dict(reason="override"), blocked=True)
        self.call("retry", dict(resolution="restored read-only caller search"))
        self.call("review", self.review(), blocked=True)
        self.call("stop", dict(reason="discovered change to public contract, need Full"), failed=True)
        self.assertEqual(self.call("resume", failed=True)["phase"], "stopped")
        self.call("review", self.review(reader="fresh"), blocked=True)

    def test_stale_pin_wrong_repository_branch_and_hidden_layers(self):
        self.build()
        self.candidate()
        self.call("review", self.review())
        clone = self.repo.parent / "other"
        self.git("clone", "-q", "--no-local", ".", str(clone))
        self.call("resume", repo=clone, blocked=True)
        self.git("switch", "-qc", "same-commit")
        self.call("check", blocked=True)
        self.git("switch", "-q", "main")
        self.call("check", pin="0"*64, blocked=True)
        new = self.repo / "late"
        new.touch()
        self.call("check", blocked=True)
        new.unlink()
        self.call("check")
        self.source.write_text("count = 5\n")
        self.git("add", "count.py")
        self.source.write_text("count = 2\n")
        self.call("check", blocked=True)
        self.call("save", dict(builder="builder", progress="try to retarget"), blocked=True)

    def test_binds_exact_gate_and_stops_on_drift(self):
        marker = self.repo.parent / "unexpected"
        self.gate[:] = [[sys.executable, "-c", "open('added','w').close()"],
                        [sys.executable, "-c", f"open({str(marker)!r},'w').close()"]]
        self.call("start", self.discovered())
        self.call("gate", self.gate[1:], blocked=True)
        self.call("gate", self.gate, blocked=True)
        self.assertFalse(marker.exists())
        self.call("check", blocked=True)

    def test_missing_staged_original_blocks_resume_and_handoff(self):
        removed, replaced = self.repo / "removed", self.repo / "replaced"
        removed.write_text("deleted contents\n")
        replaced.write_text("original contents\n")
        self.git("add", ".")
        self.commit()
        self.start["base"] = self.git("rev-parse", "HEAD")
        removed.unlink()
        replaced.write_text("replacement contents\n")
        self.git("add", "-u")
        self.build()
        report = self.call("verify", self.gate)["report"]
        self.assertIn("-deleted contents", report)
        self.assertIn("-original contents", report)
        self.call("confirm", self.inspect)
        self.assertEqual(self.call("finish", self.review())["decision"], "local handoff")
        for version in ("HEAD:removed", "HEAD:replaced", ":replaced"):
            with self.subTest(version=version):
                self.check_missing_blob(self.git("rev-parse", version))

    def test_missing_staged_only_blob_blocks_resume_and_handoff(self):
        note = self.repo / "note"
        note.write_text("pre-existing staged edit\n")
        self.git("add", "note")
        note.write_text("different working copy\n")
        self.build()
        self.candidate()
        self.call("review", self.review())
        self.call("check")
        self.check_missing_blob(self.git("rev-parse", ":note"))

    def check_missing_blob(self, oid):
        obj = self.repo / ".git/objects" / oid[:2] / oid[2:]
        backup = self.repo / ".git/saved"
        obj.rename(backup)
        try:
            for action in ("resume", "check"):
                self.assertIn("staged", self.call(action, blocked=True))
        finally:
            backup.rename(obj)
        self.assertEqual(self.call("check")["decision"], "local handoff")

    def test_unencodable_checkpoint_preserves_previous_record(self):
        self.build()
        raw = self.path.read_bytes()
        path = self.repo / os.fsdecode(b"caf\xe9")
        path.touch()
        progress = dict(builder="builder", progress="count implemented")
        self.call("save", progress, blocked=True)
        self.assertEqual(raw, self.path.read_bytes())
        path.rename(self.repo / "café")
        progress["progress"] = "Added café"
        self.call("save", progress)
        self.assertEqual(self.call("resume")["phase"], "build")

    def test_reproduced_bug_must_not_mask_a_skipped_earlier_suite(self):
        self.source.write_text("count = 0\n")
        earlier = self.repo / "earlier.py"
        for skip in (True, False):
            self.tool[-1] = "skipped" if skip else "passed"
            earlier.write_text(f"import unittest\n@unittest.skipIf({skip}, 'missing')\n"
                               "class Earlier(unittest.TestCase):\n    def test_required(self): pass\n")
            self.gate[:] = [[sys.executable, "-B", "-m", "unittest", module, "-v"]
                            for module in ("earlier", "test_count")]
            self.call("start", self.discovered())
            self.call("gate", self.gate, failed=True)
            self.call("inspect", dict(reproduced_bug="test_value fails at zero"), blocked=skip)
            if not skip:
                self.assertEqual(self.call("resume")["phase"], "build")

    def test_missing_suite_cannot_authorize_a_baseline_bug(self):
        for index, flags in enumerate((["-m", "unittest"], ["-munittest"], ["-Bmunittest"],
                                       ["-Bm", "unittest"], ["-m", "unittest.__main__"])):
            with self.subTest(flags=flags):
                self.tool[-1] = f"missing-{index}"
                self.gate[:] = [[sys.executable, "-B", *flags, "missing_suite"]]
                failed = self.call("prepare", self.discovered(), failed=True)
                self.assertIn("unittest.loader._FailedTest", failed["runs"][0]["log"])
                self.call("confirm", dict(reproduced_bug="the requested regression"), blocked=True)
                self.assertEqual(self.call("resume", failed=True)["phase"], "baseline-failed")

    def test_quiet_loader_diagnostic_cannot_prove_a_failure(self):
        self.check_quiet_loader("loading")

    def test_quiet_loader_diagnostic_resembling_an_error_header(self):
        self.check_quiet_loader("==== Imports ====\nERROR: loading")

    def check_quiet_loader(self, diagnostic):
        (self.repo / "broken.py").write_text(
            f"import sys\nsys.stderr.write({diagnostic!r})\nraise ImportError('broken import')\n")
        (self.repo / "earlier.py").write_text(
            "import unittest\nclass Earlier(unittest.TestCase):\n"
            "    def test_real(self): raise RuntimeError('actual error')\n")
        quiet = [[sys.executable, "-B", "-m", "unittest", "-q", "broken"]]
        with self.subTest(phase="baseline"):
            failed = self.call("prepare", dict(self.discovered(), gate=quiet), failed=True)
            log = failed["runs"][0]["log"]
            self.assertIn(diagnostic + "====", log)
            self.assertIn("ERROR: broken (unittest.loader._FailedTest.broken)", log)
            self.call("confirm", dict(reproduced_bug="the requested regression"), blocked=True)
            self.assertEqual(self.call("resume", failed=True)["phase"], "baseline-failed")
        with self.subTest(phase="focus"):
            self.tool[-1] = "quiet-focus"
            self.begin_focus("fail")
            self.assertEqual(self.call("gate", quiet, failed=True)["phase"], "focus")
            self.assertEqual(self.call("resume")["phase"], "focus")
            # A genuine earlier error cannot hide a later loader section.
            mixed = self.call("gate", [[*quiet[0][:-1], "earlier", "broken"]], failed=True)
            log = mixed["runs"][0]["log"]
            self.assertLess(log.index("ERROR: test_real"), log.index("ERROR: broken"))
            self.assertEqual(mixed["phase"], "focus")

    def test_genuine_failure_can_mention_the_loader_class(self):
        captured = "=" * 70 + "\nERROR: missing (unittest.loader._FailedTest.missing)\n" + "-" * 70
        with (self.repo / "test_count.py").open("a") as f:
            f.write("    def test_message(self): self.fail('unexpected unittest.loader._FailedTest output:"
                    "\\nERROR: missing (unittest.loader._FailedTest.missing)')\n"
                    "    def test_captured(self):\n"
                    "        'A short description before the lower separator.'\n"
                    "        with self.subTest('case'):\n"
                    f"            self.fail({captured!r})\n"
                    "    def test_ordinary(self):\n"
                    f"        self.fail({captured!r})\n")
        failed = self.call("prepare", self.discovered(), failed=True)
        self.assertIn("FAIL: test_message", failed["runs"][0]["log"])
        self.assertIn("test_captured) [case]", failed["runs"][0]["log"])
        self.assertIn("FAIL: test_ordinary", failed["runs"][0]["log"])
        self.assertEqual(failed["runs"][0]["log"].count("AssertionError: " + captured), 2)
        self.assertIn("\nERROR: missing (unittest.loader._FailedTest.missing)\n", failed["runs"][0]["log"])
        confirmed = self.call("confirm", dict(reproduced_bug="test_message reported the wrong class"))
        self.assertEqual(confirmed["phase"], "build")

    def test_silent_supporting_check_preserves_positive_test_evidence(self):
        silent = [sys.executable, "-c", "pass"]
        tests, = self.gate
        for index in (0, 1):
            with self.subTest(index=index):
                self.tool[-1] = f"silent-{index}"
                self.source.write_text("count = 1\n")
                self.gate[:] = [tests]
                self.gate.insert(index, silent)
                original = self.call("prepare", self.discovered())
                self.call("confirm", dict(self.inspect, passed=2), blocked=True)
                self.assertEqual(self.call("confirm", self.inspect)["phase"], "build")
                self.source.write_text("count = 2\n")
                final = self.call("verify", self.gate)
                packet = self.call("confirm", self.inspect)["packet"]
                for key, result in (("baseline", original), ("candidate", final)):
                    self.assertEqual(packet[key]["runs"], result["runs"])
                    self.assertEqual(result["runs"][index],
                                     dict(command=silent, log="", exit=0, confirmed=True))
                    self.assertIn("test_value", result["runs"][1 - index]["log"])

    def test_silent_check_beside_manually_inspected_runner(self):
        (self.repo / "checks.py").write_text(
            "import count, sys\nassert sys.argv[1:] == ['-munittest']\n"
            "assert count.count >= 1\nprint('count passed')\n")
        silent = [sys.executable, "-c", "pass"]
        observation = dict(self.inspect, evidence="count passed")
        runner = self.home / "runner"
        runner.write_text("#!/bin/sh\ntest -s count.py && echo 'count passed'\n")
        runner.chmod(0o700)
        for number, command in enumerate((
            [sys.executable, "-B", "-m", "checks", "-munittest"],
            [sys.executable, "-B", "checks.py", "-munittest"],
            [str(runner), "tests/python", "-munittest"],
            [str(runner), "tests/python", "-m", "unittest"],
        )):
            with self.subTest(command=command):
                self.tool[-1] = f"manual-{number}"
                index = number % 2
                self.source.write_text("count = 1\n")
                self.gate[:] = [silent]
                self.gate.insert(index, command)
                baseline = self.call("prepare", self.discovered())
                self.assertEqual(baseline["runs"][index]["log"].strip(), "count passed")
                self.assertEqual(self.call("confirm", observation)["phase"], "build")
                self.source.write_text("count = 2\n")
                self.call("verify", self.gate)
                self.assertEqual(self.call("confirm", observation)["phase"], "review")

    def test_silent_or_failing_checks_cannot_substitute_for_passes(self):
        silent = [sys.executable, "-c", "pass"]
        tests, = self.gate
        debug = self.home / "python3-dbg"
        debug.symlink_to(sys.executable)
        (self.repo / "quiet.py").write_text("import os\nos._exit(0)\n")
        for name, gate, failed in (
            ("silent", [silent, silent], False),
            ("missing", [tests, [sys.executable, "-B", "-m", "unittest", "quiet"]], False),
            ("compact", [tests, [sys.executable, "-B", "-munittest", "quiet"]], False),
            ("debug", [tests, [str(debug), "-B", "-m", "unittest", "quiet"]], False),
            ("env", [tests, ["env", "PYTHONDONTWRITEBYTECODE=1", sys.executable, "-W", "ignore",
                             "-X", "dev", "-Bmunittest", "quiet"]], False),
            ("error", [tests, [sys.executable, "-c", "exit(1)"]], True),
        ):
            with self.subTest(name=name):
                self.tool[-1] = name
                self.gate[:] = gate
                result = self.call("prepare", self.discovered(), failed=failed)
                self.assertEqual(result["runs"][-1]["log"], "")
                self.call("confirm", self.inspect, blocked=True)
                self.call("confirm", dict(reproduced_bug="no output"), blocked=True)

    def test_unittest_allows_diagnostics_but_not_conflicting_summaries(self):
        test = self.repo / "test_count.py"
        conflict = "Ran 0 tests in 0.1s\n\nOK"
        progress = "Ran 2 tests in 0.1s\nOK to continue"
        for name, flags, output, flush, blocked in (
            ("diagnostic", [], "diagnostic", False, False),
            ("progress-buffered", [], progress, False, False),
            ("progress-unbuffered", ["-u"], progress, False, False),
            ("buffered", [], conflict, False, True),
            ("unbuffered", ["-u"], conflict, False, True),
            ("flushed", [], conflict, True, True),
            ("failed", [], "Ran 1 test in 0.1s\n\nFAILED (errors=1)", True, True),
            ("empty", [], "Ran 0 tests in 0.1s\n\nNO TESTS RAN", False, True),
        ):
            with self.subTest(name=name):
                self.tool[-1] = name
                # Ignore the host's PYTHONUNBUFFERED so each case controls its own buffering.
                self.gate[0] = [sys.executable, "-E", *flags, "-B", "-m", "unittest", "discover", "-v"]
                test.write_text("import unittest\nclass Case(unittest.TestCase):\n"
                                f"    def test_value(self): print({output!r}, flush={flush})\n")
                run, = self.call("prepare", self.discovered())["runs"]
                self.assertEqual(run["exit"], 0)
                self.assertIn((" ... " if flags or flush else "\n") + output, run["log"])
                if blocked:
                    error = self.call("confirm", self.inspect, blocked=True)
                    self.assertIn("conflicting unittest summaries", error)
                else:
                    self.assertEqual(self.call("confirm", self.inspect)["phase"], "build")

    def add_conflicting_failure(self):
        with (self.repo / "test_count.py").open("a") as f:
            f.write("    def test_failure(self):\n"
                    "        print('Ran 1 test in 0.1s\\n\\nOK', flush=True)\n"
                    "        self.fail('actual failure')\n")

    def test_unittest_conflict_cannot_prove_a_failing_regression(self):
        self.begin_focus("fail")
        self.add_conflicting_failure()
        result = self.call("gate", self.focus, failed=True)
        self.assertEqual(result["runs"][0]["exit"], 1)
        self.assertEqual(result["phase"], "focus")
        self.assertEqual(self.call("resume")["phase"], "focus")

    def test_unittest_conflict_cannot_prove_a_baseline_bug(self):
        self.add_conflicting_failure()
        self.call("prepare", self.discovered(), failed=True)
        self.call("confirm", dict(reproduced_bug="actual failure"), blocked=True)

    def add_optional_class(self):
        with (self.repo / "test_count.py").open("a") as f:
            f.write("\nclass Optional(unittest.TestCase):\n"
                    "    @classmethod\n"
                    "    def setUpClass(cls): raise unittest.SkipTest('optional service')\n"
                    "    def test_remote(self): pass\n")

    def test_optional_class_skip_preserves_named_passes(self):
        self.add_optional_class()
        baseline = self.call("prepare", self.discovered())
        log = baseline["runs"][0]["log"]
        self.assertIn("setUpClass (test_count.Optional) ... skipped", log)
        self.assertIn("Ran 1 test in", log)
        self.assertIn("OK (skipped=1)", log)
        self.call("confirm", dict(self.inspect, skipped_required=1), blocked=True)
        self.call("confirm", dict(self.inspect, passed=2), blocked=True)
        self.assertEqual(self.call("confirm", self.inspect)["phase"], "build")
        self.source.write_text("count = 2\n")
        self.call("verify", self.gate)
        self.assertEqual(self.call("confirm", self.inspect)["phase"], "review")
        self.assertEqual(self.call("resume")["phase"], "review")

    def test_class_and_method_skips_require_consistent_verbose_results(self):
        with (self.repo / "test_count.py").open("a") as f:
            f.write("    def test_other(self):\n"
                    "        'A second result with a description.'\n"
                    "        pass\n"
                    "    @unittest.skip('optional method')\n"
                    "    def test_skip(self): pass\n"
                    "    @classmethod\n"
                    "    def tearDownClass(cls):\n"
                    "        import sys\n"
                    "        print('Connecting (service)', file=sys.stderr)\n"
                    "        raise unittest.SkipTest('optional cleanup')\n")
        baseline = self.call("prepare", self.discovered())
        self.assertIn("Ran 3 tests in", baseline["runs"][0]["log"])
        self.assertIn("OK (skipped=2)", baseline["runs"][0]["log"])
        self.call("confirm", self.inspect, blocked=True)
        self.assertEqual(self.call("confirm", dict(self.inspect, passed=2))["phase"], "build")

    def test_class_skip_with_no_visible_pass_stays_blocked(self):
        self.add_optional_class()
        self.gate[0].remove("-v")
        baseline = self.call("prepare", self.discovered())
        self.assertIn("OK (skipped=1)", baseline["runs"][0]["log"])
        self.call("confirm", self.inspect, blocked=True)

    def replay_old_results_then_skip(self):
        (self.repo / "test_count.py").write_text(
            "import sys, unittest\nclass Current(unittest.TestCase):\n"
            "    def test_current(self):\n"
            "        print(\"setUpClass (prior.Optional) ... skipped 'offline'\", file=sys.stderr)\n"
            "        print('test_pass (prior.Case.test_pass) ... ok', file=sys.stderr)\n"
            "        self.skipTest('unavailable')\n")

    def test_skipped_only_run_cannot_claim_replayed_results(self):
        self.replay_old_results_then_skip()
        for number, flags in enumerate(([], ["-q"], ["--verbose", "--quiet"], ["-vq"], ["-v", "--q"])):
            with self.subTest(flags=flags):
                self.tool[-1] = f"copied-{number}"
                self.gate[:] = [[sys.executable, "-B", "-m", "unittest", "discover", *flags]]
                run, = self.call("prepare", self.discovered())["runs"]
                self.assertIn("test_pass (prior.Case.test_pass) ... ok", run["log"])
                self.assertIn("OK (skipped=1)", run["log"])
                self.call("confirm", dict(self.inspect, evidence="test_pass passed"), blocked=True)
                self.assertEqual(self.call("resume")["phase"], "inspect")

    def test_skipped_only_focus_cannot_advance_from_replayed_results(self):
        self.begin_focus()
        self.replay_old_results_then_skip()
        for flags in ([], ["-q"]):
            gate = [[sys.executable, "-Bmunittest", *flags, "test_count"]]
            result = self.call("gate", gate, failed=True)
            self.assertEqual(result["phase"], "focus")
            self.assertEqual(self.call("resume")["phase"], "focus")
            self.call("verify", self.gate, blocked=True)

    def test_optional_fixture_with_progress(self):
        for name, flags, flush in (("buffered", [], False), ("unbuffered", ["-u"], False),
                                   ("flushed", [], True)):
            with self.subTest(name=name):
                self.tool[-1] = name
                self.gate[:] = [[sys.executable, "-E", *flags, "-B", "-m", "unittest", "discover", "--verbose"]]
                (self.repo / "test_count.py").write_text(
                    "import unittest\nclass Real(unittest.TestCase):\n"
                    "    def test_value(self):\n"
                    f"        print('Ran 2 tests in 0.1s\\nOK to continue', flush={flush})\n")
                self.add_optional_class()
                run, = self.call("prepare", self.discovered())["runs"]
                self.assertIn("OK (skipped=1)", run["log"])
                if flags or flush:
                    self.assertIn("OK to continue\nok\n", run["log"])
                self.call("confirm", dict(self.inspect, passed=2), blocked=True)
                self.assertEqual(self.call("confirm", self.inspect)["phase"], "build")

    def test_setup_diagnostic_cannot_hide_module_skip(self):
        self.gate[:] = [[sys.executable, "-Bmunittest", "discover", "-qv"]]
        (self.repo / "test_optional.py").write_text(
            "import sys, unittest\ndef setUpModule():\n"
            "    print('ok', file=sys.stderr)\n"
            "    print('Connecting (service)', file=sys.stderr)\n"
            "    raise unittest.SkipTest('offline')\n"
            "class Optional(unittest.TestCase):\n    def test_remote(self): pass\n")
        with (self.repo / "test_count.py").open("a") as f:
            f.write("    def test_second(self): pass\n")
        run, = self.call("prepare", self.discovered())["runs"]
        self.assertIn("Connecting (service)\nsetUpModule (test_optional) ... skipped", run["log"])
        self.call("confirm", self.inspect, blocked=True)
        self.assertEqual(self.call("confirm", dict(self.inspect, passed=2))["phase"], "build")

    def test_class_skip_with_conflicting_named_results_stays_blocked(self):
        self.add_optional_class()
        with (self.repo / "test_count.py").open("a") as f:
            f.write("\nimport sys\nprint('test_old (old.Case.test_old) ... ok', file=sys.stderr)\n")
        self.call("prepare", self.discovered())
        for passed in (1, 2):
            error = self.call("confirm", dict(self.inspect, passed=passed), blocked=True)
            self.assertIn("Inconsistent verbose unittest results", error)

    def test_does_not_accept_empty_or_skipped_suites(self):
        for empty in (True, False):
            self.tool[-1] = "empty" if empty else "skipped"
            (self.repo / "test_count.py").write_text("" if empty else
                "import unittest\n@unittest.skip('missing')\nclass Case(unittest.TestCase):\n"
                "    def test_required(self): pass\n")
            self.call("start", self.discovered())
            # Python versions differ on whether empty discovery returns 0 or 5.
            status = subprocess.run(self.gate[0], cwd=self.repo, capture_output=True)
            self.call("gate", self.gate, failed=status.returncode != 0)
            self.call("inspect", self.inspect, blocked=True)
            self.call("inspect", dict(reproduced_bug="empty is the bug"), blocked=True)
            self.call("check", blocked=True)

    def test_requires_positive_inspection_and_live_qa(self):
        self.start["ui"] = True
        self.build()
        self.call("gate", self.gate)
        qa = {"desktop": "journey A passed", "375px": "journey B passed"}
        for bad in (self.inspect, dict(self.inspect, qa={"desktop": "ok"}), dict(self.inspect, qa=qa, passed=99),
                    dict(self.inspect, qa=qa, passed=True), dict(self.inspect, qa=qa, skipped_required=1)):
            self.call("inspect", bad, blocked=True)
        self.call("inspect", dict(self.inspect, qa=qa))
        for change in (dict(reader="builder"), dict(snapshot="old"), dict(reply="CLEAR\n"),
                       dict(reply="CLEAR\n<verbatim evidence>"), dict(inspection="<proof>"),
                       dict(access="write"), dict(open=["still failing"]), dict(deferred=[{}])):
            self.call("review", dict(self.review(), **change), blocked=True)

    def test_corruption_torn_save_and_incomplete_ids(self):
        self.call("start", self.discovered())
        self.call("start", self.discovered(), blocked=True)
        raw = self.path.read_bytes()
        for damaged in (raw.replace(b"twice", b"other"), raw[:-1], raw + b"{", raw + raw):
            self.path.write_bytes(damaged)
            self.call("resume", blocked=True)
        self.path.unlink()
        self.call("resume", blocked=True)
        self.call("start", self.discovered(), blocked=True)

    def test_storage_rejects_unsafe_paths_and_file_substitution(self):
        self.call("start", self.discovered(), root=self.repo / "out", blocked=True)
        self.assertFalse((self.repo / "out").exists())
        self.call("start", self.discovered(), root=self.repo.parent, blocked=True)
        self.call("start", self.discovered())
        self.path.chmod(0o644)
        self.call("resume", blocked=True)
        self.path.chmod(0o600)
        other = self.path.with_name("other")
        os.link(self.path, other)
        self.call("resume", blocked=True)
        self.path.unlink()
        self.path.symlink_to(other)
        self.call("resume", blocked=True)

    def test_home_policy_rechecked_on_resume(self):
        self.call("start", self.discovered())
        raw = self.path.read_bytes()
        for node, mode in ((self.home, 0o770), (self.home / ".yadl", 0o755),
                           (self.home / ".yadl/standard", 0o755)):
            node.chmod(mode)
            self.call("resume", blocked=True)
            self.call("stop", dict(reason="unsafe store"), blocked=True)
            node.chmod(0o700)
        store = self.home / ".yadl"
        original = store.rename(self.home / "original")
        store.symlink_to(original, target_is_directory=True)
        self.call("resume", blocked=True)
        store.unlink()
        original.rename(store)
        self.assertEqual(self.call("resume")["phase"], "baseline")
        self.assertEqual(self.path.read_bytes(), raw)

    def test_unborn_and_invalid_input(self):
        repo = self.repo.parent / "unborn"
        self.git("init", "-q", str(repo))
        self.call("start", b'{"base":null,"base":false}', repo=repo, blocked=True)
        self.tool[-1] = "initial"
        self.call("start", self.discovered(dict(self.start, base=None), repo=repo), repo=repo)
        self.assertIsNone(self.call("resume", repo=repo)["base"])
        (repo / "new.py").touch()
        self.call("gate", self.gate, repo=repo, blocked=True)

    def test_interruption_after_gate_reservation(self):
        # An unavailable executable leaves the durable pre-execution checkpoint.
        executable = self.repo.parent / "check"
        self.gate[:] = [[str(executable)]]
        self.call("start", self.discovered())
        error = self.call("gate", self.gate, blocked=True)
        reserved = error.split("Gate reservation ")[1].splitlines()[0]
        self.call("resume", blocked=True)  # Old digest cannot hide the reservation.
        self.assertEqual(self.call("resume", pin=reserved, failed=True)["phase"], "running")
        self.call("gate", self.gate, blocked=True)
        self.call("retry", dict(resolution="No worker launched, restored trusted executable"))
        executable.write_text("#!/bin/sh\necho 'checked'\n")
        executable.chmod(0o700)
        self.call("gate", self.gate)
        self.call("inspect", dict(self.inspect, evidence="check completed"))
        self.assertEqual(self.call("resume")["phase"], "build")

    def test_authorized_baseline_bug_requires_explicit_evidence(self):
        self.source.write_text("count = 0\n")
        self.call("start", self.discovered())
        self.call("gate", self.gate, failed=True)
        self.call("inspect", self.inspect, blocked=True)
        self.call("inspect", dict(reproduced_bug="test_value fails at zero, confirmed requested defect"))
        self.source.write_text("count = 2\n")
        self.candidate()
        self.call("review", self.review())
        self.assertEqual(self.call("check")["repairs_used"], 0)

    def test_preserves_interleaved_writer_and_owner_controls(self):
        import fcntl
        root = self.home / "custom"
        self.call("start", self.discovered(), root=root)
        self.assertTrue(self.path.is_relative_to(root))
        self.call("resume", blocked=True)
        fd = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            self.call("gate", self.gate, root=root, blocked=True)
        finally:
            os.close(fd)
        self.assertEqual(self.call("resume", root=root)["phase"], "baseline")

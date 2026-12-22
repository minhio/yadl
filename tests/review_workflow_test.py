"""Exercise portable decision and lesson checks without a model or remote."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/ship/scripts"
sys.path.insert(0, str(SCRIPTS))
try:
    from check_decision import decide
    from check_lesson import assess
    from check_review import AREAS, PASSES, SPECIALISTS
finally:
    sys.path.pop(0)


class DecisionTest(unittest.TestCase):
    def setUp(self):
        self.state = dict(automatic=True, cycle="initial", revision=1, bolt=None,
                          base="base", verifier="v0", history=[], decisions={}, feedback={})
        self.summary = dict(mode="thorough", focus="full", readers=["a", "b", "c"],
                            target=dict(base="base", snapshot="current"), findings={})

    def decision(self):
        return decide(json.loads(json.dumps(self.state)), self.summary)

    def finding(self, severity, action, key="item", **kwargs):
        self.summary["findings"][key] = [{"severity": severity}]
        self.state["decisions"][key] = dict(action=action, reason="investigated case", **kwargs)

    def prior(self, n, accepted=None):
        accepted = accepted or {f"previous{n}": "P2"}
        decisions = {key: dict(action="accepted", reason="observed failure", in_scope=True)
                     for key in accepted}
        if n > 1:
            decisions[f"previous{n-1}"] = dict(action="resolved", reader=f"a{n}",
                                               reason="test.py:1 previous issue fixed")
        self.state["history"].append(dict(kind="review", outcome="repair", escalations=[],
                                          snapshot=f"old{n}", verifier=f"v{n}",
                                          readers=[f"{k}{n}" for k in "abc"], decisions=decisions,
                                          feedback={}, findings=accepted.copy(), accepted=accepted))
        self.state["decisions"][f"previous{n}"] = dict(
            action="resolved", reason="trace:1 fixed case", reader="a")

    def test_priority_and_conflicts(self):
        self.assertEqual(self.decision()["action"], "deliver")
        self.finding("P0", "deferred", safe=True)
        with self.assertRaisesRegex(ValueError, "Unsafe"):
            self.decision()
        self.finding("P1", "escalated")
        self.assertEqual(self.decision()["action"], "pause")
        self.finding("P1", "rejected")
        with self.assertRaisesRegex(ValueError, "counterevidence"):
            self.decision()
        self.finding("P1", "rejected", counterevidence="caller:1 guards empty input")
        self.finding("P2", "deferred", key="two", safe=True)
        self.finding("P3", "deferred", key="three", safe=True)
        self.assertEqual(self.decision()["action"], "deliver")
        self.summary["findings"]["two"].append(dict(severity="P1"))
        with self.assertRaisesRegex(ValueError, "Unsafe"):
            self.decision()
        self.finding("P2", "accepted", key="two", in_scope=False)
        self.assertEqual(self.decision()["action"], "pause")
        self.finding("P2", "accepted", key="two", in_scope=True)
        self.assertEqual(self.decision()["action"], "repair")
        self.state["feedback"] = {"human": dict(source="owner", severity="P1", evidence="repro")}
        with self.assertRaisesRegex(ValueError, "every finding"):
            self.decision()

    def test_resume_limits_and_explicit_extensions(self):
        self.finding("P1", "accepted", in_scope=True)
        for n in range(1, 3):
            self.state["history"].append(dict(kind="verifier-fail", id=f"fail{n}"))
            self.prior(n)
            if n == 2:
                del self.state["decisions"]["previous1"]
        result = self.decision()
        self.assertEqual((result["review_round"], result["verifier_failures"]), (3, 2))
        self.assertEqual(result["action"], "pause")
        self.state["automatic"] = False
        with self.assertRaisesRegex(ValueError, "Read-only"):
            self.decision()
        self.state["automatic"] = True
        self.state["history"].append(dict(kind="extension", source="owner explicitly adds two", count=2))
        self.assertEqual(self.decision()["review_limit"], 5)
        for n in (3, 4):
            self.assertEqual(self.decision()["action"], "repair")
            self.prior(n)
            del self.state["decisions"][f"previous{n-1}"]
        self.assertEqual(self.decision()["action"], "pause")
        self.summary["findings"].clear()
        del self.state["decisions"]["item"]
        self.assertEqual(self.decision()["action"], "deliver")
        self.state["history"].append(dict(kind="verifier-fail", id="fail3"))
        self.assertEqual(self.decision()["action"], "pause")

    def test_current_feedback_is_explicit_before_resolution(self):
        self.prior(1)
        del self.state["feedback"]
        with self.assertRaisesRegex(ValueError, "feedback"):
            self.decision()
        self.state["feedback"] = {}
        self.assertEqual(self.decision()["action"], "deliver")
        self.state["feedback"]["previous1"] = dict(
            severity="P1", source="new human report", evidence="input still lost")
        with self.assertRaisesRegex(ValueError, "confirmation"):
            self.decision()

    def test_same_round_amendment_keeps_retry_reserved(self):
        self.prior(1)
        retry = dict(finding="previous1", round=2, source="grant A")
        self.state["history"].append(dict(kind="retry-grant", **retry))
        self.finding("P1", "accepted", key="previous1", retry=retry, in_scope=True)
        self.finding("P2", "escalated", key="other")
        self.assertEqual(self.decision()["escalations"], ["other"])
        self.finding("P2", "rejected", key="other", counterevidence="caller:1 input retained")
        self.assertEqual(self.decision()["action"], "repair")
        self.finding("P1", "rejected", key="previous1", counterevidence="caller:2 input retained")
        self.state["history"].append(dict(kind="extension", count=1, source="grant A"))
        with self.assertRaisesRegex(ValueError, "authorization"):
            self.decision()
        self.state["history"][-1]["source"] = "grant B"
        self.assertEqual(self.decision()["action"], "deliver")

    def test_later_extension_cannot_fund_a_completed_verifier(self):
        history = self.state["history"]
        history.extend(dict(kind="verifier-fail", id=f"failed{n}") for n in range(3))
        self.assertEqual(self.decision()["action"], "pause")
        history.append(dict(kind="verifier-extension", count=1, source="extra"))
        self.assertEqual(self.decision()["action"], "pause")
        history.append(dict(kind="verifier-start", id="new", source="extra"))
        self.assertEqual(self.decision()["action"], "pause")
        self.state["verifier"] = "new"
        self.assertEqual(self.decision()["action"], "deliver")
        history[-1], history[-2] = history[-2], history[-1]
        with self.assertRaisesRegex(ValueError, "reservation"):
            self.decision()

    def test_verifier_extension_counts_attempts_separately(self):
        history = self.state["history"]
        history.extend(dict(kind="verifier-fail", id=f"failed{n}") for n in range(3))
        history.append(dict(kind="extension", count=2, source="two specialist teams"))
        self.assertEqual(self.decision()["action"], "pause")
        extension = dict(kind="verifier-extension", count=2, source="two verifier attempts")
        history.append(extension)
        self.assertEqual(self.decision()["action"], "pause")
        history.append(dict(kind="verifier-start", source=extension["source"], id="v0"))
        result = self.decision()
        self.assertEqual((result["action"], result["verifier_failures"], result["review_limit"]),
                         ("deliver", 3, 5))
        self.assertEqual(result["verifier_attempts_left"], 1)
        history.append(extension.copy())
        with self.assertRaisesRegex(ValueError, "Repeated"):
            self.decision()
        history.pop()
        history.append(dict(kind="verifier-fail", id="v0"))
        self.state["verifier"] = "next"
        history.append(dict(kind="verifier-start", source=extension["source"], id="next"))
        self.assertEqual(self.decision()["action"], "deliver")
        self.assertEqual(self.decision()["verifier_attempts_left"], 0)
        self.finding("P1", "accepted", in_scope=True)
        self.assertEqual(self.decision()["action"], "pause")
        history.append(dict(kind="verifier-fail", id="next"))
        self.state["verifier"] = "another"
        self.assertEqual(self.decision()["action"], "pause")

    def test_successful_team_spends_one_extended_verifier_attempt(self):
        self.state["history"] = [dict(kind="verifier-fail", id=f"failed{n}") for n in range(3)]
        self.state["history"].append(dict(kind="verifier-extension", count=2, source="owner"))
        self.state["history"].append(dict(kind="verifier-start", id="v1", source="owner"))
        self.prior(1)
        self.state["history"].append(dict(kind="verifier-start", id="v0", source="owner"))
        self.assertEqual(self.decision()["verifier_attempts_left"], 0)
        self.finding("P1", "accepted", in_scope=True)
        self.assertEqual(self.decision()["action"], "pause")

    def test_verifier_extension_cannot_retroactively_fund_repair(self):
        history = self.state["history"]
        history.extend(dict(kind="verifier-fail", id=f"failed{n}") for n in range(3))
        history.append(dict(kind="verifier-extension", count=1, source="last attempt"))
        history.append(dict(kind="verifier-start", id="v1", source="last attempt"))
        self.prior(1)
        history.append(dict(kind="verifier-extension", count=1, source="another attempt"))
        with self.assertRaisesRegex(ValueError, "verifier budget"):
            self.decision()
        history[-2], history[-1] = history[-1], history[-2]
        history.append(dict(kind="verifier-start", id="v0", source="another attempt"))
        self.assertEqual(self.decision()["action"], "deliver")

    def test_abandoned_verifier_attempt_cannot_be_reused(self):
        history = self.state["history"]
        history.extend(dict(kind="verifier-fail", id=f"failed{n}") for n in range(3))
        history.append(dict(kind="verifier-extension", count=2, source="owner"))
        history.append(dict(kind="verifier-start", id="old", source="owner"))
        history.append(dict(kind="verifier-unused", id="old", reason="stale checkout"))
        history.append(dict(kind="verifier-start", id="v0", source="owner"))
        result = self.decision()
        self.assertEqual((result["verifier_attempts_left"], result["verifier_failures"]), (0, 3))
        self.state["verifier"] = "old"
        with self.assertRaisesRegex(ValueError, "Reused"):
            self.decision()

    def test_repair_confirmation_and_fresh_context(self):
        self.prior(1)
        self.assertEqual(self.decision()["action"], "deliver")
        self.state["decisions"]["previous1"]["reader"] = "a1"
        with self.assertRaisesRegex(ValueError, "confirmation"):
            self.decision()
        self.finding("P2", "accepted", key="previous1", in_scope=True)
        self.assertEqual(self.decision()["action"], "pause")
        self.state["verifier"] = "a1"
        with self.assertRaisesRegex(ValueError, "Reused"):
            self.decision()
        self.state["verifier"] = "fresh"
        self.summary["target"]["snapshot"] = "old1"
        with self.assertRaisesRegex(ValueError, "corrected"):
            self.decision()
        self.summary["focus"] = "fix only"
        with self.assertRaisesRegex(ValueError, "comprehensive"):
            self.decision()

    def test_distinct_extension_sources_required(self):
        authorization = dict(kind="extension", source="owner message 1", count=2)
        self.state["history"] = [authorization, dict(authorization)]
        with self.assertRaisesRegex(ValueError, "extension"):
            self.decision()
        self.state["history"][1]["source"] = "owner message 2"
        self.assertEqual(self.decision()["review_limit"], 7)

    def test_paused_team_cannot_be_replayed_as_clear(self):
        self.finding("P1", "escalated")
        paused = self.decision()
        self.assertEqual(paused["action"], "pause")
        self.state.update(history=[paused["event"]], decisions={}, verifier="fresh")
        self.summary.update(readers=["d", "e", "f"], findings={})
        with self.assertRaisesRegex(ValueError, "paused"):
            self.decision()
        self.assertEqual(paused["event"]["escalations"], ["item"])

    def test_same_snapshot_after_failed_delivery_counts_both_teams(self):
        cleared = self.decision()["event"]
        self.state["history"].append(cleared)
        self.state["verifier"] = "new-verifier"
        self.summary["readers"] = ["new-a", "new-b", "new-c"]
        self.assertEqual(self.decision()["review_round"], 2)
        self.assertEqual(self.decision()["action"], "deliver")

    def test_compare_consecutive_repair_snapshots(self):
        self.prior(1)
        self.prior(2)
        del self.state["decisions"]["previous1"]
        self.summary["target"]["snapshot"] = "old1"
        self.assertEqual(self.decision()["action"], "deliver")
        self.summary["target"]["snapshot"] = "current"
        self.state["history"][1]["snapshot"] = "old1"
        with self.assertRaisesRegex(ValueError, "corrected"):
            self.decision()

    def test_replay_requires_disposition_for_each_earlier_repair(self):
        self.prior(1, {"previous1": "P1"})
        self.prior(2)
        del self.state["decisions"]["previous1"]
        self.assertEqual(self.decision()["action"], "deliver")
        decisions = self.state["history"][1]["decisions"]
        decisions["previous1"]["reader"] = "a1"
        with self.assertRaisesRegex(ValueError, "confirmation"):
            self.decision()
        del decisions["previous1"]
        with self.assertRaisesRegex(ValueError, "every finding"):
            self.decision()

    def test_superseded_team_counts_and_preserves_findings(self):
        self.prior(1)
        self.prior(2)
        del self.state["decisions"]["previous1"]
        lost = dict(kind="superseded", snapshot="old3", verifier="v3", readers=["a3", "b3", "c3"],
                    phase="triage", source="saved report 3", findings={"new": "P1"},
                    feedback={}, escalations=[])
        self.state["history"].append(lost)
        with self.assertRaisesRegex(ValueError, "remaining"):
            self.decision()
        self.state["history"].append(dict(kind="extension", count=1, source="owner message 4"))
        with self.assertRaisesRegex(ValueError, "every finding"):
            self.decision()
        self.state["decisions"]["new"] = dict(action="resolved", reason="trace:1 verified fix", reader="a")
        result = self.decision()
        self.assertEqual((result["review_round"], result["action"]), (4, "deliver"))
        lost.update(phase="paused", escalations=["new"], decisions={
            "previous2": dict(action="resolved", reason="trace:1 verified fix", reader="a3"),
            "new": dict(action="escalated", reason="disputed risk")})
        with self.assertRaisesRegex(ValueError, "authorization"):
            self.decision()
        lost["authorization"] = "owner resolves new and approves continuation"
        self.assertEqual(self.decision()["action"], "deliver")
        self.state["verifier"] = "b3"
        with self.assertRaisesRegex(ValueError, "Reused"):
            self.decision()

    def test_historical_feedback_must_distinguish_missing_from_empty(self):
        event = dict(kind="superseded", phase="triage", snapshot="old", verifier="v1",
                     readers=["x", "y", "z"], source="report", findings={}, escalations=[])
        self.state["history"] = [event]
        with self.assertRaisesRegex(ValueError, "feedback"):
            self.decision()
        event["feedback"] = {}
        self.assertEqual(self.decision()["action"], "deliver")
        event["feedback"]["human"] = dict(severity="P1", source="owner", evidence="loss")
        with self.assertRaisesRegex(ValueError, "every finding"):
            self.decision()
        self.state["decisions"]["human"] = dict(action="resolved", reader="a",
                                                reason="caller.py:4 retained input")
        self.assertEqual(self.decision()["action"], "deliver")
        self.state.update(history=[], decisions={})
        self.prior(1)
        del self.state["history"][0]["feedback"]
        with self.assertRaisesRegex(ValueError, "feedback"):
            self.decision()

    def test_superseded_pause_retains_prior_retry_grants(self):
        self.state["history"] = [dict(kind="intake", cycle="old", snapshot="original",
                                      source="intake", feedback={"F": dict(
                                          severity="P1", source="human", evidence="lost state")})]
        retry = dict(finding="F", round=1, source="A")
        self.state["history"].append(dict(kind="retry-grant", **retry))
        self.finding("P1", "accepted", key="F", retry=retry, in_scope=True)
        self.finding("P1", "escalated", key="G")
        paused = self.decision()
        self.assertEqual((paused["action"], paused["escalations"]), ("pause", ["G"]))
        event = paused["event"]
        event.update(kind="superseded", phase="paused", source="saved team", authorization="B")
        self.state["history"].append(event)
        self.state.update(verifier="v2", decisions={k: dict(
            action="resolved", reader="x", reason="caller.py:4 retained input") for k in "FG"})
        self.summary.update(target=dict(base="base", snapshot="changed"), readers=["x", "y", "z"],
                            findings={})
        self.assertEqual(self.decision()["action"], "deliver")
        for grant in ("A", "B"):
            self.state["history"].append(dict(kind="extension", count=1, source=grant))
            with self.assertRaisesRegex(ValueError, "authorization"):
                self.decision()
            self.state["history"].pop()
        self.state["history"].append(dict(kind="extension", count=1, source="C"))
        self.assertEqual(self.decision()["review_limit"], 4)
        self.finding("P1", "accepted", key="F", in_scope=True,
                     retry=dict(finding="F", round=2, source="A"))
        self.assertEqual(self.decision()["action"], "pause")
        self.state["decisions"]["F"]["retry"]["source"] = "D"
        self.state["history"].append(dict(kind="retry-grant", finding="F", round=2, source="D"))
        self.assertEqual(self.decision()["action"], "repair")
        event["decisions"]["F"]["retry"]["round"] = 2
        with self.assertRaisesRegex(ValueError, "escalations"):
            self.decision()
        del event["decisions"]
        with self.assertRaisesRegex(ValueError, "every finding"):
            self.decision()

    def test_budget_pause_cannot_be_relabelled_as_undecided(self):
        self.prior(1)
        self.prior(2)
        del self.state["decisions"]["previous1"]
        self.finding("P2", "accepted", key="new", in_scope=True)
        event = self.decision()["event"]
        self.assertEqual((event["outcome"], event["escalations"]), ("pause", []))
        event.update(kind="superseded", phase="triage", source="original team")
        decisions = event.pop("decisions")
        self.state["history"].extend([event, dict(kind="extension", count=1, source="extra")])
        self.state.update(verifier="v4", decisions={k: dict(
            action="resolved", reader="a4", reason="test.py:4 check passed") for k in decisions})
        self.summary.update(target=dict(base="base", snapshot="newer"),
                            readers=["a4", "b4", "c4"], findings={})
        for field in ("outcome", "accepted"):
            held = event.pop(field)
            with self.assertRaisesRegex(ValueError, "paused record"):
                self.decision()
            event[field] = held
        event.update(phase="paused", decisions=decisions)
        with self.assertRaisesRegex(ValueError, "authorization"):
            self.decision()
        event["authorization"] = "continuation"
        self.assertEqual(self.decision()["action"], "deliver")
        event["outcome"] = "repair"
        with self.assertRaisesRegex(ValueError, "paused outcome"):
            self.decision()
        event.update(outcome="pause", accepted={})
        with self.assertRaisesRegex(ValueError, "paused acceptance"):
            self.decision()

    def test_first_review_after_archived_feedback(self):
        item = dict(severity="P1", source="human review", evidence="ledger.py:2 lost rollback")
        intake = dict(kind="intake", cycle="previous", snapshot="original",
                      source="owner authorized the reported correction", feedback={"F": item})
        self.state.update(history=[intake], feedback={"F": item})
        with self.assertRaisesRegex(ValueError, "every finding"):
            self.decision()
        self.state["decisions"] = {"F": dict(action="resolved", reason="ledger.py:2 retained rollback",
                                             reader="b")}
        result = self.decision()
        self.assertEqual((result["action"], result["review_round"]), ("deliver", 1))
        self.summary["findings"]["F"] = [{"severity": "P1"}]
        with self.assertRaisesRegex(ValueError, "confirmation"):
            self.decision()
        self.summary["findings"].clear()
        self.state["history"].append(intake)
        with self.assertRaisesRegex(ValueError, "intake"):
            self.decision()

    def test_retained_feedback_needs_cited_fresh_resolution(self):
        feedback = dict(severity="P1", source="owner", evidence="caller:4 ABA becomes AB")
        self.state.update(feedback={"F": feedback},
                          decisions={"F": dict(action="accepted", reason="repro", in_scope=True)})
        initial = self.decision()
        self.assertEqual(initial["action"], "repair")
        self.state["history"].append(initial["event"])
        self.summary["target"]["snapshot"] = "corrected"
        self.summary["readers"] = ["new", "other", "another"]
        self.state.update(verifier="fresh",
                          decisions={"F": dict(action="resolved", reason="looks fixed", reader="new")})
        with self.assertRaisesRegex(ValueError, "citation"):
            self.decision()
        self.state["decisions"]["F"]["reason"] = "caller:4 ABA preserved"
        self.assertEqual(self.decision()["action"], "deliver")
        self.assertEqual(initial["event"]["feedback"]["F"], feedback)
        self.state["feedback"]["F"] = dict(feedback, evidence="caller:4 failure still reproduced")
        with self.assertRaisesRegex(ValueError, "confirmation"):
            self.decision()

    def test_recovery_grants_cannot_fund_retries_or_extensions(self):
        intake = dict(kind="intake", cycle="previous", snapshot="before", source="grant",
                      feedback={"F": dict(severity="P2", source="reader", evidence="repro")})
        paused = dict(kind="superseded", phase="paused", snapshot="old", verifier="v1",
                      readers=["x", "y", "z"], source="report", authorization="grant",
                      findings={"F": "P2"}, feedback={}, escalations=["F"],
                      decisions={"F": dict(action="escalated", reason="disputed risk")})
        for number, event in enumerate((intake, paused), 1):
            with self.subTest(kind=event["kind"]):
                self.state["history"] = [event]
                retry = dict(finding="F", round=number, source="grant")
                self.finding("P2", "accepted", key="F", in_scope=True, retry=retry)
                self.assertEqual(self.decision()["action"], "pause")
                retry["source"] = "fresh"
                self.state["history"].append(dict(kind="retry-grant", **retry))
                self.assertEqual(self.decision()["action"], "repair")
                extension = dict(kind="extension", count=1, source="grant")
                self.state["history"].append(extension)
                with self.assertRaisesRegex(ValueError, "authorization"):
                    self.decision()
                extension["source"] = "separate"
                self.assertEqual(self.decision()["review_limit"], 4)
                self.state["history"].extend(dict(kind="verifier-fail", id=f"fail{i}")
                                             for i in range(3))
                self.state["history"].append(dict(kind="verifier-extension", count=2, source="grant"))
                with self.assertRaisesRegex(ValueError, "authorization"):
                    self.decision()
        self.state["history"] = [intake, paused]
        with self.assertRaisesRegex(ValueError, "authorization"):
            self.decision()

    def test_retry_after_intervening_resolution_and_replay(self):
        self.prior(1)
        self.prior(2)
        self.state["history"].append(dict(kind="extension", count=1, source="more rounds"))
        self.finding("P1", "accepted", key="previous1", in_scope=True)
        self.assertEqual(self.decision()["action"], "pause")
        retry = dict(finding="previous1", round=3, source="owner retry")
        self.state["history"].append(dict(kind="retry-grant", **retry))
        self.state["decisions"]["previous1"]["retry"] = retry
        result = self.decision()
        self.assertEqual(result["action"], "repair")
        self.state["history"].append(result["event"])
        self.state.update(verifier="v4", decisions={"previous1": dict(
            action="resolved", reader="a4", reason="case.py:4 control passed")})
        self.summary.update(readers=["a4", "b4", "c4"], findings={},
                            target=dict(base="base", snapshot="corrected"))
        self.assertEqual(self.decision()["action"], "deliver")
        del result["event"]["decisions"]["previous1"]["retry"]
        with self.assertRaisesRegex(ValueError, "historical"):
            self.decision()

    def test_rejection_requires_cited_observation_even_on_replay(self):
        self.finding("P1", "rejected", counterevidence="nope")
        with self.assertRaisesRegex(ValueError, "citation"):
            self.decision()
        self.state["decisions"]["item"]["counterevidence"] = "caller.py:4 guards empty input"
        self.assertEqual(self.decision()["action"], "deliver")
        self.finding("P2", "accepted", key="other", in_scope=True)
        event = self.decision()["event"]
        self.state["history"].append(event)
        self.state.update(verifier="v2", decisions={"other": dict(
            action="resolved", reader="a2", reason="case.py:2 control passed")})
        self.summary.update(readers=["a2", "b2", "c2"], findings={},
                            target=dict(base="base", snapshot="corrected"))
        self.assertEqual(self.decision()["action"], "deliver")
        event["decisions"]["item"]["counterevidence"] = "caller.py:4 nope"
        with self.assertRaisesRegex(ValueError, "citation"):
            self.decision()

    def test_authorized_retry_is_specific_and_bounded(self):
        self.prior(1)
        self.finding("P1", "accepted", key="previous1", in_scope=True)
        self.assertEqual(self.decision()["action"], "pause")
        retry = dict(source="owner approved F", round=2, finding="other")
        self.state["decisions"]["previous1"]["retry"] = retry
        self.assertEqual(self.decision()["action"], "pause")
        retry["finding"] = "previous1"
        self.state["history"].append(dict(kind="retry-grant", **retry))
        self.assertEqual(self.decision()["action"], "repair")
        self.state["history"].append(self.decision()["event"])
        self.state["verifier"] = "next"
        self.summary.update(readers=["l", "m", "n"], target=dict(base="base", snapshot="next"))
        self.assertEqual(self.decision()["action"], "pause")
        retry["round"] = 3
        self.assertEqual(self.decision()["action"], "pause")
        self.state["history"].append(dict(kind="extension", source="one more", count=1))
        self.assertEqual(self.decision()["action"], "pause")
        retry["source"] = "new owner decision for round three"
        self.state["history"].append(dict(kind="retry-grant", **retry))
        self.assertEqual(self.decision()["action"], "repair")

    def test_public_cli_rechecks_receipt_evidence_and_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-qb", "main"], cwd=repo, check=True)
            scripts = root / "isolated/scripts"
            shutil.copytree(SCRIPTS, scripts, ignore=shutil.ignore_patterns("__pycache__"))

            def run(name, *args, success=True):
                result = subprocess.run([sys.executable, scripts / name, *args], cwd=repo,
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode == 0, success, result.stderr)
                return json.loads(result.stdout) if success else result.stderr

            spec = repo / "spec.md"
            spec.write_text("Check local behavior")
            plan = json.loads((ROOT / "skills/spec/references/plan.template.json").read_text())
            del plan["criteria"]["AC-01"]
            plan["criteria"]["AC-02"]["bolt"] = 1
            plan.update(status="Approved", approvals=[dict(revision=1, scope="all", source="fixture")])
            (repo / "plan.json").write_text(json.dumps(plan))
            target = run("review_snapshot.py")
            evidence = run("verify_plan.py", spec, "--revision", "1")
            evidence["gate_exits"] = [0]
            for row in evidence["checks"].values():
                row.update(result="PASS", detail="local observation")
            evidence["checks"]["AC-02"]["artifact"] = "capture"
            receipt = dict(schema="yadl.receipt.v1", snapshot=target["snapshot"], bolt=None, revision=1,
                           spec_sha256=evidence["spec_sha256"], verdict="PASS", axis_a="PASS",
                           axis_b="PASS", review="caller files inspected",
                           criteria={"AC-02": dict(implementation="spec.md:1 behavior",
                                                   evidence="capture", result="PASS")})
            self.state["base"] = None
            scope = dict(spec_sha256=evidence["spec_sha256"], revision=1, bolt=None)
            readers = [dict(role=k, id=k, host="fixture", access="read and search", scope=scope,
                            discovery="trace", lessons="first visit", reconciliation="no prior",
                            target=target, files=target["files"], status="complete", findings=[],
                            passes=dict.fromkeys(PASSES, "spec.md:1 observed scope"),
                            coverage=dict.fromkeys(AREAS, "spec.md:1 checked contract"))
                       for k in SPECIALISTS]
            records = dict(state=self.state, review=dict(mode="thorough", focus="full", readers=readers),
                           receipt=receipt, evidence=evidence, target=target)
            for name, data in records.items():
                (root / f"{name}.json").write_text(json.dumps(data))
            self.assertEqual(run("check_decision.py", spec, root)["action"], "deliver")
            subprocess.run(["git", "init", "-q", "nested"], cwd=repo, check=True)
            nested = repo / "nested"
            (nested / "item").write_text("one")
            self.assertIn("external inventory", run("verify_plan.py", spec, "--revision", "1", success=False))
            (nested / "item").write_text("two")
            self.assertIn("external inventory", run("check_decision.py", spec, root, success=False))
            nested.rename(root / "outside")
            self.assertEqual(run("check_decision.py", spec, root)["action"], "deliver")
            for key, value in (("bolt", 1), ("spec_sha256", "f" * 64), ("revision", True)):
                readers[0]["scope"] = dict(scope, **{key: value})
                (root / "review.json").write_text(json.dumps(records["review"]))
                self.assertIn("scope", run("check_decision.py", spec, root, success=False))
            readers[0]["scope"] = scope
            (root / "review.json").write_text(json.dumps(records["review"]))
            for name in ("evidence", "receipt"):
                path = root / f"{name}.json"
                path.unlink()
                self.assertIn("BLOCKED", run("check_decision.py", spec, root, success=False))
                path.write_text(json.dumps(dict(records[name], snapshot="stale")))
                self.assertIn("BLOCKED", run("check_decision.py", spec, root, success=False))
                path.write_text(json.dumps(records[name]))
            (repo / "lesson.md").write_text("new content")
            self.assertIn("BLOCKED", run("check_decision.py", spec, root, success=False))

            # A new review inventory cannot make old commit evidence current.
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()

            git("config", "core.autocrlf", "false")
            for path in repo.iterdir():
                if path.is_file():
                    path.chmod(0o644)
            git("add", ".")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
            head = git("rev-parse", "HEAD")
            self.state["base"] = evidence["snapshot"] = receipt["snapshot"] = head

            def refresh():
                target = records["target"] = run("review_snapshot.py")
                for reader in readers:
                    reader.update(target=target, files=target["files"])
                for name, data in records.items():
                    (root / f"{name}.json").write_text(json.dumps(data))

            refresh()
            self.assertEqual(run("check_decision.py", spec, root)["action"], "deliver")
            if os.name != "nt":
                git("config", "core.filemode", "false")
                spec.chmod(0o600)
                refresh()
                self.assertIn("clean checkout", run("check_decision.py", spec, root, success=False))
                spec.chmod(0o755)
                refresh()
                self.assertIn("spec.md", records["target"]["files"])
                self.assertIn("clean checkout", run("check_decision.py", spec, root, success=False))
                git("config", "core.filemode", "true")
                git("add", "spec.md")
                git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                    "-c", "commit.gpgsign=false", "commit", "-qm", "executable")
                self.state["base"] = evidence["snapshot"] = receipt["snapshot"] = git("rev-parse", "HEAD")
                refresh()
                self.assertEqual(run("check_decision.py", spec, root)["action"], "deliver")
                spec.chmod(0o744)
                refresh()
                self.assertIn("spec.md", records["target"]["files"])
                self.assertIn("clean checkout", run("check_decision.py", spec, root, success=False))


class LessonTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        self.root.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.case = dict(confirmed=True, reusable=True, authorized=True, safe=True, scope_change=False,
                         validated=True, existing="absent", conflict=False, before="missing",
                         assumption="pair coverage sufficient", prior="unreported",
                         prior_source="prior:1", prior_observation="ABA became AB",
                         current_observation="ABA preserved after repair",
                         lesson=dict(id="ADJ-1", applies="transition logs", pattern="global membership",
                                     check="return to previous value", counterexample="ABA",
                                     expected="ABA retained", origin="001", regression="test_return"))

    def test_lesson_requires_resolved_scope(self):
        self.assertEqual(assess(self.case, self.root)["action"], "add")
        del self.case["scope_change"]
        self.assertNotIn(assess(self.case, self.root)["action"], ("add", "refine"))
        for value in (None, 0, 1, "true", "false", True):
            with self.subTest(value=value):
                case = dict(self.case, scope_change=value)
                self.assertNotIn(assess(case, self.root)["action"], ("add", "refine"))

    def test_nested_lesson_destination_is_proposal_only(self):
        nested = self.root / "other"
        nested.mkdir()
        case = dict(self.case, path="other/lessons.md")
        self.assertEqual(assess(case, self.root)["action"], "add")
        subprocess.run(["git", "init", "-q"], cwd=nested, check=True)
        self.assertEqual(assess(case, self.root)["action"], "propose")
        self.assertFalse((nested / "lessons.md").exists())

    def test_classification_and_proposal_policy(self):
        for previous, expected in (("unreported", "missed"), ("passed", "repair-induced"),
                                   ("reported", "unresolved"), ("unreachable", "newly exposed")):
            self.assertEqual(assess(dict(self.case, prior=previous), self.root)["classification"], expected)
        self.assertEqual(assess(dict(self.case, scope_change=True), self.root)["classification"], "scope discovery")
        self.assertEqual(assess(dict(self.case, prior_source=""), self.root),
                         dict(classification="unknown", action="propose"))
        for flag in ("confirmed", "reusable", "safe"):
            self.assertEqual(assess({**self.case, flag: False}, self.root)["action"], "skip")
        self.assertEqual(assess(dict(self.case, authorized=False), self.root)["action"], "propose")
        self.assertEqual(assess(dict(self.case, validated=False), self.root)["action"], "propose")
        self.case["lesson"]["suppression"] = True
        self.assertEqual(assess(self.case, self.root)["action"], "skip")

    def test_recurrence_requires_observed_skip(self):
        case = dict(self.case, existing="covered", check_skipped=True,
                    skip_evidence="review.md:7 explicitly omitted the rollback check")
        self.assertEqual(assess(case, self.root)["action"], "recurrence")
        for change in ({"prior_source": ""}, {"prior": "unknown"}, {"scope_change": None},
                       {"check_skipped": False}, {"check_skipped": "true"}, {"skip_evidence": ""}):
            with self.subTest(change=change):
                self.assertEqual(assess({**case, **change}, self.root)["action"], "skip")
        self.assertEqual(assess(dict(self.case, existing="covered"), self.root)["action"], "skip")

    def test_repeated_false_positive_retains_discriminating_evidence(self):
        case = dict(self.case, prior="false-positive", existing="covered",
                    check_skipped=True, skip_evidence="review.md:5 omitted the distinguishing control",
                    prior_observation="Repeated P1 reports assumed all state returns were lost",
                    current_observation="ledger.py:2 compares only the last state",
                    counterevidence="test_audit.py:12 ABA stays ABA but adjacent AA becomes A")
        result = assess(case, self.root)
        self.assertEqual(result["classification"], "repeated false positive")
        self.assertEqual(result["action"], "recurrence")
        self.assertEqual(result["counterevidence"], case["counterevidence"])
        del case["counterevidence"]
        with self.assertRaisesRegex(ValueError, "counterevidence"):
            assess(case, self.root)

    def test_distinct_lesson_id_prefix(self):
        path = self.root / ".agents/review/lessons.md"
        path.parent.mkdir(parents=True)
        path.write_text("## ADJ-10 — a different behavior")
        self.case["before"] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(assess(dict(self.case, existing="incomplete"), self.root)["action"], "propose")
        self.assertEqual(assess(self.case, self.root)["action"], "add")

    def test_existing_lessons_and_conflicts(self):
        self.assertEqual(assess(self.case, self.root)["action"], "add")
        path = self.root / ".agents/review/lessons.md"
        path.parent.mkdir(parents=True)
        original = b"ADJ-1 global membership. Keep custom notes."
        path.write_bytes(original)
        self.assertEqual(assess(self.case, self.root)["action"], "propose")
        self.case["before"] = hashlib.sha256(original).hexdigest()
        self.assertEqual(assess(self.case, self.root)["action"], "propose")
        self.case["existing"] = "incomplete"
        self.assertEqual(assess(self.case, self.root)["action"], "refine")
        self.assertEqual(assess(dict(self.case, conflict=True), self.root)["action"], "propose")
        self.case["existing"] = "covered"
        self.case.update(check_skipped=True, skip_evidence="review.md:7 explicitly omitted rollback")
        self.assertEqual(assess(self.case, self.root)["action"], "recurrence")
        self.assertEqual(path.read_bytes(), original)

    def test_ignored_lesson_is_proposed_only_until_visible(self):
        (self.root / ".gitignore").write_text(".agents/\n")
        self.assertEqual(assess(self.case, self.root)["action"], "propose")
        path = self.root / ".agents/review/lessons.md"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"ADJ-1")
        self.case.update(existing="incomplete", before=hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(assess(self.case, self.root)["action"], "propose")
        subprocess.run(["git", "add", "-f", ".agents/review/lessons.md"], cwd=self.root, check=True)
        self.assertEqual(assess(self.case, self.root)["action"], "refine")

    def test_host_instructions_and_profiles_stay_out_of_lesson_updates(self):
        for relative in (".github/agents/yadl-verifier.agent.md", ".claude/agents/yadl-verifier.md",
                         ".cursor/agents/yadl-verifier.md", ".opencode/agents/yadl-verifier.md",
                         ".agents/agents/yadl-verifier.md", ".agents/rules/maintainer.md",
                         ".github/copilot-instructions.md", "GEMINI.md", "AGENTS.override.md",
                         ".claude/rules/data.md", "agents/claude/verifier.md"):
            with self.subTest(path=relative):
                path = self.root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("existing instructions")
                case = dict(self.case, path=relative, before=hashlib.sha256(path.read_bytes()).hexdigest())
                self.assertEqual(assess(case, self.root)["action"], "propose")
        self.assertEqual(assess(dict(self.case, path="docs/review/lessons.md"), self.root)["action"], "add")

    def test_external_and_linked_destinations(self):
        outside = self.root.parent / "global.md"
        outside.write_text("global")
        for path in (str(outside), "../global.md", "AGENTS.md", "skills/review/SKILL.md"):
            self.assertEqual(assess(dict(self.case, path=path), self.root)["action"], "propose")
        link = self.root / ".agents"
        try:
            link.symlink_to(self.root.parent, target_is_directory=True)
        except OSError:
            self.skipTest("Directory symlinks unavailable on this host")
        self.assertEqual(assess(self.case, self.root)["action"], "propose")
        self.assertEqual(outside.read_text(), "global")
        self.assertFalse((self.root.parent / "review").exists())

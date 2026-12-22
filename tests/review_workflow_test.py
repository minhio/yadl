"""Exercise portable decision and lesson checks without a model or remote."""
from contextlib import chdir
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/ship/scripts"
sys.path.insert(0, str(SCRIPTS))
try:
    from backlog import compare as compare_backlog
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
            self.state["policy"] = dict(version="risk-v1", minimum="thorough", repeat="standard",
                                        experts=[], source="fixture kickoff")
            records = dict(state=self.state, review=dict(policy="risk-v1", risk="thorough",
                           rationale="shared contract", mode="thorough", focus="full", readers=readers),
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


class RiskDecisionTest(unittest.TestCase):
    """Exercise complete signed-off fixture inputs through the public shipping CLI."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        self.repo = self.out / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-qb", "main"], cwd=self.repo, check=True)
        self.spec = self.repo / "spec.md"
        self.spec.write_text("Review minimum: standard\nReview follow-up: standard\n")
        plan = json.loads((ROOT / "skills/spec/references/plan.template.json").read_text())
        del plan["criteria"]["AC-01"]
        plan["criteria"]["AC-02"]["bolt"] = 1
        plan.update(status="Approved", approvals=[dict(revision=1, scope="all", source="fixture")])
        (self.repo / "plan.json").write_text(json.dumps(plan))
        self.source = self.repo / "src.py"
        self.source.write_text("a")
        self.policy = dict(version="risk-v1", minimum="standard", repeat="standard",
                           experts=[], source="bounded fixture")
        self.state = dict(policy=self.policy, cycle="C", automatic=True, base=None, revision=1,
                          bolt=None, history=[], decisions={}, feedback={})
        self.refresh(1)

    def run_cli(self, script, *args, expected=0):
        run = subprocess.run([sys.executable, SCRIPTS / script, *args], cwd=self.repo,
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, expected, run.stderr or run.stdout)
        if not run.stdout:
            self.assertIn("BLOCKED", run.stderr)
            return run.stderr
        return json.loads(run.stdout)

    def refresh(self, number):
        self.number = number
        self.target = self.run_cli("review_snapshot.py")
        self.evidence = self.run_cli("verify_plan.py", self.spec, "--revision", "1")
        self.scope = dict(spec_sha256=self.evidence["spec_sha256"], revision=1, bolt=None)
        self.evidence["gate_exits"] = [0]
        for row in self.evidence["checks"].values():
            row.update(result="PASS", detail="fixture observation")
        self.evidence["checks"]["AC-02"]["artifact"] = "observed"
        self.receipt = dict(self.scope, schema="yadl.receipt.v1", snapshot=self.target["snapshot"],
                            axis_a="PASS", axis_b="PASS", verdict="PASS", review="fixture callers",
                            criteria={"AC-02": dict(implementation="src.py:1 fixture output",
                                                    evidence="observed", result="PASS")})
        self.state.update(verifier=f"v{number}", decisions={})
        self.team("standard", ["generalist"])

    def team(self, mode, roles, extra=()):
        readers = [dict(id=f"{role}{self.number}", role=role, scope=self.scope, host="fixture",
                        access="read and search", files=self.target["files"], target=self.target,
                        discovery="initial trace", lessons="no lessons", reconciliation="prior trace",
                        status="complete", findings=[], passes=dict.fromkeys(PASSES, "src.py:1 trace observed"),
                        coverage=dict.fromkeys(AREAS, "src.py:1 inspected source")) for role in roles]
        self.report = dict(policy="risk-v1", mode=mode, extra=list(extra), risk=mode,
                           rationale="fixture scope", focus="full", readers=readers)
        if extra:
            self.report["expert"] = extra[0]

    def check(self, action="deliver"):
        for name in ("state", "target", "evidence", "receipt", "review"):
            record = self.report if name == "review" else getattr(self, name)
            (self.out / f"{name}.json").write_text(json.dumps(record))
        result = self.run_cli("check_decision.py", self.spec, self.out, expected=int(action != "deliver"))
        if action == "blocked":
            self.assertIsInstance(result, str)
        else:
            self.assertIsInstance(result, dict, result)
            self.assertEqual(result["action"], action)
        return result

    def add(self, key, level, action):
        self.report["readers"][0]["findings"].append(dict(
            id=key, severity=level, confidence="confirmed", impact="lost update",
            trigger=key, location="src.py:1", exposure="all saves", challenge="no retry",
            evidence="src.py:1 returns old value", fix="save new value"))
        row = dict(action=action, reason="observed output", assessed=level, confidence="confirmed",
                   tradeoff="contained fix", in_scope=True, safe=True, material_dispute=False,
                   location="src.py:1", impact="lost update", mitigation="retry manually",
                   revisit="remove retry")
        self.state["decisions"][key] = row
        return row

    def test_levels_and_disputed_assessments(self):
        self.add("style", "P4", "deferred")
        self.assertEqual(self.check()["backlog"]["style"]["level"], "P4")
        medium = self.add("edge", "P2", "deferred")
        self.assertEqual(self.check()["review_round"], 1)
        del medium["mitigation"]
        self.check("blocked")
        medium.update(action="accepted")
        self.state["feedback"]["owner"] = dict(source="human", severity="P1", evidence="observed loss")
        self.check("blocked")
        owner = self.state["decisions"]["owner"] = dict(
            action="deferred", assessed="P3", reason="cheap workaround", confidence="confirmed",
            counterevidence="src.py:1 observed workaround", safe=True, material_dispute=False,
            location="src.py:1", impact="loss", revisit="change")
        self.check("blocked")
        owner.update(action="escalated", confidence="uncertain")
        self.assertEqual(self.check("pause")["escalations"], ["owner"])
        owner.update(action="accepted", assessed="P1", in_scope=True)
        self.check("blocked")
        owner["confidence"] = "confirmed"
        self.add("fatal", "P0", "accepted")
        result = self.check("repair")
        self.assertEqual(result["event"]["accepted"], {"owner": "P1", "fatal": "P0", "edge": "P2"})
        self.assertEqual(result["event"]["feedback"], self.state["feedback"])

    def test_depth_roles_scope_and_explicit_requests(self):
        self.check()
        for invalid in ("generalist", "Generalist", "GENERALIST", "Architecture"):
            self.team("deep", SPECIALISTS + [invalid], [invalid])
            self.check("blocked")
        self.policy.update(minimum="elevated", experts=["platform"])
        self.check("blocked")
        self.team("elevated", ["generalist", "platform"], ["platform"])
        self.check()
        self.report["readers"].pop()
        self.check("blocked")
        self.team("thorough", SPECIALISTS)
        self.check("blocked")
        self.policy.update(minimum="thorough", experts=[])
        self.check()
        self.report["readers"][0]["id"] = self.state["verifier"]
        self.check("blocked")
        self.policy.update(minimum="deep", experts=["privacy"])
        self.team("deep", SPECIALISTS + ["other"], ["other"])
        self.check("blocked")
        self.team("deep", SPECIALISTS + ["privacy"], ["privacy"])
        self.check()
        for reader in self.report["readers"]:
            del reader["passes"]["challenge"]
        self.check("blocked")
        self.spec.write_text("Review minimum: thorough\n")
        self.policy.update(minimum="standard", experts=[])
        self.refresh(2)
        self.check("blocked")

    def prepare_repair(self):
        self.add("fix", "P1", "accepted")
        self.add("note", "P3", "deferred")
        event = self.check("repair")["event"]
        self.state["history"].append(event)
        self.source.write_text("b")
        self.refresh(2)
        self.state["decisions"]["fix"] = dict(action="resolved", reason="src.py:1 confirms new value",
                                              reader="generalist2", assessed="P1", confidence="confirmed")
        repair = dict.fromkeys(("unchanged", "callers", "behavior", "tests", "regressions"),
                               "src.py:1 checked affected path")
        repair.update(ids=["fix"], bounded=True, drift=False, scope_changed=False,
                      paths={"src.py": "src.py:1 changed value"}, anchor=event["snapshot"])
        self.report.update(focus="repair", repair=repair)
        return repair

    def test_replay_requires_unchanged_policy_and_prior_coverage(self):
        repair = self.prepare_repair()
        self.add("second", "P3", "deferred")
        result = self.check()
        self.assertEqual(result["review_round"], 2)
        self.assertEqual(set(result["backlog"]), {"note", "second"})
        for key, bad in (("paths", {}), ("ids", []), ("scope_changed", True), ("bounded", False),
                         ("drift", True), ("anchor", "other"), ("callers", "")):
            old = repair[key]
            repair[key] = bad
            self.check("blocked")
            repair[key] = old
        self.state["decisions"]["fix"]["reader"] = "generalist1"
        self.check("blocked")
        self.state["decisions"]["fix"]["reader"] = "generalist2"
        self.state["decisions"]["fix"]["action"] = "rejected"
        self.state["decisions"]["fix"]["counterevidence"] = "src.py:1 confirms new value"
        self.check("blocked")
        self.state["decisions"]["fix"]["action"] = "resolved"
        self.policy["source"] = "replacement policy"
        self.check("blocked")
        self.policy["source"] = "bounded fixture"
        event = self.state["history"].pop()
        self.check("blocked")
        del event["inspection"]
        self.state["history"].append(event)
        self.check("blocked")
        del self.state["policy"]
        self.check("blocked")

    def test_cumulative_repair_scope_and_limits(self):
        repair = self.prepare_repair()
        self.add("next", "P2", "accepted")
        self.state["history"].append(self.check("repair")["event"])
        (self.repo / "other.py").write_text("new")
        self.refresh(3)
        repair.update(ids=["fix", "next"], paths={"other.py": "other.py:1 new value"})
        self.report.update(focus="repair", repair=repair)
        self.state["decisions"]["next"] = dict(action="resolved", reader="generalist3",
                                                reason="other.py:1 confirmed fix",
                                                assessed="P2", confidence="confirmed")
        self.assertIn("cumulative", self.check("blocked"))
        repair["paths"]["src.py"] = "src.py:1 previous change"
        self.check()
        repair["scope_changed"] = True
        self.check("blocked")
        self.team("standard", ["generalist"])
        self.add("again", "P2", "accepted")
        self.assertEqual(self.check("pause")["review_round"], 3)

    def test_receipt_gate_and_initial_focus(self):
        self.report["focus"] = "repair"
        self.check("blocked")
        self.report["focus"] = "full"
        self.evidence["gate_exits"] = [1]
        self.check("blocked")
        self.evidence["gate_exits"] = [0]
        self.receipt["snapshot"] = "old"
        self.check("blocked")

    def test_full_recheck_honors_higher_repeat_floor(self):
        self.policy["repeat"] = "thorough"
        self.prepare_repair()
        self.team("standard", ["generalist"])
        self.assertIn("depth", self.check("blocked"))
        self.team("thorough", SPECIALISTS)
        self.state["decisions"]["fix"]["reader"] = "correctness2"
        self.check()

    def test_follow_up_only_specialty(self):
        self.policy.update(repeat="elevated", repeat_experts=["platform"])
        self.prepare_repair()
        self.team("elevated", ["generalist", "other"], ["other"])
        self.assertIn("expert", self.check("blocked"))
        self.team("elevated", ["generalist", "platform"], ["platform"])
        self.check()

    def test_selected_advisory_needs_specific_retry_then_confirmation(self):
        intake = dict(kind="intake", cycle="archived", snapshot="before", source="owner approval",
                      feedback={}, selections={})
        self.state["history"] = [intake]
        for key, level in (("low", "P3"), ("style", "P4")):
            intake["feedback"][key] = dict(severity=level, evidence="reproduced", source="owner")
            intake["selections"][key] = "selected " + key
            self.add(key, level, "accepted")
        self.assertEqual(set(self.check("pause")["escalations"]), {"low", "style"})
        for key in ("low", "style"):
            retry = dict(finding=key, round=1, source="retry " + key)
            self.state["history"].append(dict(kind="retry-grant", **retry))
            self.state["decisions"][key]["retry"] = retry
        self.state["decisions"]["style"]["retry"] = self.state["decisions"]["low"]["retry"]
        self.assertEqual(self.check("pause")["escalations"], ["style"])
        self.state["decisions"]["style"]["retry"] = retry
        del intake["selections"]["style"]
        self.check("blocked")
        intake["selections"]["style"] = "selected style"
        self.add("unsolicited", "P3", "accepted")
        self.check("blocked")
        del self.state["decisions"]["unsolicited"]
        self.report["readers"][0]["findings"].pop()
        event = self.check("repair")["event"]
        self.assertEqual(event["accepted"], {"low": "P3", "style": "P4"})
        self.state["history"].append(event)
        self.source.write_text("after retry")
        self.refresh(2)
        for key, level in event["accepted"].items():
            self.state["decisions"][key] = dict(action="resolved", reader="generalist2",
                reason="src.py:1 confirmed selected repair", assessed=level, confidence="confirmed")
        self.assertEqual(set(self.check()["confirmations"]), {"low", "style"})

    def test_selected_advisories_return_after_confirmation(self):
        levels = {"low": "P3", "style": "P4"}
        self.state["history"] = [dict(kind="intake", cycle="archived", snapshot="before",
            source="owner authorized follow-up", selections={k: "selected " + k for k in levels},
            feedback={k: dict(severity=v, evidence="prior inconvenience", source="owner")
                      for k, v in levels.items()})]

        def confirm_both(reader):
            for key, level in levels.items():
                self.state["decisions"][key] = dict(action="resolved", assessed=level,
                    confidence="confirmed", reader=reader, reason="src.py:1 confirmed correction")

        confirm_both("generalist1")
        self.add("other", "P2", "accepted")
        self.state["history"].append(self.check("repair")["event"])
        self.source.write_text("other repair regressed both selected items")
        self.refresh(2)
        self.state["decisions"]["other"] = dict(action="resolved", assessed="P2",
            confidence="confirmed", reader="generalist2", reason="src.py:1 other issue repaired")
        returning = [self.add(key, level, "deferred") for key, level in levels.items()]
        self.assertIn("Cannot defer a recurring selection", self.check("blocked"))
        for row in returning:
            row.update(action="escalated")
        self.assertEqual(set(self.check("pause")["escalations"]), set(levels))
        for row in returning:
            row.update(action="rejected", counterevidence="src.py:1 both outputs match the request")
        self.assertEqual(self.check()["backlog"], {})
        for row in returning:
            del row["counterevidence"]
            row.update(action="accepted")
        self.assertEqual(set(self.check("pause")["escalations"]), set(levels))
        for key in levels:
            grant = dict(finding=key, round=2, source="specific fresh grant " + key)
            self.state["history"].append(dict(kind="retry-grant", **grant))
            self.state["decisions"][key]["retry"] = grant
        self.state["decisions"]["low"]["in_scope"] = False
        self.assertEqual(self.check("pause")["escalations"], ["low"])
        self.state["decisions"]["low"]["in_scope"] = True
        result = self.check("repair")
        self.assertEqual(result["confirmations"], {})
        self.assertEqual(result["event"]["accepted"], levels)
        self.state["history"].append(result["event"])
        self.source.write_text("authorized corrections")
        self.refresh(3)
        confirm_both("generalist3")
        delivery = self.check()
        self.assertEqual(delivery["review_round"], 3)
        self.assertEqual(set(delivery["confirmations"]), set(levels))
        for proof in delivery["confirmations"].values():
            self.assertEqual(proof["decision"]["reader"], "generalist3")

    def test_deleted_anchor_path_cannot_disappear_from_replay(self):
        old = self.repo / "old"
        old.write_text("prior")
        self.refresh(1)
        self.add("fix", "P1", "accepted")
        event = self.check("repair")["event"]
        self.state["history"].append(event)
        old.unlink()
        self.source.write_text("b")
        self.refresh(2)
        self.state["decisions"]["fix"] = dict(action="resolved", reason="src.py:1 confirms new value",
                                              reader="generalist2", assessed="P1", confidence="confirmed")
        repair = dict.fromkeys(("unchanged", "callers", "behavior", "tests", "regressions"),
                               "src.py:1 checked affected path")
        repair.update(ids=["fix"], bounded=True, drift=False, scope_changed=False,
                      paths={"src.py": "src.py:1 changed value"}, anchor=event["snapshot"])
        self.report.update(focus="repair", repair=repair)
        self.assertIn("cumulative", self.check("blocked"))
        original = event["inspection"]["inventory"]["paths"].pop("old")
        self.assertIn("inventory", self.check("blocked"))
        event["inspection"]["inventory"]["paths"]["old"] = original
        repair["paths"]["old"] = "old:1 removed prior path"
        self.check()

    def prepare_linked_repair(self):
        intake = dict(kind="intake", cycle="earlier", snapshot="before", source="owner selection",
                      selections={"F2": "owner"},
                      feedback={"F2": dict(severity="P3", evidence="old issue", source="archived")})
        self.state["history"] = [intake]
        self.state["decisions"]["F2"] = dict(action="resolved", reason="src.py:1 confirmed correction",
                                             reader="generalist1", assessed="P3", confidence="confirmed")
        self.add("F3", "P2", "accepted")
        self.state["history"].append(self.check("repair")["event"])
        self.source.write_text("repaired")
        self.refresh(2)
        self.state["decisions"]["F3"] = dict(action="resolved", reason="src.py:1 confirmed later fix",
                                             reader="generalist2", assessed="P2", confidence="confirmed")

    def close_linked(self, delivery, expected=0):
        earlier = self.out / "original.json"
        earlier.write_text(json.dumps(dict(spec="repo", cycle="earlier", action="deliver",
            backlog={"F2": dict(level="P3", round=1, location="src.py:1", impact="retry",
                                reason="safe retry", revisit="change")})))
        request = self.out / "requests.json"
        row = dict(spec="repo", id="F2", source="owner", reason="selected")
        request.write_text(json.dumps([dict(row, action="select"),
                                      dict(row, action="close", confirmation=delivery)]))
        result = self.run_cli("backlog.py", earlier, "--follow", request,
                              "--spec", "repo", expected=expected)
        if not expected:
            self.assertEqual(result["F2"]["status"], "closed")

    def test_linked_confirmation_survives_an_unrelated_repair(self):
        self.prepare_linked_repair()
        delivery = self.check()
        self.assertNotIn("F2", delivery["event"]["decisions"])
        self.close_linked(delivery)

    def test_linked_confirmation_survives_disproved_recurrence(self):
        self.prepare_linked_repair()
        original = self.check()["confirmations"]["F2"]
        row = self.add("F2", "P3", "rejected")
        self.check("blocked")
        row["counterevidence"] = "src.py:1 corrected output still present"
        delivery = self.check()
        self.close_linked(delivery)
        self.assertEqual(delivery["confirmations"]["F2"], original)

        # The rejection cannot serve as a new confirmation or waive its evidence.
        final = delivery["event"]["decisions"]["F2"]
        for field, value in (("confidence", "uncertain"), ("counterevidence", "unsupported"),
                             ("action", "accepted")):
            old = final[field]
            final[field] = value
            self.close_linked(delivery, expected=1)
            final[field] = old
        delivery["event"]["readers"] = original["readers"]
        self.close_linked(delivery, expected=1)
        delivery["event"]["readers"] = ["generalist2"]
        del delivery["confirmations"]["F2"]
        self.close_linked(delivery, expected=1)

        # A later accepted recurrence must invalidate the original confirmation.
        self.add("F4", "P2", "accepted")
        self.state["history"].append(self.check("repair")["event"])
        self.source.write_text("another repair reintroduced F2")
        self.refresh(3)
        self.state["decisions"]["F4"] = dict(action="resolved", reader="generalist3",
            reason="src.py:1 confirmed correction", assessed="P2", confidence="confirmed")
        self.add("F2", "P3", "accepted")
        self.assertNotIn("F2", self.check("pause")["confirmations"])

    def test_linked_confirmation_after_superseded_recurrence(self):
        self.prepare_linked_repair()
        original = self.check()["confirmations"]["F2"]
        self.add("F2", "P3", "escalated")
        paused = self.check("pause")["event"]
        paused.update(kind="superseded", phase="paused", source="unrelated checkout drift",
                      authorization="owner requests fresh assessment after drift")
        untriaged = {k: v for k, v in paused.items()
                     if k not in ("decisions", "accepted", "authorization", "outcome")}
        untriaged.update(phase="triage", escalations=[])
        self.state["history"].append(untriaged)
        (self.repo / "drift.txt").write_text("unrelated change")
        self.refresh(3)
        self.state["decisions"]["F3"] = dict(action="resolved", reader="generalist3",
            reason="src.py:1 confirmed later fix", assessed="P2", confidence="confirmed")
        self.check("blocked")  # A fresh decision on the carried report is required.
        row = self.add("F2", "P3", "rejected")
        row["counterevidence"] = "src.py:1 correct output on both snapshots"
        delivery = self.check()
        self.close_linked(delivery)
        self.assertEqual(delivery["confirmations"]["F2"], original)

        # The superseded report still needs a disposition even if the fresh
        # team did not repeat the claim. A paused event never authorizes edits.
        self.state["history"][-1] = paused
        self.report["readers"][0]["findings"].clear()
        self.close_linked(self.check())
        row.update(action="accepted")
        del row["counterevidence"]
        retry = dict(finding="F2", round=3, source="owner retries actual regression")
        self.state["history"].extend([dict(kind="retry-grant", **retry),
                                      dict(kind="extension", count=1, source="one more fixture team")])
        row["retry"] = retry
        repair = self.check("repair")
        self.assertNotIn("F2", repair["confirmations"])
        self.state["history"].append(repair["event"])
        self.source.write_text("corrected again")
        self.refresh(4)
        self.state["decisions"]["F2"] = dict(action="resolved", reader="generalist4",
            reason="src.py:1 confirmed new fix", assessed="P3", confidence="confirmed")
        delivery = self.check()
        self.assertEqual(delivery["confirmations"]["F2"]["decision"]["reader"], "generalist4")
        self.close_linked(delivery)


class BacklogTest(unittest.TestCase):
    def test_exact_render_conflict_and_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            spec = root / "spec.md"
            spec.write_text("original")
            path = root / "review-backlog.md"
            decision = root / "decision.json"
            row = dict(level="P2", round=1, location="src:1", impact="<tag>|\nnext",
                       reason="safe retry", revisit="caller change")
            decision.write_text(json.dumps(dict(action="deliver", spec="", backlog={"F1": row})))

            def run(*args, success=True):
                proc = subprocess.run([sys.executable, SCRIPTS / "backlog.py", decision, *args],
                                      cwd=root, capture_output=True)
                self.assertEqual(proc.returncode == 0, success, proc.stderr)
                if not success:
                    self.assertIn(b"Preserve the private record", proc.stderr)
                return proc.stdout

            data = run()
            self.assertEqual(data, run())
            self.assertEqual(data.count(b"| F1 |"), 1)
            self.assertNotIn(b"<tag>", data)
            self.assertNotIn(b"|\nnext", data)
            baseline = root.parent / (root.name + ".json")
            self.addCleanup(baseline.unlink, missing_ok=True)
            baseline.write_bytes(run("--available", spec.name))
            check = ("--check", spec.name, "--baseline", baseline)
            path.write_bytes(data)
            run(*check)
            # Windows can expand a short name in cwd when resolving the destination.
            # Exercise two spellings of the same root even without 8.3 support.
            alias = root / ".." / root.name
            with chdir(root), patch.object(Path, "cwd", return_value=alias):
                compare_backlog(Path(spec.name), data, False, baseline)
            run("--available", spec.name, success=False)
            spec.write_text("unrelated")
            run(*check, success=False)
            spec.write_text("original")
            path.write_bytes(data + b"unexpected")
            run(*check, success=False)
            self.assertEqual(path.read_bytes(), data + b"unexpected")
            path.write_bytes(data)
            # Simulate failed final gate. Only exact, owned metadata may be removed.
            run(*check)
            path.unlink()
            self.assertEqual(json.loads(run("--available", spec.name)), json.loads(baseline.read_bytes()))
            self.assertFalse(path.exists())
            self.assertEqual(spec.read_text(), "original")
            if os.name != "nt":
                path.symlink_to(spec)
                run("--available", spec.name, success=False)
                run(*check, success=False)
                self.assertEqual(spec.read_text(), "original")

    def test_follow_up_does_not_grant_edits_or_change_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            data = dict(action="deliver", spec="001-demo", cycle="original",
                        backlog={key: dict(level=level, round=1, location="src:1",
                                           impact="retry", reason="safe", revisit="change")
                                 for key, level in zip("abcd", ("P2", "P3", "P4", "P3"))})
            path = folder / "decision.json"
            path.write_text(json.dumps(data))
            requests = folder / "requests.json"
            steps = []

            def replay(success=True):
                requests.write_text(json.dumps(steps))
                result = subprocess.run([sys.executable, SCRIPTS / "backlog.py", path, "--follow",
                                         requests, "--spec", "001-demo"], capture_output=True, text=True)
                self.assertEqual(result.returncode == 0, success, result.stderr)
                self.assertEqual(json.loads(path.read_text()), data)
                if success:
                    return {k: row["status"] for k, row in json.loads(result.stdout).items()}

            def step(key, action, **fields):
                steps.append(dict(id=key, action=action, spec="001-demo",
                                  source="owner request", reason="reviewed", **fields))

            step("d", "dismiss")
            step("c", "promote")
            step("P3", "select", group=True)
            self.assertEqual(replay(), dict(a="deferred", b="selected", c="reopened", d="dismissed"))
            self.assertEqual(replay(), replay())
            step("d", "reopen")
            self.assertEqual(replay()["d"], "reopened")
            step("b", "close")
            replay(False)
            delivered = dict(action="deliver", spec="001-demo", cycle="later",
                             intake=dict(cycle="original", feedback={"b": {}},
                                         selections={"b": "owner request"}), event=dict(snapshot="corrected",
                outcome="deliver", decisions={"b": dict(action="resolved", reason="src:1 fix observed",
                                                        reader="fresh")}, readers=["fresh"]))
            delivered["confirmations"] = {"b": dict(snapshot="corrected", readers=["fresh"],
                decision=delivered["event"]["decisions"]["b"])}
            steps[-1]["confirmation"] = delivered
            self.assertEqual(replay()["b"], "closed")
            delivered["event"]["readers"] = ["different"]
            replay(False)
            delivered["event"]["readers"] = ["fresh"]
            delivered["confirmations"]["b"]["readers"] = ["different"]
            replay(False)
            delivered["confirmations"]["b"]["readers"] = ["fresh"]
            steps[-1]["spec"] = "002-demo"
            replay(False)
            steps[-1]["spec"] = "001-demo"
            step("b", "reopen")
            step("b", "select")
            step("b", "close", confirmation=delivered)
            replay(False)
            steps[-2]["source"] = "fresh selection"
            replay(False)
            fresh = json.loads(json.dumps(delivered))
            fresh["intake"]["selections"]["b"] = "fresh selection"
            steps[-1]["confirmation"] = fresh
            replay(False)
            fresh["cycle"] = "new delivery"
            fresh["event"]["readers"] = fresh["confirmations"]["b"]["readers"] = ["reader2"]
            fresh["event"]["decisions"]["b"]["reader"] = "reader2"
            fresh["confirmations"]["b"]["decision"]["reader"] = "reader2"
            self.assertEqual(replay()["b"], "closed")

"""Replay a local review cycle and check whether its next action is justified."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
from backlog import register
from check_review import LEVELS, cited, details, require, text
from review_policy import Coverage, assess, check_policy, ratings
from review_snapshot import confirm, load, working_snapshot


def distinct(sessions, identities):
    for identity in identities:
        require(text(identity) and identity not in sessions, "Reused or missing independent session")
        sessions.add(identity)


def feedback_items(items):
    require(isinstance(items, dict), "Invalid feedback")
    for key, item in items.items():
        details(item, ["source", "evidence"])
        require(text(key) and item["severity"] in LEVELS, "Invalid feedback")
    return items


def merge_feedback(observations, supplied, prior_feedback):
    require(isinstance(observations, dict), "Missing historical findings")
    findings = observations.copy()
    for key, severity in findings.items():
        require(text(key) and severity in LEVELS, "Invalid finding")
    for key, item in supplied.items():
        # Retained original feedback is provenance. A changed submission or a
        # fresh reader's reproduction is a current finding, even for the same ID.
        if prior_feedback.get(key) != item:
            findings[key] = min(findings.get(key, "P4"), item["severity"])
    return findings


def consume_grant(authorizations, source):
    if source in authorizations:
        return False
    authorizations.add(source)
    return True


def dispositions(pending, findings, decisions, readers, number, retry_grants, attempted,
                 repairing=None, selected=()):
    require(isinstance(decisions, dict) and decisions.keys() == (pending.keys() | findings.keys()),
            "Account for every finding and prior repair")
    accepted = {}
    pause = []
    for key, row in decisions.items():
        details(row, ["reason"])
        action = row["action"]
        severity = min(findings.get(key, "P4"), pending.get(key, "P4"))
        if repairing is not None:
            severity = assess(row, severity, repairing.get(key), key in selected)
        else:
            require(severity != "P4", "P4 requires the new policy")
        if action == "resolved":
            require(key in pending and key not in findings and row["reader"] in readers,
                    "Resolution requires fresh independent confirmation")
            cited(row["reason"])
        elif action == "rejected":
            details(row, ["counterevidence"])
            cited(row["counterevidence"])
        elif action == "deferred":
            require(severity in ("P2", "P3", "P4") and row.get("safe") is True, "Unsafe deferral")
        elif action == "accepted":
            accepted[key] = severity
            retry = row.get("retry", {})
            authorized = (retry.get("finding") == key and type(retry.get("round")) is int
                          and retry["round"] == number and text(retry.get("source")))
            repeated = key in pending or key in attempted
            if repeated and not (authorized and retry_grants.get(retry["source"]) == (number, key)):
                pause.append(key)
                continue
            if row.get("in_scope") is not True:
                pause.append(key)
        elif action == "escalated":
            pause.append(key)
        else:
            raise ValueError("Invalid disposition")
    return accepted, pause


def decide(state, summary, inspection=None, scope=None):
    """Count completed teams once. Manual checks never replenish either budget."""
    details(state, ["cycle", "verifier"])
    require(state.get("automatic") is True, "Read-only review cannot advance a repair cycle")
    # The old in-memory format is replay-only. Live CLI requests always
    # supply the original report and inventory, even on an empty first round.
    coverage = None
    repairing = None
    selected = set()
    if inspection is None:
        require("policy" not in state and "policy" not in summary, "Missing original inspection")
        require(summary["mode"] in ("thorough", "deep") and summary["focus"] == "full",
                "Shipping requires comprehensive specialist review")
    else:
        coverage = Coverage(state, scope)
        # Carried reports can raise pending risk without changing an accepted repair.
        repairing = {}
    target = summary["target"]
    require(state["base"] == target["base"], "Wrong comparison base")
    require(isinstance(state["history"], list), "Missing history")
    rounds, failures, limit = 0, 0, 3
    verifier_grants = {}
    active_verifier = None
    retry_grants = {}
    sessions = set()
    authorizations = set()
    # Confirmation clears the pending decision, not the history of repairs.
    attempted = set()
    pending = {}
    prior_feedback = {}
    previous = None
    for index, event in enumerate(state["history"]):
        kind = event["kind"]
        if failures >= 3 and kind in ("verifier-fail", "verifier-unused", "review", "superseded"):
            identity = event["verifier"] if kind in ("review", "superseded") else event["id"]
            require(active_verifier is not None and active_verifier == identity,
                    "Missing or mismatched verifier reservation")
            active_verifier = None
        if kind == "intake":
            # Accepted post-delivery feedback precedes any automatic review.
            details(event, ["cycle", "source", "snapshot"])
            require(index == 0 and event["cycle"] != state["cycle"] and event["feedback"],
                    "Expected one linked intake at cycle start")
            prior_feedback.update(feedback_items(event["feedback"]))
            pending = {key: row["severity"] for key, row in prior_feedback.items()}
            selections = event.get("selections", {})
            require(isinstance(selections, dict) and selections.keys() <= pending.keys()
                    and all(map(text, selections.values())), "Invalid advisory selection")
            # A group can share a selection, but no selection can fund a grant.
            authorizations.update(selections.values())
            require(consume_grant(authorizations, event["source"]), "Repeated intake authorization")
            if coverage:
                repairing.update(pending)
                selected.update(selections)
            attempted.update(pending)
            previous = event["snapshot"]
        elif kind == "retry-grant":
            # Bind before triage. Amending a paused decision cannot release
            # its grant for a different retry or an extension.
            details(event, ["finding", "source"])
            key = event["finding"]
            require(type(event["round"]) is int and event["round"] == rounds + 1
                    and (key in pending or key in attempted), "Invalid retry binding")
            require(consume_grant(authorizations, event["source"]), "Repeated retry authorization")
            retry_grants[event["source"]] = (event["round"], key)
        elif kind in ("extension", "verifier-extension"):
            details(event, ["source"])
            require(consume_grant(authorizations, event["source"]), "Repeated extension authorization")
            require(type(event["count"]) is int and event["count"] > 0, "Invalid extension")
            if kind == "verifier-extension":
                require(failures >= 3, "Verifier extension requires the verifier pause")
                verifier_grants[event["source"]] = event["count"]
            else:
                limit += event["count"]
        elif kind == "verifier-start":
            details(event, ["id", "source"])
            require(active_verifier is None and event["id"] not in sessions
                    and verifier_grants.get(event["source"], 0) > 0, "Invalid verifier reservation")
            active_verifier = event["id"]
            verifier_grants[event["source"]] -= 1
        elif kind in ("verifier-fail", "verifier-unused"):
            distinct(sessions, [event["id"]])
            if kind == "verifier-fail":
                failures += 1
            else:
                details(event, ["reason"])
        elif kind in ("review", "superseded"):
            details(event, ["snapshot", "verifier"])
            if coverage:
                coverage.replay(event)
            else:
                require("inspection" not in event and isinstance(event["readers"], list)
                        and len(event["readers"]) >= 3, "Incomplete historical team")
            distinct(sessions, [event["verifier"], *event["readers"]])
            rounds += 1
            require(rounds <= limit, "Prior budget exceeded")
            if pending:
                require(previous != event["snapshot"], "New review requires corrected contents")
            previous = event["snapshot"]
            # A lost report is not evidence that nobody supplied feedback.
            supplied = feedback_items(event.get("feedback"))
            live = merge_feedback(event.get("findings"), supplied, prior_feedback)
            prior_feedback.update(supplied)
            if kind == "superseded":
                # A completed team counts even if drift prevented a live decision.
                # Carry all findings forward. This record never authorizes edits.
                details(event, ["source"])
                require(event["phase"] in ("triage", "paused"), "Invalid superseded phase")
                require(isinstance(event["escalations"], list), "Missing escalations")
                paused = event["phase"] == "paused"
                if paused:
                    # Replay against the original pending set, before adding
                    # this team's findings. Reserve grants, never apply edits.
                    checked, disputed = dispositions(pending, live, event.get("decisions"),
                                                     event["readers"], rounds, retry_grants,
                                                     attempted, repairing, selected)
                    require(event.get("outcome", "pause") == "pause", "Inconsistent paused outcome")
                    require(event.get("accepted", checked) == checked,
                            "Inconsistent paused acceptance")
                    require(sorted(disputed) == sorted(event["escalations"]),
                            "Inconsistent paused escalations")
                else:
                    decision_fields = {"decisions", "outcome", "accepted", "authorization"}
                    require(not event["escalations"] and decision_fields.isdisjoint(event),
                            "Use the paused record for prior decisions or grants")
                if paused:
                    details(event, ["authorization"])
                    require(consume_grant(authorizations, event["authorization"]),
                            "Repeated continuation authorization")
                for key, severity in live.items():
                    pending[key] = min(pending.get(key, "P4"), severity)
                continue
            accepted = event["accepted"]
            require(isinstance(accepted, dict), "Missing previous repairs")
            require(event.get("outcome") == ("repair" if accepted else "deliver")
                    and event.get("escalations") == [],
                    "Cannot advance a paused or unconfirmed review")
            require(not accepted or rounds < limit, "Repair beyond authorized budget")
            require(not accepted or failures < 3 or any(verifier_grants.values()),
                    "Repair beyond authorized verifier budget")
            checked, disputed = dispositions(pending, live, event.get("decisions"), event["readers"],
                                            rounds, retry_grants, attempted, repairing, selected)
            require(not disputed and checked == accepted, "Inconsistent historical decisions")
            attempted.update(checked)
            pending = checked
            if coverage:
                # An owner correction can be confirmed without prior acceptance.
                # Its recurrence still needs a retry grant.
                attempted.update(key for key, row in event["decisions"].items()
                                 if row["action"] == "resolved")
                repairing = checked.copy()
        else:
            raise ValueError("Unknown history event")
    require(rounds < limit, "No remaining automatic review rounds")
    if pending:
        require(previous != target["snapshot"], "New review requires corrected contents")
    if coverage:
        summary = coverage.check(inspection)
    else:
        require(len(summary["readers"]) >= 3, "Missing team")
    distinct(sessions, [state["verifier"], *summary["readers"]])
    findings = ratings(summary)
    supplied = feedback_items(state.get("feedback"))
    decisions = state["decisions"]
    live = merge_feedback(findings, supplied, prior_feedback)
    accepted, pause = dispositions(pending, live, decisions, summary["readers"], rounds + 1,
                                   retry_grants, attempted, repairing, selected)
    # The current record is not appended until the coordinator advances a round.
    current = dict(kind="review", snapshot=target["snapshot"], verifier=state["verifier"],
                   readers=summary["readers"], accepted=accepted, feedback=supplied,
                   findings=findings, decisions=decisions)
    if coverage:
        current["inspection"] = inspection
    # A passing verifier also consumes an extended attempt. It can clear this
    # snapshot on the last attempt but cannot authorize another repair alone.
    remaining = sum(verifier_grants.values()) if failures >= 3 else None
    if ((failures >= 3 and active_verifier != state["verifier"]) or pause
            or (accepted and (rounds + 1 >= limit or remaining == 0))):
        action = "pause"
    elif accepted:
        action = "repair"
    else:
        action = "deliver"
    current.update(outcome=action, escalations=pause)
    backlog = register([*state["history"], current]) if coverage else {}
    return dict(action=action, cycle=state["cycle"], event=current, backlog=backlog, review_round=rounds + 1,
                review_limit=limit, verifier_failures=failures,
                verifier_attempts_left=remaining, escalations=pause)


def inspect(spec, folder):
    state = load(folder / "state.json")
    target = load(folder / "target.json")
    evidence = load(folder / "evidence.json")
    report = load(folder / "review.json")
    check_policy(spec.read_text(encoding="utf-8"), state["policy"])
    scope = dict(spec_sha256=evidence["spec_sha256"], revision=state["revision"], bolt=state["bolt"])
    require(target["kind"] == "local", "Expected local target with working layers")
    require(type(state["revision"]) is int and state["revision"] > 0, "Invalid revision")
    args = [sys.executable, str(Path(__file__).with_name("verify_plan.py")), str(spec),
            "--revision", str(state["revision"])]
    if state["bolt"] is not None:
        require(type(state["bolt"]) is int and state["bolt"] > 0, "Invalid Bolt")
        args += ["--bolt", str(state["bolt"])]
    if evidence["snapshot"] == target["head"] and target["head"]:
        args.insert(3, target["head"])  # runner checks a clean current commit
    else:
        require(evidence["snapshot"] == target["snapshot"], "Stale verification")
    args += ["--evidence", str(folder / "evidence.json"), "--receipt", str(folder / "receipt.json")]
    subprocess.run(args, check=True, stdout=sys.stderr)
    confirm(target)
    inventory = {}
    require(working_snapshot(inventory=inventory) == target["snapshot"], "Stale inventory")
    inspection = dict(policy=state["policy"], cycle=state["cycle"], target=target,
                      inventory=inventory, report=report)
    result = decide(state, {"target": target}, inspection, scope)
    if state["history"] and state["history"][0]["kind"] == "intake":
        result["intake"] = state["history"][0]
        # A delivery can take several teams. Keep the latest independent
        # resolution of each intake item unless a later event reopens it.
        confirmations = result["confirmations"] = {}
        for event in [*state["history"], result["event"]]:
            # Supersession transfers claims to the next team without deciding
            # them. Replay requires a disposition for every carried claim.
            if event["kind"] != "review":
                continue
            for key, row in event["decisions"].items():
                if key not in result["intake"]["feedback"]:
                    continue
                if row["action"] == "resolved":
                    confirmations[key] = dict(decision=row, readers=event["readers"],
                                              snapshot=event["snapshot"])
                elif row["action"] != "rejected":
                    # Only a validated disproof leaves earlier proof intact.
                    confirmations.pop(key, None)
    return dict(result, spec=spec.parent.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        decision = inspect(args.spec, args.folder)
        print(json.dumps(decision, indent=2))
        if decision["action"] != "deliver":
            sys.exit(1)
    except (ValueError, KeyError, TypeError, AttributeError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"BLOCKED: {exc}")

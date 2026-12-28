"""Print private observations from one already validated delivery bundle."""
import argparse
from collections import Counter
import json
import sys

sys.dont_write_bytecode = True
from backlog import follow, reconcile
from check_decision import distinct, feedback_items
from check_review import LEVELS, MODES, require, text
from review_policy import check_repair_evidence
from review_snapshot import load


def team_levels(event, prior):
    """Match the counted observations to the reports, without rerunning team selection."""
    report = event["inspection"]["report"]
    require(report["mode"] in MODES and report["focus"] in ("full", "repair"), "Invalid review type")
    if report["focus"] == "repair":
        check_repair_evidence(report["repair"])
    readers = report["readers"]
    require(isinstance(readers, list) and readers, "Missing readers")
    identities, levels = set(), {}
    for reader in readers:
        distinct(identities, [reader["id"]])
        require(reader["status"] == "complete" and isinstance(reader["findings"], list),
                "Incomplete reader report")
        for item in reader["findings"]:
            key, severity = item["id"], item["severity"]
            require(text(key) and severity in LEVELS, "Invalid reader finding")
            levels.setdefault(key, set()).add(severity)
    require(sorted(identities) == event["readers"], "Inconsistent reader list")
    require({k: min(v) for k, v in levels.items()} == event["findings"], "Conflicting findings")
    supplied = feedback_items(event["feedback"])
    for key, item in supplied.items():
        if prior.get(key) != item:
            levels.setdefault(key, set()).add(item["severity"])
    prior.update(supplied)
    return levels


def check_dispositions(event, pending, levels):
    """Count each current or carried observation once, including pending repairs."""
    rows = event["decisions"]
    require(isinstance(rows, dict) and rows.keys() == pending | levels.keys(), "Incomplete dispositions")
    accepted = {}
    for key, row in rows.items():
        action, level = row["action"], row["assessed"]
        require(action in ("accepted", "deferred", "rejected", "resolved") and level in LEVELS
                and row["confidence"] in ("confirmed", "likely", "uncertain"), "Invalid disposition")
        if action != "deferred":
            require(row["confidence"] == "confirmed", "Unconfirmed disposition")
        if action == "accepted":
            accepted[key] = level
        if action == "resolved":
            require(key in pending and key not in levels and row["reader"] in event["readers"], "Missing confirmation")
    require(event["accepted"] == accepted and event["outcome"] == ("repair" if accepted else "deliver"),
            "Inconsistent repair count")
    return set(accepted)


def check_links(bundle):
    """Only the attached report is available. The linked history is not an effort source."""
    for request in bundle["requests"]:
        if request["action"] == "close":
            report = request["confirmation"]["event"]["inspection"]["report"]
            require(report["focus"] in ("full", "repair"), "Missing review focus")
            if report["focus"] == "repair":
                check_repair_evidence(report["repair"])


def observations(findings, levels, where):
    """Count a consolidated ID once per observation, retaining all reader levels."""
    new = 0
    for key, reported in levels.items():
        if key not in findings:
            findings[key] = dict(first=where, reported=[], assessed=None, status="unresolved",
                                 observations=0, repair_attempts=0, confirmations=0)
            new += 1
        item = findings[key]
        item["reported"] = sorted(set(item["reported"]).union(reported))
        item["observations"] += 1
    return new


def record_outcomes(event, findings, confirmations):
    """A disproved recurrence leaves an earlier independent confirmation intact."""
    for key, row in event["decisions"].items():
        item = findings[key]
        action = row["action"]
        if action == "rejected":
            if item["status"] != "repaired":
                item["status"] = "rejected"
            continue
        if action == "resolved":
            item["confirmations"] += 1
            item["status"] = "repaired"
            confirmations[key] = dict(decision=row, readers=event["readers"], snapshot=event["snapshot"])
        else:
            confirmations.pop(key, None)
            if action == "accepted":
                item["repair_attempts"] += 1
            item["status"] = "unresolved"  # Effective deferrals come from the reconciled register.
        if row["confidence"] == "confirmed":
            item["assessed"] = row["assessed"]


def cycle(record, findings, teams, readers, verifiers, previous):
    decision = record["decision"]
    name = decision["cycle"]
    number = failures = 0
    prior, confirmations = {}, {}
    sessions, pending = set(), set()
    require(type(decision["review_round"]) is int, "Invalid round count")
    history = record["history"]
    linked = bool(history) and history[0]["kind"] == "intake"
    require(linked == ("intake" in decision) == ("confirmations" in decision),
            "Inconsistent linked intake")
    for index, event in enumerate([*history, decision["event"]]):
        kind = event["kind"]
        if kind == "intake":
            require(index == 0 and event == decision["intake"] and event["cycle"] in previous,
                    "Missing or conflicting intake source")
            prior.update(feedback_items(event["feedback"]))
            require(prior, "Empty intake")
            pending.update(prior)
            observations(findings, {k: [v["severity"]] for k, v in prior.items()},
                         dict(cycle=name, round=None))
            for key in prior:
                findings[key]["repair_attempts"] += 1
            continue
        if kind in ("verifier-fail", "verifier-unused"):
            distinct(sessions, [event["id"]])
            verifiers[kind].add(event["id"])
            failures += kind == "verifier-fail"
            continue
        if kind in ("extension", "retry-grant", "verifier-start", "verifier-extension"):
            continue  # No observations or verdicts.
        require(kind in ("review", "superseded"), "Unknown event kind")
        levels = team_levels(event, prior)
        distinct(sessions, [event["verifier"], *event["readers"]])
        readers.update(event["readers"])
        verifiers["team"].add(event["verifier"])
        number += 1
        where = dict(cycle=name, round=number)
        report = event["inspection"]["report"]
        new = observations(findings, levels, where)
        superseded = kind == "superseded"
        teams.append(dict(where, mode=report["mode"], focus=report["focus"], superseded=superseded,
                          readers=len(event["readers"]), new=new, repeats=len(levels) - new))
        if superseded:
            pending.update(levels)
        else:
            pending = check_dispositions(event, pending, levels)
            record_outcomes(event, findings, confirmations)
    require(type(decision["verifier_failures"]) is int and decision["verifier_failures"] == failures,
            "Inconsistent verifier count")
    if linked:
        intake = decision["intake"]["feedback"]
        require(decision["confirmations"] == {k: v for k, v in confirmations.items() if k in intake},
                "Conflicting confirmations")


def summarize(bundle):
    delivery = reconcile(bundle)
    register = follow(delivery, bundle["spec"], bundle["requests"])
    check_links(bundle)
    findings, teams, readers = {}, [], set()
    verifiers = {kind: set() for kind in ("verifier-fail", "verifier-unused", "team")}
    previous = set()
    for record in bundle["records"]:
        cycle(record, findings, teams, readers, verifiers, previous)
        previous.add(record["decision"]["cycle"])

    material = Counter()
    for key, item in findings.items():
        if key in register:
            row = register[key]
            item["deferred"] = dict(cycle=row["origin"], round=row["round"])
            item["status"] = {"closed": "repaired", "selected": "unresolved",
                              "reopened": "unresolved"}.get(row["status"], row["status"])
        if item["assessed"] in ("P0", "P1", "P2") and item["status"] != "rejected":
            first = item["first"]
            material[first["cycle"], first["round"]] += 1
    for team in teams:
        team["new_material"] = material[team["cycle"], team["round"]]
    attempts = set.union(*verifiers.values())
    require(len(attempts) == sum(map(len, verifiers.values())) and attempts.isdisjoint(readers),
            "Conflicting session roles")
    totals = dict(findings=len(findings), teams=len(teams), readers=len(readers),
                  verifier_attempts=len(attempts), repeats=sum(t["repeats"] for t in teams),
                  repair_attempts=sum(v["repair_attempts"] for v in findings.values()),
                  confirmations=sum(v["confirmations"] for v in findings.values()))
    return dict(spec=bundle["spec"], coverage="supplied cycles only", cycles=bundle["order"],
                totals=totals, teams=teams, findings=findings,
                verifiers=dict(unsuccessful=len(verifiers["verifier-fail"]),
                               unused=len(verifiers["verifier-unused"]), verdicts=None),
                human_requests=None, topic_effects=None, later_reviews=None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle")
    args = parser.parse_args()
    try:
        print(json.dumps(summarize(load(args.bundle)), sort_keys=True, indent=2))
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError):
        sys.exit("Summary unavailable. Check the original validated bundle, histories and follow-ups.")

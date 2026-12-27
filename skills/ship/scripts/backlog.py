"""Reconcile validated review histories, preview and check the delivery backlog."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True
from check_lesson import local_destination
from check_review import cited, details, require, text
from review_snapshot import load, working_snapshot


def advisory(decision, number):
    details(decision, ["reason", "location", "impact", "revisit"])
    level = decision["assessed"]
    require(level in ("P2", "P3", "P4") and decision["safe"] is True
            and decision["material_dispute"] is False, "Unsafe deferral")
    reason = decision.get("mitigation")
    if level != "P2" and (reason is None or isinstance(reason, str) and not reason.strip()):
        reason = decision["reason"]
    require(text(reason), "Missing or invalid mitigation")
    return dict(level=level, round=number, location=decision["location"], impact=decision["impact"],
                reason=reason, revisit=decision["revisit"])


def disproves_original(key, decision, snapshot):
    """Validate a rejection against the open deferral without applying it."""
    require(decision["confidence"] == "confirmed", "Unconfirmed rejection")
    cited(decision["counterevidence"])
    if decision.get("disproof") == "repeat":
        return False
    require(decision.get("disproof") == "original" and decision.get("original_snapshot") == snapshot,
            f"Clarify whether rejection disproves the original {key}")
    return True


def fold(events, rows, origins, cycle):
    """Apply one cycle. A rejection speaks only to the evidence it addresses."""
    number = 0
    for event in events:
        if event["kind"] not in ("review", "superseded"):
            continue
        number += 1
        if event["kind"] == "superseded":
            # Check the pause against the deferrals then in force. Even a valid
            # rejection from a discarded team cannot close the original.
            if event["phase"] == "paused":
                for key, decision in event["decisions"].items():
                    if key in rows and decision["action"] == "rejected":
                        disproves_original(key, decision, origins[key][1])
            continue
        for key, decision in event["decisions"].items():
            action = decision["action"]
            if action == "deferred":
                rows[key] = advisory(decision, number)
                origins[key] = (cycle, event["snapshot"])
                continue
            if key not in rows:
                continue
            if action == "rejected":
                if not disproves_original(key, decision, origins[key][1]):
                    continue
            elif action == "resolved":
                require(decision["confidence"] == "confirmed" and decision["reader"] in event["readers"],
                        "Resolution requires independent confirmation")
                cited(decision["reason"])
            elif action in ("accepted", "escalated"):
                continue  # Pending work is not a resolution.
            else:
                raise ValueError(f"Unknown disposition for {key}")
            del rows[key], origins[key]
    return number


def register(events):
    rows = {}
    fold(events, rows, {}, None)
    return rows


def reconcile(bundle):
    """Replay the complete ordered list against each original delivery receipt."""
    order, records = bundle["order"], bundle["records"]
    require(text(bundle["spec"]) and isinstance(order, list) and order and all(map(text, order))
            and len(set(order)) == len(order)
            and isinstance(records, list) and order == [r["decision"]["cycle"] for r in records],
            "Missing, ambiguous or out-of-order source cycles")
    rows, origins = {}, {}
    for record in records:
        decision = record["decision"]
        event = decision["event"]
        require(decision["spec"] == bundle["spec"] and event["kind"] == "review"
                and event["outcome"] == decision["action"] == "deliver", "Wrong source delivery")
        require(isinstance(record["history"], list), "Expected source history")
        events = [*record["history"], event]
        require(register(events) == decision["backlog"], "Source backlog conflicts with decisions")
        rounds = fold(events, rows, origins, decision["cycle"])
        require(rounds == decision["review_round"], "Incomplete source history")
    return dict(spec=bundle["spec"], backlog=rows, origins={k: v[0] for k, v in origins.items()},
                cycles=order, action="deliver")


def cell(value):
    require(text(value), "Missing backlog text")
    require(not re.search(r"(?:^|[\s(])(?:/|~[/\\]|[a-zA-Z]:[/\\]|\\\\)|\.yadl[/\\]handoffs", value),
            "Remove private paths before publishing")
    # Encode Markdown punctuation, links, pipes, mentions and control characters.
    return "".join(c if c.isalnum() or c in " .:/-" else f"&#{ord(c)};"
                   for c in " ".join(value.split()))


def render(rows):
    if not rows:
        return b""
    lines = ["# Deferred review findings", "",
             "| ID | Level | Round | Location | Impact | Reason or mitigation | Revisit | Status |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for key in sorted(rows):
        row = rows[key]
        require(row["level"] in ("P2", "P3", "P4") and type(row["round"]) is int
                and row["round"] > 0, "Invalid advisory")
        fields = ["location", "impact", "reason", "revisit"]
        details(row, fields)
        require(".." not in re.split(r"[/\\]", row["location"]), "Unsafe location")
        values = [key, row["level"], str(row["round"]), *(row[k] for k in fields), "Deferred"]
        lines.append("| " + " | ".join(map(cell, values)) + " |")
    return ("\n".join(lines) + "\n").encode("utf-8")


def compare(spec, expected, available, baseline, preserve=None):
    require(spec.name == "spec.md" and local_destination(Path.cwd(), spec) and spec.is_file(),
            "Unsafe spec path")
    relative = spec.with_name("review-backlog.md")
    path = local_destination(Path.cwd(), relative)
    require(path is not None, "Unsafe backlog path")
    inventory = {}
    working_snapshot(inventory=inventory)
    if preserve is not None:
        require(path.is_file() and not path.stat().st_mode & 0o111
                and relative.as_posix() in inventory["paths"]
                and hashlib.sha256(path.read_bytes()).hexdigest() == preserve,
                "Historical backlog missing or changed")
    elif available or not expected:
        require(not path.exists(), "Occupied backlog path")
    else:
        require(path.is_file() and not path.stat().st_mode & 0o111 and path.read_bytes() == expected,
                "Backlog differs from decision")
        # Git keys are project-relative even if resolving the root expands a short name.
        require(inventory["paths"].pop(relative.as_posix(), None),
                "Backlog missing from inventory")
    if available:
        print(json.dumps(inventory))
    else:
        require(baseline and inventory == load(baseline), "Unexpected delivery changes")


def follow(decision, spec, requests):
    """Project owner choices onto an immutable register. Never authorize edits."""
    require(text(spec) and spec == decision["spec"], "Clarify the exact spec")
    require(isinstance(requests, list), "Expected a chronological request list")
    rows = {key: dict(row, status="deferred") for key, row in decision["backlog"].items()}
    if "origins" in decision:
        for key, row in rows.items():
            row["origin"] = decision["origins"][key]
    selections = {}
    used_sources, used_cycles, used_readers = set(), set(), set()
    for request in requests:
        details(request, ["source", "reason", "id"])
        require(request["spec"] == spec, "Ambiguous scope")
        action, key = request["action"], request["id"]
        if request.get("group", False) is True:
            require(action == "select" and key == "P3", "Only explicit low-priority selection")
            keys = [k for k, row in rows.items() if row["level"] == "P3"
                    and row["status"] in ("deferred", "reopened")]
            if "ids" in request:
                require(isinstance(request["ids"], list) and sorted(keys) == sorted(request["ids"]),
                        "Group selection has changed")
        else:
            require(request.get("group", False) is False and key in rows, "Unknown finding")
            keys = [key]
        for item in keys:
            row = rows[item]
            origin = decision["origins"][item] if "origins" in decision else decision["cycle"]
            if action in ("promote", "reopen"):
                row["status"] = "reopened"
            elif action == "dismiss":
                require(row["status"] != "closed", "Already closed")
                row["status"] = "dismissed"
            elif action == "select":
                require(row["status"] in ("deferred", "reopened", "selected"), "Reopen first")
                source = request["source"]
                if row["status"] == "selected" and selections[item] == source:
                    continue
                require((item, source) not in used_sources, "Use a fresh selection after reopening")
                selections[item] = source
                if "origins" in decision:
                    row["selection"] = source
                used_sources.add((item, source))
                row["status"] = "selected"
            elif action == "close":
                delivery = request["confirmation"]
                intake = delivery["intake"]
                details(intake, ["source"])
                choices = intake["selections"]
                require(isinstance(choices, dict) and all(map(text, choices.values())),
                        "Invalid advisory selection")
                require(intake["source"] not in choices.values(), "Selection reused as repair authorization")
                event = delivery["event"]
                proof = delivery["confirmations"][item]
                confirmation = proof["decision"]
                final = event["decisions"].get(item)
                if final and final["action"] == "rejected":
                    # The claim can come from a superseded team. Check the
                    # validated disposition even when it wasn't reported twice.
                    details(final, ["reason"])
                    require(final["confidence"] == confirmation["confidence"] == "confirmed"
                            and final.get("material_dispute", False) is False
                            and event["readers"] and set(proof["readers"]).isdisjoint(event["readers"]),
                            "Require a disproved recurrence and an earlier confirmation")
                    cited(final["counterevidence"])
                elif item in event["decisions"]:
                    require(confirmation == final and proof["readers"] == event["readers"]
                            and proof["snapshot"] == event["snapshot"], "Conflicting final confirmation")
                require(row["status"] == "selected" and delivery["spec"] == spec
                        and choices[item] == selections[item]
                        and text(delivery["cycle"]) and (item, delivery["cycle"]) not in used_cycles
                        and (item, confirmation["reader"]) not in used_readers
                        and delivery["cycle"] not in decision.get("cycles", [origin])
                        and intake["cycle"] == origin
                        and ("origins" not in decision or
                             all(decision["origins"][k] == origin
                                 for k in choices))
                        and item in intake["feedback"]
                        and delivery["action"] == event["outcome"] == "deliver"
                        and confirmation["action"] == "resolved"
                        and text(proof["snapshot"]) and confirmation["reader"] in proof["readers"],
                        "Require independent confirmation in the linked delivery")
                cited(confirmation["reason"])
                used_cycles.add((item, delivery["cycle"]))
                used_readers.add((item, confirmation["reader"]))
                row["status"] = "closed"
            else:
                raise ValueError("Unknown follow-up action")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("decision", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--available", type=Path, metavar="SPEC")
    group.add_argument("--check", type=Path, metavar="SPEC")
    group.add_argument("--follow", type=Path, metavar="REQUESTS")
    parser.add_argument("--spec", metavar="ID")
    parser.add_argument("--baseline", type=Path, metavar="INVENTORY")
    parser.add_argument("--preserve", metavar="ORIGINAL_SHA256",
                        help="Recheck the frozen companion when rearchiving a linked repair")
    args = parser.parse_args()
    try:
        source = load(args.decision)
        multi = "records" in source or "order" in source
        decision = reconcile(source) if multi else source
        prior = source["requests"] if multi else []
        require(decision["action"] == "deliver", "Delivery has not cleared")
        if args.preserve is not None:
            require(multi and (args.available or args.check) and re.fullmatch("[a-f0-9]{64}", args.preserve),
                    "Preserve requires a linked rearchive check and original digest")
            intake = source["records"][-1]["decision"].get("intake", {})
            require(intake.get("cycle") in source["order"][:-1] and text(intake.get("source"))
                    and intake.get("feedback"), "Missing linked repair intake")
        if args.follow:
            requests = load(args.follow)
            require(isinstance(prior, list) and isinstance(requests, list), "Expected request lists")
            current = follow(decision, args.spec, prior + requests)
            render({k: row for k, row in current.items() if row["status"] not in ("dismissed", "closed")})
            print(json.dumps(current, indent=2))
            sys.exit(0)
        rows = decision["backlog"]
        if multi:
            final = follow(decision, decision["spec"], prior)
            require(all(row["status"] in ("deferred", "dismissed", "closed") for row in final.values()),
                    "Reassess reopened or selected findings before delivery")
            rows = {k: row for k, row in final.items() if row["status"] == "deferred"}
        data = render(rows)
        if args.available or args.check:
            require((args.available or args.check).parent.name == decision["spec"], "Wrong spec")
            compare(args.available or args.check, data, args.available is not None, args.baseline, args.preserve)
        else:
            sys.stdout.buffer.write(data)
    except (ValueError, KeyError, TypeError, AttributeError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"BLOCKED: {exc}. Preserve the private record at {args.decision}")

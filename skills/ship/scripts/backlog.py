"""Read-only rendering and comparison of an optional local review backlog."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
from check_lesson import local_destination
from check_review import cited, details, require, text
from review_snapshot import load, working_snapshot


def register(events):
    """Fold the validated decisions, keeping the latest disposition per stable ID."""
    rows = {}
    number = 0
    for event in events:
        if event["kind"] not in ("review", "superseded"):
            continue
        number += 1
        if event["kind"] == "superseded":
            continue
        for key, decision in event["decisions"].items():
            if decision["action"] != "deferred":
                rows.pop(key, None)
                continue
            rows[key] = dict(level=decision["assessed"], round=number,
                             location=decision["location"], impact=decision["impact"],
                             reason=decision.get("mitigation", decision["reason"]),
                             revisit=decision["revisit"])
    return rows


def cell(value):
    require(text(value), "Missing backlog text")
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
        values = [key, row["level"], str(row["round"]), *(row[k] for k in fields), "Deferred"]
        lines.append("| " + " | ".join(map(cell, values)) + " |")
    return ("\n".join(lines) + "\n").encode("utf-8")


def compare(spec, expected, available, baseline):
    require(spec.name == "spec.md" and local_destination(Path.cwd(), spec) and spec.is_file(),
            "Unsafe spec path")
    relative = spec.with_name("review-backlog.md")
    path = local_destination(Path.cwd(), relative)
    require(path is not None, "Unsafe backlog path")
    inventory = {}
    working_snapshot(inventory=inventory)
    if available or not expected:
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
        else:
            require(request.get("group", False) is False and key in rows, "Unknown finding")
            keys = [key]
        for item in keys:
            row = rows[item]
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
                used_sources.add((item, source))
                row["status"] = "selected"
            elif action == "close":
                delivery = request["confirmation"]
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
                        and delivery["intake"]["selections"][item] == selections[item]
                        and text(delivery["cycle"]) and (item, delivery["cycle"]) not in used_cycles
                        and (item, confirmation["reader"]) not in used_readers
                        and delivery["cycle"] != decision["cycle"]
                        and delivery["intake"]["cycle"] == decision["cycle"]
                        and item in delivery["intake"]["feedback"]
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
    args = parser.parse_args()
    try:
        decision = load(args.decision)
        require(decision["action"] == "deliver", "Delivery has not cleared")
        data = render(decision["backlog"])
        if args.follow:
            print(json.dumps(follow(decision, args.spec, load(args.follow)), indent=2))
        elif args.available or args.check:
            require((args.available or args.check).parent.name == decision["spec"], "Wrong spec")
            compare(args.available or args.check, data, args.available is not None, args.baseline)
        else:
            sys.stdout.buffer.write(data)
    except (ValueError, KeyError, TypeError, AttributeError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"BLOCKED: {exc}. Preserve the private record at {args.decision}")

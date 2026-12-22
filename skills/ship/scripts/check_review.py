"""Validate and consolidate independent observations. No verdict on their merits."""
import argparse
import json
import re
import subprocess
import sys

sys.dont_write_bytecode = True
from review_snapshot import confirm, load

PASSES = "intent correctness adversarial integration reliability security assertions architecture rollout challenge".split()
SPECIALISTS = ["correctness", "reliability", "architecture"]
MODES = ("standard", "elevated", "thorough", "deep")
LEVELS = ("P0", "P1", "P2", "P3", "P4")
POLICY = "risk-v1"
AREAS = "interfaces callers assertions transitions failures".split()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and value == value.strip() and value.lower() not in (
        "", "unknown", "todo", "tbd", "n/a", "none", "pending", "skipped")


def details(record, fields):
    for field in fields:
        require(text(record.get(field)), f"Missing {field}")


def cited(observation):
    # Use a leading source reference followed by a concrete observation.
    match = re.fullmatch(r"([^\n]+):([1-9][0-9]*)\s+(.+)", observation, re.S)
    require(match and text(match[1]) and text(match[3]) and len(match[3].split()) >= 2,
            "Expected path:line citation and observation")


def team(mode, extras):
    require(mode in MODES, "Invalid mode")
    roles = ["generalist"] if mode in ("standard", "elevated") else SPECIALISTS.copy()
    require(isinstance(extras, list) and all(map(text, extras))
            and bool(extras) == (mode in ("elevated", "deep"))
            and (mode != "elevated" or len(extras) == 1),
            "Elevated needs one extra role and Deep needs at least one")
    require(all(role.casefold() != "generalist" for role in extras), "Expected a specialist")
    roles.extend(extras)
    require(len(set(role.casefold() for role in roles)) == len(roles), "Repeated role")
    return roles


def consolidate(target, report):
    require(report.get("policy") == POLICY, "Missing or unknown review policy")
    mode = report["mode"]
    roles = team(mode, report.get("extra", []))
    require(len(report["readers"]) == len(roles), "Incomplete reader set")
    details(report, ["focus"])
    readers, files, passes, areas = set(), set(), set(), set()
    findings = {}
    sources = {}
    cause_required = {}
    for reader in report["readers"]:
        details(reader, ["id", "role", "host", "access", "discovery", "lessons", "reconciliation"])
        identity = reader["id"]
        require(identity not in readers and reader["role"] in roles, "Duplicate reader or role")
        readers.add(identity)
        roles.remove(reader["role"])
        require(reader["target"] == target, "Mixed review targets")
        require(reader["status"] == "complete", "Incomplete inspection")
        require(isinstance(reader["files"], list), "Expected file list")
        files.update(reader["files"])
        for key, allowed, covered in (("passes", PASSES, passes), ("coverage", AREAS, areas)):
            entries = reader[key]
            require(isinstance(entries, dict) and set(entries) <= set(allowed), f"Invalid {key}")
            if key == "passes":
                require(entries, "Reader has no inspection passes")
            details(entries, entries)
            for observation in entries.values():
                cited(observation)
            covered.update(entries)
        require(isinstance(reader["findings"], list), "Expected findings list")
        for item in reader["findings"]:
            details(item, ["id", "location", "trigger", "impact", "evidence", "fix"])
            require(re.fullmatch(r"[^\n]+:[1-9][0-9]*", item["location"]), "Invalid location")
            cited(item["evidence"])
            require(item["severity"] in LEVELS, "Invalid severity")
            require(item.get("confidence") in ("confirmed", "likely", "uncertain"),
                    "Invalid or missing confidence")
            details(item, ["exposure", "challenge"])
            key = item["id"]
            # IDs are assigned by the coordinator after comparing root causes.
            pair = (item["location"], item["trigger"])
            # Legacy reports omit cause. Do not silently mix an unspecified
            # cause with explicit causes for the same location and input.
            explicit = "cause" in item
            if explicit:
                details(item, ["cause"])
            require(cause_required.setdefault(pair, explicit) == explicit,
                    "Supply a cause for every finding at this location and trigger")
            signature = (*pair, item.get("cause"))
            require(sources.setdefault(signature, key) == key, "Consolidate equivalent findings")
            group = findings.setdefault(key, [])
            if group:
                first = group[0]
                require(all(first.get(k) == item.get(k) for k in ("location", "trigger", "cause")),
                        "Different triggers, locations or causes need distinct IDs")
            group.append({**item, "reader": identity})
    require(files == set(target["files"]), "Incomplete file coverage")
    require(passes == set(PASSES) and areas == set(AREAS), "Incomplete coverage")
    return {"target": target, "mode": mode, "focus": report["focus"], "policy": POLICY,
            "readers": sorted(readers), "findings": findings}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target")
    parser.add_argument("report")
    args = parser.parse_args()
    try:
        target = load(args.target)
        summary = consolidate(target, load(args.report))
        confirm(target)
        print(json.dumps(summary, indent=2))
    except (ValueError, KeyError, TypeError, AttributeError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"BLOCKED: {exc}")

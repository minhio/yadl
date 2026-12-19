"""Check a PASS receipt and, when supplied, independent evidence for the same scope."""
import argparse
import json
from pathlib import Path
import re


REQUIRED = {"callers", "assertions"}
CONDITIONAL = {"regression", "deadlines", "rollout"}


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate evidence field {key}")
        result[key] = value
    return result


def check_evidence(data, snapshot, criteria):
    if not isinstance(data, dict) or set(data) != {"snapshot", "gate_exits", "checks"}:
        return ["BLOCKED — expected snapshot, gate_exits and checks"]
    if data["snapshot"] != snapshot:
        return ["BLOCKED — evidence snapshot does not match"]
    errors = []
    exits = data["gate_exits"]
    if not isinstance(exits, list) or not exits or any(type(code) is not int for code in exits):
        errors.append("BLOCKED — missing or invalid full gate results")
    elif 0 in exits and any(exits):
        errors.append("INCONCLUSIVE — conflicting full gate results")
    elif any(exits):
        errors.append("FAIL — full gate failed")

    checks = data["checks"]
    if not isinstance(checks, dict):
        return errors + ["BLOCKED — expected a checks object"]
    required = set(criteria) | REQUIRED | CONDITIONAL
    for name in sorted(checks.keys() - required):
        errors.append(f"BLOCKED — unexpected check {name}")
    for name in sorted(required):
        entry = checks.get(name)
        if (not isinstance(entry, dict) or set(entry) != {"result", "detail"}
                or not isinstance(entry["detail"], str) or not entry["detail"].strip()):
            errors.append(f"BLOCKED — missing or malformed evidence for {name}")
            continue
        result = entry["result"]
        if result == "PASS" or (name in CONDITIONAL and result == "N/A"):
            continue
        if result not in ("FAIL", "BLOCKED", "INCONCLUSIVE"):
            errors.append(f"BLOCKED — invalid result for {name}")
        else:
            errors.append(f"{result} — {name} — {entry['detail']}")
    return errors


def check(receipt, snapshot, criteria):
    errors = []
    if not criteria or len(set(criteria)) != len(criteria) or any(
            not re.fullmatch(r"AC-[\w.-]+", ac) for ac in criteria):
        errors.append("Expected distinct in-scope AC IDs")
    for key, expected in (("Snapshot", snapshot), ("Axis A", "PASS"),
                          ("Axis B", "PASS"), ("Verdict", "PASS")):
        # Count Markdown variants too. A second, differently styled decision
        # must not disappear just because it isn't in the canonical format.
        label = re.compile(rf"^[\s>*_+#~`-]*{key}[*_`]*\s*[:—–-]", re.I)
        entries = []
        for line in receipt.splitlines():
            match = label.match(line)
            if not match:
                continue
            # Reviewers also use the axis names as explanatory headings.
            if key.startswith("Axis ") and not line.startswith(f"- {key} — "):
                value = line[match.end():].lstrip(" *_`")
                if not re.match(r"(?:PASS|FAIL|BLOCKED|INCONCLUSIVE)\b", value, re.I):
                    continue
            entries.append(line)
        if entries != [f"- {key} — {expected}"]:
            errors.append(f"Expected one {key} entry matching {expected!r}")

    rows = {}
    for line in receipt.splitlines():
        line = line.strip()
        if not re.match(r"^(?:\|\s*[*_`]*AC-|[*_`]*AC-[\w.-]+[*_`]*\s*\|)", line, re.I):
            continue
        if not (line.startswith("|") and line.endswith("|")):
            errors.append("Expected a complete criterion row with surrounding pipes")
            continue
        cells = [part.strip() for part in line.strip("|").split("|")]
        if len(cells) != 4 or not all(cells) or cells[-1] != "PASS":
            errors.append(f"Missing evidence or non-passing result for {cells[0]}")
        if cells[0] in rows:
            errors.append(f"Duplicate criterion {cells[0]}")
        rows[cells[0]] = cells
    for ac in sorted(set(criteria) - rows.keys()):
        errors.append(f"Missing criterion {ac}")
    for ac in sorted(rows.keys() - set(criteria)):
        errors.append(f"Unexpected criterion {ac}")
    return errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("snapshot", help="Expected reviewed commit or working snapshot identifier")
    parser.add_argument("criteria", nargs="+", help="AC IDs from the approved scope")
    parser.add_argument("--evidence", type=Path, help="Independent JSON evidence required for delivery")
    args = parser.parse_args()
    try:
        errors = check(args.receipt.read_text(encoding="utf-8"), args.snapshot, args.criteria)
        if args.evidence is not None:
            evidence = json.loads(args.evidence.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
            errors.extend(check_evidence(evidence, args.snapshot, args.criteria))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"BLOCKED — {exc}\n")
    if errors:
        parser.exit(1, "\n".join(errors) + "\n")
    if args.evidence is None:
        print("Format only. No independent evidence checked.")
    else:
        print("Receipt and evidence fields agree. Verify sources and citations before delivery.")

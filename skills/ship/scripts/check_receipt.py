"""Check a PASS receipt and, when supplied, independent evidence for the same scope."""
import argparse
import json
from pathlib import Path
import re


REQUIRED = {"callers", "assertions"}
CONDITIONAL = {"regression", "deadlines", "rollout"}


class Once(argparse.Action):
    """Reject duplicate selectors instead of silently using the last one."""
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error(f"Repeated option {option_string}")
        setattr(namespace, self.dest, True if self.nargs == 0 else values)


def has_observation(value):
    if not isinstance(value, str):
        return False
    text = " ".join(value.split()).strip(" \t\r\n*_`~.?!:[]-").lower()
    return bool(text) and not re.fullmatch(r"<[^>]+>|tbd|todo|pending|n/?a|none|not (?:run|tested)", text)


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON field {key}")
        result[key] = value
    return result


def load_record(path):
    """Read one complete JSON record, including duplicate-key checks at every level."""
    try:
        record = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
        # JSON escapes can introduce lone surrogates even in a valid UTF-8 file.
        # Also reject non-finite numbers, including those from exponent overflow.
        json.dumps(record, ensure_ascii=False, allow_nan=False).encode("utf-8")
        return record
    except (ValueError, RecursionError) as error:
        raise ValueError(f"{path}: expected one JSON record — {error}") from error


def positive(value):
    return type(value) is int and value > 0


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
                or not has_observation(entry["detail"])):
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


def check(receipt, snapshot, criteria, *, spec_sha256=None, revision=None, bolt=None):
    """Standalone checks cover snapshot and ACs. The plan runner also binds the review scope."""
    if not criteria or len(set(criteria)) != len(criteria) or any(
            not re.fullmatch(r"AC-[\w.-]+", ac) for ac in criteria):
        return ["Expected distinct in-scope AC IDs"]
    fields = {"schema", "snapshot", "spec_sha256", "revision", "bolt", "axis_a", "axis_b",
              "verdict", "criteria", "review"}
    if (not isinstance(receipt, dict) or set(receipt) != fields
            or receipt["schema"] != "yadl.receipt.v1" or not isinstance(receipt["criteria"], dict)):
        return ["Expected yadl.receipt.v1 with exactly the documented fields"]
    errors = []
    if not snapshot.strip() or receipt["snapshot"] != snapshot:
        errors.append("Snapshot does not match")
    digest = receipt["spec_sha256"]
    if (not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or not positive(receipt["revision"])
            or (receipt["bolt"] is not None and not positive(receipt["bolt"]))):
        errors.append("Invalid receipt digest, revision or Bolt")
    if spec_sha256 is not None and (digest, receipt["revision"], receipt["bolt"]) != (spec_sha256, revision, bolt):
        errors.append("Receipt does not match the reviewed specification, revision and Bolt")
    for field in ("axis_a", "axis_b", "verdict"):
        if receipt[field] != "PASS":
            errors.append(f"Expected PASS for {field}")
    if not has_observation(receipt["review"]):
        errors.append("Missing review findings")
    rows = receipt["criteria"]
    for ac in sorted(set(criteria) - rows.keys()):
        errors.append(f"Missing criterion {ac}")
    for ac in sorted(rows.keys() - set(criteria)):
        errors.append(f"Unexpected criterion {ac}")
    for ac, row in rows.items():
        if (not isinstance(row, dict) or set(row) != {"implementation", "evidence", "result"}
                or not has_observation(row["implementation"])
                or not re.search(r"\S+:[1-9][0-9]*\b", row["implementation"])
                or not has_observation(row["evidence"]) or row["result"] != "PASS"):
            errors.append(f"Missing evidence or non-passing result for {ac}")
    return errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("snapshot", help="Expected reviewed commit or working snapshot identifier")
    parser.add_argument("criteria", nargs="+", help="AC IDs from the approved scope")
    parser.add_argument("--evidence", action=Once, type=Path, help="Independent JSON evidence required for delivery")
    args = parser.parse_args()
    try:
        errors = check(load_record(args.receipt), args.snapshot, args.criteria)
        if args.evidence is not None:
            evidence = load_record(args.evidence)
            errors.extend(check_evidence(evidence, args.snapshot, args.criteria))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"BLOCKED — {exc}\n")
    if errors:
        parser.exit(1, "\n".join(errors) + "\n")
    if args.evidence is None:
        print("Format only. No independent evidence checked.")
    else:
        print("Receipt and evidence fields agree. Verify sources and citations before delivery.")

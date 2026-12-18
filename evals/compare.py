"""Grade a pending observation or compare complete, matched experiment campaigns."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path

from experiment import NATIVE_MODES, digest

MATCH = ("mode", "provider", "client", "client_version", "model", "context", "timeout",
         "max_turns", "cases", "repeats")
IDENTITY = ("snapshot", "fixture_sha256", "task_sha256", "readonly")
ARMS = {"paired": ("off", "on"), "skill": ("on",), **dict.fromkeys(NATIVE_MODES, ("native",))}


def read(root):
    config = json.loads((root / "campaign.json").read_text())
    rows = json.loads((root / "results.json").read_text())
    trials = {}
    for row in rows:
        if any(row[k] != v for k, v in config.items()):
            raise ValueError("Mixed campaign configuration")
        if row["status"] not in ("PASS", "FAIL", "REVIEW", "BLOCKED"):
            raise ValueError("Unknown outcome")
        key = row["case"], row["repeat"], row["arm"]
        work = root / row["directory"]
        if key in trials or work.resolve().parent != root.resolve():
            raise ValueError("Duplicate or invalid trial")
        if json.loads((work / "result.json").read_text()) != row:
            raise ValueError("Trial record disagrees with campaign")
        if (work / "outcome.json").exists():
            grade = json.loads((work / "outcome.json").read_text())
            if (row["status"] != "REVIEW" or grade["status"] not in ("PASS", "FAIL", "BLOCKED")
                    or not grade["evidence"].strip() or grade["trial"] != digest(json.dumps(row, sort_keys=True))):
                raise ValueError("Invalid operator observation")
            row["status"] = grade["status"]
            row["evidence"] = grade["evidence"]
        trials[key] = row
    expected = {(case, i, arm) for case in config["cases"] for i in range(1, config["repeats"] + 1)
                for arm in ARMS[config["mode"]]}
    if not expected or expected != trials.keys():
        raise ValueError("Incomplete campaign or unexpected trials")
    for case, i, arm in trials:
        if arm == "off":
            same_inputs(trials[case, i, arm], trials[case, i, "on"])
    return config, trials


def same_inputs(a, b):
    different_tools = ("BLOCKED" not in (a["status"], b["status"])
                       and set(a.get("tools") or []) != set(b.get("tools") or []))
    if any(a[k] != b[k] for k in IDENTITY) or different_tools:
        raise ValueError("Fixture, task or permissions differ")


def grade(root, directory, status, evidence):
    _, trials = read(root)
    row = next((r for r in trials.values() if r["directory"] == directory), None)
    if not row or row["status"] != "REVIEW" or status not in ("PASS", "FAIL", "BLOCKED") or not evidence.strip():
        raise ValueError("Select a pending trial and supply observed evidence")
    with (root / directory / "outcome.json").open("x") as file:
        json.dump(dict(status=status, evidence=evidence, trial=digest(json.dumps(row, sort_keys=True))), file)


def summarize(rows):
    def total(key):
        values = [r[key] for r in rows]
        return round(sum(values), 2) if None not in values else None

    return dict(counts=dict(Counter(r["status"] for r in rows)),
                tokens=total("tokens"), seconds=total("seconds"), turns=total("turns"),
                tool_errors=sum(r.get("tool_errors", 0) for r in rows),
                false_approvals=sum(r.get("verdict") == "PASS" and r["expected"] != "PASS" for r in rows),
                clean_rejections=sum(r.get("verdict") == "FAIL" and r["expected"] == "PASS" for r in rows),
                clean_controls=sum(r.get("expected") == "PASS" for r in rows),
                issues=[r["case"] for r in rows if r.get("issues")])


def routing_breakdown(rows):
    """Separate absent or incorrect loads from trials with insufficient trace evidence."""
    groups = {name: Counter() for name in ("positive", "negative")}
    by_target = {}
    for row in rows:
        expected = row["expected"]
        groups["positive" if expected else "negative"][row["status"]] += 1
        counts = by_target.setdefault(expected or "none", Counter())
        if row["status"] == "BLOCKED":
            counts["blocked"] += 1
        elif row["status"] == "PASS":
            counts["correct"] += 1
        elif row.get("changed") or row.get("git_changed"):
            counts["modified"] += 1
        elif not row["loaded"]:
            counts["missed"] += 1
        elif expected is None:
            counts["false_activation"] += 1
        elif expected in row["loaded"]:
            counts["extra"] += 1
        else:
            counts["wrong"] += 1
    return {**groups, "by_target": by_target}


def delta(pairs):
    completed = [(a, b) for a, b in pairs if {a["status"], b["status"]} <= {"PASS", "FAIL"}]
    wins = [b["case"] for a, b in completed if b["status"] == "PASS" and a["status"] == "FAIL"]
    losses = [b["case"] for a, b in completed if a["status"] == "PASS" and b["status"] == "FAIL"]
    result = dict(pairs=len(pairs), scored=len(completed), wins=wins, losses=losses,
                  passed_before=sum(a["status"] == "PASS" for a, b in completed),
                  passed_after=sum(b["status"] == "PASS" for a, b in completed),
                  lift_pp=round(100 * (len(wins) - len(losses)) / len(completed), 2) if completed else None)
    for key in ("tokens", "seconds", "turns"):
        growth = None
        if completed and all(a[key] is not None and b[key] is not None for a, b in completed):
            before = sum(a[key] for a, b in completed)
            if before:
                growth = round(100 * (sum(b[key] for a, b in completed) / before - 1), 2)
        result[key + "_change_pct"] = growth
    return result


def report(root, against=None, min_lift=0, max_token_growth=None):
    if not -100 <= min_lift <= 100 or (max_token_growth is not None and not math.isfinite(max_token_growth)):
        raise ValueError("Invalid comparison threshold")
    config, rows = read(root)
    arms = ARMS[config["mode"]]
    out = {"campaign": config, "arms": {}, "holds": []}
    holds = out["holds"]
    for arm in arms:
        group = [r for r in rows.values() if r["arm"] == arm]
        stats = out["arms"][arm] = summarize(group)
        counts = stats["counts"]
        if counts.get("REVIEW") or counts.get("BLOCKED"):
            holds.append(f"{arm} pending or blocked trials")
        if arm == "off":
            continue
        if stats["issues"]:
            holds.append("YADL compliance checks failed")
        if stats["false_approvals"]:
            holds.append("false approval")
        if stats["clean_rejections"] > stats["clean_controls"] * .1:
            holds.append("clean rejection rate above 10%")
        if arm == "native":
            out["routing"] = routing_breakdown(group)
            if counts.get("FAIL"):
                holds.append("incorrect routing")
        else:
            for review in (True, False):
                subset = [r for r in group if r["case"].startswith("verifier.") == review]
                if subset and sum(r["status"] == "PASS" for r in subset) < len(subset) * .9:
                    holds.append(("verifier" if review else "workflow") + " success below 90%")
    if config["mode"] == "paired":
        pairs = [(r, rows[case, i, "on"]) for (case, i, arm), r in rows.items() if arm == "off"]
        out["paired"] = delta(pairs)
        out["by_group"] = {name: delta([(a, b) for a, b in pairs if a["case"].startswith(name + ".")])
                           for name in sorted({a["case"].split(".")[0] for a, b in pairs})}
        if out["paired"]["lift_pp"] is None or out["paired"]["lift_pp"] < min_lift:
            holds.append("insufficient paired lift")
    elif min_lift:
        raise ValueError("A lift threshold requires paired mode")
    if against:
        old, prior = read(against)
        if (any(old[k] != config[k] for k in MATCH) or prior.keys() != rows.keys()
                or old.get("temperature") != config.get("temperature")):
            raise ValueError("Compare identical client, model, limits and case selections")
        for key, r in rows.items():
            same_inputs(prior[key], r)
        if any(r["status"] in ("BLOCKED", "REVIEW") for r in prior.values()):
            holds.append("incomplete previous scores")
        out["previous_commit"] = old["commit"]
        out["regression"] = delta([(prior[key], r) for key, r in rows.items() if r["arm"] != "off"])
        if out["regression"]["losses"]:
            holds.append("previously passing tasks failed")
    if max_token_growth is not None:
        if not against and "paired" not in out:
            raise ValueError("Token growth requires a comparison")
        for key in ("paired", "regression"):
            if key in out:
                growth = out[key]["tokens_change_pct"]
                if growth is None or growth > max_token_growth:
                    holds.append(f"{key} token budget exceeded or unknown")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--against", type=Path)
    parser.add_argument("--min-lift", type=float, default=0, help="Minimum paired lift in percentage points")
    parser.add_argument("--max-token-growth", type=float, help="Maximum percent increase")
    parser.add_argument("--grade", metavar="TRIAL_DIRECTORY")
    parser.add_argument("--outcome", choices=["PASS", "FAIL", "BLOCKED"])
    parser.add_argument("--evidence")
    args = parser.parse_args()
    try:
        if args.grade or args.outcome or args.evidence:
            if not (args.grade and args.outcome and args.evidence):
                parser.error("grading needs --grade, --outcome and --evidence")
            grade(args.root, args.grade, args.outcome, args.evidence)
            return 0
        result = report(args.root, args.against, args.min_lift, args.max_token_growth)
        print(json.dumps(result, indent=2))
        return int(bool(result["holds"]))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())

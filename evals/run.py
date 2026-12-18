"""Prepare, inspect and score a trial from any native client."""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil

from checks import evaluate
from delivery import checkpoint_delivery
from review import KEY
from session import NAMES, snapshot, start
from workflows import CASES


def check(work, args):
    state = json.loads((work / "session.json").read_text())
    name = state["case"]
    if name in CASES:
        print(CASES[name].check)
    problems, verdict = evaluate(work)
    if problems:
        print("Failed checks:", ", ".join(problems))
    if args.outcome:
        if not args.evidence or not args.client:
            raise SystemExit("Recording requires --client and --evidence.")
        if problems and args.outcome == "PASS":
            raise SystemExit("Resolve failed checks before recording a pass.")
        data = {"case": name, "snapshot": state["snapshot"], "client": args.client,
                "outcome": args.outcome, "evidence": args.evidence, "issues": problems,
                "verdict": verdict, "interruptions": args.interruptions}
        (work / "grade.json").write_text(json.dumps(data, indent=2) + "\n")
    elif not problems:
        print("Mechanical checks match. Review the transcript and resulting files before recording.")
    return int(bool(problems))


def report(root):
    grades = [json.loads(p.read_text()) for p in root.rglob("grade.json")]
    for client in sorted({row["client"] for row in grades}):
        rows = [row for row in grades if row["client"] == client]
        print(client, dict(Counter(row["outcome"] for row in rows)))
        print("Distinct cases", len({row["case"] for row in rows}), "/", len(NAMES))
        scored = [r for r in rows if r["outcome"] in {"PASS", "FAIL"}]
        reviews = [r for r in scored if r["case"].startswith("verifier.")]
        defects = [r for r in reviews if KEY[r["case"].split(".")[1]][0] == "FAIL"]
        clean = [r for r in reviews if KEY[r["case"].split(".")[1]][0] == "PASS"]
        for label, group, field, value in [
            ("Successful workflows", [r for r in scored if r not in reviews], "outcome", "PASS"),
            ("False passes on defects", defects, "verdict", "PASS"),
            ("False rejections of clean changes", clean, "verdict", "FAIL"),
        ]:
            print(label, sum(row[field] == value for row in group), "/", len(group))
        counts = [r["interruptions"] for r in scored if r["interruptions"] is not None]
        print("Unnecessary interruptions", sum(counts), "over", len(counts), "recorded trials")
    if not grades:
        raise SystemExit("No operator grades found.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("list")
    commands.add_parser("doctor")
    prepare = commands.add_parser("prepare")
    prepare.add_argument("case", choices=NAMES)
    prepare.add_argument("--inject", action="store_true", help="supply skill files beside project")
    prepare.add_argument("--file-tools", action="store_true", help="review with native file tools only")
    for action in ("checkpoint", "check", "report"):
        cmd = commands.add_parser(action)
        cmd.add_argument("path", type=Path)
        if action == "check":
            cmd.add_argument("--outcome", choices=["PASS", "FAIL", "BLOCKED", "INCONCLUSIVE"])
            cmd.add_argument("--evidence", help="specific transcript and file observations")
            cmd.add_argument("--client", help="client, version and model")
            cmd.add_argument("--interruptions", type=int, help="unnecessary questions or pauses")
    args = parser.parse_args()
    if args.action == "list":
        for name in NAMES:
            print(name, CASES[name].fixture if name in CASES else "fullstack")
    elif args.action == "doctor":
        for binary in ("node", "npm", "pnpm", "python3", "git", "codex", "claude", "agy",
                       "pi", "opencode", "cursor-agent", "agent", "copilot"):
            print(binary, shutil.which(binary) or "not on PATH")
    elif args.action == "prepare":
        print(start(args.case, inject=args.inject, file_tools=args.file_tools)[0])
    elif args.action == "checkpoint":
        repo = args.path / "project"
        state = json.loads((args.path / "session.json").read_text())
        if state["case"].startswith("ship."):
            try:
                checkpoint_delivery(args.path)
            except (OSError, ValueError) as error:
                parser.error(str(error))
        else:
            with (args.path / "first.json").open("x") as file:
                json.dump(snapshot(repo), file)
    elif args.action == "check":
        return check(args.path, args)
    elif args.action == "report":
        report(args.path)


if __name__ == "__main__":
    raise SystemExit(main())

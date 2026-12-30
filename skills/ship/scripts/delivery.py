"""Run one trusted Standard check between confirmations of the same local target.

Standard output records the command and result. Standard error carries the project
log. A zero exit still requires inspection of actual check coverage and outcomes.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_snapshot as snapshot


def check_base(target, base):
    if base is not None and not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", base):
        raise ValueError("Expected the full starting commit")
    if (not isinstance(target, dict) or target.get("kind") != "local"
            or any(target.get(key) != base for key in ("against", "base", "tip", "head"))
            or "from_empty" in target or "refs" in target):
        raise ValueError("Expected a working target pinned to the starting HEAD")


def run_check(command, target, output, run, *, check_identity=None):
    """Only run a caller-supplied command. Bind its result to the live target."""
    def confirm():
        snapshot.confirm(target)
        if check_identity is not None:
            check_identity()

    confirm()
    result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=output,
                            stderr=subprocess.STDOUT)
    run.update(exit=result.returncode, confirmed=False)
    confirm()
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    selector = parser.add_mutually_exclusive_group(required=True)
    selector.add_argument("--against", action=snapshot.SelectOnce)
    selector.add_argument("--unborn", action="store_true")
    parser.add_argument("--target", required=True, type=Path, action=snapshot.SelectOnce)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if len(args.command) < 2 or args.command[0] != "--" or not args.command[1].strip():
        parser.error("Supply -- followed by one trusted command and its arguments")

    target = snapshot.load(args.target)
    check_base(target, args.against)
    command = args.command[1:]
    run = dict(cwd=os.getcwd(), command=command, target=target)
    try:
        run_check(command, target, sys.stderr, run)
        if snapshot.load(args.target) != target:
            raise ValueError("Saved target changed during the check")
        run["confirmed"] = True
    finally:
        if "exit" in run:
            print(json.dumps(run))
    return int(run["exit"] != 0)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"BLOCKED: {exc}")

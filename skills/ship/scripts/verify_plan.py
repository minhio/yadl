"""Prepare, run or check acceptance evidence for a YADL specification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import sys

if __name__ == "__main__":
    # A project-local installation must not add bytecode files to the review snapshot.
    sys.dont_write_bytecode = True

from check_receipt import (CONDITIONAL, REQUIRED, Once, check, check_evidence, has_observation,
                           load_record, positive)


def working_snapshot(repo=None):
    """Identify a local Git checkout without staging files or writing Git objects."""
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=repo)

    if git("rev-parse", "--show-prefix").strip():
        raise ValueError("Run from the repository root")
    try:
        head = git("rev-parse", "--verify", "--quiet", "HEAD")
    except subprocess.CalledProcessError as error:
        # Only an unborn branch can legitimately lack a base commit.
        ref = git("symbolic-ref", "HEAD").decode().strip()
        if (error.returncode != 1 or not ref.startswith("refs/heads/") or
                subprocess.run(["git", "show-ref", "--quiet", "--verify", ref], cwd=repo).returncode != 1):
            raise
        head = b"unborn\0" + ref.encode()
    digest = hashlib.sha256(head)
    digest.update(git("ls-files", "--stage", "-z"))
    names = git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    root = Path(repo or ".")
    for name in sorted(set(names.split(b"\0")) - {b""}):
        path = Path(os.fsdecode(name))
        digest.update(name + b"\0")
        if any((root / parent).is_symlink() for parent in path.parents):
            raise ValueError(f"Cannot snapshot through a symlink — {path}")
        path = root / path
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            digest.update(b"deleted\0")
            continue
        if stat.S_ISLNK(mode):
            digest.update(b"link\0" + os.fsencode(os.readlink(path)) + b"\0")
        elif stat.S_ISREG(mode):
            digest.update(b"x" if mode & 0o111 else b"-")
            content = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    content.update(chunk)
            digest.update(content.digest())
        else:
            raise ValueError(f"Use an explicit snapshot covering submodules or special files — {path}")
    return "worktree-" + digest.hexdigest()


def resolve_snapshot(identifier, repo=None):
    if not identifier or identifier.startswith("worktree-"):
        current = working_snapshot(repo)
        if identifier and identifier != current:
            raise ValueError("Working snapshot does not match the checkout")
        return current
    if re.fullmatch(r"[a-fA-F0-9]{7,64}", identifier):
        if subprocess.check_output(["git", "rev-parse", "--show-prefix"],
                                   cwd=repo, text=True).strip():
            raise ValueError("Run from the repository root")
        head = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"],
                                       cwd=repo, text=True).strip()
        if identifier.lower() != head:
            raise ValueError("Expected the full current HEAD commit")
        if subprocess.check_output(["git", "--no-optional-locks", "status", "--porcelain=v1",
                                    "--untracked-files=all", "--ignore-submodules=none"], cwd=repo):
            raise ValueError("Commit snapshot requires a clean checkout")
        return head
    if not re.fullmatch(r"external-[A-Za-z0-9][A-Za-z0-9._-]*", identifier):
        raise ValueError("Omit the snapshot, supply the full HEAD SHA or use external-<id>")
    return identifier


def command_args(value, source):
    """Validate the argument vector. The program interprets its own options."""
    if (not isinstance(value, list) or not value
            or any(not isinstance(arg, str) or "\0" in arg for arg in value)
            or not value[0].strip()):
        raise ValueError(f"{source}: expected a JSON array of strings starting with an executable")
    return tuple(value)


def parse_run(text):
    try:
        return command_args(json.loads(text), "--run")
    except (ValueError, RecursionError) as error:
        raise argparse.ArgumentTypeError(f"Invalid command array: {error}") from error


def read_plan(spec):
    if spec.name != "spec.md":
        raise ValueError("Supply spec.md with its sibling plan.json")
    narrative = spec.read_text(encoding="utf-8")
    path = spec.with_name("plan.json")
    if not path.is_file():
        raise ValueError("Missing plan.json beside spec.md.")
    data = load_record(path)
    if (not narrative.strip() or not isinstance(data, dict)
            or set(data) != {"schema", "revision", "status", "approvals", "criteria"}
            or data["schema"] != "yadl.plan.v1" or not positive(data["revision"])
            or data["status"] not in ("Draft", "Approved", "In-Progress (Multi-Bolt)",
                                      "Shipped (Pending Merge)", "Shipped")
            or not isinstance(data["approvals"], list)
            or not isinstance(data["criteria"], dict) or not data["criteria"]):
        raise ValueError("Expected a nonempty spec.md and a complete yadl.plan.v1 record")
    fields = {"given", "expected", "method", "procedure", "capture", "bolt"}
    for ac, step in data["criteria"].items():
        if (not re.fullmatch(r"AC-[\w.-]+", ac) or not isinstance(step, dict) or set(step) != fields
                or not positive(step["bolt"]) or step["method"] not in ("test", "qa")
                or any(not has_observation(step[k]) for k in ("given", "expected", "capture"))):
            raise ValueError(f"Invalid verification plan entry {ac}")
        if step["method"] == "test":
            command_args(step["procedure"], ac)
        elif not has_observation(step["procedure"]):
            raise ValueError(f"{ac}: expected written QA steps")
    # Include all Bolts and approvals even for partial or external reviews.
    content = json.dumps([narrative, data], sort_keys=True, ensure_ascii=False, allow_nan=False)
    return data, content


def approval_scopes(data):
    """Validate the recorded fields, including during draft inspection."""
    current = data["revision"]
    if data["status"] == "Draft" and data["approvals"]:
        raise ValueError("Draft plans must have empty approvals")
    scopes = set()
    allowed = {"all"} | {f"bolt {step['bolt']}" for step in data["criteria"].values()}
    for record in data["approvals"]:
        if (not isinstance(record, dict) or set(record) != {"revision", "scope", "source"}
                or not positive(record["revision"]) or record["revision"] != current):
            raise ValueError("Missing or stale approval for the current revision")
        scope = record["scope"]
        if not isinstance(scope, str) or scope not in allowed or scope in scopes:
            raise ValueError("Invalid or duplicate approval scope")
        if not has_observation(record["source"]) or record["source"].lstrip().startswith("<"):
            raise ValueError("Missing approval source")
        scopes.add(scope)
    if "all" in scopes and len(scopes) > 1:
        raise ValueError("Use either whole-revision or individual Bolt approvals")
    return scopes


def check_approval(data, plan, revision, scopes):
    """Require coverage before execution. The caller verifies the source."""
    if revision is not None and revision != data["revision"]:
        raise ValueError("Requested revision differs from the current spec")
    if data["status"] == "Draft":
        raise ValueError("Draft requires explicit approval")
    needed = {f"bolt {step['bolt']}" for step in plan.values()}
    if "all" not in scopes and not needed <= scopes:
        raise ValueError("Approval does not cover every selected Bolt")


def run_test(args, timeout):
    with subprocess.Popen(args, shell=False, stdout=sys.stderr, start_new_session=os.name == "posix") as child:
        try:
            return child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            print("Test timed out. Stopping the test and its workers.", file=sys.stderr)
            try:
                if os.name == "posix":
                    os.killpg(child.pid, signal.SIGKILL)
                elif os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(child.pid), "/T", "/F"],
                                   check=True, timeout=10, stdout=sys.stderr)
            except (OSError, subprocess.SubprocessError) as error:
                print(f"Worker cleanup unconfirmed: {error}", file=sys.stderr)
            finally:
                child.kill()
            raise


def test_commands(plan):
    return {tuple(step["procedure"]) for step in plan.values() if step["method"] == "test"}


def execute(plan, commands, timeout):
    # Compare the complete set before launching any caller-supplied command.
    if set(commands) != test_commands(plan):
        raise ValueError("Supply each distinct in-scope test command with --run, and no others")
    exits = {}
    for command in dict.fromkeys(commands):
        print(f"Running {json.dumps(command)}", file=sys.stderr, flush=True)
        exits[command] = run_test(command, timeout)
        print(f"Exit {exits[command]}", file=sys.stderr)
    return exits


def prepare(spec_sha256, snapshot, bolt, plan, exits):
    checks = {name: {"result": "BLOCKED", "detail": ""}
              for name in sorted(REQUIRED | CONDITIONAL)}
    for ac, step in plan.items():
        entry = {**step, "result": "BLOCKED", "detail": "", "artifact": ""}
        if step["method"] == "test":
            entry["exit"] = exits.get(tuple(step["procedure"]))
            if entry["exit"] not in (None, 0):
                entry["result"] = "FAIL"
        checks[ac] = entry
    return {"snapshot": snapshot, "spec_sha256": spec_sha256,
            "bolt": bolt, "gate_exits": [], "checks": checks}


def validate(data, template, plan):
    if not isinstance(data, dict) or data.keys() != template.keys():
        raise ValueError("Expected evidence from the verification plan")
    for key in ("snapshot", "spec_sha256", "bolt"):
        if type(data[key]) is not type(template[key]) or data[key] != template[key]:
            raise ValueError(f"Evidence {key} mismatch")
    if not isinstance(data["checks"], dict):
        raise ValueError("Expected checks object")
    checks = data["checks"].copy()
    errors = []
    for ac, step in plan.items():
        entry = checks.get(ac)
        if not isinstance(entry, dict) or entry.keys() != template["checks"][ac].keys():
            raise ValueError(f"Missing or malformed verification record for {ac}")
        if any(type(entry[k]) is not type(v) or entry[k] != v for k, v in step.items()):
            errors.append(f"BLOCKED — changed plan for {ac}")
        if not has_observation(entry["artifact"]):
            errors.append(f"BLOCKED — missing evidence reference for {ac}")
        if step["method"] == "test":
            if type(entry["exit"]) is not int:
                errors.append(f"BLOCKED — missing test exit for {ac}")
            elif entry["exit"] != 0:
                errors.append(f"FAIL — {ac} test exited {entry['exit']}")
        checks[ac] = {"result": entry["result"], "detail": entry["detail"]}
    evidence = {"checks": checks, "snapshot": data["snapshot"], "gate_exits": data["gate_exits"]}
    return errors + check_evidence(evidence, template["snapshot"], plan)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("spec", type=Path, help="Path to spec.md alongside plan.json")
    parser.add_argument("snapshot", nargs="?", help="Omit to fingerprint the current Git checkout")
    parser.add_argument("--bolt", action=Once, type=int, help="Limit review to this Bolt, default all ACs")
    parser.add_argument("--revision", action=Once, type=int, help="Require this approved revision")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--draft", action=Once, nargs=0, help="Inspect the plan only, without approval or execution")
    mode.add_argument("--run", action="append", type=parse_run, metavar="JSON",
                      help="One trusted test command as a JSON argument array, repeat for each")
    mode.add_argument("--evidence", action=Once, type=Path, help="Validate completed evidence")
    parser.add_argument("--native", action=Once, nargs=0, help="Check manually recorded host test results")
    parser.add_argument("--receipt", action=Once, type=Path, help="Also require a matching PASS receipt")
    parser.add_argument("--timeout", action=Once, type=int, help="Seconds per test command (default 300)")
    args = parser.parse_args()
    if args.timeout is None:
        args.timeout = 300
    if (args.receipt or args.native) and not args.evidence:
        parser.error("--receipt and --native require --evidence")
    if (args.snapshot is not None and not args.snapshot.strip()) or args.timeout <= 0:
        parser.error("Expected a snapshot and positive timeout")
    try:
        document, spec = read_plan(args.spec)
        spec_sha256 = hashlib.sha256(spec.encode("utf-8")).hexdigest()
        plan = {ac: step for ac, step in document["criteria"].items()
                if args.bolt is None or step["bolt"] == args.bolt}
        if not plan:
            raise ValueError(f"No criteria for Bolt {args.bolt}")
        scopes = approval_scopes(document)
        if args.draft:
            if args.revision is not None:
                raise ValueError("Draft inspection cannot verify a revision")
            print(json.dumps(plan, indent=2))
            return 0
        if "[TBD]" in spec.upper():
            raise ValueError("Resolve [TBD] decisions before approval")
        check_approval(document, plan, args.revision, scopes)
        snapshot = resolve_snapshot(args.snapshot)
        exits = {}
        if args.run:
            try:
                exits = execute(plan, args.run, args.timeout)
            finally:
                if resolve_snapshot(args.snapshot) != snapshot:
                    raise ValueError("Checkout changed during the planned tests")
        template = prepare(spec_sha256, snapshot, args.bolt, plan, exits)
        if not args.evidence:
            print(json.dumps(template, indent=2))
            print("Evidence prepared. Record observations and validate before review.", file=sys.stderr)
            return int(any(exits.values()))
        data = load_record(args.evidence)
        errors = validate(data, template, plan)
        tests = test_commands(plan)
        if tests and not errors:
            record = args.evidence.with_name("run.json")
            if args.native:
                if record.exists():
                    raise ValueError("Use a fresh directory for native results, or validate run.json")
                print("Native results supplied. Check original host logs independently.", file=sys.stderr)
            else:
                original = load_record(record)
                expected = prepare(spec_sha256, snapshot, args.bolt, plan, dict.fromkeys(tests, 0))
                if json.dumps(original, sort_keys=True) != json.dumps(expected, sort_keys=True):
                    raise ValueError("Expected unedited run.json with matching plan, snapshot and passing exits")
        if args.receipt:
            errors.extend(check(load_record(args.receipt), snapshot, plan,
                                spec_sha256=template["spec_sha256"], revision=document["revision"],
                                bolt=args.bolt))
        if resolve_snapshot(args.snapshot) != snapshot:
            raise ValueError("Checkout changed during evidence validation")
        if errors:
            parser.exit(1, "\n".join(errors) + "\n")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"BLOCKED — {exc}\n")
    print("Plan, evidence and receipt fields agree. Inspect original results and citations." if args.receipt else
          "Evidence fields agree. Inspect test counts, observations and sources. Independent review still required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

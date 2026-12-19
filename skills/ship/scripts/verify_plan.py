"""Prepare, run or check acceptance evidence for a YADL specification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import sys

if __name__ == "__main__":
    # A project-local installation must not add bytecode files to the review snapshot.
    sys.dont_write_bytecode = True

from check_receipt import CONDITIONAL, REQUIRED, check, check_evidence, unique_fields


COLUMNS = ["ID", "Given / when", "Observable result", "Method", "Command or QA steps",
           "Evidence to capture", "Bolt"]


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
        head = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"],
                                       cwd=repo, text=True).strip()
        if identifier.lower() != head:
            raise ValueError("Expected the full current HEAD commit")
        if subprocess.check_output(["git", "--no-optional-locks", "status", "--porcelain=v1",
                                    "--untracked-files=all", "--ignore-submodules=none"], cwd=repo):
            raise ValueError("Commit snapshot requires a clean checkout")
    elif not re.fullmatch(r"external-[A-Za-z0-9][A-Za-z0-9._-]*", identifier):
        raise ValueError("Omit the snapshot, supply the full HEAD SHA or use external-<id>")
    return identifier


def read_plan(text, bolt=None):
    sections = re.split(r"^## Acceptance criteria[ \t]*$", text, flags=re.M)
    if len(sections) != 2:
        raise ValueError("Expected one Acceptance criteria section")
    section = re.split(r"^## ", sections[1], maxsplit=1, flags=re.M)[0]
    lines = [line.strip() for line in section.splitlines() if line.strip()]
    start = next((i for i, line in enumerate(lines) if line.startswith("|")), len(lines))
    rows = []
    for line in lines[start:]:
        if not (line.startswith("|") and line.endswith("|")):
            raise ValueError("Expected a single acceptance table")
        rows.append([cell.strip() for cell in line[1:-1].split("|")])
    if (len(rows) < 3 or rows[0] != COLUMNS or len(rows[1]) != len(COLUMNS)
            or not all(re.fullmatch(r":?-{3,}:?", cell) for cell in rows[1])):
        raise ValueError("Expected the seven-column verification plan and at least one AC")
    plan = {}
    for row in rows[2:]:
        if len(row) != len(COLUMNS) or any(not cell or re.fullmatch(r"<[^>]+>", cell)
                                          or "[TBD]" in cell for cell in row):
            raise ValueError(f"Incomplete verification plan row {row[0]}")
        ac, given, expected, method, procedure, capture, owner = row
        if not re.fullmatch(r"AC-[\w.-]+", ac) or ac in plan:
            raise ValueError(f"Invalid or duplicate criterion {ac}")
        if method not in ("test", "qa") or not re.fullmatch(r"[1-9]\d*", owner):
            raise ValueError(f"Invalid method or Bolt for {ac}")
        if method == "test" and not shlex.split(procedure)[0].strip():
            raise ValueError(f"Missing test executable for {ac}")
        plan[ac] = dict(given=given, expected=expected, method=method, procedure=procedure,
                        capture=capture, bolt=int(owner))
    selected = {ac: step for ac, step in plan.items() if bolt is None or step["bolt"] == bolt}
    if not selected:
        raise ValueError(f"No criteria for Bolt {bolt}")
    return selected


def check_approval(text, plan, revision):
    """Check recorded scope before execution. The caller verifies the source."""
    header = re.split(r"^## ", text, maxsplit=1, flags=re.M)[0]

    def fields(name):
        label = re.compile(rf"^[\s>*_+-]*{name}[*_]*\s*:", re.I)
        values = []
        for line in header.splitlines():
            if label.match(line):
                prefix = f"- **{name}:** "
                if not line.startswith(prefix):
                    raise ValueError(f"Ambiguous {name} field, use {prefix!r}")
                values.append(line[len(prefix):].strip())
        return values

    revisions = fields("Revision")
    if len(revisions) != 1 or not re.fullmatch(r"[1-9][0-9]*", revisions[0]):
        raise ValueError("Expected one numeric Revision in the spec header")
    current = revisions[0]
    if revision is not None and str(revision) != current:
        raise ValueError("Requested revision differs from the current spec")
    statuses = fields("Status")
    if len(statuses) != 1 or statuses[0] not in (
            "Approved", "In-Progress (Multi-Bolt)", "Shipped (Pending Merge)", "Shipped"):
        raise ValueError("Expected one approved or in-progress delivery status")
    scopes = set()
    for record in fields("Approval"):
        parts = [s.strip() for s in record.split("|")]
        if len(parts) != 3 or parts[0] != current:
            raise ValueError("Missing or stale approval for the current revision")
        _, scope, source = parts
        if not re.fullmatch(r"all|bolt [1-9][0-9]*", scope) or scope in scopes:
            raise ValueError("Invalid or duplicate approval scope")
        if not source or source.lower() in ("pending", "tbd", "[tbd]") or source.startswith("<"):
            raise ValueError("Missing approval source")
        scopes.add(scope)
    needed = {f"bolt {step['bolt']}" for step in plan.values()}
    if "all" not in scopes and not needed <= scopes:
        raise ValueError("Approval does not cover every selected Bolt")


def execute(plan, commands, timeout):
    # Markdown is data. Only explicit caller arguments can reach subprocess.
    expected = {step["procedure"] for step in plan.values() if step["method"] == "test"}
    if set(commands) != expected:
        raise ValueError("Supply each distinct in-scope test command with --run, and no others")
    tasks = {command: shlex.split(command) for command in commands}
    exits = {}
    for command, args in tasks.items():
        print(f"Running {command}", file=sys.stderr, flush=True)
        run = subprocess.run(args, stdout=sys.stderr, timeout=timeout, check=False)
        exits[command] = run.returncode
        print(f"Exit {run.returncode}", file=sys.stderr)
    return exits


def prepare(spec, snapshot, bolt, plan, exits):
    checks = {name: {"result": "BLOCKED", "detail": ""}
              for name in sorted(REQUIRED | CONDITIONAL)}
    for ac, step in plan.items():
        entry = {**step, "result": "BLOCKED", "detail": "", "artifact": ""}
        if step["method"] == "test":
            entry["exit"] = exits.get(step["procedure"])
            if entry["exit"] not in (None, 0):
                entry["result"] = "FAIL"
        checks[ac] = entry
    return {"snapshot": snapshot, "spec_sha256": hashlib.sha256(spec.encode()).hexdigest(),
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
        if not isinstance(entry["artifact"], str) or not entry["artifact"].strip():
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("snapshot", nargs="?", help="Omit to fingerprint the current Git checkout")
    parser.add_argument("--bolt", type=int, help="Limit review to this Bolt, default all ACs")
    parser.add_argument("--revision", type=int, help="Require this approved revision")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--draft", action="store_true", help="Inspect the plan only, without approval or execution")
    mode.add_argument("--run", action="append", help="Explicit trusted test command, repeat for each")
    mode.add_argument("--evidence", type=Path, help="Validate completed evidence")
    parser.add_argument("--receipt", type=Path, help="Also require a matching PASS receipt")
    parser.add_argument("--timeout", type=int, default=300, help="Seconds per test command")
    args = parser.parse_args()
    if args.receipt and not args.evidence:
        parser.error("--receipt requires --evidence")
    if (args.snapshot is not None and not args.snapshot.strip()) or args.timeout <= 0:
        parser.error("Expected a snapshot and positive timeout")
    try:
        spec = args.spec.read_text(encoding="utf-8")
        plan = read_plan(spec, args.bolt)
        if args.draft:
            if args.revision is not None:
                raise ValueError("Draft inspection cannot verify a revision")
            print(json.dumps(plan, indent=2, ensure_ascii=False))
            return 0
        check_approval(spec, plan, args.revision)
        snapshot = resolve_snapshot(args.snapshot)
        exits = execute(plan, args.run, args.timeout) if args.run else {}
        if args.run and resolve_snapshot(args.snapshot) != snapshot:
            raise ValueError("Checkout changed during the planned tests")
        template = prepare(spec, snapshot, args.bolt, plan, exits)
        if not args.evidence:
            print(json.dumps(template, indent=2, ensure_ascii=False))
            print("Evidence prepared. Record observations and validate before review.", file=sys.stderr)
            return int(any(exits.values()))
        data = json.loads(args.evidence.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
        errors = validate(data, template, plan)
        if args.receipt:
            errors.extend(check(args.receipt.read_text(encoding="utf-8"), snapshot, plan))
        if resolve_snapshot(args.snapshot) != snapshot:
            raise ValueError("Checkout changed during evidence validation")
        if errors:
            parser.exit(1, "\n".join(errors) + "\n")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"BLOCKED — {exc}\n")
    print("Plan and receipt agree. Inspect citations." if args.receipt else
          "Evidence complete. Independent review still required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

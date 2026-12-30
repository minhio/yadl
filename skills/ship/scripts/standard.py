"""Prepare, verify and finish one local change. Confirm each gate after reading it.

Ordinary sequence: prepare (start fields, optional base), confirm (inspection),
verify (literal gate, returns a checked report), confirm (inspection), finish (review). Supply JSON on
stdin. Only the packet field of the second confirmation goes to the reader.
For prepare and start, include branch and snapshot from inspect_change.py --discover.
For required test chronology, declare before at prepare and use gate at focus
in place of the direct test run. Recovery uses the same private record.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import delivery
import handoff
import inspect_change
import review_snapshot as snapshot
from check_review import details, require, text


def parse(raw):
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=snapshot.unique)
    json.dumps(value, allow_nan=False, ensure_ascii=False).encode()
    return value


def fields(data, names, extra=()):
    require(isinstance(data, dict) and set(data) == set(names.split()).union(extra),
            f"Expected fields: {names} {' '.join(extra)}")
    details(data, names.split())
    require(all(not re.fullmatch(r"<[^>]+>|…|\.\.\.", data[k]) for k in names.split()), "Replace example values")


def identity(name):
    return dict(version="standard-v1", id=name, project=handoff.project_key(),
                cwd=os.getcwd(), branch=inspect_change.current_branch())


def commands(gate):
    require(isinstance(gate, list) and gate, "Supply the complete gate as argument arrays")
    for cmd in gate:
        require(isinstance(cmd, list) and cmd and all(isinstance(s, str) and "\0" not in s for s in cmd)
                and cmd[0].strip(), "Expected a literal command and arguments")


def check_runs(gate, runs):
    require(isinstance(runs, list) and 0 < len(runs) <= len(gate), "Missing gate results")
    for i, run in enumerate(runs):
        fields(run, "", ("command", "exit", "confirmed", "log"))
        require(run["command"] == gate[i] and type(run["exit"]) is int
                and run["confirmed"] is True and isinstance(run["log"], str),
                "Unconfirmed or substituted command")
        if run["exit"]:
            require(i == len(runs) - 1, "Execution continued after a failure")
            return False
    require(len(runs) == len(gate), "Partial gate")
    return True


def unittest_args(run):
    """Return arguments after Python selects unittest, or None for other runners."""
    args = iter(run["command"])
    program = next(args)
    # Unwrap simple launchers at the command boundary. A path in the test
    # arguments (e.g. pytest tests/python) never selects the interpreter.
    if Path(program).name == "env":
        program = next(args, "")
        while program.startswith("-") or "=" in program:
            if program in ("-u", "--unset", "-C", "--chdir"):
                next(args, None)
            program = next(args, "")
    if Path(program).name in ("poetry", "uv", "pipenv", "pdm") and next(args, None) == "run":
        program = next(args, "")
    if program != sys.executable and not re.fullmatch(
            r"(?:python|pypy|py)(?:\d+(?:\.\d+)*)?t?(?:-dbg|_?d)?(?:\.exe)?", Path(program).name, re.I):
        return None
    for arg in args:
        if not arg.startswith("-") or arg in ("-", "--"):
            return None  # Script or stdin, followed by application arguments.
        if arg == "--check-hash-based-pycs":
            next(args, None)
            continue
        # -m, -c, -W and -X consume attached or separate values, even in -Bm.
        option = re.fullmatch(r"-[bBdEiIOPqRsSuvx]*([mcWX])(.*)", arg)
        if option:
            value = option[2] or next(args, None)
            if option[1] in ("m", "c"):
                return list(args) if option[1] == "m" and value in ("unittest", "unittest.__main__") else None
    return None


def verbose_unittest(args):
    # unittest uses the last verbosity flag, including in short option groups.
    verbose = False
    for arg in args:
        if arg == "--":
            break
        if arg.startswith("--v") and "--verbose".startswith(arg):
            verbose = True
        elif arg.startswith("--q") and "--quiet".startswith(arg):
            verbose = False
        elif flags := re.match(r"-([bfvcq]+)", arg):
            for flag in flags[1]:
                if flag in "vq":
                    verbose = flag == "v"
    return verbose


def unittest_summary(log):
    """Require one standalone result and retain the verbose output preceding it."""
    log = log.replace("\r\n", "\n")
    # Buffered diagnostics start a new line. Flushed ones can follow a test
    # name. In either position only a complete outcome counts as a result.
    summaries = list(re.finditer(
        r"(?m)\bRan ([0-9]+) tests? in [0-9]+(?:\.[0-9]+)?s[ \t]*\n\s*"
        r"((?:OK|FAILED|NO TESTS RAN)(?: \([^\n]*\))?)[ \t]*$", log))
    if len(summaries) != 1:
        return None
    result, = summaries
    if result.start() and log[result.start() - 1] != "\n":
        return None
    return int(result[1]), result[2], log[:result.start()]


def unittest_passes(ran, skipped, output, args):
    # unittest includes skipped class/module fixtures in skipped but not in
    # testsRun. Only adjust the count when the verbose results reconcile both.
    if not skipped or not verbose_unittest(args):
        return ran - skipped
    label = re.compile(r"(\S+) \([^)]+\)")
    fixtures = {"setUpClass", "tearDownClass", "setUpModule", "tearDownModule"}
    started = passed = method_skips = fixture_skips = 0
    pending = None
    previous = ""
    for line in output.splitlines():
        prefix, separator, status = line.partition(" ... ")
        # A description can move the separator to the next line. A complete
        # named record always takes precedence over a possible description.
        if separator and (name := label.fullmatch(prefix) or label.fullmatch(previous)):
            pending = name[1]
            started += 1
        else:
            status = line  # Flushed diagnostics can separate a test from its outcome.
        previous = line
        if pending and status == "ok":
            passed += 1
            pending = None
        elif pending and status.startswith("skipped "):
            if pending in fixtures:
                fixture_skips += 1
            else:
                method_skips += 1
            pending = None
    if not fixture_skips:
        return ran - skipped
    require(started == passed + skipped and passed + method_skips == ran and method_skips + fixture_skips == skipped,
            "Inconsistent verbose unittest results")
    return passed


def passing_tests(runs):
    tests = 0
    for run in runs:
        # Check the documented unittest example directly. Other runners need human inspection.
        args = unittest_args(run)
        if args is not None:
            summary = unittest_summary(run["log"])
            require(summary, "Missing or conflicting unittest summaries")
            ran, outcome, output = summary
            ok = re.fullmatch(r"OK(?: \(skipped=([0-9]+)\))?", outcome)
            passed = unittest_passes(ran, int(ok[1] or 0), output, args) if ok else 0
            require(passed > 0, "Missing passing unittest results")
            tests += passed
    return tests


def inspect_results(data, runs, ui):
    fields(data, "evidence", ("passed", "skipped_required", "qa") if ui else ("passed", "skipped_required"))
    require(type(data["passed"]) is int and data["passed"] > 0
            and type(data["skipped_required"]) is int and data["skipped_required"] == 0,
            "Need positive results and no skipped required checks")
    if ui:
        fields(data["qa"], "desktop 375px")
    # A successful supporting check may be silent. It contributes no test evidence.
    visible = [run for run in runs if run["log"].strip()]
    require(visible, "Missing gate output")
    tests = passing_tests(runs)
    if tests and all(unittest_args(run) is not None for run in visible):
        require(data["passed"] == tests, "Passed count differs from gate output")


def before_plan(plan):
    fields(plan, "expect", ("tests",))
    tests = plan["tests"]
    require(plan["expect"] in ("pass", "fail") and isinstance(tests, list) and tests
            and all(map(text, tests)) and len(tests) == len(set(tests)),
            "Declare pass or fail and distinct test files")
    for name in tests:
        path = Path(name)
        require(path.parts and not path.is_absolute() and path.as_posix() == name
                and not {"..", ".git"}.intersection(path.parts), "Expected project-relative test paths")


def before_proof(target, tests, allow_missing):
    """Split a checked inventory without exposing unrelated paths to the reader."""
    inventory = {}
    require(snapshot.working_snapshot(inventory=inventory) == target["snapshot"]
            and snapshot.inventory_digest(inventory) == target["inventory_sha256"],
            "Checkout changed while recording test evidence")
    selected = {name: inventory["paths"].pop(name, None) for name in tests}
    if not allow_missing:
        for name, value in selected.items():
            require(value and value != "deleted" and not Path(name).is_symlink() and Path(name).is_file(),
                    f"Expected a visible regular test file: {name}")
    # Keep the entire index in the comparison, even for declared tests.
    return dict(tests=snapshot.inventory_digest(selected), other=snapshot.inventory_digest(inventory))


def observed_before(run, expect):
    """Screen the result. The coordinator still checks the actual tests and cause."""
    if not run["log"].strip():
        return False
    if expect == "pass":
        try:
            passing_tests([run])
        except ValueError:
            return False
        return run["exit"] == 0
    # A section has two separators and an optional short description. Match
    # any test label (including subtests), but never swallow the next opening
    # separator as the end of an unterminated diagnostic.
    log = run["log"]
    sections = re.finditer(r"(?m)(?<![=])={4,}\r?\n(?:ERROR|FAIL): ([^\r\n]+)(?<!====)\r?\n"
                           r"(?:[^\r\n]*\r?\n)?-{4,}\r?$", log)
    for index, section in enumerate(sections):
        # Only the first separator can follow an unterminated quiet-mode
        # diagnostic. A later prefix such as "AssertionError: " quotes output.
        if index and log[section.start() - 1] != "\n":
            continue
        if re.search(r" \(unittest\.loader\._FailedTest\..+\)$", section[1]):
            return False
    if unittest_args(run) is None:
        return run["exit"] > 0
    summary = unittest_summary(run["log"])
    return (run["exit"] == 1 and summary is not None and summary[0] > 0
            and summary[1].startswith(("FAILED (failures=", "FAILED (errors=")))


class Record:
    """Replay every transition, deriving the allowance and decision from actual history."""

    def __init__(self, binding):
        self.binding = binding
        self.phase = "start"
        self.used = False
        self.baseline_check = self.before_check = self.candidate_check = None
        self.readers = set()
        self.builders = set()

    @property
    def needs_focus(self):
        return not self.baseline and "before" in self.start and self.before_check is None

    def needs_proof(self, step):
        return ((step == "gate" and "before" in self.start)
                or (step == "save" and self.needs_focus))

    def check_proof(self, proof):
        fields(proof, "other tests")
        require(all(re.fullmatch(r"[0-9a-f]{64}", value) for value in proof.values()),
                "Invalid test inventory digest")
        self.proof = proof
        if self.needs_focus:
            require(proof["other"] == self.baseline_check["non_test_inventory"],
                    "Only declared working test files may change before the focused check")
        elif not self.baseline:
            require(proof["tests"] == self.before_check["test_inventory"],
                    "Focused tests changed")

    def capture(self, target):
        delivery.check_base(target, self.start["base"])
        require(set(target) == {"kind", "against", "base", "tip", "head", "inventory_sha256",
                                "snapshot", "files"} and isinstance(target["files"], list)
                and all(isinstance(p, str) and p for p in target["files"]) and text(target["snapshot"])
                and text(target["inventory_sha256"]), "Incomplete working inventory")
        self.target = target

    def apply(self, event):
        action, data = event["action"], event["data"]
        keys = {"action", "data"}
        if action in ("start", "save", "gate"):
            keys.add("target")
        if action == "start":
            keys.add("binding")
        if self.needs_proof(action):
            keys.add("proof")
            self.check_proof(event["proof"])
        require(set(event) == keys, "Unexpected checkpoint fields")
        phase = self.phase
        if action == "start":
            require(phase == "start" and event["binding"] == self.binding, "Wrong checkout, branch or record")
            extra = ["request", "gate", "base", "ui"]
            if "before" in data:
                extra.append("before")
                before_plan(data["before"])
            fields(data, "authority contract builder", extra)
            require(text(data["request"].strip()), "Missing original request")
            commands(data["gate"])
            require(type(data["ui"]) is bool, "Specify whether live UI checks apply")
            self.start = data
            self.builders.add(data["builder"])
            self.capture(event["target"])
            self.original = self.target
            self.baseline = True
            self.phase = "baseline"
        elif action == "save":
            require(phase in ("focus", "build", "repair"), "Only checkpoint authorized work in progress")
            fields(data, "builder progress")
            require(data["builder"] not in self.readers, "A reader cannot take over the build")
            self.builders.add(data["builder"])
            self.capture(event["target"])
        elif action == "gate":
            require(phase in ("baseline", "focus", "build", "repair", "retry-gate"), "Gate outside approved step")
            if phase == "retry-gate":
                require(event["target"] == self.target and data == self.gate,
                        "Retry requires the identical target and commands")
            commands(data)
            if self.needs_focus:
                require(len(data) == 1, "Supply one focused command")
            else:
                require(data == self.start["gate"], "Gate differs from the original command list")
            self.gate = data
            self.capture(event["target"])
            if self.baseline:
                require(self.target == self.original, "Baseline changed")
            elif not self.needs_focus:
                require(self.target["files"] and self.target != self.original, "No candidate change")
                if self.used:
                    require(self.target != self.rejected, "Repair did not change the rejected target")
            self.phase = "running"
        elif action == "retry":
            require(phase in ("running", "blocked"), "Only an interrupted gate or blocked reader may retry")
            fields(data, "resolution")
            self.phase = "retry-gate" if phase == "running" else "review"
        elif action == "results":
            require(phase == "running", "Missing gate start")
            self.runs = data
            passed = check_runs(self.gate, data)
            if self.needs_focus:
                plan = self.start["before"]
                if observed_before(data[0], plan["expect"]):
                    self.before_check = dict(target=self.target, runs=data, **plan,
                                             non_test_inventory=self.proof["other"],
                                             test_inventory=self.proof["tests"])
                    self.phase = "build"
                else:
                    self.phase = "focus"
            elif passed:
                self.phase = "inspect"
            else:
                self.phase = "baseline-failed" if self.baseline else "rejected"
        elif action == "inspect":
            if phase == "baseline-failed":
                fields(data, "reproduced_bug")
                failed = self.runs[-1]
                require(len(self.runs) == len(self.start["gate"]) and observed_before(failed, "fail"),
                        "Only a fully observed baseline bug may proceed")
                passing_tests(self.runs[:-1])
            else:
                require(phase == "inspect", "No successful gate to inspect")
                inspect_results(data, self.runs, self.start["ui"] and not self.baseline)
            # Retain only inspected gates for reader dispatch. A repair can leave
            # several rejected candidates between the baseline and this target.
            check = dict(target=self.target, runs=self.runs)
            if "before" in self.start:
                if self.baseline:
                    check["non_test_inventory"] = self.proof["other"]
                else:
                    check["test_inventory"] = self.proof["tests"]
            if self.baseline:
                self.baseline_check = dict(check, reproduced_bug=phase == "baseline-failed")
            else:
                self.candidate_check = check
                if self.start["ui"]:
                    check["qa"] = data["qa"]
            self.phase = "build" if self.baseline else "review"
            self.baseline = False
            if self.needs_focus:
                self.phase = "focus"
        elif action == "review":
            require(phase == "review", "Need inspected candidate results")
            fields(data, "reader access snapshot inspection", ("reply", "open", "deferred"))
            reader = data["reader"]
            require(reader not in self.builders | self.readers and data["access"] == "read-only",
                    "Need a fresh independent read-only reader")
            require(data["snapshot"] == self.target["snapshot"], "Wrong review snapshot")
            verdict, _, body = data["reply"].partition("\n")
            verdict = verdict.removesuffix("\r")
            require(verdict in ("CLEAR", "REPAIR", "BLOCKED") and text(body.strip())
                    and not re.fullmatch(r"<[^>]+>|…|\.\.\.", body.strip()), "Incomplete reader reply")
            require(isinstance(data["open"], list) and all(map(text, data["open"]))
                    and bool(data["open"]) == (verdict != "CLEAR"), "Unresolved work or missing findings")
            require(isinstance(data["deferred"], list), "Expected inherited hazards")
            for row in data["deferred"]:
                fields(row, "location trigger impact mitigation revisit", ("inherited",))
                require(row["inherited"] is True, "Cannot defer a new defect")
            self.readers.add(reader)
            self.phase = {"CLEAR": "ready", "REPAIR": "rejected", "BLOCKED": "blocked"}[verdict]
        elif action == "reserve":
            require(not self.used and not self.baseline and phase in ("rejected", "inspect", "review"),
                    "No bounded repair available")
            fields(data, "reason")
            self.used = True
            self.rejected = self.target
            self.phase = "repair"
        elif action == "stop":
            require(phase != "stopped", "Already stopped")
            fields(data, "reason")
            self.phase = "stopped"
        else:
            raise ValueError("Unknown checkpoint")
        if self.used and self.phase == "rejected":
            self.phase = "exhausted"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    handoff.private(path, file=True)
    raw = path.read_bytes()
    require(raw.endswith(b"\n"), "Incomplete save. Preserve the record")
    return raw


def append(path, previous, event):
    # Apply the same UTF-8 constraint as replay before touching the record.
    line = json.dumps(event, sort_keys=True, allow_nan=False, ensure_ascii=False).encode() + b"\n"
    if previous:
        require(read(path) == previous, "Concurrent change to evidence")
    flags = os.O_WRONLY | os.O_NOFOLLOW | (os.O_APPEND if previous else os.O_CREAT | os.O_EXCL)
    with os.fdopen(os.open(path, flags, 0o600), "ab") as out:
        out.write(line)
        out.flush()
        os.fsync(out.fileno())
    handoff.sync_directory(path.parent)
    raw = read(path)
    require(raw == previous + line, "Unexpected stored bytes")
    return raw


def reader_packet(state, root):
    """Build the reader's view from validated history, never the session record."""
    require(state.phase == "review" and state.baseline_check and state.candidate_check
            and state.candidate_check["target"] == state.target, "Need an inspected candidate")
    target = state.target
    args = ["--against", target["base"]] if target["base"] else ["--unborn"]
    args += ["--snapshot", target["snapshot"], "--inventory", target["inventory_sha256"]]
    scripts = Path(__file__).resolve().parent
    refs = scripts.parent / "references"
    inspector = scripts / "inspect_change.py"
    require(inspector.is_file(), "Missing installed inspection helper")
    packet = dict(request=state.start["request"], contract=state.start["contract"],
                  baseline=state.baseline_check, candidate=state.candidate_check,
                  brief=(refs / "reader-brief.md").read_text(encoding="utf-8"),
                  guide=(refs / "inspection.md").read_text(encoding="utf-8"),
                  rule_paths=inspect_change.rule_paths(),
                  inspection=[sys.executable, "-I", "-B", str(inspector), *args])
    if state.before_check:
        packet["before"] = state.before_check
    # Legacy requests may contain private coordinator instructions. Do not send
    # those to a reader or silently rewrite the original request or gate logs.
    private = [str(root)]
    if root.is_relative_to(Path.home()):
        suffix = root.relative_to(Path.home())
        private.extend(str(Path(alias) / suffix) for alias in ("~", "$HOME", "${HOME}"))
    encoded = json.dumps(packet)
    require(not any(json.dumps(name)[1:-1] in encoded for name in private),
            "Private store path in reader inputs. Withhold the packet")
    return packet


ORDINARY = {"prepare": "start", "verify": "gate", "confirm": "inspect", "finish": "review"}
READ_ONLY = ("resume", "packet", "check")


def operate(args, path, binding, data):
    state = Record(binding)
    action = ORDINARY.get(args.action, args.action)
    raw = b""
    if action != "start":
        raw = read(path)
        require(digest(raw) == args.pin, "Missing, stale or changed evidence digest")
        for line in raw.splitlines():
            state.apply(parse(line))
        if args.action == "finish" and "report" in data:
            report = data.pop("report")
            require(args.session_fd is not None and "snapshot" not in data and isinstance(report, str)
                    and report.encode("utf-8") == inspect_change.checked_report(state.target),
                    "Reader inspection differs from the complete checked report")
            # checked_report confirms the entire target. Only bind after exact comparison.
            data["snapshot"] = state.target["snapshot"]
        elif action not in ("save", "gate") or state.phase not in ("focus", "build", "repair"):
            snapshot.confirm(state.target)

    def check_identity():
        # Branch names are separate from the working snapshot at an existing HEAD.
        require(identity(args.id) == binding, "Project or branch changed")

    def record(step, value):
        nonlocal raw
        event = dict(action=step, data=value)
        if step == "start":
            event["binding"] = binding
            base = value["base"]
            require(base is None or re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", base), "Expected full HEAD or null")
        else:
            base = state.start["base"]
        if step in ("start", "save", "gate"):
            event["target"] = snapshot.capture(against=base)
        if step == "start":
            # Compare before the first command. The v1 record already stores both
            # values in the binding and target, so keep the input checks out of replay.
            require("branch" in value and value["branch"] == binding["branch"]
                    and value.get("snapshot") == event["target"]["snapshot"],
                    "Missing or stale discovery. Reinspect the branch and checkout")
            del value["branch"], value["snapshot"]
        if state.needs_proof(step):
            event["proof"] = before_proof(event["target"], state.start["before"]["tests"],
                                          allow_missing=state.baseline or step == "save")
        state.apply(event)
        check_identity()
        raw = append(path, raw, event)

    if args.action == "prepare":
        if "base" not in data:
            data["base"] = inspect_change.current_head()
        record("start", data)
        # If execution is interrupted, even the first checkpoint is recoverable.
        print("Start receipt", args.id, path, digest(raw), file=sys.stderr, flush=True)
        action, data = "gate", data["gate"]
    if args.action == "verify":
        require(not state.baseline and not state.needs_focus, "Complete baseline and required focused evidence")
    if action == "check":
        require(state.phase == "ready", f"Cannot hand off at {state.phase}")
    elif action not in READ_ONLY:
        if action == "review":
            # A retained confirmation receipt cannot bypass a withheld packet.
            reader_packet(state, args.root)
        record(action, data)
        if action == "gate":
            print(f"Gate reservation {digest(raw)}", file=sys.stderr, flush=True)
            runs = []
            for command in data:  # Explicit input only. Never execute stored commands.
                run = dict(command=command)
                log = delivery.run_check(command, state.target, subprocess.PIPE, run, check_identity=check_identity)
                run.update(confirmed=True, log=log.decode("utf-8"))
                if args.action == "gate" and not state.needs_focus:
                    sys.stderr.buffer.write(log)
                runs.append(run)
                if run["exit"]:
                    break
            record("results", runs)

    result = dict(locator=str(path), sha256=digest(raw), phase=state.phase, repairs_used=int(state.used),
                  snapshot=state.target["snapshot"], base=state.start["base"])
    if args.action in ORDINARY:
        result["id"] = args.id
        if action == "gate":
            result.update(runs=state.runs, files=state.target["files"])
    if args.action == "gate" and state.phase in ("focus", "build"):
        result.update(runs=state.runs, files=state.target["files"])
    if args.action == "verify" and state.phase == "inspect":
        # Results are already durable. Preserve their pin if rendering fails.
        print("Results receipt", result["sha256"], file=sys.stderr, flush=True)
        result["report"] = inspect_change.checked_report(state.target).decode("utf-8")
    if args.action == "packet" or (args.action == "confirm" and state.phase == "review"):
        if args.action == "confirm":
            print("Inspection receipt", result["sha256"], file=sys.stderr, flush=True)
        result["packet"] = reader_packet(state, args.root)
        snapshot.confirm(state.target)
    if action == "check":
        result["decision"] = "local handoff"
    require(identity(args.id) == binding and read(path) == raw, "Checkout or evidence changed")
    return result


def session_input(args, data):
    """Merge only host-observed fields from a separate trusted, private channel."""
    require(args.action in ORDINARY and args.pin is None and args.session_fd > 2,
            "Use a separate session descriptor for ordinary operations, without a pin argument")
    with os.fdopen(args.session_fd, "rb") as source:
        supplied = parse(source.read())
    require(isinstance(supplied, dict), "Expected session fields")
    if args.action != "prepare":
        require(args.id == "-", "Use the retained task ID from the session")
        args.id = supplied.pop("id")
        args.pin = supplied.pop("sha256")
    expected = {"prepare": {"request", "builder"},
                "finish": {"reader", "access", "snapshot", "reply"}}.get(args.action, set())
    if args.action == "finish" and "report" in supplied:
        expected = {"reader", "access", "report", "reply"}
    require(set(supplied) == expected, "Unexpected or missing session fields")
    if expected:
        require(isinstance(data, dict) and expected.isdisjoint(data), "Conflicting session inputs")
        data.update(supplied)


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("id", help="Task ID or - for a generated ID on prepare")
    cli.add_argument("action", choices=[*ORDINARY, *READ_ONLY, "start", "gate", "inspect", "save",
                                        "review", "reserve", "retry", "stop"])
    cli.add_argument("pin", nargs="?", help="Latest independently retained digest after start or prepare")
    cli.add_argument("--root", type=Path, action=snapshot.SelectOnce, help="Owner-supplied durable store")
    cli.add_argument("--session-fd", type=int, action=snapshot.SelectOnce,
                     help="Optional private host descriptor for captured identities, text and retained pins")
    args = cli.parse_args()
    starting = args.action in ("start", "prepare")
    if args.session_fd is None:
        require((args.pin is None) == starting, "Supply the latest digest after start or prepare")
    writing = args.action not in READ_ONLY
    data = parse(sys.stdin.buffer.read()) if writing else None
    if args.session_fd is not None:
        session_input(args, data)
    if args.action == "prepare" and args.id == "-":
        args.id = secrets.token_hex(8)
    handoff.label(args.id)
    original_mask = os.umask(0o077)
    if args.root is None:
        args.root = Path.home() / ".yadl" / "standard"
    _, parent = handoff.storage(args.root, "records", starting)
    folder = parent / args.id
    if starting:
        folder.mkdir(mode=0o700)  # Never reuse even an incomplete record ID.
        handoff.sync_directory(parent)
    handoff.private(folder)
    import fcntl
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, (fcntl.LOCK_EX if writing else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        os.umask(original_mask)
        result = operate(args, folder / "record.jsonl", identity(args.id), data)
    finally:
        os.close(fd)

    if args.action == "finish" and result["phase"] == "ready":
        # Release the writer lock and retain the review pin even if check fails.
        print("Review receipt", result["sha256"], file=sys.stderr, flush=True)
        return subprocess.call([sys.executable, "-I", "-B", __file__, args.id, "check",
                                result["sha256"], "--root", args.root], stdin=subprocess.DEVNULL)
    print(json.dumps(result))
    return int((args.action == "gate" and result["phase"] == "focus")
               or result["phase"] in ("running", "baseline-failed", "rejected", "blocked", "stopped", "exhausted"))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, KeyError, TypeError, ValueError, AttributeError, RecursionError,
            subprocess.CalledProcessError) as error:
        sys.exit(f"BLOCKED: {error}. Preserve existing work and evidence.")

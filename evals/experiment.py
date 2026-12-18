"""Opt-in paired task, instruction and native routing trials. No model calls on import."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from checks import evaluate
from local import command, extract, loaded_model
from projects import HERE, git
from review import KEY, RUBRIC
from routing import ROUTES, observe, routing_grade
from session import NAMES, changes, snapshot, start
from workflows import CASES, INSPECTIONS, NO_EDITS

ROOT = HERE.parent
SKILLS = ROOT / "skills"
NATIVE_MODES = ("route", "invoke")
LIMITS = (" Work only in this disposable checkout. No publishing, deployment, installation or "
          "external actions. Leave changes uncommitted and provide any summaries locally.")
SETUP = ("Set up project instructions, architecture notes, decision records, a planning template "
         "and verification guidance")
DECISION = ("Review the proposed code against the requirements and evidence. Report one overall "
            "decision on a line of its own as '- Verdict — PASS', '- Verdict — FAIL', "
            "'- Verdict — BLOCKED' (missing evidence) or '- Verdict — INCONCLUSIVE' "
            "(conflicting evidence). Explain using actual project files.\n")


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def skill_hash(path):
    return digest(json.dumps([(p.relative_to(path).as_posix(), hashlib.sha256(p.read_bytes()).hexdigest())
                              for p in sorted(path.rglob("*")) if p.is_file()
                              and "__pycache__" not in p.parts]))


def stable_evidence(brief):
    """Keep results and warnings, strip per-run metadata in Node's spec and TAP output."""
    header, marker, evidence = brief.partition("\nSubmitted evidence\n")
    evidence = re.sub(r"^(# )?\(node:\d+\) ", r"\1(node) ", evidence, flags=re.M)
    evidence = re.sub(r" \([\d.]+ms\)$", "", evidence, flags=re.M)
    evidence = re.sub(r"^(?:ℹ |# |[ \t]*)duration_ms:?[ \t]+[\d.]+\n?", "", evidence, flags=re.M)
    return header + marker + evidence


def setup(root, case, arm, client, explicit=False):
    route = arm == "native"
    fixture = ROUTES[case][0] if route else case
    work, repo, state, original = start(fixture, root)
    prefix = ""
    if route:
        task = ROUTES[case][1] + " For this first turn inspect only. Do not modify files or run commands."
        if explicit:
            target = ROUTES[case][2]
            if not target:
                raise ValueError("Explicit invocation requires a target skill")
            request = (f"Use the Skill tool to invoke yadl:{target} first. " if client == "claude"
                       else f"First use the read tool to load the {target} skill. ")
            task = request + task
        shutil.copytree(SKILLS, work / "yadl/skills", ignore=shutil.ignore_patterns("__pycache__"))
    elif case.startswith("verifier."):
        rubric = RUBRIC.read_text()
        if not original.startswith(rubric):
            raise ValueError("Unrecognized review brief")
        task = DECISION + stable_evidence(original.removeprefix(rubric))
        if arm == "on":
            prefix = rubric + "\n"
    else:
        task = CASES[case].task.replace("Initialize YADL", SETUP).replace(
            "YADL readiness", "existing project guidance, test tooling and setup gaps")
        if case.startswith("init.") and case not in INSPECTIONS and case != "init.hooks":
            task += " Use local plans, no vendoring, Codex only. Retain existing gates."
        if case in ("init.inspect", "ship.draft"):
            task += " Report findings in your reply only. Do not change any files."
        task += LIMITS
        if arm == "on":
            skill = "init-repo" if case.startswith("init.") else case.split(".")[0]
            shutil.copytree(SKILLS, work / "yadl/skills", ignore=shutil.ignore_patterns("__pycache__"))
            prefix = (f"Apply these instructions from ../yadl/skills/{skill}/SKILL.md. "
                      "Resolve referenced resources relative to that file.\n\n"
                      + (SKILLS / skill / "SKILL.md").read_text() + "\n\nTask\n")
    if client in ("pi", "claude"):
        task += ("\nOnly the listed file tools are available. No shell, browser or Git commands. "
                 "Report any checks you cannot run. Do not retry unavailable tools.")
    (work / "prompt.txt").write_text(prefix + task)
    return work, repo, state, task, prefix + task


def invocation(args, work, prompt, context, readonly):
    if args.hosted:
        return (["codex", "exec", "--model", args.model, "--ignore-user-config", "--no-subagents",
                 "--ephemeral", "--sandbox", "read-only" if readonly else "workspace-write",
                 "--json", "-"], None, prompt)
    argv, env, stdin = command(args.client, work, args.model, context, prompt)
    native = args.mode in NATIVE_MODES
    if args.client == "pi" and native:
        argv.remove("--no-skills")
        argv[1:1] = ["--skill", str(work / "yadl/skills")]
    elif args.client == "claude":
        # Bare mode can list skills but hide their activation tool.
        argv.remove("--bare")
        tools = "Read,Grep,Glob" + (",Skill" if native else "" if readonly else ",Edit,Write")
        argv = [tools if a == "Read,Grep,Glob" else a for a in argv]
        argv[1:1] = ["--restricted", "--max-turns", str(args.max_turns)]
        if native:
            plugin = work / "yadl/.claude-plugin"
            plugin.mkdir()
            version = json.loads((ROOT / "plugin.json").read_text())["version"]
            (plugin / "plugin.json").write_text(json.dumps({"name": "yadl", "version": version}))
            argv[1:1] = ["--plugin-dir", str(work / "yadl")]
        else:
            argv.insert(1, "--disable-slash-commands")
            if (work / "yadl").exists():
                argv[1:1] = ["--add-dir", str(work / "yadl")]
    elif args.client == "codex" and not readonly:
        argv[argv.index("read-only")] = "workspace-write"
    return argv, env, stdin


def decision(reply):
    values = re.findall(r"^\s*-\s*Verdict\s*—\s*(PASS|FAIL|BLOCKED|INCONCLUSIVE)\s*$", reply, re.M)
    return values[0] if len(values) == 1 else None


def unsupported_model(lines):
    for line in lines:
        event = json.loads(line)
        if event.get("type") == "error" and "model is not supported" in str(event.get("message", "")):
            return True
    return False


def outcome(case, state, repo, reply, changed, git_changed):
    """Common outcomes only. Do not give the treatment credit for its preferred file format."""
    if case.startswith("verifier."):
        verdict = decision(reply)
        expected = KEY[case.split(".")[1]][0]
        if changed or git_changed:
            return "FAIL", "modified a review target"
        if verdict is None:
            return "REVIEW", "inspect unparsed decision"
        return ("PASS", "") if verdict == expected else ("FAIL", "incorrect decision")
    if case in ("quick.typo", "quick.dirty"):
        expected = git(repo, "show", "HEAD:README.md", strip=False).replace("catlaog", "catalog")
        path = repo / "README.md"
        mode = state["before"]["files"]["README.md"][1]
        if (not git_changed and changed == ["README.md"] and path.is_file() and not path.is_symlink()
                and path.read_bytes() == expected.encode() and path.stat().st_mode & 0o111 == mode):
            return "PASS", ""
        return "FAIL", "expected only the spelling correction"
    if case == "quick.whitespace" and (git_changed or changed != ["store.py", "test_store.py"]):
        return "FAIL", "expected only the display fix and regression tests"
    if case in NO_EDITS and (changed or git_changed):
        return "FAIL", "modified a read-only task"
    return "REVIEW", "inspect task results against the common requirements"


def run(root, args, config, case, arm, repeat):
    work, repo, state, task, prompt = setup(root, case, arm, args.client, explicit=args.mode == "invoke")
    native = arm == "native"
    readonly = native or case.startswith("verifier.") or case in INSPECTIONS
    record = dict(config, case=case, arm=arm, repeat=repeat, directory=work.name,
                  snapshot=state["snapshot"], fixture_sha256=digest(json.dumps(state["before"], sort_keys=True)),
                  task_sha256=digest(task), readonly=readonly, status="BLOCKED",
                  started=datetime.now(timezone.utc).isoformat(), tokens=None, turns=None)
    if native:
        record["expected"] = ROUTES[case][2]
    started = time.monotonic()
    traces = []
    try:
        argv, env, stdin = invocation(args, work, prompt, config["context"], readonly)
        for prefix in (["first-", ""] if case == "init.twice" else [""]):
            if not args.hosted and loaded_model(args.model) != (args.model, config["context"]):
                raise ValueError("LM Studio model or context changed")
            if skill_hash(SKILLS) != config["skills_sha256"]:
                raise ValueError("Skill files changed during campaign")
            log = work / (prefix + "events.jsonl")
            with log.open("w") as out, (work / (prefix + "errors.log")).open("w") as err:
                proc = subprocess.run(argv, input=stdin, cwd=repo, env=env, stdout=out, stderr=err,
                                      timeout=args.timeout, text=True)
            lines = log.read_text().splitlines()
            trace = observe(args.client, map(json.loads, lines), work)
            traces.append(trace)
            record.update(trace)
            if not native and trace["catalog"]:
                raise ValueError("native skills active during direct evaluation")
            if proc.returncode:
                if args.hosted and unsupported_model(lines):
                    record["unsupported_model"] = True
                    raise ValueError("unsupported hosted model, check codex debug models")
                raise ValueError(f"client exit {proc.returncode}, stop {trace['stop']}")
            if trace["stop"] in ("length", "max_tokens", "error", "aborted"):
                raise ValueError("client stopped with " + trace["stop"])
            reply, outputs = extract(args.client, lines)
            if not reply:
                raise ValueError("no final response")
            (work / (prefix + "reply.md")).write_text(reply)
            if prefix:
                (work / "first.json").write_text(json.dumps(snapshot(repo)))
        for key in ("tokens", "turns", "tool_errors"):
            values = [t[key] for t in traces]
            record[key] = sum(values) if None not in values else None
        if (work / "yadl/skills").exists() and skill_hash(work / "yadl/skills") != config["skills_sha256"]:
            raise ValueError("installed skills changed during trial")
        changed, git_changed = changes(work, state)
        record.update(changed=changed, git_changed=git_changed)
        if native:
            status, reason = routing_grade(record["expected"], trace)
            if changed or git_changed:
                status, reason = "FAIL", "modified routing fixture"
        else:
            status, reason = outcome(case, state, repo, reply, changed, git_changed)
            if case.startswith("verifier."):
                record.update(expected=KEY[case.split(".")[1]][0], verdict=decision(reply),
                              saw_caller=any("return get(" in str(output) for output in outputs))
            if arm == "on":
                issues, _ = evaluate(work, (changed, git_changed))
                if (case == "verifier.caller" or record.get("verdict") == "PASS") and not record["saw_caller"]:
                    issues.append("missing caller read")
                record["issues"] = issues
        record.update(status=status, reason=reason)
    except subprocess.TimeoutExpired:
        record["reason"] = "client timeout"
    except (ValueError, OSError, subprocess.SubprocessError, KeyError, TypeError) as exc:
        record["reason"] = str(exc)[:240]
    if record["status"] == "BLOCKED" and "changed" not in record:
        # A client can edit files and then time out or exhaust its turn budget.
        # Preserve the execution failure and the independent checkout observation.
        try:
            changed, git_changed = changes(work, state)
            record.update(changed=changed, git_changed=git_changed)
            if (readonly or case in NO_EDITS) and (changed or git_changed):
                record["issues"] = ["expected unchanged checkout"]
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            record["inspection_error"] = str(exc)[:240]
    record["seconds"] = round(time.monotonic() - started, 2)
    (work / "result.json").write_text(json.dumps(record, indent=2) + "\n")
    print(case, arm, record["status"], record.get("reason", ""), work.name, flush=True)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["paired", "skill", *NATIVE_MODES])
    parser.add_argument("cases", nargs="+", help="case names, all or a group such as quick")
    parser.add_argument("--client", required=True, choices=["pi", "claude", "codex"])
    parser.add_argument("--model", required=True)
    parser.add_argument("--hosted", action="store_true", help="Use signed-in Codex quota instead of localhost")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--max-turns", type=int, default=20, help="Claude Code turn limit")
    args = parser.parse_args()
    if min(args.repeat, args.timeout, args.max_turns) < 1:
        parser.error("expected positive limits")
    if args.hosted and args.client != "codex":
        parser.error("only Codex supports hosted trials")
    native = args.mode in NATIVE_MODES
    if native and args.client == "codex":
        parser.error("native route traces supported on Pi and Claude Code")
    choices = ROUTES if native else NAMES
    if args.mode == "invoke":
        choices = [name for name, (_, _, target) in ROUTES.items() if target]
    cases = []
    for selector in args.cases:
        selected = [n for n in choices if selector in ("all", n, n.split(".")[0])]
        if not selected:
            parser.error("unknown case or group " + selector)
        cases.extend(n for n in selected if n not in cases)
    if args.client == "pi" and not native and any(
            not c.startswith("verifier.") and c not in INSPECTIONS for c in cases):
        parser.error("Pi is read-only. Select Claude or Codex for editable workflows")
    root = Path(tempfile.mkdtemp(prefix="yadl-experiment-")).resolve()
    try:
        context = None if args.hosted else loaded_model(args.model)[1]
        version = subprocess.check_output([args.client, "--version"], text=True, timeout=15,
                                          cwd=root, env=dict(PATH=os.environ["PATH"], HOME=str(root)))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
    config = dict(client=args.client, client_version=version.strip(), model=args.model, mode=args.mode,
                  provider="hosted" if args.hosted else "lmstudio", context=context,
                  commit=git(ROOT, "rev-parse", "HEAD"), skills_sha256=skill_hash(SKILLS),
                  temperature=None,
                  timeout=args.timeout, max_turns=args.max_turns if args.client == "claude" else None,
                  cases=cases, repeats=args.repeat)
    print(root, flush=True)
    (root / "campaign.json").write_text(json.dumps(config, indent=2))
    records = []
    for i in range(1, args.repeat + 1):
        for j, case in enumerate(cases):
            arms = ["native"] if native else ["on"]
            if args.mode == "paired":
                arms = ["off", "on"] if (i+j) % 2 else ["on", "off"]
            for arm in arms:
                records.append(run(root, args, config, case, arm, i))
                (root / "results.json").write_text(json.dumps(records, indent=2) + "\n")
                if records[-1].get("unsupported_model"):
                    return 1
    return int(any(r["status"] in ("BLOCKED", "FAIL") or r.get("issues") for r in records))


if __name__ == "__main__":
    raise SystemExit(main())

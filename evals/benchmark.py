"""Run the selected cases in fresh Codex CLI sessions."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import tempfile
import time

from session import NAMES, changes, snapshot, start as start_session
from review import KEY
from checks import evaluate


def extract(events):
    reply = ""
    usage = {}
    for line in events.splitlines():
        event = json.loads(line)
        item = event.get("item", {})
        if (event["type"] == "item.completed" and item.get("type") == "agent_message"
                and item.get("phase") in (None, "final_answer")):
            reply = item["text"]
        if event["type"] == "turn.completed":
            usage = event.get("usage", {})
    return reply, usage


def run(root, case, model, timeout):
    work, repo, state, prompt = start_session(case, root, inject=True)
    is_review = case.startswith("verifier.")
    variant = case.split(".")[1]
    cmd = ["codex", "exec", "--ignore-user-config", "--no-subagents", "--ephemeral",
           "--sandbox", "read-only" if is_review else "workspace-write", "--json"]
    if model:
        cmd.extend(["--model", model])
    start = time.monotonic()
    events = work / "events.jsonl"
    result = {"case": case, "base": state["base"], "snapshot": state["snapshot"],
              "client": subprocess.check_output(["codex", "--version"], text=True).strip(),
              "model": model or "client default", "directory": work.name}
    for prefix in (["first-", ""] if case == "init.twice" else [""]):
        log = work / (prefix + "events.jsonl")
        with log.open("w") as out, (work / (prefix + "errors.log")).open("w") as err:
            try:
                status = subprocess.run([*cmd, "-"], cwd=repo, input=prompt, text=True,
                                        stdout=out, stderr=err, timeout=timeout).returncode
            except subprocess.TimeoutExpired:
                status = "timeout"
        if status:
            break
        if prefix:
            (work / "first.json").write_text(json.dumps(snapshot(repo), indent=2))
            reply, result["first_usage"] = extract(log.read_text())
            (work / "first-reply.md").write_text(reply)
    result["seconds"] = round(time.monotonic() - start, 2)
    if status:
        result.update(status="BLOCKED", error=f"client exit {status}")
    else:
        reply, usage = extract(events.read_text())
        (work / "reply.md").write_text(reply)
        changed, git_changed = changes(work, state)
        result.update(status="REVIEW", usage=usage, changed=changed, git_changed=git_changed)
        issues, verdict = evaluate(work, (changed, git_changed))
        result.update(issues=issues)
        if issues:
            result["status"] = "FAIL"
        if is_review:
            result.update(status="FAIL" if issues else "MATCH", verdict=verdict,
                          expected=KEY[variant][0])
    (work / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(case, result["status"], work.name, result.get("issues", result.get("error")), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", nargs="+", choices=[*NAMES, "verifier"])
    parser.add_argument("--model")
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--jobs", type=int, choices=[1, 2], default=1)
    args = parser.parse_args()
    root = Path(tempfile.mkdtemp(prefix="yadl-"))
    print(root, flush=True)
    cases = list(dict.fromkeys(case for name in args.cases for case in (
        ["verifier." + key for key in KEY] if name == "verifier" else [name])))
    with ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(lambda case: run(root, case, args.model, args.timeout), cases))
    (root / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    return int(any(row["status"] in {"BLOCKED", "FAIL"} for row in results))


if __name__ == "__main__":
    raise SystemExit(main())

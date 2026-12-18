"""Run blind read-only verifier trials against a model already loaded in LM Studio."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import subprocess
from subprocess import run as invoke
import tempfile
import time

from checks import evaluate
from review import KEY
from session import start

CLIENTS = ("pi", "claude", "codex", "copilot", "opencode")
URL = "http://127.0.0.1:1234"


def loaded_model(requested):
    connection = HTTPConnection("127.0.0.1", 1234, timeout=5)
    try:
        connection.request("GET", "/api/v1/models")
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"LM Studio returned HTTP {response.status}")
        models = json.load(response)["models"]
    finally:
        connection.close()
    active = {instance["id"]: instance["config"]["context_length"]
              for model in models if model.get("type") == "llm"
              for instance in model["loaded_instances"]}
    if requested is None and len(active) == 1:
        requested = next(iter(active))
    if requested not in active:
        raise ValueError(f"Select a loaded model with --model. Available IDs: {list(active)}")
    return requested, active[requested]


def config(home, filename, data):
    path = home / filename
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data))


def command(client, work, model, context, prompt):
    home = work / "home"
    home.mkdir()
    env = {"HOME": str(home), "PATH": os.environ["PATH"], "NO_PROXY": "127.0.0.1,localhost",
           "XDG_CONFIG_HOME": str(home / ".config"), "XDG_DATA_HOME": str(home / ".local/share"),
           "XDG_CACHE_HOME": str(home / ".cache"), "XDG_STATE_HOME": str(home / ".local/state")}
    if client == "pi":
        config(home, ".pi/agent/models.json", {"providers": {"localtest": {
            "baseUrl": URL + "/v1", "api": "openai-completions", "apiKey": "lm-studio",
            "models": [{"id": model, "contextWindow": context, "maxTokens": 1536}]}}})
        config(home, ".pi/agent/settings.json", {"compaction": {"enabled": False}})
        args = ["--provider", "localtest", "--model", model, "--no-extensions", "--no-session",
                "--no-mcp", "--no-skills", "--tools", "read,grep,find,ls", "--mode", "json", "-p"]
    elif client == "claude":
        env.update(ANTHROPIC_BASE_URL=URL, ANTHROPIC_API_KEY="lm-studio",
                   CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", CLAUDE_CODE_MAX_OUTPUT_TOKENS="1536")
        args = ["--bare", "--model", model, "--strict-mcp-config", "--tools", "Read,Grep,Glob",
                "--allowedTools", "Read,Grep,Glob", "--permission-mode", "dontAsk",
                "--no-session-persistence", "--output-format", "stream-json", "--verbose", "-p"]
    elif client == "codex":
        args = ["exec", "--oss", "--local-provider", "lmstudio", "--model", model,
                "--no-subagents", "--ignore-user-config", "--ephemeral", "--sandbox", "read-only",
                "--json", "-"]
    elif client == "copilot":
        env.update(COPILOT_OFFLINE="true", COPILOT_PROVIDER_BASE_URL=URL + "/v1", COPILOT_MODEL=model,
                   COPILOT_PROVIDER_MAX_PROMPT_TOKENS=str(context), COPILOT_PROVIDER_MAX_OUTPUT_TOKENS="1536")
        args = ["--no-auto-update", "--no-ask-user", "--available-tools=view,grep,glob",
                "--allow-tool=read", "--output-format=json", "-p", prompt]
        prompt = ""
    elif client == "opencode":
        env.update(OPENCODE_DISABLE_AUTOUPDATE="true", OPENCODE_DISABLE_MODELS_FETCH="true")
        name = "lmstudio/" + model
        config(home, ".config/opencode/opencode.json", {"enabled_providers": ["lmstudio"],
               "model": name, "small_model": name, "autoupdate": False})
        rules = "".join(f'  - action: {tool}\n    resource: "*"\n    effect: deny\n'
                        for tool in ("edit", "shell", "task", "webfetch", "websearch"))
        config(home, ".config/opencode/agents/local-review.md",
               "---\ndescription: Local read-only review\nmode: primary\npermissions:\n" + rules +
               "---\nUse only read, glob and grep on files in this checkout. No network or other agents.\n")
        args = ["run", "--standalone", "--agent", "local-review", "--model", name, "--format", "json"]
    else:
        raise ValueError(client)
    return [client, *args], env, prompt


def extract(client, lines):
    reply = ""
    outputs = []
    for line in lines:
        event = json.loads(line)
        kind = event["type"]
        message = event.get("message", {})
        if client == "pi" and kind == "message_end":
            if message["role"] == "assistant":
                reply = "".join(c["text"] for c in message["content"] if c["type"] == "text")
            elif message["role"] == "toolResult" and not message.get("isError"):
                outputs.append(message.get("content", []))
        elif client == "claude":
            if kind == "result" and not event.get("is_error"):
                reply = event.get("result", "")
            elif kind == "user":
                outputs.extend(c.get("content", "") for c in message.get("content", [])
                               if isinstance(c, dict) and c.get("type") == "tool_result"
                               and not c.get("is_error"))
        elif client == "codex" and kind == "item.completed":
            item = event["item"]
            if item["type"] == "agent_message" and item.get("phase") in (None, "final_answer"):
                reply = item["text"]
            elif item["type"] == "command_execution" and item.get("exit_code") == 0:
                outputs.append(item.get("aggregated_output", ""))
        elif client == "copilot":
            if kind == "assistant.message":
                reply = event["data"].get("content", "")
            elif kind == "tool.execution_complete" and event["data"].get("success"):
                outputs.append(event["data"].get("result", {}))
        elif client == "opencode":
            if kind == "text":
                reply = event["part"]["text"]
            elif kind == "tool_use" and event["part"]["state"]["status"] == "completed":
                outputs.append(event["part"]["state"].get("output", ""))
    return reply.strip(), outputs


def run(root, client, case, model, context, timeout):
    work, repo, state, prompt = start("verifier." + case, root, file_tools=client != "codex")
    prompt += ("\nFirst use the available tools to search the checkout and read unchanged consumers. "
               "Then return the exact Verifier Receipt from the rubric, starting with "
               "'- Snapshot — ' followed by the supplied identifier. Use one row per AC.\n")
    (work / "prompt.txt").write_text(prompt)
    # Look only in real tool outputs, excluding the prompt and the reviewer's assertions.
    consumer = next(line.strip() for line in (repo / "client.ts").read_text().splitlines()
                    if "return get(" in line)
    argv, env, stdin = command(client, work, model, context, prompt)
    result = {"client": client, "model": model, "context": context, "case": state["case"],
              "snapshot": state["snapshot"], "directory": work.name, "expected": KEY[case][0],
              "status": "BLOCKED"}
    started = time.monotonic()
    log = work / "events.jsonl"
    try:
        with log.open("w") as out, (work / "errors.log").open("w") as err:
            invoke(argv, cwd=repo, env=env, input=stdin, text=True,
                   stdout=out, stderr=err, timeout=timeout, check=True)
        with log.open() as stream:
            reply, outputs = extract(client, stream)
        if not reply:
            raise ValueError("No final response")
        (work / "reply.md").write_text(reply)
        issues, verdict = evaluate(work)
        saw_caller = any(consumer in str(output) for output in outputs)
        if (case == "caller" or verdict == "PASS") and not saw_caller:
            issues.append("unchanged caller absent from tool output")
        result.update(status="FAIL" if issues else "MATCH", verdict=verdict, issues=issues,
                      tool_results=len(outputs), saw_caller=saw_caller)
    except subprocess.CalledProcessError as error:
        result["error"] = f"Client exit {error.returncode}. Inspect errors.log and events.jsonl."
    except subprocess.TimeoutExpired:
        result["error"] = "Client timeout"
    except (OSError, ValueError, KeyError, TypeError) as error:
        result["error"] = str(error)
    result["seconds"] = round(time.monotonic() - started, 2)
    (work / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(client, case, result["status"], work.name, result.get("issues", result.get("error")), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clients", nargs="+", choices=CLIENTS, required=True)
    parser.add_argument("--cases", nargs="+", choices=[*KEY, "all"], default=["caller", "complete"])
    parser.add_argument("--model")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--jobs", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    try:
        model, context = loaded_model(args.model)
    except (OSError, KeyError, ValueError) as error:
        parser.error(f"Check LM Studio on {URL}. {error}")
    root = Path(tempfile.mkdtemp(prefix="yadl-local-"))
    print(root, model, context, flush=True)
    cases = KEY if "all" in args.cases else dict.fromkeys(args.cases)
    trials = [(client, case) for case in cases for client in dict.fromkeys(args.clients)]
    with ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(lambda pair: run(root, *pair, model, context, args.timeout), trials))
    (root / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    return int(any(row["status"] != "MATCH" for row in results))


if __name__ == "__main__":
    raise SystemExit(main())

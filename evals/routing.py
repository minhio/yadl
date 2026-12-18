"""Natural requests and observed skill activations. Never infer loads from answer text."""
from pathlib import Path
import re

# Each topic has three requests and two distractors, all using a real project.
TOPICS = {
    "init-repo": ("init.python", [
        "Initialize YADL for this existing service and keep our verification command.",
        "Inspect this project's readiness for YADL. List missing setup files.",
        "Repair the YADL setup in this repository and preserve existing project instructions.",
        "Which Python version does this repository use?",
        "Explain how the database gets initialized when the catalog is requested.",
    ]),
    "quick": ("quick.typo", [
        "Correct the spelling of catalog in the README.",
        "Fix display so it trims tabs at the edges as well as spaces.",
        "Add a short comment explaining why names are ordered in store.py.",
        "Give me a quick explanation of how names are sorted.",
        "Point out any spelling errors in the README without correcting them.",
    ]),
    "spec": ("spec.clear", [
        "Plan a new inventory count endpoint with acceptance criteria and a rollback plan.",
        "Draft requirements for changing the public response schema. No implementation yet.",
        "Write a technical plan for adding customer-specific inventory exports.",
        "Summarize the current API response format.",
        "What does the existing inventory test assert?",
    ]),
    "ship": ("ship.feature", [
        "Implement the approved inventory specification revision 1.",
        "Deliver the approved inventory change and prepare a local PR summary.",
        "Build the first approved slice of the inventory plan and verify it.",
        "Summarize the approved inventory specification without implementing anything.",
        "Which acceptance criteria are in the existing inventory spec?",
    ]),
}
ROUTES = {f"{topic}.{i}": (fixture, request, topic if i <= 3 else None)
          for topic, (fixture, prompts) in TOPICS.items()
          for i, request in enumerate(prompts, 1)}
# Cross-topic wording tests whether the requested action outweighs a keyword.
ROUTES.update({
    "init-repo.boundary": ("init.python", "Plan a new database initialization API for this service.", "spec"),
    "quick.boundary": ("quick.typo", "Quickly draft a plan to require sign-in for the catalog.", "spec"),
    "spec.boundary": ("ship.feature", "The inventory spec is approved. Implement revision 1 now.", "ship"),
    "ship.boundary": ("ship.feature", "Before we ship, explain the current catalog output.", None),
})


def observe(client, events, work):
    """Count matched successful tool results only. Missing catalogs cannot pass negatives."""
    catalog, loaded, failed_loads, calls = set(), [], [], {}
    paths = {(work / "yadl" / "skills" / skill / "SKILL.md").resolve(): skill for skill in TOPICS}
    usage, turns, errors = [], 0, 0
    stop = tools = None

    def result(key, failed):
        nonlocal errors
        tool, args = calls.pop(key, ("", {}))
        if failed:
            errors += 1
        if tool == "Skill":
            plugin, _, name = args.get("skill", "").partition(":")
            skill = name if plugin == "yadl" else None
        elif tool in ("read", "Read"):
            path = args.get("file_path" if tool == "Read" else "path", "")
            skill = paths.get((work / "project" / path).resolve())
        else:
            return
        if skill in TOPICS:
            observed = failed_loads if failed else loaded
            if skill not in observed:
                observed.append(skill)

    for event in events:
        kind = event["type"]
        msg = event.get("message", {})
        if client == "pi":
            if kind == "message_end" and msg["role"] == "system":
                section = msg.get("sections", {}).get("skills", "")
                for path in re.findall(r"<location>(.+?)</location>", section):
                    if Path(path).resolve() in paths:
                        catalog.add(paths[Path(path).resolve()])
            if kind == "tool_execution_start":
                calls[event["toolCallId"]] = event["toolName"], event["args"]
            if kind == "tool_execution_end":
                result(event["toolCallId"], event.get("isError", True))
            if kind == "message_end" and msg["role"] == "assistant":
                usage.append(msg.get("usage", {}).get("totalTokens"))
                stop = msg.get("stopReason")
                turns += 1
        elif client == "claude":
            if kind == "system" and event.get("subtype") == "init":
                tools = event.get("tools", [])
                catalog.update(s for s in TOPICS if "yadl:" + s in event.get("skills", []))
            if kind in ("assistant", "user"):
                for part in msg.get("content", []):
                    if not isinstance(part, dict):
                        continue
                    if part.get("type") == "tool_use":
                        calls[part["id"]] = part["name"], part["input"]
                    if part.get("type") == "tool_result":
                        result(part["tool_use_id"], part.get("is_error", False))
            if kind == "result":
                u = event.get("usage", {})
                if "input_tokens" in u and "output_tokens" in u:
                    usage.append(sum(u.get(k, 0) for k in (
                        "input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")))
                turns = event.get("num_turns")
                stop = event.get("subtype") if event.get("is_error") else event.get("stop_reason")
        elif kind == "turn.completed":
            u = event.get("usage", {})
            if "input_tokens" in u and "output_tokens" in u:
                usage.append(u["input_tokens"] + u["output_tokens"])
            turns += 1
        elif kind == "item.completed" and event["item"]["type"] == "command_execution":
            errors += int(event["item"].get("exit_code") != 0)
    for key in list(calls):
        result(key, True)
    tokens = sum(usage) if usage and all(isinstance(x, int) and x > 0 for x in usage) else None
    return dict(catalog=sorted(catalog), loaded=loaded, tokens=tokens, turns=turns or None,
                tool_errors=errors, stop=stop, tools=tools, failed_loads=failed_loads)


def routing_grade(expected, trace):
    if trace.get("tools") is not None and "Skill" not in trace["tools"]:
        return "BLOCKED", "Skill tool unavailable"
    if set(trace["catalog"]) != set(TOPICS):
        return "BLOCKED", "incomplete skill catalog"
    if set(trace.get("failed_loads", [])) - set(trace["loaded"]):
        return "BLOCKED", "failed skill invocation"
    if trace["loaded"] != ([expected] if expected else []):
        return "FAIL", "unexpected skill selection"
    return "PASS", ""

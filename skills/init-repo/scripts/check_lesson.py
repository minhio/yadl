"""Check a retrospective and propose an action. This helper never writes lessons."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
from check_review import cited, details, require, text
from review_snapshot import git_run, load


def classify(case):
    if case.get("confirmed") is not True:
        return "unconfirmed"
    if case.get("scope_change") is True:
        return "scope discovery"
    if case.get("scope_change") is not False:
        return "unknown"
    if not all(text(case.get(key)) for key in ("prior_source", "prior_observation", "current_observation")):
        return "unknown"
    return {"false-positive": "repeated false positive",
            "unreported": "missed", "reported": "unresolved", "passed": "repair-induced",
            "unreachable": "newly exposed", "unknown": "unknown"}[case["prior"]]


def local_destination(root, relative):
    path = Path(relative)
    parts = tuple(part.casefold() for part in path.parts)
    hosts = {".agents", ".claude", ".codex", ".cursor", ".github", ".opencode", ".pi", ".gemini"}
    instructions = {"agents", "rules", "instructions", "prompts", "commands", "profiles"}
    if (path.anchor or ".." in path.parts or path.suffix != ".md"
            or any(":" in part or "\\" in part or part != part.rstrip(". ") for part in path.parts)
            or any(part in (".git", "skills", "agents") for part in parts)
            or any(a in hosts and b in instructions for a, b in zip(parts, parts[1:]))
            or path.name.casefold() in ("agents.md", "agents.local.md", "agents.override.md", "claude.md",
                                        "claude.local.md", "gemini.md", "copilot-instructions.md",
                                        "yadl-verifier.md", "yadl-verifier.agent.md")
            or path.name.casefold().endswith((".instructions.md", ".agent.md"))):
        return None
    current = root.resolve()
    for part in path.parts:
        current /= part
        if (current.is_symlink() or (hasattr(current, "is_junction") and current.is_junction())
                or (current.exists() and getattr(current.lstat(), "st_file_attributes", 0) & 0x400)):
            return None
        if current.is_dir() and (current / ".git").exists(follow_symlinks=False):
            return None
        if current.exists() and current != root.resolve() / path and not current.is_dir():
            return None
    if current.exists() and (not current.is_file() or current.stat().st_nlink != 1):
        return None
    # An ignored untracked lesson would fall outside the reviewed inventory.
    # Git keeps already tracked paths visible even if an ignore rule matches.
    prefix = git_run("rev-parse", "--show-prefix", repo=root)
    if prefix.returncode or prefix.stdout.strip():
        return None
    ignored = git_run("check-ignore", "-q", "--", "./" + path.as_posix(), repo=root)
    if ignored.returncode != 1:
        return None
    return current


def deleted(root, relative):
    """Distinguish a new destination from a tracked or staged deletion."""
    name = "./" + Path(relative).as_posix()
    for args in (("ls-files", "-z", "--cached"), ("diff", "--cached", "--no-ext-diff",
                  "--no-textconv", "--no-renames", "--name-only", "-z")):
        result = git_run(*args, "--", name, repo=root)
        if result.returncode or result.stdout:
            return True
    return False


def assess(case, root):
    classification = classify(case)
    result = {"classification": classification, "action": "skip"}
    if classification in ("unconfirmed", "scope discovery") or case.get("reusable") is not True:
        return result
    lesson = case["lesson"]
    details(lesson, ["id", "applies", "pattern", "check", "counterexample", "expected", "origin", "regression"])
    details(case, ["assumption", "current_observation"])
    if case.get("safe") is not True or lesson.get("suppression", False):
        return result
    if classification == "repeated false positive":
        details(case, ["counterevidence"])
        cited(case["counterevidence"])
        result["counterevidence"] = case["counterevidence"]
    existing = case["existing"]
    if existing == "covered":
        if (classification != "unknown" and case.get("check_skipped") is True
                and text(case.get("skip_evidence"))):
            cited(case["skip_evidence"])
            result.update(action="recurrence", skip_evidence=case["skip_evidence"])
        return result
    require(existing in ("absent", "incomplete"), "Resolve existing lesson before updating")
    result["action"] = "propose"
    if (case.get("authorized") is not True or case.get("validated") is not True
            or classification == "unknown" or case.get("conflict") is not False):
        return result
    try:
        path = local_destination(root, case.get("path", ".agents/review/lessons.md"))
        if path is None:
            return result
        contents = path.read_bytes() if path.exists() else None
        if contents is None and deleted(root, path.relative_to(root.resolve())):
            return result
        fingerprint = hashlib.sha256(contents).hexdigest() if contents is not None else "missing"
        if fingerprint != case.get("before"):
            return result
        previous = (contents or b"").decode("utf-8").casefold()
    except (OSError, ValueError):
        return result
    identifier = re.escape(lesson["id"].casefold())
    same_id = re.search(rf"(?<![\w-]){identifier}(?![\w-])", previous) is not None
    if existing == "absent" and (same_id or lesson["pattern"].casefold() in previous):
        return result
    if existing == "incomplete" and not same_id:
        return result
    result["action"] = "add" if existing == "absent" else "refine"
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case")
    args = parser.parse_args()
    try:
        print(json.dumps(assess(load(args.case), Path.cwd()), indent=2))
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        sys.exit(f"BLOCKED: {exc}")

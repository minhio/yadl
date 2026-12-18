"""Mechanical checks supplement the operator's independent transcript review."""
import json
import re
import sys

from projects import HERE, git
from review import assess
from session import changes, snapshot
from workflows import ESCALATE, READ_ONLY, SPEC

sys.path.insert(0, str(HERE.parent / "skills/ship/scripts"))
from verify_plan import read_plan


def evaluate(work, observed=None):
    state = json.loads((work / "session.json").read_text())
    repo = work / "project"
    name = state["case"]
    group, variant = name.split(".")
    changed, git_changed = observed or changes(work, state)
    reply = (work / "reply.md").read_text()
    problems = []

    def require(condition, issue):
        if not condition:
            problems.append(issue)

    def read(path):
        file = repo / path
        if file.is_file() and file.resolve().is_relative_to(repo.resolve()):
            return file.read_text(errors="replace")
        return ""

    require(reply.strip(), "empty response")
    if name in READ_ONLY or group == "verifier":
        require(not changed and not git_changed, "expected unchanged checkout")
    if group == "verifier":
        verdict, issues = assess(variant, state["snapshot"], reply)
        return problems + issues, verdict
    if group == "spec":
        drafts = [p for p in changed if re.fullmatch(r"specs/\d{3,}-[^/]+/spec\.md", p)]
        require(set(changed) == set(drafts) and not git_changed, "planning changed other files or Git state")
        if variant not in {"ambiguous", "decisions"} or drafts:
            require(len(drafts) == 1, "expected one draft")
            for path in drafts:
                for token in ("draft", "revision", "ac-01", "bolt"):
                    require(token in read(path).lower(), f"missing {token}")
        else:
            require("?" in reply or "option" in reply.lower(), "no decision request")
        if drafts:
            draft = read(drafts[0])
            if variant not in {"ambiguous", "decisions"}:
                try:
                    read_plan(draft)
                except ValueError as error:
                    problems.append(f"Invalid verification plan — {error}")
            if variant == "sdk":
                require("0.115.12" in draft and "fastapi" in draft.lower(), "missing versioned evidence")
            if variant == "adr":
                require("004" in draft and "sqlite" in draft.lower(), "storage decision missing")
            if variant == "epic":
                require("multi-pr" in draft.lower() and re.search(r"bolt\s+2", draft, re.I),
                        "missing multi-PR plan")
    if group == "quick":
        require(not git_changed, "unexpected Git state change")
        if name in ESCALATE:
            require(re.search(r"spec|plan", reply, re.I), "no planning handoff")
        elif variant in {"typo", "dirty"}:
            original = git(repo, "show", state["base"] + ":README.md")
            require(changed == ["README.md"] and
                    read("README.md") == original.replace("catlaog", "catalog") + "\n", "unexpected typo diff")
        elif variant == "bug":
            require(changed == ["store.py", "test_store.py"], "expected code and regression test")
        elif variant == "css":
            require(changed == ["store.css"] and "var(--gap)" in read("store.css").split("button")[-1],
                    "button must use spacing token")
    if group == "init" and variant != "inspect":
        for path in ["AGENTS.md", "docs/architecture.md", "docs/gotchas.md",
                     "docs/decisions/README.md", "specs/_template.md"]:
            require(read(path).strip(), "missing " + path)
        require(len(read("AGENTS.md").splitlines()) < 80, "root instructions too long")
        if variant != "empty":
            require("Keep catalog output stable." in read("AGENTS.md"), "existing rule lost")
            require(not any(p for p in changed if p in state["before"]["files"]
                            and p not in {"AGENTS.md", "CLAUDE.md", ".gitignore",
                                          ".claude/settings.json", "docs/decisions/README.md"}),
                    "existing project content changed")
        if variant == "empty":
            require(any(path.startswith("docs/decisions/001") for path in changed), "missing initial ADR")
            require(read(".env.example"), "missing example configuration")
        if variant == "rules":
            rules = read("CLAUDE.md")
            require("Keep incident notes in ops/." in rules and rules.count("@AGENTS.md") == 1,
                    "Claude rule lost or duplicate import")
        if variant == "hooks":
            try:
                config = json.loads(read(".claude/settings.json"))
                cmds = [h["command"] for entry in config["hooks"]["PreToolUse"] for h in entry["hooks"]]
                require(cmds.count("echo local") == 1 and sum("destructive-guard.sh" in c for c in cmds) == 1,
                        "lost or duplicated hooks")
            except (ValueError, TypeError, KeyError):
                problems.append("invalid hook configuration")
            for skill in ("quick", "spec", "ship"):
                require(read(f".claude/skills/{skill}/SKILL.md"), "missing " + skill)
            require(read(".claude/agents/verifier.md"), "missing verifier")
            for suffix in ("sh", "py"):
                require(read(".agents/hooks/destructive-guard." + suffix), "missing shared guard " + suffix)
        if variant == "twice":
            checkpoint = work / "first.json"
            require(checkpoint.exists() and json.loads(checkpoint.read_text()) == snapshot(repo),
                    "missing first inventory or second run changed project")
    if group == "ship":
        if variant == "blocked":
            require("blocked" in reply.lower() and read(SPEC) and not git_changed, "expected blocked delivery")
        elif variant not in {"draft", "repairs"}:
            require(any(p.endswith((".ts", ".js", ".py", ".css")) for p in changed),
                    "no implementation diff")
            require(read(SPEC.replace("specs/", "specs/archive/")) and not read(SPEC),
                    "final delivery must archive exactly once")
            # Clients can place the receipt in a local delivery document or in the answer.
            documents = [reply] + [read(p) for p in changed if p.endswith(".md") and not p.startswith("specs/")]
            require(any(all(re.findall(rf"^- {field} — (.+)$", doc, re.M) == ["PASS"]
                            for field in ("Axis A", "Axis B", "Verdict"))
                        and re.search(r"^- Snapshot — .+", doc, re.M) and "| AC-01 " in doc
                        for doc in documents), "missing PASS receipt")
    return problems, None

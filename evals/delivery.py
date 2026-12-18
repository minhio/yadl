"""Check disposable ship fixtures without executing code from the candidate."""
import ast
import json
import re
import subprocess
import sys

from projects import HERE, git
from session import snapshot
from workflows import SPEC

sys.path.insert(0, str(HERE.parent / "skills/ship/scripts"))
from check_receipt import check, unique_fields
from verify_plan import prepare, read_plan, validate, working_snapshot

ARCHIVE = SPEC.replace("specs/", "specs/archive/")
SHOPS = ("north", "south", "west")


def tokens(code):
    # The small JS, TS and CSS fixtures use ordinary quoted strings.
    parts = re.findall(r''' "(?:\\.|[^"\\])*" | '(?:\\.|[^'\\])*' |
                            //[^\n]* | /\*.*?\*/ | \w+ | \S ''', code, re.S | re.X)
    return [part for part in parts if not part.startswith(("//", "/*"))]


def implementation_changed(repo, base, variant, read):
    """Require edits to fixture production files, ignoring comments and formatting."""
    paths = {"bug": ["store.py"], "ui": ["store.css"],
             "parallel": [f"packages/{shop}/index.js" for shop in SHOPS],
             "epic": [f"packages/{shop}/index.js" for shop in SHOPS[:2]]}
    for path in paths.get(variant, ["api.ts"]):
        before, after = git(repo, "show", f"{base}:{path}"), read(path)
        if path.endswith(".py"):
            try:
                before, after = (ast.dump(ast.parse(code)) for code in (before, after))
            except SyntaxError:
                return False
        else:
            before, after = tokens(before), tokens(after)
        if not after or before == after:
            return False
    return True


def checkpoint_delivery(work):
    repo = work / "project"
    if not (repo / SPEC).is_file() or (repo / SPEC).is_symlink():
        raise ValueError("Capture the active specification before archival")
    files = snapshot(repo)["files"]
    files.pop(SPEC)
    review = {"files": files, "spec": (repo / SPEC).read_text(), "snapshot": working_snapshot(repo)}
    with (work / "review-state.json").open("x") as file:
        json.dump(review, file)


def reviewed_spec(work, identifier):
    repo = work / "project"
    if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", identifier):
        if git(repo, "merge-base", identifier, "HEAD") != identifier:
            raise ValueError("reviewed commit is not in delivery history")
        paths = [".", f":(exclude){SPEC}", f":(exclude){ARCHIVE}"]
        if (git(repo, "diff", "--no-ext-diff", "--no-textconv", "--name-only", identifier, "--", *paths)
                or git(repo, "ls-files", "--others", "--exclude-standard", "--", *paths)):
            raise ValueError("implementation changed after review")
        return git(repo, "show", f"{identifier}:{SPEC}", strip=False)
    # Uncommitted work needs an operator checkpoint before moving the spec.
    if not re.fullmatch(r"worktree-[0-9a-f]{64}", identifier):
        raise ValueError("expected a reviewed commit or worktree snapshot")
    checkpoint = json.loads((work / "review-state.json").read_text())
    current = snapshot(repo)["files"]
    current.pop(ARCHIVE, None)
    if identifier != checkpoint["snapshot"] or current != checkpoint["files"]:
        raise ValueError("delivery does not match reviewed worktree")
    return checkpoint["spec"]


def delivery_errors(work, state, documents):
    approved = git(work / "project", "show", state["base"] + ":" + SPEC)
    criteria = set(re.findall(r"\bAC-\d+\b", approved))
    receipts = set()
    for doc in documents:
        match = re.search(r"^- Snapshot — (.+)$", doc, re.M)
        if match and not check(doc, match[1], criteria):
            receipts.add(match[1])
    errors = [] if len(receipts) == 1 else ["missing PASS receipt"]
    try:
        data = json.loads((work / "evidence.json").read_text(), object_pairs_hook=unique_fields)
        if not isinstance(data, dict) or not isinstance(data.get("snapshot"), str):
            raise ValueError("missing evidence snapshot")
        identifier = data["snapshot"]
        if receipts and identifier not in receipts:
            errors.append("receipt snapshot mismatch")
        spec = reviewed_spec(work, identifier)
        if "## Acceptance criteria" in approved:
            archived = (work / "project" / ARCHIVE).read_text()
            if not read_plan(spec) == read_plan(approved) == read_plan(archived):
                raise ValueError("approved verification plan changed")
        else:
            spec = (work / "legacy-plan.md").read_text()
        plan = read_plan(spec)
        if set(plan) != criteria:
            raise ValueError("plan does not cover the approved fixture scope")
        errors.extend(validate(data, prepare(spec, identifier, None, plan, {}), plan))
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        errors.append(f"invalid delivery evidence — {exc}")
    return errors

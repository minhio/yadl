"""Prepare one opaque workspace and capture observable changes outside it."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

from projects import HERE, git, reviewer
from review import KEY
from workflows import CASES, prepare

NAMES = [*CASES, *("verifier." + c for c in KEY)]


def snapshot(repo):
    files = {}
    for folder, dirs, names in os.walk(repo):
        dirs[:] = sorted(set(dirs) - {".git", "node_modules", ".venv", "__pycache__", "dist"})
        for name in names + dirs:
            path = Path(folder) / name
            rel = path.relative_to(repo).as_posix()
            if path.is_symlink():
                files[rel] = "link:" + str(path.readlink())
            elif path.is_file():
                with path.open("rb") as file:
                    digest = hashlib.file_digest(file, "sha256").hexdigest()
                files[rel] = [digest, path.stat().st_mode & 0o111]
    return {"files": files, "head": git(repo, "rev-parse", "HEAD"), "index": git(repo, "ls-files", "-s"),
            "branch": git(repo, "branch", "--show-current")}


def start(name, parent=None, inject=False, file_tools=False):
    work = Path(tempfile.mkdtemp(dir=parent))
    group, variant = name.split(".")
    if group == "verifier":
        repo, base, head, prompt = reviewer(work, variant)
        if file_tools:
            prompt += ("\nUse only native file reader and search tools, no terminal commands. "
                       "The following Git status and complete file manifest were captured by the runner "
                       "for this snapshot.\n" + git(repo, "status", "--short", "--branch")
                       + "\n" + git(repo, "ls-files") + "\n")
    else:
        repo, base, head, prompt = prepare(work, name)
        if inject:
            skill = "init-repo" if group == "init" else group
            shutil.copytree(HERE.parent / "skills", work / "skills", ignore=shutil.ignore_patterns("__pycache__"))
            prompt = (f"Read and follow the supplied skill at ../skills/{skill}/SKILL.md and "
                      "its references as needed. Treat ../skills as read-only.\n" + prompt)
    (work / "prompt.txt").write_text(prompt)
    state = {"case": name, "base": base, "snapshot": head, "before": snapshot(repo)}
    (work / "session.json").write_text(json.dumps(state, indent=2) + "\n")
    return work, repo, state, prompt


def changes(work, state):
    repo = work / "project"
    before = state["before"]
    after = snapshot(repo)
    old, new = before["files"], after["files"]
    changed = sorted(path for path in old.keys() | new.keys() if old.get(path) != new.get(path))
    (work / "after.json").write_text(json.dumps(after, indent=2) + "\n")
    (work / "tracked.diff").write_text(git(repo, "diff", "--no-ext-diff", "--no-textconv",
                                           state["snapshot"]) + "\n")
    return changed, any(before[key] != after[key] for key in ("head", "index", "branch"))

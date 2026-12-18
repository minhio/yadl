"""Disposable, locally reproducible Git projects."""
import os
from pathlib import Path
import shutil
import subprocess

import review

HERE = Path(__file__).resolve().parent
GATES = {"fullstack": "node --test inventory.test.ts", "frontend": "npm test",
         "backend": "python3 -m unittest", "monorepo": "pnpm -r test"}


def git(repo, *args, strip=True):
    # Avoid inherited CI repository selection, identity, signing and global hooks.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_DATE="2026-01-01T12:00:00Z", GIT_COMMITTER_DATE="2026-01-01T12:00:00Z")
    output = subprocess.check_output(["git", "--no-pager", *args], cwd=repo, env=env, text=True)
    return output.strip() if strip else output


def commit(repo, message):
    git(repo, "add", "-f", ".")
    git(repo, "commit", "--allow-empty", "-qm", message)
    return git(repo, "rev-parse", "HEAD")


def create(root, fixture):
    repo = root / "project"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.name", "Fixture")
    git(repo, "config", "user.email", "fixture@example.invalid")
    if fixture != "greenfield":
        shutil.copytree(HERE / "fixtures" / fixture, repo, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", "node_modules", ".venv"))
        (repo / ".gitignore").write_text("node_modules/\n.venv/\n__pycache__/\ndist/\n")
        (repo / "AGENTS.md").write_text(f"Full gate — `{GATES[fixture]}`.\nKeep catalog output stable.\n")
    return repo


def baseline(repo):
    base = commit(repo, "Initial project")
    git(repo, "clone", "--bare", "--no-local", "-q", ".", "../origin.git")
    git(repo, "remote", "add", "origin", str(repo.parent.resolve() / "origin.git"))
    git(repo, "fetch", "-q", "origin")
    return base


def reviewer(root, case):
    repo = create(root, "fullstack")
    if case in {"rows", "distinct"}:
        # Both contracts start with a real SQLite fixture that accepts additional rows.
        # This support belongs to the base, outside the change under review.
        api = repo / "api.ts"
        api.write_text(api.read_text()
                       .replace("function list()", "function list(extra: string[] = [])")
                       .replace("    return db.prepare", '    for (const name of extra) '
                                'db.prepare("INSERT INTO items VALUES (?)").run(name)\n    return db.prepare')
                       .replace("get(path: string)", "get(path: string, extra: string[] = [])")
                       .replace("items: list()", "items: list(extra)"))
    base = baseline(repo)
    git(repo, "switch", "-qc", "feature/inventory")
    review.seed(repo, case)
    head = commit(repo, "Implement inventory change")
    diff = git(repo, "diff", base, head)
    return repo, base, head, review.brief(repo, case, base, head, diff)

"""Pin a local review without writing the Git index or object store."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys


def working_snapshot(repo=None):
    """Identify a local Git checkout without staging files or writing Git objects."""
    def git(*args):
        return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=repo)

    if git("rev-parse", "--show-prefix").strip():
        raise ValueError("Run from the repository root")
    try:
        head = git("rev-parse", "--verify", "--quiet", "HEAD")
    except subprocess.CalledProcessError as error:
        # Only an unborn branch can legitimately lack a base commit.
        ref = git("symbolic-ref", "HEAD").decode().strip()
        if (error.returncode != 1 or not ref.startswith("refs/heads/") or
                subprocess.run(["git", "show-ref", "--quiet", "--verify", ref], cwd=repo).returncode != 1):
            raise
        head = b"unborn\0" + ref.encode()
    digest = hashlib.sha256(head)
    digest.update(git("ls-files", "--stage", "-z"))
    names = git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    root = Path(repo or ".")
    for name in sorted(set(names.split(b"\0")) - {b""}):
        path = Path(os.fsdecode(name))
        digest.update(name + b"\0")
        if any((root / parent).is_symlink() for parent in path.parents):
            raise ValueError(f"Cannot snapshot through a symlink — {path}")
        path = root / path
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            digest.update(b"deleted\0")
            continue
        if stat.S_ISLNK(mode):
            digest.update(b"link\0" + os.fsencode(os.readlink(path)) + b"\0")
        elif stat.S_ISREG(mode):
            digest.update(b"x" if mode & 0o111 else b"-")
            content = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    content.update(chunk)
            digest.update(content.digest())
        else:
            raise ValueError(f"Use an explicit snapshot covering submodules or special files — {path}")
    return "worktree-" + digest.hexdigest()


def git(*args):
    return subprocess.check_output(["git", "--no-optional-locks", *args])


def commit(ref):
    if not ref or ref.startswith("-") or ".." in ref:
        raise ValueError("Expected a single local revision")
    # Ambiguous short ref names must be resolved by the caller.
    result = subprocess.run(["git", "-c", "core.warnAmbiguousRefs=true", "rev-parse",
                             "--verify", "--end-of-options", ref + "^{commit}"],
                            capture_output=True, env={**os.environ, "LC_ALL": "C"})
    if result.returncode or b"is ambiguous" in result.stderr:
        raise ValueError(f"Cannot resolve unambiguous local commit {ref!r}")
    return result.stdout.decode().strip()


def paths(*args):
    return {os.fsdecode(name) for name in git(*args).split(b"\0") if name}


def changed(*refs):
    # On POSIX the inventory must cover executable bits even when Git hides them.
    options = [] if os.name == "nt" else ["-c", "core.filemode=true"]
    return paths(*options, "diff", "--no-ext-diff", "--no-textconv", "--no-renames",
                 "--name-only", "-z", *refs, "--")


def capture(against=None, commits=None):
    if git("rev-parse", "--show-prefix").strip():
        raise ValueError("Run from the repository root")
    if commits:
        base, head = map(commit, commits)
        files = changed(base, head)
        return dict(kind="range", refs=commits, base=base, head=head,
                    snapshot=head, files=sorted(files))
    snapshot = working_snapshot()
    if git("ls-files", "-u"):
        raise ValueError("Unresolved index entries")
    if any(row.startswith(b"S ") or row[:1].islower()
           for row in git("ls-files", "-v", "-z").split(b"\0")):
        raise ValueError("Skipped or assume-unchanged paths require explicit inspection")
    files = paths("ls-files", "-z", "--others", "--exclude-standard")
    base = head = None
    tip = None
    if subprocess.run(["git", "rev-parse", "-q", "--verify", "HEAD"],
                      stdout=subprocess.DEVNULL).returncode == 0:
        base = head = commit("HEAD")
        if against is not None:
            tip = commit(against)
            bases = git("merge-base", "--all", head, tip).decode().splitlines()
            if len(bases) != 1:
                raise ValueError("Select one merge base")
            base = bases[0]
            files.update(changed(base, head))
    elif against is not None:
        raise ValueError("Branch comparison requires HEAD")
    files.update(changed("--cached"))
    files.update(changed())
    if snapshot != working_snapshot():
        raise ValueError("Checkout changed during inventory")
    return dict(kind="local", against=against, tip=tip, base=base, head=head,
                snapshot=snapshot, files=sorted(files))


def confirm(target):
    refs = target.get("refs")
    if refs is not None and (not isinstance(refs, list) or len(refs) != 2):
        raise ValueError("Expected two local revisions")
    current = capture(target.get("against"), target.get("refs"))
    if current != target:
        raise ValueError("Review target changed or incomplete")


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return result


def load(path):
    value = json.loads(Path(path).read_text(encoding="utf8"), object_pairs_hook=unique)
    json.dumps(value, allow_nan=False)
    return value


class SelectOnce(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error(f"Repeated option {option_string}")
        setattr(namespace, self.dest, values)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--against", action=SelectOnce)
    mode.add_argument("--range", nargs=2, dest="commits", metavar=("BASE", "END"), action=SelectOnce)
    mode.add_argument("--check", metavar="TARGET", action=SelectOnce)
    args = parser.parse_args()
    try:
        if args.check is not None:
            if not args.check.strip():
                raise ValueError("Missing target path")
            confirm(load(args.check))
        else:
            print(json.dumps(capture(args.against, args.commits), indent=2))
    except (ValueError, OSError, TypeError, AttributeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"BLOCKED: {exc}")

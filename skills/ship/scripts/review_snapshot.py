"""Pin a local review without writing the Git index or object store."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys


def git_command(*args):
    """Use local plumbing without index refreshes, fsmonitor hooks or interactive fetches."""
    command = ["git", "--no-optional-locks", "--no-replace-objects",
               "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false",
               "-c", "diff.autoRefreshIndex=false", *args]
    env = {**os.environ, "LC_ALL": "C", "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}
    return command, env


def git_run(*args, repo=None, check=False):
    command, env = git_command(*args)
    result = subprocess.run(command, cwd=repo, env=env, capture_output=True, check=check)
    # Git can omit inaccessible subtrees and still return success. Check Git's
    # own diagnostics separately from launcher notices and tracing output.
    if args[0] in ("ls-files", "check-ignore"):
        for line in result.stderr.splitlines():
            if line.startswith((b"warning:", b"error:", b"fatal:")):
                raise ValueError(f"Incomplete Git inventory — {os.fsdecode(line)}")
    return result


def git(*args, repo=None):
    return git_run(*args, repo=repo, check=True).stdout


def check_root(repo=None):
    root = Path(repo or ".")
    top = git("rev-parse", "--show-toplevel", repo=root).removesuffix(b"\n")
    if not root.samefile(os.fsdecode(top)):
        raise ValueError("Run from the repository root used by Git")
    if "GIT_DIR" in os.environ or "GIT_INDEX_FILE" in os.environ:
        # A linked worktree has its own Git directory and index.
        local = git("rev-parse", "--resolve-git-dir", ".git", repo=root).removesuffix(b"\n")
        git_dir = root / os.fsdecode(local)
        actual = git("rev-parse", "--absolute-git-dir", repo=root).removesuffix(b"\n")
        if not git_dir.samefile(os.fsdecode(actual)):
            raise ValueError("Git directory differs from this worktree")
        if "GIT_INDEX_FILE" in os.environ:
            if (root / os.environ["GIT_INDEX_FILE"]).resolve() != (git_dir / "index").resolve():
                raise ValueError("Alternate Git index requires a separate inventory")


def check_replacements(repo=None):
    # A replacement can change tree contents without changing a selected ID.
    if os.environ.get("GIT_REPLACE_REF_BASE") or git("replace", "--list", repo=repo):
        raise ValueError("Git replacement refs require an explicit independently verified snapshot")


def folds_case(repo):
    return git("config", "--type=bool", "--default=false", "--get", "core.ignorecase",
               repo=repo).strip() == b"true"


def checked_path(root, relative, listings, ignore_case):
    """Inspect ancestors in order, before looking up anything beneath them."""
    current = root
    for index, part in enumerate(relative.parts):
        parent = current
        current /= part
        if parent not in listings:
            names = set(os.listdir(parent))
            counts = Counter(name.casefold() for name in names) if ignore_case else {}
            listings[parent] = names, counts
        names, counts = listings[parent]
        # Git can hide the replacement even when lookup by the old name fails.
        # Check the parent before treating a missing component as a deletion.
        folded = counts.get(part.casefold(), 0)
        if part not in names and folded:
            raise ValueError(f"Path spelling differs from disk, use an external inventory — {current}")
        try:
            info = current.lstat()
        except FileNotFoundError:
            if part in names:
                raise ValueError(f"Path disappeared during inventory — {current}")
            break
        if part not in names:
            raise ValueError(f"Path spelling differs from disk, use an external inventory — {current}")
        if folded > 1:
            raise ValueError(f"Ambiguous case-folded siblings require an external inventory — {current}")
        if stat.S_ISLNK(info.st_mode):
            if index != len(relative.parts) - 1:
                raise ValueError(f"Cannot inspect through a symlink — {current}")
        elif (current.is_junction() or
              getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError(f"Cannot inspect a junction or reparse point — {current}")
        elif not stat.S_ISDIR(info.st_mode):
            break  # A file can replace an indexed directory.
    return root / relative


def raw_index_changes(repo=None, *, check_submodule=None):
    """Compare working files with indexed Git blobs without applying clean filters."""
    root = Path(repo or ".")
    entries = git("ls-files", "--stage", "-z", repo=root)
    ignore_case = folds_case(repo)
    listings = {}
    for row in entries.split(b"\0"):
        if not row:
            continue
        header, name = row.split(b"\t", 1)
        mode, oid, stage = header.split()
        relative = Path(os.fsdecode(name))
        path = checked_path(root, relative, listings, ignore_case)
        if mode == b"160000":
            # Working review requires an external inventory for submodules.
            # Clean commits must also inspect every initialized dependency.
            if check_submodule is not None:
                if path.is_symlink() or not path.is_dir() or not (path / ".git").exists():
                    raise ValueError(f"Expected initialized submodule for clean checkout — {relative}")
                check_submodule(oid.decode("ascii"), path)
            continue
        try:
            info = path.lstat()
        except (FileNotFoundError, NotADirectoryError):
            yield os.fsdecode(name)
            continue
        # Git uses the repository's object format for the blob header and raw bytes.
        blob = hashlib.new("sha1" if len(oid) == 40 else "sha256", usedforsecurity=False)
        if mode == b"120000" and stat.S_ISLNK(info.st_mode):
            link = os.fsencode(os.readlink(path))
            blob.update(f"blob {len(link)}\0".encode() + link)
        elif mode in (b"100644", b"100755") and stat.S_ISREG(info.st_mode):
            if os.name != "nt" and stat.S_IMODE(info.st_mode) != int(mode[3:], 8):
                yield os.fsdecode(name)
                continue
            blob.update(f"blob {info.st_size}\0".encode())
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    blob.update(chunk)
        else:
            yield os.fsdecode(name)
            continue
        if stage != b"0" or blob.hexdigest().encode() != oid:
            yield os.fsdecode(name)


def check_staged_blobs(staged, repo):
    # Raw -z --no-renames alternates headers and paths. Inspection needs both
    # sides of edits, including the original blob of a staged deletion.
    oids = set()
    for header in staged.split(b"\0")[::2]:
        if not header:
            continue
        old_mode, new_mode, before, after, _ = header.removeprefix(b":").split()
        for mode, oid in ((old_mode, before), (new_mode, after)):
            # A removed gitlink identifies a submodule commit, never a file blob.
            if mode != b"160000" and oid.strip(b"0"):
                oids.add(oid)
    if not oids:
        return
    command, env = git_command("cat-file", "--batch")
    with subprocess.Popen(command, cwd=repo, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as batch:
        for oid in oids:
            batch.stdin.write(oid + b"\n")
            batch.stdin.flush()
            header = batch.stdout.readline().split()
            if len(header) != 3 or header[:2] != [oid, b"blob"]:
                raise ValueError("Missing or unreadable staged blob")
            remaining = int(header[2])
            while remaining:
                chunk = batch.stdout.read(min(remaining, 1024 * 1024))
                if not chunk:
                    raise ValueError("Incomplete staged blob")
                remaining -= len(chunk)
            if batch.stdout.read(1) != b"\n":
                raise ValueError("Incomplete staged blob")
    if batch.returncode:
        raise ValueError("Cannot read staged blobs")


def working_snapshot(repo=None, *, inventory=None):
    """Identify a local Git checkout without staging files or writing Git objects."""
    def read(*args):
        return git(*args, repo=repo)

    check_replacements(repo)
    check_root(repo)
    try:
        head = read("rev-parse", "--verify", "--quiet", "HEAD")
    except subprocess.CalledProcessError as error:
        # Only an unborn branch can legitimately lack a base commit.
        ref = read("symbolic-ref", "HEAD").decode().strip()
        if (error.returncode != 1 or not ref.startswith("refs/heads/") or
                git_run("show-ref", "--quiet", "--verify", ref, repo=repo).returncode != 1):
            raise
        head = b"unborn\0" + ref.encode()
    digest = hashlib.sha256(head)
    index = read("ls-files", "--stage", "-z")
    if any(row.startswith(b"160000 ") for row in index.split(b"\0")):
        raise ValueError("Use an explicit snapshot covering submodules")
    indexed = {row.split(b"\t", 1)[1] for row in index.split(b"\0") if row}
    digest.update(index)
    # Empty staged blobs and intent-to-add have identical ls-files records.
    staged = read("diff", "--cached", "--ita-invisible-in-index", "--no-ext-diff",
                 "--no-textconv", "--no-renames", "--ignore-submodules=none", "--raw", "--no-abbrev", "-z", "--")
    if staged:
        check_staged_blobs(staged, repo)
        digest.update(b"staged\0" + hashlib.sha256(staged).digest())
    if inventory is not None:
        # A focused recheck needs a comparable index and per-path worktree evidence.
        inventory.update(layers=digest.hexdigest(), paths={})
    names = read("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    ignore_case = folds_case(repo)
    root = Path(repo or ".")
    listings = {}
    for name in sorted(set(names.split(b"\0")) - {b""}):
        # Git can collapse an entire untracked repository into one directory.
        # Never certify that marker as a complete inventory of its contents.
        if name.endswith(b"/"):
            raise ValueError(f"Opaque directory requires an external inventory — {os.fsdecode(name)}")
        path = Path(os.fsdecode(name))
        digest.update(name + b"\0")
        path = checked_path(root, path, listings, ignore_case)
        try:
            mode = path.lstat().st_mode
        except (FileNotFoundError, NotADirectoryError):
            digest.update(b"deleted\0")
            if inventory is not None:
                inventory["paths"][os.fsdecode(name)] = "deleted"
            continue
        if stat.S_ISDIR(mode):
            if name not in indexed or os.path.lexists(path / ".git"):
                raise ValueError(f"Opaque directory requires an external inventory — {path}")
            # Ordinary replacement of an indexed file. Git lists descendants separately.
            entry = b"directory\0"
        elif stat.S_ISLNK(mode):
            entry = b"link\0" + os.fsencode(os.readlink(path)) + b"\0"
        elif stat.S_ISREG(mode):
            entry = b"x" if mode & 0o111 else b"-"
            # Preserve the encoding for ordinary Git modes while distinguishing
            # e.g. loss of owner execute when the group can still execute.
            permissions = stat.S_IMODE(mode)
            if permissions not in (0o644, 0o755):
                entry += f"mode={permissions:o}\0".encode("ascii")
            content = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    content.update(chunk)
            entry += content.digest()
        else:
            raise ValueError(f"Use an explicit snapshot covering submodules or special files — {path}")
        digest.update(entry)
        if inventory is not None:
            inventory["paths"][os.fsdecode(name)] = hashlib.sha256(entry).hexdigest()
    return "worktree-" + digest.hexdigest()


def commit(ref):
    if not ref or ref.startswith("-") or ".." in ref:
        raise ValueError("Expected a single local revision")
    # Ambiguous short ref names must be resolved by the caller.
    result = git_run("-c", "core.warnAmbiguousRefs=true", "rev-parse",
                     "--verify", "--end-of-options", ref + "^{commit}")
    if result.returncode or b"is ambiguous" in result.stderr:
        raise ValueError(f"Cannot resolve unambiguous local commit {ref!r}")
    return result.stdout.decode().strip()


def comparison_tip(ref):
    """Require the requested branch, or a pinned object ID for a replay."""
    tip = commit(ref)
    if ref == "HEAD":
        return tip, False
    if tip.startswith(ref.lower()):
        # An abbreviated ID must not silently select a hex-named tag.
        named = git("rev-parse", "--verify", "--symbolic-full-name", "--end-of-options", ref)
        if not named.strip():
            return tip, True
    branch = ref if ref.startswith(("refs/heads/", "refs/remotes/")) else "refs/heads/" + ref
    exact = git_run("show-ref", "--verify", "--hash", branch)
    if exact.returncode or exact.stdout.decode().strip() != tip:
        raise ValueError(f"Missing or ambiguous branch {ref!r}. Use its full ref or a pinned commit ID")
    return tip, False


def paths(*args):
    return {os.fsdecode(name) for name in git(*args).split(b"\0") if name}


def changed(*refs, repo=None):
    # Compare Git objects or the index only. An unstaged diff can execute clean filters.
    if not refs:
        raise ValueError("Expected a commit range or cached comparison")
    data = git("diff", "--no-ext-diff", "--no-textconv", "--no-renames",
               "--ignore-submodules=none", "--name-only", "-z", *refs, "--", repo=repo)
    return {os.fsdecode(name) for name in data.split(b"\0") if name}


def staged_paths(repo=None):
    # An intent entry can represent either a new path or a tracked deletion.
    return (changed("--cached", "--ita-visible-in-index", repo=repo)
            | changed("--cached", "--ita-invisible-in-index", repo=repo))


def inventory_digest(inventory):
    """Pin path-level evidence alongside the existing worktree identity."""
    return hashlib.sha256(json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def capture(against=None, commits=None, *, from_empty=False):
    if type(from_empty) is not bool or (from_empty and (against is not None or commits is not None)):
        raise ValueError("Expected one comparison base")
    if commits:
        if git("rev-parse", "--show-prefix").strip():
            raise ValueError("Run from the repository root")
        check_replacements()
        base, head = map(commit, commits)
        files = changed(base, head)
        return dict(kind="range", refs=commits, base=base, head=head,
                    snapshot=head, files=sorted(files))
    inventory = {}
    snapshot = working_snapshot(inventory=inventory)
    if git("ls-files", "-u"):
        raise ValueError("Unresolved index entries")
    if any(row.startswith(b"S ") or row[:1].islower()
           for row in git("ls-files", "-v", "-z").split(b"\0")):
        raise ValueError("Skipped or assume-unchanged paths require explicit inspection")
    files = set(raw_index_changes())
    files.update(paths("ls-files", "-z", "--others", "--exclude-standard"))
    base = head = None
    tip = None
    if git_run("rev-parse", "-q", "--verify", "HEAD").returncode == 0:
        base = head = commit("HEAD")
        if from_empty:
            base = None
            files.update(paths("ls-tree", "-r", "--name-only", "-z", head))
        elif against is not None:
            tip, pinned = comparison_tip(against)
            bases = [tip] if pinned else git("merge-base", "--all", head, tip).decode().splitlines()
            if len(bases) != 1:
                raise ValueError("Select one merge base")
            base = bases[0]
            files.update(changed(base, head))
    elif against is not None:
        raise ValueError("Branch comparison requires HEAD")
    files.update(staged_paths())
    if snapshot != working_snapshot():
        raise ValueError("Checkout changed during inventory")
    target = dict(kind="local", against=against, tip=tip, base=base, head=head,
                  inventory_sha256=inventory_digest(inventory),
                  snapshot=snapshot, files=sorted(files))
    if from_empty:
        target["from_empty"] = True
    return target


def confirm(target):
    refs = target.get("refs")
    if refs is not None and (not isinstance(refs, list) or len(refs) != 2):
        raise ValueError("Expected two local revisions")
    current = capture(target.get("against"), target.get("refs"),
                      from_empty=target.get("from_empty", False))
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
    mode.add_argument("--from-empty", action="store_true",
                      help="Include the whole project when the original branch was unborn")
    mode.add_argument("--range", nargs=2, dest="commits", metavar=("BASE", "END"), action=SelectOnce)
    mode.add_argument("--check", metavar="TARGET", action=SelectOnce)
    args = parser.parse_args()
    try:
        if args.check is not None:
            if not args.check.strip():
                raise ValueError("Missing target path")
            confirm(load(args.check))
        else:
            print(json.dumps(capture(args.against, args.commits, from_empty=args.from_empty), indent=2))
    except (ValueError, OSError, TypeError, AttributeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"BLOCKED: {exc}")

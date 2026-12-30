"""Store and locate immutable private ship attempts. Never authorize a resume."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

sys.dont_write_bytecode = True
from check_review import require, text
from review_snapshot import check_root, git, load

MANIFEST = "manifest.json"
REQUIRED = {
    "build": {"state.json", "approvals.json", "checkpoint.json"},
    "verify": {"target.json", "contents.tar", "evidence.json", "receipt.json", "gate.log"},
    "review": {"review.json", "raw.json", "decision.json"},
    "delivery": {"inventory.json", "metadata.diff"},
}


def label(value):
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,150}", value)
            and not value.endswith("."), "Expected a single portable name")
    return value


def project_key():
    check_root()
    common = git("rev-parse", "--path-format=absolute", "--git-common-dir").removesuffix(b"\n")
    path = Path(os.fsdecode(common)).resolve(strict=True)
    return hashlib.sha256(os.fsencode(path)).hexdigest()


def private(path, *, file=False):
    info = path.lstat()
    if file:
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "Expected a private ordinary file")
    else:
        require(stat.S_ISDIR(info.st_mode), "Expected a private directory without links")
    require(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == (0o600 if file else 0o700),
            "Owner-only access required (0700 directories, 0600 files)")
    if sys.platform == "darwin":
        # Mode bits alone do not describe Darwin extended ACL grants.
        permissions = subprocess.check_output(["/bin/ls", "-lde", str(path)])
        require(b" allow " not in permissions, "Cannot verify extended permissions")


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def directory(path, create):
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
    private(path)
    if create:
        sync_directory(path.parent)
    return path


def git_marker(node, *, in_home):
    marker = node / ".git"
    try:
        info = marker.lstat()
    except FileNotFoundError:
        return False
    # Codex on Linux mounts an empty read-only directory here at a writable
    # sandbox root. Files, links, ordinary directories and real Git data block.
    placeholder = (in_home and sys.platform == "linux" and stat.S_ISDIR(info.st_mode)
                   and marker.is_mount() and os.statvfs(marker).f_flag & os.ST_RDONLY
                   and not any(marker.iterdir()))
    return not placeholder


def storage(root, spec, create):
    require(os.name == "posix", "Owner-only permissions cannot be verified on this platform")
    key = project_key()
    home = Path.home()
    root = root if root is not None else home / ".yadl" / "handoffs"
    require(root.is_absolute() and ".." not in root.parts and root != Path(root.anchor),
            "Provide an absolute durable local path")
    temporary = [Path("/tmp"), Path("/var/tmp"),
                 Path("/private/tmp"), Path("/private/var/tmp"), Path("/private/var/folders"),
                 Path("/dev/shm"), Path("/run")]
    temporary.extend(Path(os.environ[k]).resolve() for k in ("TMPDIR", "TEMP", "TMP") if os.environ.get(k))
    require(root.anchor == "/" and not any(root.is_relative_to(p) for p in temporary),
            "Temporary storage is not durable")
    require(not root.is_relative_to(Path.cwd()), "Keep handoffs outside the checkout")
    home_store = root.is_relative_to(home)
    require(not home_store or home != Path("/"), "Expected a dedicated user home")
    for node in [*reversed(root.parents), root]:
        # Trust the machine above an existing user home. Still check every
        # component for links, unsafe permissions, repositories and attempts.
        above_home = home_store and node in home.parents
        managed = not above_home and node != home
        creating = create and managed and not node.exists(follow_symlinks=False)
        if creating:
            node.mkdir(mode=0o700, exist_ok=True)
        info = node.lstat()
        require(stat.S_ISDIR(info.st_mode) and not info.st_mode & 0o022, "Unsafe storage ancestor or link")
        if node == home:
            require(info.st_uid == os.geteuid(), "Home must belong to the current user")
        elif not above_home:
            require(info.st_uid in (0, os.geteuid()), "Unsafe storage ancestor owner")
        # A copied locator is not a store root. Stop at the project key even
        # for interrupted attempts without a completion manifest.
        require(not re.fullmatch(r"[0-9a-fA-F]{64}", node.name)
                and not (node / MANIFEST).exists(follow_symlinks=False),
                "Choose a store root outside saved attempts")
        require(not git_marker(node, in_home=home_store and not above_home)
                and not ((node / "HEAD").exists() and (node / "objects").exists()),
                "Keep handoffs outside repositories")
        if node.is_relative_to(home / ".yadl") or node == root:
            private(node)
        # An interrupted mkdir can leave a visible entry whose parent was
        # never synced. Retry that sync on every write, including custom roots.
        if create and managed and node != node.parent and (creating or os.access(node.parent, os.W_OK)):
            sync_directory(node.parent)
    project = directory(root / key, create)
    return key, directory(project / label(spec), create)


def digest(path, target=None):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
            if target is not None:
                target.write(chunk)
    return value.hexdigest()


def check_records(folder, identity):
    """Check structural bindings. The coordinator verifies the original evidence."""
    phase = identity["phase"]
    for current, names in REQUIRED.items():
        for name in names:
            path = folder / name
            require(path.is_file() and (path.stat().st_size or name == "metadata.diff"),
                    f"Missing {name}")
        if current == phase:
            break
    state = load(folder / "state.json")
    checkpoint = load(folder / "checkpoint.json")
    require(checkpoint["spec"] == identity["spec"] and state["cycle"] == identity["cycle"]
            and checkpoint["phase"] == phase and isinstance(state["history"], list)
            and checkpoint["revision"] == state["revision"] and checkpoint["bolt"] == state["bolt"]
            and checkpoint["base"] == state["base"] and load(folder / "approvals.json"),
            "Scope or approval record mismatch")
    if phase == "build":
        return
    target = load(folder / "target.json")
    evidence = load(folder / "evidence.json")
    receipt = load(folder / "receipt.json")
    require(text(target["snapshot"]) and receipt["snapshot"] == evidence["snapshot"] == checkpoint["snapshot"]
            and receipt["snapshot"] in (target["snapshot"], target.get("head"))
            and receipt["spec_sha256"] == evidence["spec_sha256"]
            and receipt["revision"] == state["revision"] and receipt["bolt"] == evidence["bolt"] == state["bolt"]
            and target["base"] == state["base"], "Mismatched verification record")
    if phase == "verify":
        return
    decision = load(folder / "decision.json")
    event = decision["event"]
    require(receipt["verdict"] == "PASS" and decision["spec"] == identity["spec"]
            and decision["cycle"] == identity["cycle"] and event["snapshot"] == target["snapshot"]
            and event["verifier"] == state["verifier"] and event["outcome"] == decision["action"]
            and (phase != "delivery" or decision["action"] == "deliver")
            and load(folder / "review.json") and load(folder / "raw.json"), "Mismatched review record")


def save(parent, identity, source):
    require(source.is_absolute() and ".." not in source.parts and source.resolve(strict=True) == source,
            "Use an ordinary absolute staging path without links")
    private(source)
    files = sorted(source.iterdir())
    require(files and not source.is_relative_to(parent) and not parent.is_relative_to(source),
            "Use a separate private staging directory")
    for path in files:
        label(path.name)
        require(path.name.casefold() != MANIFEST, "Reserved manifest name")
        private(path, file=True)
    check_records(source, identity)
    cycle = directory(parent / identity["cycle"], True)
    attempt = cycle / identity["attempt"]
    attempt.mkdir(mode=0o700)  # Exclusive reservation. Never reuse even an interrupted name.
    private(attempt)
    sync_directory(cycle)
    hashes = {}
    for path in files:
        dest = attempt / path.name
        with dest.open("xb") as output:
            hashes[path.name] = digest(path, output)
            output.flush()
            os.fsync(output.fileno())
        private(dest, file=True)
        require(hashes[path.name] == digest(path), "Source changed during save")
    require(sorted(source.iterdir()) == files, "Staging inventory changed")
    check_records(attempt, identity)
    # Only the last atomic rename marks this attempt complete.
    temporary = attempt / ".pending"
    with temporary.open("xb") as output:
        output.write(json.dumps(dict(identity, files=hashes), sort_keys=True).encode())
        output.flush()
        os.fsync(output.fileno())
    private(temporary, file=True)
    sync_directory(attempt)
    temporary.rename(attempt / MANIFEST)
    sync_directory(attempt)
    return attempt


def attempts(parent, cycle=None, attempt=None):
    found = []
    for folder in ([parent / cycle] if cycle else sorted(parent.iterdir())):
        private(folder)
        label(folder.name)
        for path in ([folder / attempt] if attempt else sorted(folder.iterdir())):
            private(path)
            label(path.name)
            found.append(path)
    return found


def recover(path, key, spec):
    manifest = path / MANIFEST
    private(manifest, file=True)
    data = load(manifest)
    require(data["project"] == key and data["spec"] == spec and data["cycle"] == path.parent.name
            and data["attempt"] == path.name and data["phase"] in REQUIRED, "Wrong attempt identity")
    files = data["files"]
    require(isinstance(files, dict) and set(files) | {MANIFEST} == {p.name for p in path.iterdir()},
            "Incomplete or changed inventory")
    for name, value in files.items():
        item = path / label(name)
        private(item, file=True)
        require(digest(item) == value, f"Changed evidence: {name}")
    check_records(path, data)
    return dict(data, locator=str(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("spec")
    parser.add_argument("--root", type=Path, help="Owner-supplied durable absolute directory")
    parser.add_argument("--cycle")
    parser.add_argument("--attempt")
    parser.add_argument("--phase", choices=REQUIRED)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--prepare", action="store_true")
    action.add_argument("--save", type=Path, metavar="PRIVATE_STAGE")
    action.add_argument("--list", action="store_true")
    action.add_argument("--recover", action="store_true")
    args = parser.parse_args()
    for name in (args.cycle, args.attempt):
        if name is not None:
            label(name)
    require(not args.attempt or args.cycle, "Choose a cycle before an attempt")
    require(not args.phase or args.save, "Phase belongs to save")
    require(not args.save or args.phase and args.cycle and args.attempt, "Specify cycle, attempt and phase")
    label(args.spec)
    os.umask(0o077)
    key, parent = storage(args.root, args.spec, args.prepare or args.save)
    result = dict(project=key, locator=str(parent))
    if args.save:
        identity = dict(project=key, spec=args.spec, cycle=args.cycle, attempt=args.attempt, phase=args.phase)
        result = recover(save(parent, identity, args.save), key, args.spec)
    elif args.list or args.recover:
        paths = attempts(parent, args.cycle, args.attempt)
        if args.list:
            result = [dict(cycle=p.parent.name, attempt=p.name,
                           sealed=(p / MANIFEST).exists(follow_symlinks=False)
                           and stat.S_ISREG((p / MANIFEST).lstat().st_mode)) for p in paths]
        else:
            require(len(paths) == 1, "Choose one unambiguous cycle and attempt")
            result = recover(paths[0], key, args.spec)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, AttributeError, TypeError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"BLOCKED: {error}. Preserve attempts and supply a safe owner-controlled store.")

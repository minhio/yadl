"""Show staged and raw working changes at a fixed local Standard target.

Use --discover for the builder. Replay with the full base ID or --unborn,
plus --snapshot and --inventory.
Requires UTF-8 text up to 128 KiB and 4096 lines per version, 256 KiB per report.
"""
import argparse
import difflib
import io
import itertools
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import delivery
import review_snapshot as snapshot


MAX_BYTES = 128 * 1024
MAX_LINES = 4096
MAX_REPORT = 256 * 1024
ABSENT = ("absent", [])


def current_branch():
    ref = snapshot.git_run("symbolic-ref", "-q", "HEAD")
    if ref.returncode not in (0, 1):
        raise ValueError("Cannot identify branch")
    return os.fsdecode(ref.stdout.rstrip()) if not ref.returncode else None


def current_head():
    # capture() checks that an absent HEAD really is an unborn branch.
    return snapshot.git_run("rev-parse", "-q", "--verify", "HEAD").stdout.decode().strip() or None


def rule_paths():
    # Hints only. Read the applicable rules from the checkout.
    return sorted(snapshot.paths("ls-files", "--cached", "--others", "--exclude-standard", "-z",
                                 "--", "AGENTS.md", "*/AGENTS.md", "CLAUDE.md", "*/CLAUDE.md",
                                 "GEMINI.md", "*/GEMINI.md", ".github/copilot-instructions.md",
                                 ".github/instructions/*", ".agents/rules/*", ".cursor/rules/*"))


def entries(*args, oid_field):
    result = {}
    for row in snapshot.git(*args, "-z").split(b"\0"):
        if row:
            header, name = row.split(b"\t", 1)
            fields = header.decode("ascii").split()
            result[os.fsdecode(name)] = fields[0], fields[oid_field]
    return result


def version(mode, data):
    if len(data) > MAX_BYTES:
        raise ValueError(f"File exceeds {MAX_BYTES} bytes")
    if b"\0" in data:
        raise ValueError("Binary content requires separate inspection")
    lines = list(io.StringIO(data.decode("utf-8")))
    if len(lines) > MAX_LINES:
        raise ValueError(f"File exceeds {MAX_LINES} lines")
    return mode, lines


def stored(entry):
    if entry is None:
        return ABSENT
    mode, oid = entry
    if mode not in ("100644", "100755", "120000"):
        raise ValueError(f"Unsupported Git mode {mode}")
    if int(snapshot.git("cat-file", "-s", oid)) > MAX_BYTES:
        raise ValueError(f"Blob exceeds {MAX_BYTES} bytes")
    return version(mode, snapshot.git("cat-file", "blob", oid))


def working(path):
    try:
        mode = path.lstat().st_mode
    except (FileNotFoundError, NotADirectoryError):
        return ABSENT
    if stat.S_ISDIR(mode):
        return "directory", []
    if stat.S_ISLNK(mode):
        return version("120000", os.fsencode(os.readlink(path)))
    if not stat.S_ISREG(mode):
        raise ValueError("Special file requires separate inspection")
    with path.open("rb") as stream:
        return version(f"10{stat.S_IMODE(mode):04o}", stream.read(MAX_BYTES + 1))


def compare(label, old, new):
    if old == new:
        return
    yield f"  {label} ({old[0]} -> {new[0]})"
    # Replace the two filename headers with the layer and exact modes above.
    for line in itertools.islice(difflib.unified_diff(old[1], new[1]), 2, None):
        body = line.removesuffix("\n")
        if body[1:].startswith("[escaped] ") or not body.expandtabs().isprintable():
            body = body[0] + "[escaped] " + ascii(body[1:])
        yield body
        if not line.endswith("\n"):
            yield r"\ No newline at end of file"


def render(target):
    base = target["head"]
    yield f"base {base or 'unborn'}"
    yield f"snapshot {target['snapshot']}"
    yield f"inventory_sha256 {target['inventory_sha256']}"
    yield f"Changed paths: {len(target['files'])}. Ignored untracked files excluded. Review callers separately."
    if not target["files"]:
        return

    tree = entries("ls-tree", "-r", base, oid_field=2) if base else {}
    index = entries("ls-files", "--stage", oid_field=1)
    others = snapshot.paths("ls-files", "-z", "--others", "--exclude-standard")
    # Intent placeholders appear as empty blobs in ls-files. Recover real
    # staged membership, including deletions followed by an intent to re-add.
    added = snapshot.changed("--cached", "--ita-invisible-in-index", "--diff-filter=A")
    deleted = snapshot.changed("--cached", "--ita-invisible-in-index", "--diff-filter=D")
    staged = (tree.keys() - deleted) | added
    listings = {}
    ignore_case = snapshot.folds_case(None)
    for name in target["files"]:
        yield json.dumps(name)
        try:
            before = stored(tree.get(name))
            if name in index and name not in staged:
                yield f"  intent-to-add {index[name][0]}"
                cached = ABSENT
            else:
                cached = before if tree.get(name) == index.get(name) else stored(index.get(name))
            yield from compare("base -> index", before, cached)
            # Never read an ignored replacement at a staged deletion.
            if name in index or name in others:
                path = snapshot.checked_path(Path("."), Path(name), listings, ignore_case)
                after = working(path)
                label = "index -> working" + (" (untracked)" if name in others else "")
                yield from compare(label, cached, after)
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            raise ValueError(f"{json.dumps(name)} — {error}") from error


def checked_report(target, preface=()):
    """Render the supplied target, withholding the entire report on drift or overflow."""
    report = bytearray()
    for line in itertools.chain(preface, render(target)):
        report.extend((line + "\n").encode("utf-8"))
        if len(report) > MAX_REPORT:
            raise ValueError(f"Report exceeds {MAX_REPORT} bytes. Inspect layers separately.")
    snapshot.confirm(target)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    selector = parser.add_mutually_exclusive_group(required=True)
    selector.add_argument("--discover", action="store_true", help="Include Python version, branch and rule paths")
    selector.add_argument("--against", action=snapshot.SelectOnce, metavar="HEAD_OR_FULL_ID")
    selector.add_argument("--unborn", action="store_true")
    parser.add_argument("--snapshot", action=snapshot.SelectOnce)
    parser.add_argument("--inventory", action=snapshot.SelectOnce, metavar="INVENTORY_SHA256")
    args = parser.parse_args()
    base = args.against
    if args.discover:
        branch = current_branch()
        base = current_head()
    elif base is not None:
        head = snapshot.commit("HEAD")
        if base not in ("HEAD", head):
            raise ValueError("Expected HEAD or the full starting commit")
        base = head
    target = snapshot.capture(against=base)
    delivery.check_base(target, base)
    if args.snapshot is not None and args.snapshot != target["snapshot"]:
        raise ValueError("Working snapshot differs from the requested target")
    if args.inventory is not None and args.inventory != target["inventory_sha256"]:
        raise ValueError("Inventory differs from the requested target")

    preface = ()
    if args.discover:
        preface = (f"python {sys.version.split()[0]}", f"branch {json.dumps(branch)}",
                   f"rule_paths {json.dumps(rule_paths())}")
    report = checked_report(target, preface)
    if args.discover and current_branch() != branch:
        raise ValueError("Git branch changed during discovery")
    sys.stdout.buffer.write(report)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"BLOCKED: {exc}")

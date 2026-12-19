"""Compare the checked-out PR merge or merge group with its event base."""
import json
import os
import re
import subprocess
import sys


DISTRIBUTED = {
    "plugin.json", "package.json", "hooks.json",
    "scripts/destructive-guard.sh", "scripts/destructive-guard.py",
}
PREFIXES = ("skills/", "agents/", "hooks/", "extensions/", "plugins/", "assets/",
            ".claude-plugin/", ".cursor-plugin/")


def version(ref):
    manifest = json.loads(subprocess.check_output(["git", "show", f"{ref}:plugin.json"]))
    value = manifest["version"]
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", value):
        raise ValueError(f"Invalid MAJOR.MINOR.PATCH version {value!r}")
    return tuple(map(int, value.split(".")))


def main(base):
    # Use both endpoints of a move and literal paths even for quoted filenames.
    raw = subprocess.check_output(
        ["git", "diff", "--no-renames", "--name-only", "-z", f"{base}...HEAD"]
    )
    paths = [os.fsdecode(path) for path in raw.split(b"\0") if path]
    touched = [p for p in paths if p in DISTRIBUTED or p.startswith(PREFIXES)]
    if not touched:
        print("Repository-only change.")
        return
    old, new = version(base), version("HEAD")
    if new <= old:
        sys.exit(f"Distributed changes {touched[:5]!r} require a version above {old}. "
                 "Bump plugin.json and run ./scripts/sync.sh.")
    print(f"Version increased from {old} to {new}.")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1]:
        sys.exit("Usage: python3 scripts/check_version.py BASE_COMMIT")
    main(sys.argv[1])

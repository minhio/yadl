"""Compare the checked-out PR merge or merge group with its event base."""
import hashlib
import json
import os
import re
import subprocess
import sys


DISTRIBUTED = {"plugin.json", "package.json"}
PREFIXES = ("skills/", "agents/", "assets/", ".claude-plugin/", ".cursor-plugin/")
RESOURCES = "skills/init-repo/resources"
HISTORY = f"{RESOURCES}/verifier-history.json"
HISTORY_COPIES = {f"skills/{skill}/resources/verifier-history.json"
                  for skill in ("quick", "spec", "ship", "review")}
VERIFIER_TEMPLATE = re.compile(r"[a-z0-9][a-z0-9-]*-verifier(?:\.agent)?\.template\.(?:md|toml)")


def version(ref):
    manifest = json.loads(subprocess.check_output(["git", "show", f"{ref}:plugin.json"]))
    value = manifest["version"]
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", value):
        raise ValueError(f"Invalid MAJOR.MINOR.PATCH version {value!r}")
    return tuple(map(int, value.split(".")))


def committed_bytes(ref, path):
    result = subprocess.run(["git", "show", f"{ref}:{path}"], capture_output=True)
    if result.returncode:
        sys.exit(f"Missing {path} in {ref}.")
    return result.stdout


def check_verifier_history(base):
    raw_head = committed_bytes("HEAD", HISTORY)
    for copy in sorted(HISTORY_COPIES):
        if committed_bytes("HEAD", copy) != raw_head:
            sys.exit(f"{copy} drifted from {HISTORY}. Run ./scripts/sync.sh.")
    head_history = json.loads(raw_head)
    if not isinstance(head_history, dict):
        sys.exit(f"{HISTORY}: expected a JSON object mapping templates to digest lists.")
    merge_base = subprocess.check_output(["git", "merge-base", base, "HEAD"], text=True).strip()
    base_history = json.loads(committed_bytes(merge_base, HISTORY))
    entries = subprocess.check_output(["git", "ls-tree", "-z", f"HEAD:{RESOURCES}"])
    # Only regular files count. A directory or symbolic link cannot revive a retired template.
    regular_files = {
        os.fsdecode(entry.split(b"\t", 1)[1])
        for entry in entries.split(b"\0") if entry.startswith(b"100")
    }
    active_templates = {name for name in regular_files if VERIFIER_TEMPLATE.fullmatch(name)}
    for template in base_history.keys() - head_history.keys():
        sys.exit(f"{HISTORY}: missing released verifier history for {template!r}.")
    for template in active_templates - head_history.keys():
        sys.exit(f"{HISTORY}: missing verifier history for {template!r}.")
    for template, head_digests in sorted(head_history.items()):
        if (not isinstance(head_digests, list) or not head_digests
                or any(not isinstance(d, str) or not re.fullmatch(r"[0-9a-f]{64}", d)
                       for d in head_digests)):
            sys.exit(f"{HISTORY}: expected SHA-256 digests for {template!r}.")
        base_digests = base_history.get(template, [])
        if head_digests[:len(base_digests)] != base_digests:
            sys.exit(f"{HISTORY}: released verifier digests modified or removed for {template!r}.")
        active = template in active_templates
        added = len(head_digests) - len(base_digests)
        if not active and added != 0:
            if template in regular_files:
                sys.exit(f"{HISTORY}: {template!r} is not a verifier template.")
            sys.exit(f"{HISTORY}: retired template {template!r} cannot add new verifier digests (+{added}).")
        if active and added > 1:
            sys.exit(f"{HISTORY}: {template!r} added {added} digests since {base} "
                     "(at most 1 allowed per release; prune intermediate draft hashes and run ./scripts/sync.sh).")
        if active:
            if added and base_digests and head_digests[-1] == base_digests[-1]:
                sys.exit(f"{HISTORY}: unchanged fingerprint appended for {template!r}.")
            profile = committed_bytes("HEAD", f"{RESOURCES}/{template}")
            if head_digests[-1] != hashlib.sha256(profile).hexdigest():
                sys.exit(f"{HISTORY}: current fingerprint does not match committed {template!r}.")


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
    template_changed = any(
        directory == RESOURCES and VERIFIER_TEMPLATE.fullmatch(name)
        for directory, _, name in (path.rpartition("/") for path in paths)
    )
    if HISTORY in paths or HISTORY_COPIES.intersection(paths) or template_changed:
        check_verifier_history(base)
    print(f"Version increased from {old} to {new}.")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1]:
        sys.exit("Usage: python3 scripts/check_version.py BASE_COMMIT")
    main(sys.argv[1])

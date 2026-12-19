"""Inspect one existing project verifier. Only --apply can refresh a known copy."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile


RESOURCES = Path(__file__).resolve().parents[1] / "resources"
PROFILES = {
    "antigravity": (".agents/agents/yadl-verifier.md", "agy-verifier.template.md"),
    "claude-code": (".claude/agents/yadl-verifier.md", "claude-verifier.template.md"),
    "codex": (".codex/agents/yadl-verifier.toml", "codex-verifier.template.toml"),
    "cursor": (".cursor/agents/yadl-verifier.md", "claude-verifier.template.md"),
    "github-copilot": (".github/agents/yadl-verifier.agent.md", "copilot-verifier.agent.template.md"),
    "opencode": (".opencode/agents/yadl-verifier.md", "opencode-verifier.template.md"),
}


def digest(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def profile_stat(path):
    for part in (*reversed(path.parents), path):
        info = part.lstat()
        reparse = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        if stat.S_ISLNK(info.st_mode) or reparse:
            raise ValueError(f"linked path {part}")
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("expected a regular file with no other links")
    return info


def refresh(path, template, apply, legacy=False):
    try:
        info = profile_stat(path)
    except FileNotFoundError:
        return "missing"
    original = path.read_bytes()
    latest = (RESOURCES / template).read_bytes()
    history = json.loads((RESOURCES / "verifier-history.json").read_text(encoding="utf-8"))
    known = history[template]
    if digest(latest) != known[-1]:
        raise ValueError("bundled template differs from the release record")
    # Compare old registrations under the new name, retaining the old name on disk.
    comparable = original
    if legacy and template != "opencode-verifier.template.md":
        toml = path.suffix == ".toml"
        old = b'name = "verifier"' if toml else b'name: verifier'
        new = old.replace(b"verifier", b"yadl-verifier")
        prefix = b"" if toml else b"---\n"
        if not original.replace(b"\r\n", b"\n").startswith(prefix + old + b"\n"):
            return "custom or unknown, preserved"
        comparable = original.replace(old, new, 1)
        latest = latest.replace(new, old, 1)
    installed = digest(comparable)
    if installed == known[-1]:
        return "current"
    if installed not in known[:-1]:
        return "custom or unknown, preserved"
    if not apply:
        return "outdated"

    if not info.st_mode & stat.S_IWUSR:
        raise ValueError("read-only profile")
    if b"\r\n" in original:
        latest = latest.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    output = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(output.name)
    try:
        with output:
            output.write(latest)
        temp.chmod(stat.S_IMODE(info.st_mode))
        current = profile_stat(path)
        if not os.path.samestat(current, info) or current.st_mode != info.st_mode or path.read_bytes() != original:
            raise ValueError("profile changed during repair")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return "refreshed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", choices=PROFILES)
    parser.add_argument("--legacy", action="store_true", help="Check the original verifier filename")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    path, template = PROFILES[args.host]
    if args.legacy:
        path = path.replace("/yadl-verifier.", "/verifier.")
    try:
        print(f"{path}: {refresh(Path(path), template, args.apply, args.legacy)}")
    except (OSError, ValueError, KeyError, IndexError) as error:
        parser.exit(1, f"{path}: skipped ({error})\n")


if __name__ == "__main__":
    main()

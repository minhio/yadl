"""Print a non-blocking reminder for a recognized outdated project verifier."""
import argparse
import hashlib
import json
from pathlib import Path
import stat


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


def known_profiles(template):
    history = json.loads((RESOURCES / "verifier-history.json").read_text(encoding="utf-8"))
    return history[template]


def project_path(filename, legacy):
    return Path(filename.replace("/yadl-verifier.", "/verifier.") if legacy else filename)


def classify(original, template, legacy, known):
    # Compare both generations using the name in current project templates.
    if legacy and template != "opencode-verifier.template.md":
        original = original.replace(b"\r\n", b"\n")
        old, new = name_fields(template)
        if not original.startswith(old + b"\n"):
            return "custom or unknown, preserved"
        original = original.replace(old, new, 1)
    installed = digest(original)
    if installed == known[-1]:
        return "current"
    if installed in known[:-1]:
        return "outdated"
    return "custom or unknown, preserved"


def name_fields(template):
    old = b'name = "verifier"' if template.endswith(".toml") else b'---\nname: verifier'
    return old, old.replace(b"verifier", b"yadl-verifier")


def reminder(host):
    if host == "pi":
        return
    filename, template = PROFILES[host]
    known = known_profiles(template)
    matches = []
    for legacy in (False, True):
        path = project_path(filename, legacy)
        try:
            profile_stat(path)
        except FileNotFoundError:
            continue
        status = classify(path.read_bytes(), template, legacy, known)
        if status in ("current", "outdated"):
            matches.append((path, status))
    # Repair skips ambiguous duplicate registrations.
    if len(matches) == 1 and matches[0][1] == "outdated":
        print(f"Your YADL project verifier ({matches[0][0]}) is outdated. "
              "Ask init-repo to refresh only the existing YADL project verifier.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", choices=[*PROFILES, "pi"])
    try:
        reminder(parser.parse_args().host)
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        # Unreadable or unrecognized inputs are not evidence of a stale verifier.
        pass

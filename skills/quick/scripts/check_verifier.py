"""Print a non-blocking reminder for a recognized outdated or retired project verifier."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat


RESOURCES = Path(__file__).resolve().parents[1] / "resources"
PROFILES = {
    "claude-code": (".claude/agents/yadl-verifier.md", "claude-verifier.template.md"),
    "codex": (".codex/agents/yadl-verifier.toml", "codex-verifier.template.toml"),
    "cursor": (".cursor/agents/yadl-verifier.md", "claude-verifier.template.md"),
    "github-copilot": (".github/agents/yadl-verifier.agent.md", "copilot-verifier.agent.template.md"),
    "opencode": (".opencode/agents/yadl-verifier.md", "opencode-verifier.template.md"),
}
RETIRED = {
    "antigravity": (".agents/agents/yadl-verifier.md", "agy-verifier.template.md"),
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


def sibling_path(path, legacy):
    name = f"yadl-{path.name}" if legacy else path.name[len("yadl-"):]
    return path.with_name(name)


def classify(original, template, legacy, known, *, retired=False):
    # Compare both generations using the name in current project templates.
    if legacy and template != "opencode-verifier.template.md":
        original = original.replace(b"\r\n", b"\n")
        old, new = name_fields(template)
        if not original.startswith(old + b"\n"):
            return "custom or unknown, preserved"
        original = original.replace(old, new, 1)
    installed = digest(original)
    if retired:
        return "retired" if installed in known else "custom or unknown, preserved"
    if installed == known[-1]:
        return "current"
    if installed in known[:-1]:
        return "outdated"
    return "custom or unknown, preserved"


def sibling_aliases_target(sibling, info):
    sib_info = sibling.lstat()
    reparse = getattr(sib_info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    return bool(stat.S_ISLNK(sib_info.st_mode) or reparse) and os.path.samestat(sibling.stat(), info)


def sibling_conflict(path, info, template, legacy, known, *, retired=False, allow_unreadable=False):
    sibling = sibling_path(path, legacy)
    try:
        if retired and sibling_aliases_target(sibling, info):
            return f"linked sibling alias ({sibling})"
        profile_stat(sibling)
        raw = sibling.read_bytes()
    except (FileNotFoundError, ValueError):
        # Missing or unmanaged siblings (including unrelated links) are safe to leave alone.
        return None
    except OSError:
        if allow_unreadable:
            return None
        return f"unreadable sibling profile ({sibling})"
    # A copied sibling may retain either name. Only the repair target must match its filename.
    for legacy_name in (False, True):
        status = classify(raw, template, legacy_name, known, retired=retired)
        if status in ("current", "outdated", "retired"):
            return f"duplicate YADL profile ({sibling})"
    return None


def name_fields(template):
    old = b'name = "verifier"' if template.endswith(".toml") else b'---\nname: verifier'
    return old, old.replace(b"verifier", b"yadl-verifier")


def reminder(host):
    if host == "pi":
        return
    retired = host in RETIRED
    filename, template = (RETIRED if retired else PROFILES)[host]
    known = known_profiles(template)
    for legacy in (False, True):
        path = project_path(filename, legacy)
        try:
            info = profile_stat(path)
            raw = path.read_bytes()
        except (OSError, ValueError):
            continue
        status = classify(raw, template, legacy, known, retired=retired)
        if status not in ("outdated", "retired"):
            continue
        if sibling_conflict(path, info, template, legacy, known,
                            retired=retired, allow_unreadable=True):
            return
        if status == "retired":
            print(f"Your YADL project verifier ({path}) is retired (legacy custom-agent search "
                  "tools were no-ops in Antigravity CLI 1.6.1). Use built-in research with "
                  "Terminal Sandbox enabled after confirming read-only search access, and ask "
                  "init-repo to remove only the retired YADL Antigravity verifier.")
        else:
            skill = "$init-repo" if host == "codex" else "init-repo"
            print(f"Your YADL project verifier ({path}) is outdated. "
                  f"Ask {skill} to refresh only this project verifier.")
        return


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", choices=[*PROFILES, *RETIRED, "pi"])
    try:
        reminder(parser.parse_args().host)
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        # Unreadable or unrecognized inputs are not evidence of a stale verifier.
        pass

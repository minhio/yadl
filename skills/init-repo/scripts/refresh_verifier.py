"""Inspect one existing project verifier. Only --apply can refresh a known copy."""
import argparse
import os
from pathlib import Path
import stat
import sys
import tempfile

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from check_verifier import (PROFILES, RESOURCES, classify, digest, known_profiles,
                            name_fields, profile_stat, project_path)


def refresh(path, template, apply, legacy=False):
    try:
        info = profile_stat(path)
    except FileNotFoundError:
        return "missing"
    original = path.read_bytes()
    latest = (RESOURCES / template).read_bytes().replace(b"\r\n", b"\n")
    known = known_profiles(template)
    if digest(latest) != known[-1]:
        raise ValueError("bundled template differs from the release record")
    status = classify(original, template, legacy, known)
    if not apply or status != "outdated":
        return status
    if legacy and template != "opencode-verifier.template.md":
        old, new = name_fields(template)
        latest = latest.replace(new, old, 1)

    if not info.st_mode & stat.S_IWUSR:
        raise ValueError("read-only profile")
    if b"\r\n" in original:
        latest = latest.replace(b"\n", b"\r\n")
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
    filename, template = PROFILES[args.host]
    path = project_path(filename, args.legacy)
    try:
        print(f"{path}: {refresh(path, template, args.apply, args.legacy)}")
    except (OSError, ValueError, KeyError, IndexError) as error:
        parser.exit(1, f"{path}: skipped ({error})\n")


if __name__ == "__main__":
    main()

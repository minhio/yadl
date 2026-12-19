"""Print a lossless-by-value hook merge for review. Never write project files."""
import argparse
import json
from pathlib import Path


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON keys require manual reconciliation")
    return result


def merge(existing, template, path=""):
    if isinstance(template, dict) and isinstance(existing, dict):
        out = existing.copy()
        for key, value in template.items():
            out[key] = merge(out[key], value, f"{path}/{key}") if key in out else value
        return out
    if isinstance(existing, list) and isinstance(template, list):
        out = existing.copy()
        for entry in template:
            guards = [item for item in out if "destructive-guard." in json.dumps(item)]
            if guards and guards != [entry]:
                raise ValueError(f"Review existing YADL handler at {path}")
            if entry not in out:
                out.append(entry)
        return out
    if type(existing) is not type(template) or existing != template:
        raise ValueError(f"Conflicting setting at {path}")
    return existing


def preview(target, template):
    if any(item.is_symlink() for item in (target, *target.parents)):
        raise ValueError("Review symlinks before editing project hooks")
    old = json.loads(target.read_text(encoding="utf-8"), object_pairs_hook=unique_object) if target.exists() else {}
    new = json.loads(template.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    return json.dumps(merge(old, new), ensure_ascii=False, allow_nan=False, indent=2)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("target", type=Path)
    cli.add_argument("template", type=Path)
    args = cli.parse_args()
    try:
        print(preview(args.target, args.template))
    except (OSError, ValueError) as exc:
        cli.error(str(exc))

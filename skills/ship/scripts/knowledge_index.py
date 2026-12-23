"""Read project topic headers. Print a candidate index, check drift or find topics."""
import argparse
import hashlib
from datetime import date
import json
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True
from check_lesson import deleted, local_destination
from check_review import require

CATEGORIES = "architecture decisions patterns gotchas review operations".split()
LISTS = {"tags", "aliases", "paths", "related"}
FIELDS = {"id", "title", "category", "source", "status", "verified"} | LISTS


def relative(value, *, pattern=False):
    return (isinstance(value, str) and value.isprintable() and value == value.strip()
            and not any(c in value for c in "\\:") and (pattern or "*" not in value)
            and all(p not in ("", ".", "..") and p == p.rstrip(" .")
                    for p in value.split("/")))


def safe(path, purpose, *, existing=False):
    require(relative(path), f"Unsafe {purpose}: {path}")
    dest = local_destination(Path.cwd(), path)
    require(dest and (not existing or dest.is_file()), f"Unsafe or missing {purpose}: {path}")
    return dest


def metadata(path, category):
    fields = {}
    with path.open("rb") as stream:
        require(stream.readline().strip() == b"---", "Missing metadata")
        for line in stream:
            if line.strip() == b"---":
                break
            key, sep, value = line.decode("utf-8").strip().partition(": ")
            require(sep and key not in fields and value.strip() and value.isprintable(),
                    f"Invalid metadata field {key}")
            if key in LISTS:
                value = json.loads(value)
                require(isinstance(value, list) and all(isinstance(v, str) and v.strip()
                        and v.isprintable() for v in value), f"Invalid list {key}")
            fields[key] = value
        else:
            raise ValueError("Unclosed metadata")
    require(FIELDS <= fields.keys() <= FIELDS | {"pointer"}, "Check required and unknown fields")
    require(re.fullmatch(r"[A-Za-z][A-Za-z0-9-]*", fields["id"]), "Invalid ID")
    require(fields["category"] == category, "Wrong category")
    require(fields["status"] in ("active", "stale", "retired"), "Invalid status")
    date.fromisoformat(fields["verified"])
    for pattern in fields["paths"]:
        require(relative(pattern, pattern=True), f"Invalid pattern {pattern}")
    if "pointer" in fields:
        target = safe(fields["pointer"], "pointer", existing=True)
        require(target != path, "Self pointer")
    return fields


def catalog(root):
    require(relative(root), f"Unsafe knowledge root: {root}")
    index = safe(root + "/INDEX.md", "index")
    entries = {}
    if index.parent.exists():
        for folder in sorted(index.parent.iterdir()):
            if folder.name == index.name:
                continue
            require(folder.name in CATEGORIES, f"Unexpected category or file: {folder.name}")
            require(not folder.is_symlink() and not folder.is_junction()
                    and not getattr(folder.lstat(), "st_file_attributes", 0) & 0x400
                    and not (folder / ".git").exists(follow_symlinks=False),
                    f"Unsafe category {folder.name}")
            require(folder.is_dir(), f"Invalid category {folder.name}")
            for path in sorted(folder.iterdir()):
                name = path.relative_to(Path.cwd().resolve()).as_posix()
                safe(name, "article", existing=True)
                try:
                    item = metadata(path, folder.name)
                except ValueError as error:
                    raise ValueError(f"{name}: {error}") from error
                key = item["id"].casefold()
                require(key not in entries, f"Duplicate ID in {name}")
                entries[key] = dict(item, file=name)
    for item in entries.values():
        for ref in item["related"]:
            require(ref.casefold() in entries, f"{item['file']}: missing related ID {ref}")
    return index, entries


def cell(value):
    # Keep common search terms and paths readable, without creating Markdown links.
    return "".join(c if c.isalnum() or c in " ./:-" else f"&#{ord(c)};" for c in value)


def render(entries):
    if not entries:
        return ""
    lines = ["# Project knowledge", "",
             "| ID | Topic | Category | Tags and aliases | Paths | Related | Status | Checked | File | Source |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for key in sorted(entries):
        item = entries[key]
        values = [item["id"], item["title"], item["category"], ", ".join(item["tags"] + item["aliases"]),
                  ", ".join(item["paths"]), ", ".join(item["related"]), item["status"], item["verified"],
                  item["file"], item.get("pointer", item["source"])]
        lines.append("| " + " | ".join(map(cell, values)) + " |")
    return "\n".join(lines) + "\n"


def segment_matches(pattern, name):
    """Consume literal pieces once, reserving space for the required suffix."""
    if "*" not in pattern:
        return name == pattern
    prefix, *pieces, suffix = pattern.split("*")
    start, end = len(prefix), len(name) - len(suffix)
    if start > end or not name.startswith(prefix) or not name.endswith(suffix):
        return False
    for piece in pieces:
        pos = name.find(piece, start, end)
        if pos < 0:
            return False
        start = pos + len(piece)
    return True


def matches(pattern, path):
    """Track reachable offsets without backtracking over wildcard choices."""
    names = path.split("/")
    offsets = {0}
    for part in pattern.split("/"):
        if not offsets:
            return False
        if part == "**":
            offsets = range(min(offsets), len(names) + 1)
        else:
            offsets = {i + 1 for i in offsets if i < len(names) and segment_matches(part, names[i])}
    return len(names) in offsets


def find(entries, terms, paths, expand):
    terms = {term.strip().casefold() for term in terms if term.strip()}
    require((terms or paths) and all(relative(p) for p in paths), "Supply terms or relative paths")
    hits = []
    for key, item in entries.items():
        if key in terms:
            hits.append((0, key, "id"))
            continue
        if item["status"] == "retired":
            continue
        words = [item["title"], item["category"], *item["tags"], *item["aliases"]]
        topic = any(t in w.casefold() for t in terms for w in words)
        path = any(matches(pattern, p) for pattern in item["paths"] for p in paths)
        if topic and path:
            hits.append((1, key, "topic+path"))
        elif topic or path:
            hits.append((2, key, "topic" if topic else "path"))
    found = {}
    queue = sorted(hits)
    for _, key, reason in queue:
        if key in found:
            continue
        item = entries[key]
        found[key] = {k: item[k] for k in ("id", "title", "status", "file", "pointer") if k in item}
        found[key]["reason"] = reason
        if expand and item["status"] != "retired":
            for ref in sorted(r.casefold() for r in item["related"]):
                if entries[ref]["status"] != "retired":
                    queue.append((3, ref, "related"))
    return list(found.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".agents/knowledge")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--render", action="store_true")
    action.add_argument("--check", action="store_true")
    action.add_argument("--find", nargs="*", metavar="TERM")
    action.add_argument("--guard", nargs=3, metavar=("ARTICLE", "BEFORE", "INDEX_BEFORE"),
                        help="Check an article and its index against expected SHA-256 or missing")
    parser.add_argument("--path", action="append", default=[])
    parser.add_argument("--expand", action="store_true")
    args = parser.parse_args()
    require(relative(args.root), "Unsafe knowledge root")
    index = safe(args.root + "/INDEX.md", "index")
    actual = index.read_text(encoding="utf-8") if index.exists() else ""
    index, entries = catalog(args.root)
    candidate = render(entries)
    if args.render:
        sys.stdout.buffer.write(candidate.encode())
        return
    require(candidate == actual, f"Missing or stale {index}. Compare --render and use scoped search.")
    if args.guard:
        name, before, previous = args.guard
        require(relative(name) and len(name.split("/")) == 2 and name.split("/")[0] in CATEGORIES,
                "Unsafe article name")
        article = safe(args.root + "/" + name, "article")
        for path, expected in ((article, before), (index, previous)):
            if path.exists():
                require(hashlib.sha256(path.read_bytes()).hexdigest() == expected, f"Conflict: {path}")
            else:
                require(expected == "missing" and not deleted(Path.cwd(), path.relative_to(Path.cwd().resolve())),
                        f"Deleted or changed: {path}")
    if args.find is not None:
        print(json.dumps(find(entries, args.find, args.path, args.expand)))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RecursionError, subprocess.CalledProcessError) as error:
        sys.exit(f"Knowledge lookup blocked: {error}")

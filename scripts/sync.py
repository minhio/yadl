"""Generate standalone assets and validate every distributed copy."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "skills/init-repo/resources"


def read(path):
    return path.read_text(encoding="utf-8")


def encoded(value):
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def generated_files():
    primary = json.loads(read(ROOT / "plugin.json"))
    metadata = {k: primary[k] for k in ("name", "version", "description", "author", "homepage", "license")}
    for name in (".claude-plugin/plugin.json", ".cursor-plugin/plugin.json", "package.json"):
        path = ROOT / name
        extra = {"keywords": primary["keywords"]} if name == "package.json" else {}
        yield path, encoded({**json.loads(read(path)), **metadata, **extra})
    for host in ("claude", "cursor"):
        path = ROOT / f".{host}-plugin/marketplace.json"
        catalog = json.loads(read(path))
        catalog["owner"] = metadata["author"]
        entry = catalog["plugins"][0]
        entry.update({k: metadata[k] for k in ("name", "description")})
        entry.pop("version", None)
        yield path, encoded(catalog)

    for name in ("spec.template.md", "plan.template.json"):
        yield RES / name, read(ROOT / "skills/spec/references" / name)

    history = RES / "verifier-history.json"
    known = json.loads(read(history))
    for path, profile in verifier_profiles():
        yield path, profile
        if path.parent == RES:
            # Use canonical output, never a potentially edited generated copy.
            digest = hashlib.sha256(profile.encode("utf-8")).hexdigest()
            # A rollback is another transition. Preserve the earlier release in place.
            digests = known.setdefault(path.name, [])
            if not digests or digests[-1] != digest:
                digests.append(digest)
    yield history, encoded(known)
    ship = ROOT / "skills/ship"
    knowledge = read(ship / "references/knowledge.md")
    for skill in ("init-repo", "quick", "spec", "review"):
        yield ROOT / "skills" / skill / "references/knowledge.md", knowledge
    # Ship embeds the same reader contract even when installed on its own.
    review = ROOT / "skills/review"
    # Setup must reproduce ship's exact index even in a standalone install.
    for source in (ship / "scripts/knowledge_index.py", ship / "scripts/check_lesson.py",
                   review / "scripts/check_review.py", review / "scripts/review_snapshot.py"):
        yield RES.parent / "scripts" / source.name, read(source)
    yield ship / "review.md", read(review / "SKILL.md")
    for asset in ("references/reader-brief.md", "references/inspection.md",
                  "references/reader.md", "references/report.md", "references/lessons.md",
                  "scripts/review_snapshot.py", "scripts/check_review.py"):
        yield ship / asset, read(review / asset)
    # Each standalone skill can report stale profiles. Only init-repo can write them.
    checker = read(RES.parent / "scripts/check_verifier.py")
    for name in ("quick", "spec", "ship", "review"):
        skill = ROOT / "skills" / name
        yield skill / "resources" / history.name, encoded(known)
        yield skill / "scripts/check_verifier.py", checker


def verifier_profiles():
    rubric = read(ROOT / "skills/ship/references/verifier-rubric.md")
    templates = {
        ROOT / "agents/claude/verifier.md": RES / "claude-verifier.template.md",
        RES / "copilot-verifier.agent.template.md": None,
        RES / "opencode-verifier.template.md": None,
    }
    for path, project_template in templates.items():
        header, _ = read(path).split("\n---\n", 1)
        yield path, header + "\n---\n\n" + rubric
        if project_template is not None:
            project_header = header.replace("name: verifier\n", "name: yadl-verifier\n", 1)
            yield project_template, project_header + "\n---\n\n" + rubric
    toml = RES / "codex-verifier.template.toml"
    header, _, settings = read(toml).split('"""')
    yield toml, header + '"""\n' + rubric.replace("\\", "\\\\").replace('"', '\\"') + '"""' + settings


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    errors = []
    files = list(generated_files())
    for path, expected in files:
        if not path.exists() or path.read_bytes() != expected.encode():
            if args.check:
                errors.append(f"Drift in {path.relative_to(ROOT)}")
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(expected.encode())
    if errors:
        sys.exit("\n".join(errors + ["Run ./scripts/sync.sh to update generated files."]))
    print(f"{'Checked' if args.check else 'Synced'} {len(files)} generated files.")


if __name__ == "__main__":
    main()

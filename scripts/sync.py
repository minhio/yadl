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
    metadata = {k: primary[k] for k in ("name", "version", "description", "author")}
    for name in (".claude-plugin/plugin.json", ".cursor-plugin/plugin.json", "package.json"):
        path = ROOT / name
        yield path, encoded({**json.loads(read(path)), **metadata})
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
            known[path.name] = [h for h in known.get(path.name, []) if h != digest] + [digest]
    yield history, encoded(known)
    ship = ROOT / "skills/ship"
    yield ship / "resources" / history.name, encoded(known)
    yield ship / "scripts/check_verifier.py", read(RES.parent / "scripts/check_verifier.py")


def verifier_profiles():
    rubric = read(ROOT / "skills/ship/references/verifier-rubric.md")
    for path in (ROOT / "agents/verifier.md", RES / "copilot-verifier.agent.template.md",
                 RES / "opencode-verifier.template.md"):
        header, _ = read(path).split("\n---\n", 1)
        profile = header + "\n---\n\n" + rubric
        yield path, profile
        if path.name == "verifier.md":
            header = header.replace("name: verifier\n", "name: yadl-verifier\n", 1)
            yield RES / "claude-verifier.template.md", header + "\n---\n\n" + rubric
            native = header.split("\ntools:\n")[0] + "\ntools:\n  - read_file\n  - grep_search\n  - find_by_name\n  - list_dir"
            yield RES / "agy-verifier.template.md", native + "\n---\n\n" + rubric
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

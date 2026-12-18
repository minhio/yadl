"""Generate standalone assets and validate every distributed copy."""
import argparse
import json
import os
import re
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
INIT = ROOT / "skills/init-repo"
RES = INIT / "resources"


def read(path):
    return path.read_text(encoding="utf-8")


def encoded(value):
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def parser_source():
    ts = read(ROOT / "extensions/pi-destructive-guard.ts")
    start = ts.index("const REASON_RM_ROOT_HOME")
    end = ts.index("export default function yadlGuard")
    # Node strips annotations without bundling the Pi host adapter.
    js = subprocess.check_output(
        ["node", "--disable-warning=ExperimentalWarning", "--input-type=module", "-e",
         "import {stripTypeScriptTypes} from 'node:module';"
         "import {readFileSync} from 'node:fs';"
         "process.stdout.write(stripTypeScriptTypes(readFileSync(0, 'utf8')))"],
        input=ts[start:end], text=True,
    )
    # Remove padding left by type erasure only in spans the stripper changed.
    lines = []
    for source, output in zip(ts[start:end].splitlines(), js.splitlines(), strict=True):
        def unpad(match):
            if source[match.start():match.end()] == match.group():
                return match.group()
            return "" if output[match.end():match.end()+1] in (",", ")") else " "
        lines.append(re.sub(r"(?<=\S) {2,}", unpad, output).rstrip())
    return "\n".join(lines).strip()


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

    plugin = ROOT / "plugins/opencode-destructive-guard.js"
    before, rest = read(plugin).split("// BEGIN GENERATED PARSER\n")
    _, after = rest.split("// END GENERATED PARSER\n")
    result = before + "// BEGIN GENERATED PARSER\n" + parser_source() + "\n// END GENERATED PARSER\n" + after
    yield plugin, result
    yield INIT / "scripts" / plugin.name, result
    for rel in ("scripts/destructive-guard.sh", "scripts/destructive-guard.py", "extensions/pi-destructive-guard.ts"):
        yield INIT / "scripts" / Path(rel).name, read(ROOT / rel)
    yield RES / "spec.template.md", read(ROOT / "skills/spec/references/spec.template.md")

    rubric = read(ROOT / "skills/ship/references/verifier-rubric.md")
    for path in (ROOT / "agents/verifier.md", RES / "copilot-verifier.agent.template.md",
                 RES / "opencode-verifier.template.md"):
        header, _ = read(path).split("\n---\n", 1)
        profile = header + "\n---\n\n" + rubric
        yield path, profile
        if path.name == "verifier.md":
            yield RES / "claude-verifier.template.md", profile
            native = header.split("\ntools:\n")[0] + "\ntools:\n  - read_file\n  - grep_search\n  - find_by_name\n  - list_dir"
            yield RES / "agy-verifier.template.md", native + "\n---\n\n" + rubric
    toml = RES / "codex-verifier.template.toml"
    header, _, settings = read(toml).split('"""')
    yield toml, header + '"""\n' + rubric.replace("\\", "\\\\").replace('"', '\\"') + '"""' + settings

    project = '"$(git rev-parse --show-toplevel 2>/dev/null || pwd)/.agents/hooks/destructive-guard.sh"'
    for name, source, command in (
        ("agy-hooks", "hooks.json", "./hooks/destructive-guard.sh"),
        ("agy-windows-hooks", "hooks.json", 'python "./hooks/destructive-guard.py" agy'),
        ("claude-settings", "hooks/claude-hooks.json", '"$CLAUDE_PROJECT_DIR/.agents/hooks/destructive-guard.sh"'),
        ("codex-hooks", "hooks/claude-hooks.json", project + " --harness codex"),
        ("cursor-hooks", "hooks/cursor-hooks.json", project),
    ):
        obj = json.loads(read(ROOT / source))
        if name == "cursor-hooks":
            handler, = obj["hooks"]["beforeShellExecution"]
        else:
            group, = obj.get("hooks", obj.get("destructive-command-guard"))["PreToolUse"]
            if name == "codex-hooks":
                group["matcher"] = "Bash|Write|Edit"
            handler, = group["hooks"]
        handler["command"] = command
        yield RES / f"{name}.template.json", encoded(obj)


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
                path.write_bytes(expected.encode())
    for root in (ROOT, INIT):
        launcher = root / "scripts/destructive-guard.sh"
        if not args.check:
            launcher.chmod(launcher.stat().st_mode | 0o111)
        elif not os.access(launcher, os.X_OK):
            errors.append(f"Missing execute permission on {launcher}")
    if errors:
        sys.exit("\n".join(errors + ["Run ./scripts/sync.sh to update generated files."]))
    print(f"{'Checked' if args.check else 'Synced'} {len(files)} generated files.")


if __name__ == "__main__":
    main()

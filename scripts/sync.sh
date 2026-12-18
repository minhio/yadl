#!/usr/bin/env bash
# Syncs (or verifies with --check) self-contained skill copies, hook templates,
# and multi-harness manifest & marketplace metadata.
# Canonical sources of truth:
#   - plugin.json ("name", "version", "description", "author") -> 4 harness manifests + 2 marketplace catalogs
#   - scripts/destructive-guard.sh                   -> skills/init-repo/scripts/destructive-guard.sh
#   - extensions/pi-destructive-guard.ts             -> skills/init-repo/scripts/pi-destructive-guard.ts
#   - plugins/opencode-destructive-guard.js          -> skills/init-repo/scripts/opencode-destructive-guard.js
#   - agents/verifier.md                             -> skills/init-repo/resources/claude-verifier.template.md
#   - skills/spec/references/spec.template.md        -> skills/init-repo/resources/spec.template.md
#   - hooks.json                                     -> skills/init-repo/resources/agy-hooks.template.json (except command path)
#   - hooks/claude-hooks.json                        -> skills/init-repo/resources/claude-settings.template.json (except command path)
#   - hooks/cursor-hooks.json                        -> skills/init-repo/resources/cursor-hooks.template.json (except command path)

set -euo pipefail

MODE="${1:-sync}"
if [[ "$MODE" != "sync" && "$MODE" != "--check" ]]; then
  echo "Usage: ./scripts/sync.sh [--check]" >&2
  exit 2
fi

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

PAIRS=(
  "scripts/destructive-guard.sh:skills/init-repo/scripts/destructive-guard.sh"
  "extensions/pi-destructive-guard.ts:skills/init-repo/scripts/pi-destructive-guard.ts"
  "plugins/opencode-destructive-guard.js:skills/init-repo/scripts/opencode-destructive-guard.js"
  "agents/verifier.md:skills/init-repo/resources/claude-verifier.template.md"
  "skills/spec/references/spec.template.md:skills/init-repo/resources/spec.template.md"
)

FAILED=0

for pair in "${PAIRS[@]}"; do
  SRC="${pair%%:*}"
  DST="${pair#*:}"
  if [[ "$MODE" == "--check" ]]; then
    if ! cmp -s "$ROOT/$SRC" "$ROOT/$DST"; then
      echo "✘ Drift detected: $DST differs from canonical $SRC" >&2
      diff -u "$ROOT/$SRC" "$ROOT/$DST" >&2 || true
      FAILED=1
    fi
  else
    cp "$ROOT/$SRC" "$ROOT/$DST"
  fi
done

if [[ "$MODE" == "--check" ]]; then
  for exec_file in "scripts/destructive-guard.sh" "skills/init-repo/scripts/destructive-guard.sh"; do
    if [[ ! -x "$ROOT/$exec_file" ]]; then
      echo "✘ Missing executable permission (+x): $exec_file" >&2
      FAILED=1
    fi
  done
else
  chmod +x "$ROOT/scripts/destructive-guard.sh" "$ROOT/skills/init-repo/scripts/destructive-guard.sh"
fi

VERSION="$(python3 - "$ROOT" "$MODE" <<'PY'
import copy, json, pathlib, sys

root = pathlib.Path(sys.argv[1])
mode = sys.argv[2]
manifests = [
    "plugin.json",
    ".claude-plugin/plugin.json",
    ".cursor-plugin/plugin.json",
    "package.json",
]
marketplaces = [
    ".claude-plugin/marketplace.json",
    ".cursor-plugin/marketplace.json",
]
hook_template_pairs = [
    ("hooks.json", "skills/init-repo/resources/agy-hooks.template.json", "./hooks/destructive-guard.sh"),
    (
        "hooks/claude-hooks.json",
        "skills/init-repo/resources/claude-settings.template.json",
        "\"$CLAUDE_PROJECT_DIR/.agents/hooks/destructive-guard.sh\"",
    ),
    (
        "hooks/cursor-hooks.json",
        "skills/init-repo/resources/cursor-hooks.template.json",
        "\"$(git rev-parse --show-toplevel 2>/dev/null || pwd)/.agents/hooks/destructive-guard.sh\"",
    ),
]

primary = json.loads((root / "plugin.json").read_text(encoding="utf-8"))
expected_name = primary["name"]
expected_version = primary["version"]
expected_desc = primary["description"]
expected_author = primary["author"]
errors = []

for rel in manifests:
    path = root / rel
    raw = path.read_text(encoding="utf-8")
    trailing_nl = "\n" if raw.endswith("\n") else ""
    data = json.loads(raw)
    changed = False

    for field, expected in (
        ("name", expected_name),
        ("version", expected_version),
        ("description", expected_desc),
        ("author", expected_author),
    ):
        if data.get(field) != expected:
            if mode == "--check":
                errors.append(f"Manifest {field} mismatch in {rel}: {data.get(field)!r} != {expected!r}")
            else:
                data[field] = copy.deepcopy(expected)
                changed = True

    if changed and mode != "--check":
        path.write_text(json.dumps(data, indent=2) + trailing_nl, encoding="utf-8")

for rel in marketplaces:
    path = root / rel
    raw = path.read_text(encoding="utf-8")
    trailing_nl = "\n" if raw.endswith("\n") else ""
    data = json.loads(raw)
    changed = False

    if data.get("owner") != expected_author:
        if mode == "--check":
            errors.append(f"Marketplace owner mismatch in {rel}: {data.get('owner')!r} != {expected_author!r}")
        else:
            data["owner"] = copy.deepcopy(expected_author)
            changed = True

    plugins = data.get("plugins")
    if not isinstance(plugins, list) or not plugins or not isinstance(plugins[0], dict):
        errors.append(f"Marketplace manifest {rel} missing plugins[0] entry")
        continue
    entry = plugins[0]
    for field, expected in (("name", expected_name), ("description", expected_desc)):
        if entry.get(field) != expected:
            if mode == "--check":
                errors.append(f"Marketplace plugins[0].{field} mismatch in {rel}: {entry.get(field)!r} != {expected!r}")
            else:
                entry[field] = expected
                changed = True
    if changed and mode != "--check":
        path.write_text(json.dumps(data, indent=2) + trailing_nl, encoding="utf-8")


def replace_commands(node, replacement):
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            if k == "command" and isinstance(v, str):
                out[k] = replacement
            else:
                out[k] = replace_commands(v, replacement)
        return out
    if isinstance(node, list):
        return [replace_commands(item, replacement) for item in node]
    return copy.deepcopy(node)


for src_rel, dst_rel, dst_cmd in hook_template_pairs:
    src_obj = json.loads((root / src_rel).read_text(encoding="utf-8"))
    dst_path = root / dst_rel
    dst_raw = dst_path.read_text(encoding="utf-8")
    trailing_nl = "\n" if dst_raw.endswith("\n") else ""
    dst_obj = json.loads(dst_raw)
    expected_dst_obj = replace_commands(src_obj, dst_cmd)
    if replace_commands(src_obj, "<CMD>") != replace_commands(dst_obj, "<CMD>"):
        if mode == "--check":
            errors.append(f"{src_rel} and {dst_rel} differ outside 'command' path")
        else:
            # Preserve existing command string in template if present, otherwise use dst_cmd
            existing_cmds = []
            def collect_cmds(n):
                if isinstance(n, dict):
                    for k, v in n.items():
                        if k == "command" and isinstance(v, str):
                            existing_cmds.append(v)
                        else:
                            collect_cmds(v)
                elif isinstance(n, list):
                    for item in n:
                        collect_cmds(item)
            collect_cmds(dst_obj)
            cmd_to_use = existing_cmds[0] if len(existing_cmds) == 1 else dst_cmd
            synced_obj = replace_commands(src_obj, cmd_to_use)
            dst_path.write_text(json.dumps(synced_obj, indent=2) + trailing_nl, encoding="utf-8")

if errors:
    for err in errors:
        print(f"✘ {err}", file=sys.stderr)
    sys.exit(1)

print(expected_version)
PY
)" || FAILED=1

if [[ "$FAILED" -ne 0 ]]; then
  echo "Run ./scripts/sync.sh to synchronize mirrored assets and manifests." >&2
  exit 1
fi

if [[ "$MODE" == "--check" ]]; then
  echo "✔ All 5 mirrored skill assets, 3 hook templates, and 6 manifests/marketplaces are in sync (v${VERSION})"
else
  echo "✔ Synced 5 mirrored skill assets, 3 hook templates, and 6 manifests/marketplaces (v${VERSION})"
fi

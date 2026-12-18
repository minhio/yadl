#!/usr/bin/env bash
# Syncs (or verifies with --check) self-contained skill copies, Cursor hook templates,
# and multi-harness manifest & marketplace metadata.
# Canonical sources of truth:
#   - plugin.json ("name", "version", "description") -> 4 harness manifests + 2 marketplace catalogs
#   - scripts/destructive-guard.sh                   -> skills/init-repo/scripts/destructive-guard.sh
#   - extensions/pi-destructive-guard.ts             -> skills/init-repo/scripts/pi-destructive-guard.ts
#   - plugins/opencode-destructive-guard.js          -> skills/init-repo/scripts/opencode-destructive-guard.js
#   - agents/verifier.md                             -> skills/init-repo/resources/claude-verifier.template.md
#   - skills/spec/references/spec.template.md        -> skills/init-repo/resources/spec.template.md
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

primary = json.loads((root / "plugin.json").read_text())
expected_name = primary["name"]
expected_version = primary["version"]
expected_desc = primary["description"]
errors = []

for rel in manifests:
    path = root / rel
    raw = path.read_text()
    trailing_nl = "\n" if raw.endswith("\n") else ""
    data = json.loads(raw)
    changed = False

    if data.get("name") != expected_name:
        if mode == "--check":
            errors.append(f"Manifest name mismatch in {rel}: {data.get('name')!r} != {expected_name!r}")
        else:
            data["name"] = expected_name
            changed = True

    for field, expected in (("version", expected_version), ("description", expected_desc)):
        if data.get(field) != expected:
            if mode == "--check":
                errors.append(f"Manifest {field} mismatch in {rel}: {data.get(field)!r} != {expected!r}")
            else:
                data[field] = expected
                changed = True

    if changed and mode != "--check":
        path.write_text(json.dumps(data, indent=2) + trailing_nl)

for rel in marketplaces:
    path = root / rel
    raw = path.read_text()
    trailing_nl = "\n" if raw.endswith("\n") else ""
    data = json.loads(raw)
    plugins = data.get("plugins")
    if not isinstance(plugins, list) or not plugins or not isinstance(plugins[0], dict):
        errors.append(f"Marketplace manifest {rel} missing plugins[0] entry")
        continue
    entry = plugins[0]
    changed = False
    for field, expected in (("name", expected_name), ("description", expected_desc)):
        if entry.get(field) != expected:
            if mode == "--check":
                errors.append(f"Marketplace plugins[0].{field} mismatch in {rel}: {entry.get(field)!r} != {expected!r}")
            else:
                entry[field] = expected
                changed = True
    if changed and mode != "--check":
        path.write_text(json.dumps(data, indent=2) + trailing_nl)

# Verify hooks/cursor-hooks.json <-> skills/init-repo/resources/cursor-hooks.template.json match except command path
cursor_hook = json.loads((root / "hooks/cursor-hooks.json").read_text())
cursor_tmpl_path = root / "skills/init-repo/resources/cursor-hooks.template.json"
cursor_tmpl = json.loads(cursor_tmpl_path.read_text())

def mask_commands(obj):
    cloned = copy.deepcopy(obj)
    for entries in (cloned.get("hooks") or {}).values():
        if isinstance(entries, list):
            for entry in entries:
                if isinstance(entry, dict) and "command" in entry:
                    entry["command"] = "<PATH>"
    return cloned

if mask_commands(cursor_hook) != mask_commands(cursor_tmpl):
    errors.append(
        "hooks/cursor-hooks.json and skills/init-repo/resources/cursor-hooks.template.json differ outside 'command' path"
    )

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
  echo "✔ All 5 mirrored skill assets, Cursor hook templates, and 6 manifests/marketplaces are in sync (v${VERSION})"
else
  echo "✔ Synced 5 mirrored skill assets and 6 manifests/marketplaces (v${VERSION})"
fi

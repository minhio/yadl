#!/usr/bin/env sh
# Universal 4-harness PreToolUse / beforeShellExecution safety guard
# (Google Antigravity, Claude Code, OpenAI Codex, Cursor).
# Auto-detects the calling harness's stdin JSON schema (or --harness <agy|claude|codex|cursor>)
# and replies in its exact stdout decision contract.

set -eu

HARNESS_ARG=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --harness)
      if [ "$#" -ge 2 ]; then
        HARNESS_ARG="$2"
        shift 2
      else
        shift
      fi
      ;;
    --harness=*)
      HARNESS_ARG="${1#--harness=}"
      shift
      ;;
    *)
      shift
      ;;
  esac
done

if ! command -v python3 >/dev/null 2>&1; then
  echo "[yadl] Warning: python3 not found in PATH; destructive-command guard skipped." >&2
  exit 0
fi

exec python3 "$(dirname "$0")/destructive-guard.py" "$HARNESS_ARG"

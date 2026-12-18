#!/usr/bin/env bash
# Maintainer release gate. Requires both native validators.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 --version
node --version
./scripts/sync.sh --check
python3 -m unittest discover -s tests -p '*_test.py' -v
python3 -m unittest discover -s evals -p '*_test.py' -v
node tests/js_guards_test.mjs
agy --version
agy plugin validate . --strict
claude --version
claude plugin validate . --strict
claude plugin validate .claude-plugin/plugin.json --strict
git diff --check
git diff --cached --check

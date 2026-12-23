#!/usr/bin/env bash
# Runs the lab on the release before the fix and the release with it, with and without a user token.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
for v in 0.23.0 0.23.1; do
  venv=".venv-$v"
  [ -x "$venv/bin/mcp-atlassian" ] || { uv venv -q --python 3.12 "$venv"; uv pip install -q --python "$venv/bin/python" --exclude-newer 2026-08-20 "mcp-atlassian==$v"; }
  python3 lab.py "$PWD/$venv/bin/mcp-atlassian" "$v" > "results/$v-no-login.json"
  python3 lab.py "$PWD/$venv/bin/mcp-atlassian" "$v" "Token FAKE-USER-TOKEN" > "results/$v-user-login.json"
done
python3 summarize.py

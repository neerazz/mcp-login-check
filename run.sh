#!/usr/bin/env bash
# Runs the lab on three releases: before the fix, the first fix, and the newest one tested.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
# release:latest date allowed for its dependencies
for item in 0.23.0:2026-08-20 0.23.1:2026-08-20 0.24.10:2026-12-12; do
  v="${item%%:*}"; cutoff="${item##*:}"; venv=".venv-$v"
  [ -x "$venv/bin/mcp-atlassian" ] || { uv venv -q --python 3.12 "$venv"; uv pip install -q --python "$venv/bin/python" --exclude-newer "$cutoff" "mcp-atlassian==$v"; }
  python3 lab.py "$PWD/$venv/bin/mcp-atlassian" "$v" > "results/$v-no-login.json"
  python3 lab.py "$PWD/$venv/bin/mcp-atlassian" "$v" "Token FAKE-USER-TOKEN" > "results/$v-user-login.json"
done
python3 summarize.py

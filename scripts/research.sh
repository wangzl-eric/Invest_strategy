#!/usr/bin/env bash
# `make research` (2026-11-07, owner request): one command for the research workspace.
# Rebuilds RESEARCH_INDEX.md and the research browser, serves the browser on :8765, prints
# every entry point, then runs JupyterLab on :8888 with the research-pack save hook.
# Stopping JupyterLab (Ctrl-C) also stops the browser server.
set -u
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD"
# Use the project env (ibkr-analytics) even when the shell is in conda `base`; $PYTHON overrides.
ENV_PY="${CONDA_EXE:+$(dirname "$(dirname "$CONDA_EXE")")/envs/ibkr-analytics/bin/python}"
if [ -n "${PYTHON:-}" ]; then
    PY="$PYTHON"
elif [ "${CONDA_DEFAULT_ENV:-}" != "ibkr-analytics" ] && [ -x "${ENV_PY:-}" ]; then
    PY="$ENV_PY"
else
    PY="python"
fi
"$PY" -m alpha_research.research_pack index >/dev/null || { echo "research_pack index failed"; exit 1; }
DATA="$("$PY" -c 'from core.paths import shared_path; print(shared_path("data"))')"
"$PY" -m http.server 8765 --bind 127.0.0.1 --directory "$DATA" >/dev/null 2>&1 &
SRV=$!
trap 'kill $SRV 2>/dev/null' EXIT INT TERM
cat <<MSG

  Research browser  http://localhost:8765/research_browser/index.html
  JupyterLab        http://localhost:8888/lab        (log in with the token JupyterLab prints below)
  Notion hub        https://app.notion.com/p/40004b45ecf38194bb98f74957bc80a7
  Research index    https://github.com/wangzl-eric/Invest_strategy/blob/main/alpha_research/research/RESEARCH_INDEX.md

MSG
JUPYTER_CONFIG_PATH="$PWD/config/jupyter" "$PY" -m jupyterlab --no-browser --ServerApp.port=8888 --ServerApp.ip=127.0.0.1

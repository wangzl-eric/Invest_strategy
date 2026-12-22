#!/bin/bash
# JupyterLab on :8888 for reading the EDA walkthrough notebooks (G232), served until stopped. Run by launchd from the
# jobs checkout (scripts/setup_research_lab.sh). It serves the READING CLONE, a separate clone that only fast-forwards
# to origin/main and keeps the owner's version of a changed file beside it (alpha_research/research_pack/home/readclone.py).
# It never serves, writes into or updates the main checkout or the jobs clone. No research-pack save hook: nothing writes
# a report on save.

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO" || exit 1
export PYTHONPATH="$REPO"
source "$REPO/scripts/jobs_checkout.sh"
jobs_env "$REPO" research_lab || exit 1   # IBKR_SHARED_ROOT = the main checkout, so that lake reads work
READ="${RESEARCH_READING_CLONE:-$HOME/PA Investment/Invest_strategy_read}"
export RESEARCH_READING_CLONE="$READ"
[ -d "$READ/.git" ] || { echo "no reading clone at $READ (bash scripts/setup_research_lab.sh install)" >&2; exit 1; }
CONDA_BIN="$(ibkr_conda)" || exit 1

# Every 10 minutes (and once now): bring the reading clone to origin/main. The home page does the same after each of its
# own fetches. A file the owner changed is saved under another name first, and the card's page links to it.
sync_loop() {
    while true; do
        "$CONDA_BIN" run -n ibkr-analytics python -m alpha_research.research_pack home sync-reading || true
        sleep 600
    done
}
sync_loop &
SYNC_PID=$!
trap 'kill $SYNC_PID 2>/dev/null' EXIT

echo "== $(date -u +%Y-%m-%dT%H:%M:%SZ) serving $READ at commit $(git -C "$READ" rev-parse --short=12 HEAD)"
cd "$READ" || exit 1
export PYTHONPATH="$READ"
"$CONDA_BIN" run --no-capture-output -n ibkr-analytics \
    jupyter lab --no-browser --ServerApp.ip=127.0.0.1 --ServerApp.port="${RESEARCH_LAB_PORT:-8888}" \
    --ServerApp.root_dir="$READ"

#!/bin/bash
# JupyterLab for the EDA walkthrough notebooks (G232) as an always-on launchd agent. It runs from the jobs checkout
# (scripts/jobs_checkout.sh) and serves the reading clone ~/PA Investment/Invest_strategy_read, which this script creates
# if it is missing. The reading clone is never the main checkout or the jobs clone.
# Usage: bash scripts/setup_research_lab.sh          install or refresh (from the jobs checkout only)
#        bash scripts/setup_research_lab.sh update   fast-forward the jobs checkout to origin/main (from anywhere)
#        bash scripts/setup_research_lab.sh remove   uninstall the agent; the clones stay

set -e

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$REPO/scripts/jobs_checkout.sh"
LABEL="com.pa-investment.research-lab"
TARGET="$HOME/Library/LaunchAgents/$LABEL.plist"
PORT="${RESEARCH_LAB_PORT:-8888}"
READ="${RESEARCH_READING_CLONE:-$HOME/PA Investment/Invest_strategy_read}"

port_taken() { (exec 3<>"/dev/tcp/127.0.0.1/$PORT") 2>/dev/null; }

case "${1:-install}" in
remove)
    launchctl unload "$TARGET" 2>/dev/null || true
    rm -f "$TARGET"
    echo "Removed $LABEL"
    ;;
update)
    jobs_update setup_research_lab.sh
    echo "JupyterLab keeps running the old scripts until it restarts: launchctl kickstart -k gui/$(id -u)/$LABEL"
    ;;
install)
    jobs_require_checkout "$REPO" setup_research_lab.sh
    check_clean
    jobs_env "$REPO" research_lab
    [ -x "$IBKR_CONDA" ] || stop "No conda at $IBKR_CONDA."
    if [ ! -e "$READ" ]; then
        git clone --quiet --branch main "$(git -C "$REPO" remote get-url origin)" "$READ"
        echo "Created the reading clone: $READ"
    fi
    [ -d "$READ/.git" ] || stop "$READ exists but is not a git clone."
    [ "$(real_dir "$READ")" != "$(real_dir "$MAIN_CHECKOUT")" ] || stop "The reading clone must not be the main checkout."
    [ "$(real_dir "$READ")" != "$(real_dir "$JOBS_CHECKOUT")" ] || stop "The reading clone must not be the jobs checkout."
    mkdir -p "$JOBS_CHECKOUT/logs" "$(dirname "$TARGET")"
    launchctl unload "$TARGET" 2>/dev/null || true
    for _ in 1 2 3 4; do port_taken || break; sleep 0.5; done
    port_taken && stop "Port $PORT is already in use (is 'make lab' running?). Stop what holds it, then install again."
    plist > "$TARGET"
    launchctl load "$TARGET"
    echo "Installed $LABEL: always on, serving $READ"
    echo "JupyterLab: http://localhost:$PORT/ (the first visit asks for the token in $JOBS_CHECKOUT/logs/research_lab.error.log)"
    ;;
*)
    stop "Unknown mode '$1': install (default), update or remove."
    ;;
esac

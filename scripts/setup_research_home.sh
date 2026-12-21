#!/bin/bash
# The research home page (G191) as an always-on launchd agent (G223). It runs from the jobs checkout only
# (scripts/jobs_checkout.sh), a clone that is never worked in, like the daily jobs.
# Usage: bash scripts/setup_research_home.sh          install or refresh; from any other checkout it creates the
#                                                     jobs checkout if missing, and stops there
#        bash scripts/setup_research_home.sh update   fast-forward the jobs checkout to origin/main (from anywhere)
#        bash scripts/setup_research_home.sh remove   uninstall the agent; the checkout and the data stay

set -e

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$REPO/scripts/jobs_checkout.sh"
LABEL="com.pa-investment.research-home"
TARGET="$HOME/Library/LaunchAgents/$LABEL.plist"
PORT="${RESEARCH_HOME_PORT:-8765}"

# True when something listens on the port (bash's own /dev/tcp: no tool to depend on).
port_taken() { (exec 3<>"/dev/tcp/127.0.0.1/$PORT") 2>/dev/null; }

case "${1:-install}" in
remove)
    launchctl unload "$TARGET" 2>/dev/null || true
    rm -f "$TARGET"
    echo "Removed $LABEL"
    ;;
update)
    jobs_update setup_research_home.sh
    echo "The server keeps running the old code until it restarts:" \
        "launchctl kickstart -k gui/$(id -u)/$LABEL"
    ;;
install)
    jobs_require_checkout "$REPO" setup_research_home.sh
    check_clean
    jobs_env "$REPO" research_home
    [ -x "$IBKR_CONDA" ] || stop "No conda at $IBKR_CONDA."
    mkdir -p "$JOBS_CHECKOUT/logs" "$(dirname "$TARGET")"
    # A refresh stops the running server first, so that the port is free for the check.
    launchctl unload "$TARGET" 2>/dev/null || true
    for _ in 1 2 3 4; do port_taken || break; sleep 0.5; done
    port_taken && stop "Port $PORT is already in use (is 'make home' running?). Stop what holds it, then install again."
    plist > "$TARGET"
    launchctl load "$TARGET"
    echo "Installed $LABEL: always on, commit $(git -C "$JOBS_CHECKOUT" rev-parse --short=12 HEAD)"
    echo "Page: http://localhost:$PORT/"
    echo "Log: $JOBS_CHECKOUT/logs/research_home.log"
    ;;
*)
    stop "Unknown mode '$1': install (default), update or remove."
    ;;
esac

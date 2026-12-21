#!/bin/bash
# The daily consensus snapshot (DATA-5) as a launchd agent. It runs from the jobs checkout only
# (scripts/jobs_checkout.sh), a clone that is never worked in.
# Usage: bash scripts/setup_earnings_watch.sh          install or refresh; from any other checkout it creates the
#                                                      jobs checkout if missing, and stops there
#        bash scripts/setup_earnings_watch.sh update   fast-forward the jobs checkout to origin/main (from anywhere)
#        bash scripts/setup_earnings_watch.sh remove   uninstall the agent; the checkout and the data stay

set -e

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$REPO/scripts/jobs_checkout.sh"
LABEL="com.pa-investment.earnings-watch"
TARGET="$HOME/Library/LaunchAgents/$LABEL.plist"

case "${1:-install}" in
remove)
    launchctl unload "$TARGET" 2>/dev/null || true
    rm -f "$TARGET"
    echo "Removed $LABEL"
    ;;
update)
    jobs_update setup_earnings_watch.sh
    ;;
install)
    jobs_require_checkout "$REPO" setup_earnings_watch.sh
    check_clean
    jobs_env "$REPO" earnings_watch
    [ -x "$IBKR_CONDA" ] || stop "No conda at $IBKR_CONDA."
    mkdir -p "$JOBS_CHECKOUT/logs" "$(dirname "$TARGET")"
    plist > "$TARGET"
    launchctl unload "$TARGET" 2>/dev/null || true
    launchctl load "$TARGET"
    echo "Installed $LABEL: daily at 08:30 local, commit $(git -C "$JOBS_CHECKOUT" rev-parse --short=12 HEAD)"
    echo "Log: $JOBS_CHECKOUT/logs/earnings_watch.log"
    ;;
*)
    stop "Unknown mode '$1': install (default), update or remove."
    ;;
esac

#!/bin/bash
# Install the daily consensus snapshot (DATA-5) as a launchd agent, from a checkout that stays.
# Usage: bash scripts/setup_earnings_watch.sh          install or refresh
#        bash scripts/setup_earnings_watch.sh remove   uninstall

set -e

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LABEL="com.pa-investment.earnings-watch"
TARGET="$HOME/Library/LaunchAgents/$LABEL.plist"

if [ "$1" = "remove" ]; then
    launchctl unload "$TARGET" 2>/dev/null || true
    rm -f "$TARGET"
    echo "Removed $LABEL"
    exit 0
fi

if [ -f "$REPO/.git" ]; then
    echo "Run this from a checkout that stays, not a worktree: a worktree can be deleted." >&2
    exit 1
fi

mkdir -p "$REPO/logs" "$(dirname "$TARGET")"
sed "s|__REPO__|$REPO|g" "$REPO/scripts/launchd/$LABEL.plist.template" > "$TARGET"
# IBKR_CONDA set at install time pins the job to that conda (docs/guides/python_env.md).
if [ -n "${IBKR_CONDA:-}" ]; then
    /usr/libexec/PlistBuddy -c "Add :EnvironmentVariables dict" \
        -c "Add :EnvironmentVariables:IBKR_CONDA string $IBKR_CONDA" "$TARGET"
fi
launchctl unload "$TARGET" 2>/dev/null || true
launchctl load "$TARGET"
echo "Installed $LABEL: runs daily at 08:00 local, logs in $REPO/logs/"

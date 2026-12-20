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

stop() { echo "$1" >&2; exit 1; }

# On main, nothing tracked edited, and no commit of its own: the state in which a fast-forward always works.
check_clean() {
    [ "$(git -C "$JOBS_CHECKOUT" symbolic-ref --short -q HEAD)" = "main" ] ||
        stop "$JOBS_CHECKOUT is not on main."
    [ -z "$(git -C "$JOBS_CHECKOUT" status --porcelain --untracked-files=no)" ] ||
        stop "Tracked files were changed in $JOBS_CHECKOUT; nothing may edit them there."
    git -C "$JOBS_CHECKOUT" fetch --quiet origin main
    git -C "$JOBS_CHECKOUT" merge-base --is-ancestor HEAD origin/main ||
        stop "$JOBS_CHECKOUT has commits that origin/main does not have."
}

plist() { sed "s|__REPO__|$JOBS_CHECKOUT|g" "$JOBS_CHECKOUT/scripts/launchd/$LABEL.plist.template"; }

case "${1:-install}" in
remove)
    launchctl unload "$TARGET" 2>/dev/null || true
    rm -f "$TARGET"
    echo "Removed $LABEL"
    ;;
update)
    [ -d "$JOBS_CHECKOUT/.git" ] || stop "No jobs checkout at $JOBS_CHECKOUT."
    check_clean
    before="$(git -C "$JOBS_CHECKOUT" rev-parse --short=12 HEAD)"
    git -C "$JOBS_CHECKOUT" merge --quiet --ff-only origin/main
    echo "Jobs checkout: $before -> $(git -C "$JOBS_CHECKOUT" rev-parse --short=12 HEAD)"
    if [ -f "$TARGET" ] && [ "$(plist)" != "$(cat "$TARGET")" ]; then
        echo "The schedule changed. Install it again: bash \"$JOBS_CHECKOUT/scripts/setup_earnings_watch.sh\""
    fi
    ;;
install)
    if ! is_jobs_checkout "$REPO"; then
        if [ ! -e "$JOBS_CHECKOUT" ]; then
            git clone --quiet --branch main "$(git -C "$REPO" remote get-url origin)" "$JOBS_CHECKOUT"
            echo "Created the jobs checkout: $JOBS_CHECKOUT"
        fi
        stop "Not installed from here: the job runs from the jobs checkout only. Run
  bash \"$JOBS_CHECKOUT/scripts/setup_earnings_watch.sh\""
    fi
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

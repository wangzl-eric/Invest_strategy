# The checkout that scheduled jobs run from (DATA-5). Source it, then call `jobs_env` in a runner.
#
# JOBS_CHECKOUT is a full clone used by jobs only. It tracks origin/main, is only ever fast-forwarded, and
# nothing tracked in it is edited. The main checkout holds the state every checkout shares (the lake, .env).

source "$(dirname "${BASH_SOURCE[0]}")/conda_env.sh"

JOBS_CHECKOUT="$HOME/PA Investment/Invest_strategy_jobs"
MAIN_CHECKOUT="$HOME/PA Investment/Invest_strategy"

# Physical path of a folder, or nothing: compares checkouts reached through a symlink.
real_dir() { (cd "$1" 2>/dev/null && pwd -P); }

is_jobs_checkout() { [ -n "$(real_dir "$1")" ] && [ "$(real_dir "$1")" = "$(real_dir "$JOBS_CHECKOUT")" ]; }

# jobs_env <checkout> <job>: in the jobs checkout, use the shared lake and keep ledger events out of git.
# Set here and not in the plist, so that a run by hand there behaves like the scheduled one. Elsewhere: no change.
jobs_env() {
    is_jobs_checkout "$1" || return 0
    if [ ! -d "$MAIN_CHECKOUT/data_lake" ]; then
        echo "no data lake in $MAIN_CHECKOUT: not starting a second one" >&2
        return 1
    fi
    export IBKR_SHARED_ROOT="$MAIN_CHECKOUT"
    export DATA_TRACKER_SPOOL="$MAIN_CHECKOUT/data_lake/_tracker_spool/$2.jsonl"
    export IBKR_CONDA="${IBKR_CONDA:-$JOBS_CONDA}"
}

# Pieces the installers of the jobs share (setup_earnings_watch.sh, setup_events_news.sh). They read the caller's
# $LABEL and $TARGET (the launchd agent's name and its plist in ~/Library/LaunchAgents).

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

# The agent's plist, from the template in the jobs checkout, with the jobs checkout as the repo.
plist() { sed "s|__REPO__|$JOBS_CHECKOUT|g" "$JOBS_CHECKOUT/scripts/launchd/$LABEL.plist.template"; }

# jobs_update <setup script name>: fast-forward the jobs checkout; say so when this job's schedule changed.
jobs_update() {
    [ -d "$JOBS_CHECKOUT/.git" ] || stop "No jobs checkout at $JOBS_CHECKOUT."
    check_clean
    local before
    before="$(git -C "$JOBS_CHECKOUT" rev-parse --short=12 HEAD)"
    git -C "$JOBS_CHECKOUT" merge --quiet --ff-only origin/main
    echo "Jobs checkout: $before -> $(git -C "$JOBS_CHECKOUT" rev-parse --short=12 HEAD)"
    if [ -f "$TARGET" ] && [ "$(plist)" != "$(cat "$TARGET")" ]; then
        echo "The schedule changed. Install it again: bash \"$JOBS_CHECKOUT/scripts/$1\""
    fi
}

# jobs_require_checkout <repo> <setup script name>: an install runs from the jobs checkout only; from anywhere
# else, create the clone if it is missing and stop with the command to run.
jobs_require_checkout() {
    is_jobs_checkout "$1" && return 0
    if [ ! -e "$JOBS_CHECKOUT" ]; then
        git clone --quiet --branch main "$(git -C "$1" remote get-url origin)" "$JOBS_CHECKOUT"
        echo "Created the jobs checkout: $JOBS_CHECKOUT"
    fi
    stop "Not installed from here: the job runs from the jobs checkout only. Run
  bash \"$JOBS_CHECKOUT/scripts/$2\""
}

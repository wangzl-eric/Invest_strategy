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

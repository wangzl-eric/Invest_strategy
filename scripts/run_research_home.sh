#!/bin/bash
# The research home page and the research browser (G191, G223), served until stopped. Run by launchd from the jobs
# checkout (scripts/setup_research_home.sh); `make home` runs the same server by hand.
# jobs_env gives it the main checkout's data (the trial database, data/, the reports folder), as for the daily jobs.
# `exec`, so that launchd sees the server's own exit and restarts it.

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO" || exit 1
export PYTHONPATH="$REPO"
source "$REPO/scripts/jobs_checkout.sh"
jobs_env "$REPO" research_home || exit 1
# Which conda: IBKR_CONDA, else the shell's own (scripts/conda_env.sh).
CONDA_BIN="$(ibkr_conda)" || exit 1

echo "== $(date -u +%Y-%m-%dT%H:%M:%SZ) commit $(git rev-parse --short=12 HEAD) in $REPO"
exec "$CONDA_BIN" run --no-capture-output -n ibkr-analytics \
    python -m alpha_research.research_pack home serve --port "${RESEARCH_HOME_PORT:-8765}"

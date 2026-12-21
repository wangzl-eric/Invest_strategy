#!/bin/bash
# Daily job (WP-1.5): refresh the macro event calendar and archive GDELT news.
# One step failing does not stop the other; the job exits non-zero if either failed.
# Each run records itself in the data tracker (G221: from the jobs checkout, into a spool, not the ledger).
# Installed by setup_events_news.sh.

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO" || exit 1
export PYTHONPATH="$REPO"
source "$REPO/scripts/jobs_checkout.sh"
jobs_env "$REPO" events_news || exit 1
# Which conda: IBKR_CONDA, else the shell's own (scripts/conda_env.sh).
CONDA_BIN="$(ibkr_conda)" || exit 1
PY=("$CONDA_BIN" run --no-capture-output -n ibkr-analytics python)

echo "== $(date -u +%Y-%m-%dT%H:%M:%SZ) commit $(git rev-parse --short=12 HEAD) in $REPO"
status=0
"${PY[@]}" -m alpha_research.quant_data.pipelines.ingest_events || status=1
"${PY[@]}" -m alpha_research.quant_data.pipelines.archive_news --catch-up 7 || status=1
echo "== exit $status"
exit $status

#!/bin/bash
# Daily job (WP-1.5): refresh the macro event calendar and archive GDELT news.
# One step failing does not stop the other; the job exits non-zero if either failed.
# Each run records itself in the data tracker. Installed by setup_events_news.sh.

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO" || exit 1
export PYTHONPATH="$REPO"
# Which conda: IBKR_CONDA, else the shell's own (docs/guides/python_env.md).
source "$REPO/scripts/conda_env.sh"
CONDA_BIN="$(ibkr_conda)" || exit 1
PY=("$CONDA_BIN" run --no-capture-output -n ibkr-analytics python)

status=0
"${PY[@]}" -m alpha_research.quant_data.pipelines.ingest_events || status=1
"${PY[@]}" -m alpha_research.quant_data.pipelines.archive_news --catch-up 7 || status=1
exit $status

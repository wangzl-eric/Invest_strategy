#!/bin/bash
# Daily job (DATA-5): snapshot today's analyst consensus, then check the snapshot. No model call.
# The check runs even when a company failed, so every stored day has its report; the job exits non-zero
# if either step did. Each step records itself in the data tracker. Installed by setup_earnings_watch.sh.

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO" || exit 1
export PYTHONPATH="$REPO"
source "$REPO/scripts/jobs_checkout.sh"
jobs_env "$REPO" earnings_watch || exit 1
# Which conda: IBKR_CONDA, else the shell's own (docs/guides/python_env.md).
source "$REPO/scripts/conda_env.sh"
CONDA_BIN="$(ibkr_conda)" || exit 1
PY=("$CONDA_BIN" run --no-capture-output -n ibkr-analytics python)

echo "== $(date -u +%Y-%m-%dT%H:%M:%SZ) commit $(git rev-parse --short=12 HEAD) in $REPO"
status=0
"${PY[@]}" -m alpha_research.quant_data.pipelines.ingest_earnings_estimates || status=1
"${PY[@]}" -m alpha_research.quant_data.verify_earnings_estimates --to-lake || status=1
echo "== exit $status"
exit $status

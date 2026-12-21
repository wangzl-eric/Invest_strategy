#!/usr/bin/env bash
# Python for the pre-commit local hooks (docs/guides/python_env.md): the shell's python3 when it has the
# libraries the checks import, else the ibkr-analytics env of the conda that scripts/conda_env.sh finds.
set -u
export PYTHONPATH=.
if python3 -c "import yaml, pandas" 2>/dev/null; then
    exec python3 "$@"
fi
# shellcheck source=scripts/conda_env.sh
. "$(dirname "${BASH_SOURCE[0]}")/conda_env.sh"
conda_bin="$(ibkr_conda)" || exit 1
exec "$conda_bin" run -n ibkr-analytics --no-capture-output python "$@"

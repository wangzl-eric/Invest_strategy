#!/usr/bin/env bash
# Pre-commit entry for research packs: run the guard in the project's environment.
# Uses python3 if it can import the project, else `conda run -n ibkr-analytics`.
set -u
export PYTHONPATH=.
if python3 -c "import alpha_research.research_pack.precommit" 2>/dev/null; then
  exec python3 -m alpha_research.research_pack.precommit "$@"
elif command -v conda >/dev/null 2>&1; then
  exec conda run -n ibkr-analytics --no-capture-output python -m alpha_research.research_pack.precommit "$@"
fi
echo "SKIP research-pack guard: no Python environment with the project's dependencies"
exit 0

#!/bin/bash
# Wrapper script to ensure ibkr-analytics conda environment is always used
# Usage: ./run_with_env.sh <script_name> [args...]

set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_ROOT="$( cd "$SCRIPT_DIR/.." && pwd )"
ENV_NAME="ibkr-analytics"

# Which conda: IBKR_CONDA, else the shell's own (docs/guides/python_env.md).
source "$SCRIPT_DIR/conda_env.sh"
CONDA_BIN="$(ibkr_conda)" || exit 1

# Check if environment exists
if ! "$CONDA_BIN" env list | grep -q "^${ENV_NAME} "; then
    echo "Error: conda environment '${ENV_NAME}' not found."
    echo "Create it first: see docs/guides/python_env.md"
    exit 1
fi

# Get the script path
SCRIPT_PATH="$1"
shift  # Remove first argument

if [ -z "$SCRIPT_PATH" ]; then
    echo "Usage: $0 <script_name> [args...]"
    exit 1
fi

# Resolve script path
if [[ "$SCRIPT_PATH" != /* ]]; then
    # Relative path - resolve relative to script directory
    SCRIPT_PATH="$SCRIPT_DIR/$SCRIPT_PATH"
fi

if [ ! -f "$SCRIPT_PATH" ]; then
    echo "Error: Script not found: $SCRIPT_PATH"
    exit 1
fi

# Run script with conda environment
exec "$CONDA_BIN" run -n "$ENV_NAME" python "$SCRIPT_PATH" "$@"

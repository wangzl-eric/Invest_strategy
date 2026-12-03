#!/usr/bin/env bash
# Build the native Apple-silicon Python 3.12 env from the lock (TOOL-7, DX58).
# Side by side: it creates a new env under Miniforge and changes no shell file, kernel or job.
#
# Usage:  infrastructure/python-env/create_env.sh [env-name | /path/to/prefix]   (default: ibkr-analytics)
#   MINIFORGE_CONDA  conda executable of the arm64 Miniforge (default: $HOME/miniforge3/bin/conda)
#
# Packages come from conda-forge (conda-osx-arm64.lock) and PyPI (pypi-only.txt) only.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
CONDA="${MINIFORGE_CONDA:-$HOME/miniforge3/bin/conda}"
TARGET="${1:-ibkr-analytics}"

if [ "$(uname -s)-$(uname -m)" != "Darwin-arm64" ]; then
    echo "error: the lock is for Apple-silicon macOS (osx-arm64)" >&2
    exit 1
fi
if [ ! -x "$CONDA" ]; then
    echo "error: no conda at $CONDA. Install Miniforge (arm64) first: docs/guides/python_env.md" >&2
    exit 1
fi
if [ "$("$CONDA" config --show subdir | awk '{print $2}')" != "osx-arm64" ]; then
    echo "error: $CONDA is not an osx-arm64 conda" >&2
    exit 1
fi

case "$TARGET" in
    /*) SELECT=(-p "$TARGET"); PREFIX="$TARGET" ;;
    *)  SELECT=(-n "$TARGET"); PREFIX="$(cd "$(dirname "$CONDA")/.." && pwd)/envs/$TARGET" ;;
esac
if [ -e "$PREFIX" ]; then
    echo "error: $PREFIX already exists; this script never overwrites an env" >&2
    exit 1
fi

# ~/.condarc may be shared with another conda install, so the channel is always forced.
"$CONDA" create --yes "${SELECT[@]}" --override-channels -c conda-forge --file "$HERE/conda-osx-arm64.lock"
PY="$PREFIX/bin/python"
"$PY" -m pip install --no-deps --disable-pip-version-check -r "$HERE/pypi-only.txt"
"$PY" -m pip check --disable-pip-version-check
"$PY" "$REPO/scripts/check_openmp_runtime.py"
echo "built $PREFIX"

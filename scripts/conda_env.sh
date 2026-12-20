# Which conda the repo's launchers use (docs/guides/python_env.md). Source it, then call
# `ibkr_conda` (prints the conda executable) or `ibkr_conda_init` (makes `conda activate` work).
#
# Order: $IBKR_CONDA (set it to a conda executable to force one), $CONDA_EXE (set by the
# shell's `conda init` block), `conda` on PATH, then the usual install folders. The env name
# is `ibkr-analytics` in every install.

# The install that jobs in the jobs checkout use (DX59; scripts/jobs_checkout.sh).
JOBS_CONDA="$HOME/miniforge3/bin/conda"

ibkr_conda() {
    local candidate
    if [ -n "${IBKR_CONDA:-}" ]; then
        if [ ! -x "$IBKR_CONDA" ]; then
            echo "IBKR_CONDA is not an executable: $IBKR_CONDA" >&2
            return 1
        fi
        printf '%s\n' "$IBKR_CONDA"
        return 0
    fi
    for candidate in "${CONDA_EXE:-}" "$(type -P conda || true)" \
        "$HOME/opt/anaconda3/bin/conda" "$HOME/anaconda3/bin/conda" \
        "$HOME/miniforge3/bin/conda" "$HOME/miniconda3/bin/conda" \
        "/opt/homebrew/Caskroom/miniconda/base/bin/conda"; do
        if [ -n "$candidate" ] && [ -x "$candidate" ]; then
            printf '%s\n' "$candidate"
            return 0
        fi
    done
    echo "conda not found: set IBKR_CONDA to a conda executable" >&2
    return 1
}

ibkr_conda_init() {
    local conda_bin hook
    conda_bin="$(ibkr_conda)" || return 1
    hook="$(dirname "$(dirname "$conda_bin")")/etc/profile.d/conda.sh"
    if [ ! -f "$hook" ]; then
        echo "no conda.sh beside $conda_bin" >&2
        return 1
    fi
    # shellcheck disable=SC1090
    source "$hook"
}

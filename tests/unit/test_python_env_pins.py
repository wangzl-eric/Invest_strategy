"""requirements.txt (CI's Python 3.12 pins) are the versions of the Apple-silicon env's lock (TOOL-7, DX58, DX171)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
ENV_DIR = ROOT / "infrastructure" / "python-env"
#: PyPI name -> conda-forge name, where they differ
CONDA_NAME = {
    "duckdb": "python-duckdb",
    "psycopg2-binary": "psycopg2",
    "playwright": "playwright-python",
    "redis": "redis-py",
}
#: PyPI has no release of this conda-forge version
PYPI_LAGS = {"xgboost", "xgboost-cpu"}


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _pins(path: Path) -> dict:
    found = {}
    for line in path.read_text().splitlines():
        match = re.match(r"([A-Za-z0-9_.\-]+)(?:\[[a-z,]+\])?==([^;\s]+)", line)
        if match:
            found[_norm(match.group(1))] = match.group(2)
    return found


def _locked() -> dict:
    found = {}
    for line in (ENV_DIR / "conda-osx-arm64.lock").read_text().splitlines():
        if line.startswith("http"):
            stem = re.sub(
                r"\.(conda|tar\.bz2)$", "", line.split("#")[0].rsplit("/", 1)[1]
            )
            name, version, _ = stem.rsplit("-", 2)
            found[_norm(name)] = version
    return {**found, **_pins(ENV_DIR / "pypi-only.txt")}


def test_ci_pins_match_the_env_lock():
    locked = _locked()
    ci = _pins(ROOT / "requirements.txt")
    wrong = {
        name: (version, locked.get(_norm(CONDA_NAME.get(name, name))))
        for name, version in ci.items()
        if name not in PYPI_LAGS
        and locked.get(_norm(CONDA_NAME.get(name, name))) != version
    }
    assert ci and wrong == {}


def test_the_numerics_come_from_conda_forge():
    pypi = _pins(ENV_DIR / "pypi-only.txt")
    lock = (ENV_DIR / "conda-osx-arm64.lock").read_text()
    for name in (
        "numpy",
        "scipy",
        "pandas",
        "scikit-learn",
        "py-xgboost",
        "liblightgbm",
        "llvm-openmp",
    ):
        assert re.search(rf"/conda-forge/(osx-arm64|noarch)/{name}-\d", lock), name
        assert name not in pypi

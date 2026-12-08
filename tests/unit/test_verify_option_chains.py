"""scripts/verify_option_chains.py: per-family parameters (DATA-4, OZB on ZB)."""

from __future__ import annotations

import importlib.util
import logging
import warnings
from pathlib import Path

import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "verify_option_chains.py"


@pytest.fixture
def mod():
    # The script silences warnings and logging at import; undo that for the test process.
    with warnings.catch_warnings():
        spec = importlib.util.spec_from_file_location("verify_option_chains", SCRIPT)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
    logging.disable(logging.NOTSET)
    return m


def _calls(settles: list[float]) -> pd.DataFrame:
    strikes = [100.0, 101.0, 102.0]
    return pd.DataFrame(
        {
            "session_date": pd.Timestamp("2015-06-30"),
            "parent": "OZB",
            "expiration": pd.Timestamp("2015-08-21 21:00", tz="UTC"),
            "option_type": "C",
            "raw_symbol": [f"OZBU5 C{int(k * 10):04d}" for k in strikes],
            "strike": strikes,
            "settle": settles,
        }
    )


def test_tick_sets_the_monotonicity_tolerance(mod):
    d = _calls([2.0, 2.03125, 1.0])  # the call rises 2/64 from K=100 to K=101
    assert int(mod.no_arbitrage(d, tick=1 / 64)["mono"].sum()) == 1  # OZB tick 1/64
    assert int(mod.no_arbitrage(d)["mono"].sum()) == 0  # default (ES) tick 0.25


def test_default_parents_exclude_other_families(mod, tmp_path, monkeypatch):
    # With only an OZB chain in the lake, the default run (E-mini family) finds nothing:
    # OZB is never checked against the ES futures or the ES tick by accident.
    (tmp_path / "cme_ozb").mkdir()
    monkeypatch.setattr(mod, "LAKE", tmp_path)
    with pytest.raises(SystemExit, match=r"no option parents match 'cme_e\*'"):
        mod.main([])

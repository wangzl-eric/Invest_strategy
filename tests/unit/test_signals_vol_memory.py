"""blended_vol / vol_blend_ratio (IDEA-048): Carver mixed vol on known return streams."""

import numpy as np
import pandas as pd
import pytest

from alpha_research.signals.library.vol_memory import blended_vol


@pytest.mark.unit
def test_blended_vol_constant_vol_recovers_level():
    rng = np.random.default_rng(7)
    n = 1500
    idx = pd.bdate_range("2010-01-04", periods=n)
    r = rng.normal(0, 0.01, n)  # 1% daily -> ~15.9% annualised
    px = pd.DataFrame({"A": 100 * np.exp(np.cumsum(r))}, index=idx)
    b = blended_vol(px, span=35, slow_days=500, min_periods=252)["A"]
    assert b.iloc[:251].isna().all()
    assert b.iloc[-1] == pytest.approx(0.01 * np.sqrt(252), rel=0.25)


@pytest.mark.unit
def test_blended_vol_remembers_the_regime_after_a_spike():
    rng = np.random.default_rng(11)
    calm, stress, after = 600, 60, 250
    r = np.concatenate(
        [
            rng.normal(0, 0.005, calm),
            rng.normal(0, 0.03, stress),
            rng.normal(0, 0.005, after),
        ]
    )
    idx = pd.bdate_range("2012-01-02", periods=r.size)
    px = pd.DataFrame({"A": 100 * np.exp(np.cumsum(r))}, index=idx)
    logret = np.log(px["A"]).diff()
    fast = logret.ewm(span=35, min_periods=35).std() * np.sqrt(252)
    b = blended_vol(px, span=35, slow_days=2520, slow_weight=0.3, min_periods=252)["A"]
    calm_level = 0.005 * np.sqrt(252)
    # a year of calm after the spike: the slow leg still remembers the stress regime
    assert b.iloc[-1] > fast.iloc[-1]
    assert b.iloc[-1] > 1.2 * calm_level

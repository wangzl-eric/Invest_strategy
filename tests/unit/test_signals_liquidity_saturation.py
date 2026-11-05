"""Unit tests for trend_saturation (IDEA-040) and reserve_drain (IDEA-016), 2026-11-06."""

import numpy as np
import pandas as pd

from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.library.liquidity import reserve_drain, reserve_ratio
from alpha_research.signals.library.saturation import range_location, trend_saturation


def _bundle(etf: pd.DataFrame, fred: pd.DataFrame) -> SignalBundle:
    data = {"etf_bars": {"tr_index": etf}, "fred": {"value": fred}}
    return SignalBundle(research_clock=etf.index[-1], data=data)


def test_range_location_bounds_and_ends():
    idx = pd.bdate_range("2020-01-01", periods=10)
    pos = pd.DataFrame({"A": np.arange(10.0)}, index=idx)
    loc = range_location(pos, 5)
    assert loc["A"].iloc[:4].isna().all()
    assert np.allclose(loc["A"].iloc[4:], 1.0)  # a rising replica sits at the top
    assert (loc.dropna().abs() <= 1.0 + 1e-12).all().all()


def test_trend_saturation_fades_a_saturated_long():
    idx = pd.bdate_range("2018-01-01", periods=400)
    rng = np.random.default_rng(1)
    drift = np.r_[np.zeros(340), np.full(60, 0.004)]  # flat, then a late rally
    up = 100 * np.exp(np.cumsum(drift + rng.normal(0, 0.005, 400)))
    etf = pd.DataFrame({"SPY": up}, index=idx)
    out = trend_saturation(_bundle(etf, pd.DataFrame(index=idx)), {"range_window": 252})
    assert out["SPY"].dropna().iloc[-10:].mean() < -0.5


def test_reserve_drain_units_and_broadcast():
    idx = pd.bdate_range("2020-01-01", periods=30)
    etf = pd.DataFrame({"SPY": 1.0, "TLT": 1.0}, index=idx)
    weekly = idx[::5]
    fred = pd.DataFrame(
        {
            "WRESBAL": np.linspace(3_000_000, 3_600_000, len(weekly)),  # $mn
            "TLAACBW027SBOG": 20_000.0,  # $bn
        },
        index=weekly,
    )
    b = _bundle(etf, fred)
    ratio = reserve_ratio(b)
    assert abs(ratio.iloc[0] - 15.0) < 1e-9  # 3,000bn / 20,000bn = 15%
    out = reserve_drain(b, {"window": 5})
    assert list(out.columns) == ["SPY", "TLT"]
    assert (out["SPY"].dropna() > 0).all()
    pd.testing.assert_series_equal(out["SPY"], out["TLT"], check_names=False)

"""dollar_trend (IDEA-051) and vol_spike (IDEA-052): signs, units, broadcast, causality (2026-11-08)."""

import numpy as np
import pandas as pd
import pytest

from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.library.macro_spike import dollar_trend, vol_spike


def _bundle(etf: pd.DataFrame, fred: pd.DataFrame) -> SignalBundle:
    data = {"etf_bars": {"tr_index": etf}, "fred": {"value": fred}}
    return SignalBundle(research_clock=etf.index[-1], data=data)


@pytest.mark.unit
def test_dollar_trend_is_minus_the_log_change_and_broadcast():
    idx = pd.bdate_range("2020-01-01", periods=40)
    etf = pd.DataFrame({"EEM": 1.0, "EFA": 1.0}, index=idx)
    fred = pd.DataFrame({"DTWEXBGS": 100.0 * np.exp(0.001 * np.arange(40))}, index=idx)
    out = dollar_trend(_bundle(etf, fred), {"window": 10})
    assert list(out.columns) == ["EEM", "EFA"]
    assert out["EEM"].iloc[:10].isna().all()
    # a steadily rising dollar gives a negative score of -0.001 * window
    assert out["EEM"].iloc[-1] == pytest.approx(-0.01)
    assert (out["EEM"].dropna() == out["EFA"].dropna()).all()


@pytest.mark.unit
def test_dollar_trend_forward_fills_gaps_without_lookahead():
    idx = pd.bdate_range("2020-01-01", periods=30)
    etf = pd.DataFrame({"EEM": 1.0}, index=idx)
    fred = pd.DataFrame({"DTWEXBGS": np.linspace(100, 110, 15)}, index=idx[::2])
    full = dollar_trend(_bundle(etf, fred), {"window": 5, "targets": ["EEM"]})["EEM"]
    cut = idx[20]
    trunc = dollar_trend(
        _bundle(etf.loc[:cut], fred.loc[:cut]), {"window": 5, "targets": ["EEM"]}
    )["EEM"]
    pd.testing.assert_series_equal(full.loc[:cut], trunc, check_names=False)


@pytest.mark.unit
def test_vol_spike_positive_after_a_jump_and_zero_when_flat():
    idx = pd.bdate_range("2020-01-01", periods=60)
    etf = pd.DataFrame({"SPY": 1.0}, index=idx)
    vix = np.full(60, 15.0)
    vix[-3:] = 30.0
    fred = pd.DataFrame({"VIXCLS": vix}, index=idx)
    out = vol_spike(_bundle(etf, fred), {"window": 20})["SPY"]
    assert out.iloc[:19].isna().all()
    assert out.iloc[30] == pytest.approx(0.0)
    assert out.iloc[-1] == pytest.approx(np.log(2.0))

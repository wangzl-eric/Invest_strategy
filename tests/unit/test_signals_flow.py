"""Forced-flow signals (alpha_research/signals/library/flow.py), on hand-built prices."""

import numpy as np
import pandas as pd
import pytest

from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.library.flow import (
    month_to_date_drift,
    rebalance_flow_6040,
    weekdays_left_in_month,
)

IDX = pd.bdate_range("2021-01-25", "2021-02-26")  # last week of Jan + all of Feb
PARAMS = {
    "equity": "SPY",
    "bond": "IEF",
    "trade_equity": ["SPY"],
    "trade_bonds": ["TLT"],
    "equity_weight": 0.6,
    "window_days": 5,
}


def _bundle() -> SignalBundle:
    px = pd.DataFrame(100.0, index=IDX, columns=["SPY", "IEF", "TLT"])
    px.loc["2021-02-01":, "SPY"] = 110.0  # equities +10% from the Jan month-end close
    return SignalBundle(research_clock=IDX[-1], data={"etf_bars": {"tr_index": px}})


@pytest.mark.unit
def test_weekdays_left_counts_the_rest_of_the_month():
    left = weekdays_left_in_month(pd.DatetimeIndex(["2021-02-22", "2021-02-26"]))
    assert list(left) == [4, 0]  # Feb 2021 ends on Friday the 26th (28th is a Sunday)


@pytest.mark.unit
def test_drift_resets_at_the_previous_month_end_close():
    tr = _bundle().etf("tr_index")
    d = month_to_date_drift(tr, "SPY", "IEF", 0.6)
    assert (
        d.loc["2021-01-26":"2021-01-29"].isna().all()
    )  # no December close in the data
    expected = 0.6 * 1.1 / (0.6 * 1.1 + 0.4) - 0.6
    assert d.loc["2021-02-10"] == pytest.approx(expected)


@pytest.mark.unit
def test_scores_only_in_the_last_week_with_opposite_signs():
    s = rebalance_flow_6040(_bundle(), PARAMS)
    window = s["SPY"].dropna().index
    assert list(window) == list(pd.bdate_range("2021-02-22", "2021-02-26"))
    assert (s.loc[window, "SPY"] < 0).all()  # equity overweight: the rebalancer sells
    np.testing.assert_allclose(s.loc[window, "TLT"], -s.loc[window, "SPY"])

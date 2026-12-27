"""A screen books a stake in a name it has no price for (found by G309; shared code, not repaired there).

The screen's booking functions take weights and returns and never ask whether a name had a price. A signal that scores a
fund before the fund trades therefore puts capital in it: it earns 0, not even the bill, it pays costs, and the other
holdings are smaller than they would be. Three saved screen books hold such a name. The lead decides.
"""

from __future__ import annotations

import pandas as pd
import pytest

from alpha_research.signals import evaluate as ev

pytestmark = pytest.mark.unit


@pytest.mark.xfail(
    strict=True,
    reason="G309: signals/evaluate.py books a stake in a name that has no return",
)
def test_a_screen_trades_nothing_in_a_name_with_no_price():
    days = pd.bdate_range("2020-01-06", periods=6)
    returns = pd.DataFrame(
        {"A": 0.01, "C": float("nan")}, index=days
    )  # C does not trade yet
    weights = pd.DataFrame({"A": 0.0, "C": [0.0, 0.0, 1.0, 1.0, 1.0, 1.0]}, index=days)
    got = ev.portfolio_returns(
        weights,
        returns,
        pd.Series(0.0, days),
        rebalance_days=1,
        cost_bps=10.0,
        self_financing=True,
    )
    assert got["turnover"].sum() == 0

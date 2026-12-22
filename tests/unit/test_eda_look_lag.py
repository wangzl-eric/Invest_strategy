"""G238: a P7 look's Newey-West lag is in rows of the scored dates, not in sessions."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from knowledge.shared.eda.predictive import (
    Look,
    forward_returns,
    nw_lag,
    pooled_within,
    statistic,
)
from knowledge.shared.eda.stats import mean_nw, ols_hac, row_spearman

DAYS = pd.bdate_range("2010-01-01", "2021-12-31")
MONTH_ENDS = pd.DatetimeIndex(
    pd.Series(DAYS, index=DAYS).groupby(DAYS.to_period("M")).max().to_numpy()
)
COLS = list("ABCDEF")


def _look(horizon: int, branch: str) -> Look:
    scope = "cross_sectional" if branch == "cross" else "time_series"
    pooling = "pooled_within" if branch == "pooled" else "single"
    return Look(
        "IDEA-000", "P7-1", "ts_momentum", "novel", horizon, "q", scope, pooling
    )


def _data(branch: str, dates: pd.DatetimeIndex):
    rng = np.random.default_rng(
        7
    )  # synthetic: a code check only, no decision rests on it
    cols = ["A"] if branch == "single" else COLS
    returns = pd.DataFrame(rng.normal(0, 0.01, (len(DAYS), len(cols))), DAYS, cols)
    score = pd.DataFrame(rng.normal(size=(len(dates), len(cols))), dates, cols)
    return score, returns


def _t_with_lag(branch: str, score, returns, horizon: int, lag: int) -> float:
    fwd = forward_returns(returns, horizon)
    if branch == "cross":
        return mean_nw(row_spearman(score, fwd).dropna(), lags=lag)["t"]
    if branch == "pooled":
        return pooled_within(score, fwd, lag)["t"]
    d = pd.concat([score.iloc[:, 0], fwd.iloc[:, 0]], axis=1).dropna()
    fit = ols_hac(
        d.iloc[:, 1].to_numpy(),
        np.column_stack([np.ones(len(d)), d.iloc[:, 0]]),
        lags=lag,
    )
    return float(fit["beta"][1] / fit["se"][1])


@pytest.mark.parametrize("branch", ["cross", "single", "pooled"])
@pytest.mark.parametrize("horizon", [1, 5, 21, 63])
def test_daily_scores_keep_the_old_lag(branch, horizon):
    score, returns = _data(branch, DAYS)
    out = statistic(_look(horizon, branch), score, returns)
    assert out["nw_lag"] == horizon
    assert out["t"] == pytest.approx(
        _t_with_lag(branch, score, returns, horizon, horizon), abs=1e-12
    )


@pytest.mark.parametrize("branch", ["cross", "single", "pooled"])
@pytest.mark.parametrize("horizon,lag", [(5, 1), (21, 1), (63, 3), (126, 6), (252, 12)])
def test_month_end_scores_lag_in_months(branch, horizon, lag):
    score, returns = _data(branch, MONTH_ENDS)
    out = statistic(_look(horizon, branch), score, returns)
    assert out["nw_lag"] == lag
    assert out["t"] == pytest.approx(
        _t_with_lag(branch, score, returns, horizon, lag), abs=1e-12
    )


@pytest.mark.parametrize("branch", ["cross", "single", "pooled"])
def test_monthly_returns_take_a_horizon_in_months(branch):
    rng = np.random.default_rng(3)
    cols = ["A"] if branch == "single" else COLS
    returns = pd.DataFrame(
        rng.normal(0, 0.04, (len(MONTH_ENDS), len(cols))), MONTH_ENDS, cols
    )
    score = pd.DataFrame(rng.normal(size=returns.shape), MONTH_ENDS, cols)
    assert statistic(_look(3, branch), score, returns)["nw_lag"] == 3


def test_lag_counts_the_gap_on_the_returns_index():
    assert nw_lag(21, DAYS[::5], DAYS) == 5  # weekly scores
    assert nw_lag(1, MONTH_ENDS, DAYS) == 1
    assert nw_lag(21, DAYS[:1], DAYS) == 21  # one date: no gap to read

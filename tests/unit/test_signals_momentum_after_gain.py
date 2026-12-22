"""IDEA-070 (G274): 12-1 momentum held only after a winning month. Made-up prices, code checks only."""

import numpy as np
import pandas as pd
import pytest

from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.registry import signals

pytestmark = pytest.mark.unit

SHORT = {"lookback": 60, "skip": 5, "spread_sessions": 10, "min_names": 6}


def _fn():
    return signals()["xsmom_12_1_after_gain"].fn


def _prices(daily: np.ndarray) -> pd.DataFrame:
    idx = pd.bdate_range("2015-01-02", periods=len(daily))
    cols = [f"F{i:02d}" for i in range(daily.shape[1])]
    return pd.DataFrame(100 * np.exp(np.cumsum(daily, axis=0)), index=idx, columns=cols)


def _bundle(tr: pd.DataFrame) -> SignalBundle:
    return SignalBundle(
        research_clock=tr.index[-1], data={"etf_bars": {"tr_index": tr}}
    )


def _random(n: int = 250, funds: int = 9, seed: int = 3) -> pd.DataFrame:
    return _prices(np.random.default_rng(seed).normal(0, 0.01, (n, funds)))


def _trend_then(last_month_sign: float, funds: int = 9) -> pd.DataFrame:
    """Each fund drifts at its own rate; in the last 10 rows the drifts keep or flip."""
    drift = np.linspace(-0.004, 0.004, funds)
    daily = np.tile(drift, (120, 1))
    daily[-10:] *= last_month_sign
    return _prices(daily)


def test_rank_is_given_while_winners_keep_winning():
    tr = _trend_then(1.0)
    score = _fn()(_bundle(tr), SHORT)
    assert score.iloc[-1].notna().all()
    assert score.iloc[-1].idxmax() == "F08" and score.iloc[-1].idxmin() == "F00"


def test_no_score_for_any_fund_after_winners_lose():
    score = _fn()(_bundle(_trend_then(-1.0)), SHORT)
    assert score.iloc[-1].isna().all()
    assert score.iloc[-12].notna().all()  # before the turn the gate was on


def test_gate_and_rank_against_a_plain_loop():
    tr = _random()
    tr.iloc[:100, 2] = np.nan  # a fund that lists late
    score = _fn()(_bundle(tr), SHORT)
    mom = tr.shift(5) / tr.shift(60) - 1
    ret = tr / tr.shift(10) - 1
    states = []
    for i, day in enumerate(tr.index):
        on = False
        if i >= 10:
            prior = mom.iloc[i - 10]
            have = prior.notna() & ret.iloc[i].notna()
            if have.sum() >= 6:
                order = prior[have].sort_values(kind="stable").index
                k = len(order) // 3
                on = ret.iloc[i][order[-k:]].mean() > ret.iloc[i][order[:k]].mean()
        states.append(on)
        want = mom.iloc[i].rank(pct=True) - 0.5
        if on:
            pd.testing.assert_series_equal(score.loc[day], want, check_names=False)
        else:
            assert score.loc[day].isna().all(), day
    assert 10 < sum(states) < len(states) - 10  # both states were checked


def test_needs_fifteen_funds_by_default():
    params = {"lookback": 60, "skip": 5, "spread_sessions": 10}
    few = _fn()(_bundle(_random(funds=14)), params)
    enough = _fn()(_bundle(_random(funds=15)), params)
    assert few.notna().sum().sum() == 0
    assert enough.notna().sum().sum() > 0


def test_prices_after_t_leave_the_score_at_t_unchanged():
    tr = _random()
    cut = tr.index[180]
    changed = tr.copy()
    changed.loc[changed.index > cut] *= np.linspace(0.5, 2.0, tr.shape[1])
    changed.iloc[190:] = changed.iloc[190:] ** 1.1
    a = _fn()(_bundle(tr), SHORT).loc[:cut]
    b = _fn()(_bundle(changed), SHORT).loc[:cut]
    assert a.notna().sum().sum() > 0
    pd.testing.assert_frame_equal(a, b)


def test_first_score_starts_the_frame_and_changes_no_later_value():
    tr = _random()
    day = tr.index[150]
    full = _fn()(_bundle(tr), SHORT)
    late = _fn()(_bundle(tr), {**SHORT, "first_score": str(day.date())})
    assert late.index[0] == day and len(late) == len(tr) - 150
    pd.testing.assert_frame_equal(late, full.loc[day:])

"""The currency carry book's target (G262, IDEA-067), on made-up returns and carry."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.library.carry import currency_carry_ranked

pytestmark = pytest.mark.unit

ROOTS = ["6A", "6B", "6C", "6E", "6J", "6M", "6N", "6S"]
CARRY = dict(zip(ROOTS, [0.03, 0.01, 0.00, -0.01, -0.03, 0.06, 0.02, -0.02]))


def _bundle(n=400, wild=None, carry=None):
    days = pd.bdate_range("2011-01-03", periods=n)
    # the same size of move every day, so every currency has the same volatility unless one is made wilder
    step = np.where(np.arange(n) % 2 == 0, 0.005, -0.005)
    ret = pd.DataFrame({r: step for r in ROOTS}, index=days)
    if wild:
        ret[wild] *= 2.0
    c = (
        pd.DataFrame({r: CARRY[r] for r in ROOTS}, index=days)
        if carry is None
        else carry
    )
    data = {"futures_curve": {"carry": c}, "futures_returns": {"ret": ret}}
    return SignalBundle(research_clock=days[-1], data=data)


def test_rank_less_the_middle_rank_and_sums_to_zero():
    w = currency_carry_ranked(_bundle(), {})
    last = w.iloc[-1]
    order = pd.Series(CARRY).rank()
    sigma = _bundle().futures("ret")["6A"].tail(252).std()
    pd.testing.assert_series_equal(last, (order - 4.5) / sigma, check_names=False)
    assert abs(last.sum()) < 1e-9 and last["6M"] > 0 > last["6J"]


def test_a_wilder_currency_is_held_smaller():
    calm = currency_carry_ranked(_bundle(), {}).iloc[-1]
    wild = currency_carry_ranked(_bundle(wild="6M"), {}).iloc[-1]
    assert abs(wild.sum()) < 1e-9
    assert wild["6M"] / wild.abs().sum() < calm["6M"] / calm.abs().sum()


def test_nothing_is_held_before_a_year_of_returns():
    w = currency_carry_ranked(_bundle(), {})
    assert w.iloc[:251].isna().all().all() and w.iloc[251].notna().all()


def test_a_missing_carry_is_carried_five_sessions_and_then_drops_the_currency():
    days = _bundle().futures("ret").index
    c = pd.DataFrame({r: CARRY[r] for r in ROOTS}, index=days)
    c.iloc[-8:, 0] = np.nan
    w = currency_carry_ranked(_bundle(carry=c), {})
    assert w["6A"].iloc[-4] == pytest.approx(w["6A"].iloc[-8])
    assert np.isnan(w["6A"].iloc[-1]) and abs(w.iloc[-1].sum()) < 1e-9
    c.iloc[-8:, 1:3] = np.nan  # five left: hold nothing
    assert currency_carry_ranked(_bundle(carry=c), {}).iloc[-1].isna().all()


def test_a_later_day_changes_no_earlier_target():
    rng = np.random.default_rng(1)
    days = _bundle().futures("ret").index
    carry = pd.DataFrame(rng.normal(0, 0.02, (len(days), 8)), index=days, columns=ROOTS)
    full = _bundle(carry=carry)
    cut = full.truncate(days[320])
    a = currency_carry_ranked(full, {}).loc[: days[320]]
    pd.testing.assert_frame_equal(a, currency_carry_ranked(cut, {}))

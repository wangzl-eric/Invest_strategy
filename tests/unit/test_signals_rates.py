"""Track C duration signals (alpha_research/signals/library/rates.py), on hand-built curves."""

import numpy as np
import pandas as pd
import pytest

from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.library.rates import (
    duration_carry_rolldown,
    interp_yield,
    policy_path_priced_change,
)

IDX = pd.bdate_range("2020-01-01", periods=10)
KNOTS = {"DTB3": 0.25, "DGS2": 2.0, "DGS10": 10.0, "DGS30": 30.0}


def _bundle(curve: dict, curve_feat=None, etfs=("SHY", "TLT")) -> SignalBundle:
    macro = pd.DataFrame(curve, index=IDX)
    px = pd.DataFrame(100.0, index=IDX, columns=list(etfs))
    px.iloc[:3, -1] = np.nan  # a late-inception ETF
    data = {"etf_bars": {"tr_index": px}, "fred": {"value": macro}}
    if curve_feat is not None:
        data["futures_curve"] = {"slope": curve_feat}
    return SignalBundle(research_clock=IDX[-1], data=data)


@pytest.mark.unit
def test_interp_is_linear_and_flat_beyond_the_knots():
    tenors = np.array([0.25, 2.0, 10.0])
    curve = pd.DataFrame([[1.0, 2.0, 4.0]], index=IDX[:1])
    assert interp_yield(tenors, curve, 6.0).iloc[0] == pytest.approx(3.0)
    assert interp_yield(tenors, curve, 0.1).iloc[0] == pytest.approx(1.0)
    assert interp_yield(tenors, curve, 30.0).iloc[0] == pytest.approx(4.0)


@pytest.mark.unit
def test_carry_rolldown_matches_the_hand_computation():
    # 3m 1%, 2y 2%, 10y 4%, 30y 5%
    b = _bundle({"DTB3": 1.0, "DGS2": 2.0, "DGS10": 4.0, "DGS30": 5.0})
    params = {"knots": KNOTS, "etfs": {"SHY": [2.0, 1.9], "TLT": [20.0, 16.0]}}
    s = duration_carry_rolldown(b, params)
    # SHY: y(2)=2, y(1)=1+(0.75/1.75)*1; carry 1, roll 1.9*(2-y(1))
    y1 = 1.0 + 0.75 / 1.75
    assert s["SHY"].iloc[-1] == pytest.approx((1.0 + 1.9 * (2.0 - y1)) / 1.9)
    # TLT: y(20)=4.5, y(19)=4.45; carry 3.5, roll 16*0.05
    assert s["TLT"].iloc[-1] == pytest.approx((3.5 + 16 * 0.05) / 16)
    assert s["TLT"].iloc[:3].isna().all()  # no score before the ETF trades


@pytest.mark.unit
def test_an_inverted_curve_scores_negative():
    b = _bundle({"DTB3": 5.0, "DGS2": 4.5, "DGS10": 4.0, "DGS30": 4.2})
    params = {"knots": KNOTS, "etfs": {"SHY": [2.0, 1.9], "TLT": [20.0, 16.0]}}
    s = duration_carry_rolldown(b, params)
    assert (s["SHY"].dropna() < 0).all()


@pytest.mark.unit
def test_a_missing_knot_gives_nan_not_a_partial_curve():
    curve = {"DTB3": 1.0, "DGS2": 2.0, "DGS10": 4.0, "DGS30": np.nan}
    b = _bundle(curve)
    params = {"knots": KNOTS, "etfs": {"SHY": [2.0, 1.9]}}
    assert duration_carry_rolldown(b, params)["SHY"].isna().all()


@pytest.mark.unit
def test_policy_path_scores_priced_cuts_positive_on_every_target():
    slope = pd.DataFrame({"ZQ": np.r_[np.full(5, 0.01), np.full(5, -0.02)]}, index=IDX)
    b = _bundle({"DTB3": 1.0}, curve_feat=slope)
    s = policy_path_priced_change(b, {"root": "ZQ", "targets": ["SHY", "TLT"]})
    assert s["SHY"].iloc[0] == pytest.approx(-0.01)  # hikes priced -> underweight
    assert s["SHY"].iloc[-1] == pytest.approx(0.02)  # cuts priced -> long duration
    assert s["TLT"].iloc[:3].isna().all()
    pd.testing.assert_series_equal(
        s["SHY"].iloc[3:], s["TLT"].iloc[3:], check_names=False
    )

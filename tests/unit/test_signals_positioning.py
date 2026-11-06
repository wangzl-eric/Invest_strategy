"""Unit tests for the IDEA-036 trend-trigger positioning state (2026-11-05)."""

import numpy as np
import pandas as pd
import pytest

from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.library.positioning import (
    threshold_dispersion,
    trigger_distance,
)


def _bundle(px: pd.DataFrame) -> SignalBundle:
    return SignalBundle(
        research_clock=px.index[-1], data={"etf_bars": {"tr_index": px}}
    )


def test_trigger_distance_is_range_midpoint_in_n_day_vols():
    idx = pd.bdate_range("2020-01-01", periods=60)
    rng = np.random.default_rng(0)
    px = pd.DataFrame(
        {"A": 100 * np.exp(np.cumsum(rng.normal(0, 0.01, 60)))}, index=idx
    )
    d = trigger_distance(px, lookback=20, vol_span=10)
    t = idx[-1]
    window = px["A"].iloc[-20:]
    mid = (window.max() + window.min()) / 2
    vol = px["A"].pct_change().ewm(span=10, min_periods=10).std().iloc[-1]
    expected = abs(px["A"].iloc[-1] - mid) / (vol * px["A"].iloc[-1] * np.sqrt(20))
    assert d.loc[t, "A"] == pytest.approx(expected)
    assert d["A"].iloc[:19].isna().all()  # no value before the window is full


def test_threshold_dispersion_is_a_causal_percentile():
    idx = pd.bdate_range("2019-01-01", periods=400)
    rng = np.random.default_rng(1)
    px = pd.DataFrame(
        100 * np.exp(np.cumsum(rng.normal(0, 0.01, (400, 5)), axis=0)),
        index=idx,
        columns=list("ABCDE"),
    )
    params = {"lookbacks": [10, 20], "vol_span": 10, "min_names": 3, "min_periods": 60}
    out = threshold_dispersion(_bundle(px), params)
    assert list(out.columns) == ["THRESH_DISP_PCT"]
    vals = out["THRESH_DISP_PCT"].dropna()
    assert len(vals) > 200
    assert vals.between(0, 1).all()
    # truncating the future does not change the past
    cut = idx[300]
    trunc = threshold_dispersion(_bundle(px.loc[:cut]), params)
    pd.testing.assert_series_equal(
        out["THRESH_DISP_PCT"].loc[:cut], trunc["THRESH_DISP_PCT"], check_freq=False
    )


def test_threshold_dispersion_needs_min_names():
    idx = pd.bdate_range("2019-01-01", periods=200)
    px = pd.DataFrame(
        100 + np.arange(200)[:, None] * np.array([0.1, 0.2]),
        index=idx,
        columns=["A", "B"],
    )
    out = threshold_dispersion(
        _bundle(px),
        {"lookbacks": [10], "vol_span": 10, "min_names": 3, "min_periods": 20},
    )
    assert out["THRESH_DISP_PCT"].isna().all()

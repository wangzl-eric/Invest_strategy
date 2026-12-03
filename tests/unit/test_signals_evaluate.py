"""Evaluation battery (WP-2.2): labels, IC inference, fold IC, decay, portfolios."""

import numpy as np
import pandas as pd
import pytest

from alpha_research.signals.evaluate import (
    adjusted_open,
    daily_ic,
    decay,
    evaluate,
    fold_ic,
    forward_excess_returns,
    hac_mean_test,
    portfolio_returns,
    positions,
)
from alpha_research.signals.spec import SignalManifest
from tests.unit.signal_fixtures import TICKERS, market

pytestmark = pytest.mark.unit


def _manifest(scope="cross_sectional", **over):
    return SignalManifest.model_validate(
        {
            "signal_id": "planted",
            "family": "test_family",
            "scope": scope,
            "primary_horizon": 21,
            "rebalance_days": 5,
            "signal_fn": "tests.unit.signal_fixtures:planted_signal",
            "inputs": [{"kind": "etf_bars", "ids": TICKERS}],
            "target_universe": TICKERS,
            **over,
        }
    )


def test_forward_label_starts_at_next_open():
    idx = pd.bdate_range("2024-01-01", periods=6)
    adj = pd.DataFrame({"A": [100, 101, 102, 104, 108, 116.0]}, idx)
    rf = pd.Series(0.0, idx)
    fwd = forward_excess_returns(adj, rf, 2)
    # entry at the t+1 open (101), exit two sessions later (104)
    assert fwd.iloc[0, 0] == pytest.approx(104 / 101 - 1)
    assert fwd.iloc[-3:, 0].isna().all()
    rf_fwd = forward_excess_returns(adj, pd.Series(0.001, idx), 2)
    assert rf_fwd.iloc[0, 0] == pytest.approx(104 / 101 - 1 - 0.002)


def test_adjusted_open_carries_distributions():
    b = market(n=50)
    adj = adjusted_open(b, TICKERS)
    ratio = adj / b.etf("open")
    pd.testing.assert_frame_equal(ratio, b.etf("tr_index") / b.etf("close"))


def test_hac_t_is_smaller_than_naive_t_on_overlapping_labels():
    rng = np.random.default_rng(1)
    shocks = rng.normal(0.02, 1.0, 3000)
    overlapping = pd.Series(np.convolve(shocks, np.ones(21), "valid") / 21)
    hac = hac_mean_test(overlapping, lag=21)
    naive = overlapping.mean() / (overlapping.std() / np.sqrt(len(overlapping)))
    assert abs(hac["tstat"]) < abs(naive) / 2
    assert hac_mean_test(overlapping.iloc[:10], lag=21)["tstat"] is None


@pytest.mark.parametrize("scope", ["cross_sectional", "time_series"])
def test_planted_edge_is_found_and_noise_is_not(scope):
    b = market()
    fwd = forward_excess_returns(
        adjusted_open(b, TICKERS), pd.Series(0.0, b.calendar), 21
    )
    planted = b.curve("carry")
    ic = daily_ic(planted, fwd, scope)
    assert ic["ic"].mean() > 0.2 and ic["rank_ic"].mean() > 0.1
    noise = pd.DataFrame(
        np.random.default_rng(9).normal(size=planted.shape), planted.index, TICKERS
    )
    t = hac_mean_test(daily_ic(noise, fwd, scope)["ic"], 21)["tstat"]
    assert abs(t) < 3


def test_fold_ic_reports_every_fold_positive_for_a_stable_edge():
    b = market()
    fwd = forward_excess_returns(
        adjusted_open(b, TICKERS), pd.Series(0.0, b.calendar), 21
    )
    out = fold_ic(b.curve("carry"), fwd, "cross_sectional", 21)
    assert out["available"] and out["n_folds"] == 5 and out["n_positive"] == 5
    assert all(f["accuracy"] > 0.5 for f in out["folds"])
    assert not fold_ic(b.curve("carry").iloc[:50], fwd, "cross_sectional", 21)[
        "available"
    ]


def test_decay_of_a_persistent_score_outlasts_rebalance():
    b = market()
    fwd = forward_excess_returns(
        adjusted_open(b, TICKERS), pd.Series(0.0, b.calendar), 21
    )
    smooth = b.etf("tr_index").pct_change(126)  # slow score, ~no edge
    out = decay(smooth, fwd, "time_series", 5)
    assert set(out["ic_by_lag"]) >= {"0", "21", "126"}
    planted = decay(b.curve("carry"), fwd, "cross_sectional", 5)
    # the planted label is a one-shot forward return: it decays within a month
    assert planted["half_life_days"] is not None and planted["half_life_days"] < 21


def test_positions_and_next_open_booking():
    idx = pd.bdate_range("2024-01-01", periods=5)
    scores = pd.DataFrame({"A": [1.0] * 5, "B": [-1.0] * 5}, idx)
    w = positions(scores, "cross_sectional")
    assert (w.abs().sum(axis=1) == 1).all() and (w.sum(axis=1) == 0).all()
    r = pd.DataFrame({"A": [0, 0, 0.01, 0.01, 0.01], "B": [0.0] * 5}, idx)
    pf = portfolio_returns(
        w, r, pd.Series(0.0, idx), rebalance_days=1, cost_bps=0, self_financing=True
    )
    # weights decided at t=0 earn the open-to-open return booked at t=2
    assert pf["gross"].loc[idx[2]] == pytest.approx(0.005)


def test_evaluate_payload_shape():
    b = market()
    m = _manifest()
    out = evaluate(m, b, b.curve("carry"))
    assert out["gate_statistic"] == "rank_ic"
    assert out["primary"]["tstat"] > 5
    assert set(out["horizons"]) == {"1", "5", "21", "63"}
    assert set(out["baselines"]) == {"equal_weight", "inverse_vol", "momentum_12_1"}
    assert out["beats_baselines"] is True
    assert "quantile_spread" in out["portfolios"]
    ts = evaluate(_manifest(scope="time_series"), b, b.curve("carry"))
    assert ts["gate_statistic"] == "ic" and "long_flat" in ts["portfolios"]


# 2026-12-03 (RF-TEAM G6): known answer that pins the risk-free day count.
def test_risk_free_daily_is_annual_rate_per_trading_session():
    """DTB3 4.00 (annual %) is 0.04 / 252 a session; 252 sessions take off 4.00%.

    The screen applies the rate once per session (h of them in a label), so a
    calendar-day rate (/ 360) would take off only 252 / 360 = 70% of it.
    """
    from alpha_research.signals.bundle import SignalBundle
    from alpha_research.signals.evaluate import label_rf, risk_free_daily

    idx = pd.bdate_range("2024-01-02", periods=300)
    fred = pd.DataFrame({"DTB3": [4.00]}, index=[pd.Timestamp("2023-12-29")])
    b = SignalBundle(research_clock=idx[-1], data={"fred": {"value": fred}})
    rf = risk_free_daily(b, idx)
    assert rf.iloc[0] == pytest.approx(0.04 / 252)  # 0.000158730 a session
    assert rf.iloc[:252].sum() == pytest.approx(0.04)  # one year of sessions
    # a 21-session label takes off 21 sessions of rf: 0.3333%, not 0.2333%
    adj = pd.DataFrame({"A": np.ones(len(idx))}, index=idx)
    fwd = forward_excess_returns(adj, rf, 21)
    assert fwd["A"].iloc[0] == pytest.approx(-21 * 0.04 / 252)
    assert label_rf(b, idx, "futures").eq(0.0).all()
    no_rf = SignalBundle(research_clock=idx[-1], data={"etf_bars": {"close": adj}})
    assert risk_free_daily(no_rf, idx).eq(0.0).all()

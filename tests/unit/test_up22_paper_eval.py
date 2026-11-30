"""UP-22 (DX43): the fixed train/validation/test split, the paper-style tables of the
screen and the review, the display-only baselines and the validation ÷ train kill input."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_research.backtests.stats.paper_split import FIXED, SHORT, fixed_split
from alpha_research.review.engine import BacktestResult
from alpha_research.review.main_table import (
    DISPLAY_BASELINES,
    display_baseline_books,
    kill_input,
    render_main_table,
    review_main_table,
)
from alpha_research.review.pipeline import _kill_checks
from alpha_research.signals.evaluate import daily_ic
from alpha_research.signals.paper_table import (
    render_screen_paper,
    screen_multiple_testing_line,
    screen_paper_table,
)

pytestmark = pytest.mark.unit

THR = {"is_oos_sharpe_ratio_min": 0.5}


# --- the split ---------------------------------------------------------------


def test_fixed_split_calendar_boundaries_and_purge():
    idx = pd.bdate_range("2010-01-01", "2025-03-25")
    sp = fixed_split(idx, purge=6)
    assert sp["method"] == FIXED
    tr, va = sp["train"], sp["validation"]
    assert not (tr & va).any()
    assert va[va].index.min() == pd.Timestamp("2022-01-03")
    last_train = idx[idx <= "2021-12-31"]
    assert tr[tr].index.max() == last_train[-7]  # last h+1 = 6 days purged
    cut = fixed_split(idx, cutoff=pd.Timestamp("2024-06-30"))
    assert cut["validation"][cut["validation"]].index.max() <= pd.Timestamp(
        "2024-06-30"
    )
    assert cut["cutoff"] == "2024-06-28"


def test_fixed_split_short_history_is_70_30():
    idx = pd.bdate_range("2018-01-01", "2025-01-01")
    sp = fixed_split(idx)
    assert sp["method"] == SHORT
    frac = sp["train"].sum() / len(idx)
    assert frac == pytest.approx(0.70, abs=0.01)


# --- the screen table --------------------------------------------------------


def _frames(flip: bool, seed: int = 0):
    """XS panel whose edge is positive before 2022 and, with ``flip``, negative after."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2012-01-02", "2024-12-31")
    cols = [f"T{i}" for i in range(10)]
    s = pd.DataFrame(rng.standard_normal((len(idx), 10)), index=idx, columns=cols)
    beta = pd.Series(0.3, index=idx)
    if flip:
        beta[idx >= "2022-01-01"] = -0.3
    fwd = s.mul(beta, axis=0) + pd.DataFrame(
        rng.standard_normal((len(idx), 10)), index=idx, columns=cols
    )
    adj = (
        1
        + 0.01
        * pd.DataFrame(rng.standard_normal((len(idx), 10)), index=idx, columns=cols)
    ).cumprod()
    return {
        "ic_daily_primary": daily_ic(s, fwd, "cross_sectional"),
        "fwd_excess_primary": fwd,
        "adj_open": adj,
    }


def test_screen_table_full_column_is_the_gate_ic_and_flags_a_sign_flip():
    ef = _frames(flip=True)
    t = screen_paper_table(ef, scope="cross_sectional", h=5)
    sig = t["rows"]["signal"]
    assert sig["full"]["ic"] == pytest.approx(ef["ic_daily_primary"]["rank_ic"].mean())
    assert sig["train"]["ic"] > 0 > sig["validation"]["ic"]
    assert any("changes sign" in f for f in t["red_flags"])
    assert set(t["rows"]) >= {"signal", "reversal_1m", "ts_momentum"}
    md = "\n".join(render_screen_paper(t))
    assert md.startswith("## Paper-style table") and "color:red" in md


def test_screen_table_clean_edge_has_no_sign_flag():
    t = screen_paper_table(_frames(flip=False), scope="cross_sectional", h=5)
    assert not any("changes sign" in f for f in t["red_flags"])
    assert t["split"]["purge_days"] == 6


def test_screen_multiple_testing_line():
    r = {
        "fdr": {"n_family_specs": 5, "bh_adjusted_p": 0.04},
        "checks": {"fdr": {"threshold": 0.067}},
    }
    diag = {
        "family_stats": {"n_eff": 3.5, "ras": {"available": False, "reason": "59 rows"}}
    }
    line = screen_multiple_testing_line(r, 7, diag)
    assert "n_trials = 7" in line and "n_eff 3.5" in line and "0.0400" in line
    assert "RAS n/a (59 rows)" in line


# --- the kill input ----------------------------------------------------------


def test_kill_uses_validation_over_train_and_keeps_walkforward():
    battery = {"walkforward_oos_sharpe_mean": 0.8}
    paper = {"input": "x", "ratio": 0.3, "train_sharpe": 1.0, "validation_sharpe": 0.3}
    k = _kill_checks(THR, battery, [], {"sharpe_ratio": 1.0}, paper=paper)[
        "is_oos_ratio"
    ]
    assert k["value"] == 0.3 and k["breached"]
    assert k["walkforward_ratio"] == pytest.approx(0.8)
    legacy = _kill_checks(THR, battery, [], {"sharpe_ratio": 1.0})["is_oos_ratio"]
    assert legacy == {"value": pytest.approx(0.8), "threshold": 0.5, "breached": False}
    none = _kill_checks(THR, battery, [], {"sharpe_ratio": 1.0}, paper={"ratio": None})
    assert "is_oos_ratio" not in none  # train Sharpe ≤ 0: not measurable


def test_kill_input_ratio_on_segments():
    idx = pd.bdate_range("2015-01-01", "2025-03-25")
    rng = np.random.default_rng(1)
    ex = pd.Series(0.01 * rng.standard_normal(len(idx)), index=idx)
    ex[idx <= "2021-12-31"] += 0.001
    k = kill_input(ex)
    assert k["train_sharpe"] > k["validation_sharpe"]
    assert k["ratio"] == pytest.approx(k["validation_sharpe"] / k["train_sharpe"])


# --- the review table --------------------------------------------------------


def _market(T=2600, seed=2):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2014-01-01", periods=T)
    cols = ["A", "B", "SPY", "IEF", "BIL"]
    drift = np.array([0.0003, 0.0002, 0.0004, 0.0001, 0.00005])
    vol = np.array([0.012, 0.01, 0.011, 0.004, 0.0002])
    r = pd.DataFrame(drift + vol * rng.standard_normal((T, 5)), index=idx, columns=cols)
    return (1 + r).cumprod() * 100


def test_display_baselines_are_causal():
    px = _market()
    up, extra = px[["A", "B"]], px[["SPY", "IEF", "BIL"]]
    books = display_baseline_books(up, extra)
    assert set(books) == set(DISPLAY_BASELINES)
    cut = px.index[1500]
    px2 = px.copy()
    px2.loc[px2.index > cut] *= 1.5  # move only the future
    books2 = display_baseline_books(px2[["A", "B"]], px2[["SPY", "IEF", "BIL"]])
    for name in DISPLAY_BASELINES:
        a, b = books[name][0].loc[:cut], books2[name][0].loc[:cut]
        pd.testing.assert_frame_equal(a, b, check_exact=False)
    w = books["simple trend (10m SMA, else BIL)"][0].dropna(how="all")
    assert np.allclose(w.sum(axis=1), 1.0)


def test_review_main_table_rows_and_red_flags():
    px = _market()
    up = px[["A", "B"]]
    rng = np.random.default_rng(9)  # a strategy that earns nothing
    weak = pd.Series(0.005 * rng.standard_normal(len(px)) - 0.0002, index=px.index)
    primary = BacktestResult(
        daily_returns=weak,
        equity_curve=pd.DataFrame(),
        weights=pd.DataFrame(),
        excess_returns=weak,
    )
    t = review_main_table(
        primary=primary,
        gross=None,
        baseline=primary,
        universe_prices=up,
        prices=px,
        benchmark="SPY",
        extra=px[["SPY", "IEF", "BIL"]],
        bps=5.0,
        rf_daily=None,
    )
    assert "strategy" in t["rows"] and all(n in t["rows"] for n in DISPLAY_BASELINES)
    assert t["split"]["method"] == FIXED
    assert any("loses to SPY buy & hold" in f for f in t["red_flags"])
    md = "\n".join(render_main_table(t))
    assert md.startswith("## Main Table (DX43)") and "**Validation**" in md

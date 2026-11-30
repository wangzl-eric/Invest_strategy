"""UP-23 (DX43): never-a-trial diagnostics — screen placebo, family n_eff/RAS, shifted
windows, the signal_diagnostics log, the review placebo and the crisis-window table."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_research.review.crisis_windows import (
    crisis_table,
    render_crisis_table,
    sixty_forty,
)
from alpha_research.review.diagnostics import review_placebo
from alpha_research.signals.diagnostics.family import (
    effective_rank,
    rademacher_complexity,
    ras_bounds,
)
from alpha_research.signals.diagnostics.placebo import screen_placebo
from alpha_research.signals.diagnostics.shifted import shifted_windows
from alpha_research.signals.evaluate import daily_ic
from alpha_research.signals.ledger import SignalLedger

pytestmark = pytest.mark.unit


def _panel(T=900, N=12, beta=0.0, seed=0):
    """Scores and forward returns; ``beta`` plants a cross-sectional edge."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2012-01-02", periods=T)
    cols = [f"T{i}" for i in range(N)]
    s = pd.DataFrame(rng.standard_normal((T, N)), index=idx, columns=cols)
    f = beta * s + pd.DataFrame(rng.standard_normal((T, N)), index=idx, columns=cols)
    return s, f


# --- screen placebo --------------------------------------------------------


def test_screen_placebo_real_is_the_batterys_gate_ic():
    s, f = _panel(beta=0.1)
    out = screen_placebo(s, f, "cross_sectional", 5, n_reps=20)
    assert out["real"] == pytest.approx(
        daily_ic(s, f, "cross_sectional")["rank_ic"].mean()
    )


def test_screen_placebo_null_is_centred_and_a_planted_edge_clears_it():
    s, f = _panel(beta=0.0)
    null = screen_placebo(s, f, "cross_sectional", 5, n_reps=100)
    assert abs(null["placebo_mean"]) < 0.01
    s, f = _panel(beta=0.2)
    edge = screen_placebo(s, f, "cross_sectional", 5, n_reps=100)
    assert edge["beats_p95"] and edge["real_percentile"] == 100.0


def test_screen_placebo_time_series_rotation():
    s, f = _panel(N=1, beta=0.3)
    out = screen_placebo(s, f, "time_series", 1, n_reps=50)
    assert out["available"] and out["beats_p95"]
    short = screen_placebo(s.iloc[:400], f.iloc[:400], "time_series", 1, n_reps=5)
    assert not short["available"]


# --- family n_eff / RAS ----------------------------------------------------


def test_effective_rank_counts_near_copies_once():
    rng = np.random.default_rng(1)
    base = rng.standard_normal(1000)
    copies = pd.DataFrame(
        {f"c{i}": base + 1e-3 * rng.standard_normal(1000) for i in range(6)}
    )
    assert effective_rank(copies) == pytest.approx(1.0, abs=0.05)
    indep = pd.DataFrame(rng.standard_normal((1000, 6)))
    assert effective_rank(indep) == pytest.approx(6.0, abs=0.3)


def test_rademacher_ignores_duplicates_and_respects_massart():
    rng = np.random.default_rng(2)
    X = rng.standard_normal((200, 5)) * 0.1
    r1, _ = rademacher_complexity(X, draws=4000, seed=0)
    r2, _ = rademacher_complexity(np.hstack([X, X]), draws=4000, seed=0)
    assert r1 == pytest.approx(r2)
    T, N = X.shape
    massart = np.linalg.norm(X, axis=0).max() * np.sqrt(2 * np.log(N)) / T
    assert 0 < r1 <= massart


def test_ras_bounds_are_below_the_estimates():
    rng = np.random.default_rng(3)
    X = 0.02 + 0.1 * rng.standard_normal((120, 4))
    b = ras_bounds(X, n_union=10, kappa=1.0, draws=2000)
    for th, sa, sg, bd in zip(
        b["theta_hat"], b["search_adjusted"], b["subgaussian_lower"], b["bounded_lower"]
    ):
        assert bd < sa < th and sg < th
    assert b["N_union"] == 10


# --- shifted windows -------------------------------------------------------


def test_shifted_windows_five_variants_same_sign():
    rng = np.random.default_rng(4)
    idx = pd.bdate_range("2010-01-01", "2020-12-31")
    ic = pd.Series(0.05 + 0.1 * rng.standard_normal(len(idx)), index=idx)
    out = shifted_windows(ic, 5)
    assert out["n_windows"] == 5 and out["n_same_sign"] == 5
    assert [w["variant"] for w in out["windows"]] == [
        "start +1y",
        "start +2y",
        "start +3y",
        "end -1y",
        "end -2y",
    ]
    assert out["windows"][0]["start"] == "2011-01-01"


# --- the log never touches the BH family -----------------------------------


def test_record_diagnostic_leaves_bh_untouched(test_db):
    led = SignalLedger(session=test_db)
    led.record(
        signal_id="s1",
        family="fam",
        spec_hash="h1",
        evidence_tier="T2",
        primary_horizon=5,
        research_clock="2024-01-01",
        ic_mean=0.02,
        ic_tstat=2.5,
        p_value=0.01,
        verdict="FAIL",
    )
    before = led.bh_adjust("fam", "h1", 0.01)
    for kind in ("placebo", "family_stats", "shifted_windows"):
        led.record_diagnostic(
            signal_id="s1", family="fam", spec_hash="h1", kind=kind, headline=1.0
        )
    assert led.bh_adjust("fam", "h1", 0.01) == before
    assert len(led.family_summary("fam")) == 1
    assert sorted(led.diagnostics("h1")["kind"]) == [
        "family_stats",
        "placebo",
        "shifted_windows",
    ]


# --- review placebo --------------------------------------------------------


def _market(T=1500, seed=5):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2010-01-04", periods=T)
    r = pd.DataFrame(0.01 * rng.standard_normal((T, 2)), index=idx, columns=["A", "B"])
    return r, (1 + r).cumprod() * 100


def _kw(mult):
    return {"cost_bps": 0.0, "shift_bars": 1}


def test_review_placebo_rewards_timing_not_structure():
    r, px = _market()
    timed = pd.DataFrame(0.0, index=px.index, columns=px.columns)
    timed["A"] = np.sign(r["A"].shift(-1)).fillna(
        0.0
    )  # oracle timing: look-ahead on purpose
    out = review_placebo(timed, px, _kw, n_reps=40)
    assert out["available"] and out["beats_p95"]
    static = pd.DataFrame(0.5, index=px.index, columns=px.columns)
    flat = review_placebo(static, px, _kw, n_reps=40)
    assert flat["placebo_std"] == pytest.approx(0.0, abs=1e-9)
    assert not flat["beats_p95"]


def test_review_placebo_needs_two_years_each_way():
    _, px = _market(T=400)
    w = pd.DataFrame(0.5, index=px.index, columns=px.columns)
    assert not review_placebo(w, px, _kw, n_reps=5)["available"]


# --- crisis windows --------------------------------------------------------


def test_crisis_table_returns_coverage_and_embargo():
    idx = pd.bdate_range("2019-01-01", "2024-12-31")
    strat = pd.Series(0.0, index=idx)
    strat.loc["2020-02-20":"2020-03-23"] = -0.01
    spy = pd.Series(0.001, index=idx)
    t = crisis_table(
        {"strategy": strat, "SPY": spy}, data_end=pd.Timestamp("2025-03-25")
    )
    rows = {w["window"]: w for w in t["windows"]}
    covid = rows["COVID crash"]
    n = covid["strategy"]["n_days"]
    assert covid["strategy"]["return"] == pytest.approx(0.99**n - 1)
    assert covid["strategy"]["max_drawdown"] == pytest.approx(0.99**n - 1)
    assert covid["benchmarks"]["SPY"]["strategy_minus"] == pytest.approx(
        (0.99**n - 1) - (1.001**n - 1)
    )
    assert rows["GFC"]["status"] == "not covered"
    assert rows["2025 Liberation Day"]["status"] == "embargoed"
    md = "\n".join(render_crisis_table(t))
    assert "## Crisis Windows" in md and "shown on the final run only" in md


def test_sixty_forty_is_daily_rebalanced():
    idx = pd.bdate_range("2020-01-01", periods=3)
    spy = pd.Series([100, 110, 99], index=idx, dtype=float)
    ief = pd.Series([100, 100, 105], index=idx, dtype=float)
    r = sixty_forty(spy, ief)
    assert r.iloc[0] == pytest.approx(0.06) and r.iloc[1] == pytest.approx(
        0.6 * -0.1 + 0.4 * 0.05
    )

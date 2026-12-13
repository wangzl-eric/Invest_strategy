# 2026-12-13: created by researcher base-book-components (lead goal G120).
"""Known answers for the G120 component study (knowledge/studies/2026-12-12_base_book_components)."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

STUDY = (
    Path(__file__).resolve().parents[2]
    / "knowledge/studies/2026-12-12_base_book_components"
)


def load(name):
    spec = importlib.util.spec_from_file_location(f"g120_{name}", STUDY / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def variants():
    return load("variants")


@pytest.fixture(scope="module")
def analyze():
    return load("analyze")


def state(variants, spread):
    """Stress state for a path of VIX minus VIX3M (NaN = one index missing)."""
    idx = pd.bdate_range("2020-01-01", periods=len(spread))
    vix3m = pd.Series(20.0, index=idx)
    return variants.stress_state(vix3m + pd.Series(spread, index=idx), vix3m).tolist()


def test_gate_needs_two_inverted_closes_and_five_normal_ones(variants):
    assert state(variants, [1, -1, 1, 1, -1, -1, -1, -1, -1]) == [
        0, 0, 0, 1, 1, 1, 1, 1, 0,
    ]  # fmt: skip


def test_tie_breaks_both_streaks_and_missing_days_are_skipped(variants):
    assert state(variants, [1, 0, 1]) == [0, 0, 0]
    assert state(variants, [1, 1, -1, -1, -1, -1, 0, -1]) == [0] + [1] * 7
    assert state(variants, [1, np.nan, 1]) == [0, 1]


def test_sixteen_variants_and_eight_pairs_per_switch(variants, analyze):
    codes = variants.codes()
    assert len(codes) == len(set(codes)) == 16
    for s in "TVDS":
        pairs = analyze.pairs(s, codes)
        assert len(pairs) == 8 and all(b in codes for _, b in pairs)


def test_stress_gate_sends_credit_and_tips_to_cash_and_back(variants):
    idx = pd.bdate_range("2020-01-01", periods=12)
    prices = pd.DataFrame(100.0, index=idx, columns=["LQD", "SPY", "TIP", "BIL"])
    base = pd.DataFrame({"LQD": 0.3, "SPY": 0.4, "TIP": 0.2}, index=[idx[0]])
    stress = pd.Series([0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0], index=idx)
    w, events, switches = variants.daily_pass(
        base, prices, ["BIL"], (), variants.DrawdownRules(), stress
    )
    assert switches == [idx[2], idx[5]] and events == []
    assert w.loc[idx[2]].to_dict() == pytest.approx(
        {"LQD": 0.0, "SPY": 0.4, "TIP": 0.0, "BIL": 0.6}
    )
    assert w.loc[idx[5]].to_dict() == pytest.approx(
        {"LQD": 0.3, "SPY": 0.4, "TIP": 0.2, "BIL": 0.1}
    )


def test_scale_to_ten_percent_drawdown(analyze):
    r = pd.Series(
        [0.0, -0.02, 0.01, 0.03], index=pd.bdate_range("2020-01-01", periods=4)
    )
    rf = r * 0.0
    k = analyze.k_for_drawdown(r, rf)
    assert k == pytest.approx(5.0, abs=1e-6)
    assert analyze.worst_dd(r)[0] == pytest.approx(-0.02)


def test_pass_probability_matches_the_repo_gates_on_one_path(analyze):
    from alpha_research.backtests.stats.minimum_backtest import minimum_backtest_length
    from alpha_research.backtests.stats.sharpe_tests import (
        deflated_sharpe_ratio,
        probabilistic_sharpe_ratio,
    )

    rng = np.random.default_rng(0)
    x = rng.standard_t(5, 3000) * 0.003
    idx = np.arange(3000)[None, :].repeat(16, axis=0)
    m = analyze.path_moments(x, idx)
    for sharpe in (0.2, 0.9, 1.2, 1.6):
        path = x - x.mean() + sharpe * x.std(ddof=1) / np.sqrt(252)
        expected = (
            probabilistic_sharpe_ratio(path) >= 0.90
            and deflated_sharpe_ratio(path, 29) >= 0.95
            and minimum_backtest_length(sharpe, 29) <= len(path)
        )
        assert analyze.pass_probability(m, sharpe, 29) == float(expected)


def test_friday_close_is_known_on_monday(variants):
    """A Friday close is usable from Saturday, which is not a session: Monday must show it."""
    sessions = pd.bdate_range("2020-02-20", "2020-02-27")
    state = pd.Series([0, 1], index=pd.to_datetime(["2020-02-21", "2020-02-22"]))
    out = variants.on_calendar(state, sessions)
    assert out["2020-02-21"] == 0
    assert out["2020-02-24"] == 1
    assert out["2020-02-20"] == 0 and len(out) == len(sessions)

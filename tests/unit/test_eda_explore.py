"""Unit tests for knowledge.shared.eda.explore (G245, 2026-12-22). Synthetic inputs check the code only."""

import numpy as np
import pandas as pd
import pytest

from knowledge.shared.eda import explore as ex


def _rng():
    return np.random.default_rng(7)


def test_distribution_summary_normal_and_fat():
    r = _rng()
    df = pd.DataFrame(
        {"n": r.normal(0, 0.01, 20000), "t": r.standard_t(3, 20000) * 0.01}
    )
    s = ex.distribution_summary(df)
    assert abs(s.loc["n", "excess_kurtosis"]) < 0.2
    assert s.loc["t", "excess_kurtosis"] > 2
    assert s.loc["t", "jarque_bera"] > s.loc["n", "jarque_bera"]
    assert s.loc["n", "n"] == 20000


def test_scale_and_tail_table():
    r = _rng()
    df = pd.DataFrame({"a": r.normal(0, 0.02, 5000), "b": r.normal(0, 0.005, 5000)})
    sc = ex.scale_to_vol(df, 0.10, "D")
    assert np.allclose(sc.std() * np.sqrt(252), 0.10)
    t = ex.tail_table(df, freq="D")
    # same distribution shape at the same vol -> similar tails
    assert t.loc["a", "var_0.01"] == pytest.approx(t.loc["b", "var_0.01"], rel=0.15)
    assert (t["es_0.01"] >= t["var_0.01"]).all()


def test_worst_periods_sorted():
    s = pd.Series(
        [0.01, -0.05, 0.02, -0.01], index=pd.date_range("2020-01-01", periods=4)
    )
    w = ex.worst_periods(s, 2)
    assert list(w["return"]) == [-0.05, -0.01]


def test_acf_table_detects_ar1():
    r = _rng()
    e = r.normal(0, 1, 5000)
    x = np.zeros(5000)
    for i in range(1, 5000):
        x[i] = 0.5 * x[i - 1] + e[i]
    t = ex.acf_table(pd.DataFrame({"x": x, "e": e}), lags=(1, 2))
    assert t.loc["x", "lag1"] == pytest.approx(0.5, abs=0.05)
    assert abs(t.loc["e", "lag1"]) < t.loc["e", "band"] * 1.5


def test_drawdown_table_known_path():
    idx = pd.date_range("2020-01-01", periods=6)
    r = pd.Series([0.10, -0.20, 0.0, 0.25, -0.10, 0.0], index=idx)
    d = ex.drawdown_table(r, 5)
    assert d.loc[0, "depth"] == pytest.approx(-0.20)
    assert d.loc[0, "peak"] == idx[0]
    assert d.loc[0, "trough"] == idx[1]
    assert d.loc[0, "recovery"] == idx[3]
    assert pd.isna(d.loc[1, "recovery"])


def test_ols_nw_recovers_betas_and_shares_sum_to_r2():
    r = _rng()
    X = pd.DataFrame({"a": r.normal(0, 1, 2000), "b": r.normal(0, 1, 2000)})
    y = 0.5 * X["a"] - 0.2 * X["b"] + r.normal(0, 1, 2000)
    f = ex.ols_nw(y, X, lags=3)
    assert f["coef"]["a"] == pytest.approx(0.5, abs=0.06)
    assert f["coef"]["b"] == pytest.approx(-0.2, abs=0.06)
    assert sum(f["share"].values()) == pytest.approx(f["r2"], abs=1e-9)
    m = ex.ols_nw(y, X, lags=3, mask=pd.Series(X.index < 1000, index=X.index))
    assert m["n"] == 1000


def test_rolling_betas_constant_relation():
    x = pd.DataFrame({"a": np.arange(100.0) % 7})
    y = 2 * x["a"] + 1
    b = ex.rolling_betas(y, x, 20)
    assert len(b) == 81
    assert np.allclose(b["a"], 2)


def test_lead_lag_corr_sign_convention():
    r = _rng()
    x = pd.Series(r.normal(0, 1, 500))
    y = x.shift(3)  # y_t = x_{t-3}: x leads y by 3
    ll = ex.lead_lag_corr(x, y, lags=range(-5, 6)).set_index("lag")
    assert ll["corr"].idxmax() == 3
    assert ll.loc[3, "corr"] == pytest.approx(1.0)


def test_nber_cycles_file_and_recession_months():
    c = ex.nber_cycles()
    assert (
        str(c.iloc[-1]["peak"]) == "2020-02" and str(c.iloc[-1]["trough"]) == "2020-04"
    )
    assert c.loc[c["peak"] == pd.Period("2007-12", "M"), "peak_announced"].iloc[
        0
    ] == pd.Timestamp("2008-12-01")
    idx = pd.period_range("2019-12", "2020-06", freq="M")
    f = ex.recession_months(c, idx)
    assert list(f) == [0, 0, 0, 1, 1, 0, 0]


def test_align_and_recession_table():
    idx = pd.period_range("2005-01", "2011-12", freq="M")
    s = pd.Series(np.arange(len(idx), dtype=float), index=idx)
    s[pd.Period("2006-06", "M")] = -5.0
    s[pd.Period("2008-11", "M")] = 999.0
    a = ex.align_on_events(s, [pd.Period("2007-12", "M")], 2, 2)
    assert list(a.index) == [-2, -1, 0, 1, 2]
    assert a.iloc[2, 0] == s[pd.Period("2007-12", "M")]
    cyc = pd.DataFrame(
        {
            "peak": [pd.Period("2007-12", "M")],
            "trough": [pd.Period("2009-06", "M")],
            "peak_announced": [pd.Timestamp("2008-12-01")],
            "trough_announced": [pd.Timestamp("2010-09-20")],
        }
    )
    t = ex.recession_table(s, cyc)
    assert (
        t.loc[0, "low_month"] == "2006-06" and t.loc[0, "low_months_before_peak"] == 18
    )
    assert t.loc[0, "widest_month"] == "2008-11" and t.loc[0, "widest_vs_trough"] == -7


def test_widening_episodes_groups_and_flags():
    idx = pd.period_range("2000-01", "2004-12", freq="M")
    s = pd.Series(1.0, index=idx)
    s[pd.Period("2001-06", "M") : pd.Period("2001-09", "M")] = 3.0
    s[pd.Period("2003-06", "M")] = 2.5
    rec = pd.Series(0, index=idx)
    rec[pd.Period("2001-07", "M")] = 1
    w = ex.widening_episodes(s, rise=1.0, window=12, exclude=rec)
    assert len(w) == 2
    assert bool(w.loc[0, "recession"]) and not bool(w.loc[1, "recession"])
    assert w.loc[0, "rise"] == pytest.approx(2.0)


def _toy_cycles():
    return pd.DataFrame(
        {
            "peak": pd.PeriodIndex(["2001-01", "2005-01"], freq="M"),
            "trough": pd.PeriodIndex(["2001-06", "2005-04"], freq="M"),
            "peak_announced": pd.to_datetime(["2001-05-15", "2005-02-10"]),
            "trough_announced": pd.to_datetime(["2002-06-01", "2006-01-01"]),
        }
    )


def test_recession_lead_table_low_since_previous_trough_and_final_widening():
    idx = pd.period_range("1999-01", "2006-12", freq="M")
    s = pd.Series(2.0, index=idx)
    s["2000-02"] = 1.0  # low before the first peak: 11 months before 2001-01
    s["2002-01":"2004-12"] = 1.5
    s["2003-05"] = 0.9  # low since the 2001-06 trough: 20 months before 2005-01
    s["2004-07":"2005-01"] = [
        1.6,
        1.7,
        1.8,
        1.9,
        2.0,
        2.1,
        2.2,
    ]  # above its level 12 months earlier from 2004-07
    t = ex.recession_lead_table(s, _toy_cycles())
    assert (
        t.loc[0, "low_month"] == "2000-02" and t.loc[0, "low_months_before_peak"] == 11
    )
    assert (
        t.loc[1, "low_month"] == "2003-05" and t.loc[1, "low_months_before_peak"] == 20
    )
    assert t.loc[1, "final_widening_start"] == "2004-07"
    assert t.loc[1, "final_widening_months_before_peak"] == 6


def test_nber_timing_table_sign_and_later_higher_peak():
    idx = pd.period_range("2000-01", "2006-12", freq="M")
    s = pd.Series(1.0, index=idx)
    s["2001-03"] = 3.0  # widest inside 2001-01..2001-06; announced 2001-05: +2
    s["2001-12"] = 3.5  # higher after the trough
    s["2005-03"] = 2.0  # widest inside 2005-01..2005-04; announced 2005-02: -1
    t = ex.nber_timing_table(s, _toy_cycles())
    assert (
        t.loc[0, "widest_month"] == "2001-03"
        and t.loc[0, "announced_minus_widest"] == 2
    )
    assert (
        t.loc[0, "later_higher"] == "2001-12"
        and t.loc[0, "later_high_month"] == "2001-12"
    )
    assert t.loc[1, "announced_minus_widest"] == -1 and pd.isna(
        t.loc[1, "later_higher"]
    )


def test_widening_by_quantile_classes_episodes():
    idx = pd.period_range("2000-01", "2006-12", freq="M")
    s = pd.Series(1.0, index=idx)
    s["2000-10":"2001-03"] = [
        1.2,
        1.5,
        1.8,
        2.0,
        2.2,
        2.4,
    ]  # runs into the 2001-01 peak: in recession
    s["2001-04":"2006-12"] = 1.0
    s["2003-03":"2003-06"] = [1.5, 2.0, 2.4, 2.4]  # no recession within 12 months
    s["2005-08":"2005-11"] = [
        1.5,
        2.0,
        2.4,
        2.4,
    ]  # starts 4 months after the 2005-04 trough
    thr, ep = ex.widening_by_quantile(s, _toy_cycles(), q=0.95)
    assert thr > 0
    kinds = dict(zip(ep["first"].str[:4], ep["kind"]))
    assert kinds["2001"] == "in recession"
    assert kinds["2003"] == "none"
    assert kinds["2005"] == "after recession"


def test_page_head_has_the_viewport_line_and_phone_rules():
    h = ex.page_head("标题", "<script></script>")
    assert h.startswith("<!DOCTYPE html>") and h.endswith("<body>")
    assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in h
    assert "<title>标题</title>" in h and "<script></script></head>" in h
    assert (
        "@media (max-width:760px)" in ex.PAGE_CSS and "overflow-x:auto" in ex.PAGE_CSS
    )
    assert ex.PLOTLY_CONFIG["responsive"] is True

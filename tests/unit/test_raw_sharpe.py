"""Raw Sharpe against cash, the DX93 first lines (alpha_research.backtests.reporting.raw_sharpe)."""

import math

import numpy as np
import pandas as pd
import pytest

from alpha_research.backtests.reporting import raw_sharpe as rs

IDX = pd.bdate_range("2020-01-01", periods=300)


def _same_stats(a, b):
    """Equal stats up to float rounding: β is estimated, so the hold can differ from the
    book in the last bits (CI's x86 numpy rounds differently from a local arm64 build).
    """
    assert a.keys() == b.keys()
    for k, v in a.items():
        if isinstance(v, float):
            assert v == pytest.approx(b[k], rel=1e-9, abs=1e-12), k
        else:
            assert v == b[k], k


def test_cash_per_session_is_dtb3_over_252_carried_forward():
    dtb3 = pd.Series([5.04, 2.52], index=[IDX[10], IDX[100]])
    cash = rs.cash_per_session(dtb3, IDX)
    assert cash.iloc[:10].eq(0.0).all()  # nothing published yet
    assert cash.iloc[10] == pytest.approx(0.0504 / 252)  # 0.02% a session
    assert cash.iloc[99] == pytest.approx(0.0504 / 252)  # carried forward
    assert cash.iloc[100] == pytest.approx(0.0252 / 252)


def test_cash_per_session_reads_a_value_published_between_sessions():
    sat = pd.Timestamp("2020-01-04")  # a Saturday: not in IDX
    cash = rs.cash_per_session(pd.Series([2.52], index=[sat]), IDX)
    assert cash.loc["2020-01-03"] == 0.0
    assert cash.loc["2020-01-06"] == pytest.approx(0.0252 / 252)


def test_sharpe_is_mean_over_std_of_excess_times_root_252():
    cash = pd.Series(0.0001, index=IDX)
    ex = pd.Series(np.where(np.arange(len(IDX)) % 2 == 0, 0.011, -0.009), index=IDX)
    st = rs.raw_stats(ex + cash, cash)
    want = ex.mean() / ex.std() * math.sqrt(252)
    assert st["sharpe"] == pytest.approx(want)
    assert st["n_sessions"] == len(IDX)
    assert st["start"] == "2020-01-01" and st["end"] == IDX[-1].date().isoformat()


def test_return_per_year_compounds_and_drawdown_is_peak_to_trough():
    r = pd.Series(0.0, index=IDX)
    r.iloc[[0, 1, 2]] = [0.10, -0.50, 0.20]  # equity 1.10, 0.55, 0.66
    st = rs.raw_stats(r, pd.Series(0.0, index=IDX))
    assert st["max_drawdown"] == pytest.approx(0.55 / 1.10 - 1.0)  # -50%
    assert st["ann_return"] == pytest.approx(0.66 ** (252 / len(IDX)) - 1.0)


def test_cash_only_book_has_no_sharpe_and_earns_cash():
    cash = pd.Series(0.0002, index=IDX)
    st = rs.raw_stats(cash.copy(), cash)
    assert st["sharpe"] is None  # zero excess, zero dispersion
    assert st["ann_return"] == pytest.approx(1.0002**252 - 1.0)
    assert st["max_drawdown"] == pytest.approx(0.0)


def test_short_samples_and_total_losses_do_not_produce_numbers_or_complex_values():
    short = rs.raw_stats(pd.Series(0.01, index=IDX[:62]), pd.Series(0.0, index=IDX))
    assert short["n_sessions"] == 62 and short["sharpe"] is None
    assert short["ann_return"] is None and short["max_drawdown"] is None
    r = pd.Series(0.001, index=IDX)
    r.iloc[50] = -1.2  # more than the whole book lost (G8's path)
    st = rs.raw_stats(r, pd.Series(0.0, index=IDX))
    assert st["ann_return"] == -1.0 and st["max_drawdown"] == -1.0
    assert isinstance(st["sharpe"], float)


def test_same_beta_hold_recovers_beta_and_matches_a_pure_beta_book():
    rng = np.random.default_rng(7)
    cash = pd.Series(0.0001, index=IDX)
    spy = pd.Series(rng.normal(0.0004, 0.012, len(IDX)), index=IDX)
    book = cash + 0.5 * (spy - cash)
    beta, hold = rs.same_beta_hold(book, spy, cash)
    assert beta == pytest.approx(0.5)
    pd.testing.assert_series_equal(hold, book, check_names=False)
    line = rs.raw_sharpe_line(book, cash, spy, book="pure beta")
    _same_stats(line["strategy"], line["hold"])  # nothing beyond the beta


def test_both_rows_use_the_sessions_they_share():
    rng = np.random.default_rng(1)
    cash = pd.Series(0.0, index=IDX)
    book = pd.Series(rng.normal(0.0005, 0.01, len(IDX)), index=IDX)
    spy = pd.Series(rng.normal(0.0003, 0.012, 200), index=IDX[100:])
    line = rs.raw_sharpe_line(book, cash, spy, book="b")
    assert line["strategy"]["n_sessions"] == line["hold"]["n_sessions"] == 200
    assert line["strategy"]["start"] == IDX[100].date().isoformat()
    alone = rs.raw_sharpe_line(book, cash, None, book="b")
    assert alone["hold"] is None and alone["strategy"]["n_sessions"] == len(IDX)


def test_markdown_opens_with_a_two_row_table_and_a_note():
    cash = pd.Series(0.0001, index=IDX)
    spy = pd.Series(np.random.default_rng(3).normal(0.0004, 0.012, len(IDX)), index=IDX)
    book = cash + 0.8 * (spy - cash) + 0.0002
    md = rs.render_markdown(rs.raw_sharpe_line(book, cash, spy, book="long-only book"))
    assert md[0].startswith(
        "| Raw, against cash (DX93) | Sharpe | Return / yr | Max drawdown |"
    )
    assert md[2].startswith("| Strategy: long-only book |")
    assert md[3].startswith("| Same-beta hold: 0.80 × SPY + 0.20 × cash |")
    assert "(/252)" in md[5] and "no gate reads these numbers" in md[5]
    gone = rs.render_markdown(rs.unavailable("long-only book", "SPY missing"))
    assert gone == ["_Raw Sharpe against cash (DX93): SPY missing._", ""]
    assert rs.render_markdown(None) == []


def test_chinese_rows_for_the_ml_pages():
    cash = pd.Series(0.0, index=IDX)
    spy = pd.Series(np.random.default_rng(4).normal(0.0, 0.01, len(IDX)), index=IDX)
    line = rs.raw_sharpe_line(spy * 0.3, cash, spy, book="ML 组合")
    r = rs.rows(line, lang="zh")
    assert r[0][0] == "策略：ML 组合" and r[1][0] == "同贝塔持有：0.30 × SPY + 0.70 × 现金"
    assert rs.note(line, lang="zh").endswith("只做展示，任何门槛都不读这些数（DX93）。")
    assert rs.WORDS["zh"]["head"][0] == "对现金的原始夏普（DX93）"


def test_a_first_day_loss_counts_from_the_starting_capital():
    r = pd.Series(0.0, index=IDX)
    r.iloc[0] = -0.10
    st = rs.raw_stats(r, pd.Series(0.0, index=IDX))
    assert st["max_drawdown"] == pytest.approx(-0.10)


# --- the quick screen's line (signals.paper_table.screen_raw_sharpe) -------------------


def _ext_bundle(idx, spy_open, spy_close, dtb3=5.04):
    from alpha_research.signals.bundle import SignalBundle

    one = lambda x: pd.DataFrame({"SPY": x}, index=idx)  # noqa: E731
    return SignalBundle(
        research_clock=idx[-1],
        data={
            "etf_bars": {
                "open": one(spy_open),
                "close": one(spy_close),
                "tr_index": one(spy_close),
            },
            "fred": {"value": pd.DataFrame({"DTB3": dtb3}, index=idx)},
        },
    )


class _Spec:
    scope, rebalance_days, asset_class = "time_series", 1, "etf"


def test_screen_line_uses_cash_over_252_not_the_screens_360():
    from alpha_research.signals.paper_table import screen_raw_sharpe

    rng = np.random.default_rng(11)
    spy_close = pd.Series(
        100 * np.cumprod(1 + rng.normal(0.0004, 0.01, len(IDX))), index=IDX
    )
    ext = _ext_bundle(IDX, spy_close.shift(1).bfill(), spy_close)
    r_oo = pd.DataFrame({"A": rng.normal(0.0003, 0.01, len(IDX))}, index=IDX)
    flat = pd.DataFrame({"A": -1.0}, index=IDX)  # never long: the book sits in cash
    line = screen_raw_sharpe(
        _Spec(),
        flat,
        {"open_to_open": r_oo},
        research_clock=IDX[-1],
        cost_bps=5.0,
        ext=ext,
    )
    assert line["book"] == "long-only book `long_flat`, net of 5 bps"
    days = line["strategy"]["n_sessions"]
    assert line["strategy"]["ann_return"] == pytest.approx(
        (1 + 0.0504 / 252) ** 252 - 1, rel=1e-9
    )
    assert days >= len(IDX) - 2  # the battery's two-session fill lag
    assert line["strategy"]["sharpe"] is None  # all cash: no excess at all


def test_screen_line_rebuilds_the_battery_book_and_matches_spy_beta():
    from alpha_research.signals.paper_table import screen_raw_sharpe
    from alpha_research.signals.report import (  # noqa: F401  (import check)
        render_verdict,
    )

    rng = np.random.default_rng(12)
    spy_close = pd.Series(
        100 * np.cumprod(1 + rng.normal(0.0004, 0.01, len(IDX))), index=IDX
    )
    spy_open = spy_close.shift(1).bfill()
    ext = _ext_bundle(IDX, spy_open, spy_close, dtb3=0.0)
    spy_oo = spy_open / spy_open.shift(1) - 1.0
    r_oo = pd.DataFrame({"A": spy_oo.to_numpy()}, index=IDX)  # A is SPY, open to open
    always = pd.DataFrame({"A": 1.0}, index=IDX)
    line = screen_raw_sharpe(
        _Spec(),
        always,
        {"open_to_open": r_oo},
        research_clock=IDX[-1],
        cost_bps=0.0,
        ext=ext,
    )
    assert line["beta"] == pytest.approx(
        1.0, abs=1e-9
    )  # holding SPY is a beta-one hold
    assert line["strategy"]["sharpe"] == pytest.approx(line["hold"]["sharpe"], abs=1e-9)
    assert line["strategy"]["max_drawdown"] == pytest.approx(
        line["hold"]["max_drawdown"], abs=1e-9
    )


def test_condition_line_prices_the_gated_book_against_spy():
    from alpha_research.signals.condition import condition_raw_sharpe

    rng = np.random.default_rng(21)
    cash = pd.Series(0.0001, index=IDX)
    spy_tr = pd.Series(
        100 * np.cumprod(1 + rng.normal(0.0004, 0.01, len(IDX))), index=IDX
    )
    spy_r = spy_tr.pct_change()
    gated = (cash + 0.6 * (spy_r - cash)).dropna()
    line = condition_raw_sharpe(gated, cash, pd.DataFrame({"SPY": spy_tr, "IEF": 1.0}))
    assert line["book"] == "gated book, next-open fills, net of costs"
    assert line["beta"] == pytest.approx(0.6)
    _same_stats(line["strategy"], line["hold"])
    none = condition_raw_sharpe(None, None, None)
    assert "reads IC, not a book" in none["unavailable"]
    no_spy = condition_raw_sharpe(gated, cash, pd.DataFrame({"IEF": 1.0}, index=IDX))
    assert no_spy["hold"] is None and no_spy["strategy"]["sharpe"] is not None

"""Minimum hold for ETFs off the exempt list (DX38, UP-5): per lot, FIFO, calendar days."""

import numpy as np
import pandas as pd
import pytest

from alpha_research.backtests.equivalence import compare_engines, reference_returns
from alpha_research.backtests.hold import LotBook, apply_min_hold
from alpha_research.backtests.native.api import backtest_weights
from alpha_research.review.engine import run_weights_backtest

pytestmark = pytest.mark.unit

HOLD = {"A": 30}


def _prices(n=120, cols=("A", "B", "C"), seed=0):
    idx = pd.bdate_range("2021-01-04", periods=n)
    rng = np.random.default_rng(seed)
    data = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, (n, len(cols))), axis=0))
    return pd.DataFrame(data, index=idx, columns=list(cols))


def _monthly_switch(px, a=0.5, b=0.0, c=0.5, days=21):
    """Hold A for ``days`` sessions, then switch it to B."""
    w = pd.DataFrame(0.0, index=px.index, columns=px.columns)
    w.iloc[:days] = [a, b, c]
    w.iloc[days:] = [0.0, a, c]
    return w


# --- LotBook -----------------------------------------------------------------


def test_lotbook_blocks_young_sale_and_releases_on_day_30():
    book = LotBook(HOLD)
    t0 = pd.Timestamp("2021-01-04")
    book.book("A", 0.0, 100.0, t0)
    assert book.allowed("A", 100.0, -100.0, t0 + pd.Timedelta(days=29)) == 0.0
    assert "A" in book.deferred
    assert book.allowed("A", 100.0, -100.0, t0 + pd.Timedelta(days=30)) == -100.0
    assert "A" not in book.deferred


def test_lotbook_partial_sale_two_lots_fifo():
    book = LotBook(HOLD)
    t0 = pd.Timestamp("2021-01-04")
    book.book("A", 0.0, 60.0, t0)
    book.book("A", 60.0, 40.0, t0 + pd.Timedelta(days=10))
    # day 35: the first lot (60) is old enough, the second (40) is not
    now = t0 + pd.Timedelta(days=35)
    assert book.allowed("A", 100.0, -100.0, now) == -60.0
    book.book("A", 100.0, -60.0, now)
    assert [q for _, q in book.lots["A"]] == [40.0]
    # the second lot ages at day 40
    assert book.allowed("A", 40.0, -40.0, t0 + pd.Timedelta(days=39)) == 0.0
    assert book.allowed("A", 40.0, -40.0, t0 + pd.Timedelta(days=40)) == -40.0


def test_lotbook_fifo_consumes_oldest_first():
    book = LotBook(HOLD)
    t0 = pd.Timestamp("2021-01-04")
    book.book("A", 0.0, 60.0, t0)
    book.book("A", 60.0, 40.0, t0 + pd.Timedelta(days=10))
    book.book("A", 100.0, -30.0, t0 + pd.Timedelta(days=31))
    assert [(d, q) for d, q in book.lots["A"]] == [
        (t0, 30.0),
        (t0 + pd.Timedelta(days=10), 40.0),
    ]


def test_lotbook_adding_is_never_blocked_and_unheld_symbol_is_free():
    book = LotBook(HOLD)
    t0 = pd.Timestamp("2021-01-04")
    book.book("A", 0.0, 10.0, t0)
    assert book.allowed("A", 10.0, 5.0, t0 + pd.Timedelta(days=1)) == 5.0
    assert book.allowed("B", 10.0, -10.0, t0) == -10.0  # no hold on B


def test_lotbook_flip_waits_for_whole_position():
    book = LotBook(HOLD)
    t0 = pd.Timestamp("2021-01-04")
    book.book("A", 0.0, 10.0, t0)
    # long 10 -> short 5 on day 5: nothing is old enough, no flip
    assert book.allowed("A", 10.0, -15.0, t0 + pd.Timedelta(days=5)) == 0.0
    # day 30: the whole long may close, so the flip goes through
    now = t0 + pd.Timedelta(days=30)
    assert book.allowed("A", 10.0, -15.0, now) == -15.0
    book.book("A", 10.0, -15.0, now)
    assert [(d, q) for d, q in book.lots["A"]] == [(now, -5.0)]
    # the short is a new lot: covering it waits 30 days too
    assert book.allowed("A", -5.0, 5.0, now + pd.Timedelta(days=29)) == 0.0
    assert book.allowed("A", -5.0, 5.0, now + pd.Timedelta(days=30)) == 5.0


# --- apply_min_hold and the vectorized engine --------------------------------


def test_apply_min_hold_defers_sale_to_day_30():
    idx = pd.bdate_range("2021-01-04", periods=40)
    w = pd.DataFrame({"A": [0.5] * 21 + [0.0] * 19, "B": [0.0] * 21 + [0.5] * 19})
    w.index = idx
    out = apply_min_hold(w, HOLD, idx)
    first_free = idx[idx >= idx[0] + pd.Timedelta(days=30)][0]
    assert (out.loc[out.index < first_free, "A"] == 0.5).all()
    assert (out.loc[out.index >= first_free, "A"] == 0.0).all()
    pd.testing.assert_series_equal(out["B"], w["B"])  # B has no hold


def test_apply_min_hold_without_map_is_identity():
    idx = pd.bdate_range("2021-01-04", periods=5)
    w = pd.DataFrame({"A": [1.0, 0.0, 1.0, 0.0, 1.0]}, index=idx)
    assert apply_min_hold(w, None, idx) is w
    assert apply_min_hold(w, {"Z": 30}, idx) is w


def test_apply_min_hold_rejects_misaligned_dates():
    idx = pd.bdate_range("2021-01-04", periods=5)
    w = pd.DataFrame({"A": [1.0] * 5}, index=idx)
    with pytest.raises(ValueError):
        apply_min_hold(w, HOLD, idx[:4])


def test_vectorized_sale_after_21_sessions_waits_for_day_30():
    px = _prices()
    w = _monthly_switch(px)  # switch decided on row 21 (2021-02-02)
    res = run_weights_backtest(w, px, cost_bps=0.0, hold_days=HOLD)
    plain = run_weights_backtest(w, px, cost_bps=0.0)
    a, a0 = res.weights["A"], plain.weights["A"]
    # bought at the close of 2021-01-04 (first fill); without the hold it is
    # sold on the fill of 2021-02-02 (29 days), with it on 2021-02-03 (30 days)
    assert a0.loc["2021-02-03"] == 0.0
    assert a.loc["2021-02-03"] == pytest.approx(0.5)
    assert (a.loc["2021-02-04":] == 0.0).all()
    # B is bought on schedule; the book is briefly above its target gross
    pd.testing.assert_series_equal(res.weights["B"], plain.weights["B"])
    assert res.weights.sum(axis=1).max() == pytest.approx(1.5)
    assert res.hold_days == HOLD


def test_vectorized_sale_after_10_sessions_waits_until_day_30():
    px = _prices()
    w = _monthly_switch(px, days=10)
    a = run_weights_backtest(w, px, cost_bps=0.0, hold_days=HOLD).weights["A"]
    # bought on the 2021-01-04 fill: held through the 2021-02-02 fill (29 days),
    # sold on the 2021-02-03 fill (30 days), i.e. effective from 2021-02-04
    assert (a.loc[:"2021-02-03"] == 0.5).all()
    assert (a.loc["2021-02-04":] == 0.0).all()


def test_vectorized_exempt_ticker_unchanged():
    px = _prices()
    w = _monthly_switch(px)
    plain = run_weights_backtest(w, px, cost_bps=5.0)
    held = run_weights_backtest(w, px, cost_bps=5.0, hold_days={"Z": 30})
    pd.testing.assert_series_equal(plain.daily_returns, held.daily_returns)
    assert held.hold_days is None


def test_vectorized_open_fills_date_lots_on_the_fill_bar():
    px = _prices()
    w = _monthly_switch(px, days=10)
    a = run_weights_backtest(
        w, px, cost_bps=0.0, hold_days=HOLD, open_prices=px * 1.0
    ).weights["A"]
    # MOO fills: a row's trade happens at the open of that row's own date.
    # Bought at the 2021-01-05 open, sold at the first open >= 2021-02-04.
    assert (a.loc[:"2021-02-03"] == 0.5).all()
    assert (a.loc["2021-02-04":] == 0.0).all()


# --- native engine, replay and cross-engine agreement ------------------------


def test_native_traded_defers_the_sale():
    px = _prices()
    w = _monthly_switch(px)
    res = backtest_weights(w, px, cost_bps=0.0, hold_days=HOLD)
    trades = res.trades_frame
    a_sells = trades[(trades.symbol == "A") & (trades.quantity < 0)]
    a_buys = trades[(trades.symbol == "A") & (trades.quantity > 0)]
    first_buy = pd.Timestamp(a_buys.dt.min())
    assert not a_sells.empty
    assert (
        (pd.to_datetime(a_sells.dt) - first_buy).dt.days >= 30
    ).all()  # every A sale is at least 30 days after the purchase
    assert res.positions["A"].iloc[-1] == 0  # and it does get sold


def test_native_traded_retries_without_rebalance_every_bar():
    px = _prices()
    w = _monthly_switch(px)
    res = backtest_weights(
        w, px, cost_bps=0.0, hold_days=HOLD, rebalance_every_bar=False
    )
    assert res.positions["A"].iloc[-1] == 0  # the deferred sale is retried


def test_native_without_hold_sells_on_schedule():
    px = _prices()
    w = _monthly_switch(px)
    res = backtest_weights(w, px, cost_bps=0.0)
    trades = res.trades_frame
    a_sells = trades[(trades.symbol == "A") & (trades.quantity < 0)]
    first_buy = pd.Timestamp(trades[trades.symbol == "A"].dt.min())
    assert ((pd.to_datetime(a_sells.dt) - first_buy).dt.days < 30).any()


@pytest.mark.parametrize("cost_bps", [0.0, 5.0])
def test_engines_agree_with_the_hold(cost_bps):
    px = _prices(n=260)
    w = pd.DataFrame(0.0, index=px.index, columns=px.columns)
    for k, i in enumerate(range(0, len(px), 21)):
        w.iloc[i : i + 21] = [0.6, 0.0, 0.4] if k % 2 == 0 else [0.0, 0.6, 0.4]
    hold = {"A": 30, "B": 30}
    out = compare_engines(w, px, cost_bps=cost_bps, hold_days=hold)
    assert out["exact_match"], out["exact_divergences"]
    # and the hold really bites: returns differ from the run without it
    plain = reference_returns(w, px, cost_bps=cost_bps)
    held = reference_returns(w, px, cost_bps=cost_bps, hold_days=hold)
    assert not np.allclose(plain.to_numpy(), held.to_numpy())


def test_replay_inherits_the_hold_and_reports_a_count_only():
    import json

    from alpha_research.factory.config import load_factory_config
    from alpha_research.review.replay import run_replays

    px = _prices(n=260, cols=("QQQA", "QQQB", "QQQC"))
    w = pd.DataFrame(0.0, index=px.index, columns=px.columns)
    w.iloc[:10] = [0.5, 0.0, 0.5]
    w.iloc[10:] = [0.0, 0.5, 0.5]
    hold = {"QQQA": 30}
    vec = run_weights_backtest(w, px, cost_bps=5.0, hold_days=hold)
    _, native, payload = run_replays(
        w,
        px,
        vec,
        config=load_factory_config(),
        cost_id="ibkr_tiered",
        bps=5.0,
        shift_bars=1,
        sweep=True,
    )
    assert payload["min_hold"]["instruments"] == 1
    assert "QQQA" not in json.dumps(payload["min_hold"])
    trades = native.trades_frame
    sells = trades[(trades.symbol == "QQQA") & (trades.quantity < 0)]
    first_buy = pd.Timestamp(trades[trades.symbol == "QQQA"].dt.min())
    assert not sells.empty
    assert ((pd.to_datetime(sells.dt) - first_buy).dt.days >= 30).all()

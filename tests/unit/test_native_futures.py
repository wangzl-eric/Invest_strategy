"""Native engine futures economics (UP-6, F1–F3): variation margin, rolls, rf, sizing.

Every engine number is checked against an independent pandas ledger written here from
the contract terms alone (cash = fees + variation margin + interest), to the cent.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_research.backtests.native import BacktestEngine
from alpha_research.backtests.native.futures import (
    FuturesBook,
    FuturesTerms,
    RollEvent,
    margin_to_equity,
    roll_cost,
)
from alpha_research.backtests.native.strategy import Context, Strategy

pytestmark = pytest.mark.unit

ES = FuturesTerms("ES", multiplier=50.0, tick_size=0.25, fee_per_contract=2.25)
CL = FuturesTerms("CL", multiplier=1000.0, tick_size=0.01, fee_per_contract=2.25)


class Script(Strategy):
    """Send a fixed signed contract order on given decision dates."""

    def __init__(self, orders):
        self.orders = {pd.Timestamp(k): v for k, v in orders.items()}

    def on_bar(self, ctx: Context) -> None:
        for sym, q in self.orders.get(pd.Timestamp(ctx.now), {}).items():
            ctx.order_shares(sym, q)


def ledger(prices, terms, fills, rolls=None, cash0=1e6, rate=None):
    """Independent cash ledger. ``fills``: {date: {sym: q}} filled at that date's settle."""
    rolls = rolls or {}
    q = {s: 0.0 for s in prices.columns}
    mark = {s: np.nan for s in prices.columns}
    cash, out, live = cash0, {}, False
    for d, row in prices.iterrows():
        if rate is not None and live:
            cash += cash * rate.loc[d]
        for sym, ev in rolls.get(d, {}).items():
            if q[sym]:
                cash += q[sym] * terms[sym].multiplier * (ev.from_settle - mark[sym])
                cash -= roll_cost(terms[sym], q[sym])
                mark[sym] = ev.to_settle
        for sym, dq in fills.get(d, {}).items():
            t = terms[sym]
            p = t.fill_price(row[sym], dq)
            if q[sym]:
                cash += q[sym] * t.multiplier * (p - mark[sym])
            q[sym] += dq
            mark[sym] = p
            cash -= t.fee(dq)
            live = True
        for sym in prices.columns:
            s = row[sym]
            if q[sym] and s == s:
                cash += q[sym] * terms[sym].multiplier * (s - mark[sym])
                mark[sym] = s
        out[d] = cash
    return pd.Series(out)


def run(prices, terms, orders, rolls=None, **kw):
    book = FuturesBook(prices=prices, terms=terms, rolls=rolls or {})
    eng = BacktestEngine(
        initial_cash=1e6, allow_short=True, **{**book.engine_kwargs(), **kw}
    )
    eng.set_strategy(Script(orders))
    res = eng.run()
    return eng, res


def _es_path(n=12, seed=1):
    idx = pd.bdate_range("2020-03-02", periods=n)
    rng = np.random.default_rng(seed)
    px = 3000 + np.round(np.cumsum(rng.normal(0, 40, n)) / 0.25) * 0.25
    return pd.DataFrame({"ES": px}, idx)


class TestVariationMargin:
    def test_cash_to_the_cent(self):
        prices = _es_path()
        d = prices.index
        orders = {d[1]: {"ES": 3}, d[5]: {"ES": -1}, d[8]: {"ES": -5}}
        eng, _ = run(prices, {"ES": ES}, orders)
        fills = {d[2]: {"ES": 3}, d[6]: {"ES": -1}, d[9]: {"ES": -5}}  # settle t+1
        want = ledger(prices, {"ES": ES}, fills)
        eq = pd.Series(eng.equity_history)
        np.testing.assert_allclose(eq.reindex(want.index), want, atol=0.005)

    def test_no_notional_exchanged(self):
        prices = _es_path()
        d = prices.index
        eng, _ = run(prices, {"ES": ES}, {d[1]: {"ES": 2}})
        # the fill day moves cash only by fee + (settle - fill) x q x m
        acct = eng.broker.account
        assert acct.cash == pytest.approx(pd.Series(eng.equity_history).iloc[-1])
        assert acct.positions["ES"].quantity == 2

    def test_exposure_weight(self):
        prices = _es_path()
        d = prices.index
        eng, res = run(prices, {"ES": ES}, {d[1]: {"ES": 2}})
        last = prices["ES"].iloc[-1]
        eq = pd.Series(eng.equity_history).iloc[-1]
        assert res.weights["ES"].iloc[-1] == pytest.approx(2 * 50 * last / eq)


class TestNegativePriceAndGaps:
    def test_through_a_negative_settle(self):
        idx = pd.bdate_range("2020-04-14", periods=6)
        px = [20.11, 19.87, 18.27, 18.27, -37.63, 10.01]
        prices = pd.DataFrame({"CL": px}, idx)
        eng, _ = run(prices, {"CL": CL}, {idx[0]: {"CL": 1}})
        want = ledger(prices, {"CL": CL}, {idx[1]: {"CL": 1}})
        eq = pd.Series(eng.equity_history)
        np.testing.assert_allclose(eq.reindex(want.index), want, atol=0.005)
        # one long contract lost (-37.63 - 18.27) x 1000 on 2020-04-20
        day = pd.Timestamp("2020-04-20")
        assert eq[day] - eq[idx[3]] == pytest.approx((-37.63 - 18.27) * 1000)

    def test_target_weight_skips_a_non_positive_price(self):
        idx = pd.bdate_range("2020-04-14", periods=4)
        prices = pd.DataFrame({"CL": [20.0, -5.0, 10.0, 11.0]}, idx)

        class Tgt(Strategy):
            def on_bar(self, ctx):
                ctx.order_target_weights({"CL": 0.5})

        book = FuturesBook(prices=prices, terms={"CL": CL})
        eng = BacktestEngine(initial_cash=1e6, **book.engine_kwargs())
        eng.set_strategy(Tgt()).run()
        # no decision on the -5 settle (idx[1]), so nothing fills at idx[2]; the order
        # decided at idx[0] still fills at the next settle, negative or not
        assert sorted({pd.Timestamp(t.dt) for t in eng.broker.trades}) == [
            idx[1],
            idx[3],
        ]

    def test_missing_settle_catches_up(self):
        prices = _es_path()
        d = prices.index
        gap = prices.copy()
        gap.iloc[6, 0] = np.nan  # an expiry-day NaN settle (FUT-KI-3)
        eng, _ = run(gap, {"ES": ES}, {d[1]: {"ES": 1}})
        eq = pd.Series(eng.equity_history)
        full = ledger(prices, {"ES": ES}, {d[2]: {"ES": 1}})
        assert eq[d[7]] == pytest.approx(full[d[7]], abs=0.005)


class TestRolls:
    def test_roll_settles_old_and_marks_new(self):
        prices = _es_path()
        d = prices.index
        ev = RollEvent(
            date=d[5],
            from_contract="ESH0",
            to_contract="ESM0",
            from_settle=float(prices["ES"].iloc[5]) + 10.0,
            to_settle=float(prices["ES"].iloc[5]),
        )
        rolls = {"ES": {d[5]: ev}}
        eng, _ = run(prices, {"ES": ES}, {d[1]: {"ES": 2}}, rolls=rolls)
        want = ledger(prices, {"ES": ES}, {d[2]: {"ES": 2}}, rolls={d[5]: {"ES": ev}})
        eq = pd.Series(eng.equity_history)
        np.testing.assert_allclose(eq.reindex(want.index), want, atol=0.005)
        kinds = [t.kind for t in eng.broker.trades]
        assert kinds.count("roll") == 2
        assert roll_cost(ES, 2) == pytest.approx(2 * (2 * 2.25 + 2 * 12.5))

    def test_no_roll_without_a_position(self):
        prices = _es_path()
        d = prices.index
        ev = RollEvent(d[3], "ESH0", "ESM0", 3000.0, 2990.0)
        eng, _ = run(prices, {"ES": ES}, {d[6]: {"ES": 1}}, rolls={"ES": {d[3]: ev}})
        assert [t.kind for t in eng.broker.trades] == ["trade"]


class TestCashLegAndEquivalence:
    def test_rf_identity(self):
        """A book's return = sum(w x futures return) + rf, exactly (fractional, no costs)."""
        idx = pd.bdate_range("2015-01-02", periods=300)
        rng = np.random.default_rng(4)
        r = pd.DataFrame(rng.normal(0, 0.01, (300, 2)), idx, ["ES", "CL"])
        prices = 100 * (1 + r).cumprod()
        rate = pd.Series(0.02 / 252, idx)
        free = {
            k: FuturesTerms(
                k,
                multiplier=m,
                tick_size=0.01,
                fee_per_contract=0.0,
                slippage_ticks=0.0,
            )
            for k, m in (("ES", 50.0), ("CL", 1000.0))
        }
        w = {"ES": 0.6, "CL": -0.4}

        class Hold(Strategy):
            def on_bar(self, ctx):
                ctx.order_target_weights(w)

        book = FuturesBook(prices=prices, terms=free)
        kw = {**book.engine_kwargs(), "execution_delay": 0}
        eng = BacktestEngine(initial_cash=1e6, cash_rate=rate, **kw)
        res = eng.set_strategy(Hold()).run()
        ret = prices.pct_change()
        want = (ret["ES"] * 0.6 - ret["CL"] * 0.4) + rate
        got = res.daily_returns
        np.testing.assert_allclose(got, want.reindex(got.index), atol=1e-9)

    def test_margin_to_equity(self):
        prices = _es_path()
        pos = pd.DataFrame({"ES": 2.0}, prices.index)
        eq = pd.Series(1e6, prices.index)
        rep = margin_to_equity(pos, prices, eq, {"ES": ES})
        top = (2 * 50 * prices["ES"] * 0.10 / 1e6).max()
        assert rep["max"] == pytest.approx(top)


class TestBookAndSizing:
    def test_from_continuous(self):
        """Prices are the held contract's settle; the start row is not a roll."""
        from alpha_research.quant_data.futures.continuous import ContinuousSeries

        idx = pd.bdate_range("2020-03-16", periods=4)
        series = pd.DataFrame({"unadjusted": [2400.0, 2500.0, 2510.0, 2490.0]}, idx)
        rolls = pd.DataFrame(
            {
                "date": [idx[0], idx[2]],
                "from_contract": ["", "ESH0"],
                "to_contract": ["ESH0", "ESM0"],
                "from_settle": [np.nan, 2515.0],
                "to_settle": [2400.0, 2510.0],
                "reason": ["start", "oi_cross"],
            }
        )
        book = FuturesBook.from_continuous(
            {"ES": ContinuousSeries(root="ES", series=series, rolls=rolls)}, {"ES": ES}
        )
        pd.testing.assert_series_equal(
            book.prices["ES"], series["unadjusted"], check_names=False
        )
        assert book.rolls_on(idx[0]) == []
        [(sym, ev)] = book.rolls_on(idx[2])
        assert (sym, ev.from_settle, ev.to_settle) == ("ES", 2515.0, 2510.0)

    def test_micro_terms_priced_off_full_size(self):
        mes = FuturesTerms.from_spec("MES")
        assert (mes.multiplier, mes.fee_per_contract, mes.priced_as) == (
            5.0,
            0.62,
            "ES",
        )
        assert FuturesTerms.from_spec("ES").priced_as is None

    def test_integer_contracts(self):
        """ShareSizer on the book's instrument master sizes whole contracts:
        trunc(w x nav / (S x m))."""
        from alpha_research.backtests.native.strategy import WeightsStrategy
        from alpha_research.portfolio.sizing import ShareSizer

        prices = _es_path(n=30)
        book = FuturesBook(prices=prices, terms={"ES": ES})
        w = pd.DataFrame({"ES": 0.5}, prices.index)
        sizer = ShareSizer(["ES"], master=book.instrument_master())
        eng = BacktestEngine(initial_cash=1e6, **book.engine_kwargs())
        res = eng.set_strategy(WeightsStrategy(w, sizer=sizer)).run()
        first = eng.broker.trades[0]
        want = np.trunc(0.5 * 1e6 / (prices["ES"].iloc[0] * 50))
        assert first.quantity == want and float(first.quantity).is_integer()
        assert all(float(t.quantity).is_integer() for t in eng.broker.trades)
        assert res.positions["ES"].abs().max() > 0


class TestEtfPathUnchanged:
    def test_no_futures_args_is_the_old_engine(self):
        idx = pd.bdate_range("2020-01-01", periods=60)
        rng = np.random.default_rng(2)
        px = pd.DataFrame(
            100 * np.exp(np.cumsum(rng.normal(0, 0.01, (60, 2)), axis=0)),
            idx,
            ["A", "B"],
        )

        class Hold(Strategy):
            def on_bar(self, ctx):
                ctx.order_target_weights({"A": 0.5, "B": 0.3})

        a = BacktestEngine(px, initial_cash=1e5).set_strategy(Hold()).run()
        b = (
            BacktestEngine(px, initial_cash=1e5, futures=None, rolls=None)
            .set_strategy(Hold())
            .run()
        )
        pd.testing.assert_series_equal(
            a.daily_returns, b.daily_returns, check_exact=True
        )


# ---------------------------------------------------------------------------
# F3: real CME settles (lake), against a ledger built contract by contract
# ---------------------------------------------------------------------------


def _lake(root, start, end):
    from alpha_research.quant_data.futures.continuous import (
        continuous,
        label_contracts,
        load_chain,
    )

    try:
        cs = continuous(root, start, end)
        raw, _ = load_chain(root, start, end)
    except Exception as exc:  # noqa: BLE001 — no lake on this machine
        pytest.skip(f"futures lake not available: {exc}")
    raw = label_contracts(raw.dropna(subset=["settle"]))  # ESH0 -> ESH2020
    panel = raw.groupby(["date", "contract"])["settle"].last().unstack()
    return cs, panel


def raw_ledger(cs, panel, terms, fills, cash0=1e6):
    """Cash from raw per-contract settles: each day's variation margin is priced off
    the held contract's own settle; a roll settles the old contract and re-marks the
    new one (two fills). Independent of the engine and of ``unadjusted``."""
    m = terms.multiplier
    held = cs.series["contract"]
    rolls = cs.rolls[cs.rolls["reason"] != "start"].set_index("date")
    q, mark, cash, out = 0.0, np.nan, cash0, {}
    for d in cs.series.index:
        c = held[d]
        if d in rolls.index and q:
            r = rolls.loc[d]
            cash += q * m * (panel.at[d, r.from_contract] - mark)
            cash -= roll_cost(terms, q)
            mark = panel.at[d, r.to_contract]
        if d in fills:
            dq = fills[d]
            p = terms.fill_price(panel.at[d, c], dq)
            if q:
                cash += q * m * (p - mark)
            q, mark = q + dq, p
            cash -= terms.fee(dq)
        s = panel.at[d, c] if c in panel.columns else np.nan
        if q and s == s:
            cash += q * m * (s - mark)
            mark = s
        out[d] = cash
    return pd.Series(out)


@pytest.mark.parametrize(
    "root,start,end,legs",
    [
        # long through the 2020-03 crash and the 2020-03-18 ESH0 -> ESM0 roll, then flipped
        ("ES", "2020-02-03", "2020-05-29", {5: 3, 40: -5, 80: 2}),
        # short through the CLK0 -> CLM0 roll, 2020-04-20 and the CLM0 -> CLN0 roll
        ("CL", "2020-03-02", "2020-06-05", {3: -4, 45: 6, 60: -2}),
    ],
)
def test_real_settles_to_the_cent(root, start, end, legs):
    terms = FuturesTerms.from_spec(root)
    cs, panel = _lake(root, start, end)
    book = FuturesBook.from_continuous({root: cs}, {root: terms})
    idx = book.prices.index
    orders = {idx[i]: {root: q} for i, q in legs.items()}
    fills = {idx[i + 1]: q for i, q in legs.items()}  # DX40: decide t, fill t+1
    eng = BacktestEngine(initial_cash=1e6, allow_short=True, **book.engine_kwargs())
    eng.set_strategy(Script(orders)).run()
    want = raw_ledger(cs, panel, terms, fills)
    got = pd.Series(eng.equity_history)
    np.testing.assert_allclose(got.reindex(want.index), want, atol=0.005)
    n_rolls = sum(1 for t in eng.broker.trades if t.kind == "roll")
    assert n_rolls >= 2 and n_rolls % 2 == 0
    if root == "CL":  # the held contract on the negative-settle day (OI roll on 04-14)
        day = pd.Timestamp("2020-04-20")
        assert cs.series.at[day, "contract"] == "CLM2020"
        assert panel.at[day, "CLK2020"] == pytest.approx(-37.63)

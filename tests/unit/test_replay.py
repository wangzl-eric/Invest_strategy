"""WP-3.2: native engine fixes and the executable replay (known answers)."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.backtests.costs.ibkr import ibkr_cost
from alpha_research.backtests.native import (
    BacktestEngine,
    WeightsStrategy,
    backtest_weights,
)
from alpha_research.factory.config import FactoryConfig, load_factory_config
from alpha_research.portfolio.sizing import ShareSizer
from alpha_research.review.engine import run_weights_backtest
from alpha_research.review.replay import (
    PROVISIONAL_BAND,
    replay_at,
    replay_band,
    run_replays,
)

pytestmark = pytest.mark.unit


def _single(closes, opens, target=1.0):
    idx = pd.bdate_range("2024-01-01", periods=len(closes))
    px = pd.DataFrame({"AAA": closes}, index=idx, dtype=float)
    op = pd.DataFrame({"AAA": opens}, index=idx, dtype=float)
    w = pd.DataFrame({"AAA": [target] + [np.nan] * (len(closes) - 1)}, index=idx)
    return w, px, op


def _panel(n=300, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2020-01-01", periods=n)
    syms = ["AAA", "BBB", "CCC"]
    closes = 100 * np.cumprod(1 + rng.normal(0.0004, 0.01, (n, 3)), axis=0)
    px = pd.DataFrame(closes, index=idx, columns=syms)
    op = px.shift(1).fillna(px) * (1 + rng.normal(0, 0.002, (n, 3)))
    w = pd.DataFrame(np.nan, index=idx, columns=syms)
    w.iloc[::21] = [0.4, 0.3, 0.2]
    return w, px, op


# ---------------------------------------------------------------------------
# Engine fixes
# ---------------------------------------------------------------------------


class TestDuplicateOrders:
    @pytest.mark.parametrize("delay", [1, 2, 3, 5])
    def test_constant_target_enters_once(self, delay):
        idx = pd.bdate_range("2024-01-01", periods=30)
        px = pd.DataFrame({"AAA": 100.0, "BBB": 50.0}, index=idx)
        w = pd.DataFrame({"AAA": [0.5], "BBB": [0.25]}, index=idx[:1]).reindex(idx)
        res = (
            BacktestEngine(px, execution_delay=delay)
            .set_strategy(WeightsStrategy(w))
            .run()
        )
        assert len(res.trades) == 2
        assert res.positions.iloc[-1].to_dict() == {"AAA": 500.0, "BBB": 500.0}

    def test_target_change_while_orders_in_flight(self):
        idx = pd.bdate_range("2024-01-01", periods=10)
        px = pd.DataFrame({"AAA": 100.0}, index=idx)
        w = pd.DataFrame({"AAA": [0.5, 0.2]}, index=idx[:2]).reindex(idx)
        res = (
            BacktestEngine(px, execution_delay=3).set_strategy(WeightsStrategy(w)).run()
        )
        assert [t.quantity for t in res.trades] == [500.0, -300.0]
        assert res.positions.iloc[-1]["AAA"] == 200.0


class TestTargetLookup:
    def test_matches_a_full_scan(self):
        idx = pd.bdate_range("2024-01-01", periods=60)
        w = pd.DataFrame(np.nan, index=idx, columns=["A", "B"])
        w.iloc[5] = [0.5, 0.5]
        w.iloc[20] = [0.7, np.nan]  # a NaN cell inside an issued row = no position
        w.iloc[40] = [0.1, 0.2]
        strat = WeightsStrategy(w)

        def scan(now):
            rows = w.loc[:now].dropna(how="all")
            if rows.empty:
                return None
            return {k: float(v) for k, v in rows.iloc[-1].items() if v == v}

        for d in idx:
            assert strat._target_as_of(d) == scan(d)
        # dates between bars resolve to the last issued row
        assert strat._target_as_of(pd.Timestamp("2024-01-13")) == {"A": 0.5, "B": 0.5}


class TestApiGuards:
    def test_exec_prices_need_shift_one(self):
        w, px, op = _single([100.0] * 25, [100.0] * 25)
        with pytest.raises(ValueError, match="shift_bars=1"):
            backtest_weights(w, px, exec_prices=op, shift_bars=2)

    def test_parity_mode_rejects_replay_arguments(self):
        w, px, op = _single([100.0] * 25, [100.0] * 25)
        with pytest.raises(ValueError, match="parity"):
            backtest_weights(w, px, cost_basis="target", cash_rate=px["AAA"] * 0)


# ---------------------------------------------------------------------------
# Replay mechanics
# ---------------------------------------------------------------------------


def _frictionless(w, px, op=None, capital=1_000.0, **kw):
    return backtest_weights(
        w,
        px,
        initial_cash=capital,
        cost_bps=0.0,
        sizer=ShareSizer(list(w.columns)),
        exec_prices=op,
        analyzers=[],
        **kw,
    )


class TestMOOFills:
    def test_decide_at_close_fill_at_next_open(self):
        # 10 shares from the 100 close, filled at the 110 open: cash -100,
        # equity 10 * 121 - 100 = 1110. 9.17 raw shares next day: within one lot.
        w, px, op = _single([100, 121, 121, 121, 121], [100, 110, 121, 121, 121])
        r = _frictionless(w, px, op)
        assert [(t.quantity, t.price) for t in r.trades] == [(10.0, 110.0)]
        assert r.trades[0].dt == px.index[1]
        assert r.daily_returns.tolist() == pytest.approx([0.11, 0.0, 0.0, 0.0])

    def test_first_fill_day_is_in_the_return_stream(self):
        w, px, op = _single([100, 100, 100, 100], [100, 100, 100, 100], target=0.5)
        fee = ibkr_cost("ibkr_tiered", 1_000.0)
        r = replay_at(
            w,
            px,
            1_000.0,
            cost_id="ibkr_tiered",
            bps=0.0,
            band=0.0,
            shift_bars=1,
            exec_prices=op,
        )
        assert r.daily_returns.index[0] == px.index[1]
        assert r.daily_returns.iloc[0] == pytest.approx(
            -fee.commission(5, 100.0) / 1_000
        )

    def test_slippage_on_the_fill_price(self):
        w, px, op = _single([100.0] * 4, [100.0] * 4, target=0.5)
        r = replay_at(
            w,
            px,
            1_000.0,
            cost_id="ibkr_tiered",
            bps=10.0,
            band=0.0,
            shift_bars=1,
            exec_prices=op,
        )
        assert r.trades[0].price == pytest.approx(100.1)

    def test_missing_open_retries_next_bar(self):
        w, px, op = _single(
            [100.0] * 5, [100.0, np.nan, 100.0, 100.0, 100.0], target=0.5
        )
        r = _frictionless(w, px, op)
        assert [t.dt for t in r.trades] == [px.index[2]]
        assert r.positions.iloc[-1]["AAA"] == 5.0


class TestCashLeg:
    def test_cash_earns_the_rate(self):
        w, px, op = _single([100.0] * 4, [100.0] * 4, target=0.5)
        rf = pd.Series(0.0001, index=px.index)
        r = _frictionless(w, px, op, cash_rate=rf)
        # filled on bar 1 with 500 cash; earns on bars 2 and 3
        assert r.metrics["total_interest"] == pytest.approx(
            500 * 0.0001 + 500.05 * 0.0001
        )
        assert r.daily_returns.iloc[1] == pytest.approx(0.05 / 1000)

    def test_margin_pays_rate_plus_spread(self):
        w, px, op = _single([100, 121, 121, 121], [100, 110, 121, 121])
        rf = pd.Series(0.0001, index=px.index)
        r = _frictionless(w, px, op, cash_rate=rf, financing_spread=0.0252)
        # cash -100 after the bar-1 fill; pays 0.0001 + 0.0252/252 = 0.0002 a day
        assert r.metrics["total_interest"] == pytest.approx(
            -100 * 0.0002 + (-100.02) * 0.0002
        )

    def test_no_interest_before_the_first_trade(self):
        w, px, op = _single([100.0] * 6, [100.0] * 6, target=0.5)
        w = w.shift(3)  # first target on bar 3
        rf = pd.Series(0.001, index=px.index)
        r = _frictionless(w, px, op, cash_rate=rf)
        assert r.trades[0].quantity == 5.0 and r.metrics["total_interest"] > 0
        assert r.metrics["total_interest"] < 1.0


class TestReplayAccounting:
    def test_integer_holdings_and_closure(self):
        w, px, op = _panel()
        rf = pd.Series(0.0001, index=px.index)
        r = replay_at(
            w,
            px,
            100_000.0,
            cost_id="ibkr_tiered",
            bps=5.0,
            band=0.01,
            shift_bars=1,
            exec_prices=op,
            cash_rate=rf,
            financing_spread=0.015,
        )
        assert all(float(t.quantity).is_integer() for t in r.trades)
        assert (r.positions == r.positions.round()).all().all()
        cash = (
            100_000.0
            - sum(t.quantity * t.price for t in r.trades)
            - sum(t.commission for t in r.trades)
            + r.metrics["total_interest"]
        )
        held = float((r.positions.iloc[-1] * px.iloc[-1]).sum())
        final = r.equity_curve["portfolio_value"].iloc[-1]
        assert final == pytest.approx(cash + held, rel=1e-9)

    def test_commissions_follow_the_schedule(self):
        w, px, op = _panel()
        fee = ibkr_cost("ibkr_tiered", 100_000.0)
        r = replay_at(
            w,
            px,
            100_000.0,
            cost_id="ibkr_tiered",
            bps=0.0,
            band=0.01,
            shift_bars=1,
            exec_prices=op,
        )
        for t in r.trades[:20]:
            assert t.commission == pytest.approx(fee.commission(t.quantity, t.price))
        assert r.metrics["total_commission"] == pytest.approx(
            sum(t.commission for t in r.trades)
        )

    def test_future_prices_cannot_change_past_returns(self):
        w, px, op = _panel()
        k = 150
        px2, op2 = px.copy(), op.copy()
        px2.iloc[k + 1 :] *= 1.7
        op2.iloc[k + 1 :] *= 0.6
        kw = dict(cost_id="ibkr_tiered", bps=5.0, band=0.01, shift_bars=1)
        a = replay_at(w, px, 100_000.0, exec_prices=op, **kw).daily_returns
        b = replay_at(w, px2, 100_000.0, exec_prices=op2, **kw).daily_returns
        pd.testing.assert_series_equal(a.iloc[: k - 1], b.iloc[: k - 1])
        assert not a.iloc[k:].equals(b.iloc[k:])

    def test_close_to_vectorized_when_frictionless_and_large(self):
        w, px, op = _panel()
        nat = replay_at(
            w, px, 1e9, cost_id="proportional", bps=0.0, band=0.0, shift_bars=1
        )
        vec = run_weights_backtest(w, px, cost_bps=0.0, shift_bars=1)
        joined = pd.concat(
            [nat.daily_returns.rename("n"), vec.daily_returns.rename("v")], axis=1
        ).dropna()
        assert (joined["n"] - joined["v"]).abs().max() < 1e-5

    def test_band_lowers_commission(self):
        w, px, op = _panel()
        kw = dict(cost_id="ibkr_tiered", bps=0.0, shift_bars=1, exec_prices=op)
        loose = replay_at(w, px, 25_000.0, band=0.05, **kw)
        tight = replay_at(w, px, 25_000.0, band=0.0, **kw)
        assert len(loose.trades) < len(tight.trades)
        assert loose.metrics["total_commission"] < tight.metrics["total_commission"]


# ---------------------------------------------------------------------------
# Review wiring
# ---------------------------------------------------------------------------


class TestBand:
    def test_provisional_when_unset(self):
        raw = dict(load_factory_config().raw)
        raw["execution"] = {
            k: v for k, v in raw["execution"].items() if k != "no_trade_band_weight"
        }
        assert replay_band(FactoryConfig(raw=raw)) == (
            PROVISIONAL_BAND,
            "provisional_default",
        )

    def test_owner_set_band(self):
        # 2026-11-06: owner set 1% in factory_config (DX12)
        assert replay_band(load_factory_config()) == (0.01, "factory_config")

    def test_factory_config_wins(self):
        raw = dict(load_factory_config().raw)
        raw["execution"] = {**raw["execution"], "no_trade_band_weight": 0.02}
        assert replay_band(FactoryConfig(raw=raw)) == (0.02, "factory_config")


class TestRunReplays:
    def test_payload_and_primary(self):
        w, px, op = _panel()
        cfg = load_factory_config()
        vec = run_weights_backtest(w, px, open_prices=op, shift_bars=1)
        primary, native, payload = run_replays(
            w,
            px,
            vec,
            config=cfg,
            cost_id="ibkr_tiered",
            bps=5.0,
            shift_bars=1,
            open_prices=op,
        )
        assert primary.metrics["n_days"] == len(primary.daily_returns)
        assert list(payload["capitals"]) == ["100000", "50000"]
        assert payload["fills"] == "next open (MOO)"
        row = payload["capitals"]["100000"]
        assert row["sharpe_ratio"] == primary.metrics["sharpe_ratio"]
        assert row["n_orders"] == len(native.trades)
        assert list(payload["granularity"]["levels"]) == ["25000", "50000", "100000"]
        assert payload["gap_vs_vectorized"]["n_days_compared"] > 250
        assert primary.weights is vec.weights
        json.dumps(payload)


class TestRunReviewUsesReplay:
    def test_primary_stream_is_the_replay(self, tmp_path, test_db):
        from alpha_research.pool.registry import PoolRegistry
        from alpha_research.review.pipeline import run_review
        from tests.unit.test_review_pipeline import (
            _macro_loader,
            _make_manifest,
            _price_loader_factory,
        )

        base = _price_loader_factory()

        def loader(tickers, start, end):
            px = base(tickers, start, end)
            px.attrs["open"] = px.shift(1).fillna(px) * 1.001
            return px

        res = run_review(
            _make_manifest(strategy_id="replay_primary"),
            output_dir=str(tmp_path),
            price_loader=loader,
            macro_loader=_macro_loader,
            pool=PoolRegistry(session=test_db),
            tearsheet=False,
        )
        run_dir = Path(res["artifacts"]["run_dir"])
        replay = json.loads((run_dir / "replay.json").read_text())
        design = replay["capitals"]["100000"]
        assert res["metrics"]["sharpe_ratio"] == pytest.approx(design["sharpe_ratio"])
        assert (
            res["metrics"]["vectorized_sharpe_ratio"]
            == replay["vectorized"]["sharpe_ratio"]
        )
        assert (
            res["metrics"]["sharpe_ratio"] != res["metrics"]["vectorized_sharpe_ratio"]
        )
        stream = pd.read_parquet(run_dir / "daily_returns.parquet")["returns"]
        assert len(stream) == design["n_days"]
        trades = pd.read_parquet(run_dir / "replay_trades.parquet")
        assert len(trades) == design["n_orders"] and (trades["quantity"] % 1 == 0).all()
        assert (run_dir / "replay_positions.parquet").exists()
        verdict = (run_dir / "verdict.md").read_text()
        assert "executable replay" in verdict and "(provisional)" not in verdict
        lineage = json.loads((run_dir / "data_lineage.json").read_text())
        assert lineage["execution"]["band_source"] == "factory_config"

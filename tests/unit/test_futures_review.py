"""UP-6 (DX40): the one-call review on a research-only futures book.

* the vectorized cash leg: margined columns draw no cash, so a futures book earns the
  risk-free rate on all of its equity and never borrows; ETF books are unchanged;
* per-contract costs in weight space match the native replay's fee and tick slippage;
* the review refuses a futures manifest it cannot run (mixed book, wrong fill
  convention, EIA-only root, benchmark portfolio);
* the futures returns index is the held contract's return, one row per session (never on
  the Sunday a Friday settle is published, G111), flat on a missing session;
* ``run_review`` end to end: whole contracts on the micros, fills at settle t+1, the
  replay is the primary stream, the verdict is research-only and the pool keeps the
  book at candidate.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.backtests.costs.ibkr import FuturesContractCost
from alpha_research.backtests.native.futures import FuturesTerms
from alpha_research.backtests.strategies.manifest import StrategyManifest
from alpha_research.pool.registry import PoolRegistry
from alpha_research.quant_data.futures.continuous import ContinuousSeries
from alpha_research.quant_data.futures.returns import continuous_returns
from alpha_research.review.engine import run_weights_backtest
from alpha_research.review.pipeline import (
    _load_futures_book,
    check_futures_review,
    futures_returns_index,
    run_review,
)

pytestmark = pytest.mark.unit

ROOTS = ["ES", "CL", "GC"]
START = {"ES": 4500.0, "CL": 75.0, "GC": 1800.0}


def trend_weights(prices, macro, params):
    """Test entrypoint: sign of the trailing return, equal risk budget, monthly."""
    look = int(params.get("lookback", 40))
    ret = prices.pct_change(look)
    w = np.sign(ret) * (float(params.get("gross", 1.0)) / prices.shape[1])
    month_end = prices.index.to_series().groupby(prices.index.to_period("M")).max()
    return w[prices.index.isin(month_end.values)].reindex(prices.index)


def _series(root, idx, seed, drop=None):
    rng = np.random.default_rng(seed)
    px = START[root] * np.exp(np.cumsum(rng.normal(0.0003, 0.012, len(idx))))
    s = pd.DataFrame(
        {
            "reference_date": idx,
            "unadjusted": px,
            "panama": px,
            "contract": f"{root}Z2030",
        },
        index=idx,
    )
    if drop is not None:
        s = s.drop(index=drop)
    rolls = pd.DataFrame(
        {
            "date": [s.index[0]],
            "reference_date": [s.index[0]],
            "from_contract": [None],
            "to_contract": [f"{root}Z2030"],
            "from_settle": [np.nan],
            "to_settle": [float(s["unadjusted"].iloc[0])],
            "reason": ["start"],
        }
    )
    return ContinuousSeries(root=root, series=s, rolls=rolls)


def _futures_loader(n=420):
    def loader(roots, start, end):
        idx = pd.bdate_range("2022-01-03", periods=n)
        series = {r: _series(r, idx, i + 7) for i, r in enumerate(roots)}
        return futures_returns_index(series, verification=["synthetic@test"])

    return loader


def _etf_loader(tickers, start, end):
    idx = pd.bdate_range("2022-01-03", periods=420)
    rng = np.random.default_rng(3)
    return pd.DataFrame(
        {t: 100 * np.cumprod(1 + rng.normal(0.0003, 0.01, len(idx))) for t in tickers},
        index=idx,
    )


def _macro_loader(series_ids, start, end, index):
    return {sid: pd.Series(4.0, index=index) for sid in series_ids}


def _manifest(**over):
    p = {
        "strategy_id": "fut_trend_review_test",
        "name": "Futures trend (review test)",
        "track": "cta_futures",
        "universe": list(ROOTS),
        "futures_roots": list(ROOTS),
        "research_only": True,
        "entrypoint": "tests.unit.test_futures_review:trend_weights",
        "params": {"lookback": 40, "gross": 1.0},
        "rebalance": {"frequency": "monthly", "execution_convention": "t+1_close"},
        "benchmark": "SPY",
        "n_trials": 3,
        "backtest_start": "2022-01-03",
        "description": "synthetic futures review test",
    }
    p.update(over)
    return StrategyManifest.model_validate(p)


class TestCashLeg:
    def _book(self):
        idx = pd.bdate_range("2023-01-02", periods=60)
        px = pd.DataFrame({"ES": np.linspace(100, 110, 60)}, idx)
        w = pd.DataFrame({"ES": 0.5}, idx)
        rf = pd.Series(0.0002, index=idx)
        return w, px, rf

    def test_margined_book_earns_rf_on_all_equity(self):
        w, px, rf = self._book()
        kw = dict(cost_bps=0.0, shift_bars=2, cash_rate=rf, financing_spread=0.02)
        fut = run_weights_backtest(w, px, margined=["ES"], **kw)
        etf = run_weights_backtest(w, px, **kw)
        gross = (fut.weights["ES"] * px["ES"].pct_change()).loc[fut.daily_returns.index]
        assert np.allclose(fut.daily_returns, gross + 0.0002)  # cash weight 1
        assert np.allclose(etf.daily_returns, gross + 0.5 * 0.0002)  # cash weight 0.5

    def test_levered_futures_never_borrow(self):
        w, px, rf = self._book()
        w["ES"] = 3.0
        res = run_weights_backtest(
            w,
            px,
            cost_bps=0.0,
            shift_bars=2,
            cash_rate=rf,
            financing_spread=0.05,
            margined=["ES"],
        )
        gross = (res.weights["ES"] * px["ES"].pct_change()).loc[res.daily_returns.index]
        assert np.allclose(res.daily_returns, gross + 0.0002)


class TestContractCost:
    def test_fee_and_tick_slippage_per_contract(self):
        idx = pd.bdate_range("2023-01-02", periods=3)
        settles = pd.DataFrame({"ES": [4000.0, 4000.0, 4100.0]}, idx)
        mes = FuturesTerms.from_spec("MES", priced_as="ES")
        cost = FuturesContractCost(settles=settles, terms={"ES": mes})
        dw = pd.DataFrame({"ES": [0.5, 0.0, 0.2]}, idx)
        got = cost(dw, settles)
        per = mes.fee_per_contract / (4000 * mes.multiplier) + mes.tick_size / 4000
        assert got.iloc[0] == pytest.approx(0.5 * per)
        assert got.iloc[1] == 0.0
        # NAV-free check: contracts x (fee + one tick) / NAV at any NAV
        nav = 250_000.0
        q = 0.2 * nav / (4100 * mes.multiplier)
        usd = q * (mes.fee_per_contract + mes.tick_size * mes.multiplier)
        assert got.iloc[2] == pytest.approx(usd / nav)
        assert cost.__class__(settles, {"ES": mes}, scale=3.0)(dw, settles).iloc[
            0
        ] == pytest.approx(3 * got.iloc[0])

    def test_non_positive_settle_takes_last_positive(self):
        idx = pd.bdate_range("2020-04-16", periods=3)
        settles = pd.DataFrame({"CL": [20.0, -37.63, 10.0]}, idx)
        terms = {"CL": FuturesTerms.from_spec("MCL", priced_as="CL")}
        dw = pd.DataFrame({"CL": [0.0, 0.1, 0.0]}, idx)
        got = FuturesContractCost(settles=settles, terms=terms)(dw, settles)
        t = terms["CL"]
        assert got.iloc[1] == pytest.approx(
            0.1 * (t.fee_per_contract / (20 * t.multiplier) + t.tick_size / 20)
        )


class TestCheck:
    def test_runnable_book_passes(self):
        check_futures_review(_manifest())

    @pytest.mark.parametrize(
        "over, match",
        [
            ({"universe": ROOTS + ["SPY"]}, "mixes ETFs"),
            ({"rebalance": {"execution_convention": "t_close"}}, "t\\+1_close"),
            ({"benchmark_portfolio": {"SPY": 0.6, "IEF": 0.4}}, "benchmark_portfolio"),
        ],
    )
    def test_refusals(self, over, match):
        with pytest.raises(ValueError, match=match):
            check_futures_review(_manifest(**over))

    def test_ho_has_a_cme_chain_since_the_extension(self):
        with_ho = {"universe": ROOTS + ["HO"], "futures_roots": ROOTS + ["HO"]}
        check_futures_review(_manifest(**with_ho))

    def test_a_root_with_eia_history_only_is_refused(self, monkeypatch):
        from alpha_research.quant_data.futures import returns as R

        monkeypatch.setattr(R, "EIA_ONLY", ("HO",))
        with_ho = {"universe": ROOTS + ["HO"], "futures_roots": ROOTS + ["HO"]}
        with pytest.raises(ValueError, match="EIA history only"):
            check_futures_review(_manifest(**with_ho))


class TestReturnsIndex:
    def test_held_contract_return_and_flat_on_missing_session(self):
        idx = pd.bdate_range("2023-01-02", periods=30)
        es = _series("ES", idx, 1)
        cl = _series("CL", idx, 2, drop=[idx[10]])
        wide = futures_returns_index({"ES": es, "CL": cl})
        assert wide.loc[idx[0]].tolist() == [1.0, 1.0]
        r = wide["ES"].pct_change().dropna()
        assert np.allclose(r, continuous_returns(es).dropna())
        assert wide["CL"].loc[idx[10]] == wide["CL"].loc[idx[9]]
        two_day = (
            cl.series["unadjusted"].loc[idx[11]] / cl.series["unadjusted"].loc[idx[9]]
        )
        assert wide["CL"].loc[idx[11]] / wide["CL"].loc[idx[9]] == pytest.approx(
            two_day
        )
        assert set(wide.attrs["futures"]) == {"ES", "CL"}

    def test_the_book_runs_on_sessions_not_publication_days(self):
        """Friday's settle comes out on Sunday; the book still trades and joins on Friday."""
        idx = pd.bdate_range("2023-01-02", periods=30)
        es = _series("ES", idx, 1)
        out = idx.where(idx.dayofweek != 4, idx + pd.Timedelta(days=2))
        as_published = replace(es, series=es.series.set_axis(out))
        fut = futures_returns_index({"ES": as_published})
        pd.testing.assert_frame_equal(fut, futures_returns_index({"ES": es}))
        replayed = fut.attrs["futures"]["ES"].series  # what the native replay trades
        assert replayed.index.equals(idx)
        etf = pd.DataFrame({"SPY": 100.0}, index=idx)
        book = _load_futures_book(
            ["ES"],
            ["SPY"],
            "",
            "",
            price_loader=lambda *_: etf,
            futures_loader=lambda *_: fut,
        )
        assert book["SPY"].notna().all()  # no Friday close is lost


class TestRunReview:
    def test_end_to_end(self, tmp_path, test_db):
        pool = PoolRegistry(session=test_db)
        res = run_review(
            _manifest(),
            output_dir=str(tmp_path),
            price_loader=_etf_loader,
            futures_loader=_futures_loader(),
            macro_loader=_macro_loader,
            pool=pool,
            tearsheet=False,
        )
        run_dir = Path(res["artifacts"]["run_dir"])
        replay = json.loads((run_dir / "replay.json").read_text())
        assert replay["engine"] == "native_replay_futures"
        assert replay["traded"] == {"ES": "MES", "CL": "MCL", "GC": "MGC"}
        assert replay["fills"] == "settle t+1 (DX40)"
        assert replay["hypothetical"]["days"] == 0  # 2022+: every micro was listed
        assert replay["margin_to_equity"]["max"] > 0
        assert set(replay["granularity"]) == set(replay["capitals"])
        # target vs held exposure, the target lagged to its fill: rounding only
        assert replay["granularity"]["100000"]["tracking_gap"]["max"] < 1.0
        design = replay["capitals"][f"{replay['design_capital']:.0f}"]
        assert res["metrics"]["sharpe_ratio"] == pytest.approx(design["sharpe_ratio"])

        trades = pd.read_parquet(run_dir / "replay_trades.parquet")
        assert set(trades["symbol"]) <= {"MES", "MCL", "MGC"}
        assert (trades["quantity"] % 1 == 0).all()

        gates = json.loads((run_dir / "gates.json").read_text())
        assert res["verdict"] in ("RESEARCH_ONLY", "REVISE", "KILL")
        assert gates["verdict"] == res["verdict"]
        lineage = json.loads((run_dir / "data_lineage.json").read_text())
        assert "DX40" in lineage["execution"]["mode"]
        assert lineage["execution"]["cost_model"] == "futures_per_contract"
        assert "synthetic@test" in lineage["verification"]
        verdict = (run_dir / "verdict.md").read_text()
        assert "whole contracts" in verdict and "no band" in verdict
        entry = pool.get("fut_trend_review_test")
        assert entry is not None and entry["state"] == "candidate"

    def test_vectorized_screen_tracks_the_replay(self, tmp_path, test_db):
        res = run_review(
            _manifest(strategy_id="fut_trend_gap_test"),
            output_dir=str(tmp_path),
            price_loader=_etf_loader,
            futures_loader=_futures_loader(),
            macro_loader=_macro_loader,
            pool=PoolRegistry(session=test_db),
            tearsheet=False,
            register=False,
        )
        run_dir = Path(res["artifacts"]["run_dir"])
        gap = json.loads((run_dir / "replay.json").read_text())["gap_vs_vectorized"]
        assert gap["daily_return_correlation"] > 0.95

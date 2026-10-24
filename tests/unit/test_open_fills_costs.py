"""WP-0.4b: IBKR commission model, t+1 open (MOO) fills, cost-model resolution."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.backtests.costs.ibkr import IBKRFixedCost
from alpha_research.pool.registry import PoolRegistry
from alpha_research.review.engine import run_weights_backtest
from alpha_research.review.pipeline import run_review
from tests.unit.test_review_pipeline import (
    _macro_loader,
    _make_manifest,
    _price_loader_factory,
)

pytestmark = pytest.mark.unit
IDX = pd.bdate_range("2024-01-01", periods=5)


class TestIBKRFixed:
    def test_per_order_minimum_dominates_small_trades(self):
        px = pd.DataFrame({"A": 100.0, "B": 100.0}, index=IDX)
        dw = pd.DataFrame({"A": [0.004] + [0.0] * 4, "B": [0.0] * 5}, index=IDX)
        cost = IBKRFixedCost(nav=50_000)(dw, px)
        # $200 trade = 2 shares -> $0.01 commission, floored at the $1 minimum
        assert cost.iloc[0] == pytest.approx(1.0 / 50_000)
        assert (cost.iloc[1:] == 0).all()
        # a $50 trade is capped at 1% of trade value ($0.50) — IBKR's max beats the min
        tiny = pd.DataFrame({"A": [0.001] + [0.0] * 4, "B": [0.0] * 5}, index=IDX)
        assert IBKRFixedCost(nav=50_000)(tiny, px).iloc[0] == pytest.approx(
            0.5 / 50_000
        )

    def test_per_share_charge_and_cap(self):
        px = pd.DataFrame({"A": 10.0}, index=IDX[:1])
        dw = pd.DataFrame({"A": [0.5]}, index=IDX[:1])
        # $50k at $10 = 5000 sh * 0.005 = $25
        assert IBKRFixedCost(nav=100_000)(dw, px).iloc[0] == pytest.approx(25 / 100_000)
        cheap = pd.DataFrame({"A": 0.01}, index=IDX[:1])  # 5M sh -> capped at 1%
        assert IBKRFixedCost(nav=100_000)(dw, cheap).iloc[0] == pytest.approx(0.005)

    def test_scale_and_slippage(self):
        px = pd.DataFrame({"A": 100.0}, index=IDX[:1])
        dw = pd.DataFrame({"A": [0.5]}, index=IDX[:1])
        base = IBKRFixedCost(nav=100_000)(dw, px).iloc[0]
        slip = IBKRFixedCost(nav=100_000, slippage_bps=2)(dw, px).iloc[0]
        assert slip == pytest.approx(base + 0.5 * 2e-4)
        assert IBKRFixedCost(nav=100_000, scale=3)(dw, px).iloc[0] == pytest.approx(
            3 * base
        )


class TestIBKRTiered:
    def test_pass_through_fees_sit_outside_the_minimum_and_cap(self):
        px = pd.DataFrame({"A": 100.0}, index=IDX[:1])
        tiered = IBKRFixedCost(
            nav=50_000,
            per_share=0.0035,
            min_per_order=0.35,
            pass_through_per_share=0.0018,
            regulatory_bps=0.14,
        )
        # $200 = 2 sh: commission floored at $0.35, then pass-through + SEC on top
        small = pd.DataFrame({"A": [0.004]}, index=IDX[:1])
        assert tiered(small, px).iloc[0] == pytest.approx(
            (0.35 + 2 * 0.0018 + 200 * 0.14e-4) / 50_000
        )
        # $40 at $0.01 = 4000 sh: commission capped at 1% ($0.40), pass-through is not
        cheap = pd.DataFrame({"A": 0.01}, index=IDX[:1])
        tiny = pd.DataFrame({"A": [0.0008]}, index=IDX[:1])
        assert tiered(tiny, cheap).iloc[0] == pytest.approx(
            (0.40 + 4000 * 0.0018 + 40 * 0.14e-4) / 50_000
        )

    def test_zero_pass_through_is_the_fixed_formula(self):
        px = pd.DataFrame({"A": 37.0, "B": 412.0}, index=IDX)
        dw = pd.DataFrame(
            {"A": [0.3, 0.0, 0.05, 0.0, 0.2], "B": [0.1, 0.02, 0.0, 0.4, 0.0]},
            index=IDX,
        )
        pd.testing.assert_series_equal(
            IBKRFixedCost(nav=80_000)(dw, px),
            IBKRFixedCost(nav=80_000, pass_through_per_share=0.0, regulatory_bps=0.0)(
                dw, px
            ),
        )


class TestOpenFills:
    def test_new_position_earns_open_to_close_old_earns_gap(self):
        idx = pd.bdate_range("2024-01-01", periods=25)
        close = pd.DataFrame(
            {"A": [100.0, 100.0, 110.0, 110.0] + [110.0] * 21}, index=idx
        )
        opens = pd.DataFrame(
            {"A": [100.0, 100.0, 105.0, 120.0] + [110.0] * 21}, index=idx
        )
        w = pd.DataFrame({"A": [1.0]}, index=idx[:1])  # decided at close of day 0
        res = run_weights_backtest(
            w, close, cost_bps=0.0, shift_bars=1, open_prices=opens
        )
        r = res.daily_returns
        # day 1: filled at open 100 -> close 100 = 0; day 2: held overnight 100 -> 105 (+5%)
        # then intraday 105 -> 110; day 3: gap 110 -> 120, intraday 120 -> 110
        assert r.iloc[0] == pytest.approx(0.0)
        assert r.iloc[1] == pytest.approx(0.05 + (110 / 105 - 1))
        assert r.iloc[2] == pytest.approx((120 / 110 - 1) + (110 / 120 - 1))

    def test_open_fills_require_one_bar_shift(self):
        close = pd.DataFrame({"A": 100.0}, index=IDX)
        w = pd.DataFrame({"A": [1.0]}, index=IDX[:1])
        with pytest.raises(ValueError, match="shift_bars=1"):
            run_weights_backtest(w, close, shift_bars=2, open_prices=close)


def _ohlc_loader(tickers, start, end):
    px = _price_loader_factory()(tickers, start, end)
    rng = np.random.default_rng(9)
    px.attrs["open"] = px.shift(1).fillna(px) * (1 + rng.normal(0, 0.002, px.shape))
    return px


def _run(tmp_path, test_db, manifest, loader=None):
    return run_review(
        manifest,
        output_dir=str(tmp_path),
        price_loader=loader or _price_loader_factory(),
        macro_loader=_macro_loader,
        pool=PoolRegistry(session=test_db),
        tearsheet=False,
    )


def _lineage(r):
    return json.loads(Path(r["artifacts"]["run_dir"], "data_lineage.json").read_text())


class TestReviewResolution:
    def test_default_cost_model_comes_from_config(self, tmp_path, test_db):
        r = _run(tmp_path, test_db, _make_manifest())
        assert _lineage(r)["execution"]["cost_model"] == "ibkr_tiered"

    def test_explicit_proportional_is_respected(self, tmp_path, test_db):
        r = _run(
            tmp_path,
            test_db,
            _make_manifest(cost_model={"id": "proportional", "bps": 5}),
        )
        assert _lineage(r)["execution"]["cost_model"] == "proportional"

    def test_unknown_cost_model_raises(self, tmp_path, test_db):
        with pytest.raises(ValueError, match="unknown cost model"):
            _run(tmp_path, test_db, _make_manifest(cost_model={"id": "zero_fee"}))

    def test_t1_open_uses_open_prices_when_available(self, tmp_path, test_db):
        m = _make_manifest(
            rebalance={"frequency": "monthly", "execution_convention": "t+1_open"}
        )
        assert (
            "MOO"
            in _lineage(_run(tmp_path / "a", test_db, m, _ohlc_loader))["execution"][
                "mode"
            ]
        )
        assert (
            "approximated"
            in _lineage(_run(tmp_path / "b", test_db, m))["execution"]["mode"]
        )

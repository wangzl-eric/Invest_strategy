"""WP-0.4a: spanning-alpha gate, cash/financing leg, excess-return Sharpe."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.backtests.stats.spanning import newey_west_lags, spanning_alpha
from alpha_research.pool.registry import PoolRegistry
from alpha_research.review.engine import run_weights_backtest
from alpha_research.review.pipeline import run_review
from tests.unit.test_review_pipeline import (
    _macro_loader,
    _make_manifest,
    _price_loader_factory,
)

pytestmark = pytest.mark.unit
IDX = pd.bdate_range("2015-01-01", periods=2000)


class TestSpanningAlpha:
    def test_true_alpha_is_detected(self):
        rng = np.random.default_rng(1)
        x = pd.Series(rng.normal(0, 0.01, len(IDX)), IDX)
        y = 0.5 * x + 0.0008 + pd.Series(rng.normal(0, 0.004, len(IDX)), IDX)
        out = spanning_alpha(y, {"x": x})
        assert out["available"] and out["alpha_tstat"] > 3
        assert out["betas"]["x"] == pytest.approx(0.5, abs=0.05)
        assert out["alpha_annual"] == pytest.approx(0.0008 * 252, rel=0.25)

    def test_replicable_stream_has_no_alpha(self):
        rng = np.random.default_rng(2)
        x = pd.Series(rng.normal(0.0005, 0.01, len(IDX)), IDX)
        y = 0.8 * x + pd.Series(rng.normal(0, 0.002, len(IDX)), IDX)
        assert abs(spanning_alpha(y, {"x": x})["alpha_tstat"]) < 2.5

    def test_unavailable_without_overlap_or_regressors(self):
        y = pd.Series(0.001, IDX[:30])
        assert not spanning_alpha(y, {"x": y})["available"]
        assert not spanning_alpha(y, {})["available"]

    def test_nw_lag_rule(self):
        assert newey_west_lags(100) == 4 and newey_west_lags(3000) > 4


class TestCashLeg:
    def _px(self):
        return pd.DataFrame(
            {"A": 100.0}, index=pd.bdate_range("2024-01-01", periods=60)
        )

    def test_idle_cash_earns_rf_and_excess_is_net_minus_rf(self):
        px = self._px()  # flat price: all P&L is cash
        rf = pd.Series(0.0002, index=px.index)
        w = pd.DataFrame({"A": [0.5]}, index=px.index[:1])
        res = run_weights_backtest(w, px, cost_bps=0.0, shift_bars=1, cash_rate=rf)
        assert res.daily_returns.iloc[1:].mean() == pytest.approx(0.5 * 0.0002)
        assert np.allclose(res.excess_returns, res.daily_returns - 0.0002)

    def test_leverage_pays_rf_plus_spread(self):
        px = self._px()
        rf = pd.Series(0.0002, index=px.index)
        w = pd.DataFrame({"A": [1.5]}, index=px.index[:1])
        res = run_weights_backtest(
            w, px, cost_bps=0.0, shift_bars=1, cash_rate=rf, financing_spread=0.0252
        )
        assert res.daily_returns.iloc[1:].mean() == pytest.approx(
            -0.5 * (0.0002 + 0.0001)
        )

    def test_no_cash_rate_keeps_legacy_returns(self):
        px = self._px()
        w = pd.DataFrame({"A": [0.5]}, index=px.index[:1])
        res = run_weights_backtest(w, px, cost_bps=0.0, shift_bars=1)
        assert (res.daily_returns == 0).all()


class TestReviewGate:
    def test_spanning_gate_and_artifact(self, tmp_path, test_db):
        r = run_review(
            _make_manifest(),
            output_dir=str(tmp_path),
            price_loader=_price_loader_factory(),
            macro_loader=_macro_loader,
            pool=PoolRegistry(session=test_db),
            tearsheet=False,
        )
        gate = r["gate_result"]["gates"]["spanning_alpha"]
        assert "ew_baseline" in gate["regressors"] and "benchmark" in gate["regressors"]
        spanning = json.loads(
            Path(r["artifacts"]["run_dir"], "spanning.json").read_text()
        )
        assert spanning["available"] and "alpha_tstat" in spanning

    def test_missing_risk_free_rate_stops_review(self, tmp_path, test_db):
        def no_rf(series_ids, start, end, index):
            return {s: pd.Series(dtype=float) for s in series_ids}

        with pytest.raises(RuntimeError, match="DTB3"):
            run_review(
                _make_manifest(),
                output_dir=str(tmp_path),
                price_loader=_price_loader_factory(),
                macro_loader=no_rf,
                pool=PoolRegistry(session=test_db),
                tearsheet=False,
            )

"""WP-2.3: construction, combination, the composite runner and StrategyManifest v2."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.backtests.equivalence import compare_engines
from alpha_research.backtests.runners.composite import build_weights, signal_scores
from alpha_research.backtests.strategies.manifest import (
    COMPOSITE_ENTRYPOINT,
    StrategyManifest,
    load_manifest,
)
from alpha_research.portfolio import combine, construct
from alpha_research.review.ledger import manifest_spec_hash

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]
TICKERS = ["EQ1", "EQ2", "BD1", "CM1", "SGOV"]
CLASSES = {"EQ1": "equity", "EQ2": "equity", "BD1": "rates", "CM1": "commodity"}


def _prices(n=900, seed=7):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2018-01-01", periods=n)
    vols = {"EQ1": 0.012, "EQ2": 0.015, "BD1": 0.004, "CM1": 0.018, "SGOV": 0.0002}
    drift = {
        "EQ1": 0.0004,
        "EQ2": 0.0002,
        "BD1": 0.0001,
        "CM1": -0.0001,
        "SGOV": 0.0001,
    }
    px = pd.DataFrame(
        {t: 100 * np.cumprod(1 + rng.normal(drift[t], vols[t], n)) for t in TICKERS},
        index=idx,
    )
    px.loc[: idx[300], "SGOV"] = np.nan  # cash ETF incepts later
    return px


def _params(**construct):
    return {
        "signals": [
            {
                "signal": "tsmom_12_1",
                "params": {"lookback": 120, "skip": 5, "vol_window": 40},
            }
        ],
        "combine": None,
        "construct": {
            "method": "ts_vol_target",
            "vol_target": 0.08,
            "asset_classes": CLASSES,
            "max_weight": 0.5,
            "cash_instruments": ["SGOV"],
            **construct,
        },
        "rebalance": "monthly",
    }


class TestConstruct:
    def test_vol_scaled_positions_hit_target_at_full_forecast(self):
        px = _prices()
        f = pd.DataFrame(2.0, index=px.index, columns=["EQ1"])
        pos = construct.vol_scaled_positions(
            f, px[["EQ1"]], vol_target=0.10, forecast_cap=2.0
        )
        sigma = px["EQ1"].pct_change().iloc[-63:].std() * np.sqrt(252)
        assert pos["EQ1"].iloc[-1] * sigma == pytest.approx(0.10, rel=0.05)

    def test_class_risk_parity_splits_budget_by_class_then_asset(self):
        idx = pd.bdate_range("2024-01-01", periods=3)
        pos = pd.DataFrame(1.0, index=idx, columns=["EQ1", "EQ2", "BD1", "CM1"])
        out = construct.class_risk_parity(pos, CLASSES)
        assert out.iloc[0].to_dict() == pytest.approx(
            {"EQ1": 1 / 6, "EQ2": 1 / 6, "BD1": 1 / 3, "CM1": 1 / 3}
        )
        pos.loc[
            idx[0], "EQ2"
        ] = np.nan  # not live yet: EQ1 takes the whole equity budget
        assert construct.class_risk_parity(pos, CLASSES).loc[
            idx[0], "EQ1"
        ] == pytest.approx(1 / 3)

    def test_portfolio_vol_scale_respects_gross_cap(self):
        px = _prices()
        w = pd.DataFrame(0.01, index=px.index, columns=["BD1"])  # tiny low-vol book
        out = construct.scale_to_portfolio_vol(
            w, px[["BD1"]], 0.10, gross_max=1.5, rows=[px.index[-1]]
        )
        assert out.iloc[-1]["BD1"] == pytest.approx(1.5)
        with pytest.raises(ValueError):
            construct.scale_to_portfolio_vol(w, px[["BD1"]], gross_max=2.0)

    def test_no_trade_band_and_cash(self):
        idx = pd.bdate_range("2024-01-01", periods=3)
        t = pd.DataFrame({"A": [0.30, 0.31, 0.40]}, index=idx)
        assert construct.apply_no_trade_band(t, 0.02)["A"].tolist() == [
            0.30,
            0.30,
            0.40,
        ]
        px = pd.DataFrame({"A": 1.0, "BIL": 1.0, "SGOV": [np.nan, 1.0, 1.0]}, index=idx)
        out = construct.add_cash(t, px, ["SGOV", "BIL"])
        assert out["BIL"].iloc[0] == pytest.approx(0.70) and out["SGOV"].iloc[0] == 0
        assert out["SGOV"].iloc[1] == pytest.approx(0.69) and out["BIL"].iloc[1] == 0

    def test_xs_rank_topk(self):
        idx = pd.bdate_range("2024-01-01", periods=1)
        s = pd.DataFrame({"A": [3.0], "B": [1.0], "C": [-1.0], "D": [2.0]}, index=idx)
        assert construct.xs_rank_topk(s, 2).iloc[0].to_dict() == {
            "A": 0.5,
            "B": 0.0,
            "C": 0.0,
            "D": 0.5,
        }


class TestCombine:
    def test_ew_z_is_scale_free(self):
        px = _prices()
        a = px.pct_change(20)
        out1 = combine.ew_z({"a": a, "b": a * 1000})
        out2 = combine.ew_z({"a": a, "b": a})
        pd.testing.assert_frame_equal(out1, out2)

    def test_ic_weights_shrink_to_equal(self):
        px = _prices()
        a, b = px.pct_change(20), -px.pct_change(5)
        full = combine.ic_weighted({"a": a, "b": b}, px, lookback=120, shrink=1.0)
        eq = combine.ew_z({"a": a, "b": b}, cap=2.0)
        pd.testing.assert_frame_equal(full, eq, check_exact=False, atol=1e-12)


class TestRunner:
    def test_targets_only_on_rebalance_dates_and_constraints(self):
        px = _prices()
        w = build_weights(px, None, _params(gross_max=1.0))
        issued = w.dropna(how="all")
        assert len(issued) > 10 and len(issued) < 0.1 * len(w)
        risky = issued.drop(columns="SGOV")
        assert (risky >= 0).all().all()  # long only
        assert (risky <= 0.5 + 1e-12).all().all()
        assert (issued.sum(axis=1) <= 1.0 + 1e-9).all()
        # idle budget sits in SGOV once it trades, the engine cash leg before
        assert issued.loc[issued.index > px.index[320], "SGOV"].gt(0).all()

    def test_no_look_ahead(self):
        """Targets up to a date are identical whether or not later data exist."""
        px = _prices()
        cut = px.index[700]
        full = build_weights(px, None, _params()).loc[:cut].dropna(how="all")
        trunc = build_weights(px.loc[:cut], None, _params()).dropna(how="all")
        # the truncated run may add one row at the cut (the partial month's last day)
        assert set(trunc.index) - set(full.index) <= {cut}
        common = full.index.intersection(trunc.index)
        assert len(common) > 10
        pd.testing.assert_frame_equal(full.loc[common], trunc.loc[common])

    def test_raw_pit_macro_scores_like_an_aligned_one(self):
        """The pipeline passes macro series aligned to the sessions. A raw PIT series dates
        a Friday value Saturday; that row must reach Monday, not be dropped (G123)."""
        px = _prices().drop(columns="SGOV")
        steps = np.random.default_rng(11).normal(0, 0.05, len(px) - 1)
        seen = pd.Series(20 * np.exp(np.cumsum(steps)), index=px.index[1:])
        raw = seen.set_axis(px.index[:-1] + pd.Timedelta(days=1))
        assert (~raw.index.isin(px.index)).mean() > 0.15  # the Saturday rows
        ref = [{"signal": "vol_spike", "params": {"series": "VIXCLS", "window": 60}}]
        want = signal_scores(px, {"VIXCLS": seen}, ref, {})["vol_spike"]
        assert want.notna().any().all()
        pd.testing.assert_frame_equal(
            signal_scores(px, {"VIXCLS": raw}, ref, {})["vol_spike"], want
        )

    def test_risk_parity_needs_no_signal(self):
        px = _prices()
        p = _params(method="risk_parity")
        p["signals"] = []
        w = build_weights(px, None, p).dropna(how="all")
        assert (w[["EQ1", "EQ2", "BD1", "CM1"]].iloc[-1] > 0).all()

    def test_param_override_reaches_construct(self):
        px = _prices()
        base = _params(max_weight=1.0, gross_max=1.5)
        lo = build_weights(px, None, {**base, "vol_target": 0.01}).dropna(how="all")
        hi = build_weights(px, None, {**base, "vol_target": 0.02}).dropna(how="all")
        risky = ["EQ1", "EQ2", "BD1", "CM1"]
        gross_lo, gross_hi = lo[risky].sum(axis=1), hi[risky].sum(axis=1)
        assert gross_hi.sum() == pytest.approx(2 * gross_lo.sum(), rel=1e-6)

    def test_engines_reconcile(self):
        px = _prices().dropna()
        w = build_weights(px, None, _params(cash_instruments=[]))
        rep = compare_engines(w, px, cost_bps=0.0, shift_bars=1)
        assert rep["exact_match"], rep


def _v2(**over):
    payload = {
        "strategy_id": "composite_test",
        "name": "Composite test",
        "track": "etf_rotation",
        "universe": ["EQ1", "EQ2", "BD1", "CM1", "SGOV"],
        "signals": [{"signal": "tsmom_12_1"}],
        "construct": {"method": "ts_vol_target", "cash_instruments": ["SGOV"]},
        "n_trials": 1,
    }
    payload.update(over)
    return StrategyManifest.model_validate(payload)


class TestManifestV2:
    def test_defaults_to_composite_runner(self):
        m = _v2()
        assert m.entrypoint == COMPOSITE_ENTRYPOINT and m.schema_version == 2
        rp = m.runner_params({"vol_target": 0.07})
        assert rp["construct"]["method"] == "ts_vol_target" and rp["vol_target"] == 0.07
        assert m.resolve_entrypoint() is build_weights

    def test_combination_counts_toward_n_trials(self):
        two = [{"signal": "tsmom_12_1"}, {"signal": "xsmom_12_1"}]
        with pytest.raises(ValueError, match="n_trials"):
            _v2(signals=two, n_trials=1)
        with pytest.raises(ValueError, match="n_trials"):
            _v2(signals=two, combine={"method": "ic_weighted"}, n_trials=2)
        assert _v2(signals=two, combine={"method": "ic_weighted"}, n_trials=3)

    def test_guards(self):
        with pytest.raises(ValueError):
            _v2(construct={"gross_max": 2.0})
        with pytest.raises(ValueError, match="cash_instruments"):
            _v2(construct={"cash_instruments": ["BIL"]})
        with pytest.raises(ValueError, match="needs signals"):
            _v2(signals=[])
        with pytest.raises(ValueError, match="construct"):
            StrategyManifest.model_validate(
                {
                    "strategy_id": "x",
                    "name": "x",
                    "track": "etf_rotation",
                    "universe": ["A"],
                    "entrypoint": "a.b:c",
                    "signals": [{"signal": "tsmom_12_1"}],
                }
            )

    def test_spec_hash_covers_the_blocks(self):
        assert manifest_spec_hash(_v2()) != manifest_spec_hash(
            _v2(construct={"vol_target": 0.12, "cash_instruments": ["SGOV"]})
        )

    @pytest.mark.parametrize(
        "sid", ["sector_rotation_v1", "vol_conditioned_reversal_v1"]
    )
    def test_v1_manifests_unchanged(self, sid):
        m = load_manifest(ROOT / "alpha_research/research/pool" / sid / "manifest.yaml")
        assert not m.is_composite and m.runner_params() == m.params


class TestReviewEndToEnd:
    def test_v2_manifest_runs_through_the_review(self, tmp_path, test_db):
        from alpha_research.pool.registry import PoolRegistry
        from alpha_research.review.pipeline import run_review
        from tests.unit.test_review_pipeline import _macro_loader, _price_loader_factory

        m = StrategyManifest.model_validate(
            {
                "strategy_id": "composite_e2e",
                "name": "Composite e2e",
                "track": "etf_rotation",
                "universe": ["XLK", "XLF", "XLE", "TLT"],
                "signals": [
                    {"signal": "tsmom_12_1", "params": {"lookback": 120, "skip": 5}}
                ],
                "construct": {
                    "method": "ts_vol_target",
                    "asset_classes": {
                        "XLK": "eq",
                        "XLF": "eq",
                        "XLE": "eq",
                        "TLT": "rates",
                    },
                    "cov_window": 120,
                },
                "params": {"vol_target": 0.10},
                "benchmark": "SPY",
                "n_trials": 1,
            }
        )
        r = run_review(
            m,
            output_dir=str(tmp_path),
            price_loader=_price_loader_factory(n=700),
            macro_loader=_macro_loader,
            pool=PoolRegistry(session=test_db),
            tearsheet=False,
            force=True,
        )
        assert r["verdict"] in ("PASS", "REVISE", "KILL", "PROVISIONAL", "FORCED")
        sens = json.loads(
            Path(r["artifacts"]["run_dir"], "sensitivity.json").read_text()
        )
        assert any(row.get("param") == "vol_target" for row in sens["params"])


class TestFixedWeights:
    """2026-10-27 (TRACK-C): constant-weight books such as 60/40 for conditional screens."""

    def _params(self, weights):
        return {
            "construct": {
                "method": "fixed_weights",
                "weights": weights,
                "cash_instruments": ["SGOV"],
            },
            "rebalance": "monthly",
        }

    def test_constant_targets_on_rebalance_dates(self):
        w = build_weights(_prices(), None, self._params({"EQ1": 0.6, "BD1": 0.4}))
        rows = w.dropna(how="all")
        assert len(rows) > 30
        assert (rows["EQ1"] == 0.6).all() and (rows["BD1"] == 0.4).all()
        assert (rows[["EQ2", "CM1", "SGOV"]] == 0.0).all().all()

    def test_partial_weights_park_the_rest_in_cash(self):
        w = build_weights(_prices(), None, self._params({"EQ1": 0.6}))
        rows = w.dropna(how="all")
        late = rows.index > _prices().index[300]
        assert np.allclose(rows.loc[late, "SGOV"], 0.4)

    def test_needs_weights_with_prices(self):
        with pytest.raises(ValueError, match="needs construct.weights"):
            build_weights(_prices(), None, self._params({}))
        with pytest.raises(ValueError, match="no prices"):
            build_weights(_prices(), None, self._params({"ZZZ": 1.0}))

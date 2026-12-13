"""Futures signals (UP-6, F5): the `futures_returns` kind, asset_class, settle labels."""

from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data import research
from alpha_research.signals.bundle import SignalBundle, returns_index
from alpha_research.signals.evaluate import (
    baseline_scores,
    evaluate,
    forward_excess_returns,
    label_index,
    label_rf,
)
from alpha_research.signals.spec import SignalManifest

pytestmark = pytest.mark.unit

ROOTS = ["CL", "GC", "ES", "ZN", "HG", "ZC"]


def futures_market(n: int = 1600, edge: float = 1.0, seed: int = 11, h: int = 21):
    """Futures returns per root, and a planted score = the settle t+1 -> t+1+h return."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2008-01-02", periods=n)
    ret = pd.DataFrame(rng.normal(0.0002, 0.012, (n, len(ROOTS))), idx, ROOTS)
    ret.iloc[0] = np.nan
    ret.iloc[:300, ROOTS.index("ZC")] = np.nan  # a root that starts later
    index = returns_index(ret)
    fwd = index.shift(-(1 + h)) / index.shift(-1) - 1.0
    noise = pd.DataFrame(rng.normal(0, 0.05, (n, len(ROOTS))), idx, ROOTS)
    planted = (edge * fwd.fillna(0.0) + noise).where(fwd.notna())
    return SignalBundle(
        research_clock=idx[-1],
        data={
            "futures_returns": {"ret": ret},
            # a DTB3 in the bundle must NOT be taken off futures labels
            "fred": {"value": pd.DataFrame({"DTB3": 5.0}, index=idx)},
            "futures_curve": {"carry": planted},
        },
    )


def _manifest(scope="time_series", **over):
    return SignalManifest.model_validate(
        {
            "signal_id": "planted_futures",
            "family": "test_family",
            "scope": scope,
            "primary_horizon": 21,
            "rebalance_days": 5,
            "signal_fn": "tests.unit.signal_fixtures:planted_signal",
            "inputs": [
                {"kind": "futures_returns", "ids": ROOTS},
                {"kind": "futures_curve", "ids": ROOTS},
            ],
            "target_universe": ROOTS,
            "asset_class": "futures",
            **over,
        }
    )


# ------------------------------------------------------------------------ spec
class TestSpec:
    def _etf(self, **over):
        return SignalManifest.model_validate(
            {
                "signal_id": "x",
                "family": "f",
                "scope": "time_series",
                "primary_horizon": 21,
                "signal_fn": "m:f",
                "inputs": [{"kind": "etf_bars", "ids": ["SPY"]}],
                "target_universe": ["SPY"],
                **over,
            }
        )

    def test_etf_hash_unchanged(self):
        m = self._etf()
        # the pre-UP-6 hash recipe, written out: an ETF spec keeps its ledger identity
        legacy = {
            "family": "f",
            "signal_fn": "m:f",
            "kind": "continuous",
            "scope": "time_series",
            "primary_horizon": 21,
            "rebalance_days": 21,
            "inputs": [{"kind": "etf_bars", "ids": ["SPY"]}],
            "target_universe": ["SPY"],
            "params": {},
            "start": None,
        }
        blob = json.dumps(legacy, sort_keys=True, default=str)
        assert m.spec_hash() == hashlib.sha256(blob.encode()).hexdigest()
        assert "asset_class" not in m.to_yaml()

    def test_futures_is_a_different_trial(self):
        fut = _manifest()
        same_but_etf = fut.model_copy(update={"asset_class": "etf"})
        assert fut.spec_hash() != same_but_etf.spec_hash()
        assert "asset_class: futures" in fut.to_yaml()

    def test_futures_needs_returns_for_the_whole_universe(self):
        with pytest.raises(ValueError, match="does not cover"):
            _manifest(inputs=[{"kind": "futures_returns", "ids": ROOTS[:-1]}])
        with pytest.raises(ValueError, match="does not cover"):
            _manifest(inputs=[{"kind": "futures_curve", "ids": ROOTS}])


# ---------------------------------------------------------------------- bundle
class TestBundle:
    def test_returns_index(self):
        idx = pd.bdate_range("2024-01-01", periods=5)
        ret = pd.DataFrame({"A": [np.nan, 0.1, np.nan, -0.5, 0.2]}, idx)
        got = returns_index(ret)["A"]
        assert np.isnan(got.iloc[0])
        np.testing.assert_allclose(got.iloc[1:], [1.1, 1.1, 0.55, 0.66])

    def test_calendar_and_accessors(self):
        b = futures_market(n=400)
        assert b.calendar.equals(b.futures().index)
        pd.testing.assert_frame_equal(b.futures_index(), returns_index(b.futures()))
        assert "fred" in b.data and "etf_bars" not in b.data


# ---------------------------------------------------------------------- labels
class TestLabels:
    def test_label_runs_settle_t1_to_settle_t1_plus_h(self):
        b = futures_market(n=400)
        adj = label_index(b, ROOTS, "futures")
        rf = label_rf(b, adj.index, "futures")
        assert (rf == 0).all()  # no DTB3 off a futures return
        fwd = forward_excess_returns(adj, rf, 2)
        r = b.futures()["CL"]
        t = 50
        want = (1 + r.iloc[t + 2]) * (
            1 + r.iloc[t + 3]
        ) - 1  # returns booked at t+2, t+3
        assert fwd["CL"].iloc[t] == pytest.approx(want, rel=1e-12)

    def test_etf_path_unchanged(self):
        from alpha_research.signals.evaluate import adjusted_open, risk_free_daily
        from tests.unit.signal_fixtures import TICKERS, market

        b = market(n=200)
        pd.testing.assert_frame_equal(
            label_index(b, TICKERS), adjusted_open(b, TICKERS)
        )
        pd.testing.assert_series_equal(
            label_rf(b, b.calendar), risk_free_daily(b, b.calendar)
        )

    def test_baselines_on_the_futures_index(self):
        b = futures_market(n=400)
        base = baseline_scores(b, ROOTS, "time_series", "futures")
        assert set(base) == {"equal_weight", "inverse_vol", "momentum_12_1"}
        assert base["equal_weight"]["ZC"].iloc[:300].isna().all()
        assert base["inverse_vol"].iloc[-1].notna().all()


# -------------------------------------------------------------------- battery
class TestBattery:
    @pytest.mark.parametrize("scope", ["time_series", "cross_sectional"])
    def test_planted_edge_is_found(self, scope):
        b = futures_market()
        frames = {}
        out = evaluate(
            _manifest(scope=scope),
            b,
            b.curve("carry"),
            capture=lambda k, v: frames.__setitem__(k, v),
        )
        assert out["asset_class"] == "futures"
        assert out["primary"]["mean"] > 0.3
        assert set(out["baselines"]) == {"equal_weight", "inverse_vol", "momentum_12_1"}
        assert (frames["risk_free_daily"] == 0).all()
        idx = returns_index(b.futures())
        pd.testing.assert_frame_equal(
            frames["fwd_excess_primary"],
            (idx.shift(-22) / idx.shift(-1) - 1.0).reindex(columns=ROOTS),
        )

    def test_noise_has_no_edge(self):
        b = futures_market(edge=0.0)
        out = evaluate(_manifest(), b, b.curve("carry"))
        assert abs(out["primary"]["mean"]) < 0.1

    def test_no_native_replay_for_futures(self):
        from alpha_research.research_pack.capture import screen_native

        b = futures_market(n=400)
        assert screen_native(_manifest(), b, b.curve("carry"), {}) is None


# --------------------------------------------------------------------- facade
class TestFacade:
    @pytest.mark.parametrize(
        "ids, want",
        [
            (["ES"], ("databento/futures_chain/cme/1d",)),
            (
                ["HO", "RB"],
                (
                    "databento/futures_chain/cme_ext/1d",
                    "eia/futures_chain/nymex_energy_nearby/1d",
                ),
            ),
            (
                ["ES", "6E", "ZB"],
                (
                    "databento/futures_chain/cme/1d",
                    "databento/futures_chain/cme_fx/1d",
                    "databento/futures_chain/cme_ext/1d",
                ),
            ),
            (
                ["CL", "GC"],
                (
                    "databento/futures_chain/cme/1d",
                    "eia/futures_chain/nymex_energy_nearby/1d",
                ),
            ),
        ],
    )
    def test_gated_on_the_datasets_it_reads(self, ids, want):
        assert research.KINDS["futures_returns"].datasets(ids) == want

    def test_reader_returns_a_long_frame(self, monkeypatch):
        from alpha_research.quant_data.futures import returns as R

        idx = pd.DatetimeIndex(pd.bdate_range("2020-01-01", periods=3), name="date")

        def fake(root, start, end, *, settings=None):
            ret = [0.01, 0.02, -0.01]
            return pd.DataFrame({"ret": ret, "source": "x", "available": idx}, idx)

        monkeypatch.setattr(R, "futures_returns", fake)
        df = research._read_futures_returns(
            ["ES", "HO"], idx[0], idx[-1], settings=None
        )
        assert list(df.columns) == ["date", "reference_date", "id", "ret"]
        assert len(df) == 6 and set(df["id"]) == {"ES", "HO"}
        wide = research.wide(df, "ret")
        assert list(wide.columns) == ["ES", "HO"] and wide.shape == (3, 2)

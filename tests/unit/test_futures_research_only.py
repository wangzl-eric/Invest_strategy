"""UP-6 F6 (DX40): research-only futures books — manifest flag, compliance, pool, micros.

* ``futures_roots`` needs ``research_only`` (fail closed), must be in the universe and in
  ``contracts.yaml``; ETF manifests keep their spec hash and their YAML.
* compliance checks futures roots by ``derivative_status``; a passing research-only book
  is labelled RESEARCH_ONLY; the pool never promotes it past candidate.
* the micros replay trades MES for ES at the micro multiplier off the full-size chain,
  in whole contracts, and labels days held before the micro's launch hypothetical.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError

from alpha_research.backtests.native.futures import MICRO_LAUNCH, micros_replay
from alpha_research.backtests.strategies.manifest import StrategyManifest
from alpha_research.quant_data.futures.continuous import ContinuousSeries
from alpha_research.review.ledger import manifest_spec_hash
from core.universe import TradableRegistry, derivative_status

pytestmark = pytest.mark.unit


def _payload(**over):
    p = {
        "strategy_id": "fut_trend_test",
        "name": "Futures trend (test)",
        "track": "etf_rotation",
        "universe": ["ES", "CL", "SPY"],
        "entrypoint": "alpha_research.backtests.runners.sector_rotation:build_weights",
    }
    p.update(over)
    return p


class TestManifest:
    def test_futures_need_research_only(self):
        with pytest.raises(ValidationError, match="research_only"):
            StrategyManifest.model_validate(_payload(futures_roots=["ES", "CL"]))

    def test_roots_must_be_in_universe_and_contracts(self):
        with pytest.raises(ValidationError, match="in the universe"):
            StrategyManifest.model_validate(
                _payload(futures_roots=["NG"], research_only=True)
            )
        with pytest.raises(ValidationError, match="contracts.yaml"):
            StrategyManifest.model_validate(
                _payload(futures_roots=["SPY"], research_only=True)
            )

    def test_valid_research_book(self):
        m = StrategyManifest.model_validate(
            _payload(futures_roots=["ES", "CL"], research_only=True)
        )
        assert m.research_only and m.futures_roots == ["ES", "CL"]
        assert "futures_roots" in m.to_yaml() and "research_only" in m.to_yaml()

    def test_etf_manifest_hash_and_yaml_unchanged(self):
        plain = StrategyManifest.model_validate(_payload(universe=["SPY", "TLT"]))
        flagged = StrategyManifest.model_validate(
            _payload(universe=["SPY", "TLT"], research_only=True)
        )
        assert manifest_spec_hash(plain) == manifest_spec_hash(flagged)  # metadata
        assert "futures_roots" not in plain.to_yaml()
        assert "research_only" not in plain.to_yaml()
        fut = StrategyManifest.model_validate(
            _payload(futures_roots=["ES"], research_only=True)
        )
        etf_same_universe = StrategyManifest.model_validate(_payload())
        assert manifest_spec_hash(fut) != manifest_spec_hash(etf_same_universe)


class TestCompliance:
    def _gate(self, manifest, cols):
        from alpha_research.review.pipeline import _apply_compliance

        w = pd.DataFrame(0.2, pd.bdate_range("2020-01-01", periods=3), cols)
        return _apply_compliance(
            {"verdict": "PASS"}, w, TradableRegistry.allow_all(), manifest
        )

    def test_statuses(self):
        assert derivative_status("ES") == "permitted_not_traded"
        assert derivative_status("CL") == "signal_only"
        assert derivative_status("HO") == "signal_only"

    def test_research_only_label(self):
        m = StrategyManifest.model_validate(
            _payload(futures_roots=["ES", "CL"], research_only=True)
        )
        g = self._gate(m, ["ES", "CL", "SPY"])
        assert g["verdict"] == "RESEARCH_ONLY" and g["gate_verdict"] == "PASS"
        assert g["compliance"]["futures"] == {
            "ES": "permitted_not_traded",
            "CL": "signal_only",
        }

    def test_failing_book_keeps_its_verdict(self):
        from alpha_research.review.pipeline import _apply_compliance

        m = StrategyManifest.model_validate(
            _payload(futures_roots=["ES"], research_only=True)
        )
        w = pd.DataFrame(0.2, pd.bdate_range("2020-01-01", periods=3), ["ES"])
        g = _apply_compliance({"verdict": "REVISE"}, w, TradableRegistry.allow_all(), m)
        assert g["verdict"] == "REVISE"

    def test_root_without_status_is_not_tradable(self, monkeypatch):
        import core.universe as universe

        m = StrategyManifest.model_validate(
            _payload(futures_roots=["ES", "CL"], research_only=True)
        )
        monkeypatch.delitem(universe.DERIVATIVE_STATUS, "CL")
        g = self._gate(m, ["ES", "CL"])
        assert g["verdict"] == "NON_TRADABLE"
        assert "CL" in g["compliance"]["not_tradable"]


@pytest.mark.compliance
class TestPoolRefusal:
    def test_research_only_never_leaves_candidate(self, tmp_path):
        from alpha_research.pool.registry import TransitionError, _assert_tradable

        m = StrategyManifest.model_validate(
            _payload(futures_roots=["ES"], research_only=True)
        )
        path = m.save(tmp_path / "manifest.yaml")
        entry = SimpleNamespace(strategy_id=m.strategy_id, manifest_path=str(path))
        with pytest.raises(TransitionError, match="research-only"):
            _assert_tradable(entry, TradableRegistry.allow_all())

    def test_etf_book_still_promotable(self, tmp_path):
        from alpha_research.pool.registry import _assert_tradable

        m = StrategyManifest.model_validate(_payload(universe=["SPY", "TLT"]))
        path = m.save(tmp_path / "manifest.yaml")
        entry = SimpleNamespace(strategy_id=m.strategy_id, manifest_path=str(path))
        _assert_tradable(entry, TradableRegistry.allow_all())  # no raise


def _series(root, idx, start, seed):
    rng = np.random.default_rng(seed)
    px = start * np.exp(np.cumsum(rng.normal(0, 0.01, len(idx))))
    s = pd.DataFrame({"unadjusted": px, "contract": f"{root}X"}, idx)
    rolls = pd.DataFrame(
        {
            "date": [idx[0]],
            "from_contract": [None],
            "to_contract": [f"{root}X"],
            "from_settle": [np.nan],
            "to_settle": [px[0]],
            "reason": ["start"],
        }
    )
    return ContinuousSeries(root=root, series=s, rolls=rolls)


class TestMicrosReplay:
    def test_mes_off_the_es_chain(self):
        idx = pd.bdate_range("2019-04-01", periods=80)
        series = {"ES": _series("ES", idx, 2800.0, 1), "NG": _series("NG", idx, 2.5, 2)}
        w = pd.DataFrame({"ES": 0.6, "NG": -0.3}, idx)
        out = micros_replay(w, series, capital=100_000)
        assert out["traded"] == {"ES": "MES", "NG": "NG"}
        eng = out["engine"]
        first = next(t for t in eng.broker.trades if t.symbol == "MES")
        s1 = series["ES"].series["unadjusted"].iloc[1]  # filled at settle t+1
        assert first.multiplier == 5.0
        assert first.quantity == np.trunc(0.6 * 100_000 / (s1 * 5))
        assert all(float(t.quantity).is_integer() for t in eng.broker.trades)
        # NG at $100k: one contract is ~$25k notional, so -0.3 rounds to -1
        assert out["granularity"]["symbols"]["NG"]["max_abs_contracts"] == 1.0

    def test_hypothetical_before_launch(self):
        idx = pd.bdate_range("2019-04-01", periods=80)
        w = pd.DataFrame({"ES": 0.5}, idx)
        out = micros_replay(w, {"ES": _series("ES", idx, 2800.0, 3)})
        hyp = out["hypothetical"]
        launch = pd.Timestamp(MICRO_LAUNCH["MES"])
        assert hyp["days"] > 0 and hyp["label"].startswith("hypothetical")
        assert pd.Timestamp(hyp["first_real_day"]) >= launch
        assert not hyp["mask"][hyp["mask"].index >= launch].any()

    def test_unconfirmed_launch_is_hypothetical_throughout(self):
        idx = pd.bdate_range("2023-01-02", periods=40)
        w = pd.DataFrame({"SI": 0.4}, idx)
        out = micros_replay(w, {"SI": _series("SI", idx, 23.0, 4)})
        assert out["traded"] == {"SI": "SIL"} and MICRO_LAUNCH["SIL"] is None
        held = out["result"].positions["SIL"].ne(0)
        assert out["hypothetical"]["mask"][held].all()

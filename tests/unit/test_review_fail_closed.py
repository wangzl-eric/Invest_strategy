"""WP-0.3: config-driven gates, KILL verdict, fail-closed ledger, iteration cap."""

from pathlib import Path

import pytest
import yaml

from alpha_research.factory.config import FactoryConfigError, _load, load_factory_config
from alpha_research.pool.registry import PoolRegistry
from alpha_research.review.ledger import TrialLedger
from alpha_research.review.pipeline import (
    IterationCapError,
    _evaluate_gates,
    run_review,
)
from tests.unit.test_review_pipeline import (
    _macro_loader,
    _make_manifest,
    _price_loader_factory,
)

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def _clear_config_cache():
    _load.cache_clear()
    yield
    _load.cache_clear()


def _battery(psr=0.99, dsr=0.99, oos=1.0):
    return {
        "psr": psr,
        "dsr": dsr,
        "n_days": 3000,
        "min_backtest_length_days": 500,
        "minbtl_satisfied": True,
        "walkforward_oos_sharpe_mean": oos,
    }


COSTS = [
    {"cost_multiplier": 1.0, "sharpe_ratio": 1.0},
    {"cost_multiplier": 2.0, "sharpe_ratio": 0.9},
    {"cost_multiplier": 3.0, "sharpe_ratio": 0.8},
]
GOOD = {"sharpe_ratio": 1.0, "max_drawdown": -0.12}


class TestFactoryConfig:
    def test_repo_config_is_v2_and_complete(self):
        cfg = load_factory_config()
        assert cfg.version >= 2
        assert cfg.min_dsr("documented") < cfg.min_dsr("novel")
        assert cfg.iteration_cap() >= 1 and cfg.embargo_months() > 0

    def test_v1_config_rejected(self, tmp_path):
        p = tmp_path / "c.yaml"
        p.write_text(yaml.safe_dump({"version": 1}))
        with pytest.raises(FactoryConfigError, match="version"):
            load_factory_config(p)

    def test_missing_key_rejected(self, tmp_path):
        raw = yaml.safe_load(Path(_repo_cfg()).read_text())
        del raw["gates"]["kill_thresholds"]
        p = tmp_path / "c.yaml"
        p.write_text(yaml.safe_dump(raw))
        with pytest.raises(FactoryConfigError, match="kill_thresholds"):
            load_factory_config(p)

    def test_manifest_can_tighten_not_loosen(self):
        cfg = load_factory_config()
        loose = _make_manifest(promotion_rules={"min_psr": 0.5, "min_dsr": 0.1})
        tight = _make_manifest(promotion_rules={"min_psr": 0.99, "min_dsr": 0.99})
        assert cfg.effective_gates(loose.promotion_rules)["min_psr"] == cfg.min_psr()
        assert cfg.effective_gates(loose.promotion_rules)["min_dsr"] == cfg.min_dsr(
            "novel"
        )
        assert cfg.effective_gates(tight.promotion_rules)["min_psr"] == 0.99


def _repo_cfg():
    from alpha_research.factory.config import CONFIG_PATH

    return CONFIG_PATH


class TestGatesAndKill:
    def test_pass_when_all_good(self):
        r = _evaluate_gates(_make_manifest(), _battery(), COSTS, {}, metrics=GOOD)
        assert r["verdict"] == "PASS" and not any(
            k["breached"] for k in r["kills"].values()
        )

    def test_low_standalone_sharpe_kills(self):
        r = _evaluate_gates(
            _make_manifest(),
            _battery(),
            COSTS,
            {},
            metrics={**GOOD, "sharpe_ratio": 0.2},
        )
        assert r["verdict"] == "KILL" and r["kills"]["standalone_sharpe"]["breached"]

    def test_deep_drawdown_kills(self):
        r = _evaluate_gates(
            _make_manifest(),
            _battery(),
            COSTS,
            {},
            metrics={**GOOD, "max_drawdown": -0.45},
        )
        assert r["verdict"] == "KILL"

    def test_negative_sharpe_at_3x_costs_kills(self):
        costs = COSTS[:2] + [{"cost_multiplier": 3.0, "sharpe_ratio": -0.1}]
        r = _evaluate_gates(_make_manifest(), _battery(), costs, {}, metrics=GOOD)
        assert r["verdict"] == "KILL"

    def test_is_oos_ratio_kills(self):
        r = _evaluate_gates(
            _make_manifest(), _battery(oos=0.3), COSTS, {}, metrics=GOOD
        )
        assert r["kills"]["is_oos_ratio"]["breached"] and r["verdict"] == "KILL"

    def test_failed_gate_without_kill_is_revise(self):
        r = _evaluate_gates(
            _make_manifest(), _battery(dsr=0.5), COSTS, {}, metrics=GOOD
        )
        assert r["verdict"] == "REVISE"

    def test_evidence_tier_selects_dsr_gate(self):
        battery = _battery(dsr=0.85)
        novel = _evaluate_gates(_make_manifest(), battery, COSTS, {}, metrics=GOOD)
        documented = _evaluate_gates(
            _make_manifest(evidence_tier="documented"), battery, COSTS, {}, metrics=GOOD
        )
        assert not novel["gates"]["dsr"]["passed"]
        assert documented["gates"]["dsr"]["passed"]


def _kwargs(tmp_path, pool, **extra):
    return dict(
        output_dir=str(tmp_path / "runs"),
        price_loader=_price_loader_factory(),
        macro_loader=_macro_loader,
        pool=pool,
        tearsheet=False,
        **extra,
    )


class _BrokenPlan(TrialLedger):
    def plan_trial(self, *a, **k):
        raise RuntimeError("db locked")


class _BrokenWrite(TrialLedger):
    def record(self, **k):
        raise RuntimeError("disk full")


class TestFailClosedLedger:
    def test_unavailable_ledger_is_provisional(self, tmp_path, test_db):
        pool = PoolRegistry(session=test_db)
        r = run_review(
            _make_manifest(), **_kwargs(tmp_path, pool, ledger=_BrokenPlan(test_db))
        )
        assert r["verdict"] == "PROVISIONAL"
        assert pool.list_entries().empty
        assert (
            "trial ledger unavailable"
            in Path(r["artifacts"]["run_dir"], "verdict.md").read_text()
        )

    def test_failed_ledger_write_is_provisional(self, tmp_path, test_db):
        pool = PoolRegistry(session=test_db)
        r = run_review(
            _make_manifest(), **_kwargs(tmp_path, pool, ledger=_BrokenWrite(test_db))
        )
        assert r["verdict"] == "PROVISIONAL"
        assert pool.list_entries().empty
        gates = yaml.safe_load(
            Path(r["artifacts"]["run_dir"], "gates.json").read_text()
        )
        assert gates["verdict"] == "PROVISIONAL"

    def test_ledger_off_is_provisional(self, tmp_path, test_db):
        pool = PoolRegistry(session=test_db)
        r = run_review(_make_manifest(), **_kwargs(tmp_path, pool, use_ledger=False))
        assert r["verdict"] == "PROVISIONAL"


class TestIterationCap:
    def test_cap_blocks_then_override_is_recorded(self, tmp_path, test_db):
        pool = PoolRegistry(session=test_db)
        cap = load_factory_config().iteration_cap()
        for _ in range(cap):
            run_review(_make_manifest(), **_kwargs(tmp_path, pool))
        with pytest.raises(IterationCapError, match="formal runs"):
            run_review(_make_manifest(), **_kwargs(tmp_path, pool))
        r = run_review(
            _make_manifest(),
            **_kwargs(tmp_path, pool, over_cap_reason="owner: data fix rerun"),
        )
        ledger_json = Path(r["artifacts"]["run_dir"], "trial_ledger.json").read_text()
        assert "owner: data fix rerun" in ledger_json

    def test_new_spec_version_resets_cap(self, tmp_path, test_db):
        pool = PoolRegistry(session=test_db)
        cap = load_factory_config().iteration_cap()
        for _ in range(cap):
            run_review(_make_manifest(), **_kwargs(tmp_path, pool))
        changed = _make_manifest(params={**_make_manifest().params, "mom_lookback": 90})
        r = run_review(changed, **_kwargs(tmp_path, pool))
        assert r["trial"]["version"] == 2

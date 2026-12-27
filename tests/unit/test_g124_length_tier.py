"""G124 (owner decision DX131): the minimum-backtest-length gate follows the evidence tier.

Review rule set 4 reads the gate at the tier's own DSR level (documented 0.80, novel 0.95).
Sets 1 and 2 read it at 0.95 for every tier and must go on giving every recorded verdict.
"""

from __future__ import annotations

import dataclasses

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_research.backtests.reporting.report import min_length_at
from alpha_research.backtests.stats.minimum_backtest import minimum_backtest_length
from alpha_research.factory import config as factory_config_module
from alpha_research.factory.config import FactoryConfigError, ReviewRules
from alpha_research.pool.registry import PoolRegistry
from alpha_research.research_pack import review_pack
from alpha_research.review.main_table import multiple_testing_line
from alpha_research.review.pipeline import (
    evaluate_gates,
    require_current_review_rules,
    stats_battery,
)
from tests.conftest import LIVE_FACTORY_CONFIG_PATH
from tests.unit.test_review_fail_closed import COSTS
from tests.unit.test_review_pipeline import _make_manifest, _price_loader_factory
from tests.unit.test_up26_gate_rules import _review_for_replay

pytestmark = pytest.mark.unit

DAYS = 4921  # the sessions of the recorded base book, 2006 to 2025


@pytest.mark.parametrize(
    "sharpe, trials, at_95, at_80",
    [(0.5, 1, 2729, 715), (0.7, 13, 6411, 3825), (1.0, 13, 3143, 1875)],
)
def test_known_lengths(sharpe, trials, at_95, at_80):
    """Worked out by hand: ((best of N + z) / daily Sharpe)^2, z = 1.6449 and 0.8416.

    The best of 13 tries is 1.8848 in the repo's approximation, of one try 0.
    """
    assert minimum_backtest_length(sharpe, trials) == at_95  # the formula's default
    assert minimum_backtest_length(sharpe, trials, confidence=0.95) == at_95
    assert minimum_backtest_length(sharpe, trials, confidence=0.80) == at_80


def _judge(sharpe, tier, rules, config):
    """Battery and gates of normal days whose measured annual Sharpe is exactly ``sharpe``."""
    x = np.random.default_rng(7).standard_normal(DAYS)
    x = (x - x.mean()) / x.std(ddof=1) + sharpe / np.sqrt(252)
    returns = pd.Series(0.006 * x, index=pd.bdate_range("2006-01-02", periods=DAYS))
    manifest = _make_manifest(n_trials=13, evidence_tier=tier, gate_rules=rules)
    battery = stats_battery(returns, manifest, sharpe, config=config)
    gates = evaluate_gates(
        manifest,
        battery,
        COSTS,
        {},
        metrics={"sharpe_ratio": sharpe, "max_drawdown": -0.10},
        config=config,
    )
    return battery, gates


def _failed(gates):
    return [k for k, g in gates["gates"].items() if not g["passed"]]


def test_set_4_reads_the_length_at_the_tiers_level(live_factory_config):
    """4,921 days and 13 trials: a documented book needs a Sharpe of 0.62, a novel one 0.80."""
    cfg = live_factory_config
    battery, gates = _judge(0.70, "documented", 4, cfg)
    assert battery["min_backtest_length_confidence"] == 0.80
    assert gates["gates"]["minbtl"] == {
        "value": DAYS,
        "threshold": 3825,
        "passed": True,
        "confidence": 0.80,
        "evidence_tier": "documented",
    }
    assert _failed(gates) == [] and gates["verdict"] == "PASS"

    battery, gates = _judge(0.70, "novel", 4, cfg)  # a novel idea is judged as before
    assert battery["min_backtest_length_confidence"] == 0.95
    assert gates["gates"]["minbtl"]["threshold"] == 6411
    assert _failed(gates) == ["dsr", "minbtl"] and gates["verdict"] == "REVISE"

    _, gates = _judge(0.60, "documented", 4, cfg)  # still a gate, not a formality
    assert _failed(gates) == ["dsr", "minbtl"]


@pytest.mark.parametrize("rules", [1, 2])
def test_sets_1_and_2_answer_as_they_did(rules, live_factory_config):
    """The numbers main gave before G124 (af89d6bb), and not one more key in the files."""
    for tier, failed in (("documented", ["minbtl"]), ("novel", ["dsr", "minbtl"])):
        battery, gates = _judge(0.70, tier, rules, live_factory_config)
        assert battery["min_backtest_length_days"] == 6411
        assert "min_backtest_length_confidence" not in battery
        assert gates["gates"]["minbtl"] == {
            "value": DAYS,
            "threshold": 6411,
            "passed": False,
        }
        assert battery["dsr"] == pytest.approx(0.886571, abs=1e-6)
        assert _failed(gates) == failed and gates["verdict"] == "REVISE"


def test_set_4_is_set_2_and_one_change(live_factory_config):
    cfg = live_factory_config
    assert cfg.review_rules(4) == dataclasses.replace(
        cfg.review_rules(2), version=4, min_length_confidence="evidence_tier"
    )
    # the two levels the owner approved, read from the gate table and kept nowhere else
    assert (cfg.min_dsr("documented"), cfg.min_dsr("novel")) == (0.80, 0.95)


def test_a_new_manifest_declares_set_5(live_factory_config):
    new = _make_manifest(gate_rules=5, universe_rules=2)  # G184, G300
    require_current_review_rules(new, live_factory_config, is_new_spec=True)
    for version in (2, 4):
        old = _make_manifest(gate_rules=version, universe_rules=2)
        with pytest.raises(ValueError, match="set `gate_rules: 5` in the manifest"):
            require_current_review_rules(old, live_factory_config, is_new_spec=True)
        # a spec first reviewed under an earlier set finishes under it
        require_current_review_rules(old, live_factory_config, is_new_spec=False)


def test_an_unknown_confidence_rule_is_refused():
    with pytest.raises(FactoryConfigError, match="min_length_confidence must be one"):
        ReviewRules(version=5, min_length_confidence="0.80")


@pytest.mark.parametrize("version", [4, 5])
def test_a_review_reading_length_by_tier_is_saved_and_replays_the_same(
    tmp_path, test_db, record_under_live_rule_sets, monkeypatch, version
):
    # a new review declares the current set (5, G300), so set 4 is recorded under the
    # repo's config as it was until then: the same file with review set 4 as current
    raw = yaml.safe_load(LIVE_FACTORY_CONFIG_PATH.read_text())
    raw["gate_rules"]["review"]["current"] = version
    config_path = tmp_path / "factory_config.yaml"
    config_path.write_text(yaml.safe_dump(raw, sort_keys=False))
    monkeypatch.setattr(factory_config_module, "CONFIG_PATH", config_path)
    # the helper's market crashes; the length needs a book with a positive Sharpe
    monkeypatch.setattr(
        "tests.unit.test_up26_gate_rules._crash_loader", _price_loader_factory
    )
    _, run, gates = _review_for_replay(
        _make_manifest(
            gate_rules=version, evidence_tier="documented", universe_rules=2
        ),
        tmp_path,
        PoolRegistry(session=test_db),
        monkeypatch,
    )
    gate = gates["gates"]["minbtl"]
    assert (gate["confidence"], gate["evidence_tier"]) == (0.80, "documented")
    replay = review_pack.replay_review(run.name)
    sharpe = replay.primary.metrics["sharpe_ratio"]
    assert sharpe > 0  # else the length is the "no edge" constant
    trials = replay.battery["n_trials_effective"]
    assert gate["threshold"] == minimum_backtest_length(sharpe, trials, confidence=0.80)
    assert review_pack.verify_review(replay) == []
    assert (
        f"{gate['threshold']} (at 80% confidence)" in (run / "verdict.md").read_text()
    )


def test_reports_name_the_confidence_only_when_the_set_reads_it_by_tier():
    battery = {"min_backtest_length_days": 3825, "n_days": DAYS}
    assert min_length_at(battery) == ""
    assert "MinBTL 3825 days vs 4921" in multiple_testing_line(battery)
    battery["min_backtest_length_confidence"] = 0.80
    assert "MinBTL 3825 days at 80% confidence vs 4921" in multiple_testing_line(
        battery
    )

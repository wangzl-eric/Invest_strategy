"""UP-26 (DX50): versioned rule sets — set 1 unchanged, later sets behind factory_config.

Three settings are built behind ``gate_rules``: (1) a time-series baseline judged by
spanning alpha alone, with its own p ceiling, (2) the Newey-West lag from the IC's own
persistence plus the non-overlapping t as a second condition, (5) the drawdown kill of a
long-only book judged against a reference. A spec declares its rule set and keeps it for
life. Rule set 1 must stay exactly what it was: same output keys, same hashes, same
verdicts — every recorded run replays against it.

The tests run under a copy of the repo's config whose current rule sets are set 1
(``tests/conftest.py``); a test of a later set builds its own config.
"""

from __future__ import annotations

import contextlib
import copy
import dataclasses
import io
import json
import re
from pathlib import Path

import nbformat
import numpy as np
import pandas as pd
import pytest
import yaml

import alpha_research.backtests.run_manager as run_manager
import alpha_research.factory.config as fc
from alpha_research.backtests.strategies.manifest import StrategyManifest
from alpha_research.factory.config import (
    REVIEW_RULES_V1,
    SCREEN_RULES_V1,
    BookRule,
    FactoryConfigError,
    ReviewRules,
    ScreenRules,
    _load,
    load_factory_config,
)
from alpha_research.planted import gate_calibration as G
from alpha_research.planted import harness as H
from alpha_research.planted import study as planted_study
from alpha_research.planted.market import MarketModel, sim_dates
from alpha_research.planted.plant import calibrate, plant
from alpha_research.pool.registry import PoolRegistry
from alpha_research.research_pack import notebook as nbk
from alpha_research.research_pack import review_pack
from alpha_research.research_pack.check import check_screen
from alpha_research.research_pack.report import screen_report
from alpha_research.research_pack.stages import StageStore
from alpha_research.review import pipeline as review_pipeline
from alpha_research.review.drawdown import (
    drawdown_curves,
    drawdown_input,
    is_long_only,
    relative_drawdown_kill,
)
from alpha_research.review.ledger import manifest_spec_hash
from alpha_research.review.pipeline import (
    _evaluate_gates,
    _kill_checks,
    drawdown_rule_lines,
    require_current_review_rules,
    run_review,
)
from alpha_research.signals import evaluate as signal_evaluate
from alpha_research.signals.evaluate import (
    andrews_lag,
    evaluate,
    hac_mean_test,
    ic_lag,
    ic_summary,
    screen_rules_for,
)
from alpha_research.signals.ledger import SignalLedger
from alpha_research.signals.registry import compute_scores
from alpha_research.signals.screen import (
    embargo_cutoff,
    require_current_rules,
    screen,
    screen_checks,
)
from alpha_research.signals.spec import SignalManifest, load_signal_manifest
from alpha_research.signals.store import SIGNAL_RUNS_ENV, run_dir
from tests.unit.signal_fixtures import TICKERS, cleared, market
from tests.unit.test_review_fail_closed import COSTS, GOOD, _battery, _BrokenPlan
from tests.unit.test_review_pipeline import _macro_loader, _make_manifest

pytestmark = pytest.mark.unit

CLOCK = "2013-12-31"  # inside the synthetic market, long before the embargo

# Hashes of the two fixture specs under the code before UP-26 (computed on main at
# 5323cf4): a spec that declares no rule set must keep its hash for ever.
SIGNAL_HASH_BEFORE_UP26 = (
    "31e75c3d4c18ad257cc90781c235929e2d2f7962c0430703f194db90d6150168"
)
STRATEGY_HASH_BEFORE_UP26 = (
    "aa8b6ba6a314733630dbd04774cf167cd3890b9091e706029550ae8a2e570a66"
)

# Every rule set factory_config.yaml defines beyond set 1, field by field as the dataclass
# reads it (see test_a_rule_set_in_the_repo_config_is_frozen). Set 2 holds the values the
# owner confirmed on 2026-12-01 (DX51): never edit a pinned set, add the next number.
PINNED_SCREEN_SETS: dict = {
    2: {
        "time_series_baseline_rule": "spanning_joint",
        "time_series_spanning_min_tstat": 1.645,
        "time_series_bh_adjusted_p_max": None,  # quick_screen.bh_adjusted_p_max applies
        "ic_tstat_method": "newey_west_andrews",
        "nonoverlap_tstat_min": 1.282,
    }
}
PINNED_SCREEN_SETS[3] = {  # UP-29, owner decision DX95 (2026-12-07)
    **PINNED_SCREEN_SETS[2],
    "no_trade_band": 0.25,
    "cost_model": "etf_measured",
    "cost_floor_bps": 2.0,
    "cost_missing_bps": 5.0,
    "cost_stress_multiple": 2.0,
}
PINNED_REVIEW_SETS: dict = {
    2: {
        "drawdown_rule": "relative_long_only",
        "drawdown_reference": "benchmark",
        "max_excess_drawdown": -0.10,
    }
}
PINNED_REVIEW_SETS[
    3
] = {  # G108, owner decision DX117 (2026-12-12): a base book, rule A
    **PINNED_REVIEW_SETS[2],
    "applies_to": "base_book",
    "reported_only": ("dsr", "minbtl"),
    "book_rule": BookRule(
        reference={"SPY": 0.60, "IEF": 0.40},
        sharpe_shortfall_max_se=1.0,
        drawdown_excess_max=0.0,
        worst_month_share=0.10,
        worst_month_return_min=0.0,
        worst_month_return="total",
        spy_beta_max=0.30,
        spy_beta_at="as_run",
    ),
}
# The set a new screen spec / a new review spec must declare. Moving it is the owner's.
PINNED_CURRENT = {"screen": 3, "review": 2}  # screen 3: DX95 (2026-12-07)
PINNED_CURRENT_BASE_BOOK = 3  # what a new base book declares (DX117)

SCREEN_SET_2 = {
    "time_series_baseline_rule": "spanning_only",
    "time_series_spanning_min_tstat": 1.0,
    "time_series_bh_adjusted_p_max": 0.025,
    "ic_tstat_method": "newey_west_andrews",
    "nonoverlap_tstat_min": 1.0,
}
REVIEW_SET_2 = {
    "max_drawdown": {
        "rule": "relative_long_only",
        "reference": "equal_weight_baseline",
        "max_excess_drawdown": -0.10,
    }
}
RULES = {
    "screen": {"current": 2, "sets": {2: SCREEN_SET_2}},
    "review": {"current": 2, "sets": {2: REVIEW_SET_2}},
}


@pytest.fixture(autouse=True)
def _clear_config_cache():
    _load.cache_clear()
    yield
    _load.cache_clear()


def _config_file(tmp_path_factory, block=RULES) -> Path:
    """The repo's gate table with ``block`` as its ``gate_rules`` (None: no block).

    Each call writes its own file: the loader caches a config by its path.
    """
    raw = yaml.safe_load(Path(fc.CONFIG_PATH).read_text())
    raw.pop("gate_rules", None)
    if block is not None:
        raw["gate_rules"] = block
    path = tmp_path_factory.mktemp("factory_config") / "factory_config.yaml"
    path.write_text(yaml.safe_dump(raw))
    return path


@pytest.fixture
def cfg1(tmp_path_factory):
    """A config with no ``gate_rules`` block: rule set 1."""
    return load_factory_config(_config_file(tmp_path_factory, None))


@pytest.fixture
def cfg2(tmp_path_factory):
    """A config whose current screen and review rule set is 2."""
    return load_factory_config(_config_file(tmp_path_factory))


JOINT_RULES = {
    "screen": {
        "current": 2,
        "sets": {
            2: {
                **SCREEN_SET_2,
                "time_series_baseline_rule": "spanning_joint",
                "time_series_spanning_min_tstat": 1.645,
            }
        },
    },
    "review": {"current": 2, "sets": {2: REVIEW_SET_2}},
}


@pytest.fixture
def cfg_joint(tmp_path_factory):
    """Set 2 with the time-series baselines judged on the alpha against them together."""
    return load_factory_config(_config_file(tmp_path_factory, JOINT_RULES))


@pytest.fixture
def config_at_set_2(tmp_path_factory, monkeypatch):
    """The repo's config has moved on: every code path now reads set 2 as current."""
    path = _config_file(tmp_path_factory)
    monkeypatch.setattr(fc, "CONFIG_PATH", path)
    return load_factory_config()


def _signal(**over) -> SignalManifest:
    return SignalManifest.model_validate(
        {
            "signal_id": "planted",
            "family": "test_family",
            "scope": "cross_sectional",
            "primary_horizon": 21,
            "rebalance_days": 5,
            "signal_fn": "tests.unit.signal_fixtures:planted_signal",
            "inputs": [{"kind": "etf_bars", "ids": TICKERS}],
            "target_universe": TICKERS,
            **over,
        }
    )


def _dump(payload) -> str:
    return json.dumps(payload, sort_keys=True, default=str)


# ---------------------------------------------------------------------------
# The config: set 1 needs none, later sets are read and validated at load
# ---------------------------------------------------------------------------


class TestRuleSetConfig:
    def test_no_block_means_rule_set_1(self, cfg1):
        assert cfg1.screen_rules_version() == 1 and cfg1.review_rules_version() == 1
        assert cfg1.rule_set_versions("screen") == [1]
        assert cfg1.screen_rules() is SCREEN_RULES_V1
        assert cfg1.review_rules() is REVIEW_RULES_V1

    def test_rule_set_1_is_the_rules_before_dx50(self):
        assert SCREEN_RULES_V1 == ScreenRules(
            version=1,
            time_series_baseline_rule="ic_and_spanning",
            time_series_spanning_min_tstat=0.0,
            time_series_bh_adjusted_p_max=None,
            ic_tstat_method="newey_west_lag_h",
            nonoverlap_tstat_min=None,
        )
        assert REVIEW_RULES_V1 == ReviewRules(
            version=1,
            drawdown_rule="absolute",
            drawdown_reference="equal_weight_baseline",
            max_excess_drawdown=None,
        )
        for scope in ("time_series", "cross_sectional"):
            assert SCREEN_RULES_V1.baseline_rule(scope) == "ic_and_spanning"
            assert SCREEN_RULES_V1.spanning_min_tstat(scope) == 0.0
            assert SCREEN_RULES_V1.p_max(scope, 0.067) == 0.067

    def test_the_repo_config_loads_and_set_1_is_always_available(
        self, live_factory_config
    ):
        cfg = live_factory_config
        for version in cfg.rule_set_versions("screen"):
            assert cfg.screen_rules(version).version == version
        for version in cfg.rule_set_versions("review"):
            assert cfg.review_rules(version).version == version
        assert cfg.screen_rules_version() in cfg.rule_set_versions("screen")
        assert cfg.review_rules_version() in cfg.rule_set_versions("review")
        assert cfg.screen_rules(1) is SCREEN_RULES_V1
        assert cfg.review_rules(1) is REVIEW_RULES_V1

    def test_a_rule_set_in_the_repo_config_is_frozen(self, live_factory_config):
        # A spec keeps its rule set for life, so a set must never change once a run is
        # recorded under it. Adding a set means adding it to PINNED_*_SETS in the same
        # PR; changing one that is pinned is a new set with the next number.
        cfg = live_factory_config
        assert cfg.rule_set_versions("screen") == [1] + sorted(PINNED_SCREEN_SETS)
        assert cfg.rule_set_versions("review") == [1] + sorted(PINNED_REVIEW_SETS)
        for version, pinned in PINNED_SCREEN_SETS.items():
            assert cfg.screen_rules(version) == ScreenRules(version=version, **pinned)
        for version, pinned in PINNED_REVIEW_SETS.items():
            assert cfg.review_rules(version) == ReviewRules(version=version, **pinned)

    def test_the_current_rule_set_of_the_repo_config_is_pinned(
        self, live_factory_config
    ):
        # ``current`` decides how every new trial is judged, so it is pinned like a set.
        cfg = live_factory_config
        assert cfg.screen_rules_version() == PINNED_CURRENT["screen"]
        assert cfg.review_rules_version() == PINNED_CURRENT["review"]
        assert cfg.review_rules_version(base_book=True) == PINNED_CURRENT_BASE_BOOK

    def test_rule_set_2_is_what_the_owner_confirmed(self, live_factory_config):
        # DX51 in plain numbers, read the way the screen and the review read them.
        cfg = live_factory_config
        s = cfg.screen_rules(2)
        assert s.baseline_rule("time_series") == "spanning_joint"
        assert s.spanning_min_tstat("time_series") == 1.645
        # a cross-sectional spec keeps the set-1 baseline rule
        assert s.baseline_rule("cross_sectional") == "ic_and_spanning"
        assert s.spanning_min_tstat("cross_sectional") == 0.0
        # the p limit did not move, for either scope
        p_max = cfg.quick_screen_p_max()
        assert p_max == 0.067
        assert (
            s.p_max("time_series", p_max) == s.p_max("cross_sectional", p_max) == 0.067
        )
        assert s.ic_tstat_method == "newey_west_andrews"
        assert s.nonoverlap_tstat_min == 1.282
        r = cfg.review_rules(2)
        assert r.drawdown_rule == "relative_long_only"
        assert r.drawdown_reference == "benchmark"
        assert r.max_excess_drawdown == -0.10
        # the absolute limit the relative rule starts from is the one in force before
        assert cfg.kill_thresholds()["max_drawdown_limit"] == -0.30

    def test_a_later_set_is_read_from_the_config(self, cfg2):
        assert cfg2.screen_rules_version() == 2 and cfg2.review_rules_version() == 2
        s = cfg2.screen_rules(2)
        assert s.version == 2 and s.ic_tstat_method == "newey_west_andrews"
        assert s.nonoverlap_tstat_min == 1.0
        # the baseline rule, its t threshold and the p ceiling are time-series settings
        assert s.baseline_rule("time_series") == "spanning_only"
        assert s.baseline_rule("cross_sectional") == "ic_and_spanning"
        assert s.spanning_min_tstat("time_series") == 1.0
        assert s.spanning_min_tstat("cross_sectional") == 0.0
        assert s.p_max("time_series", 0.067) == 0.025
        assert s.p_max("cross_sectional", 0.067) == 0.067
        r = cfg2.review_rules(2)
        assert (r.drawdown_rule, r.drawdown_reference, r.max_excess_drawdown) == (
            "relative_long_only",
            "equal_weight_baseline",
            -0.10,
        )
        # an earlier spec is still judged as it was
        assert cfg2.screen_rules(1) is SCREEN_RULES_V1
        assert cfg2.review_rules(1) is REVIEW_RULES_V1

    def test_the_joint_baseline_rule_is_a_time_series_setting(self, cfg_joint):
        s = cfg_joint.screen_rules(2)
        assert s.baseline_rule("time_series") == "spanning_joint"
        assert s.baseline_rule("cross_sectional") == "ic_and_spanning"
        assert s.spanning_min_tstat("time_series") == 1.645
        assert s.spanning_min_tstat("cross_sectional") == 0.0

    def test_a_set_that_is_not_defined_is_refused(self, cfg2):
        with pytest.raises(
            FactoryConfigError, match="screen rule set 3 is not defined"
        ):
            cfg2.screen_rules(3)
        with pytest.raises(
            FactoryConfigError, match="review rule set 3 is not defined"
        ):
            cfg2.review_rules(3)

    @pytest.mark.parametrize(
        "block, match",
        [
            (["screen"], "gate_rules must be a mapping"),
            ({"screen": ["current"]}, "gate_rules.screen must be a mapping"),
            ({"screen": {"current": 2}}, "screen rule set 2 is not defined"),
            ({"screen": {"current": "two"}}, "must be a rule set number"),
            ({"screen": {"current": 0}}, "must be a rule set number"),
            ({"screen": {"sets": {1: {}}}}, "cannot be redefined"),
            ({"screen": {"sets": {"two": {}}}}, "is not a rule set number"),
            ({"screen": {"sets": {2: "spanning_only"}}}, "sets.2 must be a mapping"),
            (
                {"screen": {"sets": {2: {"time_series_baseline_rule": "ic_only"}}}},
                "time_series_baseline_rule must be one of",
            ),
            (
                {"screen": {"sets": {2: {"ic_tstat_method": "bartlett_2h"}}}},
                "ic_tstat_method must be one of",
            ),
            (
                {"screen": {"sets": {2: {"bh_adjusted_p_max": 0.05}}}},
                "gate_rules.screen.sets.2",
            ),
            (
                {"screen": {"sets": {2: {"time_series_bh_adjusted_p_max": 1.5}}}},
                r"must be in \(0, 1\)",
            ),
            (
                {"screen": {"sets": {2: {"nonoverlap_tstat_min": "high"}}}},
                "nonoverlap_tstat_min must be a number",
            ),
            (
                {"screen": {"sets": {2: {"time_series_spanning_min_tstat": None}}}},
                "time_series_spanning_min_tstat must be a number",
            ),
            (
                {"review": {"sets": {2: {"max_drawdown": -0.4}}}},
                "max_drawdown must be a mapping",
            ),
            (
                {"review": {"sets": {2: {"max_drawdown": {"rule": "relative"}}}}},
                "max_drawdown.rule must be one of",
            ),
            (
                {
                    "review": {
                        "sets": {2: {"max_drawdown": {"rule": "relative_long_only"}}}
                    }
                },
                "max_excess_drawdown must be in",
            ),
            (
                {
                    "review": {
                        "sets": {
                            2: {
                                "max_drawdown": {
                                    "rule": "relative_long_only",
                                    "max_excess_drawdown": 0.10,
                                }
                            }
                        }
                    }
                },
                "max_excess_drawdown must be in",
            ),
            (
                {
                    "review": {
                        "sets": {
                            2: {
                                "max_drawdown": {
                                    "rule": "relative_long_only",
                                    "reference": "sixty_forty",
                                    "max_excess_drawdown": -0.10,
                                }
                            }
                        }
                    }
                },
                "max_drawdown.reference must be one of",
            ),
            (
                {"review": {"sets": {2: {"max_drawdown": {"limit": -0.4}}}}},
                "gate_rules.review.sets.2.max_drawdown",
            ),
            (
                {"review": {"sets": {2: {"standalone_sharpe_min": 0.1}}}},
                "unknown keys",
            ),
        ],
    )
    def test_a_bad_block_fails_when_the_config_loads(
        self, tmp_path_factory, block, match
    ):
        # every defined set is parsed at load, the current one or not: a typo in a rule
        # set must never surface only when an old run is replayed
        with pytest.raises(FactoryConfigError, match=match):
            load_factory_config(_config_file(tmp_path_factory, block))


# ---------------------------------------------------------------------------
# The spec: rule set 1 leaves every hash and file as it was
# ---------------------------------------------------------------------------


class TestSpecDeclaresItsRuleSet:
    def test_rule_set_1_keeps_the_signal_hash_and_yaml(self):
        m = _signal()
        assert m.gate_rules == 1
        assert m.spec_hash() == SIGNAL_HASH_BEFORE_UP26
        assert _signal(gate_rules=1).spec_hash() == SIGNAL_HASH_BEFORE_UP26
        assert "gate_rules" not in m.to_yaml()

    def test_rule_set_1_keeps_the_strategy_hash_and_yaml(self):
        m = _make_manifest()
        assert m.gate_rules == 1
        assert manifest_spec_hash(m) == STRATEGY_HASH_BEFORE_UP26
        assert (
            manifest_spec_hash(_make_manifest(gate_rules=1))
            == STRATEGY_HASH_BEFORE_UP26
        )
        assert "gate_rules" not in m.to_yaml()

    def test_a_later_rule_set_is_part_of_the_signal_spec(self, tmp_path):
        m = _signal(gate_rules=2)
        assert m.spec_hash() != SIGNAL_HASH_BEFORE_UP26
        assert m.spec_hash() != _signal(gate_rules=3).spec_hash()
        path = tmp_path / "signal.yaml"
        path.write_text(m.to_yaml())
        assert "gate_rules: 2" in path.read_text()
        loaded = load_signal_manifest(path)
        assert loaded.gate_rules == 2 and loaded.spec_hash() == m.spec_hash()

    def test_a_later_rule_set_is_part_of_the_strategy_spec(self):
        m = _make_manifest(gate_rules=2)
        assert manifest_spec_hash(m) != STRATEGY_HASH_BEFORE_UP26
        text = m.to_yaml()
        assert "gate_rules: 2" in text
        loaded = StrategyManifest.model_validate(yaml.safe_load(text))
        assert loaded.gate_rules == 2
        assert manifest_spec_hash(loaded) == manifest_spec_hash(m)

    @pytest.mark.parametrize("bad", [0, -1])
    def test_a_rule_set_number_starts_at_1(self, bad):
        with pytest.raises(ValueError):
            _signal(gate_rules=bad)
        with pytest.raises(ValueError):
            _make_manifest(gate_rules=bad)


# ---------------------------------------------------------------------------
# Setting 2: the Newey-West lag from the IC's own persistence
# ---------------------------------------------------------------------------


def _ar1(rho: float, n: int = 4000, seed: int = 0, mean: float = 0.0) -> np.ndarray:
    e = np.random.default_rng(seed).normal(size=n)
    x = np.empty(n)
    x[0] = e[0]
    for i in range(1, n):
        x[i] = rho * x[i - 1] + e[i]
    return x + mean


class TestIcLag:
    def test_white_noise_keeps_the_floor(self):
        x = np.random.default_rng(0).normal(size=4000)
        assert andrews_lag(x, floor=21) == 21

    def test_a_persistent_series_gets_a_longer_lag(self):
        x = _ar1(0.95)
        e = x - x.mean()
        rho = float(e[1:] @ e[:-1]) / float(e @ e)
        alpha = 4 * rho**2 / (1 - rho**2) ** 2
        expected = int(np.ceil(1.1447 * (alpha * len(x)) ** (1 / 3)))
        assert andrews_lag(x, floor=5) == expected
        assert expected > 5 * 5  # far beyond the label horizon
        assert andrews_lag(x, floor=500) == 500  # never below the floor

    def test_degenerate_inputs_fall_back_to_the_floor(self):
        assert andrews_lag(np.array([1.0, 2.0]), floor=7) == 7
        assert andrews_lag(np.ones(200), floor=7) == 7
        assert andrews_lag(np.array([np.nan] * 50), floor=7) == 7
        # a negatively autocorrelated series needs no more than the floor
        assert andrews_lag(_ar1(-0.8), floor=7) == 7

    def test_a_unit_root_does_not_blow_the_lag_up(self):
        walk = np.cumsum(np.random.default_rng(1).normal(size=4000))
        cap = fc_cap = 0.97
        alpha = 4 * cap**2 / (1 - fc_cap**2) ** 2
        assert andrews_lag(walk, floor=5) == int(
            np.ceil(1.1447 * (alpha * len(walk)) ** (1 / 3))
        )

    def test_ic_lag_follows_the_method(self):
        series = pd.Series(_ar1(0.9, seed=2))
        assert ic_lag(series, 21) == 21
        assert ic_lag(series, 21, "newey_west_lag_h") == 21
        assert ic_lag(series, 21, "newey_west_andrews") == andrews_lag(
            series.to_numpy(), floor=21
        )
        with pytest.raises(ValueError, match="unknown ic_tstat_method"):
            ic_lag(series, 21, "plain")

    def test_ic_summary_under_rule_set_1_has_its_exact_keys(self):
        ic = pd.DataFrame({"ic": _ar1(0.9, seed=3), "rank_ic": _ar1(0.9, seed=4)})
        old = ic_summary(ic, 5)
        assert old == ic_summary(ic, 5, "newey_west_lag_h")
        new = ic_summary(ic, 5, "newey_west_andrews")
        for col in ("ic", "rank_ic"):
            assert "nw_lag" not in old[col]
            assert set(new[col]) - set(old[col]) == {"nw_lag"}
            assert new[col]["nw_lag"] == andrews_lag(ic[col].to_numpy(), floor=5)
            # the mean and the non-overlapping subsample do not depend on the lag
            for key in ("mean", "tstat_nonoverlap", "n_nonoverlap"):
                assert new[col][key] == old[col][key]

    def test_a_longer_lag_shrinks_the_t_of_a_persistent_ic(self):
        ic = pd.DataFrame({c: _ar1(0.97, seed=5, mean=1.5) for c in ("ic", "rank_ic")})
        old = ic_summary(ic, 5)["ic"]
        new = ic_summary(ic, 5, "newey_west_andrews")["ic"]
        assert new["nw_lag"] > 5
        assert 0 < new["tstat"] < old["tstat"]
        assert new["tstat"] == hac_mean_test(ic["ic"], lag=new["nw_lag"])["tstat"]


# ---------------------------------------------------------------------------
# Settings 1 and 2 in the battery
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def weak_market():
    """A weak planted edge: in the time-series scope its IC is below the equal-weight
    baseline's (which earns the market's drift) while its spanning alpha t is near zero.
    """
    b = market(n=900, edge=0.05, seed=3)
    return b, b.curve("carry")


@pytest.fixture(scope="module")
def weak_ts_set_1(weak_market):
    b, scores = weak_market
    return evaluate(_signal(scope="time_series"), b, scores)


class TestBatteryUnderRuleSets:
    def test_a_spec_without_a_rule_set_is_judged_under_set_1(self):
        assert screen_rules_for(_signal()) is SCREEN_RULES_V1
        assert screen_rules_for(_signal(gate_rules=1)) is SCREEN_RULES_V1

    def test_a_later_set_is_read_from_the_repo_config(self, config_at_set_2):
        rules = screen_rules_for(_signal(gate_rules=2))
        assert rules == config_at_set_2.screen_rules(2) and rules.version == 2

    def test_rule_set_1_output_has_its_exact_keys(self, weak_market, weak_ts_set_1):
        out = weak_ts_set_1
        assert "gate_rules" not in out
        assert all(
            set(row) == {"ic_mean", "spanning", "beaten"}
            for row in out["baselines"].values()
        )
        assert "nw_lag" not in out["primary"]
        assert all(
            "nw_lag" not in h[col]
            for h in out["horizons"].values()
            for col in ("ic", "rank_ic")
        )
        b, scores = weak_market
        again = evaluate(_signal(scope="time_series"), b, scores, rules=SCREEN_RULES_V1)
        assert _dump(again) == _dump(out)

    def test_spanning_only_judges_a_time_series_baseline_by_alpha(
        self, weak_market, weak_ts_set_1
    ):
        b, scores = weak_market
        m = _signal(scope="time_series", gate_rules=2)
        # the spanning alpha t is slightly negative here, so -5 is a threshold it clears
        both = evaluate(
            m,
            b,
            scores,
            rules=ScreenRules(version=2, time_series_spanning_min_tstat=-5.0),
        )
        alone = evaluate(
            m,
            b,
            scores,
            rules=ScreenRules(
                version=2,
                time_series_baseline_rule="spanning_only",
                time_series_spanning_min_tstat=-5.0,
            ),
        )
        for name in ("equal_weight", "inverse_vol"):
            # its IC does not beat the baseline's, its book is not spanned at t > -5
            assert both["baselines"][name]["ic_beaten"] is False
            assert both["baselines"][name]["spanning_beaten"] is True
            assert both["baselines"][name]["beaten"] is False  # IC *and* alpha
            assert alone["baselines"][name]["beaten"] is True  # alpha alone
            assert weak_ts_set_1["baselines"][name]["beaten"] is False
        assert both["beats_baselines"] is False and alone["beats_baselines"] is True
        assert alone["gate_rules"] == 2
        # the rule changes how a baseline is judged, never a measured number
        for name, row in alone["baselines"].items():
            assert row["ic_mean"] == weak_ts_set_1["baselines"][name]["ic_mean"]
            assert _dump(row["spanning"]) == _dump(
                weak_ts_set_1["baselines"][name]["spanning"]
            )
        assert alone["primary"] == weak_ts_set_1["primary"]

    def test_the_spanning_threshold_is_what_the_alpha_must_clear(
        self, weak_market, weak_ts_set_1
    ):
        b, scores = weak_market
        t = weak_ts_set_1["baselines"]["equal_weight"]["spanning"]["alpha_tstat"]
        assert -5.0 < t < 0.0  # the premise of the test above
        strict = evaluate(
            _signal(scope="time_series", gate_rules=2),
            b,
            scores,
            rules=ScreenRules(version=2, time_series_baseline_rule="spanning_only"),
        )
        assert strict["baselines"]["equal_weight"]["spanning_beaten"] is False
        assert strict["beats_baselines"] is False

    def test_spanning_joint_reads_one_alpha_against_the_baselines_together(
        self, weak_market, weak_ts_set_1
    ):
        b, scores = weak_market
        m = _signal(scope="time_series", gate_rules=2)
        t = weak_ts_set_1["spanning_vs_baselines"]["alpha_tstat"]

        def run(min_t):
            return evaluate(
                m,
                b,
                scores,
                rules=ScreenRules(
                    version=2,
                    time_series_baseline_rule="spanning_joint",
                    time_series_spanning_min_tstat=min_t,
                ),
            )

        below, above = run(t - 0.01), run(t)  # strictly above the threshold
        assert all(row["beaten"] is True for row in below["baselines"].values())
        assert all(row["beaten"] is False for row in above["baselines"].values())
        assert below["beats_baselines"] is True and above["beats_baselines"] is False
        assert below["baseline_rule"] == {
            "rule": "spanning_joint",
            "spanning_min_tstat": t - 0.01,
        }
        # the single-baseline comparisons are still reported, and no number moved
        for name, row in below["baselines"].items():
            alone = row["spanning"]["alpha_tstat"]
            assert row["spanning_beaten"] is (alone > t - 0.01)
            assert _dump(row["spanning"]) == _dump(
                weak_ts_set_1["baselines"][name]["spanning"]
            )
        assert _dump(below["spanning_vs_baselines"]) == _dump(
            weak_ts_set_1["spanning_vs_baselines"]
        )
        assert below["primary"] == weak_ts_set_1["primary"]
        assert "baseline_rule" not in weak_ts_set_1

    def test_spanning_joint_fails_closed_without_a_regression(
        self, weak_market, monkeypatch
    ):
        from alpha_research.backtests.stats import spanning

        real = spanning.spanning_alpha

        def no_joint(returns, regressors, *a, **k):
            if len(regressors) > 1:
                return {"available": False, "reason": "only 10 overlapping days"}
            return real(returns, regressors, *a, **k)

        monkeypatch.setattr(spanning, "spanning_alpha", no_joint)
        b, scores = weak_market
        out = evaluate(
            _signal(scope="time_series", gate_rules=2),
            b,
            scores,
            rules=ScreenRules(
                version=2,
                time_series_baseline_rule="spanning_joint",
                time_series_spanning_min_tstat=-50.0,
            ),
        )
        assert out["spanning_vs_baselines"]["available"] is False
        assert all(row["beaten"] is False for row in out["baselines"].values())
        assert out["beats_baselines"] is False

    def test_spanning_only_fails_closed_without_a_regression(
        self, weak_market, monkeypatch
    ):
        """Under ``spanning_only`` the alpha is the only evidence: a baseline that holds
        positions but has no spanning regression is not beaten. Where the raw IC is also
        read (rule set 1) a missing regression is skipped, as it always was."""
        from alpha_research.backtests.stats import spanning

        monkeypatch.setattr(
            spanning,
            "spanning_alpha",
            lambda *a, **k: {"available": False, "reason": "only 10 overlapping days"},
        )
        b, scores = weak_market
        m = _signal(scope="time_series", gate_rules=2)
        alone = evaluate(
            m,
            b,
            scores,
            rules=ScreenRules(
                version=2,
                time_series_baseline_rule="spanning_only",
                time_series_spanning_min_tstat=-5.0,
            ),
        )
        assert alone["baselines"]  # the three baselines all hold positions here
        for row in alone["baselines"].values():
            assert row["spanning_beaten"] is False and row["beaten"] is False
        assert alone["beats_baselines"] is False
        both = evaluate(m, b, scores, rules=ScreenRules(version=2))
        old = evaluate(_signal(scope="time_series"), b, scores)
        for name, row in both["baselines"].items():
            assert row["spanning_beaten"] is True
            assert row["beaten"] == row["ic_beaten"] == old["baselines"][name]["beaten"]

    def test_spanning_only_skips_a_baseline_that_holds_nothing(self):
        """A baseline with no position (12-1 momentum on a sample shorter than its
        look-back) is no baseline under either rule: it cannot be beaten or lost to."""
        b = market(n=200, edge=0.05, seed=3)
        scores = b.curve("carry")
        alone = evaluate(
            _signal(scope="time_series", gate_rules=2),
            b,
            scores,
            rules=ScreenRules(
                version=2,
                time_series_baseline_rule="spanning_only",
                time_series_spanning_min_tstat=-50.0,
            ),
        )
        row = alone["baselines"]["momentum_12_1"]
        assert row["spanning"]["available"] is False and row["beaten"] is True
        old = evaluate(_signal(scope="time_series"), b, scores)
        assert old["baselines"]["momentum_12_1"]["beaten"] is True
        # the baselines that do hold positions are still judged on their alpha
        assert alone["baselines"]["equal_weight"]["spanning"]["available"] is True

    def test_the_cross_sectional_scope_keeps_both_conditions(self, weak_market):
        b, scores = weak_market
        old = evaluate(_signal(), b, scores)
        new = evaluate(
            _signal(gate_rules=2),
            b,
            scores,
            rules=ScreenRules(
                version=2,
                time_series_baseline_rule="spanning_only",
                time_series_spanning_min_tstat=-5.0,
                ic_tstat_method="newey_west_andrews",
            ),
        )
        for name, row in new["baselines"].items():
            assert row["beaten"] == (row["ic_beaten"] and row["spanning_beaten"])
            assert row["beaten"] == old["baselines"][name]["beaten"]
        # the time-series threshold of -5 is not applied to a cross-sectional book
        row = new["baselines"]["inverse_vol"]
        assert row["spanning"]["alpha_tstat"] > -5.0
        assert row["spanning_beaten"] is False
        # the lag method applies to both scopes; the IC here is not persistent
        assert new["primary"]["nw_lag"] >= 21
        assert new["primary"]["mean"] == old["primary"]["mean"]


# ---------------------------------------------------------------------------
# The screen's conditions and its refusals
# ---------------------------------------------------------------------------

BATTERY = {
    "primary": {"tstat_nonoverlap": 1.4},
    "baselines": {
        name: {"beaten": True}
        for name in ("equal_weight", "inverse_vol", "momentum_12_1")
    },
    "decay": {"half_life_ge_rebalance": True, "half_life_days": 30.0},
}
FDR = {"available": True, "bh_adjusted_p": 0.04}


@pytest.fixture
def ledger(test_db):
    return SignalLedger(session=test_db)


class TestScreenConditions:
    def test_rule_set_1_gives_its_three_conditions(self, cfg1, cfg2):
        for cfg in (cfg1, cfg2):  # whatever the config's current set is
            checks = screen_checks(_signal(scope="time_series"), BATTERY, FDR, cfg)
            assert set(checks) == {"fdr", "baselines", "half_life"}
            assert checks["fdr"]["threshold"] == cfg.quick_screen_p_max()
            assert checks["fdr"]["passed"] is True

    def test_a_time_series_spec_gets_its_own_p_ceiling(self, cfg2):
        checks = screen_checks(
            _signal(scope="time_series", gate_rules=2), BATTERY, FDR, cfg2
        )
        assert checks["fdr"]["threshold"] == 0.025
        assert checks["fdr"]["passed"] is False  # 0.04 passed under set 1
        strong = screen_checks(
            _signal(scope="time_series", gate_rules=2),
            BATTERY,
            {"available": True, "bh_adjusted_p": 0.025},
            cfg2,
        )
        assert strong["fdr"]["passed"] is True

    def test_a_cross_sectional_spec_keeps_the_p_ceiling(self, cfg2):
        checks = screen_checks(_signal(gate_rules=2), BATTERY, FDR, cfg2)
        assert checks["fdr"]["threshold"] == cfg2.quick_screen_p_max()
        assert checks["fdr"]["passed"] is True

    @pytest.mark.parametrize(
        "t, passed", [(1.4, True), (1.0, True), (0.99, False), (None, False)]
    )
    def test_the_non_overlapping_t_is_a_condition(self, cfg2, t, passed):
        battery = {**BATTERY, "primary": {"tstat_nonoverlap": t}}
        for scope in ("time_series", "cross_sectional"):
            checks = screen_checks(
                _signal(scope=scope, gate_rules=2), battery, FDR, cfg2
            )
            assert checks["nonoverlap"] == {
                "passed": passed,
                "value": t,
                "threshold": 1.0,
            }

    def test_a_new_trial_declares_the_current_rule_set(self, cfg1, cfg2):
        require_current_rules(_signal(), cfg1)
        require_current_rules(_signal(gate_rules=2), cfg2)
        with pytest.raises(ValueError, match="judged under rule set 2"):
            require_current_rules(_signal(), cfg2)
        with pytest.raises(ValueError, match="judged under rule set 1"):
            require_current_rules(_signal(gate_rules=2), cfg1)

    def test_a_recorded_screen_takes_no_other_config(self, ledger, tmp_path, cfg2):
        m = _signal(gate_rules=2)
        with pytest.raises(ValueError, match="dry runs only"):
            screen(
                m,
                clock=CLOCK,
                ledger=ledger,
                root=tmp_path,
                bundle=market(),
                precheck=cleared(m),
                config=cfg2,
            )
        assert ledger.family_summary("test_family").empty

    def test_an_old_spec_is_refused_once_the_config_moved_on(
        self, ledger, tmp_path, config_at_set_2
    ):
        m = _signal()
        with pytest.raises(ValueError, match="set `gate_rules: 2` in the spec"):
            screen(
                m,
                clock=CLOCK,
                ledger=ledger,
                root=tmp_path,
                bundle=market(),
                precheck=cleared(m),
            )
        # refused before anything was spent: no ledger row, no artifact
        assert ledger.family_summary("test_family").empty
        assert not any(tmp_path.iterdir())

    def test_a_dry_run_of_an_old_spec_still_replays_under_set_1(
        self, ledger, tmp_path, config_at_set_2
    ):
        out = screen(
            _signal(),
            clock=CLOCK,
            ledger=ledger,
            root=tmp_path,
            bundle=market(),
            record=False,
            stages=False,
        )
        assert "gate_rules" not in out
        assert set(out["checks"]) == {"fdr", "baselines", "half_life"}
        assert out["checks"]["fdr"]["threshold"] == config_at_set_2.quick_screen_p_max()


class TestScreenEndToEnd:
    def test_rule_set_1_run_is_what_it_was(self, ledger, tmp_path):
        m = _signal()
        out = screen(
            m,
            clock=CLOCK,
            ledger=ledger,
            root=tmp_path,
            bundle=market(),
            precheck=cleared(m),
        )
        assert out["verdict"] == "PASS"
        assert "gate_rules" not in out and "nw_lag" not in out["primary"]
        assert set(out["checks"]) == {"fdr", "baselines", "half_life"}
        assert out["spec_hash"] == SIGNAL_HASH_BEFORE_UP26
        verdict = (tmp_path / "planted" / m.spec_hash() / "verdict.md").read_text()
        assert "Rule set" not in verdict and "Non-overlapping t |" not in verdict
        assert "Baseline rule" not in verdict and "baseline_rule" not in out

    @pytest.mark.parametrize("scope", ["time_series", "cross_sectional"])
    def test_a_recorded_screen_under_rule_set_2(
        self, ledger, tmp_path, config_at_set_2, scope
    ):
        m = _signal(scope=scope, gate_rules=2)
        out = screen(
            m,
            clock=CLOCK,
            ledger=ledger,
            root=tmp_path,
            bundle=market(),
            precheck=cleared(m),
        )
        # a strong planted edge clears every condition of the stricter set
        assert out["verdict"] == "PASS", out["checks"]
        assert out["gate_rules"] == 2
        assert set(out["checks"]) == {"fdr", "baselines", "half_life", "nonoverlap"}
        assert out["checks"]["nonoverlap"]["passed"] is True
        assert out["primary"]["nw_lag"] >= 21
        assert out["checks"]["fdr"]["threshold"] == (
            0.025 if scope == "time_series" else config_at_set_2.quick_screen_p_max()
        )
        assert all(
            {"ic_beaten", "spanning_beaten"} <= set(row)
            for row in out["baselines"].values()
        )
        run = tmp_path / "planted" / m.spec_hash()
        saved = json.loads((run / "signal_eval.json").read_text())
        assert saved["gate_rules"] == 2 and saved["verdict"] == "PASS"
        verdict = (run / "verdict.md").read_text()
        assert "| Non-overlapping t |" in verdict
        assert f"| Rule set | 2 | NW lag {out['primary']['nw_lag']} |" in verdict
        # the report says how this set judged the baselines
        assert out["baseline_rule"] == (
            {"rule": "spanning_only", "spanning_min_tstat": 1.0}
            if scope == "time_series"
            else {"rule": "ic_and_spanning", "spanning_min_tstat": 0.0}
        )
        assert (
            "| Baseline rule | see Baselines | spanning α t > 1 against each baseline | — |"
            if scope == "time_series"
            else "| Baseline rule | see Baselines | IC above each baseline's and "
            "spanning α t > 0 against each | — |"
        ) in verdict
        rows = ledger.family_summary("test_family")
        assert len(rows) == 1 and rows.iloc[0]["verdict"] == "PASS"

    def test_the_report_row_of_the_joint_baseline_rule(self):
        from alpha_research.signals.report import baseline_rule_cells

        r = {
            "baseline_rule": {"rule": "spanning_joint", "spanning_min_tstat": 1.645},
            "spanning_vs_baselines": {"available": True, "alpha_tstat": 2.014},
        }
        assert baseline_rule_cells(r) == [
            "joint spanning α t 2.01",
            "> 1.645 against the baselines together",
        ]
        r["spanning_vs_baselines"] = {"available": False, "reason": "no regressors"}
        assert baseline_rule_cells(r)[0] == "no joint spanning regression"
        assert baseline_rule_cells({}) is None  # rule set 1 has no such row

    def test_a_dry_run_under_a_candidate_config(self, ledger, tmp_path, cfg2):
        # how the planted-signal harness judges a candidate rule set: the repo's config
        # is untouched and nothing is recorded
        out = screen(
            _signal(gate_rules=2),
            clock=CLOCK,
            ledger=ledger,
            root=tmp_path,
            bundle=market(),
            record=False,
            stages=False,
            config=cfg2,
        )
        assert out["verdict"] == "PROVISIONAL" and out["gate_rules"] == 2
        assert "nonoverlap" in out["checks"]
        assert ledger.family_summary("test_family").empty


# ---------------------------------------------------------------------------
# Setting 5: the drawdown kill of a long-only book against a reference
# ---------------------------------------------------------------------------

RULES_REL = ReviewRules(
    version=2,
    drawdown_rule="relative_long_only",
    drawdown_reference="equal_weight_baseline",
    max_excess_drawdown=-0.10,
)
LIMIT = -0.30


def _crash(n: int = 500, seed: int = 0) -> pd.Series:
    """Daily returns of a market that loses about 40 % in forty days."""
    r = np.random.default_rng(seed).normal(0.0004, 0.004, n)
    r[200:240] = -0.0125
    return pd.Series(r, index=pd.bdate_range("2020-01-01", periods=n))


def _long(index) -> pd.DataFrame:
    return pd.DataFrame({"A": 0.5, "B": 0.5}, index=index)


class TestDrawdownAgainstAReference:
    def test_long_only_means_no_negative_target_weight(self):
        idx = pd.bdate_range("2024-01-01", periods=3)
        assert is_long_only(pd.DataFrame({"A": [0.0, 1.0, np.nan]}, idx))
        assert is_long_only(pd.DataFrame({"A": [1.5, 1.0, 0.0]}, idx))  # levered, long
        assert not is_long_only(pd.DataFrame({"A": [1.0, -0.01, 0.0]}, idx))

    def test_the_curves_by_hand(self):
        idx = pd.bdate_range("2024-01-01", periods=4)
        net = pd.Series([0.10, -0.20, -0.10, 0.05], idx)
        ref = pd.Series([0.10, -0.10, -0.05, 0.02], idx)
        c = drawdown_curves(net, ref)
        # the first close is the first peak; the reference is measured from that day
        assert c["drawdown"].tolist() == pytest.approx([0, -0.2, -0.28, -0.244])
        assert c["reference_return"].tolist() == pytest.approx(
            [0, -0.1, -0.145, 0.95 * 0.9 * 1.02 - 1]
        )
        assert c["excess"].tolist() == pytest.approx(
            (c["drawdown"] - c["reference_return"]).tolist()
        )

    def test_the_reference_is_measured_from_the_books_latest_peak(self):
        idx = pd.bdate_range("2024-01-01", periods=5)
        net = pd.Series([0.0, -0.10, 0.20, -0.10, -0.10], idx)  # new peak on day 3
        ref = pd.Series([0.0, -0.30, 0.0, -0.05, -0.05], idx)
        c = drawdown_curves(net, ref)
        # the reference's earlier 30 % loss is before the peak and does not count
        assert c["reference_return"].iloc[-1] == pytest.approx(0.95 * 0.95 - 1)
        assert c["drawdown"].iloc[-1] == pytest.approx(0.9 * 0.9 - 1)

    def test_a_drawdown_the_reference_shares_is_not_a_kill(self):
        market_r = _crash()
        d = drawdown_input(
            _long(market_r.index),
            market_r,
            market_r,
            limit=LIMIT,
            reference_name="equal_weight_baseline",
        )
        assert d["available"] and d["long_only"] and d["max_drawdown"] < LIMIT
        assert d["days_below_limit"] > 0
        assert d["excess_drawdown"] == pytest.approx(0.0, abs=1e-12)
        row = relative_drawdown_kill(d["max_drawdown"], LIMIT, RULES_REL, d)
        assert row["absolute_breached"] is True and row["breached"] is False
        assert row["rule"] == "relative_long_only"

    def test_a_drawdown_the_book_made_itself_is_still_a_kill(self):
        market_r = _crash()
        own = market_r.copy()
        own.iloc[300:320] -= 0.01  # a further loss the reference does not share
        d = drawdown_input(
            _long(own.index),
            own,
            market_r,
            limit=LIMIT,
            reference_name="equal_weight_baseline",
        )
        assert d["excess_drawdown"] < -0.10
        row = relative_drawdown_kill(d["max_drawdown"], LIMIT, RULES_REL, d)
        assert row["breached"] is True and row["absolute_breached"] is True
        assert row["excess_drawdown"] == d["excess_drawdown"]

    def test_a_levered_copy_of_the_reference_is_killed(self):
        market_r = _crash()
        levered = 2.0 * market_r
        d = drawdown_input(
            _long(levered.index),
            levered,
            market_r,
            limit=LIMIT,
            reference_name="equal_weight_baseline",
        )
        row = relative_drawdown_kill(d["max_drawdown"], LIMIT, RULES_REL, d)
        assert d["excess_drawdown"] < -0.10 and row["breached"] is True

    def test_a_book_that_never_reaches_the_limit_is_not_a_kill(self):
        calm = pd.Series(
            np.random.default_rng(2).normal(0.0005, 0.003, 400),
            index=pd.bdate_range("2020-01-01", periods=400),
        )
        d = drawdown_input(
            _long(calm.index),
            calm,
            calm * 0.0,
            limit=LIMIT,
            reference_name="benchmark",
        )
        assert d["max_drawdown"] > LIMIT and d["excess_drawdown"] is None
        row = relative_drawdown_kill(d["max_drawdown"], LIMIT, RULES_REL, d)
        assert row["breached"] is False and row["absolute_breached"] is False

    def test_a_book_with_a_short_keeps_the_absolute_rule(self):
        market_r = _crash()
        weights = _long(market_r.index)
        weights.iloc[10, 0] = -0.05
        d = drawdown_input(
            weights,
            market_r,
            market_r,
            limit=LIMIT,
            reference_name="equal_weight_baseline",
        )
        assert d["available"] is False and "short" in d["reason"]
        row = relative_drawdown_kill(-0.40, LIMIT, RULES_REL, d)
        assert row["rule"] == "absolute" and row["breached"] is True
        assert "short" in row["note"]

    def test_a_missing_reference_keeps_the_absolute_rule(self):
        market_r = _crash()
        w = _long(market_r.index)
        none = drawdown_input(
            w, market_r, None, limit=LIMIT, reference_name="benchmark"
        )
        assert none["available"] is False and "no benchmark returns" in none["reason"]
        half = drawdown_input(
            w,
            market_r,
            market_r.iloc[: len(market_r) // 2],
            limit=LIMIT,
            reference_name="benchmark",
        )
        assert half["available"] is False and half["reference_coverage"] < 0.99
        for d in (none, half, None, {}):
            row = relative_drawdown_kill(-0.40, LIMIT, RULES_REL, d)
            assert row["rule"] == "absolute" and row["breached"] is True
            assert row["note"]

    def test_a_missing_excess_on_a_book_below_the_limit_is_a_kill(self):
        row = relative_drawdown_kill(
            -0.40, LIMIT, RULES_REL, {"available": True, "excess_drawdown": None}
        )
        assert row["breached"] is True

    @pytest.mark.parametrize("seed", range(25))
    def test_the_rule_only_ever_spares(self, seed):
        # whatever the two streams, the relative rule never ends a book the absolute
        # rule would keep
        rng = np.random.default_rng(seed)
        idx = pd.bdate_range("2015-01-01", periods=1500)
        net = pd.Series(rng.standard_t(4, 1500) * rng.uniform(0.004, 0.02), idx)
        ref = pd.Series(rng.standard_t(4, 1500) * rng.uniform(0.004, 0.02), idx)
        d = drawdown_input(
            _long(idx), net, ref, limit=LIMIT, reference_name="benchmark"
        )
        row = relative_drawdown_kill(d["max_drawdown"], LIMIT, RULES_REL, d)
        assert row["absolute_breached"] == (d["max_drawdown"] < LIMIT)
        assert not (row["breached"] and not row["absolute_breached"])
        if row["absolute_breached"]:
            assert row["breached"] == (d["excess_drawdown"] < -0.10)
        else:
            assert d["excess_drawdown"] is None


class TestDrawdownKillInTheGates:
    THR = {"max_drawdown_limit": LIMIT}
    DEEP = {"sharpe_ratio": 1.0, "max_drawdown": -0.40}
    SHARED = {
        "available": True,
        "excess_drawdown": -0.02,
        "reference_max_drawdown": -0.39,
    }
    OWN = {"available": True, "excess_drawdown": -0.25, "reference_max_drawdown": -0.15}

    def test_rule_set_1_row_has_its_exact_keys(self):
        for kw in (
            {},
            {"rules": REVIEW_RULES_V1},
            {"rules": REVIEW_RULES_V1, "drawdown": self.SHARED},
        ):
            row = _kill_checks(self.THR, _battery(), COSTS, self.DEEP, **kw)[
                "max_drawdown"
            ]
            assert row == {"value": -0.40, "threshold": LIMIT, "breached": True}
        assert drawdown_rule_lines(row) == []

    def test_the_relative_rule_spares_a_shared_drawdown(self):
        kills = _kill_checks(
            self.THR,
            _battery(),
            COSTS,
            self.DEEP,
            rules=RULES_REL,
            drawdown=self.SHARED,
        )
        row = kills["max_drawdown"]
        assert row["breached"] is False and row["absolute_breached"] is True
        assert (row["value"], row["threshold"]) == (-0.40, LIMIT)
        assert row["excess_drawdown"] == -0.02 and row["max_excess_drawdown"] == -0.10
        (line,) = [x for x in drawdown_rule_lines(row) if x]
        assert "judged against `equal_weight_baseline`" in line and "-0.020" in line

    def test_the_relative_rule_keeps_the_kill_of_an_own_drawdown(self):
        row = _kill_checks(
            self.THR, _battery(), COSTS, self.DEEP, rules=RULES_REL, drawdown=self.OWN
        )["max_drawdown"]
        assert row["breached"] is True and row["rule"] == "relative_long_only"

    def test_without_the_reference_input_the_absolute_rule_decides(self):
        row = _kill_checks(self.THR, _battery(), COSTS, self.DEEP, rules=RULES_REL)[
            "max_drawdown"
        ]
        assert row["breached"] is True and row["rule"] == "absolute"
        (line,) = [x for x in drawdown_rule_lines(row) if x]
        assert "the absolute rule decided" in line

    def test_a_spec_is_judged_under_the_set_it_declares(self, cfg2):
        deep = {**GOOD, "max_drawdown": -0.40}
        old = _evaluate_gates(
            _make_manifest(),
            _battery(),
            COSTS,
            {},
            metrics=deep,
            config=cfg2,
            drawdown=self.SHARED,
        )
        # the config's current set is 2, the spec declares none: judged as it always was
        assert old["verdict"] == "KILL" and "gate_rules" not in old
        assert set(old["kills"]["max_drawdown"]) == {"value", "threshold", "breached"}
        new = _evaluate_gates(
            _make_manifest(gate_rules=2),
            _battery(),
            COSTS,
            {},
            metrics=deep,
            config=cfg2,
            drawdown=self.SHARED,
        )
        assert new["verdict"] == "PASS" and new["gate_rules"] == 2
        assert new["kills"]["max_drawdown"]["breached"] is False
        own = _evaluate_gates(
            _make_manifest(gate_rules=2),
            _battery(),
            COSTS,
            {},
            metrics=deep,
            config=cfg2,
            drawdown=self.OWN,
        )
        assert own["verdict"] == "KILL"

    def test_a_new_spec_declares_the_current_review_rule_set(self, cfg1, cfg2):
        old, new = _make_manifest(), _make_manifest(gate_rules=2)
        require_current_review_rules(old, cfg1, is_new_spec=True)
        require_current_review_rules(new, cfg2, is_new_spec=True)
        with pytest.raises(ValueError, match="set `gate_rules: 2` in the manifest"):
            require_current_review_rules(old, cfg2, is_new_spec=True)
        with pytest.raises(ValueError, match="judged under rule set 1"):
            require_current_review_rules(new, cfg1, is_new_spec=True)
        # a spec with a recorded run keeps the set it declared: its final run too
        require_current_review_rules(old, cfg2, is_new_spec=False)


def _crash_loader(n: int = 420, seed: int = 5):
    """Prices of a universe that falls about 38 % together (and recovers little)."""

    def loader(tickers, start, end):
        rng = np.random.default_rng(seed)
        idx = pd.bdate_range("2022-01-03", periods=n)
        common = rng.normal(0.0006, 0.004, n)
        common[200:240] = -0.012
        return pd.DataFrame(
            {
                t: 100.0 * np.cumprod(1 + common + rng.normal(0.0, 0.004, n))
                for t in tickers
            },
            index=idx,
        )

    return loader


def _review(manifest, tmp_path, pool, price_loader=None, **kw):
    out = run_review(
        manifest,
        output_dir=str(tmp_path / "runs"),
        price_loader=price_loader or _crash_loader(),
        macro_loader=_macro_loader,
        pool=pool,
        tearsheet=False,
        sweep=True,  # same primary stream, gates and ledger row; no reports
        **kw,
    )
    run = Path(out["artifacts"]["run_dir"])
    return out, run, json.loads((run / "gates.json").read_text())


class TestReviewEndToEnd:
    def test_rule_set_1_kills_the_book_for_the_markets_fall(self, tmp_path, test_db):
        out, run, gates = _review(
            _make_manifest(), tmp_path, PoolRegistry(session=test_db)
        )
        row = gates["kills"]["max_drawdown"]
        assert (
            set(row) == {"value", "threshold", "breached"} and row["breached"] is True
        )
        assert out["verdict"] == "KILL" and "gate_rules" not in gates
        assert not (run / "drawdown_reference.json").exists()
        assert not (run / "drawdown_reference.parquet").exists()
        assert "judged against" not in (run / "verdict.md").read_text()

    def test_rule_set_2_judges_it_against_its_reference(self, tmp_path, test_db, cfg2):
        out, run, gates = _review(
            _make_manifest(gate_rules=2),
            tmp_path,
            PoolRegistry(session=test_db),
            factory_config=cfg2,
        )
        row = gates["kills"]["max_drawdown"]
        assert gates["gate_rules"] == 2
        assert row["rule"] == "relative_long_only" and row["absolute_breached"] is True
        assert row["breached"] is False and row["excess_drawdown"] > -0.10
        saved = json.loads((run / "drawdown_reference.json").read_text())
        assert saved["available"] and saved["long_only"]
        assert saved["excess_drawdown"] == row["excess_drawdown"]
        assert saved["max_drawdown"] == pytest.approx(row["value"], abs=1e-12)
        # the stream the kill read is saved beside the book's, on the same days
        ref = pd.read_parquet(run / "drawdown_reference.parquet")["returns"]
        net = pd.read_parquet(run / "daily_returns.parquet").iloc[:, 0]
        assert ref.index.equals(net.index)
        again = drawdown_input(
            _long(net.index),
            net,
            ref,
            limit=row["threshold"],
            reference_name="equal_weight_baseline",
        )
        assert again["excess_drawdown"] == pytest.approx(
            row["excess_drawdown"], abs=1e-9
        )
        assert (
            "judged against `equal_weight_baseline`" in (run / "verdict.md").read_text()
        )

    def test_the_benchmark_reference_is_saved_as_a_plain_series(
        self, tmp_path, test_db, tmp_path_factory
    ):
        """The lake's price loader hangs the opens frame on ``attrs``; the benchmark
        stream inherits it, and a parquet file cannot carry a frame in its metadata."""
        benchmark_rule = {**REVIEW_SET_2["max_drawdown"], "reference": "benchmark"}
        block = {
            "review": {"current": 2, "sets": {2: {"max_drawdown": benchmark_rule}}}
        }
        cfg = load_factory_config(_config_file(tmp_path_factory, block))
        plain = _crash_loader()

        def loader(tickers, start, end):
            prices = plain(tickers, start, end)
            prices.attrs = {"open": prices.copy(), "verification": ["TEST"]}
            return prices

        out, run, gates = _review(
            _make_manifest(gate_rules=2),
            tmp_path,
            PoolRegistry(session=test_db),
            price_loader=loader,
            factory_config=cfg,
        )
        row = gates["kills"]["max_drawdown"]
        assert row["rule"] == "relative_long_only" and row["reference"] == "benchmark"
        assert row["absolute_breached"] is True
        ref = pd.read_parquet(run / "drawdown_reference.parquet")["returns"]
        net = pd.read_parquet(run / "daily_returns.parquet").iloc[:, 0]
        assert ref.index.equals(net.index) and ref.notna().mean() > 0.99
        again = drawdown_input(
            _long(net.index),
            net,
            ref,
            limit=row["threshold"],
            reference_name="benchmark",
        )
        assert again["excess_drawdown"] == pytest.approx(
            row["excess_drawdown"], abs=1e-9
        )
        assert "judged against `benchmark`" in (run / "verdict.md").read_text()

    def test_a_spec_keeps_its_rule_set_for_life(self, tmp_path, test_db, cfg2):
        pool = PoolRegistry(session=test_db)
        first, _, _ = _review(_make_manifest(), tmp_path, pool)  # recorded under set 1
        assert first["trial"]["is_new_spec"] is True
        # the config moves on; the same spec runs again and is judged as pre-committed
        again, run, gates = _review(
            _make_manifest(), tmp_path, pool, factory_config=cfg2
        )
        assert again["trial"]["is_new_spec"] is False
        assert set(gates["kills"]["max_drawdown"]) == {"value", "threshold", "breached"}
        assert gates["kills"]["max_drawdown"]["breached"] is True
        assert not (run / "drawdown_reference.json").exists()
        # a spec never reviewed before must declare the current set
        fresh = _make_manifest(params={**_make_manifest().params, "mom_lookback": 90})
        with pytest.raises(ValueError, match="new spec is judged under rule set 2"):
            _review(fresh, tmp_path, pool, factory_config=cfg2)

    def test_with_the_ledger_down_no_spec_is_called_new(self, tmp_path, test_db, cfg2):
        # Whether the spec has a recorded run is unknown without the ledger. The run is
        # PROVISIONAL and registers nothing, as before rule sets; it is not refused with
        # advice to change a manifest that may have recorded runs.
        pool = PoolRegistry(session=test_db)
        out, _, gates = _review(
            _make_manifest(),
            tmp_path,
            pool,
            factory_config=cfg2,
            ledger=_BrokenPlan(test_db),
        )
        assert out["verdict"] == "PROVISIONAL" and pool.list_entries().empty
        assert out["trial"]["available"] is False
        assert "gate_rules" not in gates  # judged under the set the spec declares
        assert set(gates["kills"]["max_drawdown"]) == {"value", "threshold", "breached"}


# ---------------------------------------------------------------------------
# The research pack: a recorded run replays under the rule set it declared
# ---------------------------------------------------------------------------

REPLAY_CELLS = ("# Labels:", "# The full evaluation battery", "# The verdict,")
# the pass-condition row of a later rule set (the primary-result table has a column of
# the same name under every rule set)
NONOVERLAP_ROW = re.compile(r"^\| non-overlapping t \| [^|]+ \| ≥ 1\.0 \| ", re.M)


class _Quiet:
    """Stands in for the notebook's chart module: every call is a no-op."""

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


@pytest.fixture
def runs(tmp_path, monkeypatch):
    root = tmp_path / "signal_runs"
    monkeypatch.setenv(SIGNAL_RUNS_ENV, str(root))
    return root


def _described(**over) -> SignalManifest:
    return _signal(description="A planted signal for tests.", **over)


def _run_replay_cells(m, store):
    """Run the pack notebook's label, battery and verdict cells in this process, in the
    state the notebook has after its setup, data and signal cells. Each cell checks what
    it computes against the saved stage and raises on a difference."""
    nb = nbk.screen_notebook("spec/signal.yaml", m, store.manifest())
    cells = [
        c.source
        for c in nb.cells
        if c.cell_type == "code" and c.source.startswith(REPLAY_CELLS)
    ]
    assert len(cells) == len(REPLAY_CELLS)
    bundle = market().truncate(pd.Timestamp(store.manifest()["research_clock"]))
    ns = {
        "manifest": m,
        "store": store,
        "bundle": bundle,
        "scores": compute_scores(m, bundle),
        "json": json,
        "pd": pd,
        "display": lambda *args, **kwargs: None,
        "iplots": _Quiet(),
        "screen_checks": screen_checks,
        **{
            name: getattr(signal_evaluate, name)
            for name in (
                "daily_ic",
                "evaluate",
                "forward_excess_returns",
                "ic_summary",
                "label_index",
                "label_rf",
            )
        },
    }
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        for source in cells:
            exec(source, ns)  # the repo's own notebook template
    return nb, ns, printed.getvalue()


class TestScreenPackUnderRuleSets:
    def test_a_set_1_run_replays_after_the_config_moved_on(
        self, ledger, runs, tmp_path, tmp_path_factory, monkeypatch
    ):
        m = _described()
        out = screen(
            m, clock=CLOCK, ledger=ledger, bundle=market(), precheck=cleared(m)
        )
        store = StageStore(run_dir(m))
        saved = store.get("06_verdict", "verdict")
        assert set(saved["checks"]) == {"fdr", "baselines", "half_life"}
        # the config change of DX50 arrives after the run was recorded
        monkeypatch.setattr(fc, "CONFIG_PATH", _config_file(tmp_path_factory))
        assert load_factory_config().screen_rules_version() == 2
        nb, ns, printed = _run_replay_cells(m, store)
        assert f"✓ verdict {out['verdict']} reproduced" in printed
        assert _dump(ns["checks"]) == _dump(saved["checks"])
        assert "gate_rules" not in ns["battery"]
        sources = [c.source for c in nb.cells]
        assert nbk.LABELS in sources and nbk.IC_TEXT in sources
        assert nbk.LABELS_RULES not in sources and nbk.IC_TEXT_RULES not in sources
        spec_dir = tmp_path / "spec"
        spec_dir.mkdir()
        (spec_dir / "signal.yaml").write_text(m.to_yaml())
        report = screen_report(m, store, spec_dir=spec_dir).read_text()
        assert not NONOVERLAP_ROW.search(report)
        assert "| baseline rule |" not in report

    @pytest.mark.parametrize("scope", ["time_series", "cross_sectional"])
    def test_a_set_2_run_replays_and_its_pack_checks(
        self, ledger, runs, tmp_path, config_at_set_2, scope
    ):
        m = _described(scope=scope, gate_rules=2)
        out = screen(
            m, clock=CLOCK, ledger=ledger, bundle=market(), precheck=cleared(m)
        )
        store = StageStore(run_dir(m))
        saved = store.get("06_verdict", "verdict")
        assert "nonoverlap" in saved["checks"]
        assert store.get("04_eval", "battery")["gate_rules"] == 2
        nb, ns, printed = _run_replay_cells(m, store)
        assert f"✓ verdict {out['verdict']} reproduced" in printed
        assert _dump(ns["checks"]) == _dump(saved["checks"])
        assert ns["battery"]["primary"]["nw_lag"] == out["primary"]["nw_lag"]
        sources = [c.source for c in nb.cells]
        assert nbk.LABELS_RULES in sources and nbk.IC_TEXT_RULES in sources
        assert nbk.LABELS not in sources and nbk.IC_TEXT not in sources
        # the pack of a set-2 spec: report, notebook, stages and ledger agree
        spec_dir = tmp_path / "spec"
        spec_dir.mkdir()
        (spec_dir / "signal.yaml").write_text(m.to_yaml())
        report = screen_report(m, store, spec_dir=spec_dir).read_text()
        assert NONOVERLAP_ROW.search(report)
        assert "| baseline rule | see Baselines | " in report
        clean = nbk.clean(nbk.screen_notebook("spec/signal.yaml", m, store.manifest()))
        nbformat.write(clean, spec_dir / "notebook.ipynb")
        executed = nbk.clean(clean)
        executed.metadata["research_pack"]["replay_verified"] = True
        nbformat.write(executed, store.run_dir / "notebook.executed.ipynb")
        ok = check_screen(spec_dir / "signal.yaml", ledger=ledger)
        assert ok["ok"], ok["problems"]

    def test_the_two_templates_differ_only_in_the_ic_cells(self):
        rec = {"fingerprint": {"id": "f" * 16}, "research_clock": CLOCK}
        old = nbk.screen_notebook("spec/signal.yaml", _described(), rec)
        new = nbk.screen_notebook("spec/signal.yaml", _described(gate_rules=2), rec)
        assert len(old.cells) == len(new.cells)
        changed = [
            (a.source, b.source)
            for a, b in zip(old.cells[1:], new.cells[1:])  # cell 0 names the spec hash
            if a.source != b.source
        ]
        assert changed == [
            (nbk.IC_TEXT, nbk.IC_TEXT_RULES),
            (nbk.LABELS, nbk.LABELS_RULES),
        ]
        assert "screen_rules_for(manifest).ic_tstat_method" in nbk.LABELS_RULES
        assert "screen_rules_for" not in nbk.LABELS


def _review_for_replay(manifest, tmp_path, pool, monkeypatch):
    """A recorded review whose run folder and data loaders a replay can find."""
    monkeypatch.setattr(run_manager, "DEFAULT_RUN_ROOT", str(tmp_path / "runs"))
    monkeypatch.setattr(review_pipeline, "default_price_loader", _crash_loader())
    monkeypatch.setattr(review_pipeline, "default_macro_loader", _macro_loader)
    return _review(manifest, tmp_path, pool)


class TestReviewPackUnderRuleSets:
    def test_the_notebook_follows_the_manifests_rule_set(self):
        rec = {"fingerprint": {"id": "f" * 16}, "research_clock": "2024-01-01"}
        old = review_pack.review_notebook("snap.yaml", "run1", _make_manifest(), rec)
        new = review_pack.review_notebook(
            "snap.yaml", "run1", _make_manifest(gate_rules=2), rec
        )
        assert len(old.cells) == len(new.cells)
        changed = [
            (a.source, b.source)
            for a, b in zip(old.cells, new.cells)
            if a.source != b.source
        ]
        assert changed == [(review_pack.VERDICT, review_pack.VERDICT_RULES)]
        assert "drawdown=P.replay_drawdown(" in review_pack.VERDICT_RULES
        assert "replay_drawdown" not in review_pack.VERDICT

    def test_gate_table_carries_what_the_drawdown_kill_read(self):
        absolute = {"value": -0.40, "threshold": -0.30, "breached": True}
        gates = {"gates": {}, "kills": {"max_drawdown": absolute}, "verdict": "KILL"}
        assert review_pack.gate_table(gates)["kills"]["max_drawdown"] == absolute
        relative = _kill_checks(
            {"max_drawdown_limit": LIMIT},
            _battery(),
            COSTS,
            {"sharpe_ratio": 1.0, "max_drawdown": -0.40},
            rules=RULES_REL,
            drawdown={
                "available": True,
                "excess_drawdown": -0.02,
                "reference_max_drawdown": -0.39,
            },
        )["max_drawdown"]
        table = review_pack.gate_table(
            {"gates": {}, "kills": {"max_drawdown": relative}, "verdict": "PASS"}
        )["kills"]["max_drawdown"]
        assert set(table) == {
            "breached",
            "value",
            "threshold",
            *review_pack.KILL_RULE_KEYS,
        }
        # a replay that rebuilt another excess drawdown does not match the record
        other = {**relative, "excess_drawdown": -0.07}
        assert (
            review_pack.gate_table(
                {"gates": {}, "kills": {"max_drawdown": other}, "verdict": "PASS"}
            )["kills"]["max_drawdown"]
            != table
        )

    def test_a_set_2_review_replays_to_the_recorded_gates(
        self, tmp_path, test_db, config_at_set_2, monkeypatch
    ):
        out, run, gates = _review_for_replay(
            _make_manifest(gate_rules=2),
            tmp_path,
            PoolRegistry(session=test_db),
            monkeypatch,
        )
        assert gates["kills"]["max_drawdown"]["rule"] == "relative_long_only"
        r = review_pack.replay_review(run.name)
        assert r.manifest.gate_rules == 2  # read from the run's manifest snapshot
        assert review_pack.verify_review(r) == []
        row = r.gates["kills"]["max_drawdown"]
        assert row["breached"] is False and row["absolute_breached"] is True
        assert row["excess_drawdown"] == pytest.approx(
            gates["kills"]["max_drawdown"]["excess_drawdown"], abs=1e-12
        )

    def test_a_set_1_review_replays_after_the_config_moved_on(
        self, tmp_path, tmp_path_factory, test_db, monkeypatch
    ):
        out, run, gates = _review_for_replay(
            _make_manifest(), tmp_path, PoolRegistry(session=test_db), monkeypatch
        )
        assert gates["kills"]["max_drawdown"]["breached"] is True
        monkeypatch.setattr(fc, "CONFIG_PATH", _config_file(tmp_path_factory))
        assert load_factory_config().review_rules_version() == 2
        r = review_pack.replay_review(run.name)
        assert review_pack.verify_review(r) == []
        assert r.gates["kills"]["max_drawdown"] == {
            "value": gates["kills"]["max_drawdown"]["value"],
            "threshold": LIMIT,
            "breached": True,
        }
        assert "gate_rules" not in r.gates


# ---------------------------------------------------------------------------
# The planted-signal harness judges a simulated study under a candidate block
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def sim_model():
    return MarketModel.for_universe("equity12")


@pytest.fixture(scope="module")
def sim_path(sim_model):
    return sim_model.simulate(sim_dates(embargo_cutoff()), seed=11)


@pytest.fixture
def sandbox(tmp_path):
    sb = H.Sandbox.create(tmp_path / "planted")
    yield sb
    sb.session.close()


class TestHarnessUnderCandidateRules:
    def test_a_candidate_block_goes_on_top_of_the_repo_config(self, tmp_path):
        wrapped, bare = tmp_path / "wrapped.yaml", tmp_path / "bare.yaml"
        wrapped.write_text(yaml.safe_dump({"gate_rules": RULES}))
        bare.write_text(yaml.safe_dump(RULES))
        live = load_factory_config()
        for path in (wrapped, bare):
            cfg = H.candidate_config(path)
            assert cfg.screen_rules_version() == 2 and cfg.review_rules_version() == 2
            assert cfg.screen_rules(2).nonoverlap_tstat_min == 1.0
            assert cfg.review_rules(2).max_excess_drawdown == -0.10
            # everything that is not a rule set is the repo's
            assert cfg.kill_thresholds() == live.kill_thresholds()
            assert cfg.quick_screen_p_max() == live.quick_screen_p_max()
        # The repo's config is untouched: it keeps its own rule sets (set 2 with the
        # owner's values, not the candidate's), and the tests still record under set 1.
        assert live.screen_rules_version() == 1
        after = load_factory_config()
        assert after.rule_set_versions("screen") == [1] + sorted(PINNED_SCREEN_SETS)
        for version, pinned in PINNED_SCREEN_SETS.items():
            assert after.screen_rules(version) == ScreenRules(version=version, **pinned)
        for version, pinned in PINNED_REVIEW_SETS.items():
            assert after.review_rules(version) == ReviewRules(version=version, **pinned)

    @pytest.mark.parametrize(
        "block",
        [
            ["screen"],
            {"screen": {"current": 2}},
            {"screen": {"current": 2, "sets": {2: {"ic_tstat_method": "plain"}}}},
            # a set that is not the current one must parse too
            {"screen": {"sets": {3: {"nonoverlap_tstat_min": "high"}}}},
            {"review": {"sets": {2: {"max_drawdown": {"rule": "relative_long_only"}}}}},
        ],
    )
    def test_a_candidate_block_that_does_not_parse_is_refused(self, tmp_path, block):
        path = tmp_path / "rules.yaml"
        path.write_text(yaml.safe_dump(block))
        with pytest.raises(FactoryConfigError):
            H.candidate_config(path)

    def test_simulated_specs_declare_a_rule_set(self, sim_path, tmp_path):
        assert H.signal_manifest(sim_path, "time_series", "x").gate_rules == 1
        assert H.signal_manifest(sim_path, "time_series", "x", 2).gate_rules == 2
        score = tmp_path / "s.parquet"
        assert H.strategy_manifest(sim_path, "time_series", "x", score).gate_rules == 1
        assert (
            H.strategy_manifest(sim_path, "time_series", "x", score, 2).gate_rules == 2
        )

    def test_a_simulated_screen_is_judged_under_the_candidate_set(
        self, sim_model, sim_path, sandbox, tmp_path, cfg2
    ):
        k = calibrate(sim_model, "time_series", 0.08, years=60, n_pilots=1)["k"]
        p = plant(sim_path, "time_series", k, seed=2)
        clock = embargo_cutoff()
        old = H.run_screen(sim_path, p, sandbox, clock=clock, label="up26_set1")
        new = H.run_screen(
            sim_path,
            p,
            sandbox,
            clock=clock,
            label="up26_set2",
            series_dir=tmp_path / "series",
            config=cfg2,
        )
        # the same simulated history and score: the measured IC is the same number
        assert new["ic"] == old["ic"] and new["n_obs"] == old["n_obs"]
        assert (old["gate_rules"], old["nw_lag"], old["nonoverlap_pass"]) == (
            1,
            None,
            None,
        )
        assert old["series"] is None
        assert new["gate_rules"] == 2 and new["nw_lag"] >= 21
        assert new["nonoverlap_pass"] is (new["tstat_nonoverlap"] >= 1.0)
        assert abs(new["tstat"]) <= abs(old["tstat"]) + 1e-12  # a lag never below h
        saved = np.load(tmp_path / "series" / new["series"])
        assert {"ic", "sig_net"} <= set(saved.files)
        assert any(name.startswith("base_") for name in saved.files)
        assert len({len(saved[name]) for name in saved.files if name != "ic"}) == 1
        assert int(np.isfinite(saved["ic"]).sum()) == new["n_obs"]
        # nothing was recorded
        from core.models import SignalLedger as SignalLedgerRow

        assert sandbox.session.query(SignalLedgerRow).count() == 0

        # the offline calibration re-judges both runs exactly as the screen did (the IC
        # series does not depend on the rule set, so the set-1 row reads the same file)
        rows = [{**old, "series": new["series"]}, new]
        (tmp_path / "results.jsonl").write_text(
            "\n".join(json.dumps(r, default=planted_study._json) for r in rows)
        )
        df = G.load_screens(tmp_path)
        check = G.self_check(df)  # each row against the t at the lag its run used
        assert check["max_abs_diff_tstat"] < 1e-5
        assert check["max_abs_diff_nonoverlap"] < 1e-5
        assert df["t_recorded_lag"].iloc[0] == df["t_lag_h"].iloc[0]
        assert df["t_recorded_lag"].iloc[1] == df["t_andrews"].iloc[1]
        # rule set 1's baseline verdict is rebuilt from the saved numbers, so a run
        # judged under set 2 gets the same one as its set-1 twin
        assert check["set1_baseline_mismatch"] == 0
        assert bool(df["baselines_set1"].iloc[0]) is old["baselines_pass"]
        assert bool(df["baselines_set1"].iloc[1]) is old["baselines_pass"]
        set_1 = G.judge(df, lag="lag_h", p_max=0.067, baseline="set1")
        set_2 = G.judge(
            df, lag="andrews", p_max=0.025, baseline="each", span_t=1.0, nonoverlap=1.0
        )
        assert bool(set_1.iloc[0]) is old["would_pass"]
        assert bool(set_2.iloc[1]) is new["would_pass"]
        assert int(df["lag_andrews"].iloc[1]) == new["nw_lag"]
        assert df["t_andrews"].iloc[1] == pytest.approx(new["tstat"], abs=1e-5)
        assert check["missing_spanning"] == 0

    def test_a_simulated_screen_under_the_joint_baseline_rule(
        self, sim_model, sim_path, sandbox, tmp_path, cfg_joint
    ):
        clock = embargo_cutoff()
        rows = []
        for i, ic in enumerate((0.0, 0.08)):
            k = (
                calibrate(sim_model, "time_series", ic, years=60, n_pilots=1)["k"]
                if ic
                else 0.0
            )
            p = planted_study.with_bias(plant(sim_path, "time_series", k, seed=2), 1.0)
            rows.append(
                H.run_screen(
                    sim_path,
                    p,
                    sandbox,
                    clock=clock,
                    label=f"up26_joint_{i}",
                    series_dir=tmp_path / "series",
                    config=cfg_joint,
                )
            )
        # a study writes each row with its cell: the scope is what the parity line reads
        (tmp_path / "results.jsonl").write_text(
            "\n".join(
                json.dumps({"scope": "time_series", **r}, default=planted_study._json)
                for r in rows
            )
        )
        df = G.load_screens(tmp_path)
        cand = G.candidate_of(cfg_joint.screen_rules(2), "time_series", 0.067)
        assert cand["baseline"] == "joint" and cand["span_t"] == 1.645
        offline = G.judge(df, **cand)
        for i, r in enumerate(rows):
            assert r["gate_rules"] == 2
            # the baseline check of the run is the joint alpha against the threshold
            assert r["baselines_pass"] is (r["joint_span_t"] > 1.645)
            assert bool(offline.iloc[i]) is r["would_pass"]
        # the report's parity line: each study under the rules it ran with
        (tmp_path / "gate_rules.yaml").write_text(yaml.safe_dump(JOINT_RULES))
        assert G.recorded_parity(df, [tmp_path]) == {"compared": 2, "mismatches": 0}
        flipped = df.assign(would_pass=~df["would_pass"].astype(bool))
        assert G.recorded_parity(flipped, [tmp_path]) == {
            "compared": 2,
            "mismatches": 2,
        }


class TestOfflineCalibration:
    """``planted.gate_calibration`` re-judges saved simulated runs; its arithmetic is the
    screen's and the review's own."""

    def test_the_newey_west_t_is_the_screens(self):
        x = pd.Series(_ar1(0.9, 1200, seed=4, mean=0.05))
        gamma = G.autocovariances(x.to_numpy(), 400)
        for lag in (1, 21, 63, 200):
            want = signal_evaluate.hac_mean_test(x, lag)["tstat"]
            got = G.bartlett_tstat(float(x.mean()), gamma, len(x), lag)
            assert got == pytest.approx(want, rel=1e-12)
        # too short for the lag: no t-stat, as in the screen
        assert signal_evaluate.hac_mean_test(x, 401)["tstat"] is None
        assert G.bartlett_tstat(float(x.mean()), gamma, len(x), 401) is None

    def test_statistics_of_a_saved_series(self, tmp_path):
        x = _ar1(0.95, 900, seed=6) * 0.1 + 0.01
        ic = np.concatenate([[np.nan], x]).astype("float32")
        np.savez_compressed(tmp_path / "a.npz", ic=ic)
        row = {"series": "a.npz", "score_acf": {"21": 0.5}}
        out = G.screen_statistics(row, tmp_path, 21)
        saved = pd.Series(ic.astype(float)).dropna()
        assert out["n"] == 900
        assert out["lag_lag_h"] == 21 and out["lag_lag_3h"] == 63
        assert out["lag_h_plus_score_half_life"] == 21 + 21  # half-life 21 at acf 0.5
        assert out["lag_andrews"] == andrews_lag(saved.to_numpy(), floor=21)
        for name in ("lag_h", "andrews"):
            want = signal_evaluate.hac_mean_test(saved, out[f"lag_{name}"])
            assert out[f"t_{name}"] == pytest.approx(want["tstat"], rel=1e-9)
            assert out[f"p_{name}"] == pytest.approx(want["p_one_sided"], rel=1e-9)
        want = signal_evaluate._plain_t(saved.iloc[::21])
        assert out["t_nonoverlap_series"] == pytest.approx(want, rel=1e-9)

    def test_rule_set_1_baseline_verdict_from_saved_numbers(self):
        row = {
            "ic": 0.03,
            "baseline_ic": {
                "equal_weight": None,
                "inverse_vol": 0.01,
                "momentum_12_1": 0.02,
            },
            "baseline_span_t": {
                "equal_weight": None,
                "inverse_vol": 0.4,
                "momentum_12_1": 1.1,
            },
        }
        assert G.set1_baselines(row) is True
        # a baseline with the higher IC is not beaten, whatever the alpha
        assert G.set1_baselines({**row, "ic": 0.015}) is False
        # nor is one against which the spanning alpha is not positive
        flat = {**row["baseline_span_t"], "inverse_vol": 0.0}
        assert G.set1_baselines({**row, "baseline_span_t": flat}) is False
        # a screen without an IC beats no baseline that has one
        assert G.set1_baselines({**row, "ic": None}) is False
        assert G.set1_baselines({**row, "ic": float("nan")}) is False

    def test_the_self_check_reads_spanning_gaps_on_time_series_only(self):
        base = {
            "t_recorded_lag": 1.0,
            "tstat": 1.0,
            "t_nonoverlap_series": 0.5,
            "tstat_nonoverlap": 0.5,
            "joint_span_t": 0.3,
            "baselines_pass": True,
            "baselines_set1": True,
            "gate_rules": 1,
            "scope": "time_series",
            "baseline_span_t": {"equal_weight": 0.1, "inverse_vol": 0.2},
        }
        no_equal_weight = {"equal_weight": None, "inverse_vol": 0.2}
        df = pd.DataFrame(
            [
                base,
                # a cross-sectional screen has no equal-weight regression by design
                {
                    **base,
                    "scope": "cross_sectional",
                    "baseline_span_t": no_equal_weight,
                },
                {**base, "baseline_span_t": no_equal_weight},
                {**base, "joint_span_t": None},
                # judged under a later set: its recorded verdict is not rule set 1's
                {**base, "gate_rules": 2, "baselines_pass": False},
                {**base, "baselines_pass": False},
            ]
        )
        check = G.self_check(df)
        assert check["missing_spanning"] == 2
        assert check["set1_baseline_mismatch"] == 1

    def test_each_condition_can_fail_a_run_alone(self):
        ok = {
            "p_lag_h": 0.01,
            "p_andrews": 0.04,
            "baselines_set1": True,
            "span_t_min": 1.2,
            "joint_span_t": 1.5,
            "half_life_pass": True,
            "tstat_nonoverlap": 1.4,
        }
        df = pd.DataFrame(
            [
                ok,
                {**ok, "half_life_pass": False},
                {
                    **ok,
                    "baselines_set1": False,
                    "span_t_min": 0.4,
                    "joint_span_t": None,
                },
                {**ok, "tstat_nonoverlap": None},
            ]
        )
        judge = lambda **kw: list(G.judge(df, **kw))  # noqa: E731
        assert judge(lag="lag_h", p_max=0.025, baseline="set1") == [1, 0, 0, 1]
        assert judge(lag="andrews", p_max=0.025, baseline="set1") == [0, 0, 0, 0]
        assert judge(lag="andrews", p_max=0.05, baseline="each") == [1, 0, 1, 1]
        each = dict(lag="lag_h", p_max=0.05, baseline="each")
        assert judge(**each, span_t=0.5) == [1, 0, 0, 1]
        assert judge(**each, span_t=1.2) == [
            0,
            0,
            0,
            0,
        ]  # strictly above, as the screen
        # a missing joint alpha fails a run, and so does a missing non-overlapping t
        assert judge(lag="lag_h", p_max=0.05, baseline="joint", span_t=1.0) == [
            1,
            0,
            0,
            1,
        ]
        assert judge(lag="lag_h", p_max=0.05, baseline="joint", span_t=1.5) == [
            0,
            0,
            0,
            0,
        ]  # strictly above, as the screen
        assert judge(**each, nonoverlap=1.0) == [1, 0, 1, 0]
        assert judge(**each, nonoverlap=1.5) == [0, 0, 0, 0]

    def test_the_grid_keeps_cross_sectional_on_rule_set_1s_baselines_and_p(self):
        xs = G.candidate_grid("cross_sectional")
        assert {(c["baseline"], c["p_max"], c["span_t"]) for c in xs} == {
            ("set1", 0.067, 0.0)
        }
        assert len(xs) == len(G.LAG_RULES) * len(G.NONOVERLAP_GRID)
        ts = G.candidate_grid("time_series")
        assert {c["baseline"] for c in ts} == {"set1", "each", "joint"}
        assert (
            dict(lag="lag_h", p_max=0.067, baseline="set1", span_t=0.0, nonoverlap=None)
            in ts
        )  # rule set 1 itself is on the grid

    def test_the_excess_drawdown_is_the_reviews(self):
        ref = _crash()
        net = 1.25 * ref + np.random.default_rng(3).normal(0.0, 0.002, len(ref))
        want = drawdown_input(
            _long(net.index),
            net,
            ref,
            limit=LIMIT,
            reference_name="equal_weight_baseline",
        )
        assert want["available"] and want["excess_drawdown"] < 0
        mdd, excess = G.excess_drawdown(net.to_numpy(), ref.to_numpy(), LIMIT)
        assert mdd == pytest.approx(want["max_drawdown"], rel=1e-12)
        assert excess == pytest.approx(want["excess_drawdown"], rel=1e-12)
        # a book that never goes below the limit has no excess to read
        assert G.excess_drawdown(ref.to_numpy() * 0.1, ref.to_numpy(), LIMIT)[1] is None

    def test_a_levered_copy(self):
        net = np.array([0.01, -0.02, 0.005])
        assert np.array_equal(G.levered(net, 1.0, rf_daily=0.0001), net)
        assert G.levered(net, 2.0, rf_daily=0.0001) == pytest.approx(2 * net - 0.0001)

    def _saved_reviews(self, root):
        """Three saved simulated reviews: a levered copy of its reference (killed), the
        reference itself (spared) and a book with shorts (the absolute rule: not read).
        """
        ref = _crash()
        books = {
            "levered": 1.6 * ref,
            "copy": ref + np.random.default_rng(4).normal(0.0, 0.0005, len(ref)),
            "short": 1.6 * ref,
        }
        (root / "series").mkdir()
        rows = []
        for rep, (name, net) in enumerate(books.items()):
            d = drawdown_input(
                _long(net.index) * (-1.0 if name == "short" else 1.0),
                net,
                ref,
                limit=LIMIT,
                reference_name="equal_weight_baseline",
            )
            kill = relative_drawdown_kill(
                float(((1 + net).cumprod() / (1 + net).cumprod().cummax() - 1).min()),
                LIMIT,
                RULES_REL,
                d,
            )
            np.savez_compressed(
                root / "series" / f"review_{name}.npz",
                net=net.to_numpy(dtype="float32"),
                bench=(0.5 * ref).to_numpy(dtype="float32"),
                ref=ref.to_numpy(dtype="float32"),
                rf_daily=np.array([0.0]),
            )
            gates = {"psr": name != "short", "dsr": True}
            kills = {"max_drawdown": kill["breached"], "standalone_sharpe": False}
            rows.append(
                {
                    "stage": "review",
                    "universe": "equity12",
                    "scope": "time_series",
                    "target_ic": 0.0 if name == "copy" else 0.05,
                    "rep": rep,
                    "series": f"review_{name}.npz",
                    "drawdown_kill": kill,
                    "gates": gates,
                    "kills": kills,
                    "would_pass": all(gates.values()) and not any(kills.values()),
                }
            )
        (root / "results.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
        return rows

    def test_the_drawdown_table_rebuilds_each_runs_own_kill(self, tmp_path):
        rows = self._saved_reviews(tmp_path)
        assert [r["drawdown_kill"]["rule"] for r in rows] == [
            "relative_long_only",
            "relative_long_only",
            "absolute",
        ]
        assert [r["drawdown_kill"]["breached"] for r in rows] == [True, False, True]
        table = G.drawdown_table(
            G.load_reviews(tmp_path), tmp_path / "series", limit=LIMIT
        )
        assert set(table["rep"]) == {0, 1}  # the book with shorts is not read
        own = table[table["recorded_kill"].notna()]
        # one row per review: its own reference, unlevered
        assert list(own["reference"]) == ["equal_weight_baseline"] * 2
        assert list(own["leverage"]) == [1.0, 1.0]
        assert list(own["rebuilt_kill"]) == [True, False]
        assert list(own["kill@-0.1"]) == [True, False]  # the run's limit is on the grid
        assert G.drawdown_self_check(table) == {"compared": 2, "mismatches": 0}
        # against half its reference's loss the copy is no longer spared
        bench = table[(table["reference"] == "benchmark") & (table["leverage"] == 1.0)]
        assert list(bench["kill@-0.1"]) == [True, True]

        rows[1]["drawdown_kill"]["breached"] = True  # a recorded kill the series deny
        (tmp_path / "results.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
        table = G.drawdown_table(
            G.load_reviews(tmp_path), tmp_path / "series", limit=LIMIT
        )
        assert G.drawdown_self_check(table) == {"compared": 2, "mismatches": 1}
        assert G.drawdown_self_check(table.drop(columns=["recorded_kill"])) == {
            "compared": 0,
            "mismatches": 0,
        }

    def test_the_drawdown_report_reads_kill_rates_by_planted_strength(self, tmp_path):
        self._saved_reviews(tmp_path)
        table = G.drawdown_table(
            G.load_reviews(tmp_path), tmp_path / "series", limit=LIMIT
        )
        by = G.drawdown_by_strength(table)
        own = by[by["reference"] == "equal_weight_baseline"].set_index("target_ic")
        assert list(own.index) == [0.0, 0.05] and list(own["n"]) == [1, 1]
        assert own.loc[0.0, "absolute_kill"] == 1.0 and own.loc[0.0, "kill@-0.1"] == 0.0
        assert own.loc[0.05, "kill@-0.1"] == 1.0
        text = G.drawdown_report(tmp_path, LIMIT)
        assert "differs in 0 of 2 reviews" in text
        assert "by planted strength" in text
        assert "ended in an error (judged nowhere): 0" in text
        assert "## Review verdict (PASS share) under each drawdown setting" in text
        assert "Screen and review of the same run" not in text  # no screens saved
        assert (tmp_path / "drawdown_calibration.json").exists()

    def test_a_study_of_failed_reviews_is_not_reported(self, tmp_path):
        rows = [{"stage": "error", "error": "TypeError: boom", "universe": "equity12"}]
        (tmp_path / "results.jsonl").write_text(
            "\n".join(json.dumps(r) for r in rows) + "\n"
        )
        with pytest.raises(
            ValueError, match=r"no saved review to read \(1 rows .* error"
        ):
            G.drawdown_report(tmp_path, -0.30)

    def test_review_verdicts_swap_only_the_drawdown_kill(self, tmp_path):
        rows = self._saved_reviews(tmp_path)
        assert [r["would_pass"] for r in rows] == [False, True, False]
        df = G.load_reviews(tmp_path)
        table = G.drawdown_table(df, tmp_path / "series", limit=LIMIT)
        v = G.review_verdicts(df, table).set_index(["reference", "target_ic"])
        own = v.loc["equal_weight_baseline"]
        # no edge: the copy of its reference. Spared by the relative rule, ended by the
        # absolute one
        assert own.loc[0.0, "n"] == 1 and own.loc[0.0, "recorded"] == 1.0
        assert own.loc[0.0, "absolute rule"] == 0.0
        assert own.loc[0.0, "pass@-0.1"] == 1.0
        assert own.loc[0.0, "no drawdown kill"] == 1.0
        # planted: the levered copy (killed on drawdown alone) and the book with shorts
        # (a failed gate; the table does not read it, so its recorded kill stands)
        assert own.loc[0.05, "n"] == 2 and own.loc[0.05, "recorded"] == 0.0
        assert own.loc[0.05, "pass@-0.1"] == 0.0
        assert own.loc[0.05, "no drawdown kill"] == 0.5
        # against a reference that lost half as much the copy is ended too
        assert v.loc[("benchmark", 0.0), "pass@-0.1"] == 0.0
        # the run's own setting gives the run's own verdict
        assert (own["pass@-0.1"] == own["recorded"]).all()

    def test_the_funnel_joins_screen_and_review_of_the_same_run(self, tmp_path):
        key = dict(universe="equity12", scope="time_series")
        rows = [
            {**key, "target_ic": 0.0, "rep": 0, "stage": "screen", "would_pass": False},
            {**key, "target_ic": 0.0, "rep": 0, "stage": "review", "would_pass": True},
            {**key, "target_ic": 0.05, "rep": 0, "stage": "screen", "would_pass": True},
            {**key, "target_ic": 0.05, "rep": 0, "stage": "review", "would_pass": True},
            {**key, "target_ic": 0.05, "rep": 1, "stage": "screen", "would_pass": True},
            {
                **key,
                "target_ic": 0.05,
                "rep": 1,
                "stage": "review",
                "would_pass": False,
            },
            # a screen without a review of the same run is not part of the funnel
            {**key, "target_ic": 0.05, "rep": 2, "stage": "screen", "would_pass": True},
            {**key, "target_ic": 0.05, "rep": 3, "stage": "error", "error": "boom"},
        ]
        (tmp_path / "results.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
        f = G.funnel(tmp_path).set_index("target_ic")
        assert list(f["n"]) == [1, 2]
        assert f.loc[0.0, ["screen", "review", "both"]].tolist() == [0.0, 1.0, 0.0]
        assert f.loc[0.05, ["screen", "review", "both"]].tolist() == [1.0, 0.5, 0.5]
        assert G.error_rows(tmp_path) == 1
        (tmp_path / "results.jsonl").write_text(json.dumps(rows[0]))
        assert G.funnel(tmp_path).empty  # no review saved

    def test_power_at_another_trial_count_reads_the_fourth_check(self):
        row = {"p": 0.01, "p_max": 0.05, "baselines_pass": True, "half_life_pass": True}
        df = pd.DataFrame(
            [
                {**row, "nonoverlap_pass": None},  # a rule-set-1 run: no such check
                {**row, "nonoverlap_pass": True},
                {**row, "nonoverlap_pass": False},
            ]
        )
        assert list(planted_study.screen_pass_at(df, 3)) == [True, True, False]
        assert list(planted_study.screen_pass_at(df, 7)) == [False, False, False]
        old = df.drop(columns="nonoverlap_pass")  # rows written before UP-26
        assert list(planted_study.screen_pass_at(old, 3)) == [True, True, True]

    def test_another_study_seed_shares_no_draw_with_the_default(self):
        default = planted_study.StudyConfig()
        other = planted_study.StudyConfig(seed=default.seed + 5_000_000)
        reps = range(400)
        universes = default.universes
        assert [planted_study.plant_seed(default, r) for r in (0, 7)] == [0, 7]
        a = {planted_study.path_seed(default, u, r) for u in universes for r in reps}
        b = {planted_study.path_seed(other, u, r) for u in universes for r in reps}
        assert not a & b
        assert not {planted_study.plant_seed(other, r) for r in reps} & set(reps)

    def test_the_ladder_adds_one_setting_at_a_time(self):
        new = ScreenRules(
            version=2,
            time_series_baseline_rule="spanning_only",
            time_series_spanning_min_tstat=0.5,
            time_series_bh_adjusted_p_max=0.04,
            ic_tstat_method="newey_west_andrews",
            nonoverlap_tstat_min=1.0,
        )
        set1 = dict(
            lag="lag_h", p_max=0.067, baseline="set1", span_t=0.0, nonoverlap=None
        )
        ts = G.ladder(
            G.candidate_of(ScreenRules(), "time_series", 0.067),
            G.candidate_of(new, "time_series", 0.067),
        )
        assert [label for label, _ in ts] == ["rule set 1"] + [
            label for label, _ in G.LADDER_STEPS
        ]
        assert ts[0][1] == set1
        assert ts[1][1] == {**set1, "baseline": "each"}
        assert ts[2][1] == {**set1, "baseline": "each", "span_t": 0.5}
        assert ts[-1][1] == dict(
            lag="andrews", p_max=0.04, baseline="each", span_t=0.5, nonoverlap=1.0
        )
        # the alpha against the baselines together is its own baseline rule
        joint = G.candidate_of(
            ScreenRules(
                version=2,
                time_series_baseline_rule="spanning_joint",
                time_series_spanning_min_tstat=1.645,
            ),
            "time_series",
            0.067,
        )
        assert joint == {**set1, "baseline": "joint", "span_t": 1.645}
        # the time-series keys do nothing to a cross-sectional spec: two steps, not four
        xs = G.ladder(
            G.candidate_of(ScreenRules(), "cross_sectional", 0.067),
            G.candidate_of(new, "cross_sectional", 0.067),
        )
        assert [cand for _, cand in xs] == [
            set1,
            {**set1, "lag": "andrews"},
            {**set1, "lag": "andrews", "nonoverlap": 1.0},
        ]
        # every step is a candidate the judge takes
        df = pd.DataFrame(
            {
                "p_lag_h": [0.01],
                "p_andrews": [0.03],
                "baselines_set1": [True],
                "span_t_min": [0.7],
                "joint_span_t": [1.7],
                "half_life_pass": [True],
                "tstat_nonoverlap": [1.2],
            }
        )
        assert [bool(G.judge(df, **cand)[0]) for _, cand in ts] == [True] * 6
        assert bool(G.judge(df, **joint)[0]) is True
        assert bool(G.judge(df.assign(joint_span_t=1.6), **joint)[0]) is False
        # a run without the joint regression fails, as it does in the screen
        assert bool(G.judge(df.assign(joint_span_t=np.nan), **joint)[0]) is False

    def test_the_baseline_rule_alternatives_of_a_candidate(self):
        cand = dict(
            lag="andrews", p_max=0.067, baseline="joint", span_t=1.5, nonoverlap=1.282
        )
        alts = G.baseline_alternatives(cand)
        labels = [label for label, _ in alts]
        assert labels[0] == "IC + spanning (set 1)"
        assert "each baseline's spanning t > 1" in labels
        assert "joint spanning t > 1.645" in labels
        # the candidate's own threshold joins its rule's ladder, and only its row is marked
        assert [x for x in labels if "(candidate)" in x] == [
            "joint spanning t > 1.5 (candidate)"
        ]
        assert "each baseline's spanning t > 1.5" not in labels
        # nothing but the baseline rule and its minimum t moves
        for _, alt in alts:
            assert {k: alt[k] for k in ("lag", "p_max", "nonoverlap")} == {
                k: cand[k] for k in ("lag", "p_max", "nonoverlap")
            }

    def test_a_studys_report_names_the_candidate_rule_sets(self, tmp_path, monkeypatch):
        monkeypatch.setattr(H, "planted_runs_root", lambda: tmp_path)
        cfg = planted_study.StudyConfig(name="s")
        assert planted_study.judged_under(cfg) == ""  # a study under the repo's config
        cfg.root.mkdir()
        (cfg.root / "gate_rules.yaml").write_text(yaml.safe_dump({"gate_rules": RULES}))
        text = planted_study.judged_under(cfg)
        assert "screen rule set 2" in text and "review rule set 2" in text
        assert text in planted_study.render({}, cfg)

    def test_a_long_biased_score_is_a_second_null(self, sim_path):
        ts = plant(sim_path, "time_series", 0.0, seed=3)
        biased = planted_study.with_bias(ts, 1.0)
        assert planted_study.with_bias(ts, 0.0) is ts
        # the same score one standard deviation up: long about 84 % of the time ...
        pd.testing.assert_frame_equal(biased.score, ts.score + 1.0)
        share_long = float((biased.score > 0).to_numpy()[ts.score.notna()].mean())
        assert 0.80 < share_long < 0.88
        # ... and no edge planted: the push is the null's
        assert not biased.push.any() and biased.k == 0.0
        # a cross-sectional score is demeaned each day: a shift would change nothing
        xs = plant(sim_path, "cross_sectional", 0.0, seed=3)
        assert planted_study.with_bias(xs, 1.0) is xs

    def test_a_long_biased_study_runs_the_screen_and_review_only(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.setattr(H, "planted_runs_root", lambda: tmp_path)
        cfg = planted_study.StudyConfig(name="b", score_bias=1.0)  # stages: all four
        with pytest.raises(ValueError, match="long-biased study"):
            planted_study.run(cfg)
        assert not (tmp_path / "b").exists()  # refused before anything is written

    def test_a_candidates_false_pass_is_the_worst_over_universes_and_nulls(self):
        def runs(universe, ic, bias, p_values, span=2.0):
            return [
                {
                    "universe": universe,
                    "scope": "time_series",
                    "target_ic": ic,
                    "score_bias": bias,
                    "p_lag_h": p,
                    "baselines_set1": True,
                    "span_t_min": span,
                    "half_life_pass": True,
                    "tstat_nonoverlap": 3.0,
                }
                for p in p_values
            ]

        df = pd.DataFrame(
            runs("a", 0.0, 0.0, [0.01, 0.5, 0.5, 0.5])  # zero-mean null: 1 of 4 passes
            + runs("b", 0.0, 0.0, [0.5, 0.5])
            + runs("a", 0.05, 0.0, [0.01, 0.01])  # planted: all pass
            + runs("b", 0.05, 0.0, [0.01, 0.5])
            # the long-biased null: a significant IC every time, no spanning alpha in "b"
            + runs("a", 0.0, 1.0, [0.01, 0.01])
            + runs("b", 0.0, 1.0, [0.01, 0.01], span=0.2)
        )
        loose = dict(lag="lag_h", p_max=0.05, baseline="each", span_t=0.0)
        row = G.candidate_row(df, {**loose, "nonoverlap": None})
        assert (row["fp_a"], row["fp_b"], row["fp_pooled"]) == (0.25, 0.0, 1 / 6)
        assert (row["fp_b1_a"], row["fp_b1_b"], row["fp_b1_pooled"]) == (1.0, 1.0, 1.0)
        assert row["fp_max"] == 1.0  # the biased null is the binding one
        assert row["pw_0.05"] == 0.75 and row["power_mean"] == 0.75
        assert "pw_b1_0.05" not in row  # no long-biased plants were run
        strict = G.candidate_row(df, {**loose, "span_t": 1.0, "nonoverlap": None})
        assert (strict["fp_b1_a"], strict["fp_b1_b"], strict["fp_max"]) == (
            1.0,
            0.0,
            1.0,
        )
        assert G.bias_tag(0.0) == "" and G.bias_tag(2.0) == "b2_"


def _screen_rows(universe, scope, ic, n, n_pass, gate_rules=2, p_max=0.067):
    """``n`` saved screen rows of one cell, the first ``n_pass`` of them passing."""
    rows = []
    for rep in range(n):
        ok = rep < n_pass
        rows.append(
            {
                "stage": "screen",
                "universe": universe,
                "scope": scope,
                "target_ic": ic,
                "rep": rep,
                "gate_rules": gate_rules,
                "would_pass": ok,
                "p": 0.01 if ok else 0.5,
                "p_max": p_max,
                "fdr_pass": ok,
                "baselines_pass": ok,
                "half_life_pass": True,
                "nonoverlap_pass": ok if gate_rules > 1 else None,
                "baseline_span_t": {"equal_weight": 2.0},
                "baselines_failed": [],
                "baseline_ic": {"equal_weight": 0.0},
                "incremental_p": 0.5,
                "incremental_ic": 0.0,
                "ic": ic,
                "tstat": 2.0 if ok else 0.1,
                "sharpe_signal_net": 0.5,
                "sharpe_long_only_net": 0.4,
                "sharpe_equal_weight": 0.4,
            }
        )
    return rows


class TestRuleSetPowerTable:
    """The quick-screen table the research lead reads for a rule set in force."""

    @pytest.fixture
    def root(self, tmp_path, monkeypatch):
        monkeypatch.setattr(H, "planted_runs_root", lambda: tmp_path)
        return tmp_path

    @staticmethod
    def live_block():
        return copy.deepcopy(load_factory_config().raw["gate_rules"])

    @staticmethod
    def study(root, name, scope, *, block="live", rows=None, gate_rules=2, **over):
        cfg = planted_study.StudyConfig(
            name=name,
            universes=("track_a",),
            scopes=(scope,),
            ics=(0.05,),
            reps=4,
            null_reps=6,
            **over,
        )
        (root / name).mkdir()
        (root / name / "config.json").write_text(json.dumps(dataclasses.asdict(cfg)))
        if block == "live":
            block = TestRuleSetPowerTable.live_block()
        if block is not None:
            (root / name / "gate_rules.yaml").write_text(
                yaml.safe_dump({"gate_rules": block})
            )
        if rows is None:
            rows = _screen_rows("track_a", scope, 0.0, 6, 0, gate_rules) + _screen_rows(
                "track_a", scope, 0.05, 4, 3, gate_rules
            )
        rows = rows + [{"stage": "review", "universe": "track_a", "scope": scope}]
        (root / name / "results.jsonl").write_text(
            "\n".join(json.dumps(r) for r in rows)
        )

    def test_the_table_is_the_verdicts_of_the_saved_runs(self, root, tmp_path):
        from alpha_research.lead import prior as lead_prior
        from alpha_research.planted.marker import BANNER

        self.study(root, "ts", "time_series")
        self.study(
            root, "xs", "cross_sectional", block=None
        )  # run under the repo config
        out = planted_study.rule_set_power(
            ["ts", "xs"], 2, tmp_path / "out" / "set2.md"
        )
        text = out.read_text()
        assert BANNER in text
        assert "rule-set-power --rule-set 2 --names ts xs" in text
        assert (
            "the repo config at run time" in text and "kept beside the results" in text
        )
        # the rules it states are the config's set 2
        assert "| minimum t of the non-overlapping subsample | 1.282" in text
        assert "| baseline rule, time series                 | spanning_joint" in text
        # the research lead's reader takes it as it is
        table = lead_prior.load_power_table(out, tests=("screen",))
        for scope in ("time_series", "cross_sectional"):
            grid = table[("screen", "track_a", scope)]
            # 0 of 6 without an edge, 3 of 4 at IC 0.05; at 7 trials p*7 is past the limit
            assert grid == [
                (0.0, {"power": 0.0, "power_n3": 0.0, "power_n7": 0.0}),
                (0.05, {"power": 0.75, "power_n3": 0.75, "power_n7": 0.0}),
            ]
        assert "nonoverlap_ok" in text
        # the same studies give the same bytes
        again = planted_study.rule_set_power(["ts", "xs"], 2, tmp_path / "again.md")
        assert again.read_bytes() == out.read_bytes()

    def test_a_table_of_rule_set_1_has_no_fourth_check(self, root, tmp_path):
        self.study(root, "old", "time_series", block=None, gate_rules=1)
        out = planted_study.rule_set_power(["old"], 1, tmp_path / "set1.md")
        text = out.read_text()
        assert "nonoverlap_ok" not in text and "not a pass condition" in text
        assert "| IC t-stat method                           | newey_west_lag_h" in text

    @pytest.mark.parametrize(
        "case, match",
        [
            ("other_values", "judged under ScreenRules"),
            ("no_such_set_kept", "define no screen rule set 2"),
            ("rows_under_set_1", "judged under rule set\\(s\\) \\[1\\], not 2"),
            ("incomplete", "is incomplete"),
            ("other_p_limit", "p limit other than 0.067"),
            ("long_biased", "long-biased study"),
            ("same_cell_twice", "is in both a and b"),
            ("not_defined", "defines no screen rule set 4"),
            ("no_study", "no saved study"),
            ("no_screens", "no screen rows"),
        ],
    )
    def test_a_study_that_is_not_the_rule_set_is_refused(
        self, root, tmp_path, case, match
    ):
        names, version = ["a"], 2
        if case == "other_values":  # the test file's own set 2: another minimum t
            self.study(root, "a", "time_series", block=RULES)
        elif case == "no_such_set_kept":
            self.study(root, "a", "time_series", block={"screen": {"current": 1}})
        elif case == "rows_under_set_1":
            self.study(root, "a", "time_series", gate_rules=1)
        elif case == "incomplete":
            rows = _screen_rows("track_a", "time_series", 0.0, 6, 0) + _screen_rows(
                "track_a", "time_series", 0.05, 3, 3
            )
            self.study(root, "a", "time_series", rows=rows)
        elif case == "other_p_limit":
            rows = _screen_rows(
                "track_a", "time_series", 0.0, 6, 0, p_max=0.05
            ) + _screen_rows("track_a", "time_series", 0.05, 4, 3, p_max=0.05)
            self.study(root, "a", "time_series", rows=rows)
        elif case == "long_biased":
            self.study(root, "a", "time_series", score_bias=1.0)
        elif case == "same_cell_twice":
            self.study(root, "a", "time_series")
            self.study(root, "b", "time_series")
            names = ["a", "b"]
        elif case == "not_defined":
            self.study(root, "a", "time_series")
            version = 4
        elif case == "no_screens":
            self.study(root, "a", "time_series", rows=[])
        out = tmp_path / "refused.md"
        with pytest.raises(ValueError, match=match):
            planted_study.rule_set_power(names, version, out)
        assert not out.exists()  # nothing is written for a refused study

    def test_the_command_writes_the_table_or_says_why_not(self, root, tmp_path, capsys):
        from alpha_research.planted.__main__ import main as planted_main

        self.study(root, "ts", "time_series")
        out = tmp_path / "set2.md"
        args = ["rule-set-power", "--rule-set", "2", "--out", str(out), "--names"]
        assert planted_main(args + ["ts"]) == 0 and out.exists()
        assert planted_main(args + ["ts", "ts"]) == 1
        assert (
            "ERROR: track_a / time_series is in both ts and ts"
            in capsys.readouterr().out
        )

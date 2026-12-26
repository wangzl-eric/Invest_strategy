"""Screen rule set 4 and review rule set 5 (G300, owner decision DX195, 2026-12-24).

Five rules for future tests only: cash interest at 1/252 a session, a switch must beat
its own ungated version, a zero target is sold in full, a card's own earlier tries count
without lowering the bar, and the review's equal-weight book holds listed funds only.
Every market here is made up (code checks, DX155). Sets 1 and 2 are pinned by
``up29_golden.py``; set 3 and the old equal-weight book by ``g300_golden.py``.
"""

from __future__ import annotations

import dataclasses
import json

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_research.factory import config as factory_config_module
from alpha_research.factory.config import (
    FactoryConfigError,
    ReviewRules,
    ScreenRules,
    load_factory_config,
)
from alpha_research.review.engine import equal_weight_baseline
from alpha_research.review.pipeline import review_equal_weight
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.evaluate import (
    banded_held,
    empty_book_days,
    evaluate,
    label_index,
    portfolio_returns,
    risk_free_daily,
)
from alpha_research.signals.ledger import SignalLedger
from alpha_research.signals.registry import compute_scores
from alpha_research.signals.report import render_verdict
from alpha_research.signals.screen import require_switch_declared, screen
from alpha_research.signals.spec import SignalManifest
from tests.conftest import LIVE_FACTORY_CONFIG_PATH
from tests.unit import g300_golden as golden
from tests.unit.signal_fixtures import TICKERS, cleared, market, regime_market
from tests.unit.test_up29_rule_set_3 import _same

pytestmark = pytest.mark.unit

CLOCK = "2013-12-31"


# ---------------------------------------------------------------------------
# signals the tests name as module:function
# ---------------------------------------------------------------------------


def gated_carry(bundle: SignalBundle, params) -> pd.DataFrame:
    """The planted score, switched off (0 for every name) where the flag is 0."""
    return bundle.curve("carry") * bundle.curve("slope")


def doubled_carry(bundle: SignalBundle, params) -> pd.DataFrame:
    """A "switch" that changes nothing: the same book after gross normalisation."""
    return bundle.curve("carry") * 2.0


def _random_switch_market(seed: int = 3) -> SignalBundle:
    """``market()`` with a monthly on/off flag that knows nothing about the edge."""
    bundle = market(seed=seed)
    carry = bundle.curve("carry")
    months = carry.index.to_period("M")
    rng = np.random.default_rng(101)
    on = dict(zip(months.unique(), rng.integers(0, 2, months.nunique())))
    flag = pd.DataFrame(
        {c: [float(on[m]) for m in months] for c in carry.columns}, index=carry.index
    )
    data = {k: dict(v) for k, v in bundle.data.items()}
    data["futures_curve"] = {"carry": carry, "slope": flag}
    return SignalBundle(research_clock=bundle.research_clock, data=data)


SWITCH = {
    "ungated": {
        "fn": "tests.unit.signal_fixtures:curve_field",
        "params": {"field": "carry"},
    },
    "why": "flat in the months where the flag is off",
}


def _spec(scope: str = "cross_sectional", gate_rules: int = 4, **over):
    return SignalManifest.model_validate(
        {
            "signal_id": "planted_switch",
            "family": "test_family",
            "idea_ids": ["IDEA-901"],
            "scope": scope,
            "primary_horizon": 21,
            "rebalance_days": 5,
            "signal_fn": "tests.unit.test_g300_rule_sets:gated_carry",
            "inputs": [{"kind": "etf_bars", "ids": TICKERS}],
            "target_universe": TICKERS,
            "gate_rules": gate_rules,
            **over,
        }
    )


@pytest.fixture
def cfg():
    """The repo's config as it is."""
    return load_factory_config(LIVE_FACTORY_CONFIG_PATH)


@pytest.fixture
def current_screen_sets(monkeypatch, tmp_path):
    """The repo's gate rule sets as they are, with the version-1 universe (the made-up
    tickers are on no tradable list)."""
    raw = yaml.safe_load(LIVE_FACTORY_CONFIG_PATH.read_text())
    raw["universe_rules"]["current"] = 1
    path = tmp_path / "factory_config.yaml"
    path.write_text(yaml.safe_dump(raw, sort_keys=False))
    monkeypatch.setattr(factory_config_module, "CONFIG_PATH", path)


@pytest.fixture
def ledger(test_db):
    return SignalLedger(session=test_db)


# ---------------------------------------------------------------------------
# the rule sets, value by value
# ---------------------------------------------------------------------------

#: every field of every earlier screen set, the new ones at what those sets always did
BEFORE = {
    "cash_accrual": "days_360",
    "switch_rule": None,
    "switch_spanning_min_tstat": None,
    "zero_target": "band_edge",
    "own_tries": "as_recorded",
}
SCREEN_1 = {
    "version": 1,
    "time_series_baseline_rule": "ic_and_spanning",
    "time_series_spanning_min_tstat": 0.0,
    "time_series_bh_adjusted_p_max": None,
    "ic_tstat_method": "newey_west_lag_h",
    "nonoverlap_tstat_min": None,
    "no_trade_band": None,
    "cost_model": "flat",
    "cost_floor_bps": None,
    "cost_missing_bps": None,
    "cost_stress_multiple": None,
    **BEFORE,
}
SCREEN_2 = {
    **SCREEN_1,
    "version": 2,
    "time_series_baseline_rule": "spanning_joint",
    "time_series_spanning_min_tstat": 1.645,
    "ic_tstat_method": "newey_west_andrews",
    "nonoverlap_tstat_min": 1.282,
}
SCREEN_3 = {
    **SCREEN_2,
    "version": 3,
    "no_trade_band": 0.25,
    "cost_model": "etf_measured",
    "cost_floor_bps": 2.0,
    "cost_missing_bps": 5.0,
    "cost_stress_multiple": 2.0,
}
REVIEW_1 = {
    "version": 1,
    "min_length_confidence": "fixed_95",
    "drawdown_rule": "absolute",
    "drawdown_reference": "equal_weight_baseline",
    "max_excess_drawdown": None,
    "equal_weight_baseline": "all_columns",
}
REVIEW_2 = {
    **REVIEW_1,
    "version": 2,
    "drawdown_rule": "relative_long_only",
    "drawdown_reference": "benchmark",
    "max_excess_drawdown": -0.10,
}
REVIEW_4 = {**REVIEW_2, "version": 4, "min_length_confidence": "evidence_tier"}


def test_the_earlier_rule_sets_are_value_for_value_what_they_were(cfg):
    for want in (SCREEN_1, SCREEN_2, SCREEN_3):
        assert dataclasses.asdict(cfg.screen_rules(want["version"])) == want
    for want in (REVIEW_1, REVIEW_2, REVIEW_4):
        assert dataclasses.asdict(cfg.review_rules(want["version"])) == want


def test_set_4_is_set_3_plus_four_rules_and_set_5_is_set_4_plus_one(cfg):
    assert dataclasses.asdict(cfg.screen_rules(4)) == {
        **SCREEN_3,
        "version": 4,
        "cash_accrual": "sessions_252",
        "switch_rule": "spanning_joint_with_ungated",
        "switch_spanning_min_tstat": 1.645,
        "zero_target": "full_exit",
        "own_tries": "count_only",
    }
    assert dataclasses.asdict(cfg.review_rules(5)) == {
        **REVIEW_4,
        "version": 5,
        "equal_weight_baseline": "listed_only",
    }
    assert (cfg.screen_rules_version(), cfg.review_rules_version()) == (4, 5)


@pytest.mark.parametrize(
    "bad",
    [
        {"cash_accrual": "calendar"},
        {"switch_rule": "spanning_joint_with_ungated"},  # no minimum t
        {"switch_spanning_min_tstat": 1.645},  # no rule
        {"switch_rule": "other", "switch_spanning_min_tstat": 1.645},
        {"zero_target": "half"},
        {"own_tries": "dropped"},
    ],
)
def test_a_rule_set_with_a_wrong_value_is_refused(bad):
    with pytest.raises(FactoryConfigError):
        ScreenRules(version=9, **bad)
    with pytest.raises(FactoryConfigError):
        ReviewRules(version=9, equal_weight_baseline="listed")


def test_set_3_and_the_old_equal_weight_book_give_the_pinned_numbers():
    want = json.loads(golden.GOLDEN.read_text())
    got = json.loads(json.dumps(golden.payload(), sort_keys=True))
    assert sorted(got) == sorted(want)
    for key in want:
        _same(got[key], want[key], key)


# ---------------------------------------------------------------------------
# 1. cash
# ---------------------------------------------------------------------------


def test_a_year_of_sessions_earns_the_annual_rate_under_set_4(cfg):
    idx = pd.bdate_range("2020-01-02", periods=252)
    bundle = SignalBundle(
        research_clock=idx[-1],
        data={"fred": {"value": pd.DataFrame({"DTB3": 5.04}, index=idx)}},
    )
    new = risk_free_daily(bundle, idx, days=cfg.screen_rules(4).cash_days)
    old = risk_free_daily(bundle, idx, days=cfg.screen_rules(3).cash_days)
    assert new.sum() == pytest.approx(0.0504)
    assert old.sum() == pytest.approx(0.0504 * 252 / 360)
    assert risk_free_daily(bundle, idx).equals(old)  # the default is the old rate


# ---------------------------------------------------------------------------
# 3. a zero target
# ---------------------------------------------------------------------------


def test_a_zero_target_leaves_nothing():
    idx = pd.bdate_range("2020-01-02", periods=6)
    target = pd.DataFrame(
        {"A": [1.0, 1.0, 0.0, 0.0, 0.0, 0.0], "B": [-1.0, -1.0, 0.0, 0.0, 0.0, 0.0]},
        idx,
    )
    band = pd.Series(0.25, idx)
    old = banded_held(target, 1, band)
    assert old.iloc[-1].tolist() == [0.25, -0.25]  # set 3 keeps a band's width
    can = pd.DataFrame(True, idx, ["A", "B"])
    new = banded_held(target, 1, band, exit_zero=can)
    assert new.iloc[-1].tolist() == [0.0, 0.0]
    assert new.iloc[:2].equals(old.iloc[:2])  # entries still go to the band's edge
    # an instrument that cannot trade that day keeps the set-3 rule until it can
    can.loc[idx[2], "A"] = False
    waits = banded_held(target, 1, band, exit_zero=can)
    assert waits.loc[idx[2], "A"] == 0.25 and waits.loc[idx[3], "A"] == 0.0
    r_oo = pd.DataFrame(0.01, idx, ["A", "B"])
    kwargs = dict(rebalance_days=1, cost_bps=5.0, self_financing=True, band=band)
    full = portfolio_returns(target, r_oo, band * 0, full_exit=True, **kwargs)
    part = portfolio_returns(target, r_oo, band * 0, **kwargs)
    assert full["turnover"].sum() == pytest.approx(part["turnover"].sum() + 0.5)


# ---------------------------------------------------------------------------
# 4. the card's own earlier tries
# ---------------------------------------------------------------------------


def _row(ledger, spec_hash, p, ideas, verdict="EDA_LOOK"):
    ledger.record(
        signal_id=f"look_{spec_hash}",
        family="test_family",
        spec_hash=spec_hash,
        evidence_tier="novel",
        primary_horizon=21,
        research_clock=CLOCK,
        p_value=p,
        verdict=verdict,
        idea_ids=ideas,
    )


def test_a_cards_own_looks_count_and_do_not_lower_the_bar(ledger):
    for i in range(3):
        _row(ledger, f"own{i}", 1e-6, "IDEA-901")
    plain = ledger.bh_adjust("test_family", "new", 0.03)
    assert plain["bh_adjusted_p"] == pytest.approx(0.03)  # the looks lower the bar
    assert "n_own_count_only" not in plain
    counted = ledger.bh_adjust("test_family", "new", 0.03, count_only_ids=["IDEA-901"])
    assert counted["n_family_specs"] == plain["n_family_specs"] == 4
    assert counted["n_own_count_only"] == 3
    # exactly what a family of three ones gives
    assert counted["bh_adjusted_p"] == pytest.approx(0.12)


def test_another_cards_rows_keep_their_p(ledger):
    _row(ledger, "own", 1e-6, "IDEA-901,IDEA-903")
    _row(ledger, "other", 1e-6, "IDEA-902")
    _row(ledger, "look_alike", 1e-6, "IDEA-9010")
    got = ledger.bh_adjust("test_family", "new", 0.03, count_only_ids=["IDEA-901"])
    assert got["n_own_count_only"] == 1
    assert got["bh_adjusted_p"] == pytest.approx(0.03 * 4 / 3)
    assert ledger.specs_naming("test_family", []) == set()


# ---------------------------------------------------------------------------
# 2. a switch: the spec
# ---------------------------------------------------------------------------


def test_the_switch_block_is_in_the_hash_only_when_declared():
    plain = _spec()
    switched = _spec(switch=SWITCH)
    assert "switch" not in yaml.safe_load(plain.to_yaml())
    assert plain.spec_hash() != switched.spec_hash()
    reworded = _spec(switch={**SWITCH, "why": "another sentence"})
    assert reworded.spec_hash() == switched.spec_hash()  # prose, like the thesis
    other = {**SWITCH, "ungated": {**SWITCH["ungated"], "params": {"field": "slope"}}}
    assert _spec(switch=other).spec_hash() != switched.spec_hash()
    back = SignalManifest.model_validate(yaml.safe_load(switched.to_yaml()))
    assert back.spec_hash() == switched.spec_hash()


@pytest.mark.parametrize(
    "switch",
    [
        {"ungated": SWITCH["ungated"]},  # no why
        {**SWITCH, "why": "  "},
        {"why": "x"},  # no ungated version
        {**SWITCH, "extra": 1},
        {  # the spec itself is not its ungated version
            "ungated": {"fn": "tests.unit.test_g300_rule_sets:gated_carry"},
            "why": "x",
        },
    ],
)
def test_a_switch_without_its_ungated_version_is_refused(switch):
    with pytest.raises(ValueError):
        _spec(switch=switch)


def test_an_earlier_rule_set_does_not_read_a_switch(cfg):
    bundle = regime_market()
    m = _spec(gate_rules=3, switch=SWITCH)
    with pytest.raises(ValueError, match="does not read"):
        evaluate(m, bundle, compute_scores(m, bundle), rules=cfg.screen_rules(3))


# ---------------------------------------------------------------------------
# 2. a switch: planted cases
# ---------------------------------------------------------------------------


def _run(cfg, bundle, **over):
    m = _spec(switch=SWITCH, **over)
    frames: dict = {}
    out = evaluate(
        m,
        bundle,
        compute_scores(m, bundle),
        capture=frames.__setitem__,
        rules=cfg.screen_rules(4),
    )
    return out, frames


@pytest.mark.parametrize("scope", ["cross_sectional", "time_series"])
def test_a_switch_with_skill_passes(cfg, scope):
    # the planted score is right in even months and inverted in odd ones; the flag knows
    out, frames = _run(cfg, regime_market(), scope=scope)
    assert out["switch"]["passed"] is True, out["switch"]
    assert out["baseline_rule"] == {
        "rule": "spanning_joint",
        "spanning_min_tstat": 1.645,
    }
    assert "ungated" in out["baselines"] and out["beats_baselines"] is True
    assert "ungated" in out["spanning_vs_baselines"]["regressors"]
    assert "baseline_portfolio_ungated" in frames and "ungated_scores" in frames


def test_a_switch_without_skill_does_not_pass(cfg):
    # the score itself is very good; the flag is a coin toss
    out, _ = _run(cfg, _random_switch_market())
    assert out["portfolios"]["signal"]["net"]["sharpe"] > 1.0
    assert out["switch"]["passed"] is False
    assert out["beats_baselines"] is False


def test_a_switch_that_changes_nothing_does_not_pass(cfg):
    out, _ = _run(
        cfg, market(), signal_fn="tests.unit.test_g300_rule_sets:doubled_carry"
    )
    assert out["switch"]["passed"] is False
    assert "reproduce" in out["switch"]["reason"]


def test_a_spec_without_a_switch_reads_as_under_set_3_apart_from_the_new_keys(cfg):
    bundle = market(n=900, edge=0.2)
    m = _spec(signal_fn="tests.unit.signal_fixtures:planted_signal")
    out = evaluate(m, bundle, compute_scores(m, bundle), rules=cfg.screen_rules(4))
    assert "switch" not in out and "ungated" not in out["baselines"]
    assert out["baseline_rule"]["rule"] == "ic_and_spanning"
    assert out["cash_accrual"] == "sessions_252"
    assert out["zero_target"] == "full_exit"


# ---------------------------------------------------------------------------
# 2. a switch: the refusal, and a recorded screen under set 4
# ---------------------------------------------------------------------------


def test_a_book_that_goes_empty_is_found(cfg):
    bundle = regime_market()
    m = _spec()
    scores = compute_scores(m, bundle)
    prices = label_index(bundle, TICKERS, "etf")
    days = empty_book_days(scores, prices)
    assert len(days) > 500 and set(days.month % 2) == {1}
    plain = _spec(signal_fn="tests.unit.signal_fixtures:planted_signal")
    assert len(empty_book_days(compute_scores(plain, market()), prices)) == 0
    # all names at the same non-zero score is an empty book too, rounding or not
    assert len(empty_book_days(scores.mask(scores == 0, 0.1), prices)) == len(days)


def test_the_refusal_is_for_cross_sectional_specs_without_the_block(cfg):
    bundle = regime_market()
    m = _spec()
    scores = compute_scores(m, bundle)
    with pytest.raises(ValueError, match="whole target book is empty"):
        require_switch_declared(m, cfg.screen_rules(4), bundle, scores)
    require_switch_declared(m, cfg.screen_rules(3), bundle, scores)  # not set 3
    require_switch_declared(_spec("time_series"), cfg.screen_rules(4), bundle, scores)
    require_switch_declared(_spec(switch=SWITCH), cfg.screen_rules(4), bundle, scores)


def test_a_recorded_screen_is_refused_before_anything_is_written(
    current_screen_sets, ledger, tmp_path
):
    m = _spec()
    root = tmp_path / "runs"
    with pytest.raises(ValueError, match="declare `switch:"):
        screen(
            m,
            clock=CLOCK,
            ledger=ledger,
            root=root,
            bundle=regime_market(),
            precheck=cleared(m),
        )
    assert ledger.family_summary("test_family").empty and not root.exists()


def test_a_recorded_switch_screen_under_set_4_and_its_replay(
    current_screen_sets, ledger, tmp_path
):
    for i in range(3):
        _row(ledger, f"own{i}", 1e-9, "IDEA-901")
    m = _spec(switch=SWITCH)
    out = screen(
        m,
        clock=CLOCK,
        ledger=ledger,
        root=tmp_path,
        bundle=regime_market(),
        precheck=cleared(m),
        stages=False,
    )
    assert out["gate_rules"] == 4 and out["ledger"]["recorded"]
    assert out["checks"]["baselines"]["required"][-1] == "ungated"
    assert out["fdr"]["n_own_count_only"] == 3 and out["fdr"]["n_family_specs"] == 4
    p = out["primary"]["p_one_sided"]
    assert out["fdr"]["bh_adjusted_p"] == pytest.approx(min(1.0, 4 * p))
    text = (tmp_path / m.signal_id / m.spec_hash() / "verdict.md").read_text()
    assert "**Switch**" in text and "**Zero target**" in text and "/ 252" in text
    assert "3 other specs of the family name the same card" in text
    assert "(rule set 4)" in text
    saved = json.loads(
        (tmp_path / m.signal_id / m.spec_hash() / "signal_eval.json").read_text()
    )
    bundle = regime_market().truncate(CLOCK)
    again = evaluate(m, bundle, compute_scores(m, bundle))
    for key, value in json.loads(json.dumps(again, default=str)).items():
        _same(saved[key], value, key)


@pytest.mark.parametrize("gate_rules", [1, 2, 3])
def test_a_screen_saved_under_an_earlier_set_replays_to_its_verdict(
    cfg, ledger, tmp_path, gate_rules
):
    m = _spec(
        "time_series",
        gate_rules=gate_rules,
        signal_fn="tests.unit.signal_fixtures:planted_signal",
    )
    out = screen(
        m,
        clock=CLOCK,
        ledger=ledger,
        root=tmp_path,
        bundle=market(n=900, edge=0.2),
        record=False,
        stages=False,
        config=cfg,
    )
    bundle = market(n=900, edge=0.2).truncate(CLOCK)
    again = evaluate(
        m, bundle, compute_scores(m, bundle), rules=cfg.screen_rules(gate_rules)
    )
    for key, value in json.loads(json.dumps(again, default=str)).items():
        _same(out[key], value, key)
    for key in ("cash_accrual", "zero_target", "switch"):
        assert key not in again
    assert "Zero target" not in render_verdict(m, out)


# ---------------------------------------------------------------------------
# 5. the review's equal-weight book
# ---------------------------------------------------------------------------


def test_a_fund_that_lists_late_gets_no_slot_before_it_lists():
    px = golden.late_listing_prices()
    listed = px["BBB"].first_valid_index()
    old = equal_weight_baseline(px).weights
    new = equal_weight_baseline(px, listed_only=True).weights
    before = new.index < listed
    assert set(old.loc[before, "BBB"]) == {0.5} and set(old.loc[before, "AAA"]) == {0.5}
    assert set(new.loc[before, "BBB"]) == {0.0} and set(new.loc[before, "AAA"]) == {1.0}
    # it joins at the first rebalance after its listing, not on its listing day
    joined = new.index[new["BBB"] > 0][0]
    assert listed < joined <= listed + pd.Timedelta(days=45)
    assert set(new.loc[joined:, "AAA"]) == {0.5} and set(new.loc[joined:, "BBB"]) == {
        0.5
    }


def test_under_set_5_the_book_starts_on_the_strategys_first_day(cfg):
    px = golden.late_listing_prices()
    weights = pd.DataFrame(np.nan, index=px.index, columns=px.columns)
    weights.iloc[300:] = 0.5
    new = review_equal_weight(cfg.review_rules(5), weights, px, "monthly", {})
    old = review_equal_weight(cfg.review_rules(4), weights, px, "monthly", {})
    assert new.daily_returns.index[0] == px.index[301]
    assert old.daily_returns.index[0] == px.index[1]
    assert new.weights["AAA"].iloc[0] == 1.0

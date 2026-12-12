"""Screen rule set 3 (UP-29, owner decision DX95): no-trade band, measured ETF cost, 2x line.

Sets 1 and 2 must give what they gave before set 3 existed (the golden file); set 3's band,
cost table, floor, missing-ETF cost and cost-stress line each get a known answer.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_research.backtests.costs import screen_costs as sc
from alpha_research.factory.config import (
    SCREEN_RULES_V1,
    FactoryConfigError,
    ScreenRules,
)
from alpha_research.signals.evaluate import (
    band_width,
    banded_held,
    evaluate,
    held,
    measured_cost,
    portfolio_returns,
    scale_cost,
)
from alpha_research.signals.paper_table import screen_raw_sharpe
from alpha_research.signals.report import rule_set_3_cost_lines
from tests.unit import up29_golden as golden
from tests.unit.signal_fixtures import TICKERS, market

pytestmark = pytest.mark.unit

REPO = Path(__file__).resolve().parents[2]
CANDIDATE = REPO / "docs" / "calibration" / "UP-29_candidate_rule_set_3.yaml"
SET_3 = dataclasses.replace(
    golden.SET_2,
    version=3,
    no_trade_band=0.25,
    cost_model="etf_measured",
    cost_floor_bps=2.0,
    cost_missing_bps=5.0,
    cost_stress_multiple=2.0,
)


# ---------------------------------------------------------------------------
# Sets 1 and 2: the numbers they gave before set 3 existed
# ---------------------------------------------------------------------------


def _same(got, want, path="$"):
    """Equal keys and strings; numbers equal to 1e-9 relative (another BLAS may round
    the last bits of a regression differently, never a key or a verdict)."""
    if isinstance(want, dict):
        assert isinstance(got, dict) and list(got) == list(want), path
        for k in want:
            _same(got[k], want[k], f"{path}.{k}")
    elif isinstance(want, list):
        assert isinstance(got, list) and len(got) == len(want), path
        for i, (g, w) in enumerate(zip(got, want)):
            _same(g, w, f"{path}[{i}]")
    elif isinstance(want, bool) or want is None or isinstance(want, str):
        assert got == want, path
    else:
        assert isinstance(got, (int, float)) and not isinstance(got, bool), path
        if math.isnan(want):
            assert math.isnan(got), path
        else:
            assert got == pytest.approx(want, rel=1e-9, abs=1e-12), path


def test_rule_sets_1_and_2_give_the_pinned_numbers():
    want = json.loads(golden.GOLDEN.read_text())
    got = json.loads(json.dumps(golden.payload(), sort_keys=True))
    assert sorted(got) == sorted(want)
    for key in want:
        _same(got[key], want[key], key)


def test_sets_1_and_2_have_no_set_3_setting():
    for rules in (SCREEN_RULES_V1, golden.SET_2):
        assert rules.no_trade_band is None and rules.cost_model == "flat"
        assert rules.cost_floor_bps is None and rules.cost_missing_bps is None
        assert rules.cost_stress_multiple is None


# ---------------------------------------------------------------------------
# The rule set's fields
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "over",
    [
        {"no_trade_band": 0.0},
        {"no_trade_band": 1.0},
        {"no_trade_band": float("nan")},
        {"cost_model": "per_trade"},
        {"cost_model": "etf_measured", "cost_missing_bps": 5.0},  # no floor
        {"cost_model": "etf_measured", "cost_floor_bps": 2.0},  # no missing cost
        {"cost_floor_bps": 2.0},  # a floor without the measured model
        {"cost_stress_multiple": 0.0},
        {"cost_stress_multiple": True},
    ],
)
def test_a_bad_set_3_value_is_refused(over):
    with pytest.raises(FactoryConfigError):
        ScreenRules(version=3, **over)


def test_the_candidate_block_keeps_every_set_2_gate_value(live_factory_config):
    block = yaml.safe_load(CANDIDATE.read_text())["gate_rules"]
    live = live_factory_config.raw["gate_rules"]
    # set 2 (screen and review) as the config holds it. The config has since gained a review
    # rule set for base books (set 3, G108); what this file held is still there unchanged.
    assert block["screen"]["sets"][2] == live["screen"]["sets"][2]
    assert block["review"]["current"] == live["review"]["current"]
    assert block["review"]["sets"] == {2: live["review"]["sets"][2]}
    set3 = dict(block["screen"]["sets"][3])
    costing = {
        k: set3.pop(k)
        for k in (
            "no_trade_band",
            "cost_model",
            "cost_floor_bps",
            "cost_missing_bps",
            "cost_stress_multiple",
        )
    }
    assert set3 == live["screen"]["sets"][2]  # the gates: set 2, value for value
    assert costing == {  # DX95, the owner's choices
        "no_trade_band": 0.25,
        "cost_model": "etf_measured",
        "cost_floor_bps": 2.0,
        "cost_missing_bps": 5.0,
        "cost_stress_multiple": 2.0,
    }
    from alpha_research.planted.harness import candidate_config

    assert candidate_config(CANDIDATE).screen_rules(3) == SET_3


# ---------------------------------------------------------------------------
# The band
# ---------------------------------------------------------------------------


def _idx(n):
    return pd.bdate_range("2020-01-01", periods=n)


def test_the_band_trades_to_its_edge_and_starts_flat():
    idx = _idx(4)
    target = pd.DataFrame({"A": [0.5, 0.45, 0.1, 0.1]}, idx)
    band = pd.Series(0.1, idx)
    w = banded_held(target, 1, band)["A"].tolist()
    # flat -> 0.5 is 0.5 away: trade to 0.5 - 0.1; 0.45 is inside 0.4 +/- 0.1: hold;
    # 0.1 is 0.3 below: trade to 0.1 + 0.1; then inside: hold
    assert w == pytest.approx([0.4, 0.4, 0.2, 0.2])


def test_a_target_that_drops_to_zero_leaves_b_held():
    # 4-ETF book, all returns valid: b = 0.25 / 4 = 0.0625. A's target goes 0.25 -> 0.
    # Flat -> 0.25 trades to the edge 0.1875; then 0 is 0.1875 away, so A trades to 0 + b
    # and keeps min(b, w - b) = 0.0625 until its target moves again (an event book is
    # never flat between events; design note, "A target that drops to 0").
    idx = _idx(4)
    r = pd.DataFrame(0.01, idx, list("ABCD"))
    b = band_width(r, 0.25)
    assert b.tolist() == pytest.approx([0.0625] * 4)
    target = pd.DataFrame(
        {"A": [0.25, 0.0, 0.0, 0.0], "B": 0.25, "C": 0.25, "D": 0.25}, idx
    )
    w = banded_held(target, 1, b)
    assert w["A"].tolist() == pytest.approx([0.1875, 0.0625, 0.0625, 0.0625])
    # the whole book flat at target 0 keeps n * b = 0.25 of unit gross on
    all_off = pd.DataFrame(0.0, idx, list("ABCD"))
    all_off.iloc[0] = 0.25
    w0 = banded_held(all_off, 1, b)
    assert w0.iloc[-1].abs().sum() == pytest.approx(0.25)


def test_the_band_acts_on_rebalance_days_only():
    idx = _idx(6)
    target = pd.DataFrame({"A": [0.5, 1.0, 1.0, -0.5, -0.5, -0.5]}, idx)
    w = banded_held(target, 3, pd.Series(0.1, idx))["A"].tolist()
    assert w == pytest.approx([0.4, 0.4, 0.4, -0.4, -0.4, -0.4])
    # no band: what the screen held before (``held``)
    tight = banded_held(target, 3, pd.Series(0.0, idx))
    pd.testing.assert_frame_equal(tight, held(target, 3))


def test_no_trade_on_a_day_with_no_valid_return():
    idx = _idx(3)
    r = pd.DataFrame({"A": [np.nan, 0.01, 0.01], "B": [np.nan, np.nan, 0.02]}, idx)
    b = band_width(r, 0.25)
    assert b.iloc[0] == np.inf and b.iloc[1] == pytest.approx(0.25)
    assert b.iloc[2] == pytest.approx(0.125)
    w = banded_held(pd.DataFrame({"A": 0.5, "B": 0.5}, idx), 1, b)
    assert w.iloc[0].tolist() == [0.0, 0.0]
    assert w.iloc[1].tolist() == pytest.approx([0.25, 0.25])
    assert w.iloc[2].tolist() == pytest.approx([0.375, 0.375])  # gap 0.25 > b 0.125


def test_turnover_and_cost_come_from_the_banded_book():
    idx = _idx(40)
    rng = np.random.default_rng(1)
    target = pd.DataFrame(rng.uniform(0, 0.5, (40, 2)), idx, ["A", "B"])
    r = pd.DataFrame(rng.normal(0, 0.01, (40, 2)), idx, ["A", "B"])
    rf = pd.Series(0.0, idx)
    b = band_width(r.fillna(0.0) * 0 + 0.01, 0.25)  # n_t = 2: b = 0.125
    pf = portfolio_returns(
        target, r, rf, rebalance_days=1, cost_bps=10.0, self_financing=False, band=b
    )
    w = banded_held(target, 1, b)
    turnover = w.diff().abs().sum(axis=1).shift(2).reindex(pf.index)
    np.testing.assert_allclose(pf["turnover"], turnover)
    np.testing.assert_allclose(pf["gross"] - pf["net"], turnover * 10.0 / 1e4)
    plain = portfolio_returns(
        target, r, rf, rebalance_days=1, cost_bps=10.0, self_financing=False
    )
    assert pf["turnover"].sum() < plain["turnover"].sum()


# ---------------------------------------------------------------------------
# The measured cost
# ---------------------------------------------------------------------------


def _table(tmp_path, rows, date="20261207"):
    d = tmp_path / "tables"
    d.mkdir(exist_ok=True)
    pd.DataFrame(rows, columns=list(sc.COLUMNS)).to_csv(
        d / f"etf_screen_costs_{date}.csv", index=False
    )
    return d


ROWS = [
    ("AAA", 1.0, "published", "2026-12-04", 100.0, 2025),  # cheap: on the floor
    ("BBB", 12.0, "model", "", 50.0, 2025),  # 6 bp half spread
    ("CCC", 0.5, "published", "2026-12-04", 400.0, 2025),
]


def test_cost_is_half_spread_plus_fees_with_a_floor_and_a_missing_cost(tmp_path):
    d = _table(tmp_path, ROWS)
    costs, info = sc.etf_costs(
        ["AAA", "BBB", "CCC", "ZZZ"],
        capital=100_000,
        floor_bps=2.0,
        missing_bps=5.0,
        table=sc.latest_table(d),
    )
    order = 100_000 / 4  # design capital over the spec's four instruments
    fee = sc.commission_bp(np.array([100.0, 50.0, 400.0]), order)
    assert costs["AAA"] == pytest.approx(max(0.5 + fee[0], 2.0), abs=1e-4)
    assert costs["BBB"] == pytest.approx(6.0 + fee[1], abs=1e-4)
    assert costs["CCC"] == pytest.approx(max(0.25 + fee[2], 2.0), abs=1e-4)
    assert costs["ZZZ"] == 5.0
    assert costs["AAA"] == 2.0 and costs["CCC"] == 2.0  # the floor binds
    assert info["missing"] == ["ZZZ"] and info["n_on_floor"] == 2
    assert info["order_usd"] == order and info["table_date"] == "2026-12-07"
    path = d / "etf_screen_costs_20261207.csv"
    assert info["table_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert list(costs) == ["AAA", "BBB", "CCC", "ZZZ"]


def test_fees_follow_g70(tmp_path):
    # G70's order of 25,000 USD at a 100 USD price: 250 shares
    from alpha_research.backtests.costs.ibkr import COST_MODELS

    c = COST_MODELS["ibkr_tiered"]
    broker = min(max(250 * c["per_share"], c["min_per_order"]), 25_000 * c["max_pct"])
    want = (broker + 250 * c["pass_through_per_share"]) / 25_000 * 1e4
    got = sc.commission_bp(np.array([100.0]), 25_000)[0]
    assert got == pytest.approx(want + c["regulatory_bps"])
    # a small order pays the per-order minimum: more bp
    assert sc.commission_bp(np.array([100.0]), 1_000)[0] > got


def test_the_latest_dated_table_is_used(tmp_path):
    d = _table(tmp_path, ROWS, "20261207")
    _table(tmp_path, ROWS[:1], "20271207")
    (d / "etf_screen_costs_notes.csv").write_text("x")  # not a dated table
    assert sc.latest_table(d).name == "etf_screen_costs_20271207.csv"
    with pytest.raises(sc.CostTableError):
        sc.latest_table(tmp_path / "empty")


@pytest.mark.parametrize(
    "bad",
    [
        [("AAA", 0.0, "published", "", 100.0, 2025)],  # spread 0
        [("AAA", 1.0, "guess", "", 100.0, 2025)],
        [ROWS[0], ROWS[0]],
    ],
)
def test_a_bad_table_is_refused(tmp_path, bad):
    with pytest.raises(sc.CostTableError):
        sc.load_table(sc.latest_table(_table(tmp_path, bad)))


def test_the_committed_table_loads_and_covers_the_lake():
    t = sc.load_table()
    assert sc.latest_table().name == "etf_screen_costs_20261207.csv"
    assert len(t) == 114 and (t["spread_source"] == "published").sum() == 79
    # G70: at its order of 25,000 USD the median one-way cost is about 2.2 bp
    costs, _ = sc.etf_costs(
        list(t.index), capital=25_000 * len(t), floor_bps=1e-9, missing_bps=5.0
    )
    assert np.median(list(costs.values())) == pytest.approx(2.22, abs=0.05)


def test_build_table_from_g70_outputs(tmp_path):
    year = pd.DataFrame(
        {
            "ticker": ["AAA", "AAA", "BBB"],
            "year": [2024, 2025, 2025],
            "spread_bp": [3.0, 1.5, 7.0],
            "price": [90.0, 100.0, 20.0],
        }
    )
    pub = pd.DataFrame(
        {
            "ticker": ["AAA", "BBB"],
            "status": ["ok", "not_fetched"],
            "as_of": ["2026-12-04", ""],
        }
    )
    year.to_csv(tmp_path / "y.csv", index=False)
    pub.to_csv(tmp_path / "p.csv", index=False)
    out = sc.build_table(tmp_path / "y.csv", tmp_path / "p.csv", "2026-12-07", tmp_path)
    t = sc.load_table(out)
    assert out.name == "etf_screen_costs_20261207.csv"
    assert t.loc["AAA", "spread_bp"] == 1.5 and t.loc["AAA", "price"] == 100.0
    assert t.loc["AAA", "spread_source"] == "published"
    assert t.loc["BBB", "spread_source"] == "model"


def test_a_futures_spec_keeps_the_flat_cost():
    cost, info = measured_cost(["ES"], SET_3, "futures", 5.0)
    assert cost == 5.0 and info["model"] == "flat" and "band" in info["reason"]


def test_scale_cost():
    assert scale_cost(5.0, 2.0) == 10.0
    assert scale_cost({"A": 2.0, "B": 3.5}, 2.0) == {"A": 4.0, "B": 7.0}


# ---------------------------------------------------------------------------
# The battery under set 3
# ---------------------------------------------------------------------------


@pytest.fixture
def fixture_table(tmp_path, monkeypatch):
    rows = [
        (t, 2.0 + 2 * i, "published" if i % 2 else "model", "", 50.0 + 10 * i, 2025)
        for i, t in enumerate(TICKERS[:-1])  # the last ticker is missing
    ]
    d = _table(tmp_path, rows)
    monkeypatch.setattr(sc, "TABLE_DIR", d)
    return d


@pytest.fixture(scope="module")
def mkt():
    b = market(n=900, edge=0.2, seed=3)
    return b, b.curve("carry")


@pytest.mark.parametrize("scope", ["time_series", "cross_sectional"])
def test_the_battery_under_set_3(fixture_table, mkt, scope):
    b, scores = mkt
    m = golden.spec(scope, 3)
    frames: dict = {}
    r = evaluate(m, b, scores, capture=frames.__setitem__, rules=SET_3)
    cost = r["cost_bps_one_way"]
    assert isinstance(cost, dict) and cost[TICKERS[-1]] == 5.0
    assert min(cost.values()) >= 2.0
    assert r["cost_model"]["missing"] == [TICKERS[-1]]
    assert r["cost_model"]["order_usd"] == pytest.approx(100_000 / len(TICKERS))
    assert r["no_trade_band"]["fraction_of_equal_slot"] == 0.25
    assert r["no_trade_band"]["band_median"] == pytest.approx(0.25 / len(TICKERS))
    assert r["turnover"]["annual_turnover_banded"] < r["turnover"]["annual_turnover"]
    # every costed book is banded: the signal book's frame is the banded book's
    band = band_width(frames["open_to_open"], 0.25)
    from alpha_research.signals.evaluate import positions

    w = banded_held(
        positions(scores.reindex(columns=TICKERS), scope, "continuous"), 5, band
    )
    turnover = w.diff().abs().sum(axis=1).shift(2)
    sig = frames["portfolio_signal"]
    np.testing.assert_allclose(sig["turnover"], turnover.reindex(sig.index))
    # the 2x line: shown, never a gate, and costs more than the 1x line
    st = r["cost_stress"]
    assert st["multiple"] == 2.0 and st["gated"] is False
    one = r["portfolios"]["signal"]["net"]["ann_return"]
    assert st["signal_net"]["ann_return"] < one
    gross = r["portfolios"]["signal"]["gross"]["ann_return"]
    assert st["signal_net"]["ann_return"] == pytest.approx(
        one - (gross - one), rel=1e-6
    )
    assert "alpha_tstat" in st["spanning_vs_baselines"]
    lines = "\n".join(rule_set_3_cost_lines(r))
    assert "No-trade band" in lines and "shown, not gated" in lines
    assert f"charged 5 bp: {TICKERS[-1]}" in lines


def test_the_verdict_never_reads_the_2x_line(fixture_table, mkt):
    from alpha_research.signals.screen import screen_checks

    b, scores = mkt
    m = golden.spec("time_series", 3)
    r = evaluate(m, b, scores, rules=SET_3)
    worse = json.loads(json.dumps(r))
    worse["cost_stress"]["spanning_vs_baselines"]["alpha_tstat"] = -9.0

    class Cfg:
        def screen_rules(self, v):
            return SET_3

        def quick_screen_p_max(self):
            return 0.067

        def quick_screen_baselines(self):
            return list(r["baselines"])

    fdr = {"available": True, "bh_adjusted_p": 0.01}
    assert screen_checks(m, r, fdr, Cfg()) == screen_checks(m, worse, fdr, Cfg())


def test_sets_1_and_2_render_no_set_3_line(mkt):
    b, scores = mkt
    r = evaluate(golden.spec("time_series", 2), b, scores, rules=golden.SET_2)
    assert rule_set_3_cost_lines(r) == []


def test_the_raw_sharpe_line_is_banded_under_set_3(fixture_table, mkt):
    b, scores = mkt
    m = golden.spec("time_series", 3)
    frames: dict = {}
    r = evaluate(m, b, scores, capture=frames.__setitem__, rules=SET_3)
    line = screen_raw_sharpe(
        m,
        scores,
        frames,
        research_clock=b.research_clock,
        cost_bps=r["cost_bps_one_way"],
        ext=b,
        rules=SET_3,
    )
    assert "no-trade band 0.25 of a slot" in line["book"]
    assert "per ETF" in line["book"]


# ---------------------------------------------------------------------------
# The power table the research lead reads for a set-3 spec
# ---------------------------------------------------------------------------


def test_the_lead_reads_the_set_3_table():
    from alpha_research.lead import prior as pr

    path = pr.power_table_path("screen", 3)
    assert path.name == "UP-29_rule_set_3_screen_power.md"
    t = pr.load_power_table(path, tests=("screen",))
    for universe in pr.UNIVERSES:
        for scope in pr.SCOPES:
            grid = t[("screen", universe, scope)]
            assert [ic for ic, _ in grid] == [0.0, 0.02, 0.03, 0.05]
    assert pr.table_source("screen", 3) == "rule_set_3_table"
    assert pr.table_name("screen", 3) == "UP-29 rule set 3"


def test_the_set_3_table_states_the_candidate_rules():
    from alpha_research.lead import prior as pr
    from alpha_research.planted.harness import candidate_config

    rules = candidate_config(CANDIDATE).screen_rules(3)
    stated = {}
    for line in pr.power_table_path("screen", 3).read_text().splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) == 2:
            stated[cells[0]] = cells[1]
    assert stated["no-trade band, share of an equal slot"] == f"{rules.no_trade_band:g}"
    assert stated["cost model"] == rules.cost_model
    assert stated["cost floor, bp one way"] == f"{rules.cost_floor_bps:g}"
    assert stated["baseline rule, time series"] == rules.baseline_rule("time_series")
    assert (
        stated["minimum t of the non-overlapping subsample"]
        == f"{rules.nonoverlap_tstat_min:g}"
    )


def test_once_the_config_defines_set_3_it_is_the_candidate(live_factory_config):
    # Until the config PR merges, the config has no set 3 and this checks nothing more.
    # Once it does, set 3 must be the candidate the power table was judged under.
    if 3 not in live_factory_config.rule_set_versions("screen"):
        pytest.skip("the config does not define screen rule set 3 yet")
    from alpha_research.planted.harness import candidate_config

    assert live_factory_config.screen_rules(3) == candidate_config(
        CANDIDATE
    ).screen_rules(3)

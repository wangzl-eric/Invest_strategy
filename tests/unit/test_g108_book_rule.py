"""G108 (DX117): review rule set 3, rule A for a base book.

A base book is judged against the 60/40 by four lines that must all hold. The recorded
rp_trend_book_v1 fails the third (its mean return in the 60/40's worst months is -0.26%),
and that answer is pinned here: a change that lets it through is a softer rule.

The config's values are pinned in ``test_up26_gate_rules.py``, with every other rule set.
"""

from __future__ import annotations

import copy
import dataclasses
import gzip
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

import alpha_research.backtests.run_manager as run_manager
import alpha_research.factory.config as fc
from alpha_research.backtests.reporting.report import check_mark
from alpha_research.backtests.strategies.manifest import StrategyManifest, load_manifest
from alpha_research.factory.config import (
    REVIEW_CHECKS,
    BookRule,
    FactoryConfigError,
    _load,
    load_factory_config,
)
from alpha_research.pool.registry import PoolRegistry
from alpha_research.research_pack import review_pack
from alpha_research.review import pipeline as review_pipeline
from alpha_research.review.book_rule import (
    book_rule_gates,
    book_rule_input,
    book_rule_lines,
    book_rule_streams,
    mix_returns,
    sharpe_difference_se,
)
from alpha_research.review.ledger import manifest_spec_hash
from alpha_research.review.pipeline import (
    _evaluate_gates,
    manifest_review_rules,
    require_current_review_rules,
    review_book_rule,
    run_review,
)
from scripts.g108_base_book_rule import recommended_config
from tests.unit.test_review_fail_closed import COSTS, _battery
from tests.unit.test_review_pipeline import (
    _macro_loader,
    _make_manifest,
    _price_loader_factory,
)

pytestmark = pytest.mark.unit

REPO = Path(__file__).resolve().parents[2]
RECORDED = REPO / "tests/fixtures/review/rp_trend_book_v1_d8cba4eb_daily.csv.gz"
MIX = {"SPY": 0.6, "IEF": 0.4}
LINES = (
    "book_sharpe_shortfall",
    "book_drawdown",
    "book_worst_months",
    "book_spy_beta",
)
METRICS = {"sharpe_ratio": 0.5, "max_drawdown": -0.06}  # the book as run
SPANNING = {"available": True, "alpha_tstat": 3.0, "reason": ""}
PAPER = {"ratio": 1.0, "train_sharpe": 1.0, "validation_sharpe": 1.0, "split": "x"}


@pytest.fixture(autouse=True)
def _clear_config_cache():
    _load.cache_clear()
    yield
    _load.cache_clear()


@pytest.fixture
def rule(live_factory_config) -> BookRule:
    return live_factory_config.review_rules(3).book_rule


def _base_book(**over) -> StrategyManifest:
    return _make_manifest(
        "base_book_test",
        **{
            "base_book": True,
            "gate_rules": 3,
            "benchmark_portfolio": dict(MIX),
            **over,
        },
    )


def _input(**over) -> dict:
    """A rule input that holds every line with room to spare."""
    inp = {
        "available": True,
        "reference": dict(MIX),
        "window": ["2005-01-03", "2024-12-31"],
        "sessions": 5000,
        "book": {"sharpe": 0.55, "volatility": 0.021, "max_drawdown": -0.05},
        "mix": {"sharpe": 0.60, "volatility": 0.107, "max_drawdown": -0.30},
        "sharpe_shortfall": 0.05,
        "sharpe_difference_se": 0.25,
        "scale_to_reference_volatility": 5.1,
        "book_max_drawdown_at_reference_volatility": -0.20,
        "worst_months": {
            "n": 24,
            "of": 240,
            "mix": -0.047,
            "cash": 0.001,
            "book_total": 0.002,
            "book_over_cash": 0.001,
        },
        "spy_beta": {"as_run": 0.05, "reference_volatility": 0.25, "mix": 0.54},
    }
    return {**inp, **over}


def _judge(config, *, book_rule, manifest=None, battery=None, **kw) -> dict:
    return _evaluate_gates(
        manifest or _base_book(),
        battery or _battery(),
        COSTS,
        {},
        metrics=kw.pop("metrics", METRICS),
        config=config,
        spanning=kw.pop("spanning", SPANNING),
        paper=kw.pop("paper", PAPER),
        book_rule=book_rule,
        **kw,
    )


# ---------------------------------------------------------------------------
# The known answer: the recorded book still fails
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def recorded() -> pd.DataFrame:
    text = gzip.decompress(RECORDED.read_bytes()).decode()
    return pd.read_csv(
        io.StringIO(text), comment="#", index_col="date", parse_dates=True
    )


def _read_recorded(recorded: pd.DataFrame, rule: BookRule) -> dict:
    levels = (1.0 + recorded[["SPY", "IEF"]]).cumprod()
    base = pd.DataFrame(
        1.0, index=[levels.index[0] - pd.Timedelta(days=1)], columns=levels.columns
    )
    prices = pd.concat([base, levels])
    streams = book_rule_streams(recorded["book"], prices, recorded["cash"], rule)
    return book_rule_input(streams, rule)


class TestTheRecordedBookStillFails:
    """Run d8cba4eb of rp_trend_book_v1, recorded 2026-11-04, data to 2025-03-25."""

    def test_the_four_lines(self, recorded, rule):
        inp = _read_recorded(recorded, rule)
        assert inp["available"] and inp["sessions"] == 4921
        assert inp["window"] == ["2005-09-01", "2025-03-25"]
        assert inp["book"]["sharpe"] == pytest.approx(0.5195, abs=1e-4)
        assert inp["mix"]["sharpe"] == pytest.approx(0.6015, abs=1e-4)
        gates = book_rule_gates(rule, inp)
        assert {k: g["passed"] for k, g in gates.items()} == {
            "book_sharpe_shortfall": True,
            "book_drawdown": True,
            "book_worst_months": False,
            "book_spy_beta": True,
        }
        assert gates["book_sharpe_shortfall"]["value"] == pytest.approx(
            0.0820, abs=1e-4
        )
        assert gates["book_sharpe_shortfall"]["threshold"] == pytest.approx(
            0.2772, abs=1e-4
        )
        assert gates["book_drawdown"]["value"] == pytest.approx(-0.2764, abs=1e-4)
        assert gates["book_drawdown"]["threshold"] == pytest.approx(-0.3260, abs=1e-4)
        # the line it fails: -0.26% a month in the 60/40's 24 worst months of 235
        assert (inp["worst_months"]["n"], inp["worst_months"]["of"]) == (24, 235)
        assert gates["book_worst_months"]["value"] == pytest.approx(-0.002637, abs=1e-6)
        assert gates["book_worst_months"]["threshold"] == 0.0
        assert gates["book_spy_beta"]["value"] == pytest.approx(0.0168, abs=1e-4)
        assert gates["book_spy_beta"]["threshold"] == 0.30

    def test_line_3_alone_keeps_it_out(self, recorded, live_factory_config, rule):
        # every other check passes here, so the verdict is the book rule's
        out = _judge(live_factory_config, book_rule=_read_recorded(recorded, rule))
        assert out["verdict"] == "REVISE" and out["all_passed"] is False
        assert [k for k, g in out["gates"].items() if not g["passed"]] == [
            "book_worst_months"
        ]

    def test_it_fails_under_the_tighter_readings_too(self, recorded, rule):
        tight = dataclasses.replace(
            rule, worst_month_return="over_cash", spy_beta_at="reference_volatility"
        )
        gates = book_rule_gates(tight, _read_recorded(recorded, tight))
        assert gates["book_worst_months"]["value"] == pytest.approx(-0.004095, abs=1e-6)
        assert gates["book_worst_months"]["passed"] is False
        assert gates["book_spy_beta"]["value"] == pytest.approx(0.0726, abs=1e-4)
        assert gates["book_spy_beta"]["passed"] is True

    def test_the_rule_in_words(self, recorded, rule):
        inp = _read_recorded(recorded, rule)
        text = "\n".join(book_rule_lines(inp, book_rule_gates(rule, inp)))
        assert "60% SPY / 40% IEF" in text and "4,921 sessions" in text
        assert "-0.26% a month | at least 0.00%" in text
        assert text.count("**fails**") == 1 and text.count("| holds |") == 3


# ---------------------------------------------------------------------------
# What the rule reads
# ---------------------------------------------------------------------------


class TestTheArithmetic:
    def test_the_mix_drifts_inside_a_month_and_resets_at_its_end(self):
        days = pd.to_datetime(["2024-01-30", "2024-01-31", "2024-02-01"])
        legs = pd.DataFrame({"SPY": [0.10, 0.10, 0.10], "IEF": [0.0, 0.0, 0.0]}, days)
        r = mix_returns(legs, MIX)
        assert r.iloc[0] == pytest.approx(0.06)
        # by the second day SPY has grown to 0.66 of 1.06
        assert r.iloc[1] == pytest.approx(0.066 / 1.06)
        assert r.iloc[2] == pytest.approx(0.06)  # a new month: 60% again

    def test_the_standard_error_is_the_spread_of_simulated_differences(self):
        rng = np.random.default_rng(11)
        n, years = 2520, 10
        z = rng.standard_normal((1500, 2, n))
        a = 0.03 + z[:, 0]
        b = 0.04 + 0.6 * z[:, 0] + 0.8 * z[:, 1]
        gap = (a.mean(1) / a.std(1) - b.mean(1) / b.std(1)) * np.sqrt(252)
        one = sharpe_difference_se(pd.Series(a[0]), pd.Series(b[0]))
        assert one == pytest.approx(gap.std(), rel=0.08)
        # two unrelated books: about sqrt(2 / years)
        c = rng.standard_normal(n)
        assert sharpe_difference_se(pd.Series(a[0]), pd.Series(c)) == pytest.approx(
            np.sqrt(2 / years), rel=0.05
        )

    def _market(self, n: int = 1000):
        rng = np.random.default_rng(3)
        days = pd.bdate_range("2015-01-01", periods=n)
        legs = pd.DataFrame(
            {"SPY": rng.normal(5e-4, 0.011, n), "IEF": rng.normal(1e-4, 0.004, n)}, days
        )
        base = pd.DataFrame(1.0, [days[0] - pd.Timedelta(days=1)], legs.columns)
        return legs, pd.concat([base, (1 + legs).cumprod()]), pd.Series(5e-5, days)

    def test_a_smaller_60_40_reads_as_the_60_40(self, rule):
        legs, prices, cash = self._market()
        mix = mix_returns(legs, MIX)
        small = cash + 0.2 * (mix - cash)
        inp = book_rule_input(book_rule_streams(small, prices, cash, rule), rule)
        assert inp["sharpe_shortfall"] == pytest.approx(0.0, abs=1e-9)
        assert inp["scale_to_reference_volatility"] == pytest.approx(5.0)
        assert inp["book_max_drawdown_at_reference_volatility"] == pytest.approx(
            inp["mix"]["max_drawdown"]
        )
        # scaling back to the 60/40's volatility gives the 60/40's beta, at any size
        assert inp["spy_beta"]["as_run"] == pytest.approx(0.2 * inp["spy_beta"]["mix"])
        assert inp["spy_beta"]["reference_volatility"] == pytest.approx(
            inp["spy_beta"]["mix"]
        )

    def test_the_worst_months_are_the_mixs(self, rule):
        legs, prices, cash = self._market()
        months = legs.index.to_period("M")
        mix_months = (1 + mix_returns(legs, MIX)).groupby(months).prod() - 1
        worst = mix_months.nsmallest(round(len(mix_months) * 0.10)).index
        rng = np.random.default_rng(4)
        book = pd.Series(rng.normal(1e-4, 1e-3, len(legs)), legs.index)
        by_hand = ((1 + book).groupby(months).prod() - 1)[worst].mean()
        inp = book_rule_input(book_rule_streams(book, prices, cash, rule), rule)
        assert inp["worst_months"]["n"] == len(worst) == 5
        assert inp["worst_months"]["book_total"] == pytest.approx(by_hand)
        assert inp["worst_months"]["book_over_cash"] == pytest.approx(
            by_hand - ((1 + cash).groupby(months).prod() - 1)[worst].mean()
        )

    @pytest.mark.parametrize(
        "edge, name, passed",
        [
            # "by less than one standard error": equal to it fails
            ({"sharpe_shortfall": 0.25}, "book_sharpe_shortfall", False),
            ({"sharpe_shortfall": 0.2499}, "book_sharpe_shortfall", True),
            ({"sharpe_shortfall": -0.4}, "book_sharpe_shortfall", True),
            # "no deeper than": equal holds
            (
                {"book_max_drawdown_at_reference_volatility": -0.30},
                "book_drawdown",
                True,
            ),
            (
                {"book_max_drawdown_at_reference_volatility": -0.3001},
                "book_drawdown",
                False,
            ),
        ],
    )
    def test_the_edge_of_each_line(self, rule, edge, name, passed):
        gates = book_rule_gates(rule, _input(**edge))
        assert gates[name]["passed"] is passed
        assert all(g["passed"] for k, g in gates.items() if k != name)

    @pytest.mark.parametrize("value, passed", [(0.0, True), (-1e-6, False)])
    def test_the_worst_months_must_average_at_least_0(self, rule, value, passed):
        inp = _input()
        inp["worst_months"]["book_total"] = value
        assert book_rule_gates(rule, inp)["book_worst_months"]["passed"] is passed

    @pytest.mark.parametrize("value, passed", [(0.30, True), (0.3001, False)])
    def test_the_beta_may_reach_the_limit(self, rule, value, passed):
        inp = _input()
        inp["spy_beta"]["as_run"] = value
        assert book_rule_gates(rule, inp)["book_spy_beta"]["passed"] is passed

    def test_each_reading_takes_its_own_number(self, rule):
        inp = _input()
        tight = dataclasses.replace(
            rule, worst_month_return="over_cash", spy_beta_at="reference_volatility"
        )
        drafted, tighter = book_rule_gates(rule, inp), book_rule_gates(tight, inp)
        assert drafted["book_worst_months"]["value"] == 0.002
        assert tighter["book_worst_months"]["value"] == 0.001
        assert drafted["book_spy_beta"]["value"] == 0.05
        assert tighter["book_spy_beta"]["value"] == 0.25

    def test_what_cannot_be_read_fails(self, rule, live_factory_config):
        legs, prices, cash = self._market()
        book = pd.Series(1e-4, legs.index) + legs["IEF"] * 0.1
        cases = {
            "mix": (book, prices[["SPY"]], cash),
            "cash": (book, prices, None),
            "too short": (book.iloc[:100], prices, cash),
            "does not move": (book * 0.0, prices, cash),
        }
        for reason, (b, p, c) in cases.items():
            inp = book_rule_input(book_rule_streams(b, p, c, rule), rule)
            assert inp["available"] is False and reason in inp["reason"]
            json.dumps(inp)
            gates = book_rule_gates(rule, inp)
            assert tuple(gates) == LINES
            assert not any(g["passed"] for g in gates.values())
            assert "so it fails" in "\n".join(book_rule_lines(inp, gates))
        out = _judge(live_factory_config, book_rule=None)
        assert out["verdict"] == "REVISE"
        assert not any(out["gates"][name]["passed"] for name in LINES)


# ---------------------------------------------------------------------------
# What binds and what is only reported
# ---------------------------------------------------------------------------


class TestWhatBinds:
    def test_dsr_and_minbtl_are_shown_and_do_not_decide(self, live_factory_config):
        weak = {
            **_battery(dsr=0.40),
            "min_backtest_length_days": 10_732,
            "minbtl_satisfied": False,
        }
        out = _judge(live_factory_config, book_rule=_input(), battery=weak)
        assert out["verdict"] == "PASS" and out["gate_rules"] == 3
        for name in ("dsr", "minbtl"):
            row = out["gates"][name]
            assert row["passed"] is False and row["binding"] is False
            assert check_mark(row, row["passed"]) == "❌ (reported only)"
        assert [k for k, g in out["gates"].items() if "binding" in g] == [
            "dsr",
            "minbtl",
        ]
        # the same numbers stop any other strategy
        strategy = _judge(
            live_factory_config,
            book_rule=None,
            battery=weak,
            manifest=_make_manifest(gate_rules=2),
        )
        assert strategy["verdict"] == "REVISE"
        assert not any("binding" in g for g in strategy["gates"].values())
        assert not any(name in strategy["gates"] for name in LINES)

    @pytest.mark.parametrize("name", LINES)
    def test_each_line_decides(self, live_factory_config, name):
        broken = {
            "book_sharpe_shortfall": _input(sharpe_shortfall=0.5),
            "book_drawdown": _input(book_max_drawdown_at_reference_volatility=-0.5),
            "book_worst_months": _input(),
            "book_spy_beta": _input(),
        }[name]
        if name == "book_worst_months":
            broken["worst_months"]["book_total"] = -0.001
        if name == "book_spy_beta":
            broken["spy_beta"]["as_run"] = 0.5
        out = _judge(live_factory_config, book_rule=broken)
        assert out["verdict"] == "REVISE"
        assert [k for k, g in out["gates"].items() if not g["passed"]] == [name]

    def test_the_other_gates_and_kills_still_bind(self, live_factory_config):
        cfg, ok = live_factory_config, _input()
        assert (
            _judge(cfg, book_rule=ok, battery=_battery(psr=0.5))["verdict"] == "REVISE"
        )
        weak_alpha = {**SPANNING, "alpha_tstat": 1.0}
        assert _judge(cfg, book_rule=ok, spanning=weak_alpha)["verdict"] == "REVISE"
        faded = {**PAPER, "ratio": 0.2, "validation_sharpe": 0.2}
        out = _judge(cfg, book_rule=ok, paper=faded)
        assert out["verdict"] == "KILL" and out["kills"]["is_oos_ratio"]["breached"]

    def test_a_kill_can_be_reported_only(self, tmp_path):
        # the open item on the IS/OOS check: one word in the config, no code
        raw = yaml.safe_load(fc.CONFIG_PATH.read_text())
        raw["gate_rules"]["review"]["sets"][3]["reported_only"].append("is_oos_ratio")
        path = tmp_path / "factory_config.yaml"
        path.write_text(yaml.safe_dump(raw))
        faded = {**PAPER, "ratio": 0.2, "validation_sharpe": 0.2}
        out = _judge(load_factory_config(path), book_rule=_input(), paper=faded)
        row = out["kills"]["is_oos_ratio"]
        assert out["verdict"] == "PASS"
        assert row["breached"] is True and row["binding"] is False

    def test_the_names_a_set_may_report_are_the_reviews_own(self, live_factory_config):
        out = _judge(
            live_factory_config, book_rule=None, manifest=_make_manifest(gate_rules=2)
        )
        assert set(REVIEW_CHECKS) == {*out["gates"], *out["kills"]}


class TestTheRecommendedVersion:
    """Every open item of the PR settled as recommended: a change of the config, no code."""

    def test_the_recorded_book_still_fails(self, recorded, live_factory_config):
        cfg = recommended_config(live_factory_config)
        rules = cfg.review_rules(3)
        assert rules.max_drawdown_limit == -0.10
        assert rules.reported_only == (
            "dsr",
            "minbtl",
            "spanning_alpha",
            "is_oos_ratio",
        )
        out = _judge(cfg, book_rule=_read_recorded(recorded, rules.book_rule))
        assert out["verdict"] == "REVISE"
        assert [k for k, g in out["gates"].items() if not g["passed"]] == [
            "book_worst_months"
        ]
        # the repo's config still holds the draft
        assert live_factory_config.review_rules(3).max_drawdown_limit is None

    @pytest.mark.parametrize("depth, killed", [(-0.10, False), (-0.101, True)])
    def test_the_10_percent_line_is_a_kill(self, live_factory_config, depth, killed):
        metrics = {**METRICS, "max_drawdown": depth}
        out = _judge(
            recommended_config(live_factory_config), book_rule=_input(), metrics=metrics
        )
        row = out["kills"]["max_drawdown"]
        assert row == {"value": depth, "threshold": -0.10, "breached": killed}
        assert out["verdict"] == ("KILL" if killed else "PASS")
        # under the draft the factory's -30% stands
        drafted = _judge(live_factory_config, book_rule=_input(), metrics=metrics)
        assert drafted["kills"]["max_drawdown"]["threshold"] == -0.30
        assert drafted["verdict"] == "PASS"


# ---------------------------------------------------------------------------
# Which manifests reach the rule
# ---------------------------------------------------------------------------


class TestWhoIsABaseBook:
    def test_no_committed_manifest_changes(self):
        paths = sorted((REPO / "alpha_research/research/pool").rglob("manifest*.yaml"))
        assert paths
        for path in paths:
            manifest = load_manifest(path)
            if manifest.base_book:
                assert manifest.gate_rules >= 3
                continue
            # the field, not the text: one book is called base_book_v1
            assert "base_book" not in yaml.safe_load(manifest.to_yaml())
            # the flag alone is not in the hash; the rule set that must go with it is
            flagged = manifest.model_copy(update={"base_book": True})
            assert manifest_spec_hash(flagged) == manifest_spec_hash(manifest)

    def test_a_base_book_keeps_its_flag_in_yaml(self, tmp_path):
        path = _base_book().save(tmp_path / "manifest.yaml")
        assert load_manifest(path).base_book is True
        assert "base_book: true" in Path(path).read_text()
        assert manifest_spec_hash(_base_book()) != manifest_spec_hash(
            _base_book(base_book=False, gate_rules=2)
        )

    def test_the_flag_and_the_set_go_together(self, live_factory_config):
        cfg = live_factory_config
        assert manifest_review_rules(_base_book(), cfg).applies_to == "base_book"
        assert manifest_review_rules(_make_manifest(gate_rules=2), cfg).version == 2
        for wrong in (
            _base_book(gate_rules=2),  # a base book under a strategy's set
            _base_book(base_book=False),  # a strategy reaching for the book rule
        ):
            with pytest.raises(ValueError, match="current_base_book"):
                manifest_review_rules(wrong, cfg)
            with pytest.raises(ValueError, match="current_base_book"):
                _judge(cfg, book_rule=_input(), manifest=wrong)

    @pytest.mark.parametrize("mix", [None, {"SPY": 1.0}, {"SPY": 0.5, "IEF": 0.5}])
    def test_a_base_book_declares_the_rules_60_40(self, live_factory_config, mix):
        with pytest.raises(ValueError, match="benchmark_portfolio"):
            manifest_review_rules(
                _base_book(benchmark_portfolio=mix), live_factory_config
            )

    def test_a_new_base_book_declares_the_current_base_book_set(
        self, live_factory_config
    ):
        cfg = live_factory_config
        require_current_review_rules(_base_book(), cfg, is_new_spec=True)
        with pytest.raises(ValueError, match="gate_rules.review.current_base_book"):
            require_current_review_rules(
                _base_book(gate_rules=4), cfg, is_new_spec=True
            )
        # every other strategy still declares the strategy set
        with pytest.raises(ValueError, match="set `gate_rules: 2`"):
            require_current_review_rules(
                _make_manifest(gate_rules=3), cfg, is_new_spec=True
            )


# ---------------------------------------------------------------------------
# The config: what the loader refuses
# ---------------------------------------------------------------------------


def _with(change) -> dict:
    raw = yaml.safe_load(fc.CONFIG_PATH.read_text())
    change(raw["gate_rules"]["review"])
    return raw


def _set_3(**over):
    def change(review):
        review["sets"][3].update(copy.deepcopy(over))

    return change


def _rule(**over):
    def change(review):
        review["sets"][3]["book_rule"].update(copy.deepcopy(over))

    return change


def _drop(*keys):
    def change(review):
        node = review["sets"][3]
        for key in keys[:-1]:
            node = node[key]
        del node[keys[-1]]

    return change


class TestTheLoaderRefuses:
    @pytest.mark.parametrize(
        "change, match",
        [
            (_drop("book_rule"), "go together"),
            (_drop("applies_to"), "go together"),
            (_set_3(applies_to="book"), "applies_to must be one of"),
            (_set_3(reported_only=["sharpe"]), "must name review checks"),
            (_set_3(reported_only="dsr"), "must be a list"),
            (_set_3(book_rule=[1]), "must be a mapping"),
            (_drop("book_rule", "spy_beta_max"), "spy_beta_max"),
            (_rule(beta_max=0.3), "beta_max"),
            (_rule(reference={"SPY": 0.6, "IEF": 0.5}), "sum to 1"),
            (_rule(reference={"VTI": 0.6, "IEF": 0.4}), "must hold SPY"),
            (_rule(reference={"SPY": 1.2, "IEF": -0.2}), "above 0"),
            (_rule(spy_beta_max=-0.1), "at least 0"),
            (_rule(worst_month_share=10), "share of the months"),
            (_rule(worst_month_return_min="0%"), "worst_month_return_min"),
            (_rule(worst_month_return="excess"), "must be one of"),
            (_rule(spy_beta_at="target"), "must be one of"),
            (lambda r: r.update(current=3), "not a rule set for a strategy"),
            (
                lambda r: r.update(current_base_book=2),
                "not a rule set for a base_book",
            ),
            (lambda r: r.update(current_base_book=9), "9"),
            (lambda r: r["sets"][2].update(reported_only=["dsr"]), "base book"),
            (
                _set_3(max_drawdown={"rule": "absolute", "limit": -0.4}),
                "only tighten the factory's -0.3",
            ),
            (_set_3(max_drawdown={"rule": "absolute", "limit": 0.1}), "only tighten"),
            (
                lambda r: r["sets"][3]["max_drawdown"].update(limit=-0.1),
                "under the absolute rule",
            ),
            (
                lambda r: r["sets"][2].update(
                    max_drawdown={"rule": "absolute", "limit": -0.1}
                ),
                "a base book's own kill",
            ),
        ],
    )
    def test_a_rule_set_it_cannot_apply(self, tmp_path, change, match):
        path = tmp_path / "factory_config.yaml"
        path.write_text(yaml.safe_dump(_with(change)))
        with pytest.raises(FactoryConfigError, match=match):
            load_factory_config(path)

    def test_without_a_base_book_set_no_base_book_is_reviewed(self, tmp_path):
        def change(review):
            del review["current_base_book"], review["sets"][3]

        path = tmp_path / "factory_config.yaml"
        path.write_text(yaml.safe_dump(_with(change)))
        cfg = load_factory_config(path)
        assert cfg.review_rules_version() == 1  # tests/conftest.py's copy
        with pytest.raises(FactoryConfigError, match="names no rule set for a base"):
            cfg.review_rules_version(base_book=True)


# ---------------------------------------------------------------------------
# A whole review on made-up prices, and its replay
# ---------------------------------------------------------------------------


@pytest.fixture
def reviewed(tmp_path, test_db, monkeypatch):
    monkeypatch.setattr(run_manager, "DEFAULT_RUN_ROOT", str(tmp_path / "runs"))
    monkeypatch.setattr(
        review_pipeline, "default_price_loader", _price_loader_factory()
    )
    monkeypatch.setattr(review_pipeline, "default_macro_loader", _macro_loader)
    out = run_review(
        _base_book(),
        output_dir=str(tmp_path / "runs"),
        price_loader=_price_loader_factory(),
        macro_loader=_macro_loader,
        pool=PoolRegistry(session=test_db),
        tearsheet=False,
    )
    run = Path(out["artifacts"]["run_dir"])
    return out, run, json.loads((run / "gates.json").read_text())


class TestAWholeReview:
    def test_the_run_saves_what_the_rule_read(self, reviewed, rule):
        out, run, gates = reviewed
        assert gates["gate_rules"] == 3 and set(LINES) <= set(gates["gates"])
        saved = json.loads((run / "book_rule.json").read_text())
        # the saved streams give back the saved input
        streams = pd.read_parquet(run / "book_rule_streams.parquet")
        assert list(streams.columns) == ["book", "mix", "market", "cash"]
        assert json.loads(json.dumps(book_rule_input(streams, rule))) == saved
        net = pd.read_parquet(run / "daily_returns.parquet").iloc[:, 0]
        assert streams.index.equals(net.index)
        pd.testing.assert_series_equal(streams["book"], net, check_names=False)

    def test_the_pages_show_the_rule_and_what_only_reports(self, reviewed):
        _, run, gates = reviewed
        verdict = (run / "verdict.md").read_text()
        assert "## The base-book rule (rule A, DX117)" in verdict
        for name in ("dsr", "minbtl"):
            row = next(x for x in verdict.splitlines() if x.startswith(f"| {name} "))
            assert "(reported only)" in row
        report = (run / "03_PROFESSIONAL_REPORT.md").read_text()
        binding = [g for g in gates["gates"].values() if g.get("binding", True)]
        passed = sum(g["passed"] for g in binding)
        assert f"({passed}/{len(binding)} passed, 2 more reported only)" in report

    def test_it_replays_to_the_recorded_gates(self, reviewed):
        _, run, gates = reviewed
        replay = review_pack.replay_review(run.name)
        assert review_pack.verify_review(replay) == []
        assert replay.gates["gates"]["dsr"]["binding"] is False
        for name in LINES:
            assert replay.gates["gates"][name]["value"] == pytest.approx(
                gates["gates"][name]["value"], abs=1e-12
            )

    def test_the_notebook_rebuilds_the_rule(self):
        rec = {"fingerprint": {"id": "f" * 16}, "research_clock": "2024-01-01"}

        def cells(manifest):
            nb = review_pack.review_notebook("snap.yaml", "run1", manifest, rec)
            return [c.source for c in nb.cells]

        strategy = cells(_make_manifest(gate_rules=2))
        assert "review_book_rule" not in "".join(strategy)
        changed = [(a, b) for a, b in zip(strategy, cells(_base_book())) if a != b]
        assert (review_pack.VERDICT_RULES, review_pack.VERDICT_BOOK) in changed
        assert "book_rule=P.review_book_rule(" in review_pack.VERDICT_BOOK
        compile(review_pack.VERDICT_BOOK, "cell", "exec")

    def test_a_mismatched_manifest_is_refused_before_any_work(self, tmp_path, test_db):
        def no_data(*args):
            raise AssertionError("the review loaded data before it refused")

        with pytest.raises(ValueError, match="current_base_book"):
            run_review(
                _base_book(gate_rules=2),
                output_dir=str(tmp_path / "runs"),
                price_loader=no_data,
                macro_loader=no_data,
                pool=PoolRegistry(session=test_db),
                tearsheet=False,
            )
        assert not list((tmp_path / "runs").glob("*"))  # no run saved

    def test_any_other_strategy_reads_no_book_rule(self, live_factory_config):
        assert (
            review_book_rule(
                _make_manifest(gate_rules=2), live_factory_config, None, None, None
            )
            is None
        )

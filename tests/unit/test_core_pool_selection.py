"""WP-1.1b: the pre-committed core pool rule and the committed core_etfs.yaml."""

import datetime as dt
import importlib.util
import sys
from pathlib import Path

import pytest
import yaml

from core.universe import TradableRegistry

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
ASOF = dt.date(2026, 10, 24)


def _script():
    spec = importlib.util.spec_from_file_location(
        "select_core_etfs", ROOT / "scripts" / "select_core_etfs.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclasses resolve their module through sys.modules
    spec.loader.exec_module(mod)
    return mod


RULE = {
    "min_history_years": 10,
    "min_dollar_adv": 20e6,
    "adv_window": 252,
    "buckets": {
        "oil": ["USO", "DBO", "BNO"],
        "grain": ["CORN"],
        "gold": ["GLD", "IAU", "XAU"],
    },
    "cash": ["BIL", "SGOV"],
    "benchmarks": ["SPY", "IEF"],
    "signal_only": ["^VIX"],
}


def _stats(mod):
    S = mod.Stats
    d = dt.date
    return {
        "USO": S("USO", d(2006, 4, 10), 600e6),
        "DBO": S("DBO", d(2007, 1, 5), 9e6),  # too illiquid
        "BNO": S("BNO", d(2010, 6, 2), 40e6),
        "CORN": S("CORN", d(2010, 6, 9), 5e6),
        "GLD": S("GLD", d(2004, 11, 18), 2_000e6),
        "IAU": S("IAU", d(2020, 1, 2), 3_000e6),  # more liquid but < 10y
        "XAU": S("XAU", d(2000, 1, 3), 9_000e6),  # not on the tradable list
    }


class TestRule:
    def test_highest_volume_eligible_candidate_wins(self):
        mod = _script()
        res = {
            r.bucket: r
            for r in mod.select(
                RULE, _stats(mod), {"USO", "DBO", "BNO", "CORN", "GLD", "IAU"}, ASOF
            )
        }
        assert res["oil"].pick == "USO"
        assert res["gold"].pick == "GLD"
        why = {c["ticker"]: c.get("dropped") for c in res["gold"].candidates}
        assert why == {
            "GLD": None,
            "IAU": "history < 10y",
            "XAU": "not on the tradable list",
        }

    def test_empty_bucket_is_reported_not_relaxed(self):
        mod = _script()
        res = {r.bucket: r for r in mod.select(RULE, _stats(mod), {"CORN"}, ASOF)}
        assert res["grain"].pick is None
        assert res["grain"].candidates[0]["dropped"] == "dollar ADV < 20M"

    def test_render_adds_cash_and_benchmarks(self):
        mod = _script()
        results = mod.select(RULE, _stats(mod), {"USO", "GLD", "CORN"}, ASOF)
        doc = yaml.safe_load(mod.render(RULE, results, ASOF, "abc1234"))
        roles = {e["ticker"]: e["role"] for e in doc["etfs"]}
        assert roles == {
            "USO": "core",
            "GLD": "core",
            "BIL": "cash",
            "SGOV": "cash",
            "SPY": "benchmark",
            "IEF": "benchmark",
        }
        assert doc["empty_buckets"] == ["grain"]

    def test_rule_uses_no_performance_fields(self):
        rule = yaml.safe_load((ROOT / "config/universe/core_rule.yaml").read_text())
        assert set(rule) == {
            "version",
            "min_history_years",
            "min_dollar_adv",
            "adv_window",
            "exempt_list_only",
            "min_hold_days_off_list",
            "frozen_picks",
            "buckets",
            "cash",
            "benchmarks",
            "signal_only",
        }

    def test_frozen_picks_are_version_one_picks(self):
        """DX38: the 28 version-1 picks of 2026-10-24 stay as they were."""
        rule = yaml.safe_load((ROOT / "config/universe/core_rule.yaml").read_text())
        frozen = rule["frozen_picks"]
        assert len(frozen) == 28
        for bucket, pick in frozen.items():
            assert pick in rule["buckets"][bucket]
        assert (
            frozen["ust_belly"] == "IEI"
        )  # VGIT trades more today; the freeze keeps IEI


class TestVersionTwo:
    """UP-5 / DX38: no exempt-list filter, frozen buckets, hold recorded once."""

    RULE2 = {
        **RULE,
        "version": 2,
        "min_dollar_adv": 10e6,
        "exempt_list_only": False,
        "min_hold_days_off_list": 30,
        "frozen_picks": {"gold": "GLD"},
    }

    def test_off_list_candidate_can_win_without_a_list(self):
        mod = _script()
        stats = _stats(mod)
        res = {r.bucket: r for r in mod.select(self.RULE2, stats, None, ASOF)}
        assert res["oil"].pick == "USO"
        assert res["grain"].pick is None  # CORN 5M < 10M: still reported empty
        assert res["grain"].candidates[0]["dropped"] == "dollar ADV < 10M"

    def test_frozen_bucket_keeps_its_pick(self):
        mod = _script()
        res = {r.bucket: r for r in mod.select(self.RULE2, _stats(mod), None, ASOF)}
        # XAU trades most and would win now that the list does not filter; the freeze keeps GLD
        assert res["gold"].pick == "GLD"
        status = {
            c["ticker"]: c.get("frozen") or c.get("dropped")
            for c in res["gold"].candidates
        }
        assert status["GLD"].startswith("version-1 pick kept")
        assert status["XAU"] == "bucket frozen"

    def test_frozen_pick_must_be_a_candidate(self):
        mod = _script()
        bad = {**self.RULE2, "frozen_picks": {"gold": "SLV"}}
        with pytest.raises(ValueError):
            mod.select(bad, _stats(mod), None, ASOF)

    def test_version_one_still_needs_the_list(self):
        mod = _script()
        with pytest.raises(ValueError):
            mod.select(RULE, _stats(mod), None, ASOF)

    def test_render_records_the_hold_but_not_which_picks(self):
        mod = _script()
        results = mod.select(self.RULE2, _stats(mod), None, ASOF)
        text = mod.render(self.RULE2, results, ASOF, "abc1234")
        doc = yaml.safe_load(text)
        assert doc["version"] == 2 and doc["min_hold_days_off_list"] == 30
        for e in doc["etfs"]:
            assert set(e) <= {"ticker", "role", "bucket"}  # no exempt flag in the repo


class TestCommittedPool:
    def test_track_a_universe_is_in_the_core_pool(self, tmp_path):
        core = yaml.safe_load((ROOT / "config/universe/core_etfs.yaml").read_text())
        tickers = {e["ticker"] for e in core["etfs"]}
        track_a = {
            "SPY",
            "IWM",
            "EFA",
            "EEM",
            "EWJ",
            "SHY",
            "IEF",
            "TLT",
            "TIP",
            "LQD",
            "HYG",
            "EMB",
            "GLD",
            "SLV",
            "USO",
            "CPER",
            "DBA",
            "GSG",
            "BIL",
            "SGOV",
        }
        assert track_a <= tickers
        # the registry intersects the local list with the core pool
        local = tmp_path / "tradable.yaml"
        local.write_text(
            yaml.safe_dump(
                {
                    "instruments": [
                        {"ticker": t, "region": "USA"}
                        for t in sorted((tickers - {"XLK"}) | {"ARKK"})
                    ]
                }
            )
        )
        reg = TradableRegistry.load(local, ROOT / "config/universe/core_etfs.yaml")
        assert reg.is_tradable("SPY") and reg.is_tradable("SGOV")
        assert not reg.is_tradable("ARKK")  # listed, but not in the core pool
        # DX38: a core pick off the local list is tradable with the minimum hold
        assert reg.is_tradable("XLK") and reg.min_hold_days("XLK") == 30
        assert reg.min_hold_days("SPY") == 0

    def test_every_theme_pick_is_in_the_lake_and_instrument_master(self):
        core = yaml.safe_load((ROOT / "config/universe/core_etfs.yaml").read_text())
        lake = yaml.safe_load((ROOT / "config/universe/etf_lake.yaml").read_text())
        in_lake = set()
        for v in lake.values():
            for vv in v.values() if isinstance(v, dict) else [v]:
                in_lake |= set(vv)
        master = yaml.safe_load((ROOT / "config/instruments.yaml").read_text())[
            "instruments"
        ]
        picks = {e["ticker"] for e in core["etfs"]}
        assert picks <= in_lake
        assert picks <= set(master)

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
            "buckets",
            "cash",
            "benchmarks",
            "signal_only",
        }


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
                        for t in sorted(tickers | {"XLK"})
                    ]
                }
            )
        )
        reg = TradableRegistry.load(local, ROOT / "config/universe/core_etfs.yaml")
        assert reg.is_tradable("SPY") and reg.is_tradable("SGOV")
        assert not reg.is_tradable("XLK")  # listed, but not in the core pool

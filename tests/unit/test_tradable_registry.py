"""Compliance gate (EXECUTION_PLAN v2, WP-0.1): local tradable list, review verdicts, pool precondition.

Synthetic fixtures only — the real list is private and never read by tests.
"""

import json
from pathlib import Path

import pytest
import yaml

from alpha_research.pool.registry import PoolRegistry, TransitionError
from core.universe import TradableRegistry, derivative_status
from scripts.build_tradable_registry import parse_line, parse_text
from tests.unit.test_review_pipeline import (
    _macro_loader,
    _make_manifest,
    _price_loader_factory,
)

pytestmark = [pytest.mark.unit, pytest.mark.compliance]

# Synthetic layout lines in the shape pdftotext -layout produces.
ETF_LINE = (
    "  12      3       AAA                USA           US0000000001           "
    "111111111         ALPHA BROAD MARKET ETF            Issuer A            Equity"
)
INDEX_LINE = (
    "  700     19      ZZX                USA           US0000000002           "
    "222222222         ZED MINI INDEX                    Other               Index"
)
EMEA_LINE = (
    "  300     9       *EUX               EMEA          LU0000000003           "
    "333333333         EURO THING UCITS                  Other               Equity"
)


def _write_list(tmp_path: Path, tickers, region="USA") -> Path:
    path = tmp_path / "tradable_instruments.yaml"
    rows = [
        {"ticker": t, "region": region, "asset_class": "Equity", "kind": "etf"}
        for t in tickers
    ]
    path.write_text(yaml.safe_dump({"version": 1, "instruments": rows}))
    return path


class TestParse:
    def test_etf_row_drops_ids(self):
        row = parse_line(ETF_LINE)
        assert row == {
            "ticker": "AAA",
            "region": "USA",
            "asset_class": "Equity",
            "kind": "etf",
            "name": "ALPHA BROAD MARKET ETF",
        }
        assert "111111111" not in json.dumps(row) and "US0000000001" not in json.dumps(
            row
        )

    def test_index_row_by_asset_class_even_with_usa_region(self):
        row = parse_line(INDEX_LINE)
        assert row["kind"] == "index" and row["region"] == "USA"

    def test_star_prefix_stripped_and_headers_ignored(self):
        rows = parse_text(
            "\n".join(["Ticker   Region   Name", EMEA_LINE, "", ETF_LINE])
        )
        assert [r["ticker"] for r in rows] == ["EUX", "AAA"]


class TestRegistry:
    def test_missing_list_is_unavailable_and_fails_closed(self, tmp_path):
        reg = TradableRegistry.load(tmp_path / "nope.yaml", tmp_path / "nope2.yaml")
        assert not reg.available
        assert not reg.is_tradable("SPY")
        check = reg.check(["SPY"])
        assert check.passed is None

    def test_listed_and_not_listed(self, tmp_path):
        reg = TradableRegistry.load(
            _write_list(tmp_path, ["SPY", "TLT"]), tmp_path / "none.yaml"
        )
        assert reg.is_tradable("spy") and not reg.is_tradable("XLK")
        check = reg.check(["SPY", "XLK"])
        assert check.passed is False and check.not_tradable == ["XLK"]

    def test_non_us_region_not_tradable(self, tmp_path):
        reg = TradableRegistry.load(
            _write_list(tmp_path, ["EUX"], region="EMEA"), tmp_path / "x.yaml"
        )
        assert not reg.is_tradable("EUX")

    def test_core_pool_intersection(self, tmp_path):
        core = tmp_path / "core.yaml"
        core.write_text(yaml.safe_dump({"etfs": [{"ticker": "SPY"}]}))
        reg = TradableRegistry.load(_write_list(tmp_path, ["SPY", "TLT"]), core)
        assert reg.is_tradable("SPY") and not reg.is_tradable("TLT")

    def test_version_two_pool_trades_off_list_picks_with_a_hold(self, tmp_path):
        """DX38: an off-list core pick is tradable; the hold comes from the local list."""
        core = tmp_path / "core.yaml"
        core.write_text(
            yaml.safe_dump(
                {
                    "version": 2,
                    "min_hold_days_off_list": 30,
                    "etfs": [{"ticker": "SPY"}, {"ticker": "XLK"}],
                }
            )
        )
        reg = TradableRegistry.load(_write_list(tmp_path, ["SPY", "TLT"]), core)
        assert reg.is_tradable("SPY") and reg.is_tradable("XLK")
        assert not reg.is_tradable("TLT")  # listed, not in the core pool
        assert not reg.is_tradable("ARKK")  # neither
        assert reg.min_hold_days("SPY") == 0 and reg.min_hold_days("XLK") == 30
        check = reg.check(["SPY", "XLK"])
        assert check.passed is True and check.hold_restricted == ["XLK"]

    def test_version_two_pool_still_fails_closed_without_the_list(self, tmp_path):
        core = tmp_path / "core.yaml"
        core.write_text(
            yaml.safe_dump({"min_hold_days_off_list": 30, "etfs": [{"ticker": "XLK"}]})
        )
        reg = TradableRegistry.load(tmp_path / "missing.yaml", core)
        assert not reg.available and not reg.is_tradable("XLK")

    def test_derivative_status(self):
        assert derivative_status("MES") == "permitted_not_traded"  # DX40
        assert derivative_status("SPX_OPT") == "pending_permissions"
        assert derivative_status("ES_FUT_OPT") == "pending_compliance"
        assert derivative_status("ZN") == "signal_only"
        assert derivative_status("FOO") == "unknown"


class TestReviewVerdicts:
    def _run(self, tmp_path, test_db, registry):
        from alpha_research.review.pipeline import run_review

        pool = PoolRegistry(session=test_db)
        result = run_review(
            _make_manifest(),
            output_dir=str(tmp_path / "runs"),
            price_loader=_price_loader_factory(),
            macro_loader=_macro_loader,
            pool=pool,
            tearsheet=False,
            tradable_registry=registry,
        )
        return result, pool

    def test_non_tradable_universe(self, tmp_path, test_db):
        reg = TradableRegistry.load(
            _write_list(tmp_path, ["SPY"]), tmp_path / "none.yaml"
        )
        result, pool = self._run(tmp_path, test_db, reg)
        assert result["verdict"] == "NON_TRADABLE"
        assert result["gate_result"]["gate_verdict"] in ("PASS", "REVISE", "KILL")
        assert set(result["gate_result"]["compliance"]["not_tradable"]) <= {
            "XLK",
            "XLF",
            "XLE",
            "XLV",
        }
        assert pool.get("pipeline_test")["latest_verdict"] == "NON_TRADABLE"
        verdict_md = (Path(result["artifacts"]["run_dir"]) / "verdict.md").read_text()
        assert "NOT TRADABLE" in verdict_md

    def test_missing_list_is_provisional_and_pool_untouched(self, tmp_path, test_db):
        reg = TradableRegistry.load(tmp_path / "missing.yaml", tmp_path / "none.yaml")
        result, pool = self._run(tmp_path, test_db, reg)
        assert result["verdict"] == "PROVISIONAL"
        assert pool.list_entries().empty

    def test_tradable_universe_keeps_gate_verdict(self, tmp_path, test_db):
        reg = TradableRegistry.load(
            _write_list(tmp_path, ["XLK", "XLF", "XLE", "XLV"]), tmp_path / "none.yaml"
        )
        result, _ = self._run(tmp_path, test_db, reg)
        assert result["verdict"] == result["gate_result"]["gate_verdict"]

    def _hold_registry(self, tmp_path):
        core = tmp_path / "core.yaml"
        core.write_text(
            yaml.safe_dump(
                {
                    "min_hold_days_off_list": 30,
                    "etfs": [{"ticker": t} for t in ("XLK", "XLF", "XLE", "XLV")],
                }
            )
        )
        return TradableRegistry.load(_write_list(tmp_path, ["XLK", "XLF"]), core)

    def test_hold_restricted_universe_keeps_gate_verdict(self, tmp_path, test_db):
        """DX38: off-list ETFs trade; the engines enforce the 30-day hold."""
        result, _ = self._run(tmp_path, test_db, self._hold_registry(tmp_path))
        comp = result["gate_result"]["compliance"]
        assert comp["passed"] is True and set(comp["hold_restricted"]) <= {"XLE", "XLV"}
        assert result["verdict"] == result["gate_result"]["gate_verdict"]
        run_dir = Path(result["artifacts"]["run_dir"])
        verdict_md = (run_dir / "verdict.md").read_text()
        assert "minimum hold" in verdict_md and "not yet enforced" not in verdict_md
        replay = json.loads((run_dir / "replay.json").read_text())
        assert replay["min_hold"]["instruments"] == len(comp["hold_restricted"])
        assert not any(t in json.dumps(replay["min_hold"]) for t in ("XLE", "XLV"))

    def test_hold_restricted_is_provisional_without_engine_rule(
        self, tmp_path, test_db, monkeypatch
    ):
        monkeypatch.setattr("alpha_research.review.pipeline.HOLD_RULE_IN_ENGINE", False)
        result, pool = self._run(tmp_path, test_db, self._hold_registry(tmp_path))
        assert result["verdict"] == "PROVISIONAL"
        assert pool.list_entries().empty
        verdict_md = (Path(result["artifacts"]["run_dir"]) / "verdict.md").read_text()
        assert "not yet enforced" in verdict_md


class TestPromotionPrecondition:
    def _register(self, tmp_path, test_db, universe):
        manifest = _make_manifest(universe=universe)
        path = tmp_path / "manifest.yaml"
        manifest.save(path)
        pool = PoolRegistry(session=test_db)
        pool.register(manifest, manifest_path=str(path))
        return pool

    def test_promote_blocked_for_non_tradable(self, tmp_path, test_db):
        pool = self._register(tmp_path, test_db, ["XLK", "SPY"])
        reg = TradableRegistry.load(
            _write_list(tmp_path, ["SPY"]), tmp_path / "none.yaml"
        )
        with pytest.raises(TransitionError, match="non-tradable"):
            pool.set_state("pipeline_test", "paper", reason="r", tradable_registry=reg)

    def test_promote_blocked_without_list(self, tmp_path, test_db):
        pool = self._register(tmp_path, test_db, ["SPY"])
        reg = TradableRegistry.load(tmp_path / "missing.yaml", tmp_path / "none.yaml")
        with pytest.raises(TransitionError, match="tradable list missing"):
            pool.set_state("pipeline_test", "paper", reason="r", tradable_registry=reg)

    def test_promote_allowed_when_tradable(self, tmp_path, test_db):
        pool = self._register(tmp_path, test_db, ["SPY", "TLT"])
        reg = TradableRegistry.load(
            _write_list(tmp_path, ["SPY", "TLT"]), tmp_path / "none.yaml"
        )
        assert (
            pool.set_state("pipeline_test", "paper", reason="r", tradable_registry=reg)[
                "state"
            ]
            == "paper"
        )

    def _hold_pool(self, tmp_path, test_db):
        pool = self._register(tmp_path, test_db, ["XLK", "SPY"])
        core = tmp_path / "core.yaml"
        core.write_text(
            yaml.safe_dump(
                {
                    "min_hold_days_off_list": 30,
                    "etfs": [{"ticker": "XLK"}, {"ticker": "SPY"}],
                }
            )
        )
        return pool, TradableRegistry.load(_write_list(tmp_path, ["SPY"]), core)

    def test_promote_allowed_for_hold_restricted(self, tmp_path, test_db):
        """DX38: the engines enforce the hold, so promotion is not refused for it."""
        pool, reg = self._hold_pool(tmp_path, test_db)
        out = pool.set_state(
            "pipeline_test", "paper", reason="r", tradable_registry=reg
        )
        assert out["state"] == "paper"

    def test_promote_blocked_for_hold_restricted_without_engine_rule(
        self, tmp_path, test_db, monkeypatch
    ):
        monkeypatch.setattr("core.universe.HOLD_RULE_IN_ENGINE", False)
        pool, reg = self._hold_pool(tmp_path, test_db)
        with pytest.raises(TransitionError, match="minimum hold"):
            pool.set_state("pipeline_test", "paper", reason="r", tradable_registry=reg)

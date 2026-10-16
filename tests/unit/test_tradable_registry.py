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

    def test_derivative_status(self):
        assert derivative_status("MES") == "pending_permissions"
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

    def test_retire_needs_no_list(self, tmp_path, test_db):
        pool = self._register(tmp_path, test_db, ["XLK"])
        reg = TradableRegistry.load(tmp_path / "missing.yaml", tmp_path / "none.yaml")
        assert (
            pool.set_state(
                "pipeline_test", "retired", reason="non-tradable", tradable_registry=reg
            )["state"]
            == "retired"
        )

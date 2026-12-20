"""WP-0.3b: PSR/MinBTL formula fixes, NaN semantics, embargo, lineage, FORCED, migration."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import create_engine, inspect, text

from alpha_research.backtests.stats.minimum_backtest import minimum_backtest_length
from alpha_research.backtests.stats.sharpe_tests import probabilistic_sharpe_ratio
from alpha_research.pool.registry import PoolRegistry
from alpha_research.review.engine import run_weights_backtest
from alpha_research.review.pipeline import run_review
from core.db_migrations import ensure_columns
from tests.unit.test_review_pipeline import _macro_loader, _make_manifest

pytestmark = pytest.mark.unit


class TestFormulaFixes:
    def test_psr_matches_closed_form_for_normal_returns(self):
        rng = np.random.default_rng(0)
        r = rng.normal(0.0005, 0.01, 2520)
        r = (r - r.mean()) / r.std(ddof=1) * 0.01 + 0.0005  # exact moments
        sr = r.mean() / r.std(ddof=1)
        from scipy import stats

        g3, k_ex = stats.skew(r), stats.kurtosis(r, fisher=True)
        se = np.sqrt((1 - g3 * sr + (k_ex + 2) / 4 * sr**2) / (len(r) - 1))
        assert probabilistic_sharpe_ratio(r) == pytest.approx(stats.norm.cdf(sr / se))

    def test_minbtl_keeps_sr_squared_half_under_normality(self):
        # With a high Sharpe the SR^2/2 term matters: the fixed formula needs MORE data.
        n_fixed = minimum_backtest_length(5.0, n_trials=1)
        sr_d = 5.0 / np.sqrt(252)
        from scipy import stats

        z = stats.norm.ppf(0.95)
        expected = int(np.ceil(((z * np.sqrt(1 + sr_d**2 / 2)) / sr_d) ** 2))
        assert n_fixed == expected


class TestNaNSemantics:
    def _px(self):
        idx = pd.bdate_range("2024-01-01", periods=60)
        return pd.DataFrame(
            {"A": np.linspace(100, 130, 60), "B": np.linspace(100, 70, 60)}, index=idx
        )

    def test_partial_nan_cell_means_no_position(self):
        px = self._px()
        w = pd.DataFrame(index=px.index[:1], data={"A": [1.0], "B": [np.nan]})
        res = run_weights_backtest(w, px, cost_bps=0.0, shift_bars=1)
        assert (res.weights["B"] == 0.0).all()

    def test_all_nan_row_holds_previous_target(self):
        px = self._px()
        w = pd.DataFrame(
            index=px.index[[0, 10]], data={"A": [0.5, np.nan], "B": [0.5, np.nan]}
        )
        res = run_weights_backtest(w, px, cost_bps=0.0, shift_bars=1)
        assert (res.weights.loc[px.index[12]] == 0.5).all()


def _long_loader(tickers, start, end):
    """Synthetic data through 'today' — ignores `end`, like a careless loader."""
    rng = np.random.default_rng(3)
    idx = pd.bdate_range("2015-01-01", pd.Timestamp.today())
    return pd.DataFrame(
        {t: 100 * np.cumprod(1 + rng.normal(0.0004, 0.01, len(idx))) for t in tickers},
        index=idx,
    )


def _kw(tmp_path, test_db, **extra):
    kw = dict(
        output_dir=str(tmp_path / "runs"),
        price_loader=_long_loader,
        macro_loader=_macro_loader,
        pool=PoolRegistry(session=test_db),
        tearsheet=False,
    )
    kw.update(extra)
    return kw


class TestEmbargoAndLineage:
    def test_non_final_run_is_blind_to_embargo_window(self, tmp_path, test_db):
        r = run_review(_make_manifest(), **_kw(tmp_path, test_db))
        lineage = json.loads(
            Path(r["artifacts"]["run_dir"], "data_lineage.json").read_text()
        )
        cutoff = pd.Timestamp(lineage["window"]["research_end"])
        assert cutoff <= pd.Timestamp("2025-09-30")  # DX42 fixed exploratory cutoff
        assert all(
            pd.Timestamp(s["last"]) <= cutoff for s in lineage["series"].values()
        )
        assert lineage["data_hash"] and lineage["window"]["final_run"] is False
        assert "embargo" not in r["gate_result"]["gates"]

    def test_final_run_sees_window_and_checks_it(self, tmp_path, test_db):
        r = run_review(_make_manifest(), **_kw(tmp_path, test_db, final=True))
        assert "embargo" in r["gate_result"]["gates"]
        assert r["gate_result"]["gates"]["embargo"]["n_days"] > 300
        ledger = json.loads(
            Path(r["artifacts"]["run_dir"], "trial_ledger.json").read_text()
        )
        assert ledger["final_run"] is True

    def test_same_data_same_hash(self, tmp_path, test_db):
        a = run_review(_make_manifest("h1"), **_kw(tmp_path / "a", test_db))
        b = run_review(_make_manifest("h2"), **_kw(tmp_path / "b", test_db))
        la = json.loads(
            Path(a["artifacts"]["run_dir"], "data_lineage.json").read_text()
        )
        lb = json.loads(
            Path(b["artifacts"]["run_dir"], "data_lineage.json").read_text()
        )
        assert la["data_hash"] == lb["data_hash"]


def _empty_macro(series_ids, start, end, index):
    return {sid: pd.Series(dtype=float) for sid in series_ids}


class TestRequirementsAndForced:
    def _manifest(self):
        return _make_manifest(data_requirements=[{"id": "T10Y2Y", "kind": "macro"}])

    def test_missing_declared_input_stops_the_review(self, tmp_path, test_db):
        with pytest.raises(RuntimeError, match="returned no data"):
            run_review(
                self._manifest(), **_kw(tmp_path, test_db, macro_loader=_empty_macro)
            )

    def test_force_marks_verdict_forced(self, tmp_path, test_db):
        r = run_review(
            self._manifest(),
            **_kw(tmp_path, test_db, macro_loader=_empty_macro, force=True),
        )
        assert r["verdict"] == "FORCED"
        assert any("T10Y2Y" in m for m in r["gate_result"]["forced_reasons"])


class TestMigration:
    def test_adds_missing_ledger_columns_idempotently(self, tmp_path):
        eng = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
        with eng.begin() as c:
            c.execute(
                text(
                    "CREATE TABLE experiment_ledger (id INTEGER PRIMARY KEY, verdict VARCHAR)"
                )
            )
        assert set(ensure_columns(eng)) == {
            "experiment_ledger.evidence_tier",
            "experiment_ledger.final_run",
            "experiment_ledger.idea_ids",
            "experiment_ledger.recorded_late",
            "experiment_ledger.ran_at",
            "experiment_ledger.source_ref",
        }
        assert ensure_columns(eng) == []
        cols = {c["name"] for c in inspect(eng).get_columns("experiment_ledger")}
        assert {"evidence_tier", "final_run", "idea_ids"} <= cols

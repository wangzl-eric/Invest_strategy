"""WP-3.3: per-stage timings, parallel parameter reruns and sweep mode."""

import json
import time
from pathlib import Path

import pytest

from alpha_research.pool.registry import PoolRegistry
from alpha_research.review import pipeline
from alpha_research.review.ledger import TrialLedger
from alpha_research.review.pipeline import _param_sensitivity, _run_reruns, run_review
from alpha_research.review.timing import StageTimer
from tests.unit.test_review_pipeline import (
    _macro_loader,
    _make_manifest,
    _price_loader_factory,
)

pytestmark = pytest.mark.unit


def _review(tmp_path, test_db, sub, **kw):
    return run_review(
        _make_manifest(strategy_id="throughput_test"),
        output_dir=str(tmp_path / sub),
        price_loader=_price_loader_factory(),
        macro_loader=_macro_loader,
        pool=PoolRegistry(session=test_db),
        tearsheet=False,
        **kw,
    )


class TestStageTimer:
    def test_laps_book_time_to_stages(self):
        t = StageTimer()
        time.sleep(0.01)
        assert t.lap("a") >= 0.009
        t.lap("b")
        t.lap("a")
        out = t.to_dict(sweep=True)
        assert list(out["stages_s"]) == ["a", "b"]
        assert out["sweep"] is True
        assert out["total_s"] >= sum(out["stages_s"].values()) - 1e-3


class TestTimingsArtifact:
    def test_run_writes_every_stage(self, tmp_path, test_db):
        res = _review(tmp_path, test_db, "full", use_ledger=False, register=False)
        path = Path(res["artifacts"]["run_dir"]) / "timings.json"
        saved = json.loads(path.read_text())
        assert saved == res["timings"]
        for stage in (
            "data",
            "qc",
            "weights",
            "vectorized",
            "replay",
            "battery",
            "cost_sensitivity",
            "param_sensitivity",
            "reports",
            "ledger_pool",
        ):
            assert stage in saved["stages_s"]
        assert saved["param_reruns"]["reruns"] == 24  # 6 numeric params x 4 scales
        assert saved["param_reruns"]["mode"] == "serial"  # cheap reruns stay serial


def _task(value):
    return {
        "row": {"value": value},
        "weights_fn": None,  # fails inside the rerun, so it records an error
        "prices": None,
        "macro": None,
        "params": {},
        "engine_kwargs": {},
    }


class TestRerunExecution:
    @pytest.fixture
    def tasks(self):
        loader = _price_loader_factory()
        manifest = _make_manifest()
        prices = loader(manifest.universe, "2022-01-01", "2024-01-01")
        return manifest, prices

    def _sensitivity(self, tasks, workers):
        manifest, prices = tasks
        return _param_sensitivity(
            manifest.resolve_entrypoint(),
            prices,
            _macro_loader(["x"], "", "", prices.index),
            manifest,
            workers=workers,
        )

    def test_processes_match_serial_exactly(self, tasks):
        serial, how_serial = self._sensitivity(tasks, 1)
        parallel, how = self._sensitivity(tasks, 2)
        assert parallel == serial and len(serial) == 24
        assert how == {"reruns": 24, "mode": "processes", "workers": 2}
        assert how_serial["mode"] == "serial"

    def test_auto_stays_serial_when_reruns_are_cheap(self, tasks):
        serial, _ = self._sensitivity(tasks, 1)
        auto, how = self._sensitivity(tasks, None)
        assert auto == serial and how["mode"] == "serial"

    def test_auto_goes_parallel_past_the_threshold(self, tasks, monkeypatch):
        monkeypatch.setattr(pipeline, "PARALLEL_MIN_SECONDS", 0.0)
        monkeypatch.setattr(pipeline, "MAX_AUTO_WORKERS", 2)
        serial, _ = self._sensitivity(tasks, 1)
        auto, how = self._sensitivity(tasks, None)
        assert auto == serial
        assert how["mode"] == "processes" and how["workers"] == 2

    def test_unpicklable_task_falls_back_to_serial(self):
        tasks = [_task(1), _task(2)]
        tasks[1]["weights_fn"] = lambda *a: 1 / 0
        rows, how = _run_reruns(tasks, 2)
        assert how["mode"] == "serial"
        assert [r["value"] for r in rows] == [1, 2]
        assert all("error" in r for r in rows)

    def test_no_tasks(self):
        assert _run_reruns([], None) == (
            [],
            {"reruns": 0, "mode": "serial", "workers": 1},
        )


class TestSweepMode:
    def test_same_numbers_without_the_expensive_artifacts(self, tmp_path, test_db):
        full = _review(tmp_path, test_db, "full", use_ledger=False, register=False)
        sweep = _review(tmp_path, test_db, "sweep", use_ledger=False, sweep=True)
        assert sweep["verdict"] == full["verdict"]
        for key, value in full["metrics"].items():
            assert sweep["metrics"][key] == pytest.approx(value, nan_ok=True)
        assert sweep["battery"]["dsr"] == full["battery"]["dsr"]
        assert sweep["gate_result"]["gates"] == full["gate_result"]["gates"]

        run_dir = Path(sweep["artifacts"]["run_dir"])
        assert (run_dir / "gates.json").exists()
        assert (run_dir / "replay.json").exists()
        assert not (run_dir / "report.md").exists()
        assert not (run_dir / "03_PROFESSIONAL_REPORT.md").exists()
        assert list(sweep["replay"]["capitals"]) == ["100000"]
        assert sweep["replay"]["granularity"] is None
        assert sweep["timings"]["sweep"] is True
        assert sweep["timings"]["param_reruns"]["mode"] == "skipped (sweep)"
        saved = json.loads((run_dir / "sensitivity.json").read_text())
        assert saved["params"] == [] and len(saved["cost"]) == 3

    def test_sweep_counts_as_a_trial_and_skips_the_pool(self, tmp_path, test_db):
        pool = PoolRegistry(session=test_db)
        ledger = TrialLedger(session=test_db)
        res = run_review(
            _make_manifest(strategy_id="sweep_trial"),
            output_dir=str(tmp_path),
            price_loader=_price_loader_factory(),
            macro_loader=_macro_loader,
            pool=pool,
            ledger=ledger,
            sweep=True,
        )
        assert res["trial"]["available"]
        plan = ledger.plan_trial(
            res["trial"]["hypothesis_id"], res["trial"]["manifest_hash"], 1
        )
        assert plan["prior_runs_this_version"] == 1
        assert pool.list_entries().empty

    def test_final_run_cannot_be_a_sweep(self, tmp_path, test_db):
        with pytest.raises(ValueError, match="sweep"):
            _review(tmp_path, test_db, "x", final=True, sweep=True)

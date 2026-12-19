"""Data tracker: append-only ledger, rendered view, CLI, pipeline hook."""

import json
from types import SimpleNamespace

import pytest

from alpha_research.quant_data import tracker

DS = "databento/futures_chain/cme/1d"


@pytest.fixture(autouse=True)
def tmp_tracker(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path))
    return tmp_path


def test_record_appends_and_renders(tmp_tracker):
    tracker.record(
        "verify", DS, "rows 10", status="WARN", when="2026-09-30T01:00:00+00:00"
    )
    tracker.record("signoff", DS, "ok", status="WARN", when="2026-09-30T02:00:00+00:00")
    lines = (tmp_tracker / "ledger.jsonl").read_text().splitlines()
    assert [json.loads(x)["kind"] for x in lines] == ["verify", "signoff"]
    md = (tmp_tracker / "DATA_TRACKER.md").read_text()
    assert f"| `{DS}` | — | WARN 2026-09-30 | WARN 2026-09-30 | — |" in md
    assert "### 2026-09-30" in md


def test_issue_lifecycle(tmp_tracker):
    tracker.main(["issue", DS, "KI-1", "phantom sessions", "--workaround", "drop them"])
    md = (tmp_tracker / "DATA_TRACKER.md").read_text()
    assert "## Open known issues (1)" in md and "workaround: drop them" in md
    tracker.main(["resolve", DS, "KI-1", "fixed in pipeline"])
    md = (tmp_tracker / "DATA_TRACKER.md").read_text()
    assert "## Open known issues (0)" in md
    assert "**KI-1** — fixed in pipeline" in md  # still in the log


def test_check_detects_hand_edits(tmp_tracker):
    tracker.main(["note", DS, "hello"])
    assert tracker.main(["check"]) == 0
    md = tmp_tracker / "DATA_TRACKER.md"
    md.write_text(md.read_text() + "hand edit\n")
    assert tracker.main(["check"]) == 1
    tracker.main(["render"])
    assert tracker.main(["check"]) == 0


def test_unknown_kind_rejected():
    with pytest.raises(ValueError):
        tracker.record("guess", DS, "x")


def test_record_ingest_from_manifest(tmp_tracker):
    ok = SimpleNamespace(
        status="success",
        error="",
        outputs={"rows": 1234, "sessions": ["2010-06-07", "2026-09-25"]},
        anomalies={"sentinel": 2},
        jobs={"statistics": "J1"},
        files=[],
    )
    tracker.record_ingest(DS, ok, "/x/_ingest_manifest.json")
    bad = SimpleNamespace(
        status="failed", error="boom", outputs={}, anomalies={}, jobs={}, files=[]
    )
    tracker.record_ingest(DS, bad)
    events = tracker.read_events()
    assert events[0]["summary"] == "rows 1,234, sessions 2010-06-07 → 2026-09-25"
    assert events[0]["details"]["anomalies"] == {"sentinel": 2}
    assert events[1]["status"] == "failed" and events[1]["summary"] == "FAILED: boom"


def test_pipeline_hook_never_raises(monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", "/nonexistent/readonly/dir")
    monkeypatch.setattr(
        tracker.Path,
        "mkdir",
        lambda *a, **k: (_ for _ in ()).throw(OSError("read-only")),
    )
    tracker.record_safely("note", DS, "x")  # logs a warning, does not raise


def test_record_ingest_sums_monthly_outputs(tmp_tracker):
    m = SimpleNamespace(
        status="success",
        error="",
        outputs={"2024-01": {"rows": 10}, "2024-02": {"rows": 5}},
        anomalies={},
        jobs={},
        files=[],
    )
    tracker.record_ingest("databento/options_chain/cme_es/1d", m)
    assert tracker.read_events()[0]["summary"] == "rows 15, sessions 2024-01 → 2024-02"


def test_refs_inside_the_repo_are_stored_relative(tmp_path, monkeypatch):
    """The ledger is committed to a public repo: no absolute local paths in `ref`."""
    from alpha_research.quant_data import tracker

    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path))
    inside = tracker._REPO / "data_lake" / "clean" / "x" / "_ingest_manifest.json"
    event = tracker.record("note", "x/y/z/1d", "abs ref", ref=str(inside))
    assert event["ref"] == "data_lake/clean/x/_ingest_manifest.json"
    assert str(tracker._REPO) not in (tmp_path / "ledger.jsonl").read_text()
    # relative refs, URLs and paths outside the repo are left alone
    assert tracker._portable_ref("docs/data/x.md") == "docs/data/x.md"
    assert tracker._portable_ref("https://example.com/a") == "https://example.com/a"
    assert (
        tracker._portable_ref("/nonexistent/elsewhere.json")
        == "/nonexistent/elsewhere.json"
    )


def test_ref_into_the_shared_main_checkout_is_made_relative(tmp_path, monkeypatch):
    """From a worktree the lake lives in the main checkout (core.paths shared
    root), outside this checkout: its paths must still be stored relative."""
    from alpha_research.quant_data import tracker
    from core import paths

    main = tmp_path / "main_checkout"
    monkeypatch.setenv(paths.SHARED_ROOT_ENV, str(main))
    paths.shared_root.cache_clear()
    try:
        ref = main / "data_lake" / "clean" / "y" / "_ingest_manifest.json"
        assert (
            tracker._portable_ref(str(ref)) == "data_lake/clean/y/_ingest_manifest.json"
        )
    finally:
        paths.shared_root.cache_clear()


# ---------------------------------------------------------------- spool and fold (DATA-5)


@pytest.fixture
def spool(tmp_path, monkeypatch):
    """A job's spool; ``record`` writes there until the variable is removed."""
    path = tmp_path / "lake" / tracker.SPOOL_DIR / "job.jsonl"
    monkeypatch.setenv(tracker.SPOOL_ENV, str(path))
    return path


def _at(day, hour=1):
    return f"2026-12-{day:02d}T{hour:02d}:00:00+00:00"


def test_spooled_events_leave_the_ledger_alone(tmp_tracker, spool):
    tracker.record("ingest", DS, "rows 1", status="success", when=_at(20))
    assert not (tmp_tracker / "ledger.jsonl").exists()
    assert not (tmp_tracker / "DATA_TRACKER.md").exists()
    (event,) = [json.loads(x) for x in spool.read_text().splitlines()]
    assert (event["kind"], event["summary"]) == ("ingest", "rows 1")


def test_without_the_variable_nothing_changes(tmp_tracker):
    event = tracker.record("ingest", DS, "rows 1", when=_at(20))
    assert "spool_id" not in event
    assert (tmp_tracker / "ledger.jsonl").read_text() == (
        json.dumps(event, sort_keys=True) + "\n"
    )


def test_fold_keeps_every_event_and_runs_twice(tmp_tracker, spool, monkeypatch):
    # two events alike in everything, the second included, are still two events
    for _ in range(2):
        tracker.record("ingest", DS, "rows 1", when=_at(20))
    before = spool.read_bytes()
    assert tracker.main(["fold", str(spool)]) == 0
    assert len(tracker.read_events()) == 2 and tracker.main(["check"]) == 0
    ledger = (tmp_tracker / "ledger.jsonl").read_bytes()
    assert tracker.fold([spool]) == []
    assert (tmp_tracker / "ledger.jsonl").read_bytes() == ledger
    assert spool.read_bytes() == before

    tracker.record("verify", DS, "ok", status="PASS", when=_at(21))
    assert [e["kind"] for e in tracker.fold([spool])] == ["verify"]
    assert len(tracker.read_events()) == 3


def test_a_fold_on_a_dropped_branch_loses_nothing(tmp_tracker, spool):
    tracker.record("ingest", DS, "rows 1", when=_at(20))
    tracker.fold([spool])
    (tmp_tracker / "ledger.jsonl").unlink()  # the branch was never merged
    assert len(tracker.fold([spool])) == 1


def test_a_late_fold_does_not_replace_a_newer_status(tmp_tracker, spool, monkeypatch):
    tracker.record("verify", DS, "old", status="WARN", when=_at(20))
    monkeypatch.delenv(tracker.SPOOL_ENV)
    tracker.record("verify", DS, "new", status="PASS", when=_at(22))
    tracker.fold([spool])
    md = (tmp_tracker / "DATA_TRACKER.md").read_text()
    assert f"| `{DS}` | — | PASS 2026-12-22 |" in md and "— old" in md


@pytest.mark.parametrize("kind", ["signoff", "issue", "note"])
def test_only_automatic_events_are_spooled(spool, kind):
    with pytest.raises(ValueError):
        tracker.record(kind, DS, "x", item_id="KI-1")
    assert not spool.exists()


@pytest.mark.parametrize(
    "line",
    [
        '{"kind": "ingest", "ts": "2026-',  # cut off while being written
        '{"kind": "ingest", "ts": "2026-12-20", "dataset": "d"}',
        '{"kind": "signoff", "ts": "t", "date": "d", "dataset": "d", "summary": "s", "spool_id": "1"}',
        "[]",
    ],
)
def test_a_broken_spool_folds_nothing(tmp_tracker, spool, line):
    tracker.record("ingest", DS, "rows 1", when=_at(20))
    with spool.open("a") as f:
        f.write(line + "\n")
    with pytest.raises(ValueError, match="line 2"):
        tracker.fold([spool])
    assert not (tmp_tracker / "ledger.jsonl").exists()


def test_fold_finds_the_spools_of_the_shared_lake(tmp_path, spool, monkeypatch):
    from core import paths

    main = tmp_path / "main_checkout"
    monkeypatch.setenv(paths.SHARED_ROOT_ENV, str(main))
    paths.shared_root.cache_clear()
    try:
        for job in ("a", "b"):
            path = main / "data_lake" / tracker.SPOOL_DIR / f"{job}.jsonl"
            monkeypatch.setenv(tracker.SPOOL_ENV, str(path))
            tracker.record("ingest", DS, job, when=_at(20))
        assert tracker.main(["fold"]) == 0
        assert {e["summary"] for e in tracker.read_events()} == {"a", "b"}
    finally:
        paths.shared_root.cache_clear()

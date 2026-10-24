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

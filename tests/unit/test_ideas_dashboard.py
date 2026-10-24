"""Ideas tab: the /api/ideas routes and the layout builders (2026-10-24)."""

import asyncio

import pytest
from fastapi import HTTPException

from dashboard.backend.api import ideas_routes as routes
from dashboard.frontend.components.ideas import build_idea_detail, build_ideas_layout

pytestmark = pytest.mark.unit

LINE = (
    "*screen:* 2026-10-24 · **FAIL** · [`sig_x`](../../x/signal.yaml) · spec `abc123def456`"
    " · IC 0.037 (NW t 1.55, BH p 0.06); loses to equal_weight"
)


def test_list_covers_the_pool():
    out = asyncio.run(routes.list_ideas(None))
    ids = [r["id"] for r in out["ideas"]]
    assert len(ids) == len(set(ids)) >= 46
    assert sum(out["status_counts"].values()) == len(ids)
    totals = [r["total"] for r in out["ideas"]]
    assert totals == sorted(totals, reverse=True)
    assert all(r["family"] for r in out["ideas"])  # every entry has a card


def test_detail_sections_and_screens():
    d = asyncio.run(routes.get_idea("idea-037", None))
    assert d["id"] == "IDEA-037"
    assert d["statement"] and d["mechanism"] and d["evidence"] and d["to_test"]
    assert {n["axis"] for n in d["score_notes"]} == {
        "Economic rationale",
        "Durability",
        "Testability",
    }
    assert d["screens"] and d["screens"][0]["signal_id"] == "tsmom_12_1_track_a"
    with pytest.raises(HTTPException):
        asyncio.run(routes.get_idea("IDEA-999", None))


def test_screen_line_parsing():
    (s,) = routes.screens("x\n" + LINE + "\n")
    assert s == {
        "date": "2026-10-24",
        "verdict": "FAIL",
        "signal_id": "sig_x",
        "spec": "abc123def456",
        "summary": "IC 0.037 (NW t 1.55, BH p 0.06); loses to equal_weight",
    }


def test_verdict_found_by_hash_prefix(tmp_path, monkeypatch):
    monkeypatch.setenv("SIGNAL_RUNS_ROOT", str(tmp_path))
    run = tmp_path / "sig_x" / ("abc123def456" + "0" * 52)
    run.mkdir(parents=True)
    (run / "verdict.md").write_text("# Quick screen: FAIL")
    assert routes.verdict_md("sig_x", "abc123def456") == "# Quick screen: FAIL"
    assert routes.verdict_md("sig_x", "ffff") is None
    assert routes.verdict_md("missing", "abc") is None


def test_layout_builders_render():
    data = asyncio.run(routes.list_ideas(None))
    assert build_ideas_layout(data).children
    assert "No ideas" in str(build_ideas_layout({}))
    detail = build_idea_detail(asyncio.run(routes.get_idea("IDEA-001", None)))
    assert "IDEA-001" in str(detail)

"""Idea study pages: data assembly, rendering from the study-dashboard template, routes (2026-10-25)."""

import asyncio
import json
import re
from pathlib import Path

import pytest
from fastapi import HTTPException

from alpha_research.ideas.study import idea_study
from alpha_research.kb_index import parser
from dashboard.backend.api import ideas_routes as routes
from dashboard.backend.idea_study_page import TEMPLATE, render
from dashboard.frontend.components.ideas import build_ideas_layout, study_url

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]
SKELETON = ROOT / "knowledge/shared/study_dashboard/skeleton/index.html"

EVAL = {
    "signal_id": "tsmom_12_1_track_a",
    "family": "ts_momentum",
    "primary_horizon": 21,
    "sample": {
        "first_score": "2006-01-03",
        "last_score": "2025-04-24",
        "n_instruments": 18,
    },
    "primary": {"mean": 0.0373, "tstat": 1.55, "tstat_nonoverlap": 1.28},
    "horizons": {
        "1": {"ic": {"mean": 0.009, "tstat": 1.5}, "rank_ic": {"mean": 0.011}},
        "21": {"ic": {"mean": 0.037, "tstat": 1.55}, "rank_ic": {"mean": -0.007}},
    },
    "fold_ic": {
        "folds": [{"start": "2006-01-03", "end": "2009-12-31", "mean_ic": 0.05}],
        "n_positive": 1,
        "n_folds": 1,
    },
    "decay": {"ic_by_lag": {"0": 0.037, "21": 0.03}},
    "regimes": {"first_half": {"mean": 0.05, "tstat": 1.2}},
    "portfolios": {
        "signal": {"net": {"ann_return": 0.015, "ann_vol": 0.09, "sharpe": 0.17}},
        "equal_weight_long": {"ann_return": 0.04, "ann_vol": 0.1, "sharpe": 0.4},
    },
    "baselines": {
        "equal_weight": {
            "ic_mean": 0.09,
            "spanning": {"alpha_annual": 0.009, "alpha_tstat": 0.46},
            "beaten": False,
        }
    },
    "spanning_vs_baselines": {"alpha_annual": 0.003, "alpha_tstat": 0.55},
    "fdr": {"bh_adjusted_p": 0.06, "n_family_specs": 1},
    "checks": {"baselines": {"failed": ["equal_weight"]}},
    "turnover": {"annual_turnover": 2.0},
}


@pytest.fixture
def runs(tmp_path, monkeypatch):
    monkeypatch.setenv("SIGNAL_RUNS_ROOT", str(tmp_path))
    return tmp_path


def _tsmom_run(root: Path):
    atom = next(a for a in parser.mechanisms() if a.id == "IDEA-037")
    spec = next(s.spec for s in atom.card.screens if s.signal == "tsmom_12_1_track_a")
    run = root / "tsmom_12_1_track_a" / (spec + "0" * (64 - len(spec)))
    run.mkdir(parents=True)
    (run / "signal_eval.json").write_text(json.dumps(EVAL))
    (run / "spec.json").write_text(
        json.dumps(
            {
                "manifest": {
                    "inputs": [{"kind": "etf_bars", "ids": ["SPY", "TLT"]}],
                    "description": "TSMOM",
                }
            }
        )
    )


def test_every_idea_renders(runs):
    for a in parser.mechanisms():
        page = render(idea_study(a.id))
        assert f"<title>{a.id} · {a.slug}</title>" in page
        assert not re.search(r"__(BODY|DATA|TITLE)__", page)
        data = json.loads(
            re.search(
                r'<script id="study-data" type="application/json">(.*?)</script>',
                page,
                re.S,
            ).group(1)
        )
        assert {r["key"] for r in data["facts"] if r["table"] == "headline"} >= {
            "total",
            "econ",
            "dur",
            "test",
        }


def test_screen_sections_from_signal_eval(runs):
    _tsmom_run(runs)
    study = idea_study("idea-037")
    s0 = next(s for s in study["screens"] if s["signal_id"] == "tsmom_12_1_track_a")
    assert s0["found"] and s0["failed_baselines"] == ["equal_weight"]
    i = s0["idx"]
    ds = study["datasets"]
    assert [r["h"] for r in ds[f"s{i}_horizons"]] == ["1d", "21d"]
    assert ds[f"s{i}_horizons"][0]["ew_ic"] == pytest.approx(0.09)
    facts = {(r["table"], r["key"]): r["value"] for r in ds["facts"]}
    assert facts[(f"s{i}", "ic")] == pytest.approx(0.0373) and facts[
        (f"s{i}", "bh_p")
    ] == pytest.approx(0.06)
    page = render(study)
    assert f'data-screen="{i}"' in page and f'id="c-h{i}"' in page
    assert (
        f'data-where="table=s{i}&amp;key=ic&amp;field=value"' in page
    )  # numbers are marks


def test_unstudied_idea_points_to_the_next_step(runs):
    # any card with no screen yet: a named one stops qualifying once it is screened
    fresh = next(
        a.id
        for a in parser.mechanisms()
        if a.status == "unvalidated" and a.card and not a.card.screens
    )
    page = render(idea_study(fresh))
    assert "Not tested yet" in page and "quick-screen" in page


def test_template_follows_the_skeleton():
    """The idea page copies the skeleton's styles and chart helpers verbatim (TEMPLATE.md)."""
    sk, page = SKELETON.read_text(), TEMPLATE.read_text()
    style = re.search(r"<style>\n(.*?)</style>", sk, re.S).group(1)
    assert style in page
    for name in (
        "fillFacts",
        "tipBox",
        "placeTip",
        "addLine",
        "lineChart",
        "barChart",
        "legend",
        "fillTable",
        "xyChart",
    ):
        body = re.search(rf"  function {name}\(.*?\n  }}\n", sk, re.S).group(0)
        assert body in page, name


def test_routes_and_table_links(runs):
    resp = asyncio.run(routes.get_idea_study("idea-001", None))
    assert resp.status_code == 200 and b"IDEA-001" in resp.body
    with pytest.raises(HTTPException):
        asyncio.run(routes.get_idea_study("IDEA-999", None))
    layout = build_ideas_layout(asyncio.run(routes.list_ideas(None)))
    table = next(c for c in layout.children if getattr(c, "id", None) == "ideas-table")
    assert table.data[0]["study"] == f"[open ↗]({study_url(table.data[0]['id'])})"
    assert any(c.get("presentation") == "markdown" for c in table.columns)

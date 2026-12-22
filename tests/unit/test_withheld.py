"""A spec folder with WITHHELD.md keeps every number of its test out of git (G262). Made-up prices only."""

from __future__ import annotations

from types import SimpleNamespace

import nbformat
import pytest

from alpha_research.research_pack import index, withheld
from alpha_research.research_pack.build import build, build_condition
from alpha_research.research_pack.check import check_screen
from alpha_research.research_pack.home import pipeline
from alpha_research.research_pack.rerun import rerun
from alpha_research.research_pack.stages import StageStore
from alpha_research.research_pack.sync import resolve, sync
from alpha_research.signals.__main__ import _write_back
from alpha_research.signals.ledger import SignalLedger
from alpha_research.signals.screen import screen
from alpha_research.signals.spec import SignalManifest
from alpha_research.signals.store import SIGNAL_RUNS_ENV, run_dir
from tests.unit.signal_fixtures import TICKERS, cleared, market

pytestmark = pytest.mark.unit

THESIS = {
    "rationale": "A planted signal: it works because the test made it work.",
    "earns": {
        "source": "risk_premium",
        "detail": "nothing is earned here, because every price is made up",
    },
    "fails_when": [{"when": "the made-up prices change", "unmeasured": "made-up data"}],
}


def _screened(test_db, tmp_path, monkeypatch, *, marked: bool):
    monkeypatch.setenv(SIGNAL_RUNS_ENV, str(tmp_path / "signal_runs"))
    m = SignalManifest.model_validate(
        {
            "signal_id": "planted",
            "family": "test_family",
            "scope": "cross_sectional",
            "primary_horizon": 21,
            "rebalance_days": 5,
            "signal_fn": "tests.unit.signal_fixtures:planted_signal",
            "inputs": [{"kind": "etf_bars", "ids": TICKERS}],
            "target_universe": TICKERS,
            "idea_ids": ["IDEA-999"],
            "description": "A planted signal for tests.",
            "thesis": THESIS,
        }
    )
    ledger = SignalLedger(session=test_db)
    out = screen(
        m, clock="2013-12-31", ledger=ledger, bundle=market(), precheck=cleared(m)
    )
    spec_dir = tmp_path / index.RESEARCH / "signals" / "planted"
    spec_dir.mkdir(parents=True)
    spec = spec_dir / "signal.yaml"
    spec.write_text(m.to_yaml())
    if marked:
        (spec_dir / withheld.MARKER).write_text("why\nwhere\nwho\n")
    return m, out, spec, ledger


def _verified(m, pack):
    """The executed notebook a replay on the lake would leave; the made-up prices are not in the lake."""
    executed = nbformat.read(pack / "notebook.ipynb", as_version=4)
    executed.metadata["research_pack"]["replay_verified"] = True
    nbformat.write(executed, StageStore(run_dir(m)).run_dir / "notebook.executed.ipynb")


def test_marked_folder_gets_no_file_besides_the_marker(test_db, tmp_path, monkeypatch):
    m, _, spec, ledger = _screened(test_db, tmp_path, monkeypatch, marked=True)
    built = build(spec, execute=False)
    pack = run_dir(m) / "pack"
    assert sorted(p.name for p in spec.parent.iterdir()) == [
        "WITHHELD.md",
        "signal.yaml",
    ]
    assert built["report"] == str(pack / "report.md") and built["failtest"]
    for name in (
        "report.md",
        "notebook.ipynb",
        "failtest.md",
        "failtest.json",
        "report_assets",
    ):
        assert (pack / name).exists(), name
    _verified(m, pack)
    ok = check_screen(spec, ledger=ledger)
    assert ok["ok"], ok["problems"]
    # a saved notebook writes its addendum beside the report, so never into the spec folder
    nb = nbformat.read(pack / "notebook.ipynb", as_version=4)
    assert resolve(nb, pack / "notebook.ipynb").spec_dir == pack
    synced = sync(pack / "notebook.ipynb")  # the pack stands outside the checkout
    assert synced["notebook"] == str((pack / "notebook.ipynb").resolve())

    (spec.parent / "report.md").write_text("a number\n")
    leak = check_screen(spec, ledger=ledger)
    assert not leak["ok"] and any("would be committed" in p for p in leak["problems"])
    with pytest.raises(ValueError, match="WITHHELD"):
        rerun(spec)
    with pytest.raises(ValueError, match="WITHHELD"):
        build_condition(spec.parent / "condition.yaml")


def test_unmarked_folder_is_built_as_before(test_db, tmp_path, monkeypatch):
    m, _, spec, ledger = _screened(test_db, tmp_path, monkeypatch, marked=False)
    built = build(spec, execute=False)
    assert built["report"] == str(spec.parent / "report.md")
    assert {"report.md", "notebook.ipynb", "failtest.md"} <= {
        p.name for p in spec.parent.iterdir()
    }
    assert not (run_dir(m) / "pack").exists()


def test_index_and_card_line_hold_no_statistic(test_db, tmp_path, monkeypatch):
    m, out, spec, _ = _screened(test_db, tmp_path, monkeypatch, marked=True)
    monkeypatch.setattr(index, "repo_root", lambda: tmp_path)
    (test,) = index._screens([])
    assert test.stat == withheld.NOTE and test.pack_rel is None and test.native == ""
    page = index.write_markdown([test]).read_text()
    row = next(x for x in page.splitlines() if x.startswith("| ") and "planted" in x)
    said = []
    monkeypatch.setattr(
        "alpha_research.ideas.record_screen",
        lambda idea, **kw: said.append(kw["summary"]),
    )
    _write_back(out, str(spec))
    numbers = [f"{out['primary']['mean']:.3f}", f"{out['primary']['tstat']:.2f}"]
    assert said and withheld.NOTE in said[0]
    for text in (row, said[0]):
        assert "IC " not in text and "NW t" not in text and "BH p" not in text
        assert not any(n in text for n in numbers)


def test_home_page_links_the_study_and_not_the_missing_report():
    folder = "alpha_research/research/signals/planted"
    files = {
        f"{folder}/signal.yaml": "idea_ids: [IDEA-999]\n",
        f"{folder}/WITHHELD.md": "why\n",
    }
    assert pipeline.needed(sorted(files)) == sorted(files)
    (spec,) = pipeline._specs(files, {})["IDEA-999"]
    assert spec.withheld
    eda = SimpleNamespace(folder="knowledge/studies/s", run=True)
    row = SimpleNamespace(
        trials=[SimpleNamespace(signal_id="planted", date="2026-12-22")],
        specs=[spec],
        edas=[eda],
    )
    assert pipeline._report(row, None) == "knowledge/studies/s/eda.md"

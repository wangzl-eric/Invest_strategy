"""Research pack part 3 (WP-2.8, DX14 items 5 and 8): notebook → report sync, the
exploration addendum, replay edits, the pre-commit strip, re-runs with held verdict flips,
and `ideas fork`."""

import base64
import json
import re
import shutil
from pathlib import Path

import nbformat
import pandas as pd
import pytest
from nbformat.v4 import new_code_cell, new_markdown_cell, new_output

from alpha_research.research_pack import notebook as nbk
from alpha_research.research_pack import sync as sync_mod
from alpha_research.research_pack.stages import StageStore
from alpha_research.signals.ledger import SignalLedger
from alpha_research.signals.screen import screen
from alpha_research.signals.spec import SignalManifest
from alpha_research.signals.store import SIGNAL_RUNS_ENV, run_dir
from tests.unit.signal_fixtures import TICKERS, cleared, market

pytestmark = pytest.mark.unit

CLOCK = "2013-12-31"
PNG = base64.b64encode(
    bytes.fromhex(
        "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
        "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
    )
).decode()


def _manifest(**over):
    return SignalManifest.model_validate(
        {
            "signal_id": "planted",
            "family": "test_family",
            "scope": "cross_sectional",
            "primary_horizon": 21,
            "rebalance_days": 5,
            "signal_fn": "tests.unit.signal_fixtures:planted_signal",
            "inputs": [{"kind": "etf_bars", "ids": TICKERS}],
            "target_universe": TICKERS,
            "description": "A planted signal for tests.",
            **over,
        }
    )


@pytest.fixture
def ledger(test_db):
    return SignalLedger(session=test_db)


@pytest.fixture
def pack(tmp_path, monkeypatch, ledger):
    """A recorded screen with its spec under a fake repo root and a clean notebook."""
    monkeypatch.setenv(SIGNAL_RUNS_ENV, str(tmp_path / "runs"))
    monkeypatch.setattr(sync_mod, "repo_root", lambda: tmp_path)
    m = _manifest()
    spec_dir = tmp_path / "signals" / "planted"
    spec_dir.mkdir(parents=True)
    (spec_dir / "signal.yaml").write_text(m.to_yaml())
    screen(m, clock=CLOCK, ledger=ledger, bundle=market(), precheck=cleared(m))
    store = StageStore(run_dir(m))
    nb = nbk.clean(
        nbk.screen_notebook("signals/planted/signal.yaml", m, store.manifest())
    )
    nbformat.write(nb, spec_dir / "notebook.ipynb")
    (spec_dir / "report.md").write_text(
        "<!-- research-pack fingerprint: x -->\n# planted\n"
    )
    return {"m": m, "dir": spec_dir, "store": store, "root": tmp_path}


def _explore(nb, *cells):
    k = sync_mod.explore_index(nb)
    nb.cells = nb.cells[: k + 1] + list(cells)
    return nb


# -- sync and the exploration addendum ---------------------------------------------


def test_tagged_cells_reach_the_addendum_and_the_rest_do_not(pack):
    path = pack["dir"] / "notebook.ipynb"
    nb = nbformat.read(path, as_version=4)
    tagged = new_code_cell("print(1)", metadata={"tags": ["report"]})
    tagged.outputs = [
        new_output("stream", name="stdout", text="IC after 2015: 0.04\n"),
        new_output("stream", name="stderr", text="UserWarning: noise\n"),
        new_output("display_data", data={"image/png": PNG, "text/plain": "<Figure>"}),
    ]
    note = new_markdown_cell("The IC fades after 2015.", metadata={"tags": ["report"]})
    private = new_code_cell("secret = 42")
    private.outputs = [new_output("stream", name="stdout", text="not for the report\n")]
    nbformat.write(_explore(nb, tagged, note, private), path)

    out = sync_mod.sync(path)
    assert out["addendum"] and out["replay_edited_cells"] == []
    text = (pack["dir"] / "report.md").read_text()
    assert text.splitlines()[0].startswith(
        "<!-- research-pack fingerprint"
    )  # record intact
    block = text[text.index(sync_mod.BEGIN) :]
    assert "IC after 2015: 0.04" in block and "The IC fades after 2015." in block
    assert "UserWarning" not in block and "not for the report" not in block
    assert "Not pre-registered" in block
    assert list((pack["dir"] / "report_assets").glob("exploration_*.png"))
    state = json.loads((pack["store"].run_dir / "pack_state.json").read_text())
    assert state["addendum_cells"] == 2

    # untagging everything removes the addendum again; the record stays
    nb = nbformat.read(path, as_version=4)
    for c in nb.cells:
        c.metadata.pop("tags", None)
    nbformat.write(nb, path)
    sync_mod.sync(path)
    assert sync_mod.BEGIN not in (pack["dir"] / "report.md").read_text()


def test_a_replay_edit_is_recorded_not_applied(pack):
    path = pack["dir"] / "notebook.ipynb"
    nb = nbformat.read(path, as_version=4)
    code = [i for i, c in enumerate(nb.cells) if c.cell_type == "code"]
    nb.cells[code[2]].source += "\nscores = scores * 2  # an edit to the replay"
    nbformat.write(nb, path)
    out = sync_mod.sync(path)
    assert out["replay_edited_cells"] == [code[2]] and "rerun" in out["next"]


def test_addendum_survives_a_rebuild_and_exploration_cells_are_spliced_back(pack):
    path = pack["dir"] / "notebook.ipynb"
    nb = _explore(
        nbformat.read(path, as_version=4),
        new_code_cell("x = 1", metadata={"tags": ["report"]}),
    )
    nbformat.write(nb, path)
    sync_mod.sync(path)
    kept = sync_mod.current_addendum(pack["dir"] / "report.md")
    cells = sync_mod.exploration_cells(path)
    # a rebuild writes a fresh notebook and report ...
    fresh = nbk.clean(
        nbk.screen_notebook(
            "signals/planted/signal.yaml", pack["m"], pack["store"].manifest()
        )
    )
    nbformat.write(fresh, path)
    (pack["dir"] / "report.md").write_text(
        "<!-- research-pack fingerprint: x -->\n# rebuilt\n"
    )
    # ... and build_any puts the owner's work back
    sync_mod.splice_exploration(path, cells)
    (pack["dir"] / "report.md").write_text(
        sync_mod.with_addendum((pack["dir"] / "report.md").read_text(), kept)
    )
    again = nbformat.read(path, as_version=4)
    assert again.cells[-1].source == "x = 1"
    assert "# rebuilt" in (pack["dir"] / "report.md").read_text()
    assert sync_mod.BEGIN in (pack["dir"] / "report.md").read_text()


def test_precommit_strips_only_research_pack_notebooks(tmp_path):
    from alpha_research.research_pack.precommit import strip

    for meta, expect in (({"research_pack": {"fingerprint": "x"}}, True), ({}, False)):
        nb = nbformat.v4.new_notebook(cells=[new_code_cell("1")])
        nb.cells[0].outputs = [new_output("stream", name="stdout", text="1\n")]
        nb.cells[0].execution_count = 1
        nb.metadata.update(meta)
        path = tmp_path / f"n{expect}.ipynb"
        nbformat.write(nb, path)
        assert strip(path) is expect
        again = nbformat.read(path, as_version=4)
        assert bool(again.cells[0].outputs) is (not expect)


# -- re-runs ------------------------------------------------------------------------


def test_rerun_reproduces_then_holds_a_verdict_flip(pack, ledger):
    from alpha_research.research_pack.rerun import held, rerun, reruns, signoff

    spec = pack["dir"] / "signal.yaml"
    same = rerun(spec, ledger=ledger, bundle=market())
    assert same["outcome"] == "reproduced"
    assert not (pack["dir"] / "report.v2.md").exists()

    flipped = rerun(spec, ledger=ledger, bundle=market(edge=0.0))  # the edge is gone
    assert flipped["outcome"] == "moved" and flipped["status"] == "held"
    assert flipped["verdict_flipped"]
    assert flipped["verdict_recorded"] == "PASS" and flipped["verdict_rerun"] == "FAIL"
    report = (pack["dir"] / "report.v2.md").read_text()
    assert "held for the owner's sign-off" in report and "Moved numbers" in report
    # the record is untouched; the re-run has its own stages
    assert pack["store"].get("06_verdict", "verdict")["verdict"] == "PASS"
    assert (
        StageStore(pack["store"].run_dir, name="stages_v2").manifest()["provenance"]
        == "rerun-v2"
    )
    # the flip is a trial of its own in the family
    rows = ledger.family_summary("test_family")
    assert (rows["spec_hash"] == f"{pack['m'].spec_hash()}:rerun2").any()
    assert (rows["verdict"] == "HELD:FAIL").any()
    assert len(held(pack["store"])) == 1
    signoff(spec, 2, "owner")
    assert (
        not held(pack["store"]) and reruns(pack["store"])[0]["signed_off_by"] == "owner"
    )


# -- derived specs and ideas fork ---------------------------------------------------


def test_a_derived_spec_is_novel_and_stays_in_its_family():
    d = {"parent_idea": "IDEA-049", "family": "test_family", "fingerprint": "x"}
    m = _manifest(derived_from=d)
    assert m.spec_hash() == _manifest().spec_hash()  # provenance, not economics
    assert "derived_from" not in _manifest().to_yaml()
    with pytest.raises(ValueError, match="novel"):
        _manifest(derived_from=d, evidence_tier="documented")
    with pytest.raises(ValueError, match="family"):
        _manifest(derived_from={**d, "family": "other"})


def test_fork_writes_a_linked_derived_card_and_a_starter_notebook(pack, tmp_path):
    from alpha_research.ideas import fork as fork_mod
    from core.paths import repo_root

    ideas = tmp_path / "IDEAS.md"
    shutil.copy(repo_root() / "knowledge/reports/IDEAS.md", ideas)
    before = ideas.read_text()
    out = fork_mod.fork(
        "IDEA-049",
        spec=pack["dir"] / "signal.yaml",
        stage="03_scores/scores",
        slug="planted-fork",
        statement="A fork for tests.",
        sketch="the planted scores, ranked",
        scores=[2, 3, 4],
        ideas_path=ideas,
        forks_root=tmp_path / "forks",
        check=False,
    )
    text = ideas.read_text()
    new = out["idea"]
    assert (
        int(new[-3:])
        == max(int(x) for x in re.findall(r"^### IDEA-(\d{3})", before, re.M)) + 1
    )
    card = text[text.index(f"### {new} · planted-fork") :]
    assert "**derived after results**" in card and "evidence `novel`" in card
    assert f"family `{fork_mod.parent_card(before, 'IDEA-049')['family']}`" in card
    assert (
        f"[{new}](#idea-{new[-3:]}) a fork of its recorded" in text
    )  # the parent links back
    assert (
        f"| [{new[-3:]}](#idea-{new[-3:]}) | `signal` | **planted-fork** | 2 | 3 | 4 | **9** |"
        in text
    )
    lineage = json.loads(
        (tmp_path / "forks" / Path(out["fork"]).name / "fork.json").read_text()
    )
    assert lineage["derived_after_results"] and lineage["stage"] == "03_scores/scores"
    with pytest.raises(KeyError):
        fork_mod.fork(
            "IDEA-049",
            spec=pack["dir"] / "signal.yaml",
            stage="03_scores/nope",
            slug="bad",
            statement="s",
            sketch="s",
            scores=[1, 1, 1],
            ideas_path=ideas,
            forks_root=tmp_path / "forks",
            check=False,
        )


# -- the research index and browser -------------------------------------------------


def test_index_lists_every_test_and_links_notebooks_into_jupyterlab(
    tmp_path, monkeypatch
):
    from alpha_research.research_pack import index as ix

    monkeypatch.setattr(ix, "repo_root", lambda: tmp_path)
    (tmp_path / "alpha_research/research").mkdir(parents=True)
    tests = [
        ix.Test(
            "quick_screen",
            "screen__a",
            "a",
            "alpha_research/research/signals/a/signal.yaml",
            "alpha_research/research/signals/a",
            "PASS",
            "IC 0.2 | t 2",
            "2025-03-25",
            ["IDEA-001"],
            native="Sharpe at $50,000: long_flat 0.36",
        ),
        ix.Test(
            "formal_review",
            "review__b__r1",
            "b · run r1",
            "alpha_research/research/pool/b/manifest.yaml",
            None,
            "REVISE",
            "legacy run (before the native replay): not replayable",
            note="legacy",
        ),
    ]
    md = ix.write_markdown(tests).read_text()
    assert "[report](signals/a/report.md) · [notebook](signals/a/notebook.ipynb)" in md
    assert "IC 0.2 \\| t 2" in md  # a pipe inside a cell is escaped
    assert "b · run r1" in md and "**REVISE**" in md
    assert "/Users/" not in md
    link = ix._lab("alpha_research/research/signals/a/notebook.ipynb", "open")
    assert (
        'href="http://localhost:8888/lab/tree/alpha_research/research/signals/a/notebook.ipynb"'
        in link
    )


# -- interactive charts (plotly) --------------------------------------------------------


def test_interactive_charts_and_browser_pages(pack, tmp_path, monkeypatch):
    import plotly.graph_objects as go

    from alpha_research.research_pack import index as ix
    from alpha_research.research_pack import iplots
    from alpha_research.research_pack.report import screen_report

    figs = iplots.figures_from("quick_screen", pack["store"])
    assert {
        "scores",
        "ic",
        "folds",
        "decay",
        "baselines",
        "cumulative",
        "native",
    } <= set(figs)
    assert all(isinstance(f, go.Figure) for f in figs.values())
    assert iplots.preview(pd.DataFrame({"a": [1.0]}), "no dates") is None

    screen_report(pack["m"], pack["store"], spec_dir=pack["dir"])
    monkeypatch.setattr(ix, "repo_root", lambda: pack["root"])
    monkeypatch.setattr(ix, "shared_path", lambda *p: tmp_path.joinpath(*p))
    t = ix.Test(
        "quick_screen",
        "screen__planted",
        "planted",
        "signals/planted/signal.yaml",
        "signals/planted",
        "PASS",
        "IC",
        store=pack["store"],
    )
    home = ix.write_browser([t]).read_text()
    assert "make research" in home and "Notion hub" in home
    page = (tmp_path / "data/research_browser/tests/screen__planted.html").read_text()
    assert 'src="../plotly.min.js"' in page
    assert (
        'data-src="../assets/screen__planted/figs/ic.json"' in page
    )  # the report's IC chart is live
    assert "report_assets/ic.png" not in page
    assert (tmp_path / "data/research_browser/plotly.min.js").exists()
    stage_json = list(
        (tmp_path / "data/research_browser/assets/screen__planted").glob(
            "03_scores__scores.json"
        )
    )
    assert stage_json and "data" in json.loads(stage_json[0].read_text())

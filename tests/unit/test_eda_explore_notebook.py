"""An exploration that computes, at the top of a study's notebook (G257): the cells, the number check, the small charts."""

from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

import nbformat as nbf
import pandas as pd
import pytest

from alpha_research.research_pack.home import outputs
from knowledge.shared.eda import explore_nb as E
from knowledge.shared.eda import notebook as N

pytestmark = pytest.mark.unit

EDA = "# EDA — IDEA-901 a book\n\n## 1. Conclusion\n\nIt adds up.\n"
CELLS = '''"""Why this file."""
ROOT = "only for a script"

# %% [markdown]
# # 甲：数据探索
#
# 股票一天最多亏 5.2%。

# %% [markdown]
# ## 1. 参数

# %%
TAIL = 0.05

# %% [markdown]
# ## 2. 坏日子
#
# 最差的 5% 里，亏 {said}%。

# %%
print("最差一天 -5.20，平均 -3.13")
'''


def folder(tmp_path: Path, said: str = "3.1", cells: bool = True) -> Path:
    f = tmp_path / "2026-12-20_eda_x"
    f.mkdir()
    (f / "eda.md").write_text(EDA)
    (f / "eda_results.json").write_text(json.dumps([]))
    if cells:
        (f / N.EXPLORE).write_text(CELLS.replace("{said}", said))
    return f


def ran(f: Path) -> nbf.NotebookNode:
    """The folder's notebook as if it had run: the one cell that prints has its line."""
    nb = nbf.v4.new_notebook(cells=N.build_cells(f))
    for c in nb.cells:
        if c.cell_type == "code" and c.source.startswith("print("):
            c.outputs = [nbf.v4.new_output("stream", text="最差一天 -5.20，平均 -3.13\n")]
    return nb


class TestCells:
    def test_marks_split_text_from_code_and_the_preamble_is_no_cell(self, tmp_path):
        got = N.explore_cells(folder(tmp_path))
        assert [k for k, _ in got] == ["md", "md", "code", "md", "code"]
        assert got[0][1].startswith("# 甲：数据探索\n\n股票")
        assert got[2][1] == "TAIL = 0.05"
        assert "only for a script" not in "".join(t for _, t in got)

    def test_the_exploration_comes_first_and_the_saved_study_below_a_divider(
        self, tmp_path
    ):
        text = [c.source for c in N.build_cells(folder(tmp_path))]
        assert text[0].startswith("# 甲") and text[1] == N.SETUP
        cut = next(i for i, t in enumerate(text) if t.startswith(N.SAVED_BELOW[:20]))
        assert "EDA — IDEA-901 a book" in text[cut]
        assert any("## 2. 坏日子" in t for t in text[:cut])
        assert any("## 1. Conclusion" in t for t in text[cut:])
        # the script is not named among the study's own ones, whose re-run writes files
        assert all(N.EXPLORE not in t for t in text[cut:])

    def test_a_folder_without_one_keeps_its_notebook_and_its_stamp(self, tmp_path):
        f = folder(tmp_path, cells=False)
        assert N.explore_cells(f) == []
        assert N.READ_ONLY in N.build_cells(f)[0].source
        h = hashlib.sha256()
        for name in N.SOURCES:
            h.update(name.encode())
            h.update((f / name).read_bytes() if (f / name).exists() else b"-")
        assert N.digest(f) == h.hexdigest()[:16]
        (f / N.EXPLORE).write_text(CELLS)
        assert N.digest(f) != h.hexdigest()[:16]  # an edit makes the notebook stale


class TestNumbers:
    def test_a_number_that_stands_in_an_output_or_a_parameter_passes(self, tmp_path):
        # 5.2 and 3.1 in the printed line (another sign, fewer decimals), 5% in TAIL = 0.05
        assert N.loose_numbers(ran(folder(tmp_path))) == []

    def test_a_number_that_no_output_shows_is_named_with_its_section(self, tmp_path):
        assert N.loose_numbers(ran(folder(tmp_path, said="3.4"))) == ["2. 坏日子: 3.4%"]

    def test_charts_count_whether_their_numbers_are_listed_or_packed(self):
        import base64

        import numpy as np

        packed = base64.b64encode(np.array([7.25]).tobytes()).decode()
        for y in ([7.25], {"dtype": "f8", "bdata": packed}):
            cell = nbf.v4.new_code_cell("draw()")
            fig = {"data": [{"y": y, "line": {"width": 99}}], "layout": {}}
            cell.outputs = [
                nbf.v4.new_output("display_data", data={outputs.PLOTLY: fig})
            ]
            assert 7.25 in N._shown(cell) and 99 not in N._shown(cell)

    def test_the_build_refuses_a_loose_number_and_writes_nothing(
        self, tmp_path, monkeypatch
    ):
        f = folder(tmp_path, said="3.4")
        monkeypatch.setattr(N, "execute", lambda nb, folder: None)
        state, why = N.build(f)
        assert state == "failed" and "3.4" in why
        assert not (f / N.NAME).exists()


class TestCharts:
    @pytest.fixture
    def shown(self, monkeypatch):
        figs = []
        monkeypatch.setattr(E, "_show", figs.append)
        E.names({"EQ": "股票", "recorded": "M-010 旧底仓", "SPY": "标普 500（SPY）"})
        return figs

    def test_one_chart_and_a_grid_of_charts_both_draw_with_their_unit(self, shown):
        days = pd.date_range("2020-01-01", periods=30)
        df = pd.DataFrame({"EQ": range(30), "recorded": 1.0}, index=days)
        E.lines(df, "线", unit="%")
        E.panels(df, "小图", unit="%")
        E.histograms(df + 0.0, "分布")
        E.bars(df.iloc[:3].T, "柱", unit="%")
        E.stack(df.iloc[:3], "叠", unit="%")
        E.heat(df.iloc[:3], "热力")
        assert len(shown) == 6
        assert [f.layout.yaxis.title.text for f in shown[:2]] == ["%", "%"]

    def test_a_module_keeps_its_colour_in_every_chart(self, shown):
        df = pd.DataFrame(
            {"recorded": [1.0, 2.0]}, index=pd.date_range("2020", periods=2)
        )
        E.lines(df, "线")
        E.panels(df, "小图")
        assert {f.data[0].line.color for f in shown} == {E.SLOTS[1]}

    def test_long_names_go_on_two_lines_and_minus_zero_is_zero(self, shown):
        E.bars(pd.DataFrame({"a": [-0.004, 1.0]}, index=["recorded", "SPY"]), "柱")
        assert list(shown[0].layout.xaxis.ticktext) == [
            "M-010<br>旧底仓",
            "标普 500<br>（SPY）",
        ]
        assert list(shown[0].data[0].text) == ["0.0", "1.0"]
        assert E._num(-1234.5, 1) == "-1,234.5" and E._num(-0.001, 2) == "0.00"

    def test_the_reader_refuses_the_years_kept_for_a_last_check(self):
        with pytest.raises(ValueError, match="1993"):
            E.fred("DGS10", start="1990-01-01")
        with pytest.raises(ValueError):
            E.fred("DGS10", end="2026-01-01")


def test_the_card_page_says_which_notebook_can_be_run_again():
    base = "knowledge/studies/s/"
    plain = outputs.listing(
        "knowledge/studies/s", [base + "eda.md", base + "eda.ipynb"], {}
    )
    live = outputs.listing(
        "knowledge/studies/s",
        [base + "eda.md", base + "eda.ipynb", base + N.EXPLORE],
        {},
    )
    assert not outputs.computes(plain) and outputs.computes(live)
    note = {i.name: i.note for i in live}["eda.ipynb"]
    assert "改了参数能重跑" in note
    assert "不重跑" in {i.name: i.note for i in plain}["eda.ipynb"]


def test_a_study_that_keeps_two_notebooks_opens_the_computed_one():
    from types import SimpleNamespace

    from alpha_research.research_pack.home import page, pipeline

    s = "knowledge/studies/s"
    old, new, cells = (
        f"{s}/{n}" for n in ("eda.ipynb", "eda_walkthrough.ipynb", N.EXPLORE)
    )
    for paths, wanted in (
        ([old], old),
        ([new], new),
        ([old, new], old),  # neither computes: the one somebody wrote, as before
        ([old, cells], old),  # the builder's own file, computed
        ([old, new, cells], new),
        ([f"{s}/eda.md"], ""),
    ):
        assert outputs.notebook(s, paths) == wanted, paths
    items = outputs.listing(s, [old, new, cells], {})
    notes = {i.name: i.note for i in items}
    assert notes["eda_walkthrough.ipynb"] == outputs.LIVE
    assert notes["eda.ipynb"] == outputs.OLD
    view = SimpleNamespace(outputs={"IDEA-1": [(s, items)]}, reading=None)
    row = pipeline.Row("IDEA-1", "x", "甲", "unvalidated")
    got = page._outputs_block(row, view, page.Links())
    assert f'href="/lab?open={new}"' in got and f'href="/lab?open={old}"' not in got


def test_the_repository_check_names_a_committed_exploration_with_a_loose_number(
    tmp_path,
):
    studies = tmp_path / "knowledge" / "studies"
    studies.mkdir(parents=True)
    for said, wanted in (("3.1", 0), ("3.4", 1)):
        (studies / said).mkdir()
        f = folder(studies / said, said)
        nb = ran(f)
        nb.metadata[N.META] = {"version": 2, "source": N.digest(f), "files": {}}
        nbf.write(nb, f / N.NAME)
        got = [p for p in N.problems(tmp_path, [f]) if "stand in no output" in p]
        assert len(got) == wanted
        assert all("2. 坏日子: 3.4%" in p for p in got)


def test_a_market_exploration_without_eda_md_is_built_from_its_cells(tmp_path):
    f = folder(tmp_path)
    (f / "eda.md").unlink()
    cells = N.build_cells(f)
    assert cells[0].cell_type == "markdown" and cells[1].source == N.SETUP
    assert not any(N.SAVED_BELOW in c.source for c in cells)
    state, detail = N.build(f, run=False)
    assert (state, detail) == ("written", N.NAME)
    assert N.state(f) == "fresh"
    (f / N.EXPLORE).unlink()
    (f / N.NAME).unlink()
    assert N.build(f, run=False) == ("failed", f"no eda.md and no {N.EXPLORE}")


def test_a_saved_vix_line_is_refused_and_vix_open_interest_is_not(tmp_path):
    f = folder(tmp_path)
    long = list(range(N.MAX_VIX_POINTS + 1))

    def save(name: str, y) -> None:
        cell = nbf.v4.new_code_cell("x")
        fig = {
            "data": [{"type": "scatter", "name": name, "y": y}],
            "layout": {"title": {"text": "一张图"}},
        }
        cell.outputs = [
            nbf.v4.new_output(
                "display_data", data={"application/vnd.plotly.v1+json": fig}
            )
        ]
        nbf.write(nbf.v4.new_notebook(cells=[cell]), f / "eda.ipynb")

    save("VIX3M", long)
    assert N.vix_lines(f) == ["一张图"]
    save(
        "VIX", {"dtype": "f8", "bdata": base64.b64encode(bytes(8 * len(long))).decode()}
    )
    assert N.vix_lines(f) == ["一张图"]
    for name, y in (
        ("VIX", long[: N.MAX_VIX_POINTS]),
        ("VIX 期货未平仓量", long),
        ("标普 500", long),
    ):
        save(name, y)
        assert N.vix_lines(f) == []

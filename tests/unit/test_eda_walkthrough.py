"""The EDA walkthrough notebook and its place on the home page (G232): read-only, built from saved outputs."""

from __future__ import annotations

import gzip
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import nbformat as nbf
import numpy as np
import pytest

from alpha_research.research_pack.home import outputs, readclone, server
from knowledge.shared.eda import notebook as N
from knowledge.shared.eda import walkthrough as W

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
REAL = ROOT / "knowledge/studies/2026-12-21_eda_vix-term-premium"

EDA = (
    "# EDA — IDEA-901\n\nPlan: `eda_plan.md`.\n\n## 1. Economic logic\n\nWho pays.\n\n"
    "## 2. Implications: results\n\n<!-- eda-table:start -->\n| check |\n<!-- eda-table:end -->\n\n"
    "## 3. Standard panels\n\nP1.\n\n## 7. Predictive looks\n\nOne look.\n\n## 8. Conclusion\n\nConcluded: 2026-12-20\n"
)


def eda_folder(tmp_path: Path, name="2026-12-20_eda_x") -> Path:
    f = tmp_path / name
    (f / "data").mkdir(parents=True)
    (f / "eda.md").write_text(EDA)
    (f / "eda_results.json").write_text(
        json.dumps([{"check": "c1", "status": "holds", "numbers": {"a": 1.0}}])
    )
    (f / "p7_looks.json").write_text(
        json.dumps([{"look_id": "P7-1", "n": 5, "question": "q?"}])
    )
    (f / "data" / "panels.json").write_text(json.dumps({"P1": {"x": 1.0, "y": 2.0}}))
    with gzip.open(f / "data" / "rows.csv.gz", "wt") as g:
        g.write("date,v\n2020-01-01,1\n2020-01-02,2\n")
    return f


class TestNotebook:
    def test_one_section_per_eda_section_with_the_saved_outputs_under_it(
        self, tmp_path
    ):
        cells = N.build_cells(eda_folder(tmp_path))
        text = "\n".join(c.source for c in cells)
        for head in (
            "## 1. Economic logic",
            "## 2. Implications: results",
            "## 3. Standard panels",
            "## 7. Predictive looks",
        ):
            assert head in text
        assert "W.results_table(HERE)" in text and "W.looks_table(HERE)" in text
        assert "data/panels.json" in text and "data/rows.csv.gz" in text
        assert "eda-table" not in text  # the table markers are not shown

    def test_the_notebook_is_read_only(self, tmp_path):
        cells = N.build_cells(eda_folder(tmp_path))
        code = "\n".join(c.source for c in cells if c.cell_type == "code")
        live = code.split("# To make the numbers again")[0]
        for word in (
            "run_look",
            "run_looks",
            "ledger",
            "record_look",
            "subprocess",
            "checks",
            "predictive",
        ):
            assert word not in live
        import ast

        tree = ast.parse(Path(W.__file__).read_text())
        modules = {
            n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
        }
        modules |= {
            a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names
        }
        used = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | {
            n.id for n in ast.walk(tree) if isinstance(n, ast.Name)
        }
        assert not [
            m
            for m in modules
            if m.startswith(
                (
                    "knowledge.shared.eda.predictive",
                    "alpha_research",
                    "sqlite3",
                    "duckdb",
                    "subprocess",
                )
            )
        ]
        assert not used & {
            "run_look",
            "record_look",
            "connect",
            "write_text",
            "to_csv",
            "open_ledger",
        }
        assert "counted" in code  # the commented re-run says looks are counted

    def test_every_saved_file_is_shown_whatever_folder_it_sits_in(self, tmp_path):
        """G254: only ``data/`` and top-level JSON were read, and fifteen notebooks left out all of ``results/``."""
        f = eda_folder(tmp_path)
        for rel in (
            "results/book.csv",
            "results/p7_looks.json",  # not the top-level file of that name
            "real_curve/costs.csv",
            "monthly.csv",
            "sandbox_log.jsonl",
            "deliverable/run.json",
            "x_assets/fig.json",
        ):
            (f / rel).parent.mkdir(exist_ok=True)
            (f / rel).write_text("a,b\n1,2\n" if rel.endswith(".csv") else '{"a": 1}\n')
        text = "\n".join(c.source for c in N.build_cells(f))
        for rel in (
            "results/book.csv",
            "results/p7_looks.json",
            "real_curve/costs.csv",
            "monthly.csv",
            "data/panels.json",
        ):
            assert f"W.show_file(HERE / '{rel}')" in text, rel
        assert "deliverable/run.json" not in text and "x_assets" not in text
        shown = [line for line in text.splitlines() if line.startswith("W.show_file")]
        assert shown[-1] == "W.show_file(HERE / 'sandbox_log.jsonl')"

    def test_files_beyond_the_limit_are_named_not_dropped(self, tmp_path):
        f = eda_folder(tmp_path)
        for i in range(N.MAX_FILES + 3):
            (f / "data" / f"z{i:02d}.json").write_text('{"a": 1}')
        text = "\n".join(c.source for c in N.build_cells(f))
        assert "more saved files" in text
        assert all(f"z{i:02d}.json" in text for i in range(N.MAX_FILES + 3))

    def test_the_rerun_cell_names_only_scripts_that_are_in_the_folder(self, tmp_path):
        f = eda_folder(tmp_path)
        (f / "checks.py").write_text('"""The checks."""\n')
        (f / "r0.py").write_text('"""Rebuild the book. More.\n\nDetails."""\n')
        cells = N.build_cells(f)
        code = cells[-1].source
        assert "run_panels.py" not in code and f"studies/{f.name}/r0.py" in code
        assert f"knowledge.shared.eda run knowledge/studies/{f.name}" in code
        assert "- `r0.py`: Rebuild the book. More." in cells[-2].source
        assert not [x for x in code.splitlines() if x and not x.startswith("#")]

    def test_a_notebook_is_stale_when_a_file_it_shows_has_changed(self, tmp_path):
        f = eda_folder(tmp_path)
        assert N.build(f, run=False)[0] == "written"
        assert N.build(f, run=False)[0] == "fresh"
        (f / "data" / "panels.json").write_text(json.dumps({"P1": {"x": 9.0}}))
        assert N.changed(f) == ["data/panels.json"]
        assert N.state(f) == "fresh"  # what the pre-check of a trial reads: unchanged
        assert "older version of 1 saved file" in N.problems(tmp_path, [f])[0]
        assert N.build(f, run=False)[0] == "written" and N.changed(f) == []
        # a file that is not on this machine is no reason to remake the notebook; a new one is
        (f / "data" / "rows.csv.gz").unlink()
        assert N.build(f, run=False)[0] == "fresh"
        (f / "extra.json").write_text('{"a": 1}')
        assert N.build(f, run=False)[0] == "written"

    def test_the_check_names_a_notebook_that_leaves_out_a_committed_file(
        self, tmp_path
    ):
        root = tmp_path / "repo"
        f = eda_folder(root / "knowledge" / "studies")
        N.build(f, run=False)
        (f / "results").mkdir()
        (f / "results" / "book.json").write_text('{"a": 1}')
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        assert N.problems(root, [f]) == []  # not in git yet: a file someone is writing
        git("add", ".", cwd=root)
        bad = N.problems(root, [f])
        assert len(bad) == 1 and "results/book.json" in bad[0] and "--force" in bad[0]
        N.build(f, run=False, force=True)
        assert N.problems(root, [f]) == []

    def test_it_runs_and_opens_with_outputs(self, monkeypatch):
        # the study's own cells (explore_cells.py) read the data lake, which CI does not have: the record cells run here
        monkeypatch.setattr(N, "explore_cells", lambda folder: [])
        nb = nbf.v4.new_notebook(cells=N.build_cells(REAL))
        assert N.execute(nb, REAL) is None
        outs = [
            o for c in nb.cells if c.cell_type == "code" for o in c.get("outputs", [])
        ]
        assert outs and not [o for o in outs if o["output_type"] == "error"]

    def test_a_file_that_is_not_here_is_named_and_skipped(self, tmp_path, capsys):
        assert W.load(tmp_path / "gone.json") is None
        assert "not on this machine: gone.json" in capsys.readouterr().out

    def test_nested_saved_data_becomes_tables(self):
        got = dict(
            W.frames(
                {
                    "a": {"x": 1, "y": 2},
                    "b": [{"d": "2020-01-01", "v": 1}, {"d": "2020-01-02", "v": 2}],
                    "s": 3,
                },
                "f",
            )
        )
        assert set(got) == {"f", "f / b"} or "f / b" in got
        assert list(got["f / b"].columns) == ["d", "v"]

    def test_no_value_of_a_nested_file_is_left_out(self):
        deep = {
            "a": {"b": {"c": {"d": {"e": {"f": 41}, "g": [42, [43]]}}}},
            "h": [[44]],
        }
        mixed = {"rows": [{"x": 45}, 46], "s": 47}
        text = " ".join(
            str(v)
            for obj in (deep, mixed)
            for _, df in W.frames(obj, "t")
            for row in df.values.tolist()
            for v in row
        )
        assert all(str(n) in text for n in range(41, 48))

    def test_a_file_with_too_many_tables_says_so(self, tmp_path, capsys):
        many = {f"k{i}": {"a": 1, "b": {"c": 2}} for i in range(W.MAX_FRAMES)}
        (tmp_path / "big.json").write_text(json.dumps(many))
        W.show_file(tmp_path / "big.json")
        assert (
            f"{W.MAX_FRAMES} of the {2 * W.MAX_FRAMES} tables"
            in capsys.readouterr().out
        )

    def charts(self, monkeypatch):
        import plotly.graph_objects as go

        drawn = []
        monkeypatch.setattr(go.Figure, "show", lambda fig: drawn.append(fig))
        monkeypatch.setattr(W, "_drawn", {"line": 0, "bar": 0})
        return drawn

    def test_a_csv_of_daily_returns_is_drawn_as_a_running_sum(
        self, tmp_path, monkeypatch
    ):
        """pandas 3 reads CSV text as its own type, not ``object``: no CSV table got a chart before G254."""
        drawn = self.charts(monkeypatch)
        days = [
            f"20{10 + i // 336}-{i // 28 % 12 + 1:02d}-{i % 28 + 1:02d}"
            for i in range(1300)
        ]
        rets = np.random.default_rng(0).choice([-0.01, 0.01], len(days)).tolist()
        (tmp_path / "r.csv").write_text(
            ",ret,held\n" + "\n".join(f"{d},{r},1" for d, r in zip(days, rets)) + "\n"
        )
        W.show_file(tmp_path / "r.csv")
        assert len(drawn) == 1 and [t.name for t in drawn[0].data] == ["ret"]
        assert len(drawn[0].data[0].x) == W.MAX_POINTS
        assert drawn[0].data[0].y[-1] == pytest.approx(sum(rets), abs=1e-4)
        title = drawn[0].layout.title.text
        assert "逐日相加" in title and "2 列里的 1 列" in title

    def test_no_curve_through_a_table_with_several_rows_a_day_or_through_a_log(
        self, tmp_path, monkeypatch
    ):
        drawn = self.charts(monkeypatch)
        rows = [f"2020-01-{d:02d},{t},{d}" for d in range(1, 20) for t in ("A", "B")]
        (tmp_path / "long.csv").write_text("date,ticker,value\n" + "\n".join(rows))
        W.show_file(tmp_path / "long.csv")
        (tmp_path / "sandbox_log.jsonl").write_text(
            "\n".join(
                json.dumps({"time": f"2020-01-{d:02d}", "n": d}) for d in range(1, 20)
            )
        )
        W.show_file(tmp_path / "sandbox_log.jsonl")
        assert drawn == []

    def test_a_chart_is_saved_as_data_and_the_home_page_draws_it(self, tmp_path):
        """JupyterLab runs no script of a notebook made elsewhere: a chart saved as a script stays blank there (G254)."""
        f = eda_folder(tmp_path)
        nb = nbf.v4.new_notebook(
            cells=[
                nbf.v4.new_code_cell(
                    N.SETUP.replace(
                        "pathlib.Path.cwd()", f"pathlib.Path({str(ROOT)!r})", 1
                    )
                ),
                nbf.v4.new_code_cell(
                    "import pandas as pd\n"
                    "for t in ('one', 'two'):\n"
                    "    W.chart(pd.DataFrame({'v': [1.0, 2.0, 3.0]}, index=list('abc')), t)"
                ),
            ]
        )
        assert N.execute(nb, f) is None
        outs = [o for o in nb.cells[1].outputs if o.output_type == "display_data"]
        assert len(outs) == 2 and all(list(o.data) == [outputs.PLOTLY] for o in outs)
        body = outputs.serve(
            "knowledge/studies/s/eda.ipynb", nbf.writes(nb).encode(), False
        )[1].decode()
        assert body.count("Plotly.newPlot(") == 2 and body.count("cdn.plot.ly") == 1

    def test_state_missing_fresh_stale_and_a_scaffold_is_replaced_but_an_owners_notebook_is_not(
        self, tmp_path
    ):
        f = eda_folder(tmp_path)
        scaffold = nbf.v4.new_notebook(
            cells=[
                nbf.v4.new_code_cell(
                    "import sys, importlib.util, pathlib\nHERE = pathlib.Path.cwd()"
                )
            ]
        )
        nbf.write(scaffold, f / "eda.ipynb")
        assert N.state(f) == "missing" and N.target(f).name == "eda.ipynb"
        assert N.build(f, run=False)[0] == "written" and N.state(f) == "fresh"
        assert N.build(f, run=False)[0] == "fresh"
        (f / "eda.md").write_text(EDA + "\nAn edit.\n")
        assert N.state(f) == "stale"
        own = tmp_path / "own"
        own.mkdir()
        (own / "eda.md").write_text(EDA)
        nbf.write(
            nbf.v4.new_notebook(
                cells=[nbf.v4.new_code_cell("print('my own analysis')")]
            ),
            own / "eda.ipynb",
        )
        assert N.build(own, run=False)[1] == "eda_walkthrough.ipynb"
        assert "my own analysis" in (own / "eda.ipynb").read_text()

    def test_problems_name_the_command(self, tmp_path):
        f = eda_folder(tmp_path)
        bad = N.problems(tmp_path, [f])
        assert len(bad) == 1 and "python -m knowledge.shared.eda notebook" in bad[0]
        N.build(f, run=False)
        assert N.problems(tmp_path, [f]) == []

    def test_a_planned_eda_has_no_walkthrough_to_make(self, tmp_path):
        f = tmp_path / "p"
        f.mkdir()
        (f / "eda.md").write_text("# plan\n\nnothing concluded\n")
        assert N.refresh(f) == "not concluded" and not (f / "eda.ipynb").exists()

    def test_the_report_check_names_a_concluded_eda_without_a_notebook(self, tmp_path):
        from alpha_research.research_pack.home import cli

        f = eda_folder(tmp_path, "2026-12-20_eda_x")
        folder = tmp_path / "knowledge" / "studies"
        folder.mkdir(parents=True)
        (f.parent / f.name).rename(folder / f.name)
        (folder / f.name / "study.yaml").write_text("kind: eda\ncard: IDEA-901\n")
        assert any("walkthrough notebook is missing" in b for b in N.problems(tmp_path))
        assert callable(cli._report_problems)

    def test_the_committed_walkthroughs_are_fresh(self):
        assert N.problems(ROOT) == []


class TestWithheld:
    def listed(self, tmp_path, monkeypatch, local_only=False):
        from knowledge.shared.eda import withheld

        f = eda_folder(tmp_path / "knowledge" / "studies", "2026-12-20_eda_v")
        (f / "data" / "vendor.csv").write_text(
            "date,settle,oi\n2020-01-01,4321.123456,987654\n2020-01-02,4322.654321,987655\n"
        )
        rule = withheld.Rule(
            r"^knowledge/studies/2026-12-20_eda_v/data/vendor\.csv$",
            "CME",
            "the data terms",
            rows=2,
            columns=("date", "settle", "oi"),
            dates="2020-01-01 到 2020-01-02（列 date）",
            local_only=local_only,
        )
        monkeypatch.setattr(withheld, "WITHHELD", (rule,))
        return f

    def test_match_uses_the_path_from_the_repository_root(self, tmp_path, monkeypatch):
        from knowledge.shared.eda import withheld

        f = self.listed(tmp_path, monkeypatch)
        assert withheld.match(withheld.repo_relative(str(f / "data" / "vendor.csv")))
        assert not withheld.match(
            withheld.repo_relative(str(f / "data" / "panels.json"))
        )

    def test_a_table_outside_data_follows_the_studys_own_inputs(
        self, tmp_path, monkeypatch, capsys
    ):
        """G254: ``results/`` is shown now, and no one had read its tables one by one for the list."""
        from knowledge.shared.eda import withheld

        f = eda_folder(tmp_path / "knowledge" / "studies", "2026-12-20_eda_v")
        (f / "results").mkdir()
        table = "date,ret\n2020-01-01,0.123456\n2020-01-02,0.234567\n"
        for rel in ("results/daily.csv", "monthly.csv", "data/read.csv"):
            (f / rel).write_text(table)
        (f / "results" / "rest.json").write_text('{"sharpe": 0.5}')
        (f / "sandbox_log.jsonl").write_text('{"time": "2020-01-01", "read": "x"}\n')

        def rules():
            files = ("results/daily.csv", "monthly.csv", "data/read.csv")
            files += ("results/rest.json", "sandbox_log.jsonl")
            return [r for r in files if withheld.rule_for(f / r)]

        (f / "study.yaml").write_text("inputs:\n- dataset: yfinance/bars/etf_us/1d\n")
        assert rules() == []
        for vendor in (
            "databento/futures_chain/cme/1d",
            "cboe/vix/1d",
            "features/options/iv_cm_v2/cme_es/1d",
        ):
            (f / "study.yaml").write_text(f"inputs:\n- dataset: {vendor}\n")
            assert rules() == ["results/daily.csv", "monthly.csv"], vendor
        monkeypatch.setenv(withheld.PUBLIC_BUILD, "1")
        W.show_file(f / "results" / "daily.csv")
        out = capsys.readouterr().out
        assert "daily.csv：2 行" in out and "0.123456" not in out
        nb = nbf.v4.new_notebook(
            cells=[nbf.v4.new_code_cell("W.show_file(HERE / 'results/daily.csv')")]
        )
        nb.cells[0].outputs = [
            nbf.v4.new_output("display_data", data={"text/html": "<table>0.123456"})
        ]
        nb.metadata[N.META] = {"source": N.digest(f)}
        nbf.write(nb, f / "eda.ipynb")
        assert N.leaks(f) == ["results/daily.csv"]

    def test_the_public_build_saves_a_summary_and_a_person_running_it_sees_the_rows(
        self, tmp_path, monkeypatch, capsys
    ):
        from knowledge.shared.eda import withheld

        f = self.listed(tmp_path, monkeypatch)
        monkeypatch.setenv(withheld.PUBLIC_BUILD, "1")
        W.show_file(f / "data" / "vendor.csv")
        saved = capsys.readouterr().out
        assert (
            "vendor.csv：2 行" in saved
            and "date, settle, oi" in saved
            and "2020-01-01 到 2020-01-02" in saved
        )
        assert (
            withheld.MARK in saved
            and "4321.123456" not in saved
            and "987654" not in saved
        )
        monkeypatch.delenv(withheld.PUBLIC_BUILD)
        W.show_file(f / "data" / "vendor.csv")
        assert "4321.123456" in capsys.readouterr().out

    def test_the_check_names_a_saved_notebook_that_shows_rows_of_a_listed_file(
        self, tmp_path, monkeypatch
    ):
        f = self.listed(tmp_path, monkeypatch)
        nb = nbf.v4.new_notebook(
            cells=[nbf.v4.new_code_cell("W.show_file(HERE / 'data/vendor.csv')")]
        )
        nb.cells[0].outputs = [
            nbf.v4.new_output(
                "display_data",
                data={"text/html": "<table><tr><td>4321.123456</td></tr></table>"},
            )
        ]
        nb.metadata[N.META] = {"source": N.digest(f)}
        nbf.write(nb, f / "eda.ipynb")
        assert N.leaks(f) == ["data/vendor.csv"]
        nb.cells[0].outputs = [
            nbf.v4.new_output("stream", name="stdout", text="【不在公开副本里】 vendor.csv：2 行")
        ]
        nbf.write(nb, f / "eda.ipynb")
        assert N.leaks(f) == []

    def test_a_built_notebook_of_a_listed_file_holds_no_row_of_it(
        self, tmp_path, monkeypatch
    ):
        f = self.listed(tmp_path, monkeypatch)
        monkeypatch.setattr(N, "execute", lambda nb, folder, timeout=300: None)
        cells = N.build_cells(f)
        assert any("data/vendor.csv" in c.source for c in cells)

    def test_the_committed_notebooks_hold_no_row_of_any_listed_file(self):
        """Long decimals of every listed file's first rows must not appear in the notebook of its folder; a file that is
        not on this machine (git-ignored, G236) is checked by its stored description alone.
        """
        import csv
        import re

        from knowledge.shared.eda import withheld

        for rule in withheld.WITHHELD:
            rel = rule.pattern.strip("^$").replace("\\", "")
            path = ROOT / rel
            text = N.target(path.parent.parent).read_text()
            assert withheld.MARK in text and f"{rule.rows} 行" in text, rel
            if not path.exists():
                assert rule.local_only, f"{rel} is committed-listed but absent"
                continue
            opener = gzip.open if rel.endswith(".gz") else open
            with opener(path, "rt", newline="") as fh:
                rows = [r for _, r in zip(range(80), csv.reader(fh))]
            values = {
                v for r in rows[1:] for v in r if re.fullmatch(r"-?\d+\.\d{5,}", v)
            }
            assert not [v for v in values if v in text], rel

    def test_every_stored_description_matches_its_file_where_the_file_is_here(self):
        from knowledge.shared.eda import withheld

        checked = 0
        for rule in withheld.WITHHELD:
            path = ROOT / rule.pattern.strip("^$").replace("\\", "")
            if path.exists():
                checked += 1
                assert W.describe(path) == (
                    rule.rows,
                    rule.columns,
                    rule.dates,
                ), path.name
        assert (
            checked >= len(withheld.WITHHELD) - 6
        )  # the six git-ignored files may be absent

    def test_the_six_git_ignored_files_are_marked_local_only(self):
        from knowledge.shared.eda import withheld

        local = sorted(
            r.pattern.rsplit("/", 1)[-1] for r in withheld.WITHHELD if r.local_only
        )
        assert local == sorted(
            [
                r"calendars\.csv$",
                r"cycles\.csv$",
                r"daily_vol\.csv$",
                r"event_straddles\.csv$",
                r"open_interest\.csv$",
                r"straddles\.csv$",
            ]
        )

    def test_with_the_file_absent_the_cell_the_build_and_the_check_do_not_fail(
        self, tmp_path, monkeypatch, capsys
    ):
        """A git-ignored file is missing in CI, a fresh clone and the reading clone (G236)."""
        from knowledge.shared.eda import withheld

        f = self.listed(tmp_path, monkeypatch, local_only=True)
        (f / "data" / "vendor.csv").unlink()
        assert any(
            p.name == "vendor.csv" for p in N._data_files(f)
        )  # the notebook lists it all the same
        assert any("data/vendor.csv" in c.source for c in N.build_cells(f))
        W.show_file(
            f / "data" / "vendor.csv"
        )  # a person's run, file absent: the stored summary, no failure
        out = capsys.readouterr().out
        assert (
            "vendor.csv：2 行" in out
            and "只留在所有者的 Mac 上" in out
            and "not on this machine" not in out
        )
        assert withheld.MARK in out
        nb = nbf.v4.new_notebook(
            cells=[nbf.v4.new_code_cell("W.show_file(HERE / 'data/vendor.csv')")]
        )
        nb.cells[0].outputs = [nbf.v4.new_output("stream", name="stdout", text=out)]
        nb.metadata[N.META] = {"source": N.digest(f)}
        nbf.write(nb, f / "eda.ipynb")
        assert N.leaks(f) == []

    def test_a_committed_listed_file_that_is_absent_still_says_it_is_not_here(
        self, tmp_path, monkeypatch, capsys
    ):
        f = self.listed(tmp_path, monkeypatch, local_only=False)
        (f / "data" / "vendor.csv").unlink()
        W.show_file(f / "data" / "vendor.csv")
        assert "not on this machine" in capsys.readouterr().out

    def test_the_card_page_lists_an_absent_local_only_file_without_a_link(self):
        from alpha_research.research_pack.home import page, pipeline

        folder = "knowledge/studies/2026-12-08_eda_idea079_iv_carry"
        paths = [f"{folder}/eda.md", f"{folder}/data/panels.json"]
        items = outputs.listing(folder, paths, {})
        gone = [i for i in items if i.name == "straddles.csv"]
        assert (
            len(gone) == 1
            and gone[0].absent
            and "只留在所有者的 Mac 上" in gone[0].note
            and "183 行" in gone[0].note
        )
        row = pipeline.Row("IDEA-079", "x", "甲", "unvalidated")
        view = SimpleNamespace(outputs={"IDEA-079": [(folder, items)]}, reading=None)
        got = page._outputs_block(row, view, page.Links())
        assert (
            "straddles.csv" in got
            and "/repo/" + folder + "/data/straddles.csv" not in got
        )
        assert "只留在所有者的 Mac 上" in got


class TestOutputsOnTheHome:
    def test_listing_puts_the_plan_the_writeup_and_the_notebook_first(self):
        paths = [
            f"S/{n}"
            for n in (
                "data/a.json",
                "run.py",
                "eda.ipynb",
                "eda.md",
                "eda_plan.md",
                "eda_results.json",
            )
        ]
        items = outputs.listing("S", paths, {"S/eda.md": 12000})
        assert [i.name for i in items][:4] == [
            "eda_plan.md",
            "eda.md",
            "eda_results.json",
            "eda.ipynb",
        ]
        assert (
            items[1].size == 12000
            and outputs.kb(12000) == "12 KB"
            and outputs.kb(7) == "7 B"
        )
        assert dict((i.name, i.note) for i in items)["run.py"].startswith("做出")

    def test_only_study_text_and_tables_open_here(self):
        assert outputs.openable("knowledge/studies/s/eda.md")
        assert outputs.openable("knowledge/studies/s/data/x.csv.gz")
        assert not outputs.openable("data/x.csv") and not outputs.openable(
            "knowledge/studies/s/key.pem"
        )
        assert not outputs.openable("knowledge/studies/s/.env")

    def test_markdown_pictures_and_links_stay_on_the_server(self):
        kind, body = outputs.serve(
            "knowledge/studies/s/eda.md",
            b"# T\n\n![f](fig/a.png) [d](data/x.csv)\n",
            False,
        )
        text = body.decode()
        assert kind.startswith("text/html")
        assert (
            'src="/repo/knowledge/studies/s/fig/a.png"' in text
            and 'href="/repo/knowledge/studies/s/data/x.csv"' in text
        )

    def test_a_table_shows_its_first_200_rows_and_the_whole_file_is_a_download(self):
        data = ("a,b\n" + "\n".join(f"{i},{i * 2}" for i in range(500))).encode()
        kind, body = outputs.serve("knowledge/studies/s/data/x.csv", data, False)
        text = body.decode()
        assert (
            text.count("<tr>") == outputs.ROWS + 1
            and "?raw=1" in text
            and "共 500 行" in text
        )
        assert outputs.serve("knowledge/studies/s/data/x.csv", data, True) == (
            "text/plain; charset=utf-8",
            data,
        )
        gz = gzip.compress(data)
        assert (
            outputs.serve("knowledge/studies/s/data/x.csv.gz", gz, False)[1]
            .decode()
            .count("<tr>")
            == outputs.ROWS + 1
        )

    def test_a_notebook_is_rendered_read_only_and_a_script_is_plain_text(self):
        nb = nbf.writes(
            nbf.v4.new_notebook(cells=[nbf.v4.new_markdown_cell("# hello")])
        ).encode()
        assert b"hello" in outputs.serve("knowledge/studies/s/eda.ipynb", nb, False)[1]
        assert outputs.serve("knowledge/studies/s/run.py", b"print(1)", False) == (
            "text/plain; charset=utf-8",
            b"print(1)",
        )

    def test_the_server_serves_them_from_main_and_refuses_the_rest(self):
        blobs = {
            "sha:knowledge/studies/s/run.py": b"print(1)",
            "sha:docs/secret.md": b"x",
            "sha:knowledge/studies/s/eda.md": b"# T",
        }
        src = SimpleNamespace(
            sha=lambda: "sha",
            read=lambda specs: {s: blobs[s] for s in specs if s in blobs},
        )
        app = server.App.__new__(server.App)
        app.home = SimpleNamespace(src=src)
        assert app._repo("knowledge/studies/s/run.py")[0] == 200
        assert app._repo("knowledge/studies/s/eda.md")[1].startswith("text/html")
        assert app._repo("docs/secret.md")[0] == 404
        assert app._repo("knowledge/studies/../docs/secret.md")[0] == 404
        assert app._repo("knowledge/studies/s/gone.py")[0] == 404


class TestBlock:
    def view(self, reading=None):
        items = outputs.listing(
            "knowledge/studies/s",
            [
                "knowledge/studies/s/eda.md",
                "knowledge/studies/s/eda.ipynb",
                "knowledge/studies/s/run.py",
                "knowledge/studies/s/study.yaml",
            ],
            {"knowledge/studies/s/eda.md": 2000},
        )
        return SimpleNamespace(
            outputs={"IDEA-1": [("knowledge/studies/s", items)]}, reading=reading
        )

    def test_the_card_page_lists_the_files_and_opens_the_notebook_in_jupyterlab(self):
        from alpha_research.research_pack.home import page, pipeline

        row = pipeline.Row("IDEA-1", "x", "甲", "unvalidated")
        got = page._outputs_block(row, self.view(), page.Links())
        assert (
            "数据探索的中间结果" in got
            and "/repo/knowledge/studies/s/eda.md" in got
            and "2 KB" in got
        )
        assert (
            'href="/lab?open=knowledge/studies/s/eda.ipynb" target="_blank"' in got
        )  # one click, logged in (G256)
        assert "study.yaml" not in got  # only files that open here are listed
        assert (
            page._outputs_block(
                pipeline.Row("IDEA-2", "y", "乙", "unvalidated"),
                self.view(),
                page.Links(),
            )
            == ""
        )

    def test_the_owners_own_versions_of_this_cards_files_are_linked_and_a_failed_update_is_red(
        self,
    ):
        from alpha_research.research_pack.home import page, pipeline

        row = pipeline.Row("IDEA-1", "x", "甲", "unvalidated")
        mine = "knowledge/studies/s/eda_我的改动_2026-12-22_103241.ipynb"
        other = "knowledge/studies/other/eda_我的改动_2026-12-22_103241.ipynb"
        st = readclone.Status("updated", [mine, other])
        got = page._outputs_block(row, self.view(st), page.Links())
        assert "没有丢" in got and got.count("2026-12-22_103241.ipynb</a>") == 1
        assert "studies/other" not in got and "#b00020" not in got
        st = readclone.Status("error", detail="fetch: no network")
        got = page._outputs_block(row, self.view(st), page.Links())
        assert "可能不是最新版" in got and "#b00020" in got and "no network" in got


def git(*args, cwd):
    subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
    )


class TestReadingClone:
    def make(self, tmp_path):
        origin = tmp_path / "origin.git"
        work = tmp_path / "work"
        subprocess.run(
            ["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True
        )
        subprocess.run(
            ["git", "clone", "-q", str(origin), str(work)],
            check=True,
            capture_output=True,
        )
        (work / "nb.ipynb").write_text("{}")
        git("add", ".", cwd=work)
        git("commit", "-qm", "one", cwd=work)
        git("push", "-q", "origin", "HEAD:main", cwd=work)
        clone = tmp_path / "read"
        subprocess.run(
            ["git", "clone", "-q", str(origin), str(clone)],
            check=True,
            capture_output=True,
        )
        return work, clone

    def push(self, work, text, name="nb.ipynb"):
        (work / name).parent.mkdir(exist_ok=True)
        (work / name).write_text(text)
        git("add", ".", cwd=work)
        git("commit", "-qam", "next", cwd=work)
        git("push", "-q", "origin", "HEAD:main", cwd=work)

    def notebook(self, source="1 + 1", output="2", **metadata):
        nb = nbf.v4.new_notebook(cells=[nbf.v4.new_code_cell(source, id="a")])
        nb.cells[0].outputs = [nbf.v4.new_output("stream", name="stdout", text=output)]
        nb.metadata.update(metadata)
        return nbf.writes(nb)

    def test_a_clean_clone_follows_main(self, tmp_path):
        work, clone = self.make(tmp_path)
        assert readclone.sync(clone).state == "current"
        self.push(work, '{"a": 1}')
        assert readclone.sync(clone).state == "updated"
        assert (clone / "nb.ipynb").read_text() == '{"a": 1}'

    def test_a_change_main_does_not_touch_stays_and_the_clone_still_follows(
        self, tmp_path
    ):
        work, clone = self.make(tmp_path)
        (clone / "nb.ipynb").write_text("my own edit")
        self.push(work, "new", "other.md")
        st = readclone.sync(clone)
        assert (st.state, st.mine) == ("updated", [])
        assert (clone / "nb.ipynb").read_text() == "my own edit"
        assert (clone / "other.md").read_text() == "new"

    def test_a_file_both_changed_follows_main_and_the_owners_version_is_kept_beside_it(
        self, tmp_path
    ):
        work, clone = self.make(tmp_path)
        name = "研究 一/笔记.ipynb"  # git quotes such a name unless it is asked not to
        self.push(work, self.notebook(), name)
        assert readclone.sync(clone).state == "updated"
        own = self.notebook("1 + 2", "3")
        (clone / name).write_text(own)
        self.push(work, self.notebook("1 + 1", "two"), name)
        st = readclone.sync(clone)
        assert st.state == "updated" and len(st.mine) == 1
        assert st.mine[0].startswith("研究 一/笔记_我的改动_20")
        assert (clone / st.mine[0]).read_text() == own
        assert (clone / name).read_text() == self.notebook("1 + 1", "two")
        assert readclone.sync(clone).mine == st.mine  # still named on the next round

    def test_a_notebook_that_was_only_opened_needs_no_copy(self, tmp_path):
        """JupyterLab writes its own metadata into a notebook it opens: that alone stopped every update (G254)."""
        work, clone = self.make(tmp_path)
        self.push(work, self.notebook())
        readclone.sync(clone)
        (clone / "nb.ipynb").write_text(
            self.notebook(kernelspec={"name": "python3", "display_name": "Python 3"})
        )
        self.push(work, self.notebook("1 + 1", "two"))
        st = readclone.sync(clone)
        assert (st.state, st.mine) == ("updated", [])
        assert (clone / "nb.ipynb").read_text() == self.notebook("1 + 1", "two")

    def test_a_new_file_of_the_owners_with_a_name_main_now_uses_is_kept(self, tmp_path):
        work, clone = self.make(tmp_path)
        (clone / "try.py").write_text("mine")
        self.push(work, "theirs", "try.py")
        st = readclone.sync(clone)
        assert st.state == "updated" and (clone / "try.py").read_text() == "theirs"
        assert (clone / st.mine[0]).read_text() == "mine"

    def test_a_commit_of_the_owners_in_the_clone_is_never_touched(self, tmp_path):
        work, clone = self.make(tmp_path)
        (clone / "nb.ipynb").write_text("committed by hand")
        git("commit", "-qam", "mine", cwd=clone)
        (clone / "nb.ipynb").write_text("and a later edit")
        self.push(work, '{"a": 1}')
        st = readclone.sync(clone)
        assert st.state == "error" and "commits of its own" in st.detail
        assert (clone / "nb.ipynb").read_text() == "and a later edit"

    def test_two_updates_at_once_wait_for_each_other(self, tmp_path):
        from concurrent.futures import ThreadPoolExecutor

        work, clone = self.make(tmp_path)
        (clone / "nb.ipynb").write_text("mine")
        self.push(work, '{"a": 1}')
        with ThreadPoolExecutor(4) as pool:
            got = list(pool.map(readclone.sync, [clone] * 4))
        assert sorted(g.state for g in got) == ["current"] * 3 + ["updated"]
        assert len(readclone.sync(clone).mine) == 1

    def test_no_clone_is_a_state_not_a_crash_and_nothing_else_is_touched(
        self, tmp_path
    ):
        assert readclone.sync(tmp_path / "none").state == "missing"
        assert not (tmp_path / "none").exists()


class TestLabAgent:
    def test_the_plist_is_always_on_and_runs_the_runner(self):
        text = (
            ROOT / "scripts/launchd/com.pa-investment.research-lab.plist.template"
        ).read_text()
        assert (
            "com.pa-investment.research-lab" in text and "run_research_lab.sh" in text
        )
        assert (
            "<key>KeepAlive</key>\n    <true/>" in text
            and "StartCalendarInterval" not in text
        )

    def test_the_runner_serves_the_reading_clone_and_never_the_main_checkout(self):
        run = (ROOT / "scripts/run_research_lab.sh").read_text()
        assert (
            '--ServerApp.root_dir="$READ"' in run
            and "sync-reading" in run
            and "--ServerApp.ip=127.0.0.1" in run
        )
        assert (
            "jupyter_config" not in run.lower() and "JUPYTER_CONFIG_PATH" not in run
        )  # no save hook: nothing writes a report
        setup = (ROOT / "scripts/setup_research_lab.sh").read_text()
        assert (
            "must not be the main checkout" in setup
            and "must not be the jobs checkout" in setup
        )
        for script in ("run_research_lab.sh", "setup_research_lab.sh"):
            assert (
                subprocess.run(
                    ["bash", "-n", str(ROOT / "scripts" / script)]
                ).returncode
                == 0
            )

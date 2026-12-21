"""One report per card (G224, owner decision DX173): the pick, the converter, the check, the browser rebuild."""

from __future__ import annotations

import threading
from datetime import datetime
from pathlib import Path

import pytest

from alpha_research.audit import checks as audit_checks
from alpha_research.research_pack import index
from alpha_research.research_pack.home import browser, mdhtml, page, pipeline, reports
from alpha_research.research_pack.home.gitsrc import SGT

pytestmark = pytest.mark.unit

IDEAS = (
    "### IDEA-001 · alpha-one\n\n`x` · **status: unvalidated**\n\n"
    "### IDEA-002 · alpha-two\n\n`x` · **status: unvalidated**\n"
)


def study(card=None, ideas=(), kind="eda", run=True):
    head = f"id: s\nkind: {kind}\n" + (f"card: {card}\n" if card else "")
    head += "ideas: [" + ", ".join(ideas) + "]\n"
    return head


EDA_MD = "# EDA\n\n## 8. Conclusion\n\nRecommendation: close\nConcluded: 2026-12-10\n"


def repo(extra_paths=(), files=None):
    """A made-up repository: ``(paths, files)``."""
    files = dict(files or {})
    files.setdefault(pipeline.IDEAS, IDEAS)
    paths = sorted({*files, *extra_paths})
    return paths, files


S1 = "knowledge/studies/2026-12-10_eda_one"
S2 = "knowledge/studies/2026-12-12_study_two"


class TestPick:
    def test_the_cards_own_eda_page_is_its_report(self):
        paths, files = repo(
            [f"{S1}/page.html"], {f"{S1}/study.yaml": study("IDEA-001")}
        )
        got = reports.pick("IDEA-001", reports.candidates("IDEA-001", paths, files))
        assert got.page.path == f"{S1}/page.html" and got.page.tier == 0
        assert got.page.day == "2026-12-10" and not got.ambiguous

    def test_a_card_has_no_report_before_it_has_a_page(self):
        paths, files = repo([f"{S1}/eda.md"], {f"{S1}/study.yaml": study("IDEA-001")})
        assert (
            reports.pick("IDEA-001", reports.candidates("IDEA-001", paths, files))
            is None
        )

    def test_its_own_page_beats_a_study_that_only_lists_it(self):
        paths, files = repo(
            [f"{S1}/own.html", f"{S2}/listed.html"],
            {
                f"{S1}/study.yaml": study("IDEA-001"),
                f"{S2}/study.yaml": study(None, ["IDEA-001"], kind="study"),
            },
        )
        got = reports.pick("IDEA-001", reports.candidates("IDEA-001", paths, files))
        assert got.page.path == f"{S1}/own.html"
        # a study that lists it is the report when the card has no page of its own
        paths.remove(f"{S1}/own.html")
        got = reports.pick("IDEA-001", reports.candidates("IDEA-001", paths, files))
        assert got.page.path == f"{S2}/listed.html" and got.page.tier == 1

    def test_a_spec_folder_of_the_card_counts_and_the_newest_own_page_wins(self):
        spec = "alpha_research/research/signals/s1"
        paths, files = repo(
            [f"{S1}/old.html", f"{spec}/report.html"],
            {
                f"{S1}/study.yaml": study("IDEA-001"),
                f"{spec}/signal.yaml": "idea_ids: [IDEA-001]\n",
            },
        )
        moved = {
            spec: "2026-12-15"
        }  # the spec's last commit is newer than the study's day
        got = reports.pick(
            "IDEA-001", reports.candidates("IDEA-001", paths, files, moved=moved)
        )
        assert got.page.path == f"{spec}/report.html"

    def test_a_file_name_that_carries_the_card_id(self):
        paths, files = repo(["knowledge/studies/2026-12-01_misc/IDEA-002 notes.html"])
        got = reports.pick("IDEA-002", reports.candidates("IDEA-002", paths, files))
        assert got.page.tier == 2
        # IDEA-0020 is another card
        assert (
            reports.candidates(
                "IDEA-002",
                *[
                    repo(["knowledge/studies/2026-12-01_misc/IDEA-0020.html"])[i]
                    for i in (0, 1)
                ],
            )
            == []
        )

    def test_a_copy_in_the_owners_folder_only_when_no_committed_page_exists(self):
        paths, files = repo()
        names = ["2026-12-11_报告（IDEA-001）.html", "other.html"]
        got = reports.pick(
            "IDEA-001", reports.candidates("IDEA-001", paths, files, names)
        )
        assert got.page.where == "reports" and got.page.day == "2026-12-11"
        paths, files = repo([f"{S1}/p.html"], {f"{S1}/study.yaml": study("IDEA-001")})
        got = reports.pick(
            "IDEA-001", reports.candidates("IDEA-001", paths, files, names)
        )
        assert got.page.where == "repo"

    @pytest.mark.parametrize(
        "name",
        [
            "template.html",
            "page_template.html",
            "episodes/e1.html",
            "tearsheet_x.html",
            "report_summary.html",
            "skeleton/s.html",
        ],
    )
    def test_templates_episodes_and_tear_sheets_are_not_reports(self, name):
        paths, files = repo([f"{S1}/{name}"], {f"{S1}/study.yaml": study("IDEA-001")})
        assert reports.candidates("IDEA-001", paths, files) == []

    def test_an_index_page_is_the_report_and_its_neighbours_are_details(self):
        paths, files = repo(
            [f"{S1}/report/index.html", f"{S1}/report/exits.html"],
            {f"{S1}/study.yaml": study("IDEA-001")},
        )
        got = reports.pick("IDEA-001", reports.candidates("IDEA-001", paths, files))
        assert got.page.name == "index.html" and not got.ambiguous

    def test_two_pages_in_one_folder_are_a_choice_nobody_made_until_it_is_declared(
        self,
    ):
        paths, files = repo(
            [f"{S1}/a.html", f"{S1}/b.html"], {f"{S1}/study.yaml": study("IDEA-001")}
        )
        pages = reports.candidates("IDEA-001", paths, files)
        assert reports.pick("IDEA-001", pages).ambiguous
        chosen = reports.pick("IDEA-001", pages, f"{S1}/b.html")
        assert chosen.page.name == "b.html" and chosen.declared and not chosen.ambiguous

    def test_a_declared_page_that_is_not_the_cards_is_ignored_and_reported(self):
        paths, files = repo(
            [f"{S1}/a.html"],
            {
                f"{S1}/study.yaml": study("IDEA-001"),
                f"{S1}/eda.md": EDA_MD,
                reports.OVERRIDES: "IDEA-001: knowledge/studies/nowhere/x.html\n",
            },
        )
        bad = reports.problems(files, paths, [], {"IDEA-001", "IDEA-002"})
        assert any("not one of its pages" in b for b in bad)

    def test_both_versions_of_one_page_are_one_report_with_a_switch(self):
        paths, files = repo(
            [f"{S1}/r.zh.html", f"{S1}/r.en.html"],
            {f"{S1}/study.yaml": study("IDEA-001")},
        )
        got = reports.pick("IDEA-001", reports.candidates("IDEA-001", paths, files))
        assert set(got.versions) == {"zh", "en"} and not got.ambiguous
        # a plain page beside a .zh one is the English version
        paths, files = repo(
            [f"{S1}/r.zh.html", f"{S1}/r.html"], {f"{S1}/study.yaml": study("IDEA-001")}
        )
        got = reports.pick("IDEA-001", reports.candidates("IDEA-001", paths, files))
        assert got.versions["en"].name == "r.html"
        # one version alone has no switch
        paths, files = repo(
            [f"{S1}/r.zh.html"], {f"{S1}/study.yaml": study("IDEA-001")}
        )
        assert (
            reports.pick(
                "IDEA-001", reports.candidates("IDEA-001", paths, files)
            ).versions
            == {}
        )


class TestRule:
    def files(self, **extra):
        return {
            f"{S1}/study.yaml": study("IDEA-001"),
            f"{S1}/eda.md": EDA_MD,
            **extra,
        }

    def test_a_concluded_eda_without_a_page_fails_and_with_one_passes(self):
        paths, files = repo(files=self.files())
        zh = {"IDEA-001", "IDEA-002"}
        bad = reports.problems(files, paths, [], zh)
        assert len(bad) == 1 and "IDEA-001" in bad[0] and "no HTML report" in bad[0]
        paths, files = repo([f"{S1}/eda.html"], self.files())
        assert reports.problems(files, paths, [], zh) == []

    def test_a_planned_eda_needs_no_report(self):
        paths, files = repo(files=self.files(**{f"{S1}/eda.md": "# plan only\n"}))
        assert reports.tested_cards(files, paths) == {}

    def test_a_recorded_test_needs_a_report(self):
        spec = "alpha_research/research/signals/s1"
        paths, files = repo(
            [f"{spec}/report.md"], {f"{spec}/signal.yaml": "idea_ids: [IDEA-002]\n"}
        )
        assert "IDEA-002" in reports.tested_cards(files, paths)
        bad = reports.problems(files, paths, [], {"IDEA-001", "IDEA-002"})
        assert len(bad) == 1 and "IDEA-002" in bad[0]

    def test_every_card_needs_a_chinese_line(self):
        paths, files = repo()
        bad = reports.problems(files, paths, [], {"IDEA-001"})
        assert bad == [
            "IDEA-002: no Chinese line in alpha_research/research/cards_zh.yaml"
        ]

    def test_the_audit_names_the_same_problems(self):
        assert audit_checks.check_reports([]).status == audit_checks.PASS
        res = audit_checks.check_reports(["IDEA-001: no HTML report"])
        assert res.status == audit_checks.FAIL and res.check_id == "8"


class TestConverter:
    MD = (
        "# Title\n\nSee [plan](plan.md) and ![fig](figs/a.png).\n\n"
        "A formula $x_i + y_j$ and\n\n$$\nE = mc^2\n$$\n\n"
        "| a | b |\n|--|--|\n| 1.5 | 2 |\n\n## 2. Next step\n\n1. first\n2. second\n"
    )

    def tree(self, tmp_path):
        folder = tmp_path / "knowledge/studies/2026-12-10_eda_one"
        (folder / "figs").mkdir(parents=True)
        (folder / "figs/a.png").write_bytes(b"\x89PNG-bytes")
        (folder / "eda.md").write_text(self.MD)
        return "knowledge/studies/2026-12-10_eda_one/eda.md"

    def test_same_content_figure_embedded_formula_and_anchors_kept(self, tmp_path):
        rel = self.tree(tmp_path)
        page_html, missing = mdhtml.render(self.MD, rel, tmp_path)
        assert missing == [] and mdhtml.lost_words(self.MD, page_html) == {}
        assert "data:image/png;base64," in page_html and "figs/a.png" not in page_html
        assert "\\(x_i + y_j\\)" in page_html and "E = mc^2" in page_html
        assert '<h2 id="2-next-step">' in page_html
        assert "<td>1.5</td>" in page_html
        assert f'content="{mdhtml.digest(self.MD)}"' in page_html
        # a relative link goes to the file on GitHub
        assert (
            "github.com/wangzl-eric/Invest_strategy/blob/main/knowledge/studies/2026-12-10_eda_one/plan.md"
            in page_html
        )

    def test_a_dropped_sentence_is_seen(self):
        page_html, _ = mdhtml.render(
            "# T\n\nThe rate is 4.25 percent.\n", "x/e.md", Path(".")
        )
        assert mdhtml.lost_words(
            "# T\n\nThe rate is 4.25 percent. Another 7 here.\n", page_html
        ) == {"Another": 1, "7": 1, "here": 1}

    def test_a_missing_figure_is_named_not_hidden(self, tmp_path):
        page_html, missing = mdhtml.render("![x](nope.png)\n", "a/e.md", tmp_path)
        assert missing == ["a/nope.png"] and "figure not found" in page_html

    def test_convert_writes_once_refreshes_when_the_markdown_moves_and_spares_other_pages(
        self, tmp_path
    ):
        rel = self.tree(tmp_path)
        assert mdhtml.convert(rel, tmp_path)[0] == "written"
        assert mdhtml.convert(rel, tmp_path)[0] == "fresh"
        (tmp_path / rel).write_text(self.MD + "\nMore.\n")
        assert mdhtml.convert(rel, tmp_path)[0] == "written"
        out = tmp_path / mdhtml.target(rel)
        out.write_text("<html>somebody's own page</html>")
        assert mdhtml.convert(rel, tmp_path)[0] == "kept"
        assert out.read_text() == "<html>somebody's own page</html>"

    def test_same_input_same_page(self, tmp_path):
        rel = self.tree(tmp_path)
        a = mdhtml.render(self.MD, rel, tmp_path)[0]
        assert a == mdhtml.render(self.MD, rel, tmp_path)[0]

    def test_the_tools_that_write_a_report_do_not_write_outside_the_repository(
        self, tmp_path
    ):
        (tmp_path / "eda.md").write_text(self.MD)
        assert mdhtml.refresh(tmp_path / "eda.md") == "outside"
        assert not (tmp_path / "eda.html").exists()

    def test_the_notation_hook_spares_a_faithful_copy_and_nothing_else(self, tmp_path):
        from knowledge.shared import book_chart

        md = tmp_path / "eda.md"
        md.write_text("# T\n\nThe slope $\\beta_i$ is 0.4.\n")
        out = tmp_path / "eda.html"
        out.write_text(mdhtml.render(md.read_text(), "eda.md", tmp_path)[0])
        assert mdhtml.is_copy_of_sibling(out) and book_chart.check([str(out)]) == 0
        md.write_text(
            md.read_text() + "Edited after the page was made.\n"
        )  # a stale copy is not spared
        assert not mdhtml.is_copy_of_sibling(out) and book_chart.check([str(out)]) == 1
        own = (
            tmp_path / "own.html"
        )  # a page nobody converted still needs its notation table
        own.write_text("<html><body>\\(\\beta_i\\)</body></html>")
        assert not mdhtml.is_copy_of_sibling(own) and book_chart.check([str(own)]) == 1

    def test_a_stale_page_is_found_by_the_plan(self, tmp_path):
        import subprocess

        rel = self.tree(tmp_path)
        folder = rel.rsplit("/", 1)[0]
        (tmp_path / folder / "study.yaml").write_text(study("IDEA-001"))
        (tmp_path / "knowledge/reports").mkdir(parents=True)
        (tmp_path / pipeline.IDEAS).write_text(IDEAS)
        (tmp_path / folder / "eda.md").write_text(EDA_MD)
        subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
        paths, files = reports.working_tree(tmp_path)
        assert mdhtml.plan(tmp_path, paths, files) == [
            ("IDEA-001", f"{folder}/eda.md", "missing")
        ]
        mdhtml.convert(f"{folder}/eda.md", tmp_path)
        paths, files = reports.working_tree(tmp_path)
        assert mdhtml.plan(tmp_path, paths, files) == []
        (tmp_path / folder / "eda.md").write_text(EDA_MD + "\nAdded.\n")
        paths, files = reports.working_tree(tmp_path)
        assert mdhtml.plan(tmp_path, paths, files) == [
            ("IDEA-001", f"{folder}/eda.md", "stale")
        ]


class TestPage:
    def row(self):
        return pipeline.Row("IDEA-001", "alpha-one", "甲", "unvalidated")

    def links(self, pk):
        return page.Links("", frozenset(), (), {"IDEA-001": pk} if pk else {})

    def test_the_card_tile_and_the_thread_show_one_report_and_never_markdown(self):
        p = reports.Page(f"{S1}/eda.html", "repo", 0, S1, "2026-12-10")
        links = self.links(reports.Pick(p))
        assert links.report(self.row()).endswith(
            "eda.html"
        ) and "/repo/" in links.report(self.row())
        block = page._report_block(self.row(), links)
        assert "打开这张卡的报告" in block and ".md" not in block and "中文" not in block

    def test_the_switch_shows_only_when_both_versions_exist(self):
        zh = reports.Page(f"{S1}/r.zh.html", "repo", 0, S1, "2026-12-10")
        en = reports.Page(f"{S1}/r.en.html", "repo", 0, S1, "2026-12-10")
        block = page._report_block(
            self.row(), self.links(reports.Pick(zh, {"zh": zh, "en": en}))
        )
        assert "中文" in block and "English" in block and "r.zh.html" in block

    def test_a_card_without_a_page_says_so(self):
        assert "还没有报告" in page._report_block(self.row(), self.links(None))
        assert self.links(None).report(self.row()) == ""

    def test_a_copy_in_the_reports_folder_is_served_from_there(self):
        p = reports.Page("2026-12-11_报告（IDEA-001）.html", "reports", 3, "", "2026-12-11")
        assert (
            self.links(reports.Pick(p))
            .report(self.row())
            .startswith("/reports/2026-12-11_")
        )


class TestBrowserBuild:
    def test_browser_only_writes_no_markdown_index(self, monkeypatch, tmp_path):
        monkeypatch.setattr(index, "collect", lambda: [])
        monkeypatch.setattr(
            index, "write_browser", lambda tests: tmp_path / "index.html"
        )
        monkeypatch.setattr(
            index,
            "write_markdown",
            lambda tests: pytest.fail("a tracked file was written"),
        )
        assert index.build_index(browser=True, markdown=False) == {
            "tests": 0,
            "browser": str(tmp_path / "index.html"),
        }

    def test_the_flag_exists_and_excludes_no_browser(self):
        import subprocess
        import sys

        root = Path(__file__).resolve().parents[2]
        done = subprocess.run(
            [
                sys.executable,
                "-m",
                "alpha_research.research_pack",
                "index",
                "--browser-only",
                "--no-browser",
            ],
            cwd=root,
            env={"PYTHONPATH": str(root), "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
        )
        assert done.returncode == 2 and "exclude each other" in done.stderr

    def make(self, seconds=1.0, fail=False):
        calls = []
        clock = {"now": datetime(2026, 12, 21, 12, 0, tzinfo=SGT)}

        def build():
            calls.append(clock["now"])
            if fail:
                raise RuntimeError("plotly missing")
            return 38

        r = browser.Rebuilder(build, lambda: clock["now"], wait=True)
        return r, calls, clock

    def test_a_quick_build_follows_every_move_of_main(self):
        r, calls, _ = self.make()
        assert r.tick("a") and r.status.tests == 38 and r.status.sha == "a"
        assert not r.tick("a")  # nothing moved
        assert r.tick("b") and len(calls) == 2

    def test_a_slow_build_waits_for_the_night(self):
        r, calls, clock = self.make()
        r.tick("a")
        r.status.seconds = 300  # the last build took five minutes
        assert not r.tick("b")  # the same day
        clock["now"] = datetime(2026, 12, 22, 2, 0, tzinfo=SGT)
        assert not r.tick("b")  # a new day, but before the night hour
        clock["now"] = datetime(2026, 12, 22, 3, 5, tzinfo=SGT)
        assert r.tick("b") and len(calls) == 2

    def test_a_failed_build_is_shown_and_the_old_pages_stand(self):
        r, calls, _ = self.make(fail=True)
        assert r.tick("a")
        assert (
            "RuntimeError: plotly missing" in r.status.problem
            and r.status.built_at is None
        )
        assert not r.tick("a")  # the same commit is not retried every ten minutes

    def test_only_one_build_runs_at_a_time(self):
        gate = threading.Event()
        r = browser.Rebuilder(lambda: gate.wait(2) or 1, wait=False)
        assert r.tick("a") and not r.tick("b")
        gate.set()
        r._thread.join()
        assert r.tick("b")  # the first build is done: the next one may start

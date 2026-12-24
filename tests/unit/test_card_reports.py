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


def named(card="IDEA-001", short="短名", kind="数据探索", day="2026-12-10", lang=""):
    return f"{day}_{card}_{short}_{kind}{'.' + lang if lang else ''}.html"


def found(card, paths, files, names=(), moved=None):
    pages = reports.candidates(card, paths, files, names, moved)
    return reports.card_reports(
        card, pages, reports.declared(files.get(reports.OVERRIDES, "")).get(card)
    )


EXP, BT = reports.EXPLORATION, reports.BACKTEST


class TestPick:
    def test_a_card_shows_one_page_of_each_kind(self):
        a, b = named(), named(kind="回测", short="策略")
        paths, files = repo(
            [f"{S1}/{a}", f"{S1}/{b}"], {f"{S1}/study.yaml": study("IDEA-001")}
        )
        got = found("IDEA-001", paths, files)
        assert got.exploration.page.name == a and got.backtest.page.name == b
        assert got.related == [] and not got.exploration.ambiguous
        assert (
            got.exploration.page.day == "2026-12-10" and got.exploration.page.tier == 0
        )

    def test_a_screen_page_is_the_backtest_and_event_studies_are_related(self):
        a, b = named(kind="筛选"), named(kind="事件研究", short="回撤")
        paths, files = repo(
            [f"{S1}/{a}", f"{S1}/{b}", f"{S1}/flow.html"],
            {f"{S1}/study.yaml": study("IDEA-001")},
        )
        got = found("IDEA-001", paths, files)
        assert got.exploration is None and got.backtest.page.name == a
        assert sorted(p.name for p in got.related) == sorted([b, "flow.html"])

    def test_a_card_has_no_page_before_it_has_an_html_file(self):
        paths, files = repo([f"{S1}/eda.md"], {f"{S1}/study.yaml": study("IDEA-001")})
        assert found("IDEA-001", paths, files) == reports.Reports()

    def test_its_own_page_beats_a_study_that_only_lists_it(self):
        own, listed = named(), named(short="别处", day="2026-12-20")
        paths, files = repo(
            [f"{S1}/{own}", f"{S2}/{listed}"],
            {
                f"{S1}/study.yaml": study("IDEA-001"),
                f"{S2}/study.yaml": study(None, ["IDEA-001"], kind="study"),
            },
        )
        assert found("IDEA-001", paths, files).exploration.page.name == own

    def test_another_cards_page_is_shared_only_when_declared(self):
        theirs = named("IDEA-002")
        f = {f"{S1}/study.yaml": study("IDEA-002", ["IDEA-001"])}
        paths, files = repo([f"{S1}/{theirs}"], f)
        got = found("IDEA-001", paths, files)
        assert got.exploration is None and [p.name for p in got.related] == [theirs]
        f[reports.OVERRIDES] = f"IDEA-001:\n  exploration: {S1}/{theirs}\n"
        paths, files = repo([f"{S1}/{theirs}"], f)
        got = found("IDEA-001", paths, files)
        assert got.exploration.declared and got.exploration.page.card == "IDEA-002"

    def test_a_market_page_without_a_card_number_is_an_exploration_only_when_declared(
        self,
    ):
        """G279: one page about a market serves several cards; the name says the kind, the file says for whom."""
        market = "2026-12-10_美债拿多长_数据探索.html"
        f = {
            f"{S1}/study.yaml": study(None, ["IDEA-001", "IDEA-002"], kind="study"),
            f"{S2}/study.yaml": study("IDEA-001"),
        }
        paths, files = repo([f"{S1}/{market}"], f)
        for card in ("IDEA-001", "IDEA-002"):
            got = found(card, paths, files)
            assert got.exploration is None
            assert [p.name for p in got.related] == [market]
            assert got.related[0].card == ""
        f[reports.OVERRIDES] = "".join(
            f"{c}:\n  exploration: {S1}/{market}\n" for c in ("IDEA-001", "IDEA-002")
        )
        paths, files = repo([f"{S1}/{market}"], f)
        for card in ("IDEA-001", "IDEA-002"):
            got = found(card, paths, files)
            assert got.exploration.page.name == market and got.exploration.declared
            assert not got.exploration.ambiguous and got.related == []
        assert not [p for p in reports.problems(files, paths) if market in p]

    def test_a_market_page_cannot_be_declared_as_the_other_kind(self):
        market = "2026-12-10_美债拿多长_数据探索.html"
        f = {f"{S1}/study.yaml": study(None, ["IDEA-001"], kind="study")}
        f[reports.OVERRIDES] = f"IDEA-001:\n  backtest: {S1}/{market}\n"
        paths, files = repo([f"{S1}/{market}"], f)
        assert [p for p in reports.problems(files, paths) if "IDEA-001" in p]

    def test_two_pages_of_one_kind_are_a_choice_nobody_made_until_it_is_declared(self):
        a, b = named(kind="回测", short="甲"), named(kind="回测", short="乙")
        f = {f"{S1}/study.yaml": study("IDEA-001")}
        paths, files = repo([f"{S1}/{a}", f"{S1}/{b}"], f)
        assert found("IDEA-001", paths, files).backtest.ambiguous
        f[reports.OVERRIDES] = f"IDEA-001:\n  backtest: {S1}/{b}\n"
        paths, files = repo([f"{S1}/{a}", f"{S1}/{b}"], f)
        got = found("IDEA-001", paths, files)
        assert got.backtest.page.name == b and got.backtest.declared
        assert not got.backtest.ambiguous and [p.name for p in got.related] == [a]

    def test_both_languages_of_one_page_are_one_report_with_a_switch(self):
        zh, en = named(lang="zh"), named(lang="en")
        paths, files = repo(
            [f"{S1}/{zh}", f"{S1}/{en}"], {f"{S1}/study.yaml": study("IDEA-001")}
        )
        got = found("IDEA-001", paths, files)
        assert set(got.exploration.versions) == {"zh", "en"}
        assert not got.exploration.ambiguous and got.related == []

    def test_the_credit_folders_have_standard_names_and_no_waiver(self):
        """G245 named the two credit folders' pages; the waiver for unnamed pages is gone."""
        assert not hasattr(reports, "PENDING_NAMES")
        for folder, name in (
            (
                "knowledge/studies/2026-12-21_eda_fallen-angels",
                "2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html",
            ),
            (
                "knowledge/studies/2026-12-21_eda_credit-cycle",
                "2026-12-22_IDEA-111_信用周期定信用仓位_数据探索.html",
            ),
        ):
            assert reports.NAME.match(name)["type"] == "数据探索"
            paths, files = repo(
                [f"{folder}/{name}"], {f"{folder}/study.yaml": study("IDEA-001")}
            )
            assert (
                found("IDEA-001", paths, files).exploration is None
            )  # another card's id in the name
        folder = "knowledge/studies/2026-12-21_eda_credit-cycle"
        paths, files = repo(
            [f"{folder}/credit_cycle.html"], {f"{folder}/study.yaml": study("IDEA-001")}
        )
        assert found("IDEA-001", paths, files).exploration is None
        assert any(
            "credit_cycle.html is not named" in x
            for x in reports.problems(files, paths, [], {"IDEA-001"})
        )

    def test_a_spec_folder_of_the_card_counts(self):
        spec = "alpha_research/research/signals/s1"
        name = named(kind="筛选")
        paths, files = repo(
            [f"{spec}/{name}"], {f"{spec}/signal.yaml": "idea_ids: [IDEA-001]\n"}
        )
        assert found("IDEA-001", paths, files).backtest.page.name == name

    def test_a_file_name_that_carries_the_card_id(self):
        paths, files = repo(["knowledge/studies/2026-12-01_misc/IDEA-002 notes.html"])
        got = found("IDEA-002", paths, files)
        assert got.related[0].tier == 2 and got.exploration is None
        # IDEA-0020 is another card
        paths, files = repo(["knowledge/studies/2026-12-01_misc/IDEA-0020.html"])
        assert reports.candidates("IDEA-002", paths, files) == []

    def test_a_copy_in_the_owners_folder_only_when_no_committed_page_exists(self):
        paths, files = repo()
        names = [named(), "other.html"]
        got = found("IDEA-001", paths, files, names)
        assert got.exploration.page.where == "reports"
        paths, files = repo(
            [f"{S1}/{named()}"], {f"{S1}/study.yaml": study("IDEA-001")}
        )
        assert found("IDEA-001", paths, files, names).exploration.page.where == "repo"
        # the copy is the committed page again: not listed beside it
        other = named(short="另一个名字")
        assert found("IDEA-001", paths, files, [other]).related == []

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


class TestRule:
    ZH = {"IDEA-001", "IDEA-002"}

    def files(self, **extra):
        return {
            f"{S1}/study.yaml": study("IDEA-001"),
            f"{S1}/eda.md": EDA_MD,
            **extra,
        }

    def test_a_concluded_eda_needs_an_exploration_page(self):
        paths, files = repo(files=self.files())
        bad = reports.problems(files, paths, [], self.ZH)
        assert len(bad) == 1 and "IDEA-001" in bad[0] and "数据探索" in bad[0]
        paths, files = repo([f"{S1}/{named(kind='回测')}"], self.files())
        assert len(reports.problems(files, paths, [], self.ZH)) == 1
        paths, files = repo([f"{S1}/{named()}"], self.files())
        assert reports.problems(files, paths, [], self.ZH) == []

    def test_a_planned_eda_needs_no_report(self):
        paths, files = repo(files=self.files(**{f"{S1}/eda.md": "# plan only\n"}))
        assert reports.required(files, paths) == {}

    def test_a_recorded_test_needs_a_backtest_page(self):
        spec = "alpha_research/research/signals/s1"
        f = {f"{spec}/signal.yaml": "idea_ids: [IDEA-002]\n"}
        paths, files = repo([f"{spec}/report.md"], f)
        assert BT in reports.required(files, paths)["IDEA-002"]
        bad = reports.problems(files, paths, [], self.ZH)
        assert len(bad) == 1 and "回测 / 筛选" in bad[0]
        paths, files = repo(
            [f"{spec}/report.md", f"{spec}/{named('IDEA-002', kind='筛选')}"], f
        )
        assert reports.problems(files, paths, [], self.ZH) == []

    def test_a_page_in_the_cards_own_folder_has_a_standard_name(self):
        paths, files = repo([f"{S1}/{named()}", f"{S1}/notes.html"], self.files())
        bad = reports.problems(files, paths, [], self.ZH)
        assert len(bad) == 1 and "notes.html" in bad[0] and "类型" in bad[0]

    def test_two_pages_of_one_kind_and_a_wrong_choice_fail(self):
        a, b = named(short="甲"), named(short="乙")
        paths, files = repo([f"{S1}/{a}", f"{S1}/{b}"], self.files())
        bad = reports.problems(files, paths, [], self.ZH)
        assert len(bad) == 1 and "two exploration pages" in bad[0]
        choice = {
            reports.OVERRIDES: "IDEA-001:\n  exploration: knowledge/studies/nowhere/x.html\n"
        }
        paths, files = repo([f"{S1}/{a}"], self.files(**choice))
        bad = reports.problems(files, paths, [], self.ZH)
        assert any("not one of its" in x for x in bad)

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
        out = tmp_path / mdhtml.target(rel, tmp_path)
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

    def test_a_cards_page_gets_a_standard_name_and_is_found_again(self, tmp_path):
        rel = self.tree(tmp_path)
        folder = rel.rsplit("/", 1)[0]
        (tmp_path / folder / "study.yaml").write_text(study("IDEA-001"))
        zh = tmp_path / "alpha_research/research/cards_zh.yaml"
        zh.parent.mkdir(parents=True)
        zh.write_text("IDEA-001:\n  zh: '股债相关性的正负号，既是头寸'\n")
        name = f"{folder}/2026-12-10_IDEA-001_股债相关性的正负号_数据探索.html"
        assert mdhtml.target(rel, tmp_path) == name
        assert mdhtml.convert(rel, tmp_path)[0] == "written"
        out = tmp_path / name
        assert mdhtml.source_of(out.read_text()) == "eda.md"
        assert mdhtml.is_copy_of_sibling(out)
        assert mdhtml.convert(rel, tmp_path)[0] == "fresh"
        renamed = out.with_name("2026-12-10_IDEA-001_另一个名字_数据探索.html")
        out.rename(renamed)  # a page renamed by hand is still the page of this Markdown
        assert mdhtml.target(rel, tmp_path) == renamed.relative_to(tmp_path).as_posix()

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


class TestRenamedPages:
    def test_an_old_page_that_was_only_renamed_is_not_checked_until_it_changes(
        self, tmp_path
    ):
        import hashlib

        from knowledge.shared import book_chart

        page_file = tmp_path / "old.html"
        page_file.write_text("<html>old page</html>")
        table = tmp_path / "alpha_research/research/report_names.yaml"
        table.parent.mkdir(parents=True)
        digest = hashlib.sha256(page_file.read_bytes()).hexdigest()
        table.write_text(f"unchanged:\n  old.html: {digest}\n")
        assert book_chart.renamed_unchanged(page_file, tmp_path)
        page_file.write_text("<html>rebuilt</html>")
        assert not book_chart.renamed_unchanged(page_file, tmp_path)

    def test_the_map_of_the_repository_holds(self):
        root = Path(__file__).resolve().parents[2]
        text = (root / reports.RENAMES).read_text(encoding="utf-8")
        moved = reports.renames(text)
        assert len(moved) >= 65
        for old, new in moved.items():
            assert not (root / old).exists() and (root / new).is_file(), (old, new)
            assert reports.NAME.match(Path(new).name), new
            assert old.rsplit("/", 1)[0] == new.rsplit("/", 1)[0], (old, new)


class TestConclusion:
    """G272 step 3: a door quotes the page's own short answer, word for word, or nothing."""

    BOX = "<div class='box'><h2>主管的读法</h2><p><b>一句话：</b>关闭。这条<em>规则</em>不管用，也不值得再试。</p></div>"

    def said(self, markup):
        got = reports.conclusion(markup)
        assert not got or any(
            got in line for line in reports.lines_of(markup)
        )  # word for word
        return got

    def test_the_leads_box_comes_before_a_paragraph_that_says_the_conclusion(self):
        page_ = "<p>结论：另一句话，写得早一些。</p>" + self.BOX
        assert self.said(page_) == "关闭。这条规则不管用，也不值得再试。"

    def test_without_a_box_the_first_paragraph_that_opens_with_the_word_speaks(self):
        page_ = (
            "<table><tr><td>结论夏普</td><td>0.3</td></tr></table><p>结论：付钱的人确实在。第二句。</p>"
        )
        assert (
            self.said(page_) == "付钱的人确实在。第二句。"
        )  # a first sentence of a word or two takes the next
        assert self.said("<p>结论：付钱的人确实在，生产商几乎总是在卖期货。第二句。</p>") == "付钱的人确实在，生产商几乎总是在卖期货。"

    def test_a_conclusion_paragraph_gives_the_sentence_with_the_result(self):
        page_ = "<p>结论：旧底仓按风险均分着拿。正式评审从头算了一遍。结果没过，10 道门槛里有 3 道没达到。后面还有。</p>"
        assert self.said(page_) == "结果没过，10 道门槛里有 3 道没达到。"

    def test_scripts_and_a_word_in_the_middle_of_a_line_are_not_the_answer(self):
        page_ = (
            '<script>var a = "<p>一句话：脚本里的话。</p>";</script><p>这里的结论：不在段首。</p><p>结论：</p>'
        )
        assert self.said(page_) == ""

    def test_a_door_shows_the_sentence_escaped_and_nothing_without_a_reader(self):
        got = reports.Reports(
            reports.Pick(reports.Page(f"{S1}/{named()}", "repo", 0, S1, "2026-12-10"))
        )
        row = pipeline.Row("IDEA-001", "alpha-one", "甲", "unvalidated")
        links = page.Links(
            "", frozenset(), (), {"IDEA-001": got}, reader=lambda p: "a < b，所以没过。"
        )
        doors = page._doors(row, links)
        assert (
            'class="door"><svg' in doors
            and '<p class="dsaid">a &lt; b，所以没过。</p>' in doors
        )
        assert "dsaid" not in page._doors(row, page.Links(picks={"IDEA-001": got}))


class TestPage:
    def row(self, **kw):
        return pipeline.Row("IDEA-001", "alpha-one", "甲", "unvalidated", **kw)

    def links(self, got):
        return page.Links("", frozenset(), (), {"IDEA-001": got} if got else {})

    def one(self, kind="数据探索", lang=""):
        return reports.Page(
            f"{S1}/{named(kind=kind, lang=lang)}", "repo", 0, S1, "2026-12-10"
        )

    def test_the_two_entries_have_their_own_names_and_never_markdown(self):
        got = reports.Reports(reports.Pick(self.one()), reports.Pick(self.one("回测")))
        links = self.links(got)
        assert "/repo/" in links.report(self.row(), BT)
        block = page._doors(self.row(), links)
        assert ">探索分析报告</a>" in block and ">回测报告</a>" in block
        assert "打开这张卡的报告" not in block and ".md" not in block and "中文" not in block
        tile = page._tile_reports(self.row(), links)
        assert ">探索分析报告</a>" in tile and ">回测报告</a>" in tile

    def test_a_card_stopped_at_exploration_says_so_with_its_verdict(self):
        links = self.links(reports.Reports(reports.Pick(self.one())))
        row = self.row(bucket="done", verdict="关闭：没有边际")
        block = page._doors(row, links)
        # a card that has ended will not get a test, so it is not told 还没 (G292)
        assert "想法阶段就关闭了，没做检验" in block and "还没做过正式检验" not in block
        assert "回测报告" not in page._tile_reports(row, links)
        assert "还没做过正式检验" in page._doors(self.row(bucket="active"), links)

    def test_a_tested_card_without_exploration_says_so(self):
        links = self.links(reports.Reports(None, reports.Pick(self.one("筛选"))))
        row = self.row(trials=[pipeline.Trial("s", "FAIL", "2026-12-01", 1)])
        assert "没有单独的探索分析" in page._doors(row, links)

    def test_the_switch_shows_only_when_both_languages_exist(self):
        zh, en = self.one(lang="zh"), self.one(lang="en")
        got = reports.Reports(reports.Pick(zh, {"zh": zh, "en": en}))
        block = page._doors(self.row(), self.links(got))
        assert "中文" in block and "English" in block

    def test_related_pages_are_listed_by_name(self):
        got = reports.Reports(related=[self.one("事件研究")])
        assert "短名 · 事件研究" in page._report_block(self.row(), self.links(got))

    def test_a_card_without_a_page_says_so_and_its_tile_stays_clean(self):
        links = self.links(None)
        block = page._doors(self.row(), links)
        assert block.count("rh-none") + block.count('"door none"') == 2
        assert "还没有探索分析" in block and "还没做过正式检验" in block
        assert page._report_block(self.row(), links) == ""  # nothing else to list
        assert (
            links.report(self.row(), EXP) == ""
            and page._tile_reports(self.row(), links) == ""
        )

    def test_a_copy_in_the_reports_folder_is_served_from_there(self):
        p = reports.Page(named(), "reports", 3, "", "2026-12-11")
        links = self.links(reports.Reports(reports.Pick(p)))
        assert links.report(self.row(), EXP).startswith("/reports/2026-12-10_")


class TestReviews:
    def test_a_study_that_reviews_a_card_counts_as_listing_it(self):
        files = {f"{S2}/study.yaml": study(kind="study") + "reviews: [IDEA-001]\n"}
        _, _, listed = reports.own_folders("IDEA-001", files)
        assert listed == [S2]
        assert reports.own_folders("IDEA-002", files)[2] == []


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


class TestPageKeptOnTheMac:
    """A page with exchange numbers stays in the owner's reports folder; a card may still choose it (G244)."""

    KEPT = named(short="本机页", day="2026-12-22")
    ZH = {"IDEA-001", "IDEA-002"}

    def files(self, vouched=True):
        files = {
            f"{S1}/study.yaml": study("IDEA-001"),
            f"{S1}/eda.md": EDA_MD,
            f"{S2}/study.yaml": study(None, ["IDEA-001"], kind="study"),
            reports.OVERRIDES: f"IDEA-001:\n  exploration: {self.KEPT}\n",
        }
        if vouched:
            files[f"{S2}/findings.yaml"] = f"card: IDEA-001\npage: {self.KEPT}\n"
        return files

    def test_a_study_of_the_card_that_names_the_file_makes_the_choice_good(self):
        paths, files = repo([f"{S1}/{named()}"], self.files())
        assert reports.problems(files, paths, [], self.ZH) == []
        # it is also the card's exploration page when no page is committed
        paths, files = repo(files=self.files())
        assert reports.problems(files, paths, [], self.ZH) == []

    def test_a_name_that_no_study_of_the_card_has_stays_an_error(self):
        paths, files = repo([f"{S1}/{named()}"], self.files(vouched=False))
        bad = reports.problems(files, paths, [], self.ZH)
        assert len(bad) == 1 and self.KEPT in bad[0]

    def test_it_is_not_a_backtest_page_because_a_line_says_so(self):
        files = self.files()
        files[reports.OVERRIDES] = f"IDEA-001:\n  backtest: {self.KEPT}\n"
        paths, files = repo([f"{S1}/{named()}"], files)
        assert any(
            self.KEPT in line for line in reports.problems(files, paths, [], self.ZH)
        )

    def test_the_card_opens_it_and_lists_the_committed_page_as_related(self):
        committed = f"{S1}/{named()}"
        paths, files = repo([committed], self.files())
        got = found("IDEA-001", paths, files, [self.KEPT])
        assert got.exploration.page.path == self.KEPT and got.exploration.declared
        assert got.exploration.page.where == "reports"
        assert [p.path for p in got.related] == [committed]

    def test_without_the_file_the_card_shows_the_committed_page(self):
        committed = f"{S1}/{named()}"
        paths, files = repo([committed], self.files())
        got = found("IDEA-001", paths, files, [])
        assert got.exploration.page.path == committed
        assert not got.exploration.declared

    def test_the_link_says_the_page_is_only_on_this_computer(self):
        paths, files = repo([f"{S1}/{named()}"], self.files())
        row = pipeline.Row("IDEA-001", "alpha-one", "甲", "unvalidated")
        for names, kept in (([self.KEPT], True), ([], False)):
            links = page.Links(picks=reports.picks(paths, files, [row.id], names))
            tile = page._tile_reports(row, links)
            block = page._doors(row, links) + page._report_block(row, links)
            assert (page.KEPT_HERE in tile) is kept
            assert (page.KEPT_HERE in block) is kept


POOL = "alpha_research/research/pool/book_v1"
RUN = f"{POOL}/runs/aa11"
SCREEN = "alpha_research/research/signals/s1"


class TestOneRunForCoverAndButton:
    """G287: IDEA-037's cover drew its formal review, its button opened a screen that had failed."""

    REVIEWED = f"{RUN}/{named(short='正式评审', kind='回测', day='2026-11-04')}"
    FAILED = f"{SCREEN}/{named(kind='筛选', day='2026-11-07')}"

    def tree(self, *pages, **files):
        f = {
            f"{POOL}/manifest.yaml": "strategy_id: book_v1\nidea_ids: [IDEA-001]\n",
            f"{RUN}/manifest_snapshot.yaml": "strategy_id: book_v1\nidea_ids: [IDEA-001]\n",
            f"{SCREEN}/signal.yaml": "signal_id: s1\nidea_ids: [IDEA-001]\n",
            reports.MODELS: "- {id: M-901, name: 'M-901 a book', run: aa11}\n",
            **files,
        }
        return repo([f"{RUN}/report.md", f"{SCREEN}/report.md", *pages], f)

    def test_the_page_of_a_review_comes_first_and_the_screen_stays_related(self):
        paths, files = self.tree(self.REVIEWED, self.FAILED)
        got = found("IDEA-001", paths, files)
        assert got.backtest.page.path == self.REVIEWED and not got.backtest.ambiguous
        assert [p.path for p in got.related] == [self.FAILED]
        assert reports.run_of(got.backtest.page) == "aa11"
        assert reports.run_of(got.related[0]) == "s1"

    def test_the_button_follows_the_cover_and_hides_nothing(self):
        paths, files = self.tree(self.REVIEWED, self.FAILED)
        got = reports.follow(found("IDEA-001", paths, files), "s1@abc")
        assert got.backtest.page.path == self.FAILED
        assert [p.path for p in got.related] == [self.REVIEWED]
        assert reports.follow(got, "") is got
        assert (
            reports.follow(got, "late:G1") is got
        )  # that run has no page: nothing moves

    def test_a_declared_page_of_a_study_stays(self):
        page_ = reports.Page(f"{S1}/{named(kind='回测')}", "repo", 0, S1, "2026-12-10")
        other = reports.Page(self.FAILED, "repo", 0, SCREEN, "2026-11-07")
        got = reports.Reports(None, reports.Pick(page_, declared=True), [other])
        assert reports.follow(got, "s1@abc") is got

    def test_a_cover_and_a_button_of_two_runs_is_a_problem_in_one_sentence(self):
        paths, files = self.tree(self.FAILED)  # the review has no page yet
        picked = {"IDEA-001": found("IDEA-001", paths, files)}
        bad = reports.mismatched(picked, {"IDEA-001": "aa11"}, paths)
        assert len(bad) == 1 and bad[0].startswith("IDEA-001: the cover draws run aa11")
        assert self.FAILED in bad[0] and f"{RUN}/report.md" in bad[0]
        assert reports.mismatched(picked, {"IDEA-001": "s1@abc"}, paths) == []
        # recorded on another branch: this tree cannot have its page
        assert reports.mismatched(picked, {"IDEA-001": "zz99"}, paths) == []
        paths, files = self.tree(self.REVIEWED, self.FAILED)
        picked = {"IDEA-001": found("IDEA-001", paths, files)}
        assert reports.mismatched(picked, {"IDEA-001": "aa11"}, paths) == []

    def test_a_declared_page_of_another_run_is_named_not_passed_over(self):
        """The button follows the cover; a line of card_reports.yaml that says otherwise is dead and must go."""
        paths, files = self.tree(self.REVIEWED, self.FAILED)
        got = found("IDEA-001", paths, files)
        review, failed = got.backtest.page, got.related[0]
        picked = {
            "IDEA-001": reports.Reports(
                None, reports.Pick(failed, declared=True), [review]
            )
        }
        bad = reports.mismatched(picked, {"IDEA-001": "aa11"}, paths)
        assert len(bad) == 1 and reports.OVERRIDES in bad[0] and self.FAILED in bad[0]
        assert reports.mismatched(picked, {"IDEA-001": "s1@abc"}, paths) == []

    def test_a_registered_review_without_its_page_is_a_problem(self):
        paths, files = self.tree(self.FAILED)
        zh = {"IDEA-001", "IDEA-002"}
        bad = [p for p in reports.problems(files, paths, [], zh) if RUN in p]
        assert len(bad) == 1 and "without its page" in bad[0]
        paths, files = self.tree(self.REVIEWED, self.FAILED)
        assert not [p for p in reports.problems(files, paths, [], zh) if RUN in p]

    def test_the_command_skips_it_without_a_ledger_and_names_it_with_one(
        self, tmp_path, monkeypatch, capsys
    ):
        from alpha_research.research_pack.home import cli, records

        paths, files = self.tree(self.FAILED)
        monkeypatch.setattr("core.paths.shared_path", lambda *x: tmp_path.joinpath(*x))
        assert cli._cover_problems(paths, files) == []
        assert "not compared" in capsys.readouterr().out
        (tmp_path / "ibkr_analytics.db").write_bytes(b"no database")
        assert cli._cover_problems(paths, files) == []
        assert "not compared" in capsys.readouterr().out
        monkeypatch.setattr(records, "read", lambda db: ([], []))
        monkeypatch.setattr(records, "runs", lambda db: [])
        assert cli._cover_problems(paths, files) == []
        assert "the ledger names no run" in capsys.readouterr().out
        assert cli._reason_problems(tmp_path, files) == []
        assert "the ledger is empty" in capsys.readouterr().out
        at = datetime(2026, 11, 4, tzinfo=SGT)
        run = {"run": "aa11", "ideas": ["IDEA-001"], "verdict": "FORCED", "id": 1}
        run |= {"table": "experiment_ledger", "at": at}
        monkeypatch.setattr(records, "runs", lambda db: [run])
        bad = cli._cover_problems(paths, files)
        assert len(bad) == 1 and "the cover draws run aa11" in bad[0]

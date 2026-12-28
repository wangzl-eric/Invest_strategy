"""The Chinese front of the pages made from English Markdown (G284): the words of a gate, the exchange-data rule, the
page with its folded original, the marked section in a page of somebody's own, and the checks."""

from __future__ import annotations

import json
import re
import struct
from pathlib import Path

import pytest

from alpha_research.research_pack.home import (
    curves,
    mdhtml,
    outputs,
    reports,
    review_data,
    zh_front,
)

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
RESEARCH = ROOT / "alpha_research/research"
REPORTS = sorted(
    p
    for kind in ("signals", "conditions")
    for p in RESEARCH.glob(f"{kind}/*/report.md")
)
STUDY = "knowledge/studies/2026-12-10_eda_one"


def front(report: Path) -> zh_front.Front:
    got = zh_front.screen_front(report.read_text(encoding="utf-8"), report.parent, ROOT)
    assert got is not None, report
    return got


def report_of(folder: str) -> Path:
    return next(p for p in REPORTS if p.parent.name == folder)


class TestScreens:
    def test_every_word_of_every_saved_report_is_in_the_dictionary(self):
        assert len(REPORTS) >= 23
        unknown = {p.parent.name: front(p).unknown for p in REPORTS if front(p).unknown}
        assert unknown == {}

    def test_the_conclusion_is_the_recorded_one_in_the_owners_words(self):
        for p in REPORTS:
            text = front(p).text
            said = re.search(r"^结论：(检验达标|检验不达标)。", text, re.M)
            assert said, p
            assert (said[1] == "检验达标") == zh_front.passed(p.read_text(encoding="utf-8"))
            # 通过 is kept for what can go into the pool, and no page is a slogan or a ticket number
            assert "通过" not in text and "——" not in text and "G2" not in text, p

    def test_a_switch_spec_counts_its_own_version_without_the_switch(self):
        """Screen rule set 4 (G300): the ungated version joins the usual three, and the page says so."""
        old = "| equal_weight, inverse_vol, momentum_12_1 |"
        report = report_of("momentum_after_gain_xs_idea070").read_text(encoding="utf-8")
        assert report.count(old) == 1
        three, _ = zh_front.gates(report)
        four, unknown = zh_front.gates(report.replace(old, old[:-2] + ", ungated |"))
        assert unknown == []
        assert "三种" in str(three) and "四种" not in str(three)
        assert "四种" in str(four) and "三种" not in str(four)
        assert "不加开关的同一个做法" in str(four)

    def test_a_spec_on_exchange_data_is_found_from_its_inputs(self):
        closed = {
            p.parent.name for p in REPORTS if zh_front.reads_exchange_data(p.parent)
        }
        assert {"commodity_carry_xs_idea053", "policy_path_zq_idea050"} <= closed
        assert not {"tsmom_12_1_track_a", "auction_cycle_ts_idea074_rs3"} & closed

    def test_a_front_on_exchange_data_holds_no_measured_number_and_no_picture(self):
        closed = [p for p in REPORTS if zh_front.reads_exchange_data(p.parent)]
        assert closed
        for p in closed:
            got = front(p)
            assert got.words_only and "![" not in got.text, p
            assert zh_front._measured(got.text) == [], p
            assert "只写文字" in got.text

    def test_a_spec_that_uses_a_closed_signal_or_has_no_file_is_closed(self, tmp_path):
        sig = tmp_path / "signals/a"
        cond = tmp_path / "conditions/b"
        sig.mkdir(parents=True)
        cond.mkdir(parents=True)
        assert zh_front.reads_exchange_data(sig)  # nothing known about it
        (sig / "signal.yaml").write_text(
            "signal_fn: mod:f\ninputs: [{kind: something_new}]\n"
        )
        (cond / "condition.yaml").write_text(
            "conditioner: {fn: g, signals: [{signal: 'mod:f'}]}\n"
        )
        assert zh_front.reads_exchange_data(sig)
        assert zh_front.reads_exchange_data(cond)

    def test_a_front_has_no_number_its_report_does_not_have(self):
        for p in REPORTS:
            got = front(p)
            if not got.words_only:
                sources = [p.read_text(encoding="utf-8")]
                if (
                    p.parent.name in zh_front.GAIN_FROM
                ):  # told from the test's results.md
                    sources.append(p.with_name("results.md").read_text("utf-8"))
                lost = zh_front.number_problems(got.text, sources)
                # the rule line says how often the book trades (from the spec), not a result
                assert lost == [], (p.parent.name, lost)

    def test_a_half_life_that_is_not_defined_is_said_in_chinese(self):
        """ "not defined (IC not positive)": it never guessed right, so nothing could fade before the next trade."""
        seen = 0
        for p in REPORTS:
            text = front(p).text
            assert "not 个交易日" not in text, p
            if "not defined (IC not positive)" in p.read_text(encoding="utf-8"):
                seen += 1
                assert "一开始就没有猜对的本事" in text and "下次调仓就不灵了" not in text, p
        assert seen >= 7
        # a measured half-life that is too short keeps its own words
        assert "信号还没等到下次调仓就不灵了" in front(report_of("oil_shock_idea054")).text

    def test_a_dated_correction_of_the_books_stands_in_the_front(self):
        fixed = [
            p
            for p in REPORTS
            if zh_front._CORRECTION.search(p.read_text(encoding="utf-8"))
        ]
        assert len(fixed) >= 6
        for p in fixed:
            for day in zh_front._CORRECTION.findall(p.read_text(encoding="utf-8")):
                assert f"{day} 补充：" in front(p).text, p
        text = front(report_of("rebalance_flow_6040_idea006")).text
        assert "| 对照：等权拿着，但只在每月最后五个交易日 | 2.24% | 4.31% | 0.52 |" in text
        assert "| 对照：等权一直拿着 | 7.14% | 9.54% | 0.75 |" in text
        assert "equal_weight 是等权拿着，但只在每月最后五个交易日" in text
        unknown = []
        zh_front._notes("Correction, 2026-12-30: x\n", "a_spec", unknown, True)
        assert unknown == ["correction 2026-12-30"]

    def test_a_t_that_fails_once_every_try_is_counted_is_not_called_more_than_luck(
        self,
    ):
        for p in REPORTS:
            text = front(p).text
            if "分不清是真有用还是碰巧" in text:
                assert "不太像碰运气" not in text, p
        text = front(report_of("reserve_drain_idea016")).text
        assert "都算上以后，碰巧做到这么好的机会是 17.3%" in text

    def test_a_small_negative_t_is_not_called_a_reversed_direction(self):
        # the owner read "the direction is reversed" as an error in the sums (2026-12-27)
        for t in (-0.04, -1.6, -1.64):
            assert zh_front._luck(t) == "这个数是负的，但跟碰运气分不开，不能说方向反了"
        assert "跟碰运气分不开" not in zh_front._luck(-3.13)
        for p in REPORTS:
            assert "方向是反的" not in front(p).text, p

    def test_a_book_booked_again_stands_in_the_table_with_its_new_numbers(self):
        text = front(report_of("credit_equity_wedge_idea017")).text
        assert "| 只买分数最高的 1 只（12 月 27 日改正） | 4.44% | 8.92% | 0.50 |" in text
        assert "（12 月 27 日改正） | 0.58% | 5.60% | 0.10 |" in text
        assert "| 3.47% |" not in text
        assert "top_1 是只买分数最高的 1 只（旧账，记错了" in text
        # IDEA-051: both books again, with the days the dollar index was really published
        text = front(report_of("dollar_trend_idea051")).text
        assert "（12 月 27 日改正） | 2.80% | 15.84% | 0.18 |" in text
        assert "（12 月 27 日改正） | 3.71% | 9.38% | 0.40 |" in text
        assert "| 4.23% |" not in text and "| 4.51% |" not in text
        assert not zh_front._rebooked(
            report_of("bab_equity_xs_idea008").read_text(encoding="utf-8")
        )

    def test_a_control_behind_the_same_gate_is_called_that(self):
        text = front(report_of("momentum_after_gain_xs_idea070")).text
        assert "| 对照：等权拿着，也跟着同一个开关停 | 2.24% |" in text
        assert "equal_weight 是等权一直拿着" not in text
        # what the fund list earns without any gate stands under the table, as in the report
        assert "从不停，夏普是 0.46（数字来自回测页），比只买 25 只的 0.23 高" in text
        # this chart was drawn at one risk before the as-run chart was kept beside it
        assert "每条线都调到一年 10% 的波动" in text

    def test_the_replay_chart_is_read_as_what_it_shows(self):
        # a screen: two books, both share by share; a condition: both ways to count
        gone = front(report_of("momentum_after_gain_xs_idea070")).text
        assert "（top_25）的夏普从 0.228 变成 0.039。少了一半以上" in gone
        # the reason is the one the card's backtest page found, not a guess
        assert "开关关掉以后，前面的算法还留着约四分之一的仓位" in gone
        kept = front(report_of("duration_carry_ts_idea049")).text
        assert "（long_flat）的夏普从 0.365 变成 0.358。几乎没变" in kept
        assert "应该几乎重合" not in gone + kept
        assert "应该几乎重合" in front(report_of("cond_vix_term_gate_equity_rp")).text

    def test_a_negative_share_of_the_index_is_a_short_sale(self):
        text = front(report_of("auction_cycle_ts_idea074_rs3")).text
        assert "| 对照：卖空 0.06 份标普，拿 1.06 份现金 | -0.57 |" in text
        assert "-0.06 份" not in text

    def test_the_book_of_a_signal_is_called_what_it_does(self):
        # each fund judged by itself has no high and low scores to choose between, a ranking has
        alone = front(report_of("auction_cycle_ts_idea074_rs3")).text
        ranked = front(report_of("bab_equity_xs_idea008")).text
        assert "| 按信号买卖：看涨就买，看跌就卖空 | 0.98% |" in alone
        assert "买高分" not in alone
        assert "| 按信号买高分、卖空低分 |" in ranked

    def test_a_label_nobody_translated_is_named(self):
        p = report_of("tsmom_12_1_track_a")
        text = p.read_text(encoding="utf-8")
        got = zh_front.screen_front(
            text.replace(
                "![cumulative](",
                "![strange_figure](report_assets/strange_figure.png)\n\n![cumulative](",
            ),
            p.parent,
            ROOT,
        )
        assert "figure strange_figure" in got.unknown

    def test_a_file_that_is_no_recorded_screen_has_no_front(self, tmp_path):
        assert (
            zh_front.screen_front("# Some other report\n\nText.\n", tmp_path, ROOT)
            is None
        )


class TestSavedPages:
    def test_every_screening_page_opens_with_its_front_and_keeps_every_word(self):
        pages = [
            p
            for k in ("signals", "conditions")
            for p in RESEARCH.glob(f"{k}/*/*_筛选.html")
        ]
        assert len(pages) >= 23
        for page in pages:
            text = page.read_text(encoding="utf-8")
            md = page.with_name("report.md").read_text(encoding="utf-8")
            assert 'lang="zh-CN"' in text[:300], page
            title = re.search(r"<title>(.*?)</title>", text)[1]
            assert re.search(r"[\u4e00-\u9fff]", title), page
            assert text.index("结论：") < text.index('<details class="original"'), page
            assert mdhtml.lost_words(md, text) == {}, page


class TestPage:
    MD = (
        "# An English title\n\nThe rate is 4.25 percent.\n\n"
        + "Some more words of plain English here. " * 12
        + "\n\n![curve](figs/a.png)\n\n![other](figs/b.png)\n\n"
        "| check | link | reads |\n|---|---|---|\n| `x` | t < 1, after the |r| control | holds |\n"
    )
    ZH = "<!-- of: {} -->\n# 中文标题\n\n结论：没有用。\n\n利率是 4.25%。\n\n![线](figs/a.png)\n\n怎么看：往上是涨。\n"

    def tree(self, tmp_path):
        folder = tmp_path / STUDY
        (folder / "figs").mkdir(parents=True)
        for name in "ab":
            (folder / f"figs/{name}.png").write_bytes(b"\x89PNG-" + name.encode())
        (folder / "eda.md").write_text(self.MD)
        (folder / "eda_zh.md").write_text(self.ZH.format(mdhtml.digest(self.MD)[:12]))
        return folder

    def test_front_first_then_the_folded_original_and_a_figure_only_once(
        self, tmp_path
    ):
        folder = self.tree(tmp_path)
        assert mdhtml.convert(f"{STUDY}/eda.md", tmp_path) == ("written", [])
        page = (folder / "eda.html").read_text()
        assert "<title>中文标题</title>" in page and 'lang="zh-CN"' in page[:300]
        fold = page.index('<details class="original"')
        assert page.index("结论：没有用") < fold < page.index("An English title")
        assert "英文原文（2026-12-10 写的" in page
        assert page.count("data:image/png") == 2  # a.png above, b.png below
        assert "见上面" in page[fold:]
        assert mdhtml.lost_words(self.MD, page) == {}
        assert mdhtml.is_copy_of_sibling(folder / "eda.html")

    def test_the_page_is_made_again_when_only_the_front_moves(self, tmp_path):
        folder = self.tree(tmp_path)
        mdhtml.convert(f"{STUDY}/eda.md", tmp_path)
        assert mdhtml.convert(f"{STUDY}/eda.md", tmp_path)[0] == "fresh"
        page = folder / "eda.html"
        assert mdhtml._stale_source(page, tmp_path) is None
        zh = folder / "eda_zh.md"
        zh.write_text(zh.read_text() + "\n还有一句。\n")
        assert mdhtml._stale_source(page, tmp_path) == f"{STUDY}/eda.md"
        assert mdhtml.convert(f"{STUDY}/eda.md", tmp_path)[0] == "written"
        assert "还有一句" in page.read_text()

    def test_a_bare_pipe_in_a_cell_does_not_break_the_table(self, tmp_path):
        folder = self.tree(tmp_path)
        page, _ = mdhtml.render(self.MD, f"{STUDY}/eda.md", tmp_path)
        rows = re.findall(r"<tr>(.*?)</tr>", page, re.S)
        assert [r.count("<td") for r in rows if "<td" in r] == [3]
        assert "after the |r| control" in page
        assert (folder / "eda.md").read_text() == self.MD  # the source stays

    def test_the_row_of_idea_064_that_broke(self):
        rel = "knowledge/studies/2026-12-01_eda_idea064_52w_high/eda.md"
        md = (ROOT / rel).read_text(encoding="utf-8")
        assert "after the |r| control" in md
        page, _ = mdhtml.render(md, rel, None)
        table = next(
            t
            for t in re.findall(r"<table.*?</table>", page, re.S)
            if "volume_jumps_at_the_high" in t
        )
        rows = re.findall(r"<tr>(.*?)</tr>", table, re.S)
        assert len({len(re.findall(r"<t[hd]", r)) for r in rows}) == 1
        assert "after the |r| control" in table

    def test_the_three_results_are_shown_alike(self):
        rows = "".join(f"| 环 | 应该看到的很长很长的一句话 | {w} | 数 |\n" for w in zh_front.RESULTS)
        text = f"# 题\n\n| 环节 | 应该看到 | 结果 | 关键数字 |\n|---|---|---|---|\n{rows}"
        page, _, _ = mdhtml.render_front(zh_front.Front("题", text), "x", None)
        got = re.findall(r'<td class="(\w+)" data-th="结果">(.*?)</td>', page)
        assert got == [("yes", "成立"), ("no", "不成立"), ("unsure", "说不清")]
        assert all(f"td.{c}" in mdhtml.FRONT_CSS for c, _ in got)

    def test_a_very_wide_picture_slides_and_every_other_one_shrinks(self, tmp_path):
        for name, wide, high in (("row", 3024, 384), ("one", 1500, 700)):
            size = b"\x00\x00\x00\rIHDR" + struct.pack(">II", wide, high)
            (tmp_path / f"{name}.png").write_bytes(b"\x89PNG\r\n\x1a\n" + size)
        text = "# 题\n\n![十二格](row.png)\n\n![一张](one.png)\n"
        page, missing, _ = mdhtml.render_front(zh_front.Front("题", text), "", tmp_path)
        assert missing == [] and page.count("<img ") == 2
        assert page.count('<span class="wide"><img ') == 1
        assert page.index('class="wide"') < page.index('alt="十二格"') < page.index("一张")
        assert "#zh-front .wide{display:block;overflow-x:auto" in mdhtml.FRONT_CSS


class TestMarkedSection:
    FRONT = zh_front.Front("标题", "# 标题\n\n结论：没有。\n")

    def test_it_goes_on_top_once_and_changes_nothing_else(self):
        own = "<style>.vx { color: red }</style>\n<div class='vx'><h1>Mine</h1></div>\n"
        once, missing = mdhtml.put_front(own, self.FRONT, "x", None)
        assert missing == [] and once.index("结论：没有") < once.index("Mine")
        assert mdhtml._SECTION.sub("", once) == own
        other = zh_front.Front("标题", "# 标题\n\n结论：改了。\n")
        twice, _ = mdhtml.put_front(once, other, "x", None)
        assert twice.count('id="zh-front"') == 1 and "结论：没有" not in twice
        assert mdhtml._SECTION.sub("", twice) == own
        assert mdhtml.front_of(twice) == mdhtml.digest(other.text)

    def test_a_built_page_keeps_its_lead_box_and_its_english_is_folded(self):
        words = "word another thing " * 30
        own = (
            '<html><head><meta name="built-by" content="build_page.py"></head><body><main>\n'
            '<div class="note">这一页是 eda.md 原样转成的网页，仍是英文。</div>\n'
            f'<section id="lead-note">主管的话</section>\n<h1 id="t">T</h1><p>{words}</p>\n</main></body></html>'
        )
        page, _ = mdhtml.put_front(own, self.FRONT, "x", None, "2026-12-07")
        assert '<section id="lead-note">主管的话</section>' in page
        fold = page.index('<details class="original"')
        assert page.index("主管的话") < fold < page.index("这一页是 eda.md")
        assert page.index("这一页是 eda.md") < page.index('<h1 id="t">')
        assert page.count("这一页是") == 1
        again, _ = mdhtml.put_front(page, self.FRONT, "x", None, "2026-12-07")
        assert again == page

    def test_the_english_of_a_page_somebody_made_is_folded_once(self):
        words = "word another thing " * 40
        style, script = "<style>.vx { color: red }</style>\n", "<script>draw()</script>"
        own = f"{style}<div class='vx'><h1>Mine</h1><p>{words}</p></div>\n{script}\n"
        page, _ = mdhtml.put_front(own, self.FRONT, "x", None, "2026-10-18")
        fold = page.index('<details class="original"')
        assert page.startswith(style) and page.index("结论：没有") < fold
        assert fold < page.index("Mine") < page.index(script) < page.index("</details>")
        assert "英文原文（2026-10-18 写的" in page
        inside = page[page.index("</summary>\n", fold) + 11 : page.index("</details>")]
        assert style + inside == own  # what was there is there, word for word
        again, _ = mdhtml.put_front(page, self.FRONT, "x", None, "2026-10-18")
        assert again == page

    def test_the_fold_ends_with_the_text_and_spares_a_lead_box_and_a_tear_sheet(self):
        words = "word another thing " * 40
        own = f"<html><body><main><h1>Mine</h1><p>{words}</p></main><script>draw()</script></body></html>"
        page, _ = mdhtml.put_front(own, self.FRONT, "x", None)
        assert page.index("</details>") < page.index("</main>") < page.index("draw()")
        assert "resize" in re.search(r'<details class="original"[^>]*>', page)[0]
        boxed = own.replace("<h1>", '<section id="lead-note">主管的话</section><h1>')
        for text, fold in ((boxed, True), (own, False)):
            page, _ = mdhtml.put_front(text, self.FRONT, "x", None, fold=fold)
            assert '<details class="original"' not in page and "结论：没有" in page

    def test_zh_front_belongs_to_the_index_page_beside_it(self, tmp_path):
        folder = tmp_path / "knowledge/studies/2026-10-18_old/report"
        folder.mkdir(parents=True)
        (folder / "index.html").write_text("<div>Mine</div>")
        (folder / "zh_front.md").write_text("# 标题\n\n结论：没有。\n")
        rel = "knowledge/studies/2026-10-18_old/report/zh_front.md"
        assert mdhtml._stale_source(folder / "index.html", tmp_path) == rel
        assert mdhtml.convert(rel, tmp_path) == ("written", [])
        assert mdhtml._stale_source(folder / "index.html", tmp_path) is None
        assert mdhtml.convert(rel, tmp_path) == ("fresh", [])

    def test_a_tear_sheet_gets_one_chinese_line(self, tmp_path):
        rel = f"{STUDY}/curve/tearsheet_a.html"
        page = tmp_path / rel
        page.parent.mkdir(parents=True)
        page.write_text("<html><body><h1>Tear</h1></body></html>")
        assert mdhtml._stale_source(page, tmp_path) == rel
        assert mdhtml.convert(rel, tmp_path)[0] == "written"
        assert "英文成绩单" in page.read_text() and "<h1>Tear</h1>" in page.read_text()
        assert mdhtml._stale_source(page, tmp_path) is None

    def test_an_old_page_that_may_not_be_edited_is_left_and_named(self, tmp_path):
        folder = tmp_path / STUDY
        folder.mkdir(parents=True)
        name = "2026-12-10_IDEA-001_甲_数据探索.html"
        (folder / name).write_text("<html><body>old chart</body></html>")
        (folder / "eda.md").write_text("# T\n\nText.\n")
        (folder / "eda_zh.md").write_text(
            f"<!-- of: {mdhtml.digest('# T' + chr(10) * 2 + 'Text.' + chr(10))[:12]} -->\n# 题\n\n结论：没有。\n"
        )
        names = tmp_path / reports.RENAMES
        names.parent.mkdir(parents=True)
        names.write_text(f'unchanged:\n  "{STUDY}/{name}": abc\n')
        assert mdhtml.convert(f"{STUDY}/eda_zh.md", tmp_path) == ("kept", [])
        assert "old chart" in (folder / name).read_text()
        assert mdhtml._stale_source(folder / name, tmp_path) is None
        bad, warn = zh_front.exploration_problems(tmp_path)
        assert bad == [] and len(warn) == 1 and "G139" in warn[0]


class TestChecks:
    EDA = (
        "# EDA of something\n\n"
        + "The basket earned 0.0021 a month over 112,340 days. " * 12
        + "\n\n## 8. Conclusion\n\nRecommendation: close\n"
    )

    def study(self, tmp_path, day="2026-12-10", zh=None, eda=None, meta=""):
        folder = tmp_path / f"knowledge/studies/{day}_eda_one"
        folder.mkdir(parents=True)
        (folder / "eda.md").write_text(eda or self.EDA)
        (folder / "study.yaml").write_text("id: s\nkind: eda\n" + meta)
        if zh is not None:
            stamp = mdhtml.digest(self.EDA)[:12]
            (folder / "eda_zh.md").write_text(f"<!-- of: {stamp} -->\n# 题\n\n{zh}\n")
        return zh_front.exploration_problems(tmp_path)

    def test_rounding_and_units_are_fine_an_invented_number_is_not(self):
        src = ["earned 0.0021 on 120,000,000 shares, t 2.137, from 2003-05-01"]
        ok = "赚 0.21%，也就是 21 个基点，1.2 亿股，t 是 2.14，标普 500，见 IDEA-064"
        assert zh_front.number_problems(ok, src) == []
        assert zh_front.number_problems("赚 0.35%，t 是 2.2", src) == ["0.35%", "2.2"]

    def test_a_front_with_a_number_of_its_own_fails(self, tmp_path):
        bad, _ = self.study(tmp_path, zh="结论：每月赚 0.21%，后来是 7.77%。")
        assert len(bad) == 1 and "7.77%" in bad[0] and "0.21%" not in bad[0]

    def test_a_front_written_for_an_older_english_text_fails(self, tmp_path):
        bad, _ = self.study(tmp_path, zh="结论：没有。", eda=self.EDA + "\nAdded.\n")
        assert len(bad) == 1 and "changed since" in bad[0]

    def test_a_front_on_exchange_data_holds_words_only(self, tmp_path):
        meta = "inputs:\n  - {name: x, dataset: databento/futures_chain/cme/1d}\n"
        bad, _ = self.study(tmp_path, zh="结论：每月赚 0.21%。", meta=meta)
        assert len(bad) == 1 and "words only" in bad[0]

    def test_a_result_is_one_of_three_words(self, tmp_path):
        head = "| 环节 | 应该看到 | 结果 | 关键数字 |\n|---|---|---|---|\n"
        good = head + "| 压力 | 成交变多 | 成立 | 没有数字 |\n| 收益 | 涨 | 说不清 | 没有看 |"
        assert self.study(tmp_path / "a", zh=good) == ([], [])
        bad, _ = self.study(tmp_path / "b", zh=good.replace("| 说不清 |", "| 没有看 |"))
        assert len(bad) == 1 and "结果" in bad[0] and "没有看" in bad[0]

    def test_an_exploration_without_a_front_fails_from_the_24th_and_warns_before(
        self, tmp_path
    ):
        bad, warn = self.study(tmp_path / "old", day="2026-12-23")
        assert bad == [] and len(warn) == 1
        bad, warn = self.study(tmp_path / "new", day="2026-12-24")
        assert len(bad) == 1 and "no Chinese front" in bad[0] and warn == []

    def test_a_running_or_a_chinese_exploration_needs_none(self, tmp_path):
        running = self.EDA.split("## 8.")[0]
        assert self.study(tmp_path / "a", day="2026-12-25", eda=running) == ([], [])
        chinese = "# 探索\n\n" + "这个组合每个月都在亏钱。" * 20 + "\n\n## 8. Conclusion\n"
        assert self.study(tmp_path / "b", day="2026-12-25", eda=chinese) == ([], [])

    def test_the_repository_holds(self):
        bad, _ = zh_front.exploration_problems(ROOT)
        assert bad == []


def test_a_dated_note_of_a_report_stands_in_its_chinese_front():
    """A correction of how a result is read may not stay in the English original alone."""
    dated = [p for p in REPORTS if zh_front._NOTE.search(p.read_text(encoding="utf-8"))]
    assert dated
    for p in dated:
        text = front(p).text
        for day in zh_front._NOTE.findall(p.read_text(encoding="utf-8")):
            assert f"{day} 补充：" in text and "还没有中文" not in text, p
    unknown = []
    assert zh_front._notes("Note, 2026-12-30: x\n", "a_spec", unknown)
    assert unknown == ["note 2026-12-30"]


def test_a_template_is_never_offered_as_a_page():
    paths = [
        f"{STUDY}/{n}"
        for n in ("eda.md", "page_template.html", "report/template.html", "page.html")
    ]
    shown = [i.path for i in outputs.listing(STUDY, paths, {})]
    assert f"{STUDY}/page.html" in shown and f"{STUDY}/eda.md" in shown
    assert not [p for p in shown if "template" in p]


class TestFormalReview:
    """G287: the page of a formal review is written by code from the numbers the review saved."""

    FOLDER = RESEARCH / "pool/rp_trend_book_v1/runs/d8cba4eb"

    def made(self) -> zh_front.Front:
        got = zh_front.review_front(self.FOLDER, ROOT)
        assert got is not None
        return got

    def test_it_opens_with_the_answer_and_never_says_that_the_review_passed(self):
        text = self.made().text
        first = next(x for x in text.splitlines() if x and not x.startswith("#"))
        assert first.startswith("结论：") and "不达标" in first and "不能上模拟盘" in first
        assert first.count("。") <= 5
        heads = re.findall(r"^## (.+)$", text, re.M)
        assert heads == ["一路赚了多少", "每道门槛问什么", "换个条件还成不成立", "现在怎么定的"]

    def answer(self, **changed) -> str:
        said = json.loads(json.dumps(review_data.load(self.FOLDER)))
        said.update(changed)
        rows = zh_front.review_gates(said)[0]
        return zh_front._review_answer(said, rows, "一本账", ("2005-01-03", "2025-01-03"))

    def test_a_stop_line_that_was_hit_is_in_the_answer(self):
        """The record's gates say KILL: the reader may not be told that filling the gaps is enough."""
        assert review_data.load(self.FOLDER)["gate_verdict"] == "KILL"
        assert "该放弃或者重做" in self.answer() and "补齐" not in self.answer()
        assert "该放弃或者重做" in self.answer(verdict="KILL", gate_verdict="")
        other = self.answer(gate_verdict="REVISE")
        assert "补齐这些、再评审一次之前，不能上模拟盘" in other and "放弃" not in other

    def test_a_stop_line_is_never_hit_under_the_name_of_its_good_outcome(self):
        rows, _, kills = zh_front.review_gates(review_data.load(self.FOLDER))
        line = next(x for x in self.made().text.splitlines() if "道是放弃线" in x)
        hit = [g for g in rows[-kills:] if not g.ok]
        assert hit and all(g.why_not in line and g.name not in line for g in hit)

    def test_a_fault_on_record_is_told_with_its_cause_and_another_one_is_open(self):
        said, unknown = review_data.load(self.FOLDER), []
        (told,), open_ = zh_front._data_faults(said, unknown)
        assert "2014-12-04 和 2015-02-02" in told and "可能" not in told and not open_
        assert f"{said['mean_weights']['CPER'] * 100:.1f}% 的铜" in told
        fault = {"ticker": "SPY", "check": "extreme_returns", "value": 2.0}
        (told,), open_ = zh_front._data_faults({"failed_checks": [fault]}, unknown)
        assert "可能是拆股或分红没调好" in told and open_ and unknown == []

    def test_the_rule_says_whether_it_ever_acted(self):
        """The rule halves the book at a 10% fall and the chart shows a deeper one: the page says why that is no failure."""
        said, made = review_data.load(self.FOLDER), review_data.snapshot(self.FOLDER)
        c = review_data.cover(self.FOLDER, ROOT)
        told = zh_front._rule_at_work(said, made, c)
        assert told in self.made().text and "一次也没用上" in told
        assert f"{c.drawn_dd * 100:.1f}%" in told and f"{c.mult:.2f} 倍" in told
        said = {**said, "drawdown_rule_days": {"full": 9, "half": 1, "flat": 0}}
        assert "没用上" not in zh_front._rule_at_work(said, made, c)

    def test_the_worst_months_are_also_read_at_the_same_pull(self):
        """At equal volatility the book loses less in the rival's worst months; at equal beta it does not (t -1.0)."""
        text = self.made().text
        assert "它平均只跟着动 0.05%" in text and "每月少赚 0.13 个百分点，t 是 -1.0" in text
        c = review_data.cover(self.FOLDER, ROOT)
        c.cash = None
        assert zh_front._same_pull(c, 24) == ""

    def test_every_gate_of_the_record_is_a_row_with_the_records_answer(self):
        said = review_data.load(self.FOLDER)
        rows, unknown, kills = zh_front.review_gates(said)
        assert unknown == [] and kills == len(said["kills"])
        assert len(rows) == len(said["gates"]) + kills
        passed = [g["passed"] for g in said["gates"].values()]
        passed += [not k["breached"] for k in said["kills"].values()]
        assert [g.ok for g in rows] == passed
        assert all(g.asks and g.needs and g.got for g in rows)

    def test_a_gate_without_chinese_words_is_named(self):
        said = json.loads(json.dumps(review_data.load(self.FOLDER)))
        said["gates"]["brand_new"] = {"value": 1, "threshold": 2, "passed": False}
        assert any("brand_new" in u for u in zh_front.review_gates(said)[1])

    def test_no_word_is_missing_and_codes_stand_in_the_fold_only(self):
        got = self.made()
        assert got.unknown == () and not got.words_only
        read = got.text.partition("<details><summary>出处")[0]
        read = re.sub(r"<div class=\"chart\"[^>]*></div>", "", read)
        for code in ("d8cba4eb", "FORCED", "KILL", "dsr", "rp_trend", "G287", "——"):
            assert code not in read, code

    def test_the_chart_is_the_cards_own(self):
        """One Cover, one drawing function: the card's page and this page cannot differ."""
        c = review_data.cover(self.FOLDER, ROOT)
        assert c.run == "d8cba4eb" and c.model == "M-010" and c.bench_model == "M-001"
        assert self.made().draw() == curves.chart(c)[0]
        assert c.same_vol and c.daily.index[-1].date().isoformat() <= "2025-09-30"

    def test_the_committed_page_is_up_to_date_and_keeps_the_original(self):
        page_, md = next(self.FOLDER.glob("*_回测.html")), self.FOLDER / "report.md"
        rel = md.relative_to(ROOT).as_posix()
        got = page_.read_text(encoding="utf-8")
        assert reports.NAME.match(page_.name) and "IDEA-037" in page_.name
        assert mdhtml._stale_source(page_, ROOT) is None
        assert mdhtml.target(rel, ROOT) == page_.relative_to(ROOT).as_posix()
        assert mdhtml.lost_words(md.read_text(encoding="utf-8"), got) == {}

    def test_every_review_with_saved_numbers_has_all_its_words(self):
        for f in RESEARCH.glob(f"pool/*/runs/*/{review_data.NUMBERS}"):
            got = zh_front.review_front(f.parent, ROOT)
            assert got and got.unknown == (), f

    def test_a_cleared_review_is_said_as_cleared(self):
        said = json.loads(json.dumps(review_data.load(self.FOLDER)))
        said.update(verdict="PASS", gate_verdict="PASS", forced_reasons=[])
        said["failed_checks"] = []
        for g in said["gates"].values():
            g["passed"] = True
        for k in said["kills"].values():
            k["breached"] = False
        gates_, _, _ = zh_front.review_gates(said)
        text = zh_front._review_answer(
            said, gates_, "一本账", ("2005-01-03", "2025-01-03")
        )
        assert text.startswith("结论：") and "结果达标" in text
        assert "不达标" not in text and "没达到" not in text

    def test_a_review_on_exchange_data_gets_words_only(self, tmp_path):
        folder = tmp_path / "alpha_research/research/pool/fut/runs/r1"
        folder.mkdir(parents=True)
        (folder / "manifest_snapshot.yaml").write_text(
            "strategy_id: fut\nidea_ids: [IDEA-001]\n"
            "data_requirements: [{dataset: x, source: databento}]\n",
            encoding="utf-8",
        )
        assert review_data.reads_exchange_data(folder, tmp_path)
        assert "exchange data" in review_data.collect(folder, tmp_path)
        assert not list(folder.glob("review_page*"))
        got = zh_front.review_front(folder, tmp_path)
        assert got.words_only and got.draw is None and "| 门槛 |" not in got.text

    def test_without_the_saved_run_the_files_in_the_repo_stand(self, tmp_path):
        before = (self.FOLDER / review_data.NUMBERS).read_bytes()
        assert "no saved run" in review_data.collect(self.FOLDER, ROOT, tmp_path)
        assert (self.FOLDER / review_data.NUMBERS).read_bytes() == before


def test_the_width_of_a_sharpe_ratio_comes_from_a_formula():
    """4,921 days, Sharpe 0.53: about 0.44 either way (Lo 2002); the resampled interval of the record is not shown (DX156)."""
    assert round(zh_front._sharpe_width(0.53, 4921), 2) == 0.44
    assert zh_front._sharpe_width(0.53, 1230) == pytest.approx(
        2 * zh_front._sharpe_width(0.53, 4920), rel=0.01
    )


def test_a_report_corrected_later_does_not_say_that_nothing_changed():
    """G291: the folded original names the day of its last dated correction, and only a correction made after its day."""
    text = (
        "# A\n\nMeasured 2026-12-10.\n\n(Correction, 2026-12-23: the cost is lower.)\n"
    )
    assert mdhtml.later_note(text, "2026-12-10") == "2026-12-23"
    assert mdhtml.later_note(text, "2026-12-23") == ""
    assert mdhtml.later_note("# A\n\nMeasured 2026-12-24.\n", "2026-12-10") == ""
    paused = text + "\nPaused (lead, 2026-12-27): it waits.\n"
    assert mdhtml.later_note(paused, "2026-12-10") == "2026-12-27"
    dropped = text + "\nThe owner dropped the card for good on 2026-12-27.\n"
    assert mdhtml.later_note(dropped, "2026-12-10") == "2026-12-27"
    assert "更正，最近一次 2026-12-23" in mdhtml._original(True, "2026-12-10", text)
    assert "更正" not in mdhtml._original(True, "2026-12-10", "# A\n")

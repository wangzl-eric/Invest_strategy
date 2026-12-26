"""E-07, E-08, E-09, E-16, E-18: old mistakes put back in a small made-up repository are refused, correct text passes."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd
import pytest

from knowledge.shared import book_chart as bc
from knowledge.shared import guards, same_vol
from knowledge.shared.guards import Hit, Repo
from knowledge.shared.guards.compare import CONTRACTS, GUARDS
from knowledge.shared.guards.fair_book import flat_line, rival_line, still_held

pytestmark = pytest.mark.unit

OLD = "knowledge/studies/2026-12-08_eda_old"
NEW = "knowledge/studies/2027-01-05_eda_new"
SIG = "alpha_research/research/signals/some_signal"
CON = "alpha_research/research/conditions/some_gate"
# Places that may stay for good, at most. The list may only get shorter: lower the number when one goes.
# 7th and 8th row of E-07: the tracker entries of G288 and G296, written before the check entered main; a later PR may
# not edit them
MOST_KNOWN = {"E-07": 8, "E-08": 5, "E-09": 0, "E-16": 1, "E-18": 7}


def hits(tmp_path: Path, kind: str, files: Dict[str, str]) -> List[Hit]:
    for name, text in files.items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    return list(GUARDS[kind](Repo(tmp_path)))


def test_the_known_list_does_not_grow():
    held = guards.known()
    for kind, most in MOST_KNOWN.items():
        assert len(held.get(kind) or {}) <= most, kind


# ------------------------------------------------------------------ E-07

ABOVE = "夏普都先扣掉现金利息。\n"


@pytest.mark.parametrize(
    "wrong",
    [
        "Δsharpe -8.17% (t -0.78)",  # the line condition.py printed for IDEA-081; the true change is -0.082
        "夏普变差 8.17%",
        "the gate gives a 13% higher Sharpe",
        "| 账本 | 夏普 |\n|---|---|\n| 底仓 | 42.0% |",
        "| 指标 | 底仓 | 60/40 |\n|---|---|---|\n| 夏普 | 42.0% | 51.0% |",
    ],
)
def test_a_sharpe_is_never_a_per_cent(tmp_path, wrong):
    out = hits(tmp_path, "E-07", {f"{OLD}/eda.md": ABOVE + "\n" + wrong + "\n"})
    assert len(out) == 1 and "not a per cent" in out[0].fix


@pytest.mark.parametrize(
    "right",
    [
        "Δsharpe -0.082, from 0.105 to 0.024",
        "夏普 0.42，95% 区间 0.10 到 0.74",
        "Sharpe 0.44 at 10% volatility, max drawdown -21%",
        "| 账本 | 夏普 | 年化 |\n|---|---|---|\n| 底仓 | 0.42 | 4.2% |",
        "夏普大于 0 的概率 97%",
        "| Gate | Line | chance |\n|---|---|---|\n| Sharpe | $\\ge 0.30$ | 86% |",
    ],
)
def test_plain_numbers_and_chances_pass(tmp_path, right):
    assert hits(tmp_path, "E-07", {f"{OLD}/eda.md": ABOVE + "\n" + right + "\n"}) == []


def test_code_may_not_print_a_sharpe_as_a_per_cent(tmp_path):
    bad = "print(f\"Sharpe {r['sharpe']:.2%}\")\n"
    good = 'print(f"Sharpe {r[\'sharpe\']:.2f}")\nprint(f"PSR {psr_sharpe:.1%}")\n'
    out = hits(tmp_path, "E-07", {f"{OLD}/a.py": bad, f"{OLD}/b.py": good})
    assert [h.path for h in out] == [f"{OLD}/a.py"]


def test_the_one_line_summary_of_a_gate_prints_plain_numbers():
    # where the per cent came from: condition_summary formatted every metric but an IC as a per cent
    from alpha_research.signals.condition import condition_summary

    said = condition_summary(
        {
            "primary": {"metric": "sharpe", "delta": -0.0817, "tstat": -0.78},
            "fdr": {},
            "base": {"signal_id": "b"},
            "family": "f",
            "verdict": "FAIL",
            "condition_id": "c",
            "ledger": {"recorded": True},
        }
    )
    assert "-0.08" in said and "%" not in said


def test_a_page_says_which_sharpe_it_is(tmp_path):
    page = "<html><body><p>底仓的夏普是 0.42。</p>{}</body></html>"
    files = {
        f"{OLD}/a.html": page.format(""),
        f"{OLD}/b.html": page.format("<p>夏普都先扣掉现金利息。</p>"),
        f"{OLD}/c.html": page.format("<p>Sharpe above cash.</p>"),
        f"{OLD}/d.html": page.format("<p>期货不占本金，自融资。</p>"),
        f"{OLD}/e.md": "Sharpe 0.42\n",  # older study texts are listed, not refused
        f"{NEW}/f.md": "Sharpe 0.42\n",
    }
    out = hits(tmp_path, "E-07", files)
    assert [Path(h.path).name for h in out] == ["a.html", "f.md"]


# ------------------------------------------------------------------ E-08

TWO = (
    "| 账本 | 每年多赚 | 夏普 | 最大回撤 |\n|---|---|---|---|\n"
    "| 加开关 | 8.4% | 0.66 | -41% |\n| 60/40 | 0.2% | 0.60 | -12% |\n"
)
WITH_VOL = (
    "| 账本 | 每年多赚 | 波动 | 夏普 |\n|---|---|---|---|\n"
    "| 加开关 | 8.4% | 13% | 0.66 |\n| 60/40 | 0.2% | 3% | 0.60 |\n"
)
SENTENCE = "\n这张表没有调到同样波动，几行的风险不一样大；比好坏只看夏普。\n"
ENGLISH = (
    "\nThe books are not brought to the same volatility; compare them by Sharpe only.\n"
)


def test_books_at_unequal_risk_are_refused(tmp_path):
    out = hits(tmp_path, "E-08", {f"{OLD}/eda.md": TWO})
    assert len(out) == 1 and "加开关 / 60/40" in out[0].what


@pytest.mark.parametrize(
    "right",
    [
        TWO + SENTENCE,
        TWO + ENGLISH,
        "每本账都调到同样 10% 波动。\n\n" + TWO,
        "表 1 · 1977 至 2021，10% 目标波动\n\n" + TWO,
        "夏普不受影响，回撤要按同样波动才好比。\n\n" + TWO,
        "| 组合 | 夏普 | 最大回撤 | 同 β 的 SPY + 现金：夏普 |\n|---|---|---|---|\n"
        "| 甲 | 0.2 | -31% | 0.56 |\n| 乙 | 0.3 | -24% | 0.56 |\n",  # each row has its own rival
        WITH_VOL,
        TWO + "\n其余几列：\n\n" + WITH_VOL,  # the fold-out table right under it
        TWO.replace("加开关", "底仓 net").replace("60/40", "底仓 gross"),
        TWO.replace("加开关", "2005 到 2021").replace("60/40", "2022 到 2025"),
    ],
)
def test_equal_or_declared_risk_passes(tmp_path, right):
    assert hits(tmp_path, "E-08", {f"{OLD}/eda.md": right}) == []


def test_a_new_page_shows_the_volatility_and_says_what_counts(tmp_path):
    files = {
        f"{NEW}/a.md": TWO + SENTENCE,  # the sentence alone clears older pages only
        f"{NEW}/b.md": WITH_VOL,
        f"{NEW}/c.md": WITH_VOL + "\n比好坏只看夏普。\n",
        f"{NEW}/d.md": "两本账都调到同样 10% 波动。\n\n" + TWO,
    }
    out = hits(tmp_path, "E-08", files)
    assert [Path(h.path).name for h in out] == ["a.md", "b.md"]


def chart_page(low: float, high: float, **more) -> str:
    n = 252
    wave = np.tile([1.0, -1.0], n // 2)
    wave = wave / wave.std(ddof=1) / np.sqrt(252)
    returns = pd.DataFrame(
        {"a": 0.0002 + low * wave, "b": 0.0004 + high * wave},
        index=pd.bdate_range("2020-01-01", periods=n),
    )
    specs = {
        k: bc.BookSpec(f"示例 {i}", "made up", "#1f4e79", excess=True)
        for i, k in enumerate("ab", 1)
    }
    page = bc.book_chart(returns, specs, **more)
    return f"<html><body><p>夏普 0.42，超额</p>{page}</body></html>"


def test_a_growth_chart_at_unequal_risk_is_refused(tmp_path):
    files = {
        f"{OLD}/unequal.html": chart_page(0.05, 0.20, same_vol="off"),
        f"{OLD}/equal.html": chart_page(0.10, 0.10, same_vol="off"),
        f"{OLD}/open.html": chart_page(0.05, 0.20),
    }
    assert same_vol.unequal_charts(files[f"{OLD}/unequal.html"])
    out = [h for h in hits(tmp_path, "E-08", files) if "chart" in h.what]
    assert [Path(h.path).name for h in out] == ["unequal.html"]
    assert "5.0%" in out[0].what and "20.0%" in out[0].what


# ------------------------------------------------------------------ E-09


def two_books(vol: float = 0.10):
    days = pd.bdate_range("2020-01-01", periods=300)
    wave = np.tile([1.0, -1.0], 150)
    a = pd.Series(0.0003 + 0.10 / np.sqrt(252) * wave, index=days)
    b = pd.Series(0.0002 - vol / np.sqrt(252) * wave, index=days)
    return a, b


FAIR = dict(
    who="60/40，每月调回",
    why="不用动脑筋也能长期拿着的组合",
    cost="每边 3 个基点",
    rival_cost="每边 3 个基点",
    cash="三个月国库券",
    rival_cash="三个月国库券",
)


def test_a_new_page_names_a_fair_rival(tmp_path):
    line = rival_line(*two_books(), **FAIR)
    files = {
        f"{NEW}/a.md": TWO,
        f"{NEW}/b.md": TWO + "\n" + line + "\n",
        f"{NEW}/c.md": TWO + "\n这张表不比高低，因为几行是同一个想法的三个部分。\n",
        f"{OLD}/d.md": TWO,
    }
    out = hits(tmp_path, "E-09", files)
    assert [Path(h.path).name for h in out] == ["a.md"]


def test_a_weakened_rival_gets_no_sentence():
    a, b = two_books()
    with pytest.raises(ValueError, match="days are in one book only"):
        rival_line(a, b.iloc[20:], **FAIR)  # the rule-set-3 momentum baseline
    with pytest.raises(ValueError, match="cash differs"):
        rival_line(a, b, **{**FAIR, "rival_cash": "没有利息"})  # IDEA-086
    with pytest.raises(ValueError, match="costs differ"):
        rival_line(a, b, **{**FAIR, "rival_cost": "每边 10 个基点"})
    with pytest.raises(ValueError, match="one volatility first"):
        rival_line(*two_books(0.14), **FAIR)
    with pytest.raises(ValueError, match="too short"):
        rival_line(a.iloc[:10], b.iloc[:10], **FAIR)


# ------------------------------------------------------------------ E-16


def test_still_held_counts_only_after_the_start():
    days = pd.bdate_range("2020-01-01", periods=5)
    target = pd.DataFrame({"SPY": [0.0, 1.0, 0.0, 0.0, 0.0]}, index=days)
    held = pd.DataFrame({"SPY": [0.0, 1.0, 0.25, 0.25, 0.0]}, index=days)
    s = still_held(target, held)
    assert (s["days"], s["flat_days"], s["flat_days_still_invested"]) == (4, 3, 2)
    assert s["held_when_flat"] == pytest.approx(0.5 / 3)
    zh, en = flat_line(target, held)
    assert "3 天里，有 2 天还拿着仓位，平均是本金的 17%" in zh
    assert "Of the 3 days with a zero target" in en and "17%" in en


SCREEN = "signal_id: s\ngate_rules: {}\n"
GATE = "condition_id: c\nconditioner:\n  rule: {{type: step, when_true: {}, when_false: 1.0}}\n"


def test_a_switched_book_says_what_it_still_held(tmp_path):
    days = pd.bdate_range("2020-01-01", periods=4)
    line = flat_line(
        pd.DataFrame({"x": [1.0, 0.0, 0.0, 0.0]}, index=days),
        pd.DataFrame({"x": [1.0, 0.2, 0.2, 0.2]}, index=days),
    )[1]
    silent = "The equal weight above is switched off by the same gate. It has 0.46.\n"
    files = {
        f"{SIG}_1/signal.yaml": SCREEN.format(3),
        f"{SIG}_1/report.md": silent,  # IDEA-070's report as it stood
        f"{SIG}_2/signal.yaml": SCREEN.format(3),
        f"{SIG}_2/report.md": silent + line + "\n",
        f"{SIG}_3/signal.yaml": SCREEN.format(2),  # no band: sold at the rebalance
        f"{SIG}_3/report.md": silent,
        f"{CON}_1/condition.yaml": GATE.format("0.0"),
        f"{CON}_1/report.md": "Verdict FAIL.\n",
        f"{CON}_2/condition.yaml": GATE.format("0.0"),
        f"{CON}_2/report.md": "The gate is read at month-end only: of the 961 days with the SPY gate at zero, "
        "the book still held SPY on 289 (30%).\n",
        f"{CON}_3/condition.yaml": GATE.format("0.5"),  # never off
        f"{CON}_3/report.md": "Verdict FAIL.\n",
    }
    out = hits(tmp_path, "E-16", files)
    assert [h.path for h in out] == [f"{SIG}_1/report.md", f"{CON}_1/report.md"]


# ------------------------------------------------------------------ E-18


def test_a_day_of_cash_counts_the_days(tmp_path):
    files = {
        f"{OLD}/session.py": "rf = dtb3 / 100.0 / 360.0\n",
        f"{OLD}/calendar.py": "rf = dtb3 / 100 * gap_days / 360\n",
        f"{OLD}/yearly.py": "rf = dtb3 / 100 / 252\n",
        f"{OLD}/words.py": '"""never dtb3 / 100 / 360 a session"""\nx = 1  # rate / 360\n',
        f"{OLD}/angle.py": "turn = angle / 360\n",
    }
    out = hits(tmp_path, "E-18", files)
    assert [Path(h.path).name for h in out] == ["session.py"]


def test_half_a_tick_is_half(tmp_path):
    files = {
        CONTRACTS: "roots:\n  ZN:\n    tick_size: 0.015625\n",
        f"{OLD}/bad.py": 'HALF_TICK = {"ZN": 1 / 64, "ZF": 1 / 256}\n',  # IDEA-109: ZN is the whole tick
        f"{OLD}/good.py": 'HALF_TICK = {"ZN": 1 / 128, "ZF": 1 / 256}\n',
    }
    out = hits(tmp_path, "E-18", files)
    assert [Path(h.path).name for h in out] == ["bad.py"]
    assert "ZN" in out[0].what and "0.0078125" in out[0].fix


# ------------------------------------------------------------------ the attack of 2026-12-24: mistakes that got through

ATTACK = "knowledge/studies/2026-12-26_eda_x"
A_PAGE = f"{ATTACK}/2026-12-26_IDEA-120_x_数据探索.html"
A_RIVAL = (
    "对手：每天都拿同样多；同样的日子：2005-01 到 2021-12；同样的成本：单边 5 个基点；同样的现金利息：三个月国库券；"
    "同样的波动：都调到 10%；为什么拿它来比：只差什么时候拿。"
)


def test_one_sharpe_called_above_cash_and_the_next_one_not(tmp_path):
    # IDEA-070's page of 2026-12-23: only the first of the two was labelled
    wrong = "<p>开关多空超现金 Sharpe 0.05，一直开着的 Sharpe 0.12。</p>"
    out = hits(tmp_path, "E-07", {A_PAGE: wrong})
    assert any("label both" in h.fix for h in out)
    right = "<p>两本都是超现金 Sharpe：0.05 和 0.12。</p>"
    assert not hits(tmp_path / "right", "E-07", {A_PAGE: right})


@pytest.mark.parametrize(
    "words",
    [
        "加了趋势以后，大跌里只亏 0.2%，原来的组合要亏 8.4%。",
        "慢熊减仓以后，从 2007 年到现在领先一直拿着的 60/40 共 22 个点。",
    ],
)
def test_a_sentence_that_sets_two_books_against_each_other(tmp_path, words):
    assert len(hits(tmp_path, "E-08", {A_PAGE: f"<p>{words}</p>"})) == 1
    assert len(hits(tmp_path, "E-09", {A_PAGE: f"<p>{words}</p>"})) == 1
    said = f"<p>都调到同样 10% 波动。{words}</p><p>{A_RIVAL}</p>"
    assert not hits(tmp_path / "right", "E-08", {A_PAGE: said})
    assert not hits(tmp_path / "right", "E-09", {A_PAGE: said})


@pytest.mark.parametrize(
    "words",
    [
        "油价跌得最凶的五个星期里，航空股平均跌 1.9%，其余星期平均涨 0.6%。",
        "2008 年油价跌 53.5%，2020 年跌 20.5%。",
        "跑赢现金的机会是 51.6%。",
    ],
)
def test_a_plain_finding_is_no_contest(tmp_path, words):
    page = {A_PAGE: f"<p>{words}</p>"}
    assert not hits(tmp_path, "E-08", page) and not hits(tmp_path, "E-09", page)


@pytest.mark.parametrize(
    "line, refused",
    [
        ("cash = dtb3 / 100 / 365", 1),
        ("DAYS = 360\ncash = dtb3 / 100 / DAYS", 1),
        ("cash = dtb3 / 100 * gap_days / 360", 0),
        ("week = dtb3 / 100 * 7 / 365", 0),
        ("SECONDS = 60 * 60 * 24 * 365", 0),
    ],
)
def test_one_day_of_interest_at_a_time(tmp_path, line, refused):
    assert len(hits(tmp_path, "E-18", {f"{ATTACK}/checks.py": line + "\n"})) == refused


def test_the_sentences_the_screen_reports_print_pass(tmp_path):
    from alpha_research.research_pack.condition_pack import RIVAL_EN as printed
    from alpha_research.research_pack.home import zh_front
    from alpha_research.research_pack.report import BOOKS_COUNT

    assert zh_front.RIVAL_EN in printed and zh_front._BOOKS_COUNT_EN in BOOKS_COUNT
    head = "<tr><th>做法</th><th>年化收益</th><th>波动</th><th>夏普</th></tr>"
    rows = "<tr><td>信号</td><td>0.9%</td><td>4.4%</td><td>0.20</td></tr><tr><td>等权</td><td>2.2%</td><td>11.5%</td><td>0.19</td></tr>"
    table = f"<table>{head}{rows}</table>"
    gate = zh_front._condition_rival(
        f"| window | 2008-03-03 → 2025-04-25 (x) |\n{printed}"
    )
    assert guards.compare.RIVAL.search(gate)
    assert zh_front._condition_rival("| window | 2008-03-03 → 2025-04-25 (x) |") == ""
    for kind in ("E-07", "E-08", "E-09"):
        assert hits(tmp_path, kind, {A_PAGE: table})
        assert not hits(
            tmp_path / "right",
            kind,
            {A_PAGE: f"{table}<p>{zh_front.BOOKS_COUNT_ZH}</p>"},
        )

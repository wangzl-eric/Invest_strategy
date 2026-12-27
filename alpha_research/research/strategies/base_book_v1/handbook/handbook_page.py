"""The words and pictures of 底仓说明书 (G307), from numbers.json and daily.csv.gz only.

Called by ``build_handbook.py page``. No number is typed in a sentence: each comes from ``numbers.json`` or from
:data:`SOURCES`. Every sentence that states a direction is guarded by ``claim``, so a false one cannot be built.
"""

from __future__ import annotations

import html

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from knowledge.shared import page_look
from knowledge.shared.book_chart import (
    SLEEVES,
    BookSpec,
    book_chart,
    books_table,
    plotly_script,
)
from knowledge.shared.guards.fair_book import rival_line

BLUE, ORANGE, RED, PALE = "#257de0", "#f47230", "#ec4647", "#c3cbd5"
INK_MIX = "#1f2937"

#: numbers of published studies and of other saved records: name -> (as written on the page, the file it was read from)
_EVIDENCE = "alpha_research/research/strategies/base_book_v1/evidence_by_sleeve.md"
_EPISODES = "alpha_research/research/strategies/base_book_v1/episodes/episodes.md"
_RUN = "data/backtest_runs/d8cba4eb/verdict.md（不进仓库）"
_MANIFEST = "alpha_research/research/pool/rp_trend_book_v1/manifest.yaml"
_MODELS = "alpha_research/research/lineage/models.yaml（M-020）"
_TRACKER = "alpha_research/research/STRATEGY_TRACKER.md（CPER 两个坏价的核对）"
_ALLOCATOR = "data/backtest_runs/d8cba4eb/allocator.json（不进仓库）"
_BATTERY = "data/backtest_runs/d8cba4eb/stats_battery.json（不进仓库）"
_ALARM_CURVE = "knowledge/studies/2026-12-13_eda_stress_gate/eda.md"
_ALARM_DOLLAR = "knowledge/studies/2026-12-13_eda_liquidity_gate/eda.md"
_GATES = "knowledge/studies/2026-12-12_base_book_components/report.md"
SOURCES = {
    "eq_countries": ("16", _EVIDENCE),
    "eq_from": ("1870", _EVIDENCE),
    "eq_to": ("2015", _EVIDENCE),
    "eq_prem": ("5.9", _EVIDENCE),
    "eq_sharpe": ("0.28", _EVIDENCE),
    "bond_prem": ("1.5", _EVIDENCE),
    "bond_sharpe": ("0.18", _EVIDENCE),
    "bond_from": ("1950", _EVIDENCE),
    "bond_to": ("1981", _EVIDENCE),
    "bond_bad": ("0.3%", _EVIDENCE),
    "tip_share": ("51%", _EVIDENCE),
    "tip_largest": ("7", _EPISODES),
    "episodes": ("11", _EPISODES),
    "cr_from": ("1936", _EVIDENCE),
    "cr_to": ("2014", _EVIDENCE),
    "cr_prem": ("1.4%", _EVIDENCE),
    "cr_sharpe": ("0.37", _EVIDENCE),
    "ig_from": ("1997", _EVIDENCE),
    "ig_to": ("2020", _EVIDENCE),
    "ig_low": ("0.2%", _EVIDENCE),
    "ig_high": ("0.4%", _EVIDENCE),
    "metals_share": ("34%", _EVIDENCE),
    "metals_from": ("2012 年 2 月", _EVIDENCE),
    "single_commodity": ("0.5%", _EVIDENCE),
    "trend_from": ("1960", _EVIDENCE),
    "trend_t": ("5", _EVIDENCE),
    "trend_bond": ("0.74", _EVIDENCE),
    "trend_markets": ("55", _EVIDENCE),
    "trend_gain": ("0.14%", _EVIDENCE),
    "emb_for": ("4.3", _EVIDENCE),
    "emb_from": ("1970", _EVIDENCE),
    "emb_to": ("2000", _EVIDENCE),
    "own_trend_tries": ("三", _EVIDENCE),
    "own_trend_low": ("0.3%", _EVIDENCE),
    "own_trend_high": ("2.4%", _EVIDENCE),
    "cap": ("25%", _MANIFEST),
    "gate": ("34%", _ALLOCATOR),
    "risk_equity": ("30%", _MODELS),
    "risk_credit": ("25%", _MODELS),
    "risk_commodity": ("22%", _MODELS),
    "risk_inflation": ("14%", _MODELS),
    "risk_rates": ("9%", _MODELS),
    "skipped": ("18", _EPISODES),
    "rebalances": ("235", _EPISODES),
    "skip_from": ("2006-08", _EPISODES),
    "skip_to": ("2012-05", _EPISODES),
    "cper_one": ("2014-12-04", _TRACKER),
    "cper_two": ("2015-02-02", _TRACKER),
    "cper_effect": ("1.1", _TRACKER),
    "skipped_list": (
        "2006-07 到 2006-12、2007-04 到 2007-09、2008-03 到 2008-05、2012-02 到 2012-04 这些月底",
        "alpha_research/research/STRATEGY_TRACKER.md（G126）",
    ),
    "tier_half": ("10%", _MANIFEST),
    "tier_flat": ("20%", _MANIFEST),
    "tier_days": ("一天也没有", _ALLOCATOR),
    "own_depth": ("7.3%", _ALLOCATOR),
    "curve_bad": ("24", _ALARM_CURVE),
    "curve_all": ("33", _ALARM_CURVE),
    "curve_from": ("2008", _ALARM_CURVE),
    "curve_to": ("2021", _ALARM_CURVE),
    "curve_before": ("两周", _ALARM_CURVE),
    "curve_gain": ("1.7", _GATES),
    "curve_others": ("40", _GATES),
    "curve_lost": ("1.9", _GATES),
    "dollar_bad": ("24", _ALARM_DOLLAR),
    "dollar_all": ("28", _ALARM_DOLLAR),
    "tries": ("10", _RUN),
    "dsr": ("0.71", _RUN),
    "dsr_line": ("0.95", _RUN),
    "days_have": ("4921", _RUN),
    "days_need": ("10732", _RUN),
    "later_ratio": ("0.48", _RUN),
    "later_line": ("0.5", _RUN),
    "later_sharpe": ("0.25", _BATTERY),
    "later_from": ("2013 年 6 月", _BATTERY),
    "slippage": ("5", _MANIFEST),
    "capital": (
        "10 万美元",
        "alpha_research/research/strategies/base_book_v1/reread/reread.md",
    ),
}
S = {name: value for name, (value, _) in SOURCES.items()}
#: one line takes the VIX storm table off the page
SHOW_VIX_STORMS = True
ORDER = ("M-010", "M-001", "M-020", "M-002")

#: the six parts and the two other bars: key -> (name, colour). One colour each through the whole page.
PARTS = {
    "equity": ("股票", SLEEVES["equity"][1]),
    "rates": ("国债", SLEEVES["rates"][1]),
    "inflation": ("抗通胀国债", SLEEVES["inflation"][1]),
    "credit": ("信用债", SLEEVES["credit"][1]),
    "commodity": ("商品", SLEEVES["commodity"][1]),
    "cash": ("现金基金", SLEEVES["cash"][1]),
    "cost": ("交易成本", "#4a4f57"),
    "whole": ("整股成交和纸面的差别", "#d3d8de"),
}
NAMES = {
    "M-010": "旧底仓",
    "M-002": "标普 500 买入持有（只作参照）",
    "M-001": "60/40 股债",
    "M-020": "风险平价核心（旧底仓四个开关全关，G120）",
}
#: causes, from episodes.md and nothing else: (first day, last day of the loss there, words without numbers)
CAUSES = [
    (
        "2020-03-09",
        "2020-03-18",
        "那几天大家卖东西是为了换现金，公司债、抗通胀国债、新兴市场债这些平时稳的东西一起被卖。账里偏偏在这几样上放得多，因为之前它们看起来很稳。",
    ),
    (
        "2013-05-03",
        "2013-06-24",
        "开头是美联储说可能少买债券，利率一下子往上，新兴市场债、长期国债、抗通胀国债和黄金一起跌。这不是恐慌，是利率变了。",
    ),
    (
        "2006-05-11",
        "2006-06-14",
        "借钱买商品和新兴市场的人在撤退，黄金跌得最狠；那时商品这一块只有黄金一只基金。",
    ),
    (
        "2018-01-29",
        "2018-02-08",
        "涨了很久的股市突然回头，押股市会一直平静的钱被迫平仓，债券也没有帮忙。账里当时股票拿得多。",
    ),
    (
        "2010-11-05",
        "2010-11-16",
        "美联储宣布第二轮买债以后，利率反而上升，手里的基金一起跌。",
    ),
    (
        "2019-09-05",
        "2019-09-13",
        "夏天债券涨了很多，几天里倒回去；账里正好压在刚涨过的东西上。",
    ),
    (
        "2024-09-30",
        "2024-11-15",
        "美联储第一次降息以后，长期利率反而上升；那时账里还借了一点钱。",
    ),
    (
        "2008-09-15",
        "2008-10-31",
        "雷曼倒闭以后，也是换现金的卖法，只是那时账里很大一部分已经是现金。",
    ),
]


#: the short names of the four books, in the order of ORDER
HEADS = ["旧底仓", "60/40", "不加开关的账", "标普 500（只作参照）"]
FIVE = ("equity", "rates", "inflation", "credit", "commodity")
#: what 60/40 puts in stocks, by its definition
STOCKS_IN_6040 = 0.6


def esc(s: str) -> str:
    return html.escape(s, quote=False)


def pc(x: float, d: int = 1) -> str:
    return f"{100 * x:.{d}f}%"


def pt(x: float, d: int = 1) -> str:
    """A hundredth as a signed number for a table; what rounds to zero has no sign."""
    said = f"{100 * x:+.{d}f}"
    return said if float(said) else said[1:]


def sg(x: float, d: int = 1) -> str:
    """Signed per cent."""
    return pt(x, d) + "%"


def pts(x: float, d: int = 1) -> str:
    return pt(x, d) + " 个点"


def size(x: float, d: int = 1) -> str:
    """Points without a sign, for a sentence whose verb already says more or less."""
    return f"{abs(100 * x):.{d}f} 个点"


def nm(x: float, d: int = 2) -> str:
    return f"{x:.{d}f}"


def reach_half(by_part: dict, whole: float) -> tuple:
    """The fewest parts, largest loss first, that together make at least half of the loss ``whole``, and their share."""
    picked, total = [], 0.0
    for part in sorted(by_part, key=by_part.get):
        picked.append(part)
        total += by_part[part]
        if total <= whole / 2:
            return picked, total / whole
    raise ValueError("the parts do not add up to the loss")


def cn_day(text: str) -> str:
    y, m, d = text.split("-")
    return f"{y} 年 {int(m)} 月 {int(d)} 日"


def cn_month(text: str) -> str:
    y, m = text.split("-")[:2]
    return f"{y} 年 {int(m)} 月"


def span(first: str, last: str) -> str:
    """Two dates: on a phone the line may break between them, never inside one."""
    return f"<span class='nb'>{first} 到</span> <span class='nb'>{last}</span>"


def one_line(words: str) -> str:
    """A short column head that never breaks: above a narrow column a phone would stand it on end."""
    return f"<span class='nb'>{words}</span>"


def two_lines(first: str, second: str) -> str:
    """A column head that breaks between its two words on a phone, and not inside one."""
    return f"<span class='nb'>{first}</span><span class='nb'>{second}</span>"


YEARLY_HEAD = two_lines("平均", "每年")


def table(head, rows, cap: str = "", also: str = "") -> str:
    """``also``: "wide" tells a phone reader that more columns stand to the right, "short" lets column one
    shrink, "wraps" lets every cell break between two numbers."""
    top = "".join(f"<th>{h}</th>" for h in head)
    body = "".join(
        "<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows
    )
    said = f"<p class='cap'>{cap}</p>" if cap else ""
    return f"{said}<div class='tw{' ' + also if also else ''}'><table><thead><tr>{top}</tr></thead><tbody>{body}</tbody></table></div>"


def two(how: str, means: str) -> str:
    return (
        f"<p class='how'><b>怎么看</b>　{how}</p><p class='means'><b>说明什么</b>　{means}</p>"
    )


class Page:
    def __init__(self, n: dict, daily: pd.DataFrame, hb) -> None:
        self.n, self.d, self.hb = n, daily, hb
        self.b = n["books"]
        self.at10 = {k: hb.excess_of(daily, k) * self.b[k]["k"] for k in hb.BOOKS}
        self.figures = 0
        self.tables = 0

    def stamp(self, plain: bool = False) -> str:
        """What kind of number, made when, data to when; ``plain`` for a caption that takes no markup."""
        kind = "重读存好的结果和价格，不是新回测。"
        made, last = f"{self.n['made_on']} 做，", f"数据到 {self.n['last']}。"
        if plain:
            return kind + made + last
        return f"{kind}<span class='nb'>{made}</span><span class='nb'>{last}</span>"

    def tab(self) -> str:
        """The next table number, in the order of the page."""
        self.tables += 1
        return f"表 {self.tables}"

    def chart(self, title: str, fig: go.Figure, how: str, means: str, height: int) -> str:  # fmt: skip
        self.figures += 1
        fig.update_layout(
            template="plotly_white",
            height=height,
            font=dict(family=page_look.FONT, size=13, color=page_look.INK),
            margin=dict(l=8, r=10, t=10, b=8),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        fig.update_xaxes(automargin=True)
        fig.update_yaxes(automargin=True)
        div = fig.to_html(
            full_html=False,
            include_plotlyjs=False,
            div_id=f"g{self.figures}",
            config={
                "displaylogo": False,
                "responsive": True,
                "displayModeBar": False,
                "showSendToCloud": False,
            },
        )
        return (
            f"<figure><figcaption><b>{title}</b><span class='small'>{self.stamp()}</span></figcaption>{div}"
            f"{two(how, means)}</figure>"
        )

    # -- 1 ---------------------------------------------------------------------------------------------------------

    def first(self) -> str:
        n, b = self.n, self.b
        ours, mix = b["M-010"], b["M-001"]
        hb = self.hb
        gap = n["sure"]["minus_M-001"]
        hb.claim(abs(gap["mean"]) < gap["line"], "和 60/40 的差别分不清是不是运气")
        hb.claim(mix["sharpe"] > ours["sharpe"], "夏普比 60/40 低一点")
        hb.claim(ours["depth"] > mix["depth"], "最深的跌比 60/40 浅")
        crashes = n["crashes"]
        less = sum(c["M-010"] > c["M-001"] for c in crashes)
        hb.claim(less > len(crashes) / 2, "股市大跌时多数次它亏得比 60/40 少")
        start, whole_fall = self.cut_said()
        hb.claim(
            whole_fall["M-010"] - whole_fall["M-020"]
            > 0.7 * (whole_fall["M-010"] - whole_fall["M-001"]),
            "大跌里比 60/40 少亏的，大半是走势开关给的",
        )
        both, other = n["months"]["M-010"]["both_down"], n["other_months"]
        hb.claim(both["mean"] < 0 < other["mean"], "股和债一起跌的月份它亏钱")
        hb.claim(both["lost"] > 0.75 * both["months"], "这种月份大多数都亏")
        hb.claim(all(n["month_parts"]["both_down"][g] < 0 for g in FIVE), "这种月份五块都亏")
        hb.claim(ours["after"] < ours["before"], "后一半比前一半差")
        fast = n["falls"][0]
        hb.claim(fast["sessions_down"] < 15, "最深的一次是急跌")
        hb.claim(fast["depth"] < 1.5 * fast["M-001"] < 0, "那几天它跌得比 60/40 深得多")
        turned, quick = self.just_changed(fast), self.quickest()
        round_it = self.whole_of(fast)
        hb.claim(turned["after"]["equity"] < 0.05, "那次月初调完仓，股票几乎清掉了")
        hb.claim(
            set(sorted(FIVE, key=fast["by_part"].get)[:2]) == {"credit", "inflation"},
            "那次主要亏在信用债和抗通胀国债上",
        )
        mix_both = n["months"]["M-001"]["both_down"]
        rows = [
            [
                f"<b>{key} {head}</b>" if key == "M-010" else f"{key} {head}",
                pc(b[key]["mean"]),
                pc(b[key]["depth"]),
                nm(b[key]["sharpe"]),
                pc(b[key]["after"]),
            ]
            for key, head in zip(ORDER, HEADS)
        ]
        need = n["need"]
        left, left_sharpe = self.after_loan()
        least, least_sharpe = self.after_loan(short=True)
        hb.claim(least < left < ours["mean"] < mix["mean"], "算上利差，它离 60/40 更远")
        hb.claim(
            need["with_short"]["share_above"] > need["share_above"], "算上 SHY，超过上限的日子更多"
        )
        whole = [y["book"] for y in n["years"] if not y["part_year"]]
        within = sum(abs(v - ours["mean"]) <= n["params"]["target_vol"] for v in whole)
        since = n["params"]["after_from"]
        cards = "\n".join(
            f"<div class='stat'><span>{label}</span><b>{value}</b><span>{beside}</span></div>"
            for label, value, beside in (
                ("平均每年比现金多赚", pc(ours["mean"]), f"60/40 是 {pc(mix['mean'])}"),
                ("夏普：冒一份风险赚多少", nm(ours["sharpe"]), f"60/40 是 {nm(mix['sharpe'])}"),
                ("最深跌过", pc(ours["depth"]), f"60/40 是 {pc(mix['depth'])}"),
                (
                    "股票和国债一起跌的月份",
                    f"{both['lost']} / {both['months']}",
                    f"{both['months']} 个月亏了 {both['lost']} 个，60/40 亏了 {mix_both['lost']} 个",
                ),
            )
        )
        return f"""<h2 id="s1">1. 先说结论</h2>
<p class="lead">在回测里旧底仓赚到了钱，最深的跌也比 60/40 浅一些；可是同样颠簸的时候，看不出它比 60/40 赚得多。它最怕两样：来得很急的大跌，和股票、国债一起跌的月份。</p>
<div class="stats">{cards}</div>
<ol class="say">
<li>它是一本分五块的账：股票、国债、抗通胀国债、信用债、商品，每月调一次。走势往下的不拿，往上的按强弱拿一部分。</li>
<li>同样 10% 波动，它平均每年比现金多赚 {pc(ours['mean'])}，夏普 {nm(ours['sharpe'])}；60/40 是 {pc(mix['mean'])} 和 {nm(mix['sharpe'])}。这点差别分不清是不是运气。我们自己定的过关线，它还有两道没过，也碰了一条该停用的线（第 11 节）。</li>
<li>股市的 {len(crashes)} 次大跌里，有 {less} 次它亏得比 60/40 少。主要靠走势开关：{len(crashes)} 次加起来，它亏 {size(whole_fall['M-010'], 0)}，同样五块、不加开关的账亏 {size(whole_fall['M-020'], 0)}，60/40 亏 {size(whole_fall['M-001'], 0)}。这个好处来得慢：头 {n['params']['early_sessions']} 个交易日两本账亏得差不多（{size(start['M-010'], 0)}对 {size(start['M-001'], 0)}），过后才拉开。</li>
<li>急跌它躲不开。它自己最深的一次，{fast['sessions_down']} 个交易日跌了 {pc(-fast['depth'])}（{cn_month(fast['low'])}），同样那几天 60/40 跌 {pc(-fast['M-001'])}：月初刚调过仓，股票几乎清掉了，亏在信用债和抗通胀国债上。不过那次大跌从头算到尾，它还是亏得比 60/40 少（{pc(-round_it['M-010'])} 对 {pc(-round_it['M-001'])}）：前面它还在赚，最后几天又弹了回来。{len(crashes)} 次大跌里唯一一次它亏得比 60/40 多，是最短的那次（{cn_month(quick['start'])}开始，{quick['sessions']} 个交易日）。</li>
<li>股票和国债一起跌的月份有 {both['months']} 个，它亏了 {both['lost']} 个；加起来五块都亏，抗通胀国债和商品也没顶住。头一个月它拿得和平时一样多，要到月底才减（第 9 节有日历）。</li>
<li>要放大到 10% 波动得借钱，平均至少借本金的 {pc(need['borrowed_mean'], 0)}。算上借钱的利差，每年最多剩 {pc(left)}，夏普最多 {nm(left_sharpe)}（买短期国债 SHY 的钱也算借的，就是 {pc(least)} 和 {nm(least_sharpe)}）；而且至少有 {pc(need['share_above'], 0)} 的日子要超过我们自己 {n['params']['gross_cap']} 倍的上限（第 10 节）。</li>
</ol>
<p><b>两个词。</b>10% 波动：按常见的算法，大约三年里有两年，收益落在平均数上下 10 个点以内（这本账 {len(whole)} 个整年里有 {within} 年落在里面）。夏普：每冒一份风险赚多少。本页的夏普都先扣掉现金利息。所有的账都放大或缩小到同样 10% 波动再比：冒的风险一样，才比得出谁好。</p>
{table(["账", YEARLY_HEAD, "最深跌", "夏普", f"<span class='nb'>{since}</span><br>以后"], rows, self.tab() + "　同样 10% 波动、同样的日子，都是比现金多赚的部分。比好坏只看夏普。" + self.stamp())}
<p class="small">“平均每年”是每天的平均乘 252，只加不滚利，所以各块能加起来；旧底仓滚利算是每年 {pc(ours['cagr'])}。“最深跌”是高点到低点。最后一列是 {since} 以后的平均每年：当年的正式复核从这天开始分段看成绩，不是本页挑的日子；旧底仓从每年 {pc(ours['before'])} 降到 {pc(ours['after'])}。</p>"""

    def cut_said(self) -> tuple:
        """The falls of the stock market added up: the first month of each, and all of each, for three books."""
        cut, hb = self.n["crash_cut"], self.hb
        start = {key: cut[key]["early"] for key in ("M-010", "M-001", "M-020")}
        whole = {key: start[key] + cut[key]["later"] for key in start}
        hb.claim(start["M-010"] < start["M-001"] < 0, "大跌的头一个月，它没有比 60/40 少亏")
        hb.claim(
            cut["M-010"]["after"] < 0.8 * start["M-010"] < 0,
            "头一个月亏的，大半是调过仓以后才亏的",
        )
        hb.claim(
            cut["M-010"]["later"] > 0 > cut["M-001"]["later"], "一个月以后它赚而 60/40 还在亏"
        )
        hb.claim(self.n["crash_lines"]["widest"] < 0.10, "头一个月里线画在哪天，两本账都差不多")
        return start, whole

    def quickest(self) -> dict:
        """The one fall of the stock market in which the old book lost more than 60/40: also the shortest of them all."""
        crashes, hb = self.n["crashes"], self.hb
        worse = [c for c in crashes if c["M-010"] < c["M-001"]]
        hb.claim(len(worse) == 1, "只有一次大跌它亏得比 60/40 多")
        hb.claim(
            worse[0]["sessions"] == min(c["sessions"] for c in crashes), "那次是最短的一次"
        )
        return worse[0]

    def around(self, fall: dict) -> dict:
        """The fall of the stock market in which this fall of the book lies."""
        for c in self.n["crashes"]:
            if c["start"] <= fall["peak"] and fall["low"] <= c["end"]:
                return c
        raise ValueError("no fall of the stock market around this one")

    def just_changed(self, fall: dict) -> dict:
        """The first rebalance inside the fall of stocks around ``fall``: its day, and the holdings before and after it."""
        turn = self.around(fall)["held_change"]
        self.hb.claim(turn["day"] < fall["peak"], "那次调仓在它自己的高点以前")
        return turn

    def whole_of(self, fall: dict) -> dict:
        """The fall of stocks around ``fall``, from end to end; guards what is said of the days before and after it."""
        c, ours, hb = self.around(fall), self.at10["M-010"], self.hb
        before = ours[(ours.index > c["start"]) & (ours.index <= fall["peak"])]
        after = ours[(ours.index > fall["low"]) & (ours.index <= c["end"])]
        hb.claim((1 + before).prod() > 1, "那次大跌的前面一段它还在赚")
        hb.claim(0 < len(after) < 6 and (1 + after).prod() > 1.05, "最后几天它弹了回来")
        hb.claim(0 > c["M-010"] > c["M-001"], "那次大跌从头算到尾，它亏得比 60/40 少")
        return c

    # -- 2 ---------------------------------------------------------------------------------------------------------

    def same_risk(self) -> str:
        n, hb, d = self.n, self.hb, self.d
        specs = {
            "M-010": BookSpec(
                "M-010 旧底仓：风险平价＋趋势门控",
                "五块按风险配平，再按走势打折；只许买整股",
                ORANGE,
                main=True,
                holds="股票、国债、抗通胀国债、信用债、商品基金，闲钱放短期国库券基金",
                differs="主账",
            ),
            "M-001": BookSpec(
                "M-001 60/40 股债（SPY 60% + IEF 40%）",
                "一直按六成股票、四成七到十年国债算",
                "#1f2937",
                dash="dash",
                holds="SPY、IEF",
                differs="没有通胀、商品和走势开关",
            ),
            "M-020": BookSpec(
                "M-020 风险平价核心（旧底仓四个开关全关，G120）",
                "同样五块，不加走势开关",
                BLUE,
                dash="dot",
                holds="同旧底仓",
                differs="只差走势开关",
            ),
            "M-002": BookSpec(
                "M-002 SPY 买入持有（标普 500）",
                "只拿标普 500 基金，不调仓",
                "#8c8c8c",
                holds="SPY",
                differs="只有股票，只作参照",
            ),
        }
        returns = pd.DataFrame({k: d[hb.BOOKS[k]] for k in specs})
        weights = d[[c for c in d.columns if c.startswith("w_")]] * 100
        weights.columns = [c[2:] for c in weights.columns]
        label = self.tab()
        # 60/40 is held in the same parts every day without a charge, as on every page: said where the costs are named
        charged = f"买卖收 IBKR 阶梯佣金加每边 {S['slippage']} 个基点，60/40 每天拉回六四的小买卖没收（见下面小字）"
        frag = book_chart(
            returns,
            specs,
            holdings=weights,
            holdings_book="M-010",
            cash=d["rf"],
            marks=[(n["params"]["after_from"], n["params"]["after_from"])],
            element_id="bc1",
            fig_label="图 1",
            table_label=label,
            caption="同样 10% 波动。" + self.stamp(plain=True),
        )
        line = rival_line(
            self.at10["M-010"],
            self.at10["M-001"],
            who="M-001 60/40 股债（SPY 60%、IEF 40%）",
            why="最常见、谁都能照着做的简单组合",
            cost=charged,
            rival_cost=charged,
            cash="3 个月国库券利息",
            rival_cash="3 个月国库券利息",
        )
        ours, mix = self.b["M-010"], self.b["M-001"]
        paper, monthly = n["paper"], n["other_way"]["monthly"]
        fee = monthly["moved"] * float(S["slippage"]) / 1e4 * mix["k"]
        hb.claim(
            paper["sharpe"] < ours["sharpe"] < mix["sharpe"], "纸面账算，它比 60/40 差得再多一点"
        )
        since = n["params"]["after_from"]
        means = (
            f"同样 10% 波动，扣掉现金利息，1 元从 {n['first']} 到 {n['last']}，旧底仓长成 {nm(ours['grew'])} 元，60/40 长成 {nm(mix['grew'])} 元。"
            f"{cn_month(since)}底以前旧底仓跑在前面（平均每年 {pc(ours['before'])} 对 {pc(mix['before'])}），以后落在后面（{pc(ours['after'])} 对 {pc(mix['after'])}）。整段平均数的差别，比运气能造出来的小。"
            "图里持仓的“利率债”就是国债，“通胀挂钩”就是抗通胀国债。"
        )
        hb.claim(
            abs(n["sure"]["minus_M-001"]["mean"]) < n["sure"]["minus_M-001"]["line"],
            "差别比运气能造出来的小",
        )
        hb.claim(
            ours["before"] > mix["before"] and ours["after"] < mix["after"],
            "以前跑在前面，以后落在后面",
        )
        hb.claim(
            100 * ours["depth"] < -float(S["tier_half"].rstrip("%")),
            "放大到 10% 波动，减半那一档会碰到",
        )
        return f"""<h2 id="s2">2. 一样颠簸的时候，谁赚得多</h2>{frag}
{two("上面是每一块钱长成多少，中间是从高点跌了多少，下面是旧底仓每天拿着什么。可以换起始日期；默认四本账都放大到一年 10% 波动。手机上，" + label + " 往左滑还有几列。", means)}
<p>{esc(line)}</p>
<p>四本都是模拟，没有一本真的交易过。旧底仓只许买整股，另外三本许买零头（下面叫纸面账）。旧底仓自己也用纸面账算，夏普是 {nm(paper['sharpe'])}，不是 {nm(ours['sharpe'])}：同一把尺子下，它比 60/40 差得再多一点。还有一处也偏着旧底仓：它试过 {S['tries']} 次才定下来，60/40 是现成的。</p>
<p>要不要两本一起拿？它们每个月的涨跌，相关是 {nm(n['corr_months'])}（1 是完全一起动，0 是互不相干）。拿在一起会不会更稳，这一页没有算。</p>
<p class="small">“不加开关的账”和旧底仓只差走势开关。图里它叫“旧底仓四个开关全关”，那是当初做它的那次研究（G120）的叫法；旧底仓里真起过作用的，只有走势这一个。</p>
<p class="small">旧底仓另外还有两档回撤保护：从高点跌 {S['tier_half']} 就减半，跌 {S['tier_flat']} 就清仓。按原样的大小，碰到这两档的日子{S['tier_days']}，最深只跌过 {S['own_depth']}。放大到 10% 波动就不同了：它最深跌 {pc(-ours['depth'])}，减半那一档会碰到。这一页按 10% 波动算的成绩，没有算这一条。</p>
<p class="small">这里的 60/40 每天都按六四算，和别的页面同一个算法，拉回六四的小买卖没有收费。真要照着做，一个月拉回一次就够：夏普是 {nm(monthly['sharpe'])}，最深跌 {pc(-monthly['depth'])}；那点买卖一年是本金的 {pc(monthly['moved'], 0)}，每边 {S['slippage']} 个基点，一年只花 {size(fee, 2)}。</p>""" + books_table(
            specs, self.tab()
        )

    # -- 3 ---------------------------------------------------------------------------------------------------------

    def what_it_holds(self) -> str:
        n = self.n
        held = n["held"]
        intro = f"""<p>它手里有五块：股票、国债、抗通胀国债、信用债、商品，一共 {held['funds']} 只基金，闲钱放短期国库券。每个月调一次。</p>
<p>怎么配：不是每块放一样多的钱，而是想让每块冒一样大的风险。国债一天动得少，就多放一点；商品动得多，就少放一点。</p>
<p>不过有一条规矩：一只基金最多占 {S['cap']}。这条规矩一卡，几块冒的风险就不一样大了：不加任何开关的那本账里，股票占 {S['risk_equity']}，信用债 {S['risk_credit']}，商品 {S['risk_commodity']}，抗通胀国债 {S['risk_inflation']}，国债只有 {S['risk_rates']}。</p>
<p>另外有一个“走势开关”，其实更像调光的旋钮。哪只基金自己的走势往下，就一点不拿；往上的，按走势强弱拿一部分。平均下来，每只基金只拿到按风险配好的那份的 {S['gate']}（一只基金算一票，不是按钱算），空出来的钱放进短期国库券。</p>"""
        keys = ["equity", "rates", "inflation", "credit", "commodity", "cash"]
        funds = self.hb.GROUPS
        labels = [PARTS[g][0] for g in keys]
        fig = go.Figure(
            go.Bar(
                y=labels,
                x=[100 * held[g] for g in keys],
                orientation="h",
                marker_color=[PARTS[g][1] for g in keys],
                text=[pc(held[g]) for g in keys],
                textposition="outside",
                cliponaxis=False,
                hovertemplate="%{y}：平均 %{x:.1f}%<extra></extra>",
            )
        )
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(title="平均占本金的百分比（原样，没有放大）", range=[0, 125 * max(held[g] for g in keys)])  # fmt: skip
        names = "；".join(f"{PARTS[g][0]} {' '.join(funds[g])}" for g in keys)
        d, hb = self.d, self.hb
        hb.claim(
            max(keys[:-1], key=lambda g: held[g]) == "rates"
            and d["w_SHY"].mean() > held["rates"] / 2,
            "五块里占钱最多的是国债，大半是 SHY",
        )
        parked = d[[f"w_{fund}" for fund in funds["cash"]]].sum(axis=1)
        since = parked.index[parked > 0][0]
        total = d[[f"w_{fund}" for g in keys for fund in funds[g]]].sum(axis=1)
        hb.claim(
            total[total.index < since].mean() < 0.9 < 0.99 < total[since:].mean(),
            "用现金基金以前加起来不到一百，以后差不多正好一百",
        )
        means = f"五块里平均占钱最多的是国债，可是大半是一到三年的短期国债 SHY，几乎不动。五块加现金基金平均共 {pc(held['gross'])}：{cn_month(str(since.date()))}以前还没有用现金基金，闲钱直接记成现金，所以平均不到一百。最多时 {pc(held['gross_max'])}，超过一百的部分是借的钱。占钱多不等于冒的风险多。"
        return f'<h2 id="s3">3. 它买什么，怎么配</h2>{intro}' + self.chart(
            "图 2　平均持仓，按块", fig, f"横条是整段时间每天占本金多少的平均。基金：{names}。", means, 300
        )

    # -- 4 ---------------------------------------------------------------------------------------------------------

    def cards(self) -> str:
        n, hb = self.n, self.hb
        parts, sure = n["parts"], n["sure"]["minus_M-020"]
        hb.claim(abs(sure["mean"]) < sure["line"], "开关加的那部分分不清是不是运气")
        hb.claim(sure["mean"] > 0 and n["paper"]["minus_M-020"] > 0, "这本账平均比不加开关的那本多")
        gain = n["switch_years"]
        hb.claim(gain["rest"] < 0 < gain["best"], "开关多赚的全在最好的两年")
        five = sum(parts[g] for g in FIVE)
        unsure = parts["inflation"] + parts["commodity"]
        hb.claim(0.4 * five < unsure < 0.5 * five, "两块说不清的，占五块的将近一半")
        texts = [
            (
                "equity",
                "股票",
                True,
                "受不了大跌的人。衰退来的时候股价先跌，偏偏那时候工作也不稳；愿意在那时还拿着的人，平时多拿一份补偿。",
                f"全世界的股票在衰退里一起跌，分散不掉，所以总得有人被补偿。{S['eq_countries']} 个国家、{S['eq_from']} 到 {S['eq_to']} 年，一年比国库券多 {S['eq_prem']} 个百分点，夏普 {S['eq_sharpe']}。",
                "衰退和恐慌。",
            ),
            (
                "rates",
                "国债",
                True,
                "政府。把钱借出去十年，中间利率可能上升，要一点补偿。",
                f"衰退时大家抢着买它，它像保险，保险不会倒贴很多钱，所以这份钱不大：同一批国家一年只多 {S['bond_prem']} 个百分点，夏普 {S['bond_sharpe']}。",
                f"通胀起来、央行加息。{S['bond_from']} 到 {S['bond_to']} 年，它一年比现金还少 {S['bond_bad']}。",
            ),
            (
                "inflation",
                "抗通胀国债",
                False,
                "说不清。买它的人是在买通胀保护，买保险的人不该指望别人付他钱。剩下那份是利率的钱，国债已经在赚了。",
                f"它每周的涨跌，{S['tip_share']} 跟着七到十年国债走。没有找到两份独立的研究支持它。",
                f"扣掉通胀以后的利率上升。复盘过的 {S['episodes']} 段下跌里，按单只基金比，有 {S['tip_largest']} 段是它亏得最多。",
            ),
            (
                "credit",
                "信用债",
                True,
                "借钱的公司和新兴市场国家。它们可能还不上，所以利息要高一点。",
                f"违约都挤在衰退里，躲不开。美国公司债 {S['cr_from']} 到 {S['cr_to']} 年，比同样年限的国债一年多 {S['cr_prem']}，夏普 {S['cr_sharpe']}；可是 {S['ig_from']} 到 {S['ig_to']} 年，信用好的公司债只多 {S['ig_low']} 到 {S['ig_high']}。新兴市场债的研究一正一反：一份说一年多 {S['emb_for']} 个百分点，一份说 {S['emb_from']} 到 {S['emb_to']} 年差不多是零。",
                "衰退、钱紧的时候，它跟着股票一起跌。",
            ),
            (
                "commodity",
                "商品",
                False,
                f"书上说是生产商，他们提前卖出去锁住价格，接手的人拿补偿。可是这份钱是给同时拿着几十种期货、每月补平的人的；这本账拿的是六只基金，{S['metals_from']}六只齐了以后，金银平均占这一块的 {S['metals_share']}（按风险配平时，还没过走势开关），金银是实物，拿不到这份钱。",
                f"单个商品平均一年比现金还少 {S['single_commodity']}。拿它的理由是通胀突然起来的时候，它可能是唯一会涨的一块。",
                "需求塌下来。",
            ),
        ]
        cards = []
        for key, name, backed, who, why, stops in texts:
            cards.append(
                self.card(
                    name,
                    PARTS[key][1],
                    backed,
                    who,
                    why,
                    stops,
                    f"这一块平均每年给这本账 {pts(parts[key])}（同样 10% 波动）。",
                )
            )
        cards.append(
            self.card(
                "走势开关",
                BLUE,
                False,
                "反应慢的人。消息一点点传开，大机构按规矩慢慢调仓，涨跌会延续一阵。",
                f"有两份研究找到了走势的钱：{S['trend_from']} 年以来的期货（t 约 {S['trend_t']}，很难用运气解释），{S['bond_from']} 到 {S['bond_to']} 年的国债（夏普 {S['trend_bond']}）。可是它们跌了会卖空，这个开关只会少拿，不是同一件事。另一份看 {S['trend_markets']} 个市场，走势比一直拿着一个月只多 {S['trend_gain']}，分不清是不是运气。我们自己在同样这些基金上试过{S['own_trend_tries']}次走势，一年多 {S['own_trend_low']} 到 {S['own_trend_high']}，{S['own_trend_tries']}次都没有过线。",
                "急跌：它一个月才看一次，几天里就跌完的，它赶不上（第 9 节）。急跌之后马上反弹，它又回来得晚。",
                f"这本账比不加走势开关的那本平均每年多 {size(sure['mean'])}（同样 10% 波动），90% 范围 {pts(sure['low'])} 到 {pts(sure['high'])}，分不清是不是运气。多出来的全在 {gain['years'][0]} 和 {gain['years'][1]} 两年（{pts(gain['best'], 0)}），其余年份合起来 {pts(gain['rest'], 0)}。两本都用纸面账算，是一年多 {size(n['paper']['minus_M-020'])}。",
            )
        )
        return f"""<h2 id="s4">4. 每一块：谁付钱，为什么一直有，什么时候停</h2>
<div class="cards">{''.join(cards)}</div>
<p>加起来看：五块一年给 {pts(five)}，交易成本 {pts(parts['cost'])}，闲钱（现金基金）{pts(parts['cash'])}，整股差别 {pts(parts['whole'])}，合起来就是这本账的 {pts(self.b['M-010']['mean'])}。抗通胀国债和商品这两块“说不清”的，给了五块里的 {size(unsure)}，将近一半。</p>
<p class="small">“有据可查”是至少有两份独立的研究支持它、看的是同一件事；“说不清”是没有达到这一条。我们的证据清单里，走势算有据可查；这里改成说不清，因为那两份研究会卖空，这个开关不会。研究的数字是它们各自样本里的，不是这本账的。</p>"""

    def card(self, name, colour, backed, who, why, stops, ours) -> str:
        mark = "有据可查" if backed else "说不清"
        return (
            f'<div class="card" style="border-top-color:{colour}"><h3>{name}<span class="mark{"" if backed else " no"}">{mark}</span></h3>'
            f"<p><i>谁付钱</i>{who}</p><p><i>为什么一直有</i>{why}</p><p><i>什么时候停</i>{stops}</p><p class='ours'>{ours}</p></div>"
        )

    # -- 5 ---------------------------------------------------------------------------------------------------------

    def by_year(self) -> str:
        n = self.n
        rows = n["years"]
        years = [f"{r['year']}{'*' if r['part_year'] else ''}" for r in rows]
        fig = go.Figure()
        for key, (name, colour) in PARTS.items():
            fig.add_trace(
                go.Bar(
                    x=years,
                    y=[100 * r[key] for r in rows],
                    name=name,
                    marker_color=colour,
                    hovertemplate="%{x} " + name + "：%{y:+.1f} 个点<extra></extra>",
                )
            )
        fig.add_trace(
            go.Scatter(
                x=years,
                y=[100 * r["book"] for r in rows],
                name="整本账",
                mode="markers",
                marker=dict(color=page_look.INK, size=9, symbol="circle"),
                hovertemplate="%{x} 整本：%{y:+.1f} 个点<extra></extra>",
            )
        )
        fig.update_layout(barmode="relative", legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0))  # fmt: skip
        fig.update_yaxes(title="个点")
        whole = [r for r in rows if not r["part_year"]]
        worst = min(whole, key=lambda r: r["book"])
        best = max(whole, key=lambda r: r["book"])
        lost = sum(r["book"] < 0 for r in whole)
        means = f"整年里最好是 {best['year']} 年（{pts(best['book'])}），最差是 {worst['year']} 年（{pts(worst['book'])}）；{len(whole)} 个整年里有 {lost} 年亏钱。"
        cols = list(PARTS) + ["book", "m001", "m002"]
        head = ["年"] + [PARTS[c][0] for c in PARTS] + ["整本账", "60/40", "标普 500（只作参照）"]
        body = [[label] + [pt(r[c]) for c in cols] for label, r in zip(years, rows)]
        return (
            '<h2 id="s5">5. 每一块每年赚了多少</h2>'
            + self.chart(
                "图 3　每年每一块赚多少（同样 10% 波动，超过现金的部分）",
                fig,
                "每根柱子是一年，颜色是哪一块，往上是赚、往下是亏；黑点是整本账。带 * 的年份不满一年。",
                means,
                460,
            )
            + self.without_best()
            + table(
                head,
                body,
                self.tab()
                + "　每年的个点数（每天加起来）。各块加交易成本和整股差别等于整本账；右边两列是同样 10% 波动的 60/40 和标普（只作参照）。带 * 的年份不满一年。"
                + self.stamp(),
                "wide short",
            )
        )

    def without_best(self) -> str:
        """How much of the result hangs on one year, for the book and for its rival."""
        ours, mix = (self.n["without_best"][key] for key in ("M-010", "M-001"))
        self.hb.claim(0 < ours["mean"] < mix["mean"], "去掉各自最好的一年，它仍然不比 60/40 多")
        own, lead = self.b["M-010"]["mean"], self.n["without_lead"]
        self.hb.claim(ours["mean"] > 0.8 * own, "去掉最好的一年，平均数少不了多少")
        full = self.b["M-001"]["mean"]
        self.hb.claim(
            lead["theirs"] - lead["ours"] > 2 * (full - own) > 0,
            "离 60/40 不远，靠的是一年",
        )
        return (
            f"<p>会不会全靠某一年？各自去掉最好的那一年再算：旧底仓去掉 {ours['year']} 年，平均每年剩 {pc(ours['mean'])}；60/40 去掉 {mix['year']} 年，剩 {pc(mix['mean'])}。这个平均数不是靠一年撑起来的。</p>"
            f"<p>可是它离 60/40 不远，靠的是 {lead['year']} 一年：全部年份算，是 {pc(own)} 对 {pc(full)}；两本账都去掉 {lead['year']} 年，是 {pc(lead['ours'])} 对 {pc(lead['theirs'])}。</p>"
        )

    # -- 6 ---------------------------------------------------------------------------------------------------------

    def cause(self, fall: dict) -> str:
        inside = [
            words for a, b, words in CAUSES if fall["peak"] <= a and b <= fall["low"]
        ]
        if not inside:
            return "" if "legs" in fall else "原因没有查过。"
        said = f"<b>为什么。</b>{inside[0]}（这是以前逐段复盘时的解释，不是本页量出来的。）"
        if "legs" not in fall:
            turn = self.just_changed(fall)
            before, after = turn["before"], turn["after"]
            month = str(pd.Period(turn["day"], "M") - 1)
            k = self.b["M-010"]["k"]
            last = {
                g: float(self.d.loc[month, f"part_{g}"].sum() * k)
                for g in ("inflation", "credit")
            }
            hb = self.hb
            hb.claim(after["equity"] < 0.2 * before["equity"], "那次调仓把股票几乎清掉了")
            hb.claim(after["inflation"] >= before["inflation"], "那次调仓没有减抗通胀国债")
            hb.claim(after["credit"] > 0.6 * before["credit"], "那次调仓只减掉一部分信用债")
            hb.claim(last["inflation"] > 0, "调仓前那个月抗通胀国债还在赚")
            hb.claim(-0.01 < last["credit"] < 0, "调仓前那个月信用债只亏了一点")
            said += (
                f"</p><p><b>刚调过仓，也没躲开。</b>{cn_day(turn['day'])}它才调过仓，几天以后就开始跌。放大到 10% 波动以后算，股票从本金的 {pc(before['equity'], 0)} 减到 {pc(after['equity'], 0)}，"
                f"信用债从 {pc(before['credit'], 0)} 减到 {pc(after['credit'], 0)}，抗通胀国债从 {pc(before['inflation'], 0)} 变成 {pc(after['inflation'], 0)}。走势开关要等走势弱下来才减：前一个月抗通胀国债还在赚（{pts(last['inflation'])}），信用债才亏了一点（{pts(last['credit'])}）。"
            )
        return said

    def pieces(self, fall: dict) -> str:
        """A long fall told in pieces: a small table and what happened in each. Every direction said is guarded."""
        if "legs" not in fall:
            return ""
        legs, ten, hb = fall["legs"], self.n["yield10"], self.hb
        rows = []
        for leg in legs:
            lost = [
                f"{PARTS[g][0]} {pt(leg['by_part'][g])}"
                for g in sorted(PARTS, key=leg["by_part"].get)[:3]
                if leg["by_part"][g] <= -0.01
            ]
            rows.append(
                [
                    span(leg["from"], leg["to"]),
                    sg(leg["M-010"]),
                    sg(leg["M-001"]),
                    pc(leg["held"], 0),
                    "、".join(lost) or "没有一块亏到 1 个点",
                    f"{ten[leg['from']]:.2f}% 到 {ten[leg['to']]:.2f}%",
                ]
            )
        shown = table(
            ["哪一截", "旧底仓", "60/40", "五块占本金", "亏得多的（个点）", "十年期国债利率"],
            rows,
            f"{self.tab()}　把这段跌切成三截，同样 10% 波动（“五块占本金”是原样，没有放大，算上短期国债 SHY；第 9 节不算它）。截点是看着图切的，挑的是账几乎全退到现金、后来又回来的那两次调仓；只为讲清楚，不是规则。"
            + self.stamp(),
            "wide",
        )
        start, middle, end = legs
        hb.claim(start["M-010"] < 0 and end["M-010"] < 0, "头一截和最后一截它都亏")
        hb.claim(ten[end["to"]] > ten[end["from"]], "最后一截利率往上走")
        if fall["peak"] == "2006-05-10":
            hb.claim(middle["M-010"] < middle["M-001"], "中间一截它没跟上 60/40")
            hb.claim(middle["M-001"] > 0, "中间一截 60/40 是赚的")
            three = sorted(FIVE, key=end["by_part"].get)[:3]
            hb.claim(
                set(three) == {"rates", "inflation", "credit"},
                "最后一截亏得最多的是国债、抗通胀国债、信用债",
            )
            first_skip = self.n["params"]["skipped_month_ends"][0]
            hb.claim(first_skip > start["to"][:7], "头一截跌的时候还没有漏过调仓")
            skipped = [
                m
                for m in self.n["params"]["skipped_month_ends"]
                if start["to"][:7] < m < middle["to"][:7]
            ]
            hb.claim(middle["held"] < start["held"], "六月底以后五块占的本金变少了")
            short = self.d["w_SHY"]
            inside = (short.index > middle["from"]) & (short.index <= middle["to"])
            hb.claim(short[inside].mean() > 0.95 * middle["held"], "那时手里几乎全是 SHY")
            words = (
                f"头一截就是上面说的撤退，跌掉 {pc(-start['M-010'])}。中间一截市场在涨，60/40 赚了 {pc(middle['M-001'])}，它没跟上：{cn_month(start['to'])}底调仓以后五块只占本金 {pc(middle['held'], 0)}，几乎全是短期国债 SHY，接着连漏 {len(skipped)} 次月底调仓，就一直停在那里（见下面）。"
                f"最后一截利率往上走，国债、抗通胀国债、信用债一起亏，又跌掉 {pc(-end['M-010'])}。"
            )
        else:
            adds = fall["adds"]
            lost = sum(a["value"] < 0 for a in adds)
            hb.claim(ten[start["to"]] > ten[start["from"]], "头一截利率开始往上走")
            hb.claim(middle["M-001"] < middle["M-010"] < 0, "中间一截它亏得比 60/40 少")
            hb.claim(middle["by_part"]["cash"] < middle["M-010"] / 2, "中间一截多半亏在现金基金")
            hb.claim(end["M-010"] < 0 < end["M-001"], "最后一截它亏而 60/40 赚")
            hb.claim(end["M-010"] < min(start["M-010"], middle["M-010"]), "最后一截亏得最多")
            hb.claim(lost > 0.7 * len(adds), "明显加仓的月份大多当月就亏")
            k = nm(self.b["M-010"]["k"], 0)
            step = f"{100 * self.n['params']['add_step']:.0f}"
            ever = self.n["adds_ever"]
            hb.claim(
                abs(
                    ever["lost"] / ever["months"]
                    - ever["other_lost"] / ever["other_months"]
                )
                < 0.1,
                "整段历史里加仓的月份并不特别差",
            )
            words = (
                f"这不是一次大跌，是两年多一直没挣到钱。头一截利率开始往上走，它小亏 {pc(-start['M-010'])}。中间一截它几乎全退到现金基金里，五块只占 {pc(middle['held'], 0)}，躲开了 60/40 的 {sg(middle['M-001'])}，自己只亏 {pc(-middle['M-010'])}，多半亏在现金基金上：它赚的比当天的国库券利率少一点，放大 {k} 倍就显出来。为什么少，没有单独量过；常见的原因是利率往上走时，基金里拿的还是前些日子的旧利率，再加管理费。"
                f"</p><p>最后一截才是真正丢分的地方：60/40 赚 {pc(end['M-001'])}，它亏 {pc(-end['M-010'])}。走势刚转好它就加仓，加完行情又掉头：明显加仓的月份（五块连 SHY 在内，比上个月多占 {step} 个点以上）有 {len(adds)} 个，{lost} 个当月就亏。市场来回晃的时候，走势开关容易这样：涨过以后才买，跌过以后才卖。"
                f"</p><p>不过放到整段历史看，加仓的月份并不特别差：{ever['months']} 个里亏了 {ever['lost']} 个，别的月份 {ever['other_months']} 个里亏了 {ever['other_lost']} 个。所以这是那一年碰上的，不能当成规律。"
            )
        return f"<p>{words}</p>{shown}"

    def worst(self) -> str:
        n, hb = self.n, self.hb
        out = ['<h2 id="s6">6. 最深的三次跌</h2>']
        out.append(
            "<p>一次是几天的急跌，两次是一年以上的慢磨。这三段是照它自己的高点和低点挑的，所以它在这里总是难看，拿来和 60/40 比不公平；公平的比法在第 7 节。</p>"
        )
        hb.claim(
            [f["calendar_days"] > 365 for f in n["falls"]] == [False, True, True],
            "一次急跌、两次慢磨",
        )
        for number, f in enumerate(n["falls"], 1):
            start, end = pd.Timestamp(f["peak"]), pd.Timestamp(f["shown_to"])
            fig = go.Figure()
            for key, colour, name in (
                ("M-010", ORANGE, "旧底仓"),
                ("M-001", INK_MIX, "60/40"),
                ("M-002", PALE, "标普 500（只作参照）"),
            ):
                x = self.at10[key].loc[start:end].copy()
                x.iloc[0] = 0.0
                level = (1 + x).cumprod()
                fig.add_trace(
                    go.Scatter(
                        x=[str(d.date()) for d in level.index],
                        y=[round(100 * (v - 1), 4) for v in level],
                        name=name,
                        line=dict(color=colour, width=2),
                        hovertemplate="%{x} " + name + "：%{y:+.1f}%<extra></extra>",
                    )
                )
            fig.add_vrect(x0=f["peak"], x1=f["low"], fillcolor=RED, opacity=0.08, line_width=0)  # fmt: skip
            fig.update_layout(legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0))  # fmt: skip
            fig.update_xaxes(tickformat="%Y-%m", hoverformat="%Y-%m-%d")
            if (end - start).days < 365:
                fig.update_xaxes(dtick="M1")  # else two marks of one month
            fig.update_yaxes(title="从高点起涨跌 %")
            keys = list(PARTS)
            bars = self.part_bars(f["by_part"], keys)
            hb.claim(f["depth"] < 0, "这一段是跌")
            held = f["held_peak"]
            holding = "、".join(
                f"{PARTS[g][0]} {pc(v, 0)}" for g, v in held.items() if v >= 0.005
            )
            idle = 1 - sum(held.values())
            if idle >= 0.005:
                holding += f"，还有 {pc(idle, 0)} 是没有买任何基金的现金"
            back = (
                "到数据最后一天还没有回到高点"
                if f["regained"] is None
                else f"{f['regained']} 才回到高点（低点以后又过了 {f['sessions_back']} 个交易日）"
            )
            title = f"第 {number} 深：{span(f['peak'], f['low'])}，跌 {pc(-f['depth'])}"
            out.append(f"<h3>{title}</h3>")
            out.append(
                f"<p>跌了 {f['sessions_down']} 个交易日，{back}。同样这些天，同样 10% 波动：60/40 是 {sg(f['M-001'])}，不加开关的账是 {sg(f['M-020'])}，标普 500（只作参照）是 {sg(f['M-002'])}。</p>"
                f"<p>高点那天手里（原样，占本金）：{holding}；放大到 10% 波动要乘 {nm(self.b['M-010']['k'], 1)}。</p>"
            )
            said = self.cause(f)
            if said:
                out.append(f"<p>{said}</p>")
            out.append(self.pieces(f))
            if f["worst_month"]:
                w = f["worst_month"]
                hb.claim(w["month"] < f["low"][:7], "最差的那个月在低点以前就过完了")
                part = "（只算高点以后的那些天）" if w["after_peak"] else ""
                out.append(
                    f"<p>里面最差的一个月是 {cn_month(w['month'])}{part}，跌 {pc(-w['value'])}。</p>"
                )
            if f["skipped_to_low"]:
                out.append(
                    f"<p>漏调仓的毛病：从高点到低点之间有 {f['skipped_to_low']} 个月底本该调仓而没有调（到回到高点为止一共 {f['skipped_to_regained']} 个），因为新加的基金历史太短，整本账那个月没动。头一截跌的时候还没有漏过；中间没跟上、最后又亏，里面都掺着这个毛病，掺了多少没有人量过。</p>"
                )
            most, share = reach_half(f["by_part"], f["depth"])
            names = "、".join(PARTS[g][0] for g in most)
            out.append(
                self.chart(
                    f"图 {3 + 2 * number - 1}　{title}",
                    fig,
                    "三条线都从高点那天的零开始，同样 10% 波动；红底是从高点到低点。线画到旧底仓回到高点那天。",
                    f"红底结束时旧底仓是 {sg(f['depth'])}，60/40 是 {sg(f['M-001'])}。",
                    300,
                )
            )
            out.append(
                self.chart(
                    f"图 {3 + 2 * number}　同一段：每一块亏了多少",
                    bars,
                    "横条是这一块在这段里让整本账少了几个点，几条加起来正好是整本账的跌幅。",
                    f"主要亏在{names}，合起来占跌幅的 {pc(share, 0)}。"
                    if len(most) < 3
                    else f"没有哪一块特别突出：亏得最多的 {len(most)} 块（{names}）加起来占跌幅的 {pc(share, 0)}。",
                    320,
                )
            )
        return "".join(out)

    def part_bars(self, by_part: dict, keys: list) -> go.Figure:
        """One bar for each part, in points of the book."""
        bars = go.Figure(
            go.Bar(
                y=[PARTS[k][0] for k in keys],
                x=[100 * by_part[k] for k in keys],
                orientation="h",
                marker_color=[PARTS[k][1] for k in keys],
                text=[pt(by_part[k]) for k in keys],
                textposition="outside",
                cliponaxis=False,
                hovertemplate="%{y}：%{x:+.2f} 个点<extra></extra>",
            )
        )
        low_end = 100 * min(by_part[k] for k in keys)
        high_end = 100 * max(max(by_part[k] for k in keys), 0)
        bars.update_xaxes(title="个点", range=[1.5 * low_end, max(1.7 * high_end, -0.45 * low_end)])  # fmt: skip
        bars.update_yaxes(autorange="reversed")
        return bars

    # -- 7 ---------------------------------------------------------------------------------------------------------

    def states(self) -> str:
        return "".join(
            [
                '<h2 id="s7">7. 坏时候：月份、股市大跌、衰退、风暴</h2>',
                self.month_states(),
                self.crash_states(),
                self.recession_states(),
                self.storm_states(),
            ]
        )

    def month_states(self) -> str:
        n, hb = self.n, self.hb
        cells = [
            ("both_up", "股涨、债涨"),
            ("stock_up_bond_down", "股涨、债跌"),
            ("stock_down_bond_up", "股跌、债涨"),
            ("both_down", "股跌、债跌"),
            ("all_three_down", "股、债、美元一起跌"),
        ]
        months = n["months"]
        rows = [
            [
                label,
                months["M-010"][key]["months"],
                months["M-010"][key]["lost"],
                sg(months["M-010"][key]["total"]),
            ]
            + [sg(months[b][key]["mean"]) for b in ORDER]
            for key, label in cells
        ]
        first, last = n["params"]["first_month"], n["params"]["last_month"]
        three = months["M-010"]["all_three_down"]
        both, down_s = (
            months["M-010"]["both_down"],
            months["M-010"]["stock_down_bond_up"],
        )
        hb.claim(down_s["mean"] > both["mean"], "股跌债涨时比股债都跌时好")
        caught = down_s["months"] / (down_s["months"] + both["months"])
        hb.claim(0.45 < caught < 0.55, "股票跌的月份里国债大约一半涨")
        head = [
            "这个月",
            one_line("几个月"),
            two_lines("旧底仓", "亏的月份"),
            two_lines("旧底仓", "加起来"),
        ] + [f"{h} 平均一个月" for h in HEADS]
        return (
            "<h3>按月</h3><p>股指标普 500 基金 SPY，债指七到十年国债基金 IEF，美元指广义美元指数（按公布的日子算），都看那个月跌没跌；没涨没跌的，归到涨的一边。账都是同样 10% 波动。</p>"
            + table(
                head,
                rows,
                f"{self.tab()}　整月，{cn_month(first)} 到 {cn_month(last)}；最后一行从 {cn_month(three['from'])}起。同样 10% 波动。"
                + self.stamp(),
                "wide",
            )
            + f"<p>股跌债涨的月份，旧底仓平均 {sg(down_s['mean'])}；股债一起跌，平均 {sg(both['mean'])}。股票跌的 {down_s['months'] + both['months']} 个月里，国债 {down_s['months']} 个月涨、{both['months']} 个月跌：大约一半的时候接得住。股、债、美元一起跌的月份有 {three['months']} 个，它亏了 {three['lost']} 个，平均一个月 {sg(three['mean'])}。</p>"
            + self.month_split(cells[:4])
        )

    def month_split(self, cells: list) -> str:
        """The four kinds of month by part, and beside 60/40: which part carries a month, and where the book falls behind."""
        n, hb = self.n, self.hb
        by, months = n["month_parts"], n["months"]
        rest = ("cash", "cost", "whole")
        rows = [
            [label]
            + [pt(by[key][g]) for g in FIVE]
            + [
                pt(sum(by[key][g] for g in rest)),
                pt(months["M-010"][key]["total"]),
                pt(months["M-001"][key]["total"]),
            ]
            for key, label in cells
        ]
        ahead = {
            key: months["M-010"][key]["total"] - months["M-001"][key]["total"]
            for key, _ in cells
        }
        worst = by["both_down"]
        hb.claim(all(worst[g] < 0 for g in FIVE), "股债一起跌的月份，五块加起来都亏")
        order = sorted(FIVE, key=worst.get)
        said = "、".join(f"{PARTS[g][0]} {pt(worst[g])}" for g in order)
        hb.claim(
            min(ahead["stock_down_bond_up"], ahead["both_down"]) > 0,
            "股票跌的两种月份它都比 60/40 强",
        )
        hb.claim(
            max(ahead["both_up"], ahead["stock_up_bond_down"]) < 0,
            "股票涨的两种月份它都比 60/40 差",
        )
        hb.claim(min(ahead, key=ahead.get) == "stock_up_bond_down", "差得最多的是股涨债跌的月份")
        turn = by["stock_up_bond_down"]
        hb.claim(
            turn["equity"] > 0 > max(turn["rates"], turn["inflation"]),
            "股涨债跌的月份股票赚、国债和抗通胀国债亏",
        )
        ours, theirs = self.stocks_held()
        hb.claim(ours < theirs / 2, "放大以后它的股票平均不到 60/40 的一半")
        return (
            table(
                ["这个月"] + [PARTS[g][0] for g in FIVE] + ["现金、成本、整股", "旧底仓", "60/40"],
                rows,
                f"{self.tab()}　同样这些月份，每一块加起来几个点；前六列加起来就是旧底仓那一列。同样 10% 波动。"
                + self.stamp(),
                "wide",
            )
            + f"<p>股债一起跌的月份，五块加起来全是亏的：{said}。股票和国债那两块亏，是挑月份时就定下的，不算发现；要看的是另外三块，抗通胀国债、信用债、商品也没有一块顶住。</p>"
            + f"<p>和 60/40 比：股票跌的两种月份它都强一些（{pts(ahead['stock_down_bond_up'], 0)}和 {pts(ahead['both_down'], 0)}）；股票涨的两种月份它都差，差得最多的是股涨债跌（{pts(ahead['stock_up_bond_down'], 0)}）。那种月份股票在涨，可它的股票少：放大以后全程平均占本金 {pc(ours, 0)}，60/40 是 {pc(theirs, 0)}；国债在跌，它的国债和抗通胀国债又一起倒扣。</p>"
        )

    def stocks_held(self) -> tuple:
        """Shares as a part of the capital once each book is scaled to 10% volatility: the average of M-010, and 60/40."""
        return (
            self.n["held"]["equity"] * self.b["M-010"]["k"],
            STOCKS_IN_6040 * self.b["M-001"]["k"],
        )

    def crash_states(self) -> str:
        n, hb = self.n, self.hb
        crashes = n["crashes"]
        marked = next(c for c in crashes if c["start"] == "2007-10-09")
        hb.claim(
            marked["M-010"] > 0 and marked["stale_points"] > 0,
            "2007 到 2009 那次它赚钱，其中一部分来自没调仓的月份",
        )
        rows = []
        for c in crashes:
            mine = sg(c["M-010"])
            if c is marked:
                mine += "†"
            rows.append(
                [span(c["start"], c["end"]), mine] + [sg(c[b]) for b in ORDER[1:]]
            )
        less = sum(c["M-010"] > c["M-001"] for c in crashes)
        more = [c for c in crashes if c["M-010"] < c["M-001"]]
        hb.claim(less + len(more) == len(crashes), "每一次不是少亏就是多亏")
        names = "、".join(cn_month(c["start"][:7]) for c in more)
        worse = f"亏得比 60/40 多的是 {names}开始的那 {len(more)} 次。" if more else ""
        cut = n["crash_unfinished"]
        unfinished = (
            f"{cn_month(cut[:7])}开始的那次不算：这本账存好的结果到 {n['last']} 为止，那时它还没跌完。没走完的不拿来比。"
            if cut
            else ""
        )
        fall, window = pc(n["params"]["fall"], 0), n["params"]["high_sessions"]
        return (
            f"<h3>股市大跌</h3><p>规则：标普 500（连分红）比过去 {window} 个交易日里的最高收盘低 {fall} 或以上，从高点下一天算到最低那天。要等收盘又成了过去 {window} 个交易日里最高的，才开始算下一次；不必高过以前所有的高点。</p>"
            + table(
                ["从高点到低点"] + HEADS,
                rows,
                self.tab() + "　整段合计（不是一年的收益），同样 10% 波动。† 见下面。" + self.stamp(),
            )
            + f"<p>† 旧底仓这次的 {sg(marked['M-010'])} 里，有 {pts(marked['stale_points'])}（占 {pc(marked['stale_share'], 0)}）是在那些月底没调仓以后的月份里赚的：手里还是上一个月的仓位。这不是规则的本事。</p>"
            + f"<p>{len(crashes)} 次里有 {less} 次旧底仓亏得比 60/40 少（或者还赚钱）。{worse}{unfinished}</p>"
            + self.crash_halves()
        )

    def crash_halves(self) -> str:
        """The falls of the stock market added up, cut after their first month, and that again at the first rebalance."""
        n, hb, cut = self.n, self.hb, self.n["crash_cut"]
        early, count = n["params"]["early_sessions"], len(n["crashes"])
        start, whole = self.cut_said()
        books = ("M-010", "M-001", "M-020")
        pieces = (
            (f"头 {early} 个交易日", "early"),
            ("　第一次调仓以前", "before"),
            ("　从第一次调仓起", "after"),
            (f"{early} 天以后", "later"),
        )
        rows = [[label] + [pt(cut[b][piece]) for b in books] for label, piece in pieces]
        rows.append(["合起来"] + [pt(whole[b]) for b in books])
        hb.claim(
            all(c["cut"]["first_change"] is not None for c in n["crashes"]),
            "每次大跌的头一个月里都调过一次仓",
        )
        ours, late = cut["M-010"], cut["M-020"]["later"]
        hb.claim(late < -0.3, "不加开关的账一个月以后还在亏")
        one = min(n["crashes"], key=lambda c: c["cut"]["M-010"]["early"])
        one_day = {b: one["cut"][b]["early"] for b in books}
        rest = {b: start[b] - one_day[b] for b in books}
        hb.claim(
            one_day["M-010"] < one_day["M-001"] and rest["M-010"] > rest["M-001"],
            "头一个月比 60/40 多亏的，全来自一次大跌",
        )
        lines = n["crash_lines"]
        at, tail = lines["at"], one["sessions"] - early
        hb.claim(at["sessions"] == one["sessions"] and 0 < tail < 5, "另一条线就画在那次大跌的最后一天")
        hb.claim(0 > at["M-010"] > at["M-001"] + 0.10, "线晚画两天，它就比 60/40 少亏一大截")
        hb.claim(one["cut"]["M-010"]["later"] > 0.10, "那次大跌的最后两天它赚回来不少")
        hb.claim(lines["better_later"] == lines["longer"] > 5, "每一次，后一截都比 60/40 好")
        self.cut_table = self.tab()
        return (
            f"<p><b>好处来得晚。</b>把这 {count} 次大跌都从头 {early} 个交易日（大约一个月）那里切开，再各自加起来：</p>"
            + table(
                ["哪一截", "旧底仓", "60/40", "不加开关的账"],
                rows,
                f"{self.cut_table}　{count} 次加起来几个点，同样 10% 波动。每天的涨跌直接相加，不是连乘，所以和上一张表加起来差几个点。“调仓”是旧底仓每月那一次；另外两本账算的是同样那些天。"
                + self.stamp(),
                "short",
            )
            + f"<p>头一个月看不出好处：它亏 {size(start['M-010'], 0)}，60/40 亏 {size(start['M-001'], 0)}；{count} 次里 {cut['better_early']} 次少亏，{count - cut['better_early']} 次多亏。合起来多亏的，全来自 {cn_month(one['start'][:7])}开始的那一次（它 {pts(one_day['M-010'], 0)}，60/40 {pts(one_day['M-001'], 0)}）；不算那次，它亏 {size(rest['M-010'], 0)}，60/40 亏 {size(rest['M-001'], 0)}。</p>"
            f"<p>这 {size(start['M-010'], 0)}里，有 {size(ours['after'], 0)}是调过仓以后才亏的：调仓那天它手里还很多，下一次要等到月底才看。一个月以后，差别才出来：它 {pts(ours['later'], 0)}，60/40 {pts(cut['M-001']['later'], 0)}，不加开关的账 {pts(late, 0)}。</p>"
            f"<p class='small'>{early} 天这条线是看过结果以后才画的，所以也换了别的线看。画在头 {early} 天里的哪一天，两本账都差不到 10 个点；画在第 {at['sessions']} 天，就是亏 {size(at['M-010'], 0)}对 {size(at['M-001'], 0)}，因为 {cn_month(one['start'][:7])}开始的那次，最后 {tail} 天它赚回 {size(one['cut']['M-010']['later'], 0)}。不变的是后一截：比 {early} 天长的 {lines['longer']} 次大跌，{lines['better_later']} 次它都比 60/40 好。</p>"
        )

    def recession_states(self) -> str:
        n, hb = self.n, self.hb
        rows = [
            [span(r["first"], r["last"])] + [sg(r[b]) for b in ORDER]
            for r in n["recession"]
        ]
        hb.claim(len(rows) == 2, "这段时间有两次衰退")
        a, b = n["recession"]
        hb.claim(a["M-010"] > 0 > a["M-001"], "长衰退里它赚钱而 60/40 亏")
        hb.claim(b["M-010"] < 0 < b["M-001"], "2020 年那两个月它亏而 60/40 赚")
        risky = [
            f"w_{t}" for g in ("equity", "credit", "commodity") for t in hb.GROUPS[g]
        ]
        april = self.d.loc["2020-04", risky].sum(axis=1).mean()
        january = self.d.loc["2020-01", risky].sum(axis=1).mean()
        hb.claim(april < 0.5 * january, "2020 年 4 月股票、信用债、商品还拿得很少")
        return (
            "<h3>衰退</h3><p>美国经济研究局认定衰退的月份，从第一个交易日到最后一个。这些月份是过了很久才宣布的，当时没人知道。</p>"
            + table(
                ["衰退"] + HEADS,
                rows,
                self.tab() + "　整段合计（不是一年的收益），同样 10% 波动。" + self.stamp(),
            )
            + f"<p>第一次它是 {sg(a['M-010'])}，60/40 是 {sg(a['M-001'])}。第二次反过来：它 {sg(b['M-010'])}，60/40 是 {sg(b['M-001'])}。那年 4 月股市在往回弹，它手里的股票、信用债、商品加起来平均只占本金的 {pc(april, 0)}，1 月是 {pc(january, 0)}（原样，没有放大）。</p>"
        )

    def pace(self, block: dict, side: str, key: str = "M-010") -> float:
        """What the total of one side comes to if all the days had gone at its pace: the way to compare two totals over
        different numbers of days."""
        share = block["share"] if side == "inside" else 1 - block["share"]
        return (1 + block["books"][key][side]) ** (1 / share) - 1

    def storm_states(self) -> str:
        n, hb = self.n, self.hb
        p = n["params"]
        line = f"{p['storm_line']:.2f}"
        own = n["storm"]
        rows = []
        for cut, block in own.items():
            mark = f"<b>{pc(float(cut), 0)}</b>" if cut == line else pc(float(cut), 0)
            for side, word in (("inside", "风暴里"), ("outside", "风暴外")):
                share = block["share"] if side == "inside" else 1 - block["share"]
                rows.append(
                    [mark, word, pc(share, 0)]
                    + [sg(block["books"][b][side]) for b in ORDER]
                )
        hb.claim(
            self.pace(own[line], "inside") < self.pace(own[line], "outside"),
            "按波动这条线，它在风暴里每天赚得比风暴外少",
        )
        out = "<h3>风暴</h3>"
        note = "表里是整段合计（把圈进来的日子连乘起来），不是一年的收益；里外天数不一样，所以两行不能直接比大小。"
        if SHOW_VIX_STORMS:
            vix = n["storm_vix"]
            hb.claim(
                self.pace(vix, "inside") > self.pace(vix, "outside"),
                "按 VIX 这条线，它在风暴里每天赚得比风暴外多",
            )
            hb.claim(vix["left_out"] == 1, "只有一场风暴没有走完")
            vrows = [
                [word, pc(vix["share"] if side == "inside" else 1 - vix["share"], 0)]
                + [sg(vix["books"][b][side]) for b in ORDER]
                for side, word in (("inside", "风暴里"), ("outside", "风暴外"))
            ]
            out += (
                f"<p>“什么叫风暴”有两种叫法，答案正好相反，所以两种都放出来。第一种：VIX（市场对标普未来波动的报价）收盘高于 {p['vix_line']:.0f} 的日子，连同前后各 {p['vix_pad']} 个交易日。</p>"
                + table(
                    ["哪种日子", "占多少天"] + HEADS,
                    vrows,
                    self.tab() + "　按 VIX 的叫法。" + note + "同样 10% 波动。" + self.stamp(),
                    "short",
                )
                + "<p>按天平均下来，这种叫法里旧底仓在风暴里比风暴外赚得多。最后一场风暴，这本账存好的结果里只有前面一段，两边都不算它。</p>"
                + f"<p>第二种是本页看结果之前定的：标普最近 {p['storm_window']} 天（含当天）的波动，折成一年超过 {pc(p['storm_line'], 0)}。</p>"
            )
        else:
            out += f"<p>风暴日：标普最近 {p['storm_window']} 天（含当天）的波动，折成一年超过 {pc(p['storm_line'], 0)}。这条线是看结果之前定的。</p>"
        out += table(
            ["风暴线", "哪种日子", "占多少天"] + HEADS,
            rows,
            self.tab() + "　按标普自己波动的叫法。" + note + "同样 10% 波动。" + self.stamp(),
            "wide short",
        )
        out += f"<p>按天平均下来，{pc(p['storm_line'], 0)} 这条线里旧底仓在风暴里比风暴外赚得少。另外两条线是看它会不会跟着线走，照样列出。</p>"
        half = [pc(float(cut), 0) for cut, block in own.items() if block["cut"]]
        if half:
            out += f"<p class='small'>这本账存好的结果到 {n['last']} 为止，那时按 {' 和 '.join(half)} 的线算，还有一段风暴没走完：那一段里外都不算。</p>"
        if SHOW_VIX_STORMS:
            out += self.why_two_answers(vix)
        return out

    def why_two_answers(self, vix: dict) -> str:
        """The sessions only the VIX rule marks, by stage: where the old book's lead over 60/40 comes from."""
        p, hb = self.n["params"], self.hb
        only, heads = vix["only_here"], vix["first_days"]
        ours, theirs = (
            sum(block[key] for block in only.values()) for key in ("M-010", "M-001")
        )
        ahead = {stage: only[stage]["M-010"] - only[stage]["M-001"] for stage in only}
        lead = ours - theirs
        early = ahead["before"] + ahead["high"]
        hb.claim(ours > 0 > theirs, "只被 VIX 叫法圈进来的日子，旧底仓赚、60/40 亏")
        hb.claim(
            min(ahead["before"], ahead["high"]) > 0 and early > lead,
            "差别全在开头两段",
        )
        hb.claim(ahead["after"] < 0, "冲高以后旧底仓不如 60/40")
        hb.claim(abs(ahead["between"]) < 0.02, "两次冲高之间差不多")
        hb.claim(
            only["before"]["M-001"] < 0 and only["high"]["M-001"] < 0, "开头两段 60/40 在跌"
        )
        hb.claim(only["after"]["M-001"] > 0, "冲高以后 60/40 往回涨")
        line, window = pc(p["storm_line"], 0), p["storm_window"]
        start, _ = self.cut_said()
        hb.claim(heads["share"] < 0.10, "大跌的头一个月只占 VIX 那个圈的一小块")
        hb.claim(heads["here"] < 0 < -heads["here"] < heads["rest"], "圈里其余的日子赚得更多")
        return (
            f"<p><b>为什么两种叫法答案相反？</b>有 {pc(vix['only_share'], 0)} 的日子只有 VIX 那种圈进来，波动那种没有圈。把这些天的涨跌直接加起来，旧底仓 {pts(ours, 0)}，60/40 {pts(theirs, 0)}，旧底仓多出 {size(lead, 0)}。拆开看：</p>"
            f"<ul><li>VIX 冲过 {p['vix_line']:.0f} 之前的 {p['vix_pad']} 天，多 {size(ahead['before'], 0)}；</li>"
            f"<li>VIX 已经高过 {p['vix_line']:.0f}，标普 {window} 天的波动还没升到 {line} 的日子，多 {size(ahead['high'], 0)}；</li>"
            f"<li>冲高以后的 {p['vix_pad']} 天，反倒少 {size(ahead['after'], 0)}；夹在两次冲高中间的日子，两边差不多。</li></ul>"
            f"<p>所以，VIX 冲过 {p['vix_line']:.0f} 之前和刚冲过去的时候，它比 60/40 扛得住；往回弹的时候，它涨得没有 60/40 多。波动那种叫法看的是过去 {window} 天，来得晚，正好把 VIX 冲高的那一段漏掉了。VIX 冲高之前那几天要事后才认得出来，所以这说的是它的脾气，不是能照着做的规则。</p>"
            f"<p>可是这不等于大跌一开头它就扛得住：按{self.cut_table} 的 {len(self.n['crashes'])} 次大跌算，头 {self.n['params']['early_sessions']} 个交易日它亏 {size(start['M-010'], 0)}，60/40 亏 {size(start['M-001'], 0)}。两句话不矛盾：VIX 那个圈很大，这样的日子只占它的 {pc(heads['share'], 0)}；圈里这些日子旧底仓亏 {size(heads['here'], 0)}，其余的日子赚 {size(heads['rest'], 0)}。</p>"
        )

    # -- 8 ---------------------------------------------------------------------------------------------------------

    def how_sure(self) -> str:
        n, hb = self.n, self.hb
        s = n["sure"]["M-010"]
        p = n["params"]
        grid = np.linspace(-4 * s["se"], max(4 * s["se"], s["high"] + 2 * s["se"]), 301)
        bell = np.exp(-0.5 * (grid / s["se"]) ** 2)
        fig = go.Figure(
            go.Scatter(x=[round(100 * float(v), 4) for v in grid], y=[round(float(v), 5) for v in bell], fill="tozeroy", line=dict(color="#8a93a8", width=2.5), hoverinfo="skip", showlegend=False)  # fmt: skip
        )
        fig.add_shape(type="line", x0=100 * s["line"], x1=100 * s["line"], y0=0, y1=1.18, line=dict(color=RED, width=4))  # fmt: skip
        fig.add_shape(type="line", x0=100 * s["low"], x1=100 * s["high"], y0=1.08, y1=1.08, line=dict(color=BLUE, width=5))  # fmt: skip
        fig.add_trace(go.Scatter(x=[round(100 * s["mean"], 4)], y=[1.08], mode="markers", marker=dict(color=BLUE, size=14), showlegend=False, hovertemplate="平均 %{x:.2f}%<extra></extra>"))  # fmt: skip
        fig.add_annotation(x=100 * s["line"], y=1.24, text=f"红线 {pc(s['line'])}", showarrow=False, font=dict(color=RED, size=14))  # fmt: skip
        fig.add_annotation(x=100 * s["mean"], y=0.97, text=f"算出来 {pc(s['mean'])}<br>90% 范围 {pc(s['low'])} 到 {pc(s['high'])}", showarrow=False, font=dict(color=BLUE, size=13), bgcolor="rgba(255,255,255,.85)")  # fmt: skip
        fig.add_annotation(x=0, y=0.55, text="真本事是零时，<br>光靠运气落在这里", showarrow=False, font=dict(size=13), bgcolor="rgba(255,255,255,.85)")  # fmt: skip
        fig.update_yaxes(visible=False, range=[0, 1.34])
        fig.update_xaxes(title="平均每年比现金多赚 %（同样 10% 波动）")
        hb.claim(s["mean"] > s["line"], "平均数在红线右边")
        hb.claim(s["low"] > 0, "90% 范围整个在零以上")
        d1, d2 = n["sure"]["minus_M-001"], n["sure"]["minus_M-020"]
        hb.claim(
            abs(d1["mean"]) < d1["line"] and abs(d2["mean"]) < d2["line"], "两个差别都分不清"
        )
        rows = [
            [
                "旧底仓本身",
                pc(s["mean"]),
                pc(s["line"]),
                span(pc(s["low"]), pc(s["high"])),
                nm(s["t"]),
            ],
            [
                "旧底仓减 60/40",
                sg(d1["mean"]),
                pc(d1["line"]),
                span(sg(d1["low"]), sg(d1["high"])),
                nm(d1["t"]),
            ],
            [
                "旧底仓减不加开关的账",
                sg(d2["mean"]),
                pc(d2["line"]),
                span(sg(d2["low"]), sg(d2["high"])),
                nm(d2["t"]),
            ],
        ]
        return (
            '<h2 id="s8">8. 这个平均数有多可靠</h2>'
            + self.chart(
                "图 10　平均数和红线",
                fig,
                "灰色钟形是假如这本账真的一分钱不赚，只靠运气会算出什么平均数。红线右边那一小块大约是二十次里一次。蓝点是实际算出来的平均，蓝线是 90% 范围。",
                f"蓝点在红线右边：单靠运气不太容易造出 {pc(s['mean'])}。可是范围很宽，从 {pc(s['low'])} 到 {pc(s['high'])}，它到底一年赚多少还很不准。这条红线还只当它是试过一次的；其实试过 {S['tries']} 次才定下这一版，把这个算进去，当年复核给的信心是 {S['dsr']}，要求 {S['dsr_line']}，没有过。",
                360,
            )
            + f"""<div class="formula"><span class="nb">红线 = {p['z']} × 标准误</span>　　<span class="nb">90% 范围 = 平均 ± {p['z']} × 标准误</span><br>
标准误 = 252 × √[ (γ<sub>0</sub> + 2 Σ<sub>k=1…{s['lags']}</sub> (1 − k/{s['lags'] + 1}) γ<sub>k</sub>) / n ]</div>
<p class="small"><b>符号说明</b>　平均：每天超过现金的收益的平均乘 252。n：天数（{n['days']}）。γ<sub>0</sub>：每天收益的方差。γ<sub>k</sub>：相隔 k 天的两天收益的协方差。前后几天的收益互相有关系，要算进误差里（Newey-West，看前后 {s['lags']} 天）。直觉：如果这本账其实一分钱不赚，只靠运气算出的平均大约二十次里才有一次超过红线。t 是平均除以标准误。</p>
{table(["看什么", YEARLY_HEAD, "红线", "90% 范围", "t"], rows, self.tab() + "　同样 10% 波动。差别是两本账每天相减再算。" + self.stamp(), "wraps")}
<p>后两行的平均都在红线以内：和 60/40 比、和不加开关的账比，看不出真有差别。一个范围很宽的数，不能当成明年会赚这么多。</p>"""
        )

    # -- 9, 10, 11 -------------------------------------------------------------------------------------------------

    def lacks(self) -> str:
        n, hb = self.n, self.hb
        both, other = n["months"]["M-010"]["both_down"], n["other_months"]
        by = n["month_parts"]["both_down"]
        hb.claim(both["total"] < 0 < other["total"], "一起跌的月份合计亏，其它月份合计赚")
        hb.claim(all(by[g] < 0 for g in FIVE), "一起跌的月份五块都亏")
        risky, bonds = by["equity"] + by["credit"], by["rates"] + by["inflation"]
        hb.claim(risky < 2 * bonds < 0, "一起跌的月份，大头亏在股票和信用债")
        one, own = self.quickest(), n["falls"][0]
        hb.claim(one["sessions"] < 15 and own["sessions_down"] < 15, "两次都是几天之内的事")
        first, second = one["held_change"], self.just_changed(own)
        safe = second["after"]["credit"] + second["after"]["inflation"]
        hb.claim(first["after"]["equity"] > 0.5 and safe > 1, "两次急跌里，调完仓手里都还很多")
        hb.claim(
            first["day"][:7] == one["end"][:7]
            and second["day"][:7] == own["peak"][:7] == own["low"][:7],
            "两次都是同一个月里就跌完了，等不到下一次调仓",
        )
        hb.claim(
            one["cut"]["M-010"]["after"] < 3 * one["cut"]["M-010"]["before"] < 0,
            "那次大跌里它亏的，大半在调完仓以后",
        )
        ahead = {
            key: n["months"]["M-010"][key]["total"] - n["months"]["M-001"][key]["total"]
            for key in n["month_parts"]
        }
        less_lost = ahead["stock_down_bond_up"] + ahead["both_down"]
        less_made = -(ahead["both_up"] + ahead["stock_up_bond_down"])
        hb.claim(0 < less_lost < less_made, "股票涨的月份少赚的，比股票跌的月份少亏的还多")
        years = other["all_months"] / 12
        hb.claim(
            round(years) == round(100 * (less_made - less_lost)),
            "一年花 1 个点，加起来和现在差的一样多",
        )
        return (
            '<h2 id="s9">9. 它缺什么</h2>'
            "<p>看得最清楚的是两样。</p>"
            f"<p><b>第一样：股票和国债一起跌的时候，能顶住的东西。</b>{cn_month(n['params']['first_month'])}到 {cn_month(n['params']['last_month'])}的 {other['all_months']} 个月里，这样的月份有 {both['months']} 个，占 {pc(both['months'] / other['all_months'], 0)}，它亏了 {both['lost']} 个，平均一个月 {sg(both['mean'])}；其它月份加起来 {pts(other['total'])}，这些月份倒扣 {size(both['total'])}。五块都亏：股票和信用债占 {size(risky, 0)}，国债和抗通胀国债占 {size(bonds, 0)}。抗通胀国债帮不上忙，它和国债一起动（每周涨跌 {S['tip_share']} 跟着七到十年国债）。</p>"
            + self.joint_months()
            + "<p><b>第二样：急跌里来得及反应的东西。</b>它一个月才看一次；刚看完就大跌、下一次看以前就跌完的，它赶不上。最明显的两次：</p>"
            f"<ul><li>{cn_month(one['start'])}开始的那次大跌，{one['sessions']} 个交易日，它 {sg(one['M-010'])}，60/40 {sg(one['M-001'])}。{len(n['crashes'])} 次大跌里只有这次它亏得比 60/40 多。{cn_day(first['day'])}才调完仓，放大以后股票还占本金的 {pc(first['after']['equity'], 0)}。</li>"
            f"<li>{cn_month(own['low'])}，{own['sessions_down']} 个交易日，它 {sg(own['depth'])}，60/40 {sg(own['M-001'])}。{cn_day(second['day'])}才调完仓，股票几乎清掉了，放大以后信用债加抗通胀国债却占本金的 {pc(safe, 0)}。</li></ul>"
            f"<p>改成每天都看，会不会好？这本账没有量过。我们另外试过两种每天看的警报，毛病都是假警报太多。一种看市场有多慌（VIX 近月贵过远月）：{S['curve_from']} 到 {S['curve_to']} 年响了 {S['curve_all']} 次，{S['curve_bad']} 次亏钱（IDEA-089）。2020 年 3 月那次另算，它是对的，在这本账开始跌的{S['curve_before']}以前就响了；放进账里，那次多赚 {S['curve_gain']} 个百分点，其余 {S['curve_others']} 次一共亏 {S['curve_lost']} 个（G120，算到 2025 年，原样没有放大）。另一种再加上美元急涨：响了 {S['dollar_all']} 次，{S['dollar_bad']} 次是假的（IDEA-093）。</p>"
            f"<p>补上这两样，也不等于就能赶上 60/40。和它比，旧底仓在股票跌的月份一共少亏 {size(less_lost, 0)}，在股票涨的月份少赚 {size(less_made, 0)}，两头相抵只差 {size(less_made - less_lost, 0)}。所以补的东西要看平时花多少：一年花 1 个点，{years:.0f} 年就是 {years:.0f} 个点，和现在差的一样多。</p>"
            "<p>拿什么补、怎么补，要另外商量，这一页不说。</p>"
        )

    def joint_months(self) -> str:
        """Which months stocks and Treasuries both fell in, and what the book held when each began."""
        n, hb = self.n, self.hb
        joint, p = n["joint"], n["params"]
        found, days = joint["list"], joint["days"]
        first, behind, other = (joint["kinds"][k] for k in ("first", "behind", "other"))
        hb.claim(abs(first["held"] - other["held"]) < 0.05, "头一个月月初拿得和平时差不多")
        hb.claim(first["held_next"] < 0.6 * first["held"], "一个月以后减了四成以上")
        hb.claim(
            abs(first["M-010"] - first["M-001"]) < 0.1 * abs(first["M-001"]),
            "头一个月亏得和 60/40 差不多",
        )
        hb.claim(behind["held"] < first["held"] / 2, "接着又跌的月份，月初拿得不到头一个月的一半")
        hb.claim(behind["M-001"] < 3 * behind["M-010"] < 0, "接着又跌的月份，它亏得比 60/40 少得多")
        (edge,), wide = joint["edge"]["list"], joint["edge"]["with_them"]
        hb.claim(edge["flat"] == ["SPY"], "卡在线上的只有一个月，那个月没涨没跌的是标普")
        rows = [
            [
                label,
                kind["months"],
                kind["lost"],
                pc(kind["held"], 0),
                pc(kind["held_next"], 0),
                pt(kind["M-010"]),
                pt(kind["M-001"]),
            ]
            for label, kind in (
                (two_lines("一起跌的", "头一个月"), first),
                (two_lines("紧接着", "又一起跌"), behind),
                ("其它月份", other),
            )
        ]
        head = [
            "这个月",
            one_line("几个月"),
            two_lines("旧底仓", "亏的"),
            two_lines("月初", "拿着"),
            two_lines("一个月", "以后"),
            one_line("旧底仓"),
            "60/40",
        ]
        spelled = [
            [
                m["month"],
                pt(m["M-010"]),
                pt(m["M-001"]),
                pc(m["held"], 0),
                pc(m["held_next"], 0),
            ]
            for m in found
        ]
        return (
            self.joint_calendar(joint, p["held_steps"])
            + f"<p><b>它一个月才看一次。</b>一起跌的头一个月，月初平均拿着本金的 {pc(first['held'], 0)}，和其它月份的 {pc(other['held'], 0)} 差不多，要等月底调仓才减到 {pc(first['held_next'], 0)}。所以头一个月它躲不开，加起来 {pts(first['M-010'])}，60/40 是 {pts(first['M-001'])}。紧接着又一起跌的那 {behind['months']} 个月，月初已经只剩 {pc(behind['held'], 0)}，才亏得少：{pts(behind['M-010'])}，60/40 是 {pts(behind['M-001'])}。</p>"
            + table(
                head,
                rows,
                f"{self.tab()}　月初拿着多少，那个月亏多少。后两列是每月收益加起来几个点，同样 10% 波动。" + self.stamp(),
                "wide",
            )
            + f"<p class='small'>月初定下的仓位要拿一整个月，所以“头一个月躲不开”是按整月算就会这样，不是新发现；要看的是它亏多少。“月初拿着”是当月第一个交易日五块占本金多少，是这本账原样的大小，没有放大；一到三年的短期国债 SHY 几乎不动，不算在里面。算上 SHY，三行依次是 {'、'.join(pc(k['with_short'], 0) for k in (first, behind, other))}，一个月以后是 {'、'.join(pc(k['with_short_next'], 0) for k in (first, behind, other))}，结论一样。按天看，{n['days']:,} 个交易日里有 {days['days']} 天两样都跌，占 {pc(days['days'] / n['days'], 0)}，旧底仓在其中 {pc(days['lost'] / days['days'], 0)} 的日子亏钱。有一个月正好卡在线上：{cn_month(edge['month'])}国债跌了，标普没涨没跌，所以不在这 {len(found)} 个月里；算进来就是 {wide['months']} 个月里亏 {wide['lost']} 个，加起来 {pts(wide['M-010'])}。</p>"
            + f"<details><summary>{len(found)} 个月，逐月的数</summary>"
            + table(
                [
                    "月份",
                    one_line("旧底仓"),
                    "60/40",
                    two_lines("月初", "拿着"),
                    two_lines("一个月", "以后"),
                ],
                spelled,
                f"{self.tab()}　前两列是那个月几个点，同样 10% 波动；后两列是占本金多少，没有放大，不算 SHY。"
                + self.stamp(),
                "short",
            )
            + "</details>"
        )

    def joint_calendar(self, joint: dict, steps: list) -> str:
        """The joint falls on a calendar: the book's month in the cell, the shade by what it held when the month began."""
        hb, found = self.hb, joint["list"]
        low, high = steps
        by = {m["month"]: m for m in found}

        def cell(m) -> str:
            if m is None:
                return "<td></td>"
            shade = "c1" if m["held"] < low else "c2" if m["held"] <= high else "c3"
            return f"<td class='{shade}'>{pt(m['M-010'])}</td>"

        rows = "".join(
            f"<tr><td>{y}</td>"
            + "".join(cell(by.get(f"{y}-{k:02d}")) for k in range(1, 13))
            + "</tr>"
            for y in sorted({m[:4] for m in by})
        )
        head = "".join(f"<th>{k}</th>" for k in range(1, 13))
        light, rest, crowd = joint["light"], joint["rest"], joint["crowded"]
        worst = min(found, key=lambda m: m["M-010"])
        hb.claim(rest["mean"] < 2 * light["mean"] < 0, "月初拿得少的那些月份，平均亏得少得多")
        hb.claim(worst["held"] > high, "亏得最多的那个月，月初拿着一半以上")
        hb.claim(crowd["held_later"] < low / 2, "一起跌最多的那年，头一次以后它几乎空着")
        hb.claim(crowd["M-001"] < 3 * crowd["M-010"] < 0, "那一年它亏得比 60/40 少得多")
        return (
            f"<figure><figcaption><b>图 11　股票和国债一起跌的 {len(found)} 个月</b><span class='small'>{self.stamp()}</span></figcaption>"
            f"<div class='tw'><table class='cal'><thead><tr><th>月</th>{head}</tr></thead><tbody>{rows}</tbody></table></div>"
            f"<p class='small keys'>月初拿着本金的：<span class='c1'>不到 {pc(low, 0)}</span><span class='c2'>{pc(low, 0)} 到 {pc(high, 0)}</span><span class='c3'>超过 {pc(high, 0)}</span></p>"
            + two(
                "一行一年，一格一个月。格子里是旧底仓那个月赚亏几个点（同样 10% 波动，已扣现金利息）；底色说的是那个月月初它拿了多少，越深拿得越多，不是亏得越多。空格是没有一起跌的月份；没有列出来的年份，一次也没有。",
                f"月初拿得多，撞上就亏得多：月初拿着不到 {pc(low, 0)} 的 {light['months']} 个月，平均亏 {size(light['mean'])}；其余 {rest['months']} 个月平均亏 {size(rest['mean'])}。最深的一格是 {cn_month(worst['month'])}，月初拿着 {pc(worst['held'], 0)}，亏 {size(worst['M-010'])}。{crowd['year']} 年次数最多，有 {crowd['months']} 个月，可是头一次以后它几乎空着，加起来只亏 {size(crowd['M-010'])}，60/40 亏 {size(crowd['M-001'])}。",
            )
            + "</figure>"
        )

    def after_loan(self, short: bool = False) -> tuple:
        """The book's mean a year and its Sharpe once the money borrowed above the capital costs the spread of our model.

        ``short`` counts the money for the short Treasuries SHY as borrowed too, as our engine does.
        """
        need, p = self.n["need"], self.n["params"]
        paid = need["loan_cost"]
        if short:
            paid = need["with_short"]["borrowed_mean"] * p["loan_spread"]
        mean = self.b["M-010"]["mean"] - paid
        return mean, mean / p["target_vol"]

    def borrow(self) -> str:
        n, hb = self.n, self.hb
        need, p = n["need"], n["params"]
        ours, mix = self.b["M-010"], self.b["M-001"]
        full, loan = need["with_short"], need["loan_cost"]
        after, after_sharpe = self.after_loan()
        least, least_sharpe = self.after_loan(short=True)
        hb.claim(full["borrowed_mean"] > need["borrowed_mean"], "算上 SHY 要借得更多")
        hb.claim(need["mean"] > 1, "平均要借钱")
        hb.claim(need["borrowed_mean"] > need["mean"] - 1, "借的比平均倍数减一多")
        hb.claim(p["need_line"] == p["gross_cap"], "表里的那条线就是整本账的上限")
        hb.claim(mix["k"] < 1, "60/40 到 10% 波动不用借钱")
        hb.claim(after < ours["mean"] < mix["mean"], "加了利差，它离 60/40 更远")
        rows = [
            ["平均", f"{nm(need['mean'])} 倍", f"{nm(full['mean'])} 倍"],
            ["中间那一天", f"{nm(need['median'])} 倍", f"{nm(full['median'])} 倍"],
            ["最多", f"{nm(need['max'])} 倍", f"{nm(full['max'])} 倍"],
            [
                f"超过 {p['need_line']} 倍的天数",
                pc(need["share_above"], 0),
                pc(full["share_above"], 0),
            ],
            [
                "平均借了本金的",
                pc(need["borrowed_mean"], 0),
                pc(full["borrowed_mean"], 0),
            ],
        ]
        return f"""<h2 id="s10">10. 要到 10% 波动，得借多少钱</h2>
<p>这本账原样很稳：一年波动 {pc(p['target_vol'] / ours['k'])}，比现金多赚 {pc(ours['mean'] / ours['k'])}。放大到 10% 波动要乘 {nm(ours['k'])}。60/40 只要乘 {nm(mix['k'])}，不用借钱。下面是旧底仓放大以后占本金多少倍，从 {p['need_from'][:4]} 年算起，两只现金基金不算。</p>
{table(["", "不算短期国债 SHY", "算上 SHY"], rows, self.tab() + "　放大到 10% 波动以后，占本金的倍数。" + self.stamp())}
<p><b>有些日子到不了 10%。</b>我们自己的规定是，整本账最多放到本金的 {p['gross_cap']} 倍。就算不算 SHY，也有 {pc(need['share_above'], 0)} 的日子要超过这条线。所以前面按 10% 波动算的成绩，那些日子里实际做不到。</p>
<p><b>借钱还要付利息。</b>前面都按国库券利率借，没有加利差。我们的成本模型是国库券利率再加 {100 * p['loan_spread']:.1f} 个百分点；平均借本金的 {pc(need['borrowed_mean'], 0)}（不到 1 倍的日子不用借，可是抵不掉别的日子借的，所以比平均倍数看上去的多），一年至少要多付 {100 * loan:.1f} 个百分点。旧底仓每年多赚的 {pc(ours['mean'])} 最多剩 {pc(after)}，夏普从 {nm(ours['sharpe'])} 降到最多 {nm(after_sharpe)}。这还没有算 SHY：它也得借钱买，我们的引擎照样收利差；算上它，平均借本金的 {pc(full['borrowed_mean'], 0)}，只剩 {pc(least)}，夏普 {nm(least_sharpe)}。60/40 还是 {pc(mix['mean'])} 和 {nm(mix['sharpe'])}。所以前面的比较是偏着旧底仓的。</p>"""

    def sources(self) -> str:
        n = self.n
        p, study = n["params"], n["other_way"]["study"]
        self.hb.claim(
            all(
                abs(study[key]["sharpe"] - self.b[key]["sharpe"]) < 0.01
                and abs(study[key]["depth"] - self.b[key]["depth"]) < 0.01
                for key in study
            ),
            "加在一起和连乘，差得很小",
        )
        rows = {}
        for name, (value, path) in SOURCES.items():
            rows.setdefault(path, []).append(value)
        rows["alpha_research/research/factory/factory_config.yaml"] = [
            f"整本账最多 {p['gross_cap']} 倍",
            f"借钱的利差 {100 * p['loan_spread']:.1f} 个百分点",
        ]
        lines = "".join(
            f"<li><code>{esc(path)}</code>：{esc('、'.join(v))}</li>"
            for path, v in rows.items()
        )
        return f"""<h2 id="s11">11. 这些数怎么来的</h2>
<ul>
<li>账：<code>rp_trend_book_v1</code> 的已存回测 <code>{n['run_id']}</code>（模型 M-010）。本页没有重新回测，也没有记一次试验。</li>
<li>日子：{n['first']} 到 {n['last']}，{n['days']} 个交易日。旧底仓是整股成交（{S['capital']}）的账；分块用纸面账的持仓算，差别单列一条。</li>
<li>60/40 和标普 500：用数据库里 SPY、IEF 每天收盘到收盘的涨跌，分红算进去，不收交易费，和别的页面同一个算法。</li>
<li>不加开关的账来自 <code>knowledge/studies/2026-12-12_base_book_components</code>，成本和旧底仓一样，下一天开盘成交。它和旧底仓的纸面账出自同一个引擎：那个引擎把隔夜和白天的涨跌加在一起，不是连乘，所以有一点小误差。拿同一个引擎存下的两本账来看，误差很小：60/40 的夏普是 {nm(study['M-001']['sharpe'], 3)}，连乘是 {nm(self.b['M-001']['sharpe'], 3)}；标普 {nm(study['M-002']['sharpe'], 3)} 对 {nm(self.b['M-002']['sharpe'], 3)}。</li>
<li>放大：每本账整段用一个固定倍数放大到一年 {pc(p['target_vol'], 0)} 波动，是事后比较用的，不是当时能知道的仓位。</li>
<li>衰退月份用 FRED 的 USREC，美元指数用 FRED 的 DTWEXBGS（按公布日），十年期国债利率用 FRED 的 DGS10，风暴用 FRED 的 VIXCLS（只写合计，不写任何一天的数和日期），都读到 <span class="nb">{p['no_later_than']}</span> 为止。</li>
<li>大跌、衰退、VIX 风暴三条规则，用的是所有账共用的一份代码（<code>alpha_research/portfolio/bad_times.py</code>），不是本页自己挑的。一段坏时候这本账没有走完的，不拿来比。</li>
<li>每个数在同一文件夹的 <code>numbers.json</code>，每天的序列在 <code>daily.csv.gz</code>。</li>
</ul>
<h3>已知的毛病</h3>
<ul>
<li>{S['skip_from']} 到 {S['skip_to']} 之间，{S['rebalances']} 次月度调仓里漏掉了 {S['skipped']} 次：{S['skipped_list']}。定在月底的仓位要拿一整个下月，所以漏一次就是那个月还拿着旧仓位。</li>
<li>价格里有两个假的铜基金 CPER 收盘价（{S['cper_one']}、{S['cper_two']}），对这本账的影响约 {S['cper_effect']} 个基点。</li>
<li>我们自己定的线，它有两道没过，还碰了一条停用线。一、试过 {S['tries']} 次才定下这一版，扣掉这个以后，对夏普的信心是 {S['dsr']}，要求 {S['dsr_line']}。二、试了这么多次，得有 {int(S['days_need']):,} 个交易日的历史才够，手里只有 {int(S['days_have']):,} 个。三、停用线看后来的日子站不站得住：{S['later_from']}以后切成六段，六段夏普的平均是 {S['later_sharpe']}，只有整段夏普的 {S['later_ratio']} 倍，低于 {S['later_line']} 倍就该停用。所以它只是候选，没有人在照着它交易。</li>
<li>走势规则是在已经知道这些年发生过什么的人手里选出来的。</li>
</ul>
<details><summary>引用的数字从哪里来</summary><ul>{lines}</ul></details>"""


CSS = """
body{margin:0;padding:0 12px 48px;background:var(--desk-ground);color:var(--desk-ink);font-family:%(font)s;font-size:16px;line-height:1.75;-webkit-text-size-adjust:100%%}
main{max-width:980px;margin:18px auto;background:var(--desk-sheet);border-radius:16px;padding:22px 28px 36px}
.inside{box-sizing:border-box}
@media(min-width:1101px){.inside{padding:0 32px}}
h1{font-size:30px;line-height:1.4;margin:0 0 6px}
h2{font-size:22px;margin:34px 0 10px;border-top:3px solid var(--desk-ground);padding-top:16px}
h3{font-size:18px;margin:22px 0 6px}
p,li{margin:8px 0}
.lead{font-size:18px;font-weight:600;line-height:1.7;margin:10px 0 14px}
details{margin:14px 0}
summary{cursor:pointer;font-weight:600}
.small,figcaption span{font-size:13px;color:var(--desk-ink2)}
figcaption b span{font-size:inherit;color:inherit}
.nb{white-space:nowrap}
figure{margin:18px 0}
figcaption b{display:block}
.how,.means{font-size:14px;margin:4px 0}
.how{color:var(--desk-ink2)}
.cap{font-size:13px;color:var(--desk-ink2);margin:14px 0 4px}
.tw{overflow-x:auto;max-width:100%%}
.tw table{border-collapse:collapse;font-size:14px;min-width:100%%}
.tw th,.tw td{border-bottom:1px solid #dde3ec;padding:5px 9px;text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.tw th:first-child,.tw td:first-child{text-align:left}
@media(max-width:600px){.tw th{white-space:normal;vertical-align:bottom}.tw th,.tw td{padding:5px 4px}.tw th:first-child,.tw td:first-child{white-space:normal;font-size:13px;min-width:5.5em;max-width:9em}.tw.short th:first-child,.tw.short td:first-child{min-width:3.2em}.tw.wraps td{white-space:normal}.tw.wide::before{content:"往左滑，右边还有几列";display:block;position:sticky;left:0;font-size:13px;color:var(--desk-ink2)}}
.tw table.cal td,.tw table.cal th{text-align:center;font-size:13px;padding:5px 4px}
@media(min-width:601px){.tw table.cal{table-layout:fixed;width:100%%}.tw table.cal th:first-child{width:7%%}}
.cal td{border:2px solid var(--desk-sheet);background:#f3f5f8}
.cal td:first-child{background:none}
.c1,.tw table.cal td.c1{background:#fbd3d1;color:#1f2937}.c2,.tw table.cal td.c2{background:#d0393a;color:#fff}.c3,.tw table.cal td.c3{background:#8f1a19;color:#fff}
.keys span{display:inline-block;margin:0 6px 4px 0;padding:0 8px;border-radius:4px}
@media(max-width:600px){.tw table.cal td,.tw table.cal th{padding:5px 0;letter-spacing:-.3px}.tw table.cal th:first-child,.tw table.cal td:first-child{min-width:0;font-size:13px}}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:14px 0}
.stat{background:var(--desk-accent-soft);border-radius:12px;padding:10px 12px}
.stat span{display:block;font-size:13px;color:var(--desk-ink2);line-height:1.5}
.stat b{font-size:28px}
.cards{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
.card{border:1px solid #dde3ec;border-top:6px solid;border-radius:10px;padding:8px 14px}
.card h3{display:flex;justify-content:space-between;align-items:center;margin:4px 0}
.card p{font-size:14px;margin:8px 0}
.card i{display:block;font-style:normal;font-weight:600;font-size:13px;color:var(--desk-ink2)}
.card .ours{background:var(--desk-accent-soft);border-radius:8px;padding:6px 8px}
.mark{font-size:13px;font-weight:600;padding:1px 9px;border-radius:999px;background:#e3edf9;color:#0c3a75}
.mark.no{background:#f7ecdc;color:#7a4100}
.formula{background:#f4f6f9;border-radius:10px;padding:10px 14px;font-size:15px;overflow-x:auto}
code{font-size:13px;word-break:break-all}
.book-chart,.book-chart *{max-width:100%%}
@media (max-width:760px){body{padding:0 0 32px}main{margin:0;border-radius:0;padding:14px 14px 28px}.stats{grid-template-columns:repeat(2,1fr)}.cards{grid-template-columns:1fr}h1{font-size:25px}}
"""


def page(n: dict, daily: pd.DataFrame, hb) -> str:
    hb.claim(n["years_within"] >= 2 / 3, "落在里面的年份不少于三分之二")
    p = Page(n, daily, hb)
    body = "".join(
        [
            p.first(),
            p.same_risk(),
            p.what_it_holds(),
            p.cards(),
            p.by_year(),
            p.worst(),
            p.states(),
            p.how_sure(),
            p.lacks(),
            p.borrow(),
            p.sources(),
        ]
    )
    band = page_look.band(
        "review",
        "复核",
        "回头检查已经做过的结果。不改原来的数字和结论。",
        card="IDEA-037",
        day=n["made_on"],
    )
    css = CSS % {"font": page_look.FONT}
    return (
        '<!doctype html>\n<html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>底仓说明书（IDEA-037，复核）</title>"
        f"<style>{page_look.desk_css()}{css}{page_look.wide_css()}</style>{plotly_script()}</head>"
        f"<body>{band}<main><div class='inside'><h1>底仓说明书：旧底仓 M-010 在做什么</h1>"
        f"<p class='small'>只用已经存好的结果写成，没有新回测。{n['made_on']} 做，数据到 {n['last']}。</p>{body}</div></main></body></html>\n"
    )

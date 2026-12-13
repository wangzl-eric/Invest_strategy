# 2026-12-13: created by researcher event-flows (lead goal G119, theme rate-shock).
"""The theme's share report for the owner, in Chinese, from the numbers of this EDA.

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_real_yield_gate/share_page.py --out page.html [--pictures]

The text is ``alpha_research/research/themes/rate-shock/share_report.md``. This script fills its tables and draws it as
one interactive page; ``--pictures`` photographs the charts for the Markdown version. Tables and charts are the ones
``report.py`` makes for ``eda.md``, with their words put into Chinese. A word with no Chinese here, a chart or table out of
order, or one that the contents list leaves out, stops the build.
"""

from __future__ import annotations

import argparse
import html
import re
from pathlib import Path
from typing import Callable, Dict, List, Sequence

import report

ROOT = report.HERE.parents[2]
THEME = ROOT / "alpha_research/research/themes/rate-shock"
TEXT = THEME / "share_report.md"
BLOB = report.BLOB.split("knowledge/")[0] + "alpha_research/research/themes/rate-shock/"

# ---------------------------------------------------------------------------
# Words
# ---------------------------------------------------------------------------

#: whole cells, titles and labels
WORDS = {
    # tables: what the rows and columns are
    "link": "环节",
    "what it says": "说的是什么",
    "measured as": "怎么量",
    "needed": "要求",
    "found": "结果",
    "who": "谁在卖",
    "holders who follow rules sell late": "按规则办事的人晚卖",
    "Treasury futures of two groups, 8 weeks after an alarm, standard deviations": "报警后 8 周，两类机构国债期货净头寸的变化（标准差）",
    "−0.25 or lower": "−0.25 或更低",
    "failed": "没过",
    "held": "过了",
    "pressure": "卖压",
    "volatility rises and forces more selling": "波动变大，逼出更多卖盘",
    "yield volatility after the alarm against before the rise": "报警后的利率波动 ÷ 上涨之前的波动",
    "1.15 or higher in both": "两段年份都到 1.15",
    "trace": "痕迹",
    "the alarm comes in time": "报警来得及",
    "jumps seen; share of the jump already gone": "29 次跳升看到几次；报警时，跳升已经走完多少",
    "at least 22 of 29; at most 50%": "至少 22 次；不超过 50%",
    "**trace**": "**痕迹**",
    "**the rise then goes on**": "**报警之后利率接着涨**",
    "change of the yield over the next 21 sessions, in normal months' moves, against any day": "后 21 个交易日利率变了多少（1 = 平常一个月的波动），和任意一天之后比",
    "above any day": "大于任意一天之后",
    "held, then **failed**": "以前过，后来**没过**",
    "returns": "收益",
    "bonds earn less than cash while the rule is out": "退出期间债券跑输现金",
    "round trips that paid, average payoff, 2012 to 2021": "赚的次数和平均盈亏，2012–2021 年",
    "average above 0": "平均大于 0",
    "alarms": "报警次数",
    "10-year yield over the next 21 sessions, normal months' moves (after any day)": "后 21 个交易日，10 年期利率又走了多少（1 = 平常一个月的波动；括号里是任意一天之后）",
    "the Fed followed: 3-month bill at least 0.25 points higher 63 sessions later (after any day)": "美联储跟着加息：63 个交易日后，国库券利率高出至少 0.25 个点（括号里是任意一天之后）",
    "10-year yield over those 63 sessions: the Fed followed / it did not, points": "这 63 个交易日里 10 年期利率变了多少：跟了 / 没跟，百分点",
    "payoff of a trip when the Fed followed": "跟了的，退出一次的盈亏",
    "payoff when it did not": "没跟的，退出一次的盈亏",
    "**payoff of all trips**": "**全部，退出一次的盈亏**",
    "of it: the same number of days out, at random dates": "其中：同样多的天数，随机挑日子",
    "of it: the timing of the alarm (t)": "其中：报警比随机日子多赚的（t）",
    "at the alarm: inflation / 3-month bill / 10-year above the bill, %": "报警那天：通胀 / 国库券利率 / 10 年期比国库券高多少，%",
    "medians, but for the first two lines": "前两行以外都是中位数",
    "paid": "赚的",
    "lost": "亏的",
    "touch a stretch that gave the idea": "碰到 2013、2018、2021 年那三段（想法的出处）",
    "trips": "次数",
    "mean payoff, all days counted, % of the book": "平均盈亏，全部天数都算，占底仓 %",
    "sessions out": "退出几个交易日",
    "the real yield rose on by, points": "报警后，实际利率又涨了多少，百分点",
    "sessions from the alarm to its top": "从报警到最高点，几个交易日",
    "real yield when the rule went back in, against the alarm, points": "买回那天的实际利率，比报警那天高多少，百分点",
    "10-year yield, the same": "名义 10 年期利率，同上",
    "alarm": "报警日",
    "real yield, month before": "前一个月，实际利率涨了",
    "10-year yield, month before": "前一个月，名义利率涨了",
    "real yield rose on by": "报警后，实际利率又涨",
    "real yield at the return": "买回时的实际利率，比报警日",
    "10-year yield at the return": "买回时的名义利率，比报警日",
    "3-month bill, 63 sessions later": "63 个交易日后，国库券利率变了",
    "payoff": "盈亏",
    "Treasuries": "其中国债",
    "TIPS": "通胀债",
    "credit": "信用债",
    "fund": "基金",
    "share of the book at the alarm": "报警那天占底仓",
    "% for +1 point of real yield": "实际利率涨 1 个点，它涨跌 %",
    "share of the bonds' yield risk": "占债券的利率风险",
    "over cash, % a year": "一年比现金多赚 %",
    "stepping out of it paid": "只退出它，一次的盈亏",
    "share of the loss": "占总亏损",
    "what the rule acts on": "规则管哪一部分",
    "share of the book traded": "动用底仓的",
    "payoff a trip (paid)": "一次的盈亏（赚的次数）",
    "without March 2020": "去掉 2020 年 3 月",
    "after 1x cost": "扣 1 倍成本",
    "after 3x cost": "扣 3 倍成本",
    "at 10% volatility": "调到 10% 波动",
    "Sharpe held / with the rule": "夏普：一直拿着 / 加上规则",
    "**all seven bond funds (the rule as recorded)**": "**七只债券基金（记录的规则）**",
    "only Treasuries (SHY, IEF, TLT)": "只卖国债（SHY、IEF、TLT）",
    "only TIPS (TIP)": "只卖通胀债（TIP）",
    "only credit (LQD, HYG, EMB)": "只卖信用债（LQD、HYG、EMB）",
    "all seven, sell only half": "七只都卖，只卖一半",
    "keep all seven, sell IEF short against them": "七只不动，做空 IEF 对冲",
    "the whole book, stocks and commodities too (sandbox)": "整本底仓，股票和商品也卖（沙盒）",
    "what is changed": "换了什么",
    "at 10% volatility (t)": "调到 10% 波动（t）",
    "**the rule as recorded**": "**记录的规则**",
    "the ordinary 10-year yield as the signal": "信号换成名义 10 年期利率",
    "a window of 10 sessions, not 21": "窗口 10 个交易日，不是 21 个",
    "a window of 42 sessions, not 21": "窗口 42 个交易日，不是 21 个",
    "back in after 21 sessions, whatever the yield does": "21 个交易日后买回，不管利率怎么走",
    "return over cash times": "仓位乘以几倍",
    "volatility": "一年的波动",
    "Sharpe": "夏普",
    "return over cash, a year": "一年比现金多赚",
    "deepest fall": "最大回撤",
    "return over cash / deepest fall": "Calmar：一年多赚的 ÷ 最大回撤",
    # charts
    "plain book": "不择时底仓",
    "recorded book": "带闸门的底仓",
    "below the last high, %": "比前高低多少，%",
    "growth of 1, log scale": "1 块钱变成多少（对数刻度）",
    "the second look ends": "第二次查看到这里",
    "%{text}<br>stepping out paid %{y:+.2f}%<extra></extra>": "%{text}<br>这一次 %{y:+.2f}%<extra></extra>",
    "10-year real yield": "10 年期实际利率",
    "real yield": "实际利率",
    "rise over 21 sessions": "21 个交易日的涨幅",
    "normal month's move": "平常一个月的波动",
    "points": "百分点",
    "all years": "全部年份",
    "%, linear scale": "%，线性刻度",
    "What the rule sold: fund prices, dividends reinvested": "规则卖掉的基金：价格，分红再投资",
    "Fed cuts": "降息",
    "Fed: unlimited buying": "无限量买债",
    "Fed raises rates": "加息",
    "Fed meeting": "议息会议",
}  # fmt: skip
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
DAY = rf"(\d{{1,2}}) ({'|'.join(MONTHS)}) (\d{{4}})"
#: sentences with numbers in them, after the dates have become ISO dates
PATTERNS = (
    (r"(\d{4}) to (\d{4})", r"\1–\2 年"),
    (r"^10-year Treasury, ", "10 年期国债，"),
    (r"^(\d+) of (\d+), (\d+%) \((\d+%)\)$", r"\1/\2，\3（\4）"),
    (r"^(\d+) of (\d+), (.+)$", r"\1/\2，\3"),
    (r"^(\d+) of (\d+); (.+)$", r"\1/\2；\3"),
    (r"(\d+) of (\d+)(?=\))", r"\1/\2"),
    (r" against ", " 对 "),
    (r"年: ", "年："),
    (r"^out (\S+) to (\S+), (\d+) sessions$", r"\1 卖出，\2 买回，\3 个交易日"),
    (r"^10-year Treasury at 10% volatility<br>% of the position, (\d+) of (\d+) paid$", r"10 年期国债，1963–2002 年，调到 10% 波动<br>占仓位的 %，\2 次里 \1 次赚"),
    (r"^The plain book's bond funds<br>% of the book, (\d+) of (\d+) paid$", r"不择时底仓的七只债券基金，2012–2021 年<br>占底仓的 %，\2 次里 \1 次赚"),
    (r"^level, (\S+) = 100, linear scale$", r"\1 收盘 = 100，线性刻度"),
    (r"^(\s*)real yield (\S+)$", r"\1实际利率 \2"),
    (r"^(\d+) calendar days, (\d+) trading days, one dot each; closed days are blank and break the line\. Shaded: the rule is out of bonds, from the close of (\S+) to the close of (\S+)\.$",
     r"\1 个日历日，\2 个交易日，每个交易日一个点；休市的日子留白，线在那里断开。阴影：规则不在债券里，从 \3 收盘到 \4 收盘。"),
)  # fmt: skip
#: what may stay in Latin letters
STAYS = {"SHY", "IEF", "TLT", "TIP", "LQD", "HYG", "EMB", "SPY", "Calmar"}
#: the day comes first in Chinese
DATES = {"%a %-d %b %Y": "%Y-%m-%d %a", "%-d %b %Y": "%Y-%m-%d", "%-d %b": "%Y-%m"}

#: Plotly's own words: month and weekday names on the axes, the buttons over a chart
LOCALE = """
;Plotly.register({moduleType:'locale',name:'zh-CN',dictionary:{'Zoom':'框选放大','Pan':'平移','Zoom in':'放大','Zoom out':'缩小','Reset axes':'还原',
'Download plot as a png':'存成图片','Click to enter X axis title':'','Double-click on legend to isolate one trace':'双击图例只看这一条'},
format:{days:['星期日','星期一','星期二','星期三','星期四','星期五','星期六'],shortDays:['周日','周一','周二','周三','周四','周五','周六'],
months:['1月','2月','3月','4月','5月','6月','7月','8月','9月','10月','11月','12月'],shortMonths:['1月','2月','3月','4月','5月','6月','7月','8月','9月','10月','11月','12月'],date:'%Y-%m-%d'}});
Plotly.setPlotConfig({locale:'zh-CN'});
"""
STYLE = """
.scroll:first-of-type td:nth-child(n+3){min-width:0}.contents li{margin:2px 0}
.contents{background:#fff;border:1px solid #e5e7eb;border-radius:8px;padding:2px 16px 8px}
main>details{background:#fff;border:1px solid #e5e7eb;border-radius:8px;padding:0 12px;margin:10px 0}
.day{white-space:nowrap}
main>details>summary{cursor:pointer;color:#0b61a4;font-size:14px;font-weight:600;padding:11px 0}
"""


def iso(match: re.Match) -> str:
    return f"{match[3]}-{MONTHS.index(match[2]) + 1:02d}-{int(match[1]):02d}"


def zh(text: str) -> str:
    """One cell, title or label in Chinese; an English word that is left stops the build."""
    said = WORDS.get(text)
    if said is None:
        said = re.sub(DAY, iso, text)
        for old, new in PATTERNS:
            said = re.sub(old, new, said)
    plain = re.sub(r"%\{[^}]*\}|<[^>]*>", " ", said)
    left = set(re.findall(r"[A-Za-z]{2,}", plain)) - STAYS
    if left:
        raise ValueError(f"no Chinese for {text!r}: {', '.join(sorted(left))}")
    return said


def table(make: Callable[[], str]) -> str:
    """A table of ``report.py``, cell by cell."""
    lines = []
    for line in make().split("\n"):
        cells = [c.strip() for c in line.strip("|").split("|")]
        keep = all(set(c) <= {"-"} for c in cells)
        lines.append(line if keep else "| " + " | ".join(map(zh, cells)) + " |")
    return "\n".join(lines)


def figure(node, key: str = ""):
    """A Plotly figure with every word a reader can see put into Chinese."""
    if isinstance(node, dict):
        return {k: figure(v, k) for k, v in node.items()}
    if isinstance(node, list):
        if key == "stops":  # [label, lines, view] of each year button
            return [[zh(label), lines, figure(view)] for label, lines, view in node]
        return [figure(v, key) for v in node]
    if isinstance(node, str):
        if key in ("hoverformat", "tickformat", "xaxis2.tickformat"):
            return DATES.get(node, node)
        if key in ("name", "text", "hovertemplate", "ticktext"):
            return zh(node)
    return node


TABLES: Dict[str, Callable[[], str]] = {
    key: (lambda make=report.TABLES[key]: table(make))
    for key in ("failed", "eras", "groups", "each", "holdings", "scope", "tried", "vol_10", "maxdd_10")
}  # fmt: skip
#: charts whose function can write Chinese itself, and charts with dates on the axis, whose words are put into Chinese here
SPEAKING = ("path", "fed", "choices")
DATED = ("trips", "alarms_real", "growth_vol10", "growth_maxdd10")
CHARTS = (*SPEAKING, *DATED)


def day_label(text: str, weekday: int) -> str:
    """``2020-03-18`` as the axis label of an event chart."""
    _, month, day = text.split("-")
    return f"周{'一二三四五六日'[weekday]} {int(month)}-{int(day)}"


def trips() -> Dict[str, dict]:
    groups = report.trip_groups()
    for group in groups.values():
        group["titles"] = [zh(title) for title in group["titles"]]
        group["note"] = zh(group["note"])
        group["days"] = [[d, day_label(d, w), shut, w] for d, _, shut, w in group["days"]]  # fmt: skip
        group["figures"] = [figure(f) for f in group["figures"]]
    return groups


# ---------------------------------------------------------------------------
# Numbers of sections, charts and tables
# ---------------------------------------------------------------------------

CAPTION = re.compile(r"\*\*图 (\d+)　([^*\n]+)\*\*\n\n!\[图 (\d+)\]\(figures/(\w+)\.png\)")


def check_numbers(text: str) -> None:
    """Charts and tables count up in page order, the contents list has each of them under its own section, and every
    number named in the text exists."""
    contents, rest = text.split("**目录**\n", 1)[1].split("\n## ", 1)
    sections = ("## " + rest).split("\n## ")
    sections[0] = sections[0][3:]
    listed = re.findall(r"^(\d+)\. \[([^\]]+)\]\(#([^)]+)\)(.*)$", contents, re.M)
    titles = [s.split("\n", 1)[0] for s in sections]
    if [(t, t) for t in titles] != [(a, b) for _, a, b, _ in listed]:
        raise ValueError("the contents list does not match the sections")
    if [int(n) for n, *_ in listed] != list(range(1, len(listed) + 1)):
        raise ValueError("the contents list is not numbered 1, 2, …")
    made: List[str] = []
    for (_, title, _, says), body in zip(listed, sections):
        here = [
            f"{kind} {n}" for kind, n in re.findall(r"^\*\*(图|表) (\d+)　", body, re.M)
        ]
        if here != re.findall(r"[图表] \d+", says):
            raise ValueError(f"{title}: the contents list says {says}, the section has {here}")  # fmt: skip
        made += here
    for kind in "图表":
        numbers = [int(m[2:]) for m in made if m[0] == kind]
        if numbers != list(range(1, len(numbers) + 1)):
            raise ValueError(f"{kind}: {numbers}")
    for name in set(re.findall(r"[图表] \d+", text)) - set(made):
        raise ValueError(f"{name} is named but does not exist")
    for pair in CAPTION.finditer(text):
        if pair[1] != pair[3]:
            raise ValueError(f"caption 图 {pair[1]} stands over picture {pair[3]}")
    if len(CAPTION.findall(text)) != text.count("!["):
        raise ValueError("a picture has no numbered caption right above it")
    last = [int(n) for n in re.findall(r"第 (?:\d+ 到 )?(\d+) 节", text)]
    if any(n > len(titles) for n in last):
        raise ValueError("a section is named that does not exist")


def room(cells: Sequence[str]) -> float:
    """Width of a table column in em: short cells stay on one line, long ones get about four lines, the heading three."""

    def wide(cell: str) -> float:
        said = html.unescape(re.sub(r"<[^>]+>", "", cell.replace("<br>", "\n")))
        return max(sum(1.0 if ord(c) > 0x2E80 else 0.56 for c in line) for line in said.split("\n"))  # fmt: skip

    longest = max(map(wide, cells[1:]), default=0)
    return round(max(longest if longest <= 8 else min(max(longest / 4, 8), 13), wide(cells[0]) / 3, 2.5), 1)  # fmt: skip


def roomy(match: re.Match) -> str:
    """Chinese may break after any character, so on a phone a column would shrink to two characters a line: each gets its
    width from what is in it, and the table scrolls sideways instead."""
    rows = [re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S) for row in re.findall(r"<tr>(.*?)</tr>", match[0], re.S)]  # fmt: skip
    widths = iter([room(column) for column in zip(*rows)])
    return re.sub(r"<th>", lambda _: f'<th style="min-width:{next(widths)}em">', match[0])  # fmt: skip


def build(text: str) -> str:
    """The share report as one interactive page: numbered sections, numbered charts and panels, all in Chinese."""
    charts = {name: report.plain(report.CHARTS[name]("zh")) for name in SPEAKING}
    for name in DATED:
        charts[name] = figure(report.plain(report.CHARTS[name]()))
        for axis in [a for a in charts[name]["layout"] if a.startswith("xaxis")]:
            # by default Plotly writes "Jan 2013"
            charts[name]["layout"][axis]["tickformatstops"] = [
                {"dtickrange": [None, "M1"], "value": "%Y-%m-%d"},
                {"dtickrange": ["M1", "M12"], "value": "%Y-%m"},
                {"dtickrange": ["M12", None], "value": "%Y"},
            ]
    groups = trips()
    for number, _, _, name in CAPTION.findall(text):
        if name in groups:
            titles = groups[name]["titles"]
            groups[name]["titles"] = [f"图 {number}-{i:02d}　{t}" for i, t in enumerate(titles, 1)]  # fmt: skip
    text = CAPTION.sub(lambda m: f"![图 {m[1]}　{m[2]}](figures/{m[4]}.png)", text)
    text = re.sub(
        r"\*\*目录\*\*\n\n(.+?)\n\n(?=## )",
        lambda m: f'<div class="contents">\n\n**目录**\n\n{m[1]}\n\n</div>\n\n',
        text,
        flags=re.S,
    )
    # the file has a space before such a formula, which GitHub needs to see it; the page does not
    text = re.sub(r"([：，。（；]) (?=\$)", r"\1", text)
    count = iter(range(1, 100))
    text = re.sub(
        r"^## (.+)$",
        lambda m: f'<h2 id="{html.escape(m[1], quote=True)}">{next(count)}. {m[1]}</h2>\n',
        text,
        flags=re.M,
    )
    page = report.page(text, charts, groups, "figures", BLOB, "zh-CN", LOCALE)
    # no line break inside a date; the body ends where the script with the charts begins
    body, script = page.split("<script>", 1)
    body = re.sub(r"<table>.*?</table>", roomy, body, flags=re.S)
    body = re.sub(
        r"(?<![\w/-])(\d{4}-\d{2}-\d{2})(?![\w/-])",
        r'<span class="day">\1</span>',
        body,
    )
    page = f"{body}<script>{script}"
    for old, new in (
        ("</style></head>", STYLE + "</style></head>"),
        ("两份都是英文。", "两份都是英文。链接指向 GitHub 主分支，这个主题的 PR 合并以后才打得开。"),
        ("'This chart needs a browser from 2023 or later (' + err + ').'", "'这张图要 2023 年以后的浏览器才能画（' + err + '）。'"),
    ):  # fmt: skip
        if page.count(old) != 1:
            raise ValueError(f"the page has {page.count(old)} of {old!r}")
        page = page.replace(old, new)
    return page


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, required=True, help="where the page goes")
    parser.add_argument("--pictures", action="store_true", help="also photograph the charts (needs Playwright)")  # fmt: skip
    args = parser.parse_args()
    text = report.fill(TEXT.read_text(encoding="utf-8"), TABLES)
    check_numbers(text)
    TEXT.write_text(text, encoding="utf-8")
    args.out.write_text(re.sub(r"[ \t]+\n", "\n", build(text)), encoding="utf-8")
    if args.pictures:
        (THEME / "figures").mkdir(exist_ok=True)
        report.take_pictures(args.out.resolve(), THEME / "figures", CHARTS, list(report.TRIPS))  # fmt: skip
    print(f"{args.out.name}: {args.out.stat().st_size / 1024:,.0f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

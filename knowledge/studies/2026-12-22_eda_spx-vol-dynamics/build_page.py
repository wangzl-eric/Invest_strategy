"""Build the G251 data-exploration page from the saved results (``data/*.json``, ``data/*.csv``).

2026-12-22, researcher bond-state (Claude). The page is Chinese and stays on this Mac: its charts are CME-derived.
It is written to ``~/PA Investment/研究报告``, never into the repo. Every number in the conclusion box and in a
"说明什么" line is written with ``N()``, which tags it with the saved value it came from; ``check_page.py`` reads the
JSON again and compares.

Usage (repo root): PYTHONPATH=. python knowledge/studies/2026-12-22_eda_spx-vol-dynamics/build_page.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import plotly_script

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OUT = Path.home() / "PA Investment" / "研究报告" / "2026-12-22_标普500_隐含与已实现波动_数据探索.html"
NBER_ANN = "https://www.nber.org/research/business-cycle-dating/business-cycle-dating-committee-announcements"

BLUE, RED, GREY, GREEN, PURPLE = "#0969da", "#cf222e", "#8c959f", "#1a7f37", "#8250df"

#: what happened in each of the worst months, each line with a page that was opened on 2026-12-22 and supports it
_WIKI = "https://en.wikipedia.org/wiki/"
_BIS = "https://www.bis.org/publ/qtrpdf/"
_COVID = (_WIKI + "2020_stock_market_crash", "维基百科：2020 股市崩盘")
EVENTS = {
    "2020-02": ("2 月 20 日起新冠疫情引发暴跌", *_COVID),
    "2020-03": ("新冠疫情暴跌，3 月多次单日大跌", *_COVID),
    "2025-04": (
        "4 月 2 日美国宣布加征关税，4 月 3、4 日大跌",
        _WIKI + "2025_stock_market_crash",
        "维基百科：2025 股市崩盘",
    ),
    "2011-08": (
        "欧元区债务危机，美国主权评级被下调",
        _WIKI + "August_2011_stock_markets_fall",
        "维基百科：2011 年 8 月股市下跌",
    ),
    "2015-08": ("人民币中间价机制改变、走贬，8 月 24 日暴跌", _BIS + "r_qt1509a.htm", "BIS 季报 2015-09"),
    "2018-02": ("2 月 5 日波动率暴涨，做空波动率的产品被迫回补", _BIS + "r_qt1803a.htm", "BIS 季报 2018-03"),
    "2018-10": ("10 月美股抛售，科技股领跌", _BIS + "r_qt1812a.htm", "BIS 季报 2018-12"),
    "2018-12": ("12 月美联储加息，增长担忧和政策不确定", _BIS + "r_qt1903a.htm", "BIS 季报 2019-03"),
    "2019-08": ("8 月初美国宣布新关税，人民币破 7", _BIS + "r_qt1909a.htm", "BIS 季报 2019-09"),
    "2022-04": (
        "4 月大跌：亚马逊财报不及预期，通胀担忧",
        "https://www.bostonglobe.com/2022/04/29/business/tech-stocks-sink-again-nasdaq-having-worst-month-since-2008/",
        "Boston Globe 2022-04-29",
    ),
    "2008-09": ("9 月 15 日雷曼申请破产", _WIKI + "Bankruptcy_of_Lehman_Brothers", "维基百科：雷曼破产"),
    "2008-10": (
        "金融危机，10 月全球股市崩盘",
        _WIKI + "Global_financial_crisis_in_October_2008",
        "维基百科：2008 年 10 月",
    ),
    "2008-11": (
        "金融危机延续，11 月继续大跌",
        _WIKI + "Global_financial_crisis_in_November_2008",
        "维基百科：2008 年 11 月",
    ),
    "2002-07": (
        "2002 年熊市，会计丑闻",
        _WIKI + "Stock_market_downturn_of_2002",
        "维基百科：2002 年股市下跌",
    ),
}


def load(name: str) -> dict:
    return json.loads((DATA / f"{name}.json").read_text())


J = {
    n: load(n)
    for n in (
        "meta",
        "panel1",
        "panel1b",
        "panel2",
        "panel3",
        "panel4",
        "panel5",
        "panel6",
        "panel7",
    )
}


# ----------------------------------------------------------------------------------------------- numbers and formatting
def value(path: str):
    """``panel1.es.gap_mean`` -> the saved value; ``a|-|b`` is the difference of two."""
    if "|-|" in path:
        a, b = path.split("|-|")
        return value(a) - value(b)
    x, parts, i = J, path.split("."), 0
    while i < len(parts):
        if isinstance(x, list):
            x, i = x[int(parts[i])], i + 1
            continue
        for j in range(
            len(parts), i, -1
        ):  # a key may itself hold a dot: take the longest that exists
            k = ".".join(parts[i:j])
            if k in x:
                x, i = x[k], j
                break
        else:
            raise KeyError(path)
    return x


def render(x, fmt: str, scale: float, absolute: bool) -> str:
    v = x * scale
    return format(abs(v) if absolute else v, fmt)


def N(
    path: str,
    fmt: str = ".1f",
    scale: float = 1.0,
    absolute: bool = False,
    unit: str = "",
) -> str:
    """A number of a conclusion or "说明什么" line, tagged with where it came from."""
    shown = render(value(path), fmt, scale, absolute) + unit
    return (
        f'<span data-src="{path}" data-fmt="{fmt}" data-scale="{scale}" data-abs="{int(absolute)}" '
        f'data-unit="{unit}">{shown}</span>'
    )


def P(path: str, digits: int = 0) -> str:
    return N(path, f".{digits}f", 100.0, unit="%")


def need(condition: bool, words: str) -> None:
    """A sentence whose words (most, about a third, dearer) rest on a comparison: stop if the data say otherwise."""
    if not condition:
        raise AssertionError(
            f"the page's words do not match the saved results: {words}"
        )


def f1(x, k=1):
    return "—" if x is None or not np.isfinite(x) else f"{x:.{k}f}"


def fs(x, k=1):
    return "—" if x is None or not np.isfinite(x) else f"{x:+.{k}f}"


def fp(x, k=0):
    return "—" if x is None or not np.isfinite(x) else f"{x * 100:.{k}f}%"


def fi(x):
    return "—" if x is None else f"{int(x)}"


class Labels:
    def __init__(self):
        self.n: dict = {}

    def __call__(self, kind: str, sec: int) -> str:
        self.n[(kind, sec)] = self.n.get((kind, sec), 0) + 1
        return f"{kind} {sec}.{self.n[(kind, sec)]}"


LAB = Labels()


def tbl(sec, title, head, rows, how, means, kind="") -> str:
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    k = f"<p class='kind'>{kind}</p>" if kind else ""
    return (
        f"<p class='cap'>{LAB('表', sec)}　{title}</p>{k}<div class='wide'><table><thead><tr>{h}</tr></thead>"
        f"<tbody>{b}</tbody></table></div><p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
    )


def fig_html(sec, title, fig, how, means, kind="", height=360) -> str:
    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, sans-serif", size=11),
        margin=dict(l=44, r=10, t=28, b=60),
        height=height,
        legend=dict(orientation="h", y=-0.18, x=0, yanchor="top"),
        hovermode="x unified",
    )
    div = fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        config={"displaylogo": False, "responsive": True},
    )
    k = f"<p class='kind'>{kind}</p>" if kind else ""
    return (
        f"<p class='cap'>{LAB('图', sec)}　{title}</p>{k}{div}"
        f"<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
    )


def notation(rows) -> str:
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (
        "<section class='notation'><p class='cap'>符号说明</p><div class='wide'><table><thead><tr><th>符号</th><th>读法</th>"
        f"<th>意思</th><th>单位</th><th>例子（真实数据）</th></tr></thead><tbody>{b}</tbody></table></div></section>"
    )


def a(url: str, text: str) -> str:
    return f'<a href="{url}">{text}</a>'


def lines(series: list, ytitle: str) -> go.Figure:
    fig = go.Figure()
    for name, x, y, color, dash in series:
        fig.add_scatter(
            x=x,
            y=y,
            name=name,
            mode="lines",
            line=dict(color=color, width=1.6, dash=dash),
        )
    fig.update_yaxes(title_text=ytitle)
    return fig


def stacked(panels: list, shared_y: bool = False) -> go.Figure:
    """One row per panel, each with its own axis (one scale per chart); ``panels`` = [(title, [traces])]."""
    fig = make_subplots(
        rows=len(panels),
        cols=1,
        shared_xaxes=True,
        shared_yaxes="all" if shared_y else False,
        vertical_spacing=0.09,
        subplot_titles=[t for t, _ in panels],
    )
    for i, (_, traces) in enumerate(panels, start=1):
        for t in traces:
            fig.add_trace(t, row=i, col=1)
    return fig


# --------------------------------------------------------------------------------------------------------------- data
def csv(name: str, index: str) -> pd.DataFrame:
    f = pd.read_csv(DATA / name)
    return f.set_index(pd.DatetimeIndex(pd.to_datetime(f[index]))).drop(columns=index)


DAILY = csv("es_daily.csv", "date")
STATE = pd.read_csv(DATA / "monthly_state.csv")
STATE.index = pd.PeriodIndex(STATE["month"], freq="M")
HAVE = DAILY.dropna(subset=["atm_iv_30"])
FIRSTS = HAVE.groupby(HAVE.index.to_period("M")).head(1)


# -------------------------------------------------------------------------------------------------- section 0: summary
def head_box() -> str:
    p1 = J["panel1"]
    need(
        p1["es"]["buyer_ahead_share"] < 0.5
        and p1["vix_spy_1993"]["buyer_ahead_share"] < 0.5,
        "卖方多数月份赚",
    )
    need(p1["es"]["gap_median"] > 0 and p1["es"]["gap_skew"] < -1, "中位为正、左偏")
    need(p1["es"]["rv_next_rms"] > p1["es"]["iv_rms"], "方差口径下平值卖方整体落后")
    need(
        p1["es_without_2020"]["rv_next_rms"] < p1["es_without_2020"]["iv_rms"],
        "去掉 2020 后卖方领先",
    )
    need(p1["vix_spy_1993"]["iv_rms"] > p1["vix_spy_1993"]["rv_next_rms"], "VIX 口径卖方领先")
    r = J["panel2"]["iv_reaction"]["all"]
    need(r["iv_points_per_1pct_down"] > r["iv_points_per_1pct_up"], "下跌时升得比上涨时降得多")
    z = J["panel7"]
    need(z["zb"]["gap_mean_over_sd"] > z["es"]["gap_mean_over_sd"], "国债保险单位风险更贵")
    need(
        z["es"]["iv_over_rv_next_median"] > z["zb"]["iv_over_rv_next_median"], "按比率股指更贵"
    )
    t = J["panel3"]["all"]
    need(t["run_length_median"] <= 5, "倒挂多数很短")
    return f"""
<div class="box">
<p><b>平时隐含波动比之后一个月的实现波动高一点，卖保险的多数月份赚；亏的月份亏得很大，把 2020 年算进去，平值期权这几年累计是买方占优。</b></p>
<p><b>出事时隐含当天就跳，中位第 {N('panel2.event_medians.first.iv_peak_k.median', '.0f')} 天见顶、半衰期 {N('panel2.event_medians.first.iv_half_life.median', '.0f')} 天；过去 21 天的实现波动慢得多，部分原因是 21 天平均本来就慢。</b></p>
<ul>
<li><b>水平：</b>ES 平值 30 天隐含减之后 21 个交易日的实现，中位 {N('panel1.es.gap_median', '+.1f')} 点、平均 {N('panel1.es.gap_mean', '+.1f')} 点；
{N('panel1.es.months', '.0f')} 个月里买方占优 {P('panel1.es.buyer_ahead_share')}。最差 {N('panel1.es.worst5_count', '.0f')} 个月平均 {N('panel1.es.worst5_mean', '+.1f')} 点（表 3.1）。</li>
<li><b>两把尺子：</b>VIX 包含价外期权的价格，比平值贵：同样这些月份差是 {N('panel1.vix_spy_same_months_as_es.gap_mean', '+.1f')} 点；从 1993 年起是 {N('panel1.vix_spy_1993.gap_mean', '+.1f')} 点。</li>
<li><b>换成方差口径：</b>平值隐含的均方根 {N('panel1.es.iv_rms')}，实现 {N('panel1.es.rv_next_rms')}，买方合计赢过卖方；去掉 2020-02-20 到 04-30 后是 {N('panel1.es_without_2020.iv_rms')} 对 {N('panel1.es_without_2020.rv_next_rms')}（表 3.2）。</li>
<li><b>谁先动：</b>ES 单日跌 3% 以上、且之前 21 天没有过的 {N('panel2.event_medians.first.days', '.0f')} 次，隐含当天中位跳 {N('panel2.event_medians.first.iv_jump_median')} 点；
指数跌 1% 隐含升约 {N('panel2.iv_reaction.all.iv_points_per_1pct_down')} 点，涨 1% 只降约 {N('panel2.iv_reaction.all.iv_points_per_1pct_up', absolute=True)} 点（第 5 节）。</li>
<li><b>期限和偏斜：</b>{P('panel3.all.inverted_share')} 的日子近端比远端贵，多数很短；认沽比认购贵的日子占 {P('panel4.all.put_over_call_share')}，水平越高贵得越多（按点数），按占平值的比例则基本不随水平变（第 6、7 节）。</li>
<li><b>和国债比：</b>按比率看股指保险更贵（隐含÷实现中位 {N('panel7.es.iv_over_rv_next_median', '.2f')} 对 {N('panel7.zb.iv_over_rv_next_median', '.2f')}）；
按每一单位风险看国债保险更贵（差的均值÷标准差 {N('panel7.zb.gap_mean_over_sd', '.2f')} 对 {N('panel7.es.gap_mean_over_sd', '.2f')}）（第 10 节）。</li>
</ul>
<p class="kind">这一页是数据探索，不是回测：只描述数据本身和同期关系，没有用“当时已知的状态”去看“之后能赚多少”，所以没有花计数的看数。
数据读到 2025-09-30。CME 期权的数字和图只留在这台电脑上。隐含波动表是我们从已签收的期权结算价算出来的，这张表本身还没有单独签收。</p>
</div>"""


# -------------------------------------------------------------------------------------------------- sections 1 and 2
def section_product() -> str:
    d = FIRSTS.loc["2011-08-01":"2011-08-31"].iloc[0]
    rows = [
        [
            "ES 平值 30 天隐含",
            "平值认购和认沽的价格反推",
            "CME E-mini 期权结算价",
            "2010-06 起",
            "接近“买一个跨式”的价格",
        ],
        [
            "VIX",
            "一串价外认沽、认购的价格加权",
            "FRED VIXCLS（源自 Cboe）",
            "1993-01 起用",
            "接近“买方差”的价格，含价外的贵",
        ],
    ]
    block1 = notation(
        [
            [
                "IV<sub>t</sub>",
                "I-V",
                "第 t 天的隐含波动（年化）",
                "波动点",
                f"{d.name.date()}：{d['atm_iv_30']:.1f}",
            ],
            [
                "RV<sub>过去</sub>",
                "R-V",
                "到第 t 天为止 21 个交易日的实现波动",
                "波动点",
                f"同一天：{d['rv_past']:.1f}",
            ],
            [
                "RV<sub>t+1…t+21</sub>",
                "R-V 之后",
                "之后 21 个交易日的实现波动",
                "波动点",
                f"同一天之后：{d['rv_next']:.1f}",
            ],
            ["r", "r", "一天的对数收益（ES 持有合约）", "小数", "−0.03 就是跌约 3%"],
            [
                "gap<sub>t</sub>",
                "gap",
                "隐含减之后的实现；大于 0 卖方占优",
                "波动点",
                f"同一天：{d['atm_iv_30'] - d['rv_next']:+.1f}",
            ],
        ]
    )
    block2 = tbl(
        1,
        "两把隐含波动的尺子",
        ["尺子", "怎么来的", "数据", "起点", "读法"],
        rows,
        "两行是两种不同的价格，不能直接相减说明谁错了。",
        "问 SPX 期权，两把尺子都要看：平值是跨式买卖者面对的价格，VIX 是买方差者面对的价格，后者含价外期权的贵。",
    )
    return f"""
<h2 id="s1">1. 产品：在比什么</h2>
<p>指数期权是给指数价格买的保险。<b>隐含波动</b>是保险价格换算出的“市场预期今后一个月每年波动多少”；<b>实现波动</b>是事后真的发生的波动。
卖保险的人收的是隐含，赔的是实现。买主是必须限制亏损的资金（养老金、保险、结构化产品发行方）；卖方是愿意承担尾部风险的人。
亏钱的时候是赔案一起来的时候。</p>
<p>同一天 t 的隐含对应的是<b>之后</b> 30 天，所以它要分开跟两个数比：过去 21 个交易日的实现（市场当时看到了什么），之后 21 个交易日的实现（卖方实际付了什么）。两个从不混在一个数里。</p>
<div class="formula">实现波动 RV = √(252 × 21 天里 r² 的平均) × 100　　差 gap<sub>t</sub> = IV<sub>t</sub> − RV<sub>t+1…t+21</sub></div>
{block1}
{block2}
<p>这里的期权是 ES（E-mini 标普 500 期货）期权，跟 SPX 现货期权价格几乎相同但合约不同；本页说的“SPX 期权”都指它和 VIX。</p>"""


def section_data() -> str:
    rows = [
        [
            "ES 期权隐含波动（30/60/90 天平值、25-delta 认沽和认购）",
            "2010-06-07 到 2025-09-30",
            "我们从已签收的结算价算出；这张特征表没有单独签收",
        ],
        ["ES 期货持有合约日收益（实现波动）", "同上", "CME 数据，已签收"],
        ["SPY 日开、收盘和分红（长历史、隔夜分解）", "1993-01-29 起", "yfinance，已签收"],
        [
            "VIX、Baa − 10 年国债、10 年期国债收益率、CPI",
            "1993 年起（CPI 从 1992 起算同比）",
            "FRED，数据湖里已签收（WARN）的序列，按观测日期对齐",
        ],
        ["OZB 期权隐含和 ZB 实现（国债）", "2010-07 起", "IDEA-080 的日度文件，期权结算价已签收（WARN）"],
        ["NBER 衰退日期和宣布日期", "1993 年起的三次", a(NBER_ANN, "NBER 公告")],
    ]
    miss = "、".join(J["meta"]["es_sessions_without_iv"])
    block1 = tbl(
        2,
        "用了什么",
        ["数据", "区间", "来源和签收"],
        rows,
        "一行一种数据。月度数字每月取第一个交易日一次（和纽交所日历对过）。",
        f"份量最重的是第一行：它是我们自己算的表。有 {N('meta.es_sessions_without_iv_count', '.0f')} 个交易日没有隐含（清单见表下方）；2010 年 6 月取 6 月 7 日（数据起点），2022 年 8 月取 8 月 2 日。",
    )
    return f"""
<h2 id="s2">2. 数据</h2>
{block1}
<p class="kind">没有隐含的交易日：{miss}。</p>"""


# ------------------------------------------------------------------------------------------------------ section 3
def section_level() -> str:
    p1 = J["panel1"]
    fig = lines(
        [
            ("隐含（30 天平值）", FIRSTS.index, FIRSTS["atm_iv_30"], BLUE, None),
            ("过去 21 天实现", FIRSTS.index, FIRSTS["rv_past"], GREY, "dot"),
            ("之后 21 天实现", FIRSTS.index, FIRSTS["rv_next"], RED, None),
        ],
        "波动点（年化）",
    )
    gap = (FIRSTS["atm_iv_30"] - FIRSTS["rv_next"]).dropna()
    bar = go.Figure()
    bar.add_bar(
        x=gap.index,
        y=gap,
        marker_color=[BLUE if v >= 0 else RED for v in gap],
        name="隐含 − 之后实现",
    )
    bar.update_yaxes(title_text="波动点")
    vix_gap = (STATE["gap_next"]).dropna()
    hist = stacked(
        [
            (
                "ES 平值（2010 起）",
                [
                    go.Histogram(
                        x=gap,
                        xbins=dict(start=-60, end=30, size=2),
                        marker_color=BLUE,
                        name="ES",
                    )
                ],
            ),
            (
                "VIX 对 SPY（1993 起）",
                [
                    go.Histogram(
                        x=vix_gap,
                        xbins=dict(start=-60, end=30, size=2),
                        marker_color=PURPLE,
                        name="VIX",
                    )
                ],
            ),
        ]
    )
    hist.update_xaxes(title_text="隐含 − 之后实现（波动点）", row=2, col=1)
    cols = [
        ("ES 平值", "es"),
        ("ES 去掉 2020", "es_without_2020"),
        ("ES，之后 30 日历天", "es_next_30_calendar_days"),
        ("VIX 1993 起", "vix_spy_1993"),
        ("VIX 去掉 2020", "vix_spy_1993_without_2020"),
        ("VIX 去掉 2007-06…2010-12", "vix_spy_1993_without_2007_2010"),
        ("VIX 只取 ES 那些月", "vix_spy_same_months_as_es"),
    ]
    head = [""] + [n for n, _ in cols]
    metric = [
        ("月数", lambda c: fi(c["months"])),
        ("隐含均值", lambda c: f1(c["iv_mean"])),
        ("之后实现均值", lambda c: f1(c["rv_next_mean"])),
        ("之后实现中位", lambda c: f1(c["rv_next_median"])),
        ("差 均值", lambda c: fs(c["gap_mean"], 2)),
        ("差 中位", lambda c: fs(c["gap_median"], 2)),
        ("差 标准差", lambda c: f1(c["gap_sd"])),
        ("差 偏度", lambda c: f1(c["gap_skew"])),
        ("差 5% 分位", lambda c: fs(c["gap_q05"])),
        ("差 95% 分位", lambda c: fs(c["gap_q95"])),
        ("最差 5% 月的均值", lambda c: fs(c["worst5_mean"])),
        ("最差一个月", lambda c: fs(c["gap_min"])),
        ("买方占优月数", lambda c: fi(c["buyer_ahead_months"])),
        ("买方占优占比", lambda c: fp(c["buyer_ahead_share"])),
        ("隐含低于过去实现的占比", lambda c: fp(c["iv_below_rv_past_share"])),
    ]
    rows = [[n] + [f(p1[k]) for _, k in cols] for n, f in metric]
    var_rows = [
        [
            n,
            f1(p1[k]["iv_rms"]),
            f1(p1[k]["rv_next_rms"]),
            f1(p1[k]["variance_buyer_total_over_seller_total"], 2),
        ]
        for n, k in cols
    ]
    need(p1["es"]["worst5_mean"] < -3 * p1["es"]["gap_median"], "左尾远大于中位")
    need(p1["es"]["variance_buyer_total_over_seller_total"] > 1, "ES 方差口径买方合计更大")
    block1 = fig_html(
        3,
        "每月第一个交易日：隐含、过去实现、之后实现（ES）",
        fig,
        "蓝线是当天的价格，灰点线是当天能看到的过去，红线是之后发生的。红线在蓝线上面的月份是买方赢。",
        "蓝线大多数时候压着红线走一点点上方；2011、2015、2018、2020、2025 出事的月份红线猛地冲到蓝线上面，蓝线事后才追上。",
    )
    block2 = fig_html(
        3,
        "差 = 隐含 − 之后 21 天实现（ES，每月一次）",
        bar,
        "蓝柱向上是卖方赢，红柱向下是买方赢，高度是波动点。",
        f"小赢多、大亏少：最差的一个月 {N('panel1.es.gap_min', '+.1f')} 点，是中位 {N('panel1.es.gap_median', '+.1f')} 点的很多倍。",
        height=300,
    )
    block3 = fig_html(
        3,
        "差的分布",
        hist,
        "横轴是差，竖轴是月数；每格 2 点。左边那条长尾是亏大的月份。上下两图的横轴相同，竖轴不同。",
        f"两种尺子形状一样：中间偏右、左尾很长（偏度 ES {N('panel1.es.gap_skew', '.1f')}，VIX {N('panel1.vix_spy_1993.gap_skew', '.1f')}）。VIX 整体右移，是因为它本身含价外期权的价格。",
        height=420,
    )
    block4 = tbl(
        3,
        "差的统计，含去掉大段的版本",
        head,
        rows,
        "一列一种样本。“去掉 2020”指拿掉 2020-02-20 到 04-30；观测不足 1,000 个，尾部取最差的 5%。",
        f"ES 平值去掉 2020 后，差均值只从 {N('panel1.es.gap_mean', '+.2f')} 变到 {N('panel1.es_without_2020.gap_mean', '+.2f')} 点，但最差 5% 的均值从 {N('panel1.es.worst5_mean')} 变到 {N('panel1.es_without_2020.worst5_mean')}，方差口径的结论也反过来（表 3.2）。VIX 尺子上去掉任一大段，买方占优的比例都在 {P('panel1.vix_spy_1993_without_2007_2010.buyer_ahead_share')} 左右。",
    )
    block5 = tbl(
        3,
        "换成方差口径",
        ["样本", "隐含的均方根", "之后实现的均方根", "买方合计 ÷ 卖方合计"],
        var_rows,
        "均方根是先平方、求平均、再开根。最后一列大于 1 表示按方差算买方累计赢得更多。用点数比较时，VIX 即使价格公道也会显得偏高，因为它的平方才对应未来方差。",
        f"按方差算，平值期权这几年累计是买方占优（{N('panel1.es.variance_buyer_total_over_seller_total', '.2f')} 倍），去掉 2020 后反过来（{N('panel1.es_without_2020.variance_buyer_total_over_seller_total', '.2f')} 倍）。“卖方多数月份赚”不等于“卖方累计赚得多”。",
    )
    return f"""
<h2 id="s3">3. 水平和差：保险卖贵了多少</h2>
{block1}
{block2}
{block3}
{block4}
{block5}"""


# ------------------------------------------------------------------------------------------------------ section 4
def section_night() -> str:
    b = J["panel1b"]
    years = sorted(int(y) for y in b["by_year"])
    bar = go.Figure()
    bar.add_bar(
        x=years,
        y=[100 * b["by_year"][str(y)]["night_share"] for y in years],
        marker_color=BLUE,
        name="隔夜占比",
    )
    bar.update_yaxes(title_text="%")
    cols = [
        ("全部", "all"),
        ("1996 起", "from_1996"),
        ("去掉 2020", "without_2020"),
        ("去掉 2007-06…2010-12", "without_2007_2010"),
        ("两段都去掉", "without_both"),
        ("2017 前", "before_2017"),
        ("2017–2021", "2017_2021"),
        ("2017–2021 去掉 2020", "2017_2021_without_2020"),
        ("2022 起", "2022_on"),
    ]
    rows = [
        [
            n,
            fi(b[k]["days"]),
            fp(b[k]["night_share"]),
            fp(b[k]["day_share"]),
            f1(b[k]["vol_total"]),
            f1(b[k]["vol_night"]),
            f1(b[k]["vol_day"]),
        ]
        for n, k in cols
    ]
    need(0.25 < b["all"]["night_share"] < 0.4, "隔夜约三分之一")
    block1 = notation(
        [
            ["n", "n", "前收到开盘的对数收益", "小数", "2020 年隔夜跳空很大"],
            ["d", "d", "开盘到收盘的对数收益", "小数", "开盘到收盘涨跌"],
            ["Σ n²", "求和", "区间内 n 的平方加起来", "小数", "占比用它和 Σ d² 比"],
        ]
    )
    block2 = fig_html(
        4,
        "每年的隔夜方差占比（SPY）",
        bar,
        "一根柱是一年。早年（1993–1995）有一些日子开盘价正好等于前收（1993 年最多），那几年隔夜会被低估。",
        f"隔夜大约占三分之一（{P('panel1b.all.night_share')}），2010 年后除 2018 年外每年都在三成以上；最高是 2020 年。",
        height=300,
    )
    block3 = tbl(
        4,
        "隔夜和日内，含去掉大段的版本",
        ["样本", "天数", "隔夜占比", "日内占比", "总波动", "隔夜波动", "日内波动"],
        rows,
        "波动是年化的波动点；两段指 2020-02-20…04-30 和 2007-06…2010-12。",
        f"去掉两大段后隔夜占 {P('panel1b.without_both.night_share')}。2017–2021 整段是 {P('panel1b.2017_2021.night_share')}，去掉 2020 那一段是 {P('panel1b.2017_2021_without_2020.night_share')}：高占比主要来自那一段。",
    )
    return f"""
<h2 id="s4">4. 隔夜和日内：波动什么时候发生</h2>
<p>用 SPY：隔夜 = 前一天收盘到今天开盘（分红算在隔夜里，因为价格在开盘时除掉），日内 = 开盘到收盘。占比 = 各自收益平方和 ÷ 两者之和。</p>
<div class="formula">隔夜占比 = Σ n² ÷ (Σ n² + Σ d²)</div>
{block1}
{block2}
{block3}"""


# ------------------------------------------------------------------------------------------------------ section 5
def section_order() -> str:
    p = J["panel2"]
    med = p["event_medians"]
    offs = list(range(-5, 61))

    def path(set_name, key):
        return [p["average_paths"][set_name][key][str(k)] for k in offs]

    panels = []
    for title, key in (("每簇第一天", "first"), ("每簇第一天，去掉 2020", "first_without_2020")):
        n = p["average_paths"][key]["n"]
        panels.append(
            (
                f"{title}（{n} 次）",
                [
                    go.Scatter(
                        x=offs,
                        y=path(key, "iv"),
                        name="隐含",
                        line=dict(color=BLUE),
                        legendgroup="iv",
                        showlegend=key == "first",
                    ),
                    go.Scatter(
                        x=offs,
                        y=path(key, "rv_past"),
                        name="过去 21 天实现",
                        line=dict(color=GREY, dash="dot"),
                        legendgroup="rv",
                        showlegend=key == "first",
                    ),
                ],
            )
        )
    fig = stacked(panels, shared_y=True)
    fig.update_xaxes(title_text="离大跌日的交易日数（0 = 当天）", row=2, col=1)
    buckets = p["iv_reaction"]["all"]["median_change_by_day_return"]
    names = [
        "≤−3%",
        "−3…−2",
        "−2…−1",
        "−1…−0.25",
        "±0.25",
        "0.25…1",
        "1…2",
        "2…3",
        ">3%",
    ]
    vals = [v["median_div"] for v in buckets.values()]
    days = [v["days"] for v in buckets.values()]
    bar = go.Figure()
    bar.add_bar(
        x=names,
        y=vals,
        marker_color=[RED if v > 0 else BLUE for v in vals],
        text=[f"{d} 天" for d in days],
        name="隐含当天变化中位数",
    )
    bar.update_yaxes(title_text="波动点")
    bar.update_xaxes(title_text="当天 ES 涨跌")
    rows = []
    for lab, key in (
        ("全部事件日", "all"),
        ("每簇第一天", "first"),
        ("第一天，去掉 2020", "first_without_2020"),
    ):
        m = med[key]
        rows.append(
            [
                lab,
                fi(m["days"]),
                f1(m["iv_jump_median"]),
                fi(m["iv_over_rv_past_on_the_day"]),
                f1(m["k_iv_under_rv_past"]["median"]),
                f"{m['k_iv_back_to_before']['median']:g}（{m['k_iv_back_to_before']['n']} 次回到过）",
                f1(m["iv_peak_k"]["median"]),
                f1(m["iv_half_life"]["median"]),
                f1(m["rv_peak_k"]["median"]),
                f1(m["rv_half_life"]["median"]),
            ]
        )
    ev_rows = [
        [
            e["date"],
            f1(e["es_ret_pct"]),
            "是" if e["first_of_cluster"] else "",
            f1(e["iv_before"]),
            f1(e["iv_day"]),
            f1(e["rv_past_day"]),
            fi(e["k_iv_under_rv_past"]),
            fi(e["iv_peak_k"]),
            fi(e["iv_half_life"]),
            fi(e["rv_peak_k"]),
        ]
        for e in p["events"]
    ]
    ar = p["ar1_monthly"]
    r = p["iv_reaction"]
    reg_rows = [
        [
            n,
            fi(r[k]["days"]),
            f"{r[k]['iv_points_per_1pct_down']:.2f}（t {r[k]['t_down']:.1f}）",
            f"{r[k]['iv_points_per_1pct_up']:.2f}（t {abs(r[k]['t_up']):.1f}）",
            f1(r[k]["r2"], 2),
        ]
        for n, k in (("全部", "all"), ("去掉 2020", "without_2020"))
    ]
    ar_rows = [
        [n, fi(ar[k]["n"]), f1(ar[k]["phi"], 2), f1(ar[k]["half_life_months"], 1)]
        for n, k in (
            ("隐含（每月第一天）", "iv"),
            ("隐含，去掉 2020", "iv_without_2020"),
            ("实现（日历月）", "rv"),
            ("实现，去掉 2020", "rv_without_2020"),
        )
    ]
    need(
        med["first"]["iv_peak_k"]["median"] < med["first"]["rv_peak_k"]["median"],
        "隐含先见顶",
    )
    need(
        r["all"]["iv_points_per_1pct_down"] > r["all"]["iv_points_per_1pct_up"], "下跌升得多"
    )

    def ev_table() -> str:
        return tbl(
            5,
            f"每一个 ES 单日跌 3% 以上的日子（{len(ev_rows)} 天）",
            [
                "日期",
                "ES 当天 %",
                "簇首",
                "前一天隐含",
                "当天隐含",
                "当天过去实现",
                "几天后隐含低于过去实现",
                "隐含几天见顶",
                "隐含半衰期",
                "实现几天见顶",
            ],
            ev_rows,
            "簇首 = 之前 21 个交易日里没有另一个这样的日子。— 表示 60 天内没有发生（2010-06-29 之前没有数据算过去实现）。",
            "事件很扎堆：2020、2022、2011 三年占了大部分，所以中位数只按簇首那几次看更干净。",
        )

    block1 = fig_html(
        5,
        "大跌日前后隐含和过去 21 天实现的平均路径",
        fig,
        "横轴 0 是大跌那天。上下两图同一竖轴。灰线在峰值时远高于蓝线，是因为它把前 21 天的大跌都平均在里面。",
        f"蓝线当天就跳到高点附近，之后回落；灰线要慢慢爬，约第 {N('panel2.event_medians.first.rv_peak_k.median', '.0f')} 天见顶。这部分是 21 天平均本来就慢，不是市场“反应慢”。",
        height=520,
    )
    block2 = tbl(
        5,
        "时间点的中位数（交易日）",
        [
            "样本",
            "次数",
            "当天隐含跳升（点）",
            "当天隐含高于过去实现",
            "隐含低于过去实现",
            "隐含回到事前",
            "隐含见顶",
            "隐含半衰期",
            "实现见顶",
            "实现半衰期",
        ],
        rows,
        "从大跌日数起的交易日数。“隐含低于过去实现”很快发生，一部分是机械的：过去实现被大跌抬高了。",
        f"隐含当天跳约 {N('panel2.event_medians.first.iv_jump_median')} 点，中位第 {N('panel2.event_medians.first.iv_peak_k.median', '.0f')} 天见顶，半衰期 {N('panel2.event_medians.first.iv_half_life.median', '.0f')} 天；{N('panel2.event_medians.first.days', '.0f')} 次里有 {N('panel2.event_medians.first.k_iv_back_to_before.n', '.0f')} 次在 60 天内回到事前水平，这些的中位是 {N('panel2.event_medians.first.k_iv_back_to_before.median', '.1f')} 天。",
    )
    block3 = ev_table()
    block4 = fig_html(
        5,
        "指数当天涨跌越大，隐含变化越大",
        bar,
        "一根柱是一档涨跌里隐含当天变化的中位数（点）；柱上写的是天数。",
        f"跌 3% 以上当天升约 {N('panel2.iv_reaction.all.median_change_by_day_return.(-inf, -3.0].median_div', '.1f')} 点，涨 3% 以上只降约 {N('panel2.iv_reaction.all.median_change_by_day_return.(3.0, inf].median_div', '.1f', absolute=True)} 点。",
        height=320,
    )
    block5 = notation(
        [
            ["ΔIV", "delta I-V", "隐含波动当天的变化", "波动点", "正数 = 隐含升了"],
            ["ret", "ret", "ES 当天涨跌幅", "%", "−2 就是跌 2%"],
            [
                "b<sub>跌</sub>",
                "b 跌",
                "指数跌 1%，隐含平均升多少",
                "波动点",
                f"{r['all']['iv_points_per_1pct_down']:.2f}",
            ],
            [
                "b<sub>涨</sub>",
                "b 涨",
                "指数涨 1%，隐含平均降多少",
                "波动点",
                f"{r['all']['iv_points_per_1pct_up']:.2f}",
            ],
        ]
    )
    block6 = tbl(
        5,
        "同一天的回归（Newey-West 标准误，滞后 5）",
        ["样本", "天数", "跌 1% 升", "涨 1% 降", "R²"],
        reg_rows,
        "t 值越大越不像偶然；R² 是涨跌能解释隐含变化的几成。",
        f"涨跌能解释约 {P('panel2.iv_reaction.all.r2')} 的隐含日变化，而且不对称：跌时反应比涨时大。",
    )
    block7 = tbl(
        5,
        "月度 AR(1) 半衰期（单位：月）",
        ["序列", "月数", "phi", "半衰期"],
        ar_rows,
        "phi 是上个月对这个月的记忆，越接近 1 记得越久；半衰期 = ln0.5 ÷ ln phi。",
        f"隐含的半衰期约 {N('panel2.ar1_monthly.iv.half_life_months')} 个月，实现约 {N('panel2.ar1_monthly.rv.half_life_months')} 个月；两者不是同样的量法（隐含是一个时点读数，实现是含噪声的月度值），别直接比快慢。",
    )
    return f"""
<h2 id="s5">5. 出事时谁先动</h2>
<p>大跌日 = ES 单日跌 3% 或更多。半衰期 = 从峰值回到“峰值和事发前一天水平的一半”所用的交易日数。这里只看波动率本身怎么走，<b>不看指数之后的涨跌</b>。</p>
{block1}
{block2}
<details><summary>逐日清单</summary>{block3}</details>
{block4}
<div class="formula">ΔIV = a + b<sub>跌</sub> × min(ret, 0) + b<sub>涨</sub> × max(ret, 0)</div>
{block5}
{block6}
{block7}"""


# ------------------------------------------------------------------------------------------------------ section 6
def section_term() -> str:
    t = J["panel3"]
    slope = (HAVE["atm_iv_90"] - HAVE["atm_iv_30"]).dropna()
    fig = lines([("90 天 − 30 天（小于 0 为倒挂）", slope.index, slope, BLUE, None)], "波动点")
    fig.add_hline(y=0, line=dict(color=RED, width=1))
    keys = [
        ("全部", "all"),
        ("去掉 2020", "without_2020"),
        ("2017 前", "before_2017"),
        ("2017–2021", "2017_2021"),
        ("2022 起", "2022_on"),
    ]
    rows = [
        [
            n,
            fi(t[k]["days"]),
            fp(t[k]["inverted_share"], 1),
            fs(t[k]["slope_median"], 2),
            fi(t[k]["runs"]),
            f1(t[k]["run_length_median"]),
            fi(t[k]["run_length_max"]),
            f1(t[k]["iv30_median_inverted"]),
            f1(t[k]["iv30_median_not_inverted"]),
            f1(t[k]["rv_past_median_inverted"]),
            f1(t[k]["rv_past_median_not_inverted"]),
        ]
        for n, k in keys
    ]
    runs = t["runs_of_5_or_more"]
    run_rows = [
        [
            r["start"],
            r["end"],
            fi(r["sessions"]),
            fs(r["deepest_slope"]),
            f1(r["rv_during"]),
        ]
        for r in runs
    ]
    elect = next(r for r in runs if r["start"].startswith("2024-10"))
    need(elect["rv_during"] < 15 and elect["sessions"] >= 20, "大选前倒挂但实现很低")
    need(
        t["all"]["iv30_median_inverted"] > t["all"]["iv30_median_not_inverted"],
        "倒挂时水平高",
    )
    block1 = fig_html(
        6,
        "90 天减 30 天（每个交易日）",
        fig,
        "红线是 0；线在下面就是倒挂。",
        f"大多数日子在 0 上面（中位 {N('panel3.all.slope_median', '+.1f')} 点）；倒挂集中在几段下跌和事件里。",
        height=300,
    )
    block2 = tbl(
        6,
        "倒挂有多常见，发生时市场什么样",
        [
            "样本",
            "天数",
            "倒挂占比",
            "斜率中位",
            "倒挂段数",
            "段长中位",
            "最长",
            "隐含（倒挂日）",
            "隐含（其余）",
            "过去实现（倒挂日）",
            "过去实现（其余）",
        ],
        rows,
        "倒挂段 = 连续倒挂的交易日。这些都是同一天的状态，不是之后的结果。",
        f"{P('panel3.all.inverted_share')} 的日子倒挂，{N('panel3.all.runs_one_or_two_sessions', '.0f')} / {N('panel3.all.runs', '.0f')} 段只有一两天；倒挂时隐含中位 {N('panel3.all.iv30_median_inverted')}，平时 {N('panel3.all.iv30_median_not_inverted')}。2022 年以来倒挂比以前常见。",
    )
    block3 = tbl(
        6,
        f"长倒挂段（{len(run_rows)} 段）",
        ["开始", "结束", "交易日", "最深斜率", "期间实现波动"],
        run_rows,
        "“期间实现波动”是这些天本身的实现波动。",
        "最长的是疫情那段。2024-10 到 2024-11 的倒挂是大选前的事件定价，期间实现波动很低：倒挂不一定等于已经出事。",
    )
    return f"""
<h2 id="s6">6. 期限结构：近端和远端</h2>
<p>平时远端（90 天）比近端（30 天）贵；反过来（倒挂）表示市场认为眼前比以后危险。</p>
{block1}
{block2}
<details><summary>持续 5 天以上的倒挂段</summary>{block3}</details>"""


# ------------------------------------------------------------------------------------------------------ section 7
def section_skew() -> str:
    s = J["panel4"]
    years = sorted(int(y) for y in s["by_year"])
    fig = stacked(
        [
            (
                "平值 30 天隐含（年内中位，波动点）",
                [
                    go.Bar(
                        x=years,
                        y=[s["by_year"][str(y)]["atm_median"] for y in years],
                        marker_color=GREY,
                        showlegend=False,
                    )
                ],
            ),
            (
                "认沽 − 认购（波动点）",
                [
                    go.Bar(
                        x=years,
                        y=[s["by_year"][str(y)]["skew_pts_median"] for y in years],
                        marker_color=BLUE,
                        showlegend=False,
                    )
                ],
            ),
            (
                "（认沽 − 认购）÷ 平值",
                [
                    go.Bar(
                        x=years,
                        y=[s["by_year"][str(y)]["skew_rel_median"] for y in years],
                        marker_color=PURPLE,
                        showlegend=False,
                    )
                ],
            ),
        ]
    )
    pts = (HAVE["iv_25p_30"] - HAVE["iv_25c_30"]).dropna()
    sc = go.Figure()
    for name, lo, hi, color in (
        ("2017 前", "2010-01-01", "2016-12-31", GREY),
        ("2017–2021", "2017-01-01", "2021-12-31", BLUE),
        ("2022 起", "2022-01-01", "2025-09-30", RED),
    ):
        m = pts.loc[lo:hi]
        sc.add_scattergl(
            x=HAVE.loc[m.index, "atm_iv_30"],
            y=m,
            mode="markers",
            name=name,
            marker=dict(size=3, color=color, opacity=0.5),
        )
    sc.update_xaxes(title_text="平值隐含（波动点）")
    sc.update_yaxes(title_text="认沽 − 认购（波动点）")
    sc.update_layout(hovermode="closest")
    keys = [
        ("全部", "all"),
        ("去掉 2020", "without_2020"),
        ("2017 前", "before_2017"),
        ("2017–2021", "2017_2021"),
        ("2022 起", "2022_on"),
    ]
    rows = [
        [
            n,
            fi(s[k]["days"]),
            f1(s[k]["atm_median"]),
            f1(s[k]["skew_pts_median"], 2),
            f1(s[k]["skew_rel_median"], 2),
            fp(s[k]["put_over_call_share"]),
            f1(s[k]["corr_level_pts"], 2),
            f1(s[k]["corr_level_rel"], 2),
            f1(s[k]["corr_change_pts"], 2),
            f1(s[k]["skew_pts_per_1pt_atm_change"], 2),
        ]
        for n, k in keys
    ]
    need(s["all"]["put_over_call_share"] > 0.95, "认沽几乎总是更贵")
    need(
        s["all"]["corr_level_pts"] > 0.7 and abs(s["all"]["corr_level_rel"]) < 0.3,
        "点数随水平、比例不随水平",
    )
    block1 = notation(
        [
            [
                "IV<sub>认沽25</sub>",
                "I-V 认沽",
                "25-delta 认沽的隐含",
                "波动点",
                f"{HAVE['iv_25p_30'].median():.1f}（全样本中位）",
            ],
            [
                "IV<sub>认购25</sub>",
                "I-V 认购",
                "25-delta 认购的隐含",
                "波动点",
                f"{HAVE['iv_25c_30'].median():.1f}（全样本中位）",
            ],
            [
                "IV<sub>平值</sub>",
                "I-V 平值",
                "平值 30 天隐含",
                "波动点",
                f"{s['all']['atm_median']:.1f}（中位）",
            ],
        ]
    )
    block2 = fig_html(
        7,
        "逐年：水平、偏斜点数、偏斜比例（中位数）",
        fig,
        "三个图各有各的刻度，单位在小标题里。",
        f"点数大体跟着水平走（2020、2022 水平高、点数也高），2021 年是例外：平值只有 {N('panel4.by_year.2021.atm_median')}，点数却有 {N('panel4.by_year.2021.skew_pts_median')}。比例从 2017–2021 的 {N('panel4.2017_2021.skew_rel_median', '.2f')} 降到 2022 起的 {N('panel4.2022_on.skew_rel_median', '.2f')}。",
        height=600,
    )
    block3 = fig_html(
        7,
        "水平越高，认沽比认购贵得越多",
        sc,
        "每个点是一天；横轴是水平，竖轴是偏斜点数。",
        f"相关系数 {N('panel4.all.corr_level_pts', '.2f')}；每天的变化也同向（{N('panel4.all.corr_change_pts', '.2f')}），平值升 1 点偏斜升约 {N('panel4.all.skew_pts_per_1pt_atm_change', '.2f')} 点。",
        height=420,
    )
    block4 = tbl(
        7,
        "按时期",
        [
            "样本",
            "天数",
            "平值中位",
            "偏斜点中位",
            "偏斜比例中位",
            "认沽更贵的日子",
            "点数与水平相关",
            "比例与水平相关",
            "日变化相关",
            "平值升 1 点偏斜升",
        ],
        rows,
        "相关系数在 −1 到 1 之间，接近 0 是没关系。",
        f"认沽在 {P('panel4.all.put_over_call_share')} 的日子都比认购贵；点数随水平涨，占平值的比例几乎不随水平（相关 {N('panel4.all.corr_level_rel', '.2f')}）。",
    )
    return f"""
<h2 id="s7">7. 偏斜：下跌保险贵多少</h2>
<p>偏斜 = 25-delta 认沽的隐含减 25-delta 认购的隐含（delta 0.25 大致是离现价一段距离的价外期权）。也看它占平值的比例。</p>
<div class="formula">偏斜（点）= IV<sub>认沽25</sub> − IV<sub>认购25</sub>　　偏斜（比例）= 偏斜（点）÷ IV<sub>平值</sub></div>
{block1}
{block2}
{block3}
{block4}"""


# ------------------------------------------------------------------------------------------------------ section 8
def section_worst() -> str:
    def rows(key):
        out = []
        for x in J["panel5"][key]:
            text, url, label = EVENTS[x["start"][:7]]
            reached = (
                "没有"
                if x["k_iv_reached_rv_next"] is None
                else fi(x["k_iv_reached_rv_next"])
            )
            out.append(
                [
                    x["start"][:7],
                    f"<div class='event'>{text}<br>{a(url, label)}</div>",
                    f1(x["iv"]),
                    f1(x["rv_past"]),
                    f1(x["rv_next"]),
                    fs(x["gap"]),
                    f"{x['worst_day'][5:]}（{x['worst_day_pct']:.1f}%）",
                    reached,
                    f"{f1(x['iv_peak'])}（第 {x['iv_peak_k']} 天）",
                ]
            )
        return out

    head = [
        "月份",
        "发生了什么",
        "月初隐含",
        "过去实现",
        "之后实现",
        "差",
        "当月最大单日跌幅",
        "几天后隐含追上之后实现",
        "隐含峰值",
    ]
    es = J["panel5"]["es"]
    need(sum(x["k_iv_reached_rv_next"] is None for x in es) >= len(es) / 2, "一半以上没追上")
    block1 = tbl(
        8,
        "ES 平值，2010 年起",
        head,
        rows("es"),
        "“几天后隐含追上之后实现”：从月初起第几个交易日隐含第一次达到那个月实际发生的波动；“没有”指 21 天内都没追上。",
        f"十个里有 {N('panel5.es_never_reached', '.0f')} 个，隐含在整个月里都没追上后来发生的波动：市场一开始就低估了，跳升之后也仍然不够。",
    )
    block2 = tbl(
        8,
        "VIX 对 SPY，1993 年起",
        head,
        rows("vix_spy_1993"),
        "同样的列；VIX 尺子。",
        "名单几乎就是历次股市危机：卖方亏钱的时候，正是股市大跌、赔案一起来的时候。",
    )
    return f"""
<h2 id="s8">8. 卖方最惨的十个月</h2>
{block1}
{block2}"""


# ------------------------------------------------------------------------------------------------------ section 9
def section_cycle() -> str:
    c = J["panel6"]
    q = STATE.copy()
    q["q"] = q.index.asfreq("Q")
    g = q.groupby("q").agg(
        vix=("vix", "mean"),
        vix_minus=("vix_minus_rv_past", "mean"),
        gap=("gap_next", "mean"),
        baa=("baa10y", "mean"),
        cpi=("cpi_yoy", "mean"),
    )
    x = [
        p.to_timestamp() for p in g.index
    ]  # dates, so the axis labels stay readable on a phone
    fig = stacked(
        [
            (
                "VIX（季度平均）",
                [
                    go.Scatter(
                        x=x,
                        y=g["vix"],
                        name="VIX",
                        line=dict(color=BLUE),
                        showlegend=False,
                    )
                ],
            ),
            (
                "VIX − 过去实现（点）",
                [
                    go.Scatter(
                        x=x,
                        y=g["vix_minus"],
                        name="VIX − 过去实现",
                        line=dict(color=GREY),
                        showlegend=False,
                    )
                ],
            ),
            (
                "VIX − 之后实现（点，卖方结果）",
                [
                    go.Scatter(
                        x=x,
                        y=g["gap"],
                        name="VIX − 之后实现",
                        line=dict(color=RED),
                        showlegend=False,
                    )
                ],
            ),
            (
                "Baa − 10 年国债（百分点）",
                [
                    go.Scatter(
                        x=x,
                        y=g["baa"],
                        name="Baa − 10 年",
                        line=dict(color=PURPLE),
                        showlegend=False,
                    )
                ],
            ),
            (
                "CPI 同比（%）",
                [
                    go.Scatter(
                        x=x,
                        y=g["cpi"],
                        name="CPI",
                        line=dict(color=GREEN),
                        showlegend=False,
                    )
                ],
            ),
        ]
    )
    for ep in c["episodes"]:
        p0 = pd.Period(ep["peak"], "M").to_timestamp()
        p1 = pd.Period(ep["trough"], "M").to_timestamp(how="end")
        for row in range(1, 6):
            fig.add_vrect(
                x0=p0, x1=p1, fillcolor=GREY, opacity=0.18, line_width=0, row=row, col=1
            )
    ep_rows = [
        [
            f"{e['peak']} → {e['trough']}",
            f"峰 {e['peak_announced']}<br>谷 {e['trough_announced']}",
            f"{e['vix_low_24m_before']:.1f}（{e['vix_low_month']}）",
            f1(e["vix_at_peak"]),
            f"{e['vix_max']:.1f}（{e['vix_max_month']}）",
            f1(e["vix_mean_in_recession"]),
            fs(e["vix_minus_rv_past_mean"]),
            f"{fs(e['gap_next_mean'])}（{e['buyer_ahead_months']}/{e['months']} 月买方占优）",
            f1(e["baa10y_max"], 2),
            f1(e["cpi_yoy_at_peak"], 1),
        ]
        for e in c["episodes"]
    ]
    exp_keys = [
        ("扩张", "expansion"),
        ("衰退", "recession"),
        ("扩张（去掉两大段）", "expansion_without_big"),
        ("衰退（去掉两大段）", "recession_without_big"),
    ]
    exp_rows = [
        [
            n,
            fi(c[k]["months"]),
            f1(c[k]["vix"]),
            f1(c[k]["rv_past"]),
            fs(c[k]["vix_minus_rv_past"]),
            f1(c[k]["baa10y"], 2),
            fs(c[k]["gap_next_mean"]),
            fs(c[k]["gap_next_median"]),
            fp(c[k]["buyer_ahead_share"]),
        ]
        for n, k in exp_keys
    ]
    cpi_rows = [
        [
            n,
            fi(c[k]["months"]),
            f1(c[k]["vix"]),
            f1(c[k]["rv_past"]),
            fs(c[k]["vix_minus_rv_past"]),
            f1(c[k]["baa10y"], 2),
        ]
        for n, k in (("CPI 同比 > 3%", "cpi_above_3"), ("CPI 同比 ≤ 3%", "cpi_3_or_below"))
    ]
    offs = [-24, -12, -6, -3, 0, 3, 6, 12, 24]
    peak_rows = [
        [peak] + [f1(c["vix_around_peaks"][peak].get(str(o))) for o in offs]
        for peak in c["vix_around_peaks"]
    ]
    reg = c["regression_monthly_change_vix"]
    reg_rows = [
        [
            n,
            fi(r["n"]),
            f"{r['coef']['spy_return']:.2f}（t {r['t']['spy_return']:.1f}）",
            f"{r['coef']['d_baa10y']:.2f}（t {r['t']['d_baa10y']:.1f}）",
            f"{r['coef']['d_dgs10']:.2f}（t {r['t']['d_dgs10']:.1f}）",
            f1(r["r2"], 2),
        ]
        for n, r in (("全部", reg["all"]), ("去掉两大段", reg["without_big"]))
    ]
    need(
        c["recession"]["vix"] > c["expansion"]["vix"]
        and c["recession"]["rv_past"] > c["expansion"]["rv_past"],
        "衰退时更高",
    )
    need(c["recession"]["gap_next_mean"] < c["expansion"]["gap_next_mean"], "衰退时卖方均值更差")
    need(
        c["recession"]["gap_next_median"] > 0.8 * c["expansion"]["gap_next_median"],
        "衰退时中位差不多",
    )
    need(reg["without_big"]["t"]["d_baa10y"] < 2, "去掉大段后利差不显著")
    block1 = fig_html(
        9,
        "季度平均：VIX、VIX 减过去实现、VIX 减之后实现、信用利差、通胀",
        fig,
        "五个图各有各的刻度。第三个图是卖方的结果，前两个是当时看到的状态。",
        "VIX 和信用利差在 2008 和 2020 两次里一起冲高。卖方最差的两个季度是 2020 年一季度和 2008 年四季度，都是实现波动突然冲上去的时候；2001 那次卖方没有吃亏。",
        height=800,
    )
    block2 = tbl(
        9,
        "三次衰退，一次一行",
        [
            "衰退（峰→谷）",
            "公布日期",
            "之前两年 VIX 月均低点",
            "峰值月 VIX",
            "衰退内 VIX 月均高点",
            "衰退内 VIX 均值",
            "VIX − 过去实现",
            "VIX − 之后实现",
            "Baa 利差高点",
            "峰值月 CPI",
        ],
        ep_rows,
        "只有三次，一次一行，不做平均。衰退内月份指峰值次月到谷值月。",
        "三次差别很大：2001 年多数月份卖方占优，2008 年平均大致打平，2020 年两个月平均下来买方大胜。没有“衰退里卖方必亏”的规律。",
    )
    block3 = tbl(
        9,
        "扩张月和衰退月",
        [
            "月份",
            "月数",
            "VIX",
            "过去实现",
            "VIX − 过去实现",
            "Baa 利差",
            "VIX − 之后实现 均值",
            "中位",
            "买方占优",
        ],
        exp_rows,
        "衰退只有几十个月，且几乎全来自两大段；去掉两大段后只剩 2001 年的 8 个月。",
        f"衰退里 VIX（{N('panel6.recession.vix')} 对 {N('panel6.expansion.vix')}）和实现波动都高得多；卖方的均值差很多（{N('panel6.recession.gap_next_mean', '+.1f')} 对 {N('panel6.expansion.gap_next_mean', '+.1f')}），中位数几乎一样（{N('panel6.recession.gap_next_median', '+.1f')} 对 {N('panel6.expansion.gap_next_median', '+.1f')}）：差别主要在尾部。",
    )
    block4 = tbl(
        9,
        "通胀高和低（只看当时的状态）",
        ["分组", "月数", "VIX", "过去实现", "VIX − 过去实现", "Baa 利差"],
        cpi_rows,
        "CPI 是当时就知道的（晚一个月公布），所以这里只列当月的状态，不列卖方之后赚亏：那是一次要记数的检验。",
        f"通胀高时 VIX 略高（{N('panel6.cpi_above_3.vix')} 对 {N('panel6.cpi_3_or_below.vix')}），差别很小。",
    )
    block5 = tbl(
        9,
        "NBER 峰值月前后的 VIX 月均（列名是离峰值月的月数）",
        ["峰值月"] + [f"{o:+d}" for o in offs],
        peak_rows,
        "0 是衰退开始前最后一个扩张月。",
        f"2007 那次在峰值前半年到一季度之间抬高（前 12 个月 {N('panel6.vix_around_peaks.2007-12.-12')}，前 3 个月 {N('panel6.vix_around_peaks.2007-12.-3')}）；2001 那次两年前就不低（{N('panel6.vix_around_peaks.2001-03.-24')}）；2020 那次峰值月只有 {N('panel6.vix_around_peaks.2020-02.0')}，下一个月到 {N('panel6.vix_around_peaks.2020-02.1')}。三次不一样，不能用来做预警。",
    )
    block6 = tbl(
        9,
        "VIX 月变化的同月回归（Newey-West，滞后 6）",
        ["样本", "月数", "SPY 当月收益（1%）", "Baa 利差变化", "10 年收益率变化", "R²"],
        reg_rows,
        "系数是解释变量变 1 个单位时 VIX 平均变多少点；同月关系，不能用来预测。",
        f"股市收益解释大头（只放 SPY 一项，R² 就有 {N('panel6.regression_monthly_change_vix.spy_only.r2', '.2f')}，SPY 当月跌 1%，VIX 约升 {N('panel6.regression_monthly_change_vix.spy_only.coef.spy_return', '.2f', absolute=True)} 点）；信用利差和收益率一起放进去，是 {N('panel6.regression_monthly_change_vix.all.coef.spy_return', '.2f', absolute=True)} 点。信用利差在含大段时显著，去掉后不显著；10 年收益率关系很弱。",
    )
    return f"""
<h2 id="s9">9. 经济周期</h2>
<p>灰色带是 NBER 衰退。注意：衰退开始和结束都是<b>事后</b>很久才公布的（表 9.1），当时并不知道。</p>
{block1}
{block2}
{block3}
{block4}
{block5}
{block6}"""


# ----------------------------------------------------------------------------------------------------- section 10
def section_treasury() -> str:
    z = J["panel7"]
    m = z["monthly_gap"]
    x = list(m)
    fig = stacked(
        [
            (
                "ES：隐含 − 之后实现（点）",
                [
                    go.Bar(
                        x=x,
                        y=[m[k]["es"] for k in x],
                        marker_color=BLUE,
                        showlegend=False,
                    )
                ],
            ),
            (
                "国债（OZB 隐含 − ZB 实现，点）",
                [
                    go.Bar(
                        x=x,
                        y=[m[k]["zb"] for k in x],
                        marker_color=GREEN,
                        showlegend=False,
                    )
                ],
            ),
        ]
    )
    cols = [
        ("股指 ES", "es"),
        ("国债 OZB/ZB", "zb"),
        ("ES 去掉 2020", "es_without_2020"),
        ("国债去掉 2020", "zb_without_2020"),
    ]
    metric = [
        ("月数", lambda c: fi(c["months"])),
        ("隐含均值", lambda c: f1(c["iv_mean"])),
        ("之后实现均值", lambda c: f1(c["rv_next_mean"])),
        ("差 均值", lambda c: fs(c["gap_mean"], 2)),
        ("差 中位", lambda c: fs(c["gap_median"], 2)),
        ("差 标准差", lambda c: f1(c["gap_sd"], 2)),
        ("最差 5% 均值", lambda c: fs(c["worst5_mean"])),
        ("最差一个月", lambda c: fs(c["gap_min"])),
        ("买方占优", lambda c: fp(c["buyer_ahead_share"])),
        ("隐含 ÷ 之后实现（中位）", lambda c: f1(c["iv_over_rv_next_median"], 2)),
        ("差 ÷ 隐含（中位）", lambda c: fp(c["gap_over_iv_median"], 1)),
        ("差均值 ÷ 差标准差", lambda c: f1(c["gap_mean_over_sd"], 2)),
    ]
    rows = [[n] + [f(z[k]) for _, k in cols] for n, f in metric]
    worst_rows = [
        [w["month"], fs(w["zb_gap"]), fs(w["es_gap"])] for w in z["zb_worst_ten"]
    ]
    need(
        z["gap_corr"] > 0.3 and z["gap_corr_without_2020"] < z["gap_corr"],
        "一起亏，部分来自 2020",
    )
    both_indep = z["es_buyer_ahead_months"] * z["zb_buyer_ahead_months"] / z["months"]
    need(z["both_buyer_ahead_months"] > both_indep, "比独立时更常一起亏")
    block1 = fig_html(
        10,
        "两个市场的月度差",
        fig,
        "两个图刻度不同：股指的波动和差都大得多。向上是卖方赢。",
        f"两条柱大体同向：相关 {N('panel7.gap_corr', '.2f')}，去掉 2020 后 {N('panel7.gap_corr_without_2020', '.2f')}。",
        height=520,
    )
    block2 = tbl(
        10,
        "同样的统计，同样的月份",
        [""] + [n for n, _ in cols],
        rows,
        "“差均值 ÷ 差标准差”是每一单位差的波动换到多少平均赚头；“隐含 ÷ 实现”是价格比赔付贵多少。",
        f"按比率股指更贵（{N('panel7.es.iv_over_rv_next_median', '.2f')} 对 {N('panel7.zb.iv_over_rv_next_median', '.2f')}）；按单位风险国债更好（{N('panel7.zb.gap_mean_over_sd', '.2f')} 对 {N('panel7.es.gap_mean_over_sd', '.2f')}，去掉 2020 后 {N('panel7.zb_without_2020.gap_mean_over_sd', '.2f')} 对 {N('panel7.es_without_2020.gap_mean_over_sd', '.2f')}）。这些是没扣任何成本的毛数；IDEA-080 记录过扣成本后国债跨式为负。",
    )
    block3 = tbl(
        10,
        "国债卖方最差的十个月，和股指同月比",
        ["月份", "国债的差", "股指的差"],
        worst_rows,
        "一行一个月。",
        f"买方同时占优的有 {N('panel7.both_buyer_ahead_months', '.0f')} 个月（股指 {N('panel7.es_buyer_ahead_months', '.0f')}、国债 {N('panel7.zb_buyer_ahead_months', '.0f')}，共 {N('panel7.months', '.0f')} 个月），比两边无关时多：两份保险会一起赔，但不总是。",
    )
    return f"""
<h2 id="s10">10. 和国债放在一起：哪种保险更贵</h2>
<p>同一套量法放到国债期权上（OZB 平值隐含对 ZB 实现，取最近、至少 7 天到期的那个到期日，中位约 {N('panel7.expiry_days_median', '.0f')} 天，和股指的 30 天不完全一样）。</p>
{block1}
{block2}
{block3}"""


# ----------------------------------------------------------------------------------------------- sections 11 to 13
def section_cards() -> str:
    rows = [
        ["IDEA-047", "VIX 期限结构倒挂当股票开关（月末）", "条件筛选未通过（暂定）"],
        ["IDEA-048", "波动率记忆有两种速度（混合估计）", "作风险开关未通过"],
        ["IDEA-052", "波动尖峰后卖家过头（ETF）", "筛选未通过"],
        ["IDEA-079", "指数对冲者买贵了：价高时卖 ES 平值跨式", "探索后关闭：扣成本后不够（2010–2021）"],
        ["IDEA-080", "国债期权买家给卖方付的钱", "探索后关闭：扣成本后为负"],
        ["IDEA-087", "用波动率缩放股票腿防快跌", "关闭：快跌时缩得也晚"],
        ["IDEA-088", "期权链比现货先动", "关闭为预警；偏斜和认沽认购比留作描述指标"],
        ["IDEA-089", "VIX 倒挂时退出信用", "关闭：2020-03 之外的触发多数亏钱"],
        ["IDEA-093", "多个美元挤兑信号一起转现金", "关闭：警报多数是假的"],
        ["IDEA-094", "曲线警报为真时信用换国债", "只做过到 2021 年的沙盒；没提出试验，缺历史数据"],
        ["IDEA-108", "做空近月 VIX 期货，吃滚动", "探索后关闭：同贝塔持股之外是亏的"],
    ]
    block1 = tbl(
        11,
        "和波动率相关的卡片（引用记录，没有重跑）",
        ["卡", "想法", "结论"],
        rows,
        "各卡的数字见卡片记录；这里只写结论，这一页没有重新算。",
        "直接“卖贵的保险”已经试过两次（IDEA-079、IDEA-080），扣成本后都不够；拿波动率当开关试过多次，都没通过。这一页的描述不能绕过那些结论。",
    )
    return f"""
<h2 id="s11">11. 已有的卡片怎么说</h2>
{block1}"""


def section_learned() -> str:
    return f"""
<h2 id="s12">12. 学到了什么，和一个假设</h2>
<ul>
<li>隐含和实现的关系是“平时略贵，偶尔大亏”。判断一个卖方想法，不能只看多少月份赚，要看按方差累计和最差的月份。</li>
<li>反应顺序：指数跌 → 隐含当天跳 → 很快开始回落；实现波动的 21 天平均后知后觉。</li>
<li>期权价格里“价外认沽”贵得很稳定（认沽比认购贵的日子占 {P('panel4.all.put_over_call_share')}），而且随水平同步升。</li>
<li>尺子很重要：VIX 上 {N('panel1.vix_spy_same_months_as_es.gap_mean', '+.1f')} 点、ES 平值上 {N('panel1.es.gap_mean', '+.1f')} 点，是同一市场的两种价格。</li>
</ul>
<h3>假设 H1：溢价主要在价外认沽，不在平值</h3>
<p><b>谁付：</b>必须限制亏损的资金（养老金、保险、结构化产品）买价外认沽。<b>为什么能持续：</b>卖方受尾部资本约束，能卖的量有限。
<b>什么时候失效：</b>暴跌时赔案一起来（2008、2020、2025-04）。<b>先怎么查：</b>用 2010-07 到 2021-12 的 ES 期权，每月第一个交易日卖 25-delta 认沽并做 delta 对冲，扣成本，扣掉同贝塔持有 ES 的部分，看剩下的月均值是否为正且 Newey-West t ≥ 2；同一月份和 IDEA-079 的平值跨式并排看。
这是训练期里的一次计数的看数，现在<b>没有</b>跑。注意：本页已经看过偏斜和差的水平，假设就是从这里来的，所以最后的判定要用后面没看过的数据（2025 年 10 月以后）。</p>
<p>一个提醒：大跌后再卖保险的想法，这个研究里已经见过一次相关数字（见 <code>exploration_plan.md</code> 的“偏离”），任何这样的新卡要从已经用掉一次看数算起。
本页只给一个假设，没有凑第二个。</p>"""


def section_method() -> str:
    rows = [
        [
            "ES 隐含、RV、差、期限、偏斜",
            "数据湖 <code>features/options/iv_cm/cme_es/1d</code>（只用隐含列）和 ES 期货；RV 用平台的修正算法",
            "2026-12-22",
        ],
        [
            "VIX、利差、收益率、CPI",
            "数据湖 <code>fred/macro/global/native</code> 的 VIXCLS、BAA10Y、DGS10、CPIAUCSL（已签收，WARN）",
            "2026-12-22",
        ],
        ["国债", "IDEA-080 的 <code>daily_vol.csv</code>（2026-12-08 生成）", "2026-12-22"],
        ["事件说明", "第 8 节每行的链接，当天打开读过", "2026-12-22"],
    ]
    return f"""
<h2 id="s13">13. 怎么做的</h2>
<div class="wide"><table><thead><tr><th>什么</th><th>从哪来</th><th>什么时候算的</th></tr></thead><tbody>
{"".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)}</tbody></table></div>
<ol>
<li><b>没有看数：</b>面板清单在算任何一个数之前提交（<code>exploration_plan.md</code>），后来加的项目写在它的“偏离”里。没有任何一处用当时已知的状态去排序可交易资产之后的收益；期限和通胀分组只列当天状态。</li>
<li><b>对齐：</b>FRED 序列按观测日期对齐（这里只做描述，不做决定），宏观用现在的修订值。</li>
<li><b>数字核对：</b>结论框和“说明什么”里的数字都从保存的结果里取，<code>check_page.py</code> 再读一次对一遍。</li>
<li><b>数据截止：</b>2025-09-30。</li>
</ol>"""


def main() -> None:
    old = OUT.read_text() if OUT.exists() else ""
    lead = re.search(r"<section id=\"lead-note\"[\s\S]*?</section>", old)
    lead_html = lead.group(0) if lead else ""
    css = (
        "body{font-family:-apple-system,'PingFang SC',sans-serif;max-width:1080px;margin:16px auto;padding:0 14px;color:#1f2328;line-height:1.65;overflow-wrap:anywhere}"
        "h1{font-size:1.35em}h2{font-size:1.18em;margin-top:1.8em;border-bottom:1px solid #d0d7de;padding-bottom:4px}h3{font-size:1.05em}"
        ".wide{overflow-x:auto;-webkit-overflow-scrolling:touch}table{border-collapse:collapse;width:100%;margin:6px 0;font-size:.85em}"
        "th,td{border:1px solid #d0d7de;padding:4px 7px;text-align:left;vertical-align:top;overflow-wrap:normal;min-width:3.5em}th{background:#f6f8fa}"
        ".cap{font-weight:600;margin:16px 0 2px}.kind{color:#57606a;font-size:.85em;margin:0 0 4px}.how,.means{font-size:.92em;margin:3px 0}"
        ".box{border-left:4px solid #0969da;background:#f0f6ff;padding:8px 14px;margin:12px 0}.formula{background:#f6f8fa;padding:8px 12px;margin:8px 0;overflow-x:auto}"
        ".toc{background:#f6f8fa;border:1px solid #d0d7de;padding:6px 16px;border-radius:6px}code{overflow-wrap:anywhere}summary{cursor:pointer;color:#0969da;margin:8px 0}"
        ".plotly-graph-div{max-width:100%}.event{min-width:11em}"
    )
    toc = (
        "<div class='toc'><b>目录</b><ol>"
        "<li><a href='#s1'>产品：在比什么</a></li><li><a href='#s2'>数据</a></li><li><a href='#s3'>水平和差</a></li>"
        "<li><a href='#s4'>隔夜和日内</a></li><li><a href='#s5'>出事时谁先动</a></li><li><a href='#s6'>期限结构</a></li>"
        "<li><a href='#s7'>偏斜</a></li><li><a href='#s8'>卖方最惨的十个月</a></li><li><a href='#s9'>经济周期</a></li>"
        "<li><a href='#s10'>和国债比</a></li><li><a href='#s11'>已有卡片</a></li><li><a href='#s12'>学到了什么和一个假设</a></li>"
        "<li><a href='#s13'>怎么做的</a></li></ol></div>"
    )
    parts = [
        head_box(),
        toc,
        section_product(),
        section_data(),
        section_level(),
        section_night(),
        section_order(),
        section_term(),
        section_skew(),
        section_worst(),
        section_cycle(),
        section_treasury(),
        section_cards(),
        section_learned(),
        section_method(),
    ]
    html = (
        '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>标普 500 的隐含波动和已实现波动：数据探索</title><style>{css}</style>{plotly_script()}</head><body>"
        "<h1>标普 500 的隐含波动和已实现波动怎么一起动：数据探索</h1>"
        f"{lead_html}<p class='kind'>探索分析报告 · 研究员会话 rf-team-g160-bond-state，任务 G251，2026-12-22。数据读到 2025-09-30。只留在本机。</p>"
        + "\n".join(parts)
        + "</body></html>"
    )
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(html + "\n")
    print("wrote", OUT, f"{len(html) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()

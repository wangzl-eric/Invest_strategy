"""G249 page: 哪些溢价在变薄 (2026-12-22, researcher spare-1). Reads data/*.json made by thinning_premia.py, writes the page.

Every number in the conclusion box and in each "说明什么" line is tagged with the saved value it comes from (N); check_page.py
reads the page and the saved file again and shares no code with this file. The page stays on this Mac (it quotes the
CME-derived books 053, 050, 079, 080 and 082).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.table_fold import short

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
NAME = "2026-12-22_哪些溢价在变薄_数据探索.html"
OUT = DATA / NAME
COPY = Path.home() / "PA Investment" / "研究报告" / NAME
J = json.loads((DATA / "results.json").read_text())
P3 = json.loads((DATA / "panel3.json").read_text())
P4 = json.loads((DATA / "panel4.json").read_text())
ROLL = pd.read_csv(DATA / "rolling_5y.csv", header=[0, 1], index_col=0)
GAP = pd.read_csv(DATA / "vol_gap_monthly.csv", index_col=0).iloc[:, 0]
INK = "#1f2328"
NAMES = {
    "SMB": "规模 SMB",
    "HML": "价值 HML",
    "Mom": "动量 Mom",
    "RMW": "盈利 RMW",
    "CMA": "投资 CMA",
}
WIN = {
    "a": "(a) 论文自己的样本",
    "b": "(b) 样本末到发表",
    "c": "(c) 发表后到 2016-12",
    "d": "(d) 2017-01 到 2025-09",
}
COL = {"a": "#8c959f", "b": "#bf8700", "c": "#0969da", "d": "#cf222e"}
BOOK_NAMES = {
    "auction_cycle_ts_idea074_rs3": "国债拍卖周期 074",
    "duration_carry_ts_idea049": "久期利差·时序 049",
    "duration_carry_xs_idea049": "久期利差·截面 049",
    "rebalance_flow_6040_idea006": "60/40 再平衡资金流 006",
    "seasonality_xs_idea056": "季节性 056",
    "bab_equity_xs_idea008": "股票低贝塔 008",
    "lt_reversal_country_idea062": "国家股市长期反转 062",
    "tsmom_12_1_track_a": "多资产 12-1 动量",
    "ewmac_multi_track_a": "多资产均线趋势",
    "breakout_multi_track_a": "多资产突破趋势",
    "commodity_carry_xs_idea053": "商品展期收益 053",
    "policy_path_zq_idea050": "政策利率路径 050",
}
CORR_NAMES = {
    "SMB": "规模",
    "HML": "价值",
    "Mom": "动量",
    "RMW": "盈利",
    "CMA": "投资",
    "SPY": "标普",
    "IEF": "十年国债",
    "vol_gap": "卖波动",
}
CARDS = (HERE.parents[1] / "reports/IDEAS.md").read_text()


def value(path: str):
    x = J
    for k in path.split("."):
        x = x[int(k)] if isinstance(x, list) else x[k]
    return x


def N(path: str, fmt: str = "+.1f", scale: float = 1.0, unit: str = "") -> str:
    shown = format(value(path) * scale, fmt) + unit
    return f'<span data-src="{path}" data-fmt="{fmt}" data-scale="{scale}" data-unit="{unit}">{shown}</span>'


def need(cond: bool, words: str) -> None:
    if not cond:
        raise AssertionError(
            f"the page's words do not match the saved results: {words}"
        )


def card_says(pattern: str) -> tuple:
    """Numbers quoted from a card's own line in IDEAS.md, read when the page is built: none of them is typed here."""
    m = re.search(pattern, CARDS)
    need(m is not None, f"no card says {pattern}")
    return m.groups()


def f1(x) -> str:
    return "—" if x is None or x != x else f"{x:+.1f}"


def f2(x) -> str:
    return "—" if x is None or x != x else f"{x:+.2f}"


def star(s: dict, what: str) -> str:
    """The value with a star when the window is short (n < 24 months) or its mean is near zero (t of a near-zero part)."""
    if what == "t":
        t = f"{s['t']:+.1f}"
        return t + ("*" if abs(s["mean"]) < 0.5 or s["n"] < 24 else "")
    return f1(s["mean"]) + ("†" if s["n"] < 24 else "")


def table(num, title, head, rows, how, means) -> str:
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (
        f"<p class='cap'>表 {num}　{title}</p><div class='wide'><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody>"
        f"</table></div><p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
    )


def chart(num, title, fig, how, means, height, legend_bottom=False) -> str:
    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, sans-serif", size=11, color=INK),
        margin=dict(l=8, r=10, t=30, b=50),
        height=height,
        legend=dict(
            orientation="h",
            y=-0.02 if legend_bottom else 1.0,
            x=0,
            yanchor="top" if legend_bottom else "bottom",
        ),
        hovermode="closest",
        bargap=0.25,
    )
    fig.update_yaxes(automargin=True)
    fig.update_xaxes(automargin=True)
    div = fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        config={"displaylogo": False, "responsive": True},
    )
    return f"<p class='cap'>图 {num}　{title}</p>{div}<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"


def status(name: str) -> str:
    c = J["premia"][name]["change"]
    if c["t"] >= -1.0:
        return "没有变少"
    if c["t"] <= -2 and c["without"]["t"] <= -2:
        return "少了，不像碰巧"
    if c["t"] <= -2:
        return "少了，不太像碰巧；去掉最大一段就说不准"
    return "少了，但可能只是运气不好的几年，看不出是不是永久的"


# ------------------------------------------------------------------------------------------------------------ parts
def head_box() -> str:
    p = "premia."
    need(
        J["premia"]["CMA"]["change"]["t"] <= -2
        and J["premia"]["RMW"]["change"]["t"] > -1,
        "CMA and RMW",
    )
    need(
        all(J["premia"][n]["change"]["diff"] < 0 for n in ("SMB", "HML", "Mom", "CMA")),
        "four fall",
    )
    need(all(J["premia"][n]["d"]["mean"] > -5 for n in PAPERS_ORDER), "d bounds")
    need(abs(J["gap"]["3"]["mean"] - J["gap"]["0"]["mean"]) < 1.0, "gap steady")
    need(J["qty"]["vix_oi_2018"] > 5 * J["qty"]["vix_oi_2006"], "vix quantity up")
    need(J["ief"]["2"]["mean"] < 0 < J["ief"]["1"]["mean"], "ief")
    s = J["ief_still"]
    need(s["2"]["still"] + 2 * s["2"]["still_se"] < s["1"]["still"], "pay fell")
    need(abs(s["4"]["still"]) < s["4"]["still_se"], "about zero from 2023")
    h = J["one_year"]["HML"]
    need(h["mean"] < 0 < h["without_worst"] and h["without_both"] < 0, "HML one year")
    return f"""<div class='box'><b>先看这里</b><ol><li>美国股票的五种选法，2017 年以后和论文当年的样本比（都没扣成本），四种每年赚得少了：小公司（规模）{N(p + 'SMB.change.diff', unit='点')}、便宜的公司（价值）{N(p + 'HML.change.diff', unit='点')}、最近涨得多的（动量）{N(p + 'Mom.change.diff', unit='点')}、少投资的公司（投资）{N(p + 'CMA.change.diff', unit='点')}（负号是少了，点是每年百分点）；赚钱多的公司（盈利）没有变（{N(p + 'RMW.change.diff', unit='点')}）。</li>
<li><b>少了，但多半分不清是不是运气。</b>只有“少投资的公司”这一种降得够多，不太像碰巧；可是五个一起看，碰巧出这么一个的机会也有两成。便宜的公司 2017 年以来的亏损，集中在到 2020 年 9 月为止的 12 个月（合计 {N('one_year.HML.worst_sum', '+.0f', 1, '%')}）；去掉它，每年 {N('one_year.HML.without_worst', unit='%')}。</li>
<li><b>卖股市保险，没有变少。</b>恐慌指数比后来真正的波动高出多少，四个时期都在 {N('gap.1.mean', '.1f')} 到 {N('gap.2.mean', '.1f')} 个点之间。做的人却多了很多：恐慌指数期货的持仓从 2006 年的 {N('qty.vix_oi_2006', '.1f', 0.0001, ' 万张')} 涨到 2025 年的 {N('qty.vix_oi_2025', '.0f', 0.0001, ' 万张')}。</li>
<li><b>国债变少了。</b>7 到 10 年国债比现金多赚的，从 2010 到 2016 年的每年 {N('ief.1.mean', unit='%')} 变成 2017 年以后的 {N('ief.2.mean', unit='%')}。一半多是因为利率方向反了，这是一次性的。真正变少的是利率不动时每年能多拿的：从 {N('ief_still.1.still', '.1f', 1, '%')} 降到 {N('ief_still.2.still', '.1f', 1, '%')}，2023 年起接近零，因为短期利率追上了长期利率（表 2b）。</li>
<li>这一页只看过去，没有检验买卖规则，不改任何结论，也不改底仓。</li></ol></div>"""


PAPERS_ORDER = ["SMB", "HML", "Mom", "RMW", "CMA"]


def section_how() -> str:
    return "<h2>1 怎么读这页</h2><p>有人怕一种风险，愿意每年付一点钱，让别人替他担着。这页看的是担风险的人<b>每年能多拿多少</b>，有没有变少。变少有三种可能：<b>来担的人多了</b>（多半回不去）；<b>愿意付钱的人少了</b>（可能回来）；<b>只是运气不好的几年</b>。</p><p><b>要小心：</b>这里用实际赚到的平均收益来代替“每年能多拿多少”。对股票和国债，这很粗：价格先涨上去，那几年收益好看，以后能拿的反而少；利率大涨的那几年正好相反。</p><p>股票的五种选法分四段看，看数据之前就定好：(a) 论文自己用的样本；(b) 样本结束到发表；(c) 发表后到 2016 年底；(d) 2017-01 到 2025-09。别人的研究（McLean 和 Pontiff，2016）看了 97 种选法：样本以外每年少赚 26%，发表以后少 58%（论文原页打不开，引用的是摘要）。</p><details><summary>符号和算法</summary><p class='kind'>均值是月平均乘 12；波动是每年百分点；夏普是每冒一份险赚多少；t 是均值除以它自己的误差，2 以上才算看得清；变化是 (d) 减 (a)。* 表示均值接近零或不到 24 个月，t 不可信；† 表示不到 24 个月。</p></details>"


def section_table1() -> str:
    rows = []
    for n in PAPERS_ORDER:
        r = J["premia"][n]
        cells = [
            NAMES[n],
            r["paper"].split(" (")[0] + f"（样本 {r['sample']}，发表 {r['published']}）",
        ]
        for k in "abcd":
            s = r[k]
            cells.append(
                f"{star(s, 'm')}<br>夏普 {s['sharpe']:+.2f}<br>t {star(s, 't')}<br>{s['n']} 个月"
            )
        c = r["change"]
        cells.append(f"{f1(c['diff'])} ± {c['se']:.1f}<br>t {c['t']:+.2f}")
        cells.append(
            f"{f1(c['without']['diff'])} ± {c['without']['se']:.1f}<br>t {c['without']['t']:+.2f}"
        )
        cells.append(status(n))
        rows.append(cells)
    t1 = table(
        1,
        "五种选法，当年和现在每年多赚多少（每年百分点，没扣成本）",
        [
            "选法",
            "论文",
            WIN["a"],
            WIN["b"],
            WIN["c"],
            WIN["d"],
            "变化 (d) 减 (a)，± 误差",
            "去掉最大一段后的变化，± 误差",
            "怎么看",
        ],
        rows,
        "每格第一个数是每年多赚多少。± 后面是误差：变化要比误差大一倍以上，才不太像碰巧。展开的大表里，“去掉最大一段”是 (a) 去掉最好的 12 个月，(d) 去掉 2020 年 2 到 4 月。",
        f"只有“投资”降得够多（t {N('premia.CMA.change.t')}），去掉最大一段就不够了（{N('premia.CMA.change.without.t')}）；“盈利”几乎没动。换一种更严的算法，五个里没有一个看得清。",
    )
    t1 = short(t1, keep=[0, 2, 5, 6, 8])
    fig = go.Figure()
    for k in "abcd":
        fig.add_trace(
            go.Bar(
                name=WIN[k],
                x=[NAMES[n] for n in PAPERS_ORDER],
                y=[J["premia"][n][k]["mean"] for n in PAPERS_ORDER],
                marker_color=COL[k],
                hovertemplate="%{x}<br>%{y:+.1f} 点/年<extra></extra>",
            )
        )
    fig.update_yaxes(title_text="均值（每年百分点，扣成本前）")
    c1 = chart(
        1,
        "每种选法四段时间各赚多少（每年百分点，没扣成本）",
        fig,
        "每组四根柱，从左到右是 (a)(b)(c)(d)。看最后一根（红）比第一根（灰）矮多少。",
        f"五种里四种的红柱比灰柱矮。矮得最多的是价值（{N('premia.HML.change.diff', unit='点')}）和动量（{N('premia.Mom.change.diff', unit='点')}），但它们本来就上下跳得厉害，所以多半分不清。",
        360,
    )
    return "<h2>2 股票的五种选法：每年能多拿的有没有变少</h2>" + t1 + c1


def section_rolling() -> str:
    names = PAPERS_ORDER + ["vol_gap"]
    titles = [NAMES[n] for n in PAPERS_ORDER] + ["卖波动：VIX 减实现波动（点）"]
    fig = make_subplots(
        rows=3,
        cols=2,
        subplot_titles=titles,
        vertical_spacing=0.12,
        horizontal_spacing=0.08,
    )
    for i, n in enumerate(names):
        r, c = i // 2 + 1, i % 2 + 1
        if n == "vol_gap":
            g = GAP.copy()
            g.index = pd.PeriodIndex(g.index, freq="M")
            mu = g.rolling(60).mean()
            se = g.rolling(60).std(ddof=1) / 60**0.5
            x = [str(p) for p in mu.index]
            lo, hi, m = (mu - 2 * se), (mu + 2 * se), mu
        else:
            d = ROLL[n].dropna()
            x, m, lo, hi = list(d.index), d["mean"], d["lo"], d["hi"]
        fig.add_trace(
            go.Scatter(
                x=x, y=hi, line=dict(width=0), showlegend=False, hoverinfo="skip"
            ),
            row=r,
            col=c,
        )
        fig.add_trace(
            go.Scatter(
                x=x,
                y=lo,
                fill="tonexty",
                fillcolor="rgba(9,105,218,.15)",
                line=dict(width=0),
                showlegend=False,
                hoverinfo="skip",
            ),
            row=r,
            col=c,
        )
        fig.add_trace(
            go.Scatter(
                x=x,
                y=m,
                line=dict(color="#0969da", width=1.6),
                showlegend=False,
                hovertemplate="%{x}<br>%{y:+.1f}<extra></extra>",
            ),
            row=r,
            col=c,
        )
        fig.add_hline(y=0, line=dict(color="#8c959f", width=1), row=r, col=c)
    fig.update_xaxes(nticks=5)
    return "<h2>3 五年赚不到钱，证明不了什么</h2>" + chart(
        2,
        "过去五年平均每年多赚多少，浅色带是误差范围（最后一格是卖股市保险，单位是波动点）",
        fig,
        "线是过去五年的平均，浅蓝带是误差范围。带子碰到零线，就说明这五年看不出有没有多赚。",
        f"一个夏普 0.4 的好做法，五年加起来亏钱的机会也有约 {N('lose5', '.0%', 1)}，差不多每五段就碰上一段。所以差五年不等于没用了。",
        760,
    )


def section_assets() -> str:
    rows = []
    # IEF starts in 2002-07: its first saved window belongs in the second column
    for lab, key, first in [
        ("股票（SPY）", "spy", 0),
        ("国债（IEF）", "ief", 1),
    ]:
        row = [lab]
        for i in range(4):
            e = J[key].get(str(i - first))
            row.append(
                "—"
                if e is None
                else f"{e['mean']:+.1f}<br>夏普 {e['sharpe']:+.2f}<br>t {e['t']:+.1f}<br>{e['n']} 个月"
            )
        rows.append(row)
    g = ["卖股市保险（恐慌指数减后来真正的波动）"]
    for i in range(4):
        e = J["gap"][str(i)]
        g.append(
            f"{e['mean']:+.2f} 点<br>标准误 {e['se']:.2f}<br>t {e['t']:+.1f}<br>{e['n']} 个月"
        )
    rows.append(g)
    t2 = table(
        2,
        "股票、国债、卖股市保险，四段时间各多赚多少（前两行每年百分点，最后一行波动点）",
        [
            "",
            "1993-01 到 2000-12",
            "2001-01 到 2009-12",
            "2010-01 到 2016-12",
            "2017-01 到 2025-09",
        ],
        rows,
        "每格第一个数最要紧：比现金每年多赚多少，没扣成本。IEF 是 7 到 10 年国债基金，2002-07 才有，所以第一段空着。",
        f"股票在 2001 到 2009 年亏（每年 {N('spy.1.mean', unit='%')}），其余三段都在 {N('spy.0.mean', '.0f', 1, '%')} 上下。国债最近一段是 {N('ief.2.mean', unit='%')}，下一张表把它拆开。卖股市保险，四段几乎一样多。",
    )
    rows = [
        [
            e["window"].replace("..", " 到 "),
            f"{e['total']:+.1f}",
            f"{e['still']:+.1f} ± {e['still_se']:.1f}",
            f"{e['moves']:+.1f}",
            f"{e['yield_start']:.2f}% → {e['yield_end']:.2f}%",
            f"{e['slope']:.1f}%",
        ]
        for e in J["ief_still"].values()
    ]
    t2b = table(
        "2b",
        "国债多赚的钱，拆成“利率不动时拿的”和“利率变动带来的”（每年百分点，没扣成本）",
        ["时期", "一共", "利率不动时拿的（± 误差）", "利率变动带来的", "十年期利率，从 → 到", "利率升 1 个百分点，当月跌"],
        rows,
        "看第三列。最后两行是第三行里面的两段。这张表是看过数字以后才加的，不在原来的计划里。",
        f"利率不动时拿的钱从 {N('ief_still.1.still', '.1f', 1, '%')} 降到 {N('ief_still.2.still', '.1f', 1, '%')}，差得比误差大得多；"
        f"2023 年起是 {N('ief_still.4.still', '+.1f', 1, '%')}，和零分不开。原因是短期利率追上了长期利率，借得久不再多给钱。这里面也有“市场等着降息”的成分，不全是永久的。",
    )
    rows = []
    for m_, zh in [
        ("EQ", "股票"),
        ("TERM", "国债"),
        ("TIPS", "通胀国债"),
        ("CREDIT", "信用债"),
        ("COMMOD", "商品"),
        ("GOLD", "贵金属"),
    ]:
        row = [zh]
        for i in range(3):
            e = J["modules"][m_][str(i)]
            row.append(f"{e['mean']:+.1f}<br>夏普 {e['sharpe']:+.2f}<br>t {e['t']:+.1f}")
        rows.append(row)
    t3 = table(
        3,
        "底仓的六块，三段时间各比现金多赚多少（扣了成本，都调到每年 10% 的波动，每年百分点）",
        ["哪一块", "2006-08 到 2011-12", "2012-01 到 2016-12", "2017-01 到 2021-12"],
        rows,
        "都调到一样的波动，所以可以直接比。数据只到 2021-12。",
        f"国债、通胀国债、信用债和贵金属都是第一段赚得最多（国债 {N('modules.TERM.0.mean', unit='%')}），那几年利率一路往下；股票反过来，越往后越多；"
        f"商品前两段是负的（中间一段 {N('modules.COMMOD.1.mean', unit='%')}）。时间太短，十八格里只有两格看得清。",
    )
    fig = go.Figure()
    for i, lab in enumerate(
        ["2006-08 到 2011-12", "2012-01 到 2016-12", "2017-01 到 2021-12"]
    ):
        fig.add_trace(
            go.Bar(
                name=lab,
                x=["股票", "国债", "通胀国债", "信用债", "商品", "贵金属"],
                y=[
                    J["modules"][m_][str(i)]["mean"]
                    for m_ in ["EQ", "TERM", "TIPS", "CREDIT", "COMMOD", "GOLD"]
                ],
                marker_color=["#8c959f", "#0969da", "#cf222e"][i],
            )
        )
    fig.update_yaxes(title_text="每年百分点（现金之上，扣了成本）")
    c6 = chart(
        3,
        "六块在三段时间里各多赚多少（每年百分点，扣了成本）",
        fig,
        "灰、蓝、红是三段时间。看同一块的三根柱差多少。",
        f"国债从第一根到第二根掉得最多，但第三根又回到 {N('modules.TERM.2.mean', unit='%')}；股票是一路往上（{N('modules.EQ.0.mean', unit='%')} 到 {N('modules.EQ.2.mean', unit='%')}）。"
        f"只有信用债是一路往下的（{N('modules.CREDIT.0.mean', unit='%')}、{N('modules.CREDIT.1.mean', unit='%')}、{N('modules.CREDIT.2.mean', unit='%')}），降得不多，都看不太清。",
        340,
    )
    return "<h2>4 股票、国债、卖股市保险，和底仓的六块</h2>" + t2 + t2b + t3 + c6


def section_quantity() -> str:
    q = P3["quantity_by_year"]
    gap_y = {int(k): v for k, v in P3["vol_gap_by_year_points"].items()}
    fig = make_subplots(
        rows=6,
        cols=1,
        shared_xaxes=False,
        vertical_spacing=0.06,
        subplot_titles=[
            "价格：VIX 减实现波动，年均（波动点）",
            "量：VIX 期货未平仓量（千张）",
            "价格：IEF 超额收益，年合计（%）",
            "量：十年期国债期货里资管长仓和杠杆基金空仓占未平仓量（%）",
            "价格：商品模块年收益（%，2006 到 2021）",
            "量：黄金、原油、铜期货里管理资金的净多头占未平仓量（%）",
        ],
    )
    years = sorted(gap_y)
    fig.add_trace(
        go.Bar(
            x=years,
            y=[gap_y[y] for y in years],
            marker_color="#0969da",
            name="VIX 减实现波动",
            showlegend=False,
        ),
        row=1,
        col=1,
    )
    v = q["VIX futures"]
    ys = sorted(int(y) for y in v["open_interest_contracts"])
    fig.add_trace(
        go.Scatter(
            x=ys,
            y=[v["open_interest_contracts"][str(y)] / 1000 for y in ys],
            name="未平仓量（千张）",
            line=dict(color="#0969da"),
        ),
        row=2,
        col=1,
    )
    ief = (
        pd.read_csv(DATA / "ief_year.csv", index_col=0).iloc[:, 0]
        if (DATA / "ief_year.csv").exists()
        else None
    )
    if ief is not None:
        fig.add_trace(
            go.Bar(
                x=list(ief.index),
                y=list(ief.values),
                marker_color="#0969da",
                name="IEF",
                showlegend=False,
            ),
            row=3,
            col=1,
        )
    t = q["10-year note futures"]
    yt = sorted(int(y) for y in t["am_long_pct_oi"])
    fig.add_trace(
        go.Scatter(
            x=yt,
            y=[t["am_long_pct_oi"][str(y)] for y in yt],
            name="资管长仓占比（%）",
            line=dict(color="#0969da"),
        ),
        row=4,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=yt,
            y=[t["lev_short_pct_oi"][str(y)] for y in yt],
            name="杠杆基金空仓占比（%）",
            line=dict(color="#cf222e", dash="dot"),
        ),
        row=4,
        col=1,
    )
    cm = P3["module_return_by_year_pct"]["COMMOD"]
    yc = sorted(int(y) for y in cm)
    fig.add_trace(
        go.Bar(
            x=yc,
            y=[cm[str(y)] for y in yc],
            marker_color="#0969da",
            name="商品模块",
            showlegend=False,
        ),
        row=5,
        col=1,
    )
    for nm, col in [
        ("gold futures", "#bf8700"),
        ("crude oil futures (NYMEX)", "#1f2328"),
        ("copper futures", "#8250df"),
    ]:
        d = q[nm]
        yy = sorted(int(y) for y in d["mm_long_pct_oi"])
        fig.add_trace(
            go.Scatter(
                x=yy,
                y=[
                    d["mm_long_pct_oi"][str(y)] - d["mm_short_pct_oi"][str(y)]
                    for y in yy
                ],
                name=nm.split(" (")[0],
                line=dict(color=col),
            ),
            row=6,
            col=1,
        )
    for r, rng in zip(
        range(1, 7),
        [
            (1993, 2026),
            (1993, 2026),
            (2002, 2026),
            (2002, 2026),
            (2005, 2022),
            (2005, 2022),
        ],
    ):
        fig.update_xaxes(range=rng, row=r, col=1)
    return "<h2>5 来担风险的人多了吗</h2>" + chart(
        4,
        "三对图：上面是每年能多拿多少，下面是有多少人在做",
        fig,
        "先看上面那张有没有变低，再看下面那张人是不是变多。2025 年只到 9 月。",
        f"卖股市保险：每年能多拿的没有往下走，做的人却多了，持仓从 {N('qty.vix_oi_2006', '.1f', 0.0001, ' 万张')} 涨到 {N('qty.vix_oi_2025', '.0f', 0.0001, ' 万张')}（2025 年）。国债：大型资产管理公司买的国债期货，占比从 {N('qty.tn_amlong_2006', '.0f', 1, '%')} 到 {N('qty.tn_amlong_2025', '.0f', 1, '%')}；对冲基金卖的从 {N('qty.tn_levshort_2006', '.0f', 1, '%')} 到 {N('qty.tn_levshort_2025', '.0f', 1, '%')}。两边一起涨，多半是同一笔套利的两头（<a href='https://www.federalreserve.gov/econres/notes/feds-notes/recent-developments-in-hedge-funds-treasury-futures-and-repo-positions-20230830.html'>美联储 2023 年 8 月的短文</a>这么解释），说明不了有更多人来赚国债的钱。商品：大多数年份没赚钱，人数也没有固定的方向。",
        1150,
        legend_bottom=True,
    )


def section_corr() -> str:
    keys = [
        ("2007-2015 | all months", "2007–2015，全部月份"),
        ("2007-2015 | without 2008-06..2009-02 and 2020-02..04", "2007–2015，去掉危机"),
        ("2016-2025-09 | all months", "2016–2025，全部月份"),
        (
            "2016-2025-09 | without 2008-06..2009-02 and 2020-02..04",
            "2016–2025，去掉危机",
        ),
    ]
    fig = make_subplots(
        rows=2,
        cols=2,
        subplot_titles=[k[1] for k in keys],
        vertical_spacing=0.14,
        horizontal_spacing=0.16,
    )
    fig.update_annotations(font_size=11)
    for i, (k, _) in enumerate(keys):
        c = pd.DataFrame(P4[k]["corr"])
        fig.add_trace(
            go.Heatmap(
                z=c.values,
                x=[CORR_NAMES[v] for v in c.columns],
                y=[CORR_NAMES[v] for v in c.index],
                zmin=-1,
                zmax=1,
                colorscale="RdBu",
                reversescale=True,
                text=c.round(2).values,
                texttemplate="%{text}",
                showscale=False,
            ),
            row=i // 2 + 1,
            col=i % 2 + 1,
        )
    return "<h2>6 它们是不是一起变少</h2>" + chart(
        5,
        "两两之间是不是同一个月一起涨跌（1 是完全一起，−1 是完全相反）",
        fig,
        "红是一起涨跌，蓝是相反。上下是两段时间，左右是全部月份和去掉 2008、2020 两次危机以后。",
        f"平均接近零（{N('corr.2007-2015 | all months.mean_pairwise', '+.2f')} 和 {N('corr.2016-2025-09 | all months.mean_pairwise', '+.2f')}），看不出有一个共同的原因让它们一起变少。只有两对明显一起动：股票和卖股市保险，便宜的公司和少投资的公司。",
        900,
    )


def section_books() -> str:
    rows, order = [], []
    for k, v in J["books"].items():
        r = {x["window"]: x for x in v["rows"]}
        cells = [BOOK_NAMES[k] + ("（只在本机看）" if v["local"] else "")]
        for w in ["up to 2009-12", "2010-2016", "2017-01 to 2025-09"]:
            x = r[w]
            if not x["net"].get("n"):
                cells.append("—")
            else:
                cells.append(
                    f"毛 {x['gross']['mean']:+.1f}<br>净 {x['net']['mean']:+.1f}<br>成本 {x['cost_pct_per_year']:.1f}<br>净夏普 {x['net']['sharpe']:+.2f}"
                )
        h1, h2 = r["first half of the record"], r["second half of the record"]
        cells.append(f"{h1['net']['sharpe']:+.2f} → {h2['net']['sharpe']:+.2f}")
        rows.append(cells)
        order.append(k)
    t5 = table(
        4,
        "我们记录过的 12 个策略，扣成本前后（每年百分点）",
        ["策略", "到 2009-12", "2010 到 2016", "2017-01 到 2025-09", "扣成本后的夏普：前半 → 后半"],
        rows,
        "先看最后一列：把每个策略的历史一分为二，扣掉成本，后半的夏普是不是比前半低。其余在展开的表里。“毛”没扣成本，“净”扣了。",
        f"{N('books_summary.n_books', '.0f', 1)} 个策略里有 {N('books_summary.n_fell', '.0f', 1)} 个后半比前半差：国债拍卖周期从 "
        f"{N('books_summary.auction_first', '+.2f')} 掉到 {N('books_summary.auction_second', '+.2f')}，再平衡从 "
        f"{N('books_summary.rebalance_first', '+.2f')} 掉到 {N('books_summary.rebalance_second', '+.2f')}。十二个里七个变差，抛硬币也常有这个结果，所以不能说明什么。",
    )
    t5 = short(t5, keep=[0, 4])
    fig = go.Figure()
    labs = [BOOK_NAMES[k] for k in J["books"]]
    for i, (w, col) in enumerate(
        [
            ("up to 2009-12", "#8c959f"),
            ("2010-2016", "#0969da"),
            ("2017-01 to 2025-09", "#cf222e"),
        ]
    ):
        ys = []
        for v in J["books"].values():
            r = {x["window"]: x for x in v["rows"]}
            ys.append(r[w]["net"].get("sharpe"))
        fig.add_trace(
            go.Bar(
                name=["到 2009-12", "2010 到 2016", "2017-01 到 2025-09"][i],
                x=ys,
                y=labs,
                orientation="h",
                marker_color=col,
            )
        )
    fig.update_xaxes(title_text="夏普（扣了成本）")
    fig.update_yaxes(autorange="reversed", tickfont_size=12)
    c5 = chart(
        6,
        "每个策略三段时间的夏普（扣了成本）",
        fig,
        "灰、蓝、红是三段时间。看红的是不是比灰的短；空着是那段时间没有数据。",
        f"头尾两段都有的 {N('books_summary.n_with_both', '.0f', 1)} 个里，红的比灰的短的有 {N('books_summary.n_late_below_early', '.0f', 1)} 个。时间短，只能当线索。",
        760,
    )
    return "<h2>7 我们自己试过的策略，后来还赚吗</h2>" + t5 + c5


def section_cards() -> str:
    a = card_says(
        r"straddle earns \+[\d.]+ bp of notional a month gross and \+([\d.]+) net of 1x costs \(P7-1 \$t\$ ([\d.]+)"
        r", 2010-07 to 2021-12\), \+([\d.]+) in 2010–2016 and \+([\d.]+) in 2017–2021"
    )
    b = card_says(
        r"OZB straddle keeps \+([\d.]+) bp of notional a cycle gross \(\$t\$ ([\d.]+)\) and (−[\d.]+) net of 1x costs"
        r" \(P7-1 \$t\$ −[\d.]+, 2010-07 to 2021-12\), \+([\d.]+) gross in 2010–2016 and (−[\d.]+) in 2017–2021"
    )
    c = card_says(r"2010-2016 \+([\d.]+) bp, 2017-2021 (−[\d.]+) bp; two looks spent")
    rows = [
        [
            "IDEA-077 月末换月",
            "两边都调到一年 10% 的波动来比，扣掉成本：2000 到 2021 年一年只多 0.2 个百分点（t 0.10）；2000 到 2010 年多 3.8 个（t 1.39），2011 到 2021 年少 3.2 个（t −1.14）。哪一段都看不清。",
            "从卡片存下来的每日收益算；扣成本后；同样波动",
        ],
        [
            "IDEA-079 卖 E-mini 跨式（只在本机看）",
            f"2010 到 2021 年每月净赚名义的 {a[0]} 个基点（t {a[1]}）；2010 到 2016 年每月 {a[2]}，2017 到 2021 年只有 {a[3]}，差的这些主要是 2020 年 3 月一个月亏掉的。",
            "卡片自己的数；基点/月，扣成本后",
        ],
        [
            "IDEA-080 卖 OZB 跨式（只在本机看）",
            f"2010 到 2021 年每周期毛赚 {b[0]} 个基点（t {b[1]}），扣 1 倍成本后 {b[2]}；2010 到 2016 年毛赚 {b[3]}，2017 到 2021 年 {b[4]}。",
            "卡片自己的数；基点/周期，毛和净",
        ],
        [
            "IDEA-082 事件跨式（只在本机看）",
            f"每次事件净赚：2010 到 2016 年 {c[0]} 个基点，2017 到 2021 年 {c[1]}。",
            "卡片自己的数；基点，净",
        ],
        ["IDEA-076 到期周", "没有衰减的记录：卡片只给了到期周的成交量和 VIX 的单期结果，没有分时期的收益。", "—"],
    ]
    return "<h2>8 我们的卡片里，哪些前期有、后来没了</h2>" + table(
        5,
        "卡片上原来写的数（一个基点是万分之一）",
        ["卡片", "卡片上写的", "单位"],
        rows,
        "都是卡片原文里的数，没有重算。",
        "三张卖期权的卡，2010 到 2016 年是赚的，后一段是零或亏。IDEA-079 后一段的零主要是 2020 年 3 月一个月造成的，不能当成“溢价没了”。第 4 节说卖股市保险没有变少，量的是另一样东西，不含成本和大跌的月份，两边不能直接比。",
    )


def section_verdict() -> str:
    v = value
    s = J["ief_still"]
    rows = [
        [
            "规模 SMB",
            "分不清",
            f"降 {v('premia.SMB.change.diff'):+.1f} 点，误差 {v('premia.SMB.change.se'):.1f}，可能只是运气",
        ],
        [
            "价值 HML",
            "分不清",
            f"降 {v('premia.HML.change.diff'):+.1f} 点（t {v('premia.HML.change.t'):+.2f}）；2017 年以来的亏损集中在到 "
            f"{v('one_year.HML.worst_end')} 为止的 12 个月（合计 {v('one_year.HML.worst_sum'):+.0f}%）",
        ],
        [
            "动量 Mom",
            "分不清",
            f"从 {v('premia.Mom.a.mean'):+.1f} 到 {v('premia.Mom.d.mean'):+.1f} 点，波动大，t 只有 {v('premia.Mom.change.t'):+.2f}",
        ],
        [
            "盈利 RMW",
            "没看到变少，但最近也看不清",
            f"变化 {v('premia.RMW.change.diff'):+.1f} 点；2017 年起 t {v('premia.RMW.d.t'):+.1f}，发表后到 2016 年 t {v('premia.RMW.c.t'):+.1f}",
        ],
        [
            "投资 CMA",
            "可能变少，证据不够硬",
            f"只有它降得够多（t {v('premia.CMA.change.t'):+.2f}），去掉最大一段是 {v('premia.CMA.change.without.t'):+.2f}",
        ],
        [
            "股票（标普 500）",
            "没看到变少，但这样量看不出来",
            "四个时期里三个在每年 12% 上下，2001 到 2009 年为负；涨得多也可能只是变贵了，不能证明以后还给这么多",
        ],
        [
            "国债（IEF）",
            "变少了",
            f"利率不动时每年多拿的，从 {s['1']['still']:.1f}% 降到 {s['2']['still']:.1f}%；另外每年 {-s['2']['moves']:.1f} 点是利率上升的一次性损失",
        ],
        ["通胀国债、信用债、贵金属", "分不清", "多数看不清，三段时间忽上忽下"],
        ["商品", "分不清（本来就没赚）", "两段亏，一段赚"],
        [
            "卖股市保险",
            "没有变少；但我们自己试的赚得少了",
            "每年能多拿的很稳，做的人变多；079、080、082 的钱都是 2017 年前赚的",
        ],
    ]
    return "<h2>9 一样一样说</h2>" + table(
        6,
        "每一样变少了吗，凭什么",
        ["哪一样", "变少了吗", "凭什么"],
        rows,
        "“没看到变少”是说这一页没有证据，不是说它一定还在；“分不清”是可能只是运气。",
        "没有一条够得上去改底仓。最站得住的两条：卖股市保险没有变少；国债在利率不动时能拿的钱少了。",
    )


def section_hypo() -> str:
    return (
        "<h2>10 两个想法（还没有检验）</h2><ol>"
        "<li><b>国债给得少，是因为短期利率追上来了，不是因为抢的人多了。</b>可以用德国、日本的国债来检验。</li>"
        "<li><b>股票的几种选法，只在美国变少。</b>可以用别的国家的股票检验；数据还没有。</li></ol>"
    )


def section_method() -> str:
    rows = [
        [
            "规模",
            "Banz（1981），JFE 9(1)",
            "1936–1975",
            "1981 年 3 月（ideas.repec.org）",
        ],
        [
            "价值",
            "Fama 和 French（1992），JF 47(2)",
            "1963–1990",
            "1992 年 6 月（ideas.repec.org）",
        ],
        [
            "动量",
            "Jegadeesh 和 Titman（1993），JF 48(1)",
            "1965–1989",
            "1993 年 3 月（ideas.repec.org）",
        ],
        [
            "盈利",
            "Novy-Marx（2013），JFE 108(1)",
            "1963–2010",
            "2013 年 4 月（ideas.repec.org，Crossref）",
        ],
        [
            "投资",
            "Cooper、Gulen、Schill（2008），JF 63(4)",
            "1968–2003",
            "2008 年 8 月，网上 7 月 19 日（Crossref）",
        ],
        [
            "基准",
            "McLean 和 Pontiff（2016），JF 71(1)",
            "97 个预测因子",
            "2016 年 2 月；26% 和 58% 引自摘要",
        ],
    ]
    return (
        "<h2>11 出处</h2><details><summary>论文、数据和算法（给研究员看）</summary>"
        + table(
            7,
            "五种选法各来自哪篇论文",
            ["溢价", "论文", "样本期", "发表（读过的页）"],
            rows,
            "发表日期来自论文索引网站；样本期是大家常引用的说法，没有在原文里核对。",
            "样本期差一两年，(a) 的数会变一点，(d) 不会。",
        )
        + "<p class='kind'>数据：Ken French 月度因子（2026-12-13 核对过，有几处小问题，不影响结论）；"
        "SPY、IEF 的总收益来自 yfinance（同一个数据商）；VIX 和十年期利率来自 FRED（VIXCLS、DGS10，1993 年起读）；持仓来自 CFTC 周报（周二持仓，周五发布；代码 1170E1、043602、088691、067651、085692）；"
        "策略的收益来自保存的记录，没有重跑。"
        "第二种算法（回归斜率、韦尔奇标准误、卷积）算出来一样。</p><p class='kind'>研究编号 G249。用到的 053、050、079、080、082 读的是交易所期货价格，所以整页只在本机看。结论框和前 10 节在核对时改过读错的句子，加了表 2b，改正了表 2 里国债一行的错位。论文的样本期没有一个是在原文里读到的，规模那篇有两种说法（1926–1975 和 1936–1975），这里用 1936–1975。</p></details>"
    )


def main() -> None:
    css = (
        "body{font-family:-apple-system,'PingFang SC',sans-serif;max-width:1080px;margin:16px auto;padding:0 14px;color:#1f2328;line-height:1.65;overflow-wrap:anywhere;background:#fff}"
        "h1{font-size:1.35em}h2{font-size:1.18em;margin-top:1.8em;border-bottom:1px solid #d0d7de;padding-bottom:4px}"
        ".wide{overflow-x:auto;-webkit-overflow-scrolling:touch}table{border-collapse:collapse;width:100%;margin:6px 0;font-size:.85em}"
        "th,td{border:1px solid #d0d7de;padding:4px 7px;text-align:left;vertical-align:top;overflow-wrap:normal;min-width:4em}th{background:#f6f8fa}"
        "td:first-child,th:first-child{position:sticky;left:0;background:#f6f8fa;min-width:7em}a{color:#0969da}"
        ".cap{font-weight:600;margin:16px 0 2px}.kind{color:#57606a;font-size:.85em}.how,.means{font-size:.92em;margin:3px 0}"
        ".box{border-left:4px solid #0969da;background:#f0f6ff;padding:8px 14px;margin:12px 0}.plotly-graph-div{max-width:100%}"
    )
    parts = [
        head_box(),
        section_how(),
        section_table1(),
        section_rolling(),
        section_assets(),
        section_quantity(),
        section_corr(),
        section_books(),
        section_cards(),
        section_verdict(),
        section_hypo(),
        section_method(),
    ]
    title = "长期持有各种风险拿到的好处，哪些变少了？国债变少了，别的看不清"
    html = (
        '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{title}</title><style>{css}</style>{plotly_script()}</head><body><h1>{title}</h1>"
        f"<p class='kind'>探索 · {J['made']} · 只在本机看</p>"
        + "\n".join(parts)
        + "</body></html>"
    )
    for path in (OUT, COPY):
        path.parent.mkdir(exist_ok=True)
        path.write_text(html + "\n")
        print("wrote", path, f"{len(html) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()

"""G249 page: 哪些溢价在变薄 (2026-12-22, researcher spare-1). Reads data/*.json made by thinning_premia.py, writes the page.

Every number in the conclusion box and in each "说明什么" line is tagged with the saved value it comes from (N); check_page.py
reads the page and the saved file again and shares no code with this file. The page stays on this Mac (it quotes the
CME-derived books 053, 050, 079, 080 and 082).
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import plotly_script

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
    "a": "(a) 首篇论文的样本",
    "b": "(b) 样本末到发表",
    "c": "(c) 发表后到 2016-12",
    "d": "(d) 2017-01 到 2025-09",
}
COL = {"a": "#8c959f", "b": "#bf8700", "c": "#0969da", "d": "#cf222e"}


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
        return "没降（降幅不到一个标准误，或涨了）"
    if c["t"] <= -2 and c["without"]["t"] <= -2:
        return "降了，去掉最大一段仍超出运气"
    if c["t"] <= -2:
        return "降了，超出运气；去掉最大一段后不到两个标准误"
    return "降了，但没超出两个标准误：分不清运气还是歇着"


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
    return (
        "<div class='box'><b>结论（先看这里）</b><ol>"
        "<li>五个股票因子里，四个在 2017 年以后比首篇论文的样本里赚得少（所有收益都是<b>扣成本前</b>、未扣卖空费）："
        f"规模 {N(p + 'SMB.change.diff', unit='点')}、价值 {N(p + 'HML.change.diff', unit='点')}、动量 {N(p + 'Mom.change.diff', unit='点')}、"
        f"投资 {N(p + 'CMA.change.diff', unit='点')}（每年百分点，(d) 减 (a)）；盈利 RMW 没降（{N(p + 'RMW.change.diff', unit='点')}）。</li>"
        f"<li><b>只有投资 CMA 的降幅超出两个标准误</b>（t {N(p + 'CMA.change.t')}），去掉最大的一段以后 t 是 {N(p + 'CMA.change.without.t')}，"
        "不到 2。五个里挑出一个“显著”不算意外，所以其余四个的降幅分不清是运气还是歇着。</li>"
        "<li><b>价格降、量不知道：</b>股票因子没有“卖家数量”，分不清变薄和歇着；这点只能写出来，不能猜。</li>"
        f"<li><b>卖波动的溢价价格没降：</b>VIX 减未来 21 个交易日的实现波动，四个时期的月均都在 {N('gap.0.mean', '.1f')} 到 "
        f"{N('gap.2.mean', '.1f')} 个波动点之间；同时 VIX 期货未平仓量从 2006 年的 {N('qty.vix_oi_2006', '.0f', 0.001, ' 千张')} 涨到 2018 年的 "
        f"{N('qty.vix_oi_2018', '.0f', 0.001, ' 千张')}。价格没降、量涨了很多，不符合“价降量涨”，所以没有变薄的迹象；杠杆基金空仓占比没怎么变，量涨不是只涨在一边。</li>"
        f"<li><b>国债是“价降、量涨”的那个：</b>2017 年起 IEF 超额收益每年 {N('ief.2.mean', unit='%')}（t {N('ief.2.t')}），之前是 "
        f"{N('ief.1.mean', unit='%')}；十年期国债期货里资管长仓占未平仓量从 {N('qty.tn_amlong_2006', '.0f', 1, '%')} 涨到 "
        f"{N('qty.tn_amlong_2025', '.0f', 1, '%')}，杠杆基金空仓占比从 {N('qty.tn_levshort_2006', '.0f', 1, '%')} 涨到 "
        f"{N('qty.tn_levshort_2025', '.0f', 1, '%')}。但 2017 年起的窗口含 2022 年加息，这是一次性价格冲击，不是溢价本身。</li>"
        "<li>这是描述，没有新试验、没有择时，任何记录的结论不变，也不改任何权重。全部数据都看过了，只能当线索。</li>"
        "</ol></div>"
    )


PAPERS_ORDER = ["SMB", "HML", "Mom", "RMW", "CMA"]


def section_how() -> str:
    return (
        "<h2>1 怎么读这页</h2><p>溢价就是一个价格：有人付钱，把一种风险甩给别人。价格降了有三种可能。"
        "<b>价降、量涨</b>：来接这份风险的人变多了，多半留得住（变薄）；<b>价降、量降</b>：愿意付钱买保护的人走了，可能回来；"
        "<b>价降、量不变或不知道</b>：运气或歇着，这页会写出分不清的是哪两个。</p>"
        "<p>四个固定窗口（不看数据先定）：(a) 首篇论文自己的样本；(b) 样本末到发表；(c) 发表后到 2016-12；(d) 2017-01 到 2025-09。"
        "外面的基准：McLean 和 Pontiff（2016）研究 97 个预测因子，样本外收益低 26%，发表后低 58%（Crossref 里的摘要原文，期刊页 403 没打开）。</p>"
        "<p class='kind'>符号：均值＝年化百分点（月均值 × 12）；波动＝年化百分点；夏普＝月均值 ÷ 月标准差 × √12，多空因子不扣现金；"
        "t＝均值 ÷ 标准误；标准误按月份互相独立算（有自相关时偏小）；变化＝(d) 的均值减 (a) 的均值，它的标准误＝两个标准误的平方和开方。"
        "* 表示这一格的均值近零（不到每年 0.5 点）或不到 24 个月，t 不可信；† 表示不到 24 个月。</p>"
    )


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
        "五个股票因子，四个窗口（扣成本前、未扣卖空费；单位：均值为每年百分点，夏普无单位，t 无单位，月数为个）",
        [
            "溢价",
            "首篇论文",
            WIN["a"],
            WIN["b"],
            WIN["c"],
            WIN["d"],
            "变化 (d)−(a)（点/年 ± 标准误）",
            "去掉最大一段后的变化（点/年 ± 标准误）",
            "状态",
        ],
        rows,
        "每格四行：均值（每年百分点）、夏普、t、月数。最后三列是变化、去掉最大一段的变化和状态。“最大一段”在 (a) 里去掉最好的连续 12 个月，"
        "在 (d) 里去掉 2007-06 到 2010-12 和 2020-02 到 2020-04 的月份（(d) 里只有 2020 年那一段）。",
        f"CMA 是唯一降幅超出两个标准误的（t {N('premia.CMA.change.t')}），去掉最大一段后是 {N('premia.CMA.change.without.t')}；"
        f"RMW 几乎没动（{N('premia.RMW.change.diff', unit='点')}）。样本末到发表的窗口（b）只有几个月到几年，格子不能当证据，所以带 †。"
        "我没有在任何一页论文本身上读到样本期，窗口 (a) 和 (b) 靠通行的样本期，见第 11 节。",
    )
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
        "四个窗口里每个因子的年均收益（每年百分点，扣成本前）",
        fig,
        "每组四根柱，从左到右是 (a)(b)(c)(d)。看最后一根（红）比第一根（灰）矮多少，再看表 1 里这个差是不是超出两个标准误。",
        f"最后一根柱在规模、价值、动量、投资上都比第一根矮，在盈利上不矮。矮得多的是价值（{N('premia.HML.change.diff', unit='点')}）和动量"
        f"（{N('premia.Mom.change.diff', unit='点')}），但它们的标准误也大，所以多半是“分不清”。",
        360,
    )
    return "<h2>2 股票因子：价格有没有降</h2>" + t1 + c1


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
    return "<h2>3 滚动五年均值：一段坏日子证明不了什么</h2>" + chart(
        2,
        "滚动五年均值与两倍标准误的带（因子：每年百分点，扣成本前；右下：波动点）",
        fig,
        "线是过去 60 个月的均值，浅蓝带是均值正负两倍标准误。线和带还碰得到零线，就说明这五年的结果和“没有溢价”分不开。",
        f"夏普 0.4 的溢价，五年均值为负的概率约是 {N('lose5', '.0%', 1)}（正态公式：夏普乘根号五，取负，查正态分布），也就是大约五年里有一次。"
        "所以一段差五年本身证明不了溢价没了；要看它连续几段、带宽以外、而且和别的证据同方向。",
        760,
    )


def section_assets() -> str:
    rows = []
    for lab, key, unit in [
        ("SPY 超额（现金之上）", "spy", "%"),
        ("IEF 超额（十年期国债 ETF）", "ief", "%"),
    ]:
        row = [lab]
        for i in range(4):
            e = J[key].get(str(i))
            row.append(
                "—"
                if e is None
                else f"{e['mean']:+.1f}<br>夏普 {e['sharpe']:+.2f}<br>t {e['t']:+.1f}<br>{e['n']} 个月"
            )
        rows.append(row)
    g = ["卖波动：VIX 减未来 21 日实现波动（波动点，每月第一个交易日）"]
    for i in range(4):
        e = J["gap"][str(i)]
        g.append(
            f"{e['mean']:+.2f} 点<br>标准误 {e['se']:.2f}<br>t {e['t']:+.1f}<br>{e['n']} 个月"
        )
    rows.append(g)
    t2 = table(
        2,
        "长线资产与卖波动，四个日历时期（单位：超额收益为每年百分点；卖波动一行为波动点；月数为个）",
        [
            "",
            "1993-01 到 2000-12",
            "2001-01 到 2009-12",
            "2010-01 到 2016-12",
            "2017-01 到 2025-09",
        ],
        rows,
        "这些资产没有可以引用的首篇论文样本（股票溢价和期限溢价早于我们有的数据），所以用固定的日历时期；格子写均值、夏普、t、月数。"
        "SPY 和 IEF 的收益是月度总收益减现金利率，扣成本前；IEF 从 2002-07 才有，第一个时期空着。",
        f"股票溢价在 2001 到 2009 年是丢掉的十年（{N('spy.1.mean', unit='%')} 每年），其余三个时期都在 {N('spy.0.mean', '.0f', 1, '%')} 上下；"
        f"国债最近一段是 {N('ief.2.mean', unit='%')}，含 2022 年的加息。卖波动的价格四个时期几乎一样。",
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
        row = [f"{zh} {m_}"]
        for i in range(3):
            e = J["modules"][m_][str(i)]
            row.append(f"{e['mean']:+.1f}<br>夏普 {e['sharpe']:+.2f}<br>t {e['t']:+.1f}")
        rows.append(row)
    t3 = table(
        3,
        "底仓六个模块（已存的每日收益，扣了台账成本，现金之上，放大到年波动 10%；单位：每年百分点）",
        ["模块", "2006-08 到 2011-12", "2012-01 到 2016-12", "2017-01 到 2021-12"],
        rows,
        "每个模块的收益已经按每一条规则扣过交易成本（盈透分层佣金加每边 5 个基点），并放大到同一个 10% 的年波动，所以可以直接比。"
        "这些模块只存到 2021-12，之后没有。",
        f"六个模块里只有国债在第一段赚得最多（{N('modules.TERM.0.mean', unit='%')}）然后掉下来，其余的 t 大多不到 2；商品两段为负（"
        f"{N('modules.COMMOD.1.mean', unit='%')} 在中间一段）。这么短的窗口，大多数变化分不清。",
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
        "六个模块三个时期的年均收益（每年百分点，扣成本后）",
        fig,
        "每组三根柱：灰、蓝、红是三个时期。看同一个模块三根柱的高度差，再对照表 3 的 t。",
        f"国债从第一根到第二根掉得最多，但第三根又回到 {N('modules.TERM.2.mean', unit='%')}；股票是一路往上（{N('modules.EQ.0.mean', unit='%')} 到 {N('modules.EQ.2.mean', unit='%')}）。"
        f"只有信用债是一路往下的（{N('modules.CREDIT.0.mean', unit='%')}、{N('modules.CREDIT.1.mean', unit='%')}、{N('modules.CREDIT.2.mean', unit='%')}），降幅小，t 都在一到二之间。",
        340,
    )
    return "<h2>4 长线资产、卖波动和底仓六个模块</h2>" + t2 + t3 + c6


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
    return "<h2>5 价格旁边放量</h2><p>价格和量各占一个上下排的图，不画双坐标轴。不用量去回归之后的收益，只放在一起看。</p>" + chart(
        4,
        "三对价格和量（上排价格，下排量）",
        fig,
        "每一对上排是溢价的价格，下排是同期的量；先看价格有没有降，再看量往哪走。2025 年只有到 9 月的周。",
        f"卖波动：价格大体不变，量从 {N('qty.vix_oi_2006', '.0f', 0.001, ' 千张')} 涨到 {N('qty.vix_oi_2025', '.0f', 0.001, ' 千张')}（2025 年）；"
        f"国债：资管长仓占比 {N('qty.tn_amlong_2006', '.0f', 1, '%')} 到 {N('qty.tn_amlong_2025', '.0f', 1, '%')}，杠杆基金空仓占比 "
        f"{N('qty.tn_levshort_2006', '.0f', 1, '%')} 到 {N('qty.tn_levshort_2025', '.0f', 1, '%')}。商品模块大多数年份没赚钱，管理资金的净多头来回摆，没有单调的方向。"
        "期权收入类基金：只有 DIVO 的发行页写了日期（2016 年 12 月，页上同时有 12 月 13 日和 14 日两个日期），其余几只的发行页没打开，"
        "所以没有这一路的量。",
        1150,
        legend_bottom=True,
    )


def section_corr() -> str:
    keys = [
        ("2007-2015 | all months", "2007 到 2015，全部月份"),
        ("2007-2015 | without 2008-06..2009-02 and 2020-02..04", "2007 到 2015，去掉两段危机"),
        ("2016-2025-09 | all months", "2016 到 2025-09，全部月份"),
        (
            "2016-2025-09 | without 2008-06..2009-02 and 2020-02..04",
            "2016 到 2025-09，去掉两段危机",
        ),
    ]
    fig = make_subplots(
        rows=2,
        cols=2,
        subplot_titles=[k[1] for k in keys],
        vertical_spacing=0.14,
        horizontal_spacing=0.1,
    )
    for i, (k, _) in enumerate(keys):
        c = pd.DataFrame(P4[k]["corr"])
        fig.add_trace(
            go.Heatmap(
                z=c.values,
                x=list(c.columns),
                y=list(c.index),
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
    return "<h2>6 溢价之间的相关</h2>" + chart(
        5,
        "月度溢价两两相关（相关系数无单位；SPY 和 IEF 是超额收益，vol_gap 是波动点）",
        fig,
        "每个格子是两个溢价在同一个月的相关，红正蓝负。左右两组是两个时期，上下两行是有没有那两段危机月份（2008-06 到 2009-02，2020-02 到 2020-04，按整月去掉）。",
        f"八个序列两两相关的平均值很接近零：前一时期 {N('corr.2007-2015 | all months.mean_pairwise', '+.2f')}，后一时期 "
        f"{N('corr.2016-2025-09 | all months.mean_pairwise', '+.2f')}。没有一个“都跟着一个共同的东西一起变薄”的迹象；去掉危机后几乎不变。"
        "平均相关接近零不等于没有大的两两相关（价值和动量在前一时期明显负相关），所以别只看平均。",
        900,
    )


def section_books() -> str:
    rows, order = [], []
    for k, v in J["books"].items():
        r = {x["window"]: x for x in v["rows"]}
        cells = [v["card"] + ("（CME 派生，只在本页）" if v["local"] else "")]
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
        "我们记录的账本，扣成本前后（毛、净、成本：每单位总敞口每年百分点；夏普无单位）",
        ["账本", "到 2009-12", "2010 到 2016", "2017-01 到 2025-09", "净夏普：前半 → 后半"],
        rows,
        "毛是还没扣交易成本，净是记录里扣了成本之后。成本＝毛减净。每个账本只用它保存下来的阶段，没有重跑；单位是每一单位总敞口。"
        "最后一列把记录一分为二，看净夏普有没有掉。",
        f"{N('books_summary.n_books', '.0f', 1)} 本账本里有 {N('books_summary.n_fell', '.0f', 1)} 本后半的净夏普低于前半：国债拍卖周期从 "
        f"{N('books_summary.auction_first', '+.2f')} 掉到 {N('books_summary.auction_second', '+.2f')}，再平衡从 "
        f"{N('books_summary.rebalance_first', '+.2f')} 掉到 {N('books_summary.rebalance_second', '+.2f')}。成本把毛收益吃掉最多的是这两本和季节性（看表里成本一行）。"
        "前后半只是把记录一分为二，不是发表日期；其中几本本来就为负，所以“掉”不一定是变薄。",
    )
    fig = go.Figure()
    labs = [
        v["card"].split(" ")[0] + " " + " ".join(v["card"].split(" ")[1:3])
        for v in J["books"].values()
    ]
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
                x=labs,
                y=ys,
                marker_color=col,
            )
        )
    fig.update_yaxes(title_text="净夏普（无单位）")
    c5 = chart(
        6,
        "每个账本三个时期的净夏普（扣成本后，无单位）",
        fig,
        "每组三根柱，灰蓝红是三个时期。看红是不是比灰矮；空缺是那个时期没有足够的天数。",
        f"两头都有的 {N('books_summary.n_with_both', '.0f', 1)} 本里，最近一个时期（红）比第一个时期（灰）矮的有 {N('books_summary.n_late_below_early', '.0f', 1)} 本。时期长短不同，t 都小，当线索看。",
        470,
    )
    return "<h2>7 扣成本后，我们自己的账本还剩多少</h2>" + t5 + c5


def section_cards() -> str:
    rows = [
        [
            "IDEA-077 月末换月",
            "训练期里，转月窗口的示意组合扣成本后比同仓位对照每年多 88 个基点；2000 到 2010 年多 210 个基点（t 2.39），2011 到 2021 年少 37 个基点（t −0.39）。",
            "卡片自己的数；扣成本后；基点/年",
        ],
        [
            "IDEA-079 卖 E-mini 跨式（CME 派生，只在本页）",
            "2010 到 2021 年每月净赚名义的 10.9 个基点（t 1.15），全部来自 2010 到 2016 年。",
            "卡片自己的数；基点/月，扣成本后",
        ],
        [
            "IDEA-080 卖 OZB 跨式（CME 派生，只在本页）",
            "2010 到 2021 年每周期毛赚 5.4 个基点（t 1.24），全部在 2017 年前；扣 1 倍成本后 −2.3 个基点。",
            "卡片自己的数；基点/周期，毛和净",
        ],
        [
            "IDEA-082 事件跨式（CME 派生，只在本页）",
            "收益全部在 2010 到 2016 年（净 9.4 个基点）；2017 到 2021 年是 −0.6。",
            "卡片自己的数；基点，净",
        ],
        ["IDEA-076 到期周", "没有衰减的记录：卡片只给了到期周的成交量和 VIX 的单期结果，没有分时期的收益。", "—"],
    ]
    return "<h2>8 已经有卡片看到衰减</h2>" + table(
        5,
        "已经记录过“前期有、后期没了”的卡片（引用卡片自己的话，不重算；单位见每行）",
        ["卡片", "它自己的数", "口径"],
        rows,
        "这些都是已有卡片的原话，不是这一页算的。三张卖波动的卡（079、080、082）读 CME 期货曲线，数字只留在本页。",
        "它们的共同点是收益集中在 2010 到 2016 年，后面的窗口为零或为负。但这里的“卖波动溢价价格没降”（第 4 节）是另一个量："
        "隐含减实现；卡片卖的是跨式加对冲，含成本和崩盘月，口径不同，不能直接比。",
    )


def section_verdict() -> str:
    rows = [
        [
            "规模 SMB",
            "分不清",
            f"降 {value('premia.SMB.change.diff'):+.1f} 点，标准误 {value('premia.SMB.change.se'):.1f}，没超出运气；没有量",
        ],
        [
            "价值 HML",
            "少算一点",
            f"降 {value('premia.HML.change.diff'):+.1f} 点（t {value('premia.HML.change.t'):+.2f}），2017 年起均值为负；去掉最大一段后只剩 t {value('premia.HML.change.without.t'):+.2f}",
        ],
        [
            "动量 Mom",
            "分不清",
            f"从 {value('premia.Mom.a.mean'):+.1f} 到 {value('premia.Mom.d.mean'):+.1f} 点，波动大，t 只有 {value('premia.Mom.change.t'):+.2f}",
        ],
        [
            "盈利 RMW",
            "可以算",
            f"变化 {value('premia.RMW.change.diff'):+.1f} 点，2017 年起 t {value('premia.RMW.d.t'):+.1f}",
        ],
        [
            "投资 CMA",
            "少算",
            f"唯一超出两个标准误的降幅（t {value('premia.CMA.change.t'):+.2f}），2017 年起均值为负",
        ],
        ["股票（SPY，现金之上）", "可以算，但会有丢掉的十年", "后三个时期稳在每年十几个百分点；2001 到 2009 年那一段为负"],
        ["国债", "少算", "2017 年起为负，含 2022；量涨（资管长仓、杠杆基金空仓都涨），没法把加息冲击和变薄分开"],
        ["通胀国债、信用债、贵金属", "分不清", "t 多数不到 2，三个窗口来回"],
        ["商品", "分不清（本来就没赚）", "两个窗口为负，一个为正"],
        ["卖波动（隐含减实现）", "可以算价格；我们账本的收益少算", "价格稳，量涨；账本 079、080、082 的收益都在 2017 年前"],
    ]
    return "<h2>9 对底仓的读法</h2>" + table(
        6,
        "每个溢价怎么读（读法，不是规则，也不改任何权重）",
        ["溢价", "读法", "理由"],
        rows,
        "“可以算”是说这一页没有看到它在变薄的证据；“少算”是看到降幅或最近为负；“分不清”是降幅在运气以内或窗口太短。"
        "“少算”的线（降幅 t 到 −1.6 以下，或最近为负）是看过数字后画的，所以只当读法。",
        "底仓可以放心算的只有两样：股票溢价（含丢掉十年的风险）和盈利 RMW；国债和价值、投资宜少算；其余分不清，既不加也不减。",
    )


def section_hypo() -> str:
    return (
        "<h2>10 两个假设（写下，不检验）</h2><ol>"
        "<li><b>国债变薄的话，别的国家的国债期货也应该有同样的“价降、量涨”。</b>可以在德国、日本等国债期货上用它没见过的数据检验：看资管长仓占比涨得多的国家，其 (d) 减 (a) 是不是更负。要新开一张卡，并且用没读过的数据。</li>"
        "<li><b>CMA 和价值的降幅只在美国股票里。</b>用美国以外的因子数据（Ken French 国际因子，本机没有，需要下载，要主管同意）检验：如果同一个公式在其他地方也降，才像是变薄。</li></ol>"
    )


def section_method() -> str:
    rows = [
        [
            "规模",
            "Banz（1981），JFE 9(1)",
            "1936–1975（未打开；一份副本写 1926–1975，另一处 1936–1975，没解决）",
            "1981 年 3 月（ideas.repec.org）",
        ],
        [
            "价值",
            "Fama 和 French（1992），JF 47(2)",
            "1963–1990（未打开；二手）",
            "1992 年 6 月（ideas.repec.org）",
        ],
        [
            "动量",
            "Jegadeesh 和 Titman（1993），JF 48(1)",
            "1965–1989（未打开；二手）",
            "1993 年 3 月（ideas.repec.org）",
        ],
        [
            "盈利",
            "Novy-Marx（2013），JFE 108(1)",
            "1963–2010（未打开）",
            "2013 年 4 月（ideas.repec.org，Crossref）",
        ],
        [
            "投资",
            "Cooper、Gulen、Schill（2008），JF 63(4)",
            "1968–2003（未打开；二手）",
            "2008 年 8 月，网上 7 月 19 日（Crossref）",
        ],
        [
            "基准",
            "McLean 和 Pontiff（2016），JF 71(1)",
            "97 个预测因子",
            "2016 年 2 月；摘要 26% 和 58% 来自 Crossref 的摘要，期刊页 403 没打开",
        ],
    ]
    return (
        "<h2>11 方法、来源、做不到的</h2>"
        + table(
            7,
            "首篇论文：发表日期在索引页读到，样本期没有一个在论文自己的页面读到（出版社页面都拒绝了）",
            ["溢价", "论文", "样本期", "发表（读过的页）"],
            rows,
            "发表日期来自 RePEc 和 Crossref 的索引页；样本期是通行说法，在表里标了“未打开”。窗口 (a) 和 (b) 的边界取决于样本期，窗口 (d) 不取决于。",
            "所以变化 (d)−(a) 的第二项（(a) 的均值）可能因为样本期的一两年而变；(d) 不会。要补上，得有人打开 PDF 读样本期。",
        )
        + "<p class='kind'>数据：Ken French 月度因子（本机数据湖，WARN 签字 2026-12-13，单位是小数：2020 年 3 月的 Mkt-RF 读出 −0.1337，只用来核对单位；1993 年前的 Mkt-RF 不读，RES-001/002）；"
        "SPY、IEF 的总收益来自 yfinance（同一个数据商）；VIX 来自 FRED VIXCLS；持仓来自 CFTC 周报（周二持仓，周五发布；代码 1170E1、043602、088691、067651、085692）；"
        "账本来自已存的阶段，没有重跑。做不到的：股票因子没有量；期权收入基金的发行日只读到 DIVO；没有首篇论文自己的样本页。"
        "第二种算法（回归斜率、韦尔奇标准误、卷积）与主算法一致到 1e−8。</p>"
    )


def main() -> None:
    css = (
        "body{font-family:-apple-system,'PingFang SC',sans-serif;max-width:1080px;margin:16px auto;padding:0 14px;color:#1f2328;line-height:1.65;overflow-wrap:anywhere;background:#fff}"
        "h1{font-size:1.35em}h2{font-size:1.18em;margin-top:1.8em;border-bottom:1px solid #d0d7de;padding-bottom:4px}"
        ".wide{overflow-x:auto;-webkit-overflow-scrolling:touch}table{border-collapse:collapse;width:100%;margin:6px 0;font-size:.85em}"
        "th,td{border:1px solid #d0d7de;padding:4px 7px;text-align:left;vertical-align:top;overflow-wrap:normal;min-width:4em}th{background:#f6f8fa}"
        "td:first-child,th:first-child{position:sticky;left:0;background:#f6f8fa;min-width:7em}"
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
    title = "哪些溢价在变薄"
    html = (
        '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{title}</title><style>{css}</style>{plotly_script()}</head><body><h1>{title}</h1>"
        f"<p class='kind'>探索分析报告 · 研究员会话 spare-1，任务 G249 · 生成于 {J['made']} · 只留在本机（引用了读 CME 期货曲线的账本 053、050、079、080、082）。</p>"
        + "\n".join(parts)
        + "</body></html>"
    )
    for path in (OUT, COPY):
        path.parent.mkdir(exist_ok=True)
        path.write_text(html + "\n")
        print("wrote", path, f"{len(html) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()

"""The Chinese exploration page of commodity funds (G279, 2026-12-23), from results/numbers.json and results/charts.json.

Nothing is computed about a later return here; every number of the page is read from the two files ``exploration.py`` writes.
Run (repo root): python knowledge/studies/2026-12-23_exploration_commodity-funds/build_page.py
"""

from __future__ import annotations

import json
import math
from html import escape
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.page_look import FONT, INK, LOOKS

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-23_商品基金_数据探索.html"
R = json.loads((HERE / "results/numbers.json").read_text())
C = json.loads((HERE / "results/charts.json").read_text())
TEAL, PURPLE, GREY, ORANGE = LOOKS["explore"].sign, LOOKS["screen"].ground, "#9aa5b1", "#d9662b"  # fmt: skip
RED_BLUE = [[0, "#b4532c"], [0.5, "#f3f4f5"], [1, "#0b7fa3"]]
NAME = {
    "USO": "原油 USO",
    "UNG": "天然气 UNG",
    "USL": "原油 USL",
    "BNO": "布伦特油 BNO",
    "DBO": "原油 DBO",
    "GSG": "一篮子 GSG",
    "DBA": "农产品 DBA",
    "CORN": "玉米 CORN",
    "WEAT": "小麦 WEAT",
    "SOYB": "大豆 SOYB",
    "CPER": "铜 CPER",
    "GLD": "黄金 GLD",
    "SLV": "白银 SLV",
    "PPLT": "铂金 PPLT",
    "PALL": "钯金 PALL",
    "SPY": "美国股票 SPY",
    "IEF": "7–10 年国债 IEF",
}
TWO = {t: v.replace(" 年国债 ", " 年<br>国债 ") if t == "IEF" else v.replace(" ", "<br>") for t, v in NAME.items()}  # fmt: skip
CORE = ["USO", "UNG", "GSG", "DBA", "GLD", "SLV"]
EIGHT = CORE + ["SPY", "IEF"]
SHORT = dict(zip(EIGHT, ["原油", "天然气", "一篮子", "农产品", "黄金", "白银", "股票", "国债"]))
MONTHS = [f"{m}月" for m in range(1, 13)]
_fig, _tab, _toc = [0], [0], []

CSS = """
body{font-family:%s;color:%s;background:#fff;margin:0 auto;max-width:920px;padding:12px 14px 60px;line-height:1.7;font-size:15px}
h1{font-size:23px;line-height:1.35;margin:10px 0 4px}h2{font-size:18px;border-bottom:1px solid #d0d7de;padding-bottom:4px;margin-top:38px}
.sub,.small{color:#57606a;font-size:13px}.box{border-left:5px solid %s;border-radius:6px;padding:8px 16px;background:#eef7fa}
.box li{margin:7px 0}.box h2{border:0;margin:4px 0}.wide{overflow-x:auto;max-width:100%%}
table{border-collapse:collapse;font-size:13px;margin:4px 0}th,td{border:1px solid #d0d7de;padding:4px 8px;vertical-align:top;min-width:3.6em}
th{background:#f6f8fa;text-align:left}.tight td{white-space:nowrap}.num td:not(:first-child){text-align:right}.num td.l{text-align:left}.tight th{white-space:nowrap}
.cap{font-weight:600;margin:24px 0 4px;font-size:14.5px}.how,.means{font-size:14px;margin:4px 0}.how{color:#57606a}
.toc a{display:inline-block;margin:2px 12px 2px 0;font-size:13.5px;color:#1553a8}.plotly-graph-div{max-width:100%%}
.notation{overflow-x:auto}math{font-size:1.15em}.formula{overflow-x:auto;text-align:center;margin:10px 0}
""" % (
    FONT,
    INK,
    TEAL,
)

# a wrapped legend on a narrow screen must not sit on the plot or on a sub-title
FIT_LEGENDS = """<script>
function fitLegends(){document.querySelectorAll('.js-plotly-plot').forEach(function(g){
var l=g.querySelector('.legend');if(!l)return;
var need=Math.ceil(l.getBoundingClientRect().bottom-g.getBoundingClientRect().top)+(g.querySelector('.annotation-text')?28:8);
var t=g._fullLayout.margin.t;if(need>t){var h=g._fullLayout.height+need-t;Plotly.relayout(g,{'margin.t':need,height:h}).then(function(){g.style.height=h+'px';g.parentNode.style.height=h+'px';});}});}
window.addEventListener('load',function(){setTimeout(fitLegends,150);});
window.addEventListener('resize',function(){setTimeout(fitLegends,400);});
</script>"""


# ----------------------------------------------------------------------------------------------------- small helpers
def pc(x, d=0, sign=True) -> str:
    if x is None:
        return "—"
    s = f"{abs(x) * 100:.{d}f}%"
    if float(f"{abs(x) * 100:.{d}f}") == 0:
        return s
    return ("−" if x < 0 else "+" if sign else "") + s


def num(x, d=2, sign=True) -> str:
    if x is None:
        return "—"
    s = f"{abs(x):.{d}f}"
    return s if float(s) == 0 else ("−" if x < 0 else "+" if sign else "") + s


def h2(title: str) -> str:
    n = len(_toc) + 1
    _toc.append((n, title))
    return f"<h2 id='s{n}'>{n}　{title}</h2>"


def _left(c) -> str:
    """Words in a table of numbers stay at the left."""
    c = str(c)
    return (
        " class='l'" if c[:1] in "期金银铂钯股国到一几" or (len(c) == 7 and c[4] == "-") else ""
    )


def table(title, head, rows, numbers=True) -> str:
    _tab[0] += 1
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join(
        "<tr>" + "".join(f"<td{_left(c)}>{c}</td>" for c in r) + "</tr>" for r in rows
    )
    return (
        f"<p class='cap'>表 {_tab[0]}　{title}</p><div class='wide'><table class='{'tight num' if numbers else ''}'>"
        f"<thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>"
    )


def chart(title, fig, how, means, height, legend=True, top=16) -> str:
    _fig[0] += 1
    fig.update_layout(
        template="plotly_white",
        font=dict(family=FONT, size=12, color=INK),
        margin=dict(l=8, r=10, t=max(top, 40) if legend else top, b=30),
        height=height,
        showlegend=legend,
        hovermode="closest",
        legend=dict(orientation="h", x=0, yref="container", y=0.995, yanchor="top"),
        hoverlabel=dict(font=dict(family=FONT)),
        dragmode=False,
    )
    fig.update_yaxes(automargin=True, zerolinecolor="#57606a", zerolinewidth=1)
    fig.update_xaxes(automargin=True)
    div = fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        config={
            "displayModeBar": False,
            "displaylogo": False,
            "responsive": True,
            "plotlyServerURL": "",
        },
    )
    return (
        f"<p class='cap'>图 {_fig[0]}　{title}</p>{div}<p class='how'><b>怎么看：</b>{how}</p>"
        f"<p class='means'><b>说明什么：</b>{means}</p>"
    )


def bar(x, y, name, color, d=0, unit="%", **kw):
    return go.Bar(
        x=x,
        y=y,
        name=name,
        marker_color=color,
        cliponaxis=False,
        hovertemplate="%{x}：%{y:+."
        + str(d)
        + "f}"
        + unit
        + "<extra>"
        + name
        + "</extra>",  # fmt: skip
        **kw,
    )


def hundred(xs):
    return [None if v is None else v * 100 for v in xs]


def math_block(tex: str, inner: str, display=True) -> str:
    """A formula as MathML with its LaTeX source inside: it shows without any library from the net."""
    d = " display='block'" if display else ""
    return (
        f"<math{d}><semantics><mrow>{inner}</mrow>"
        f"<annotation encoding='application/x-tex'>{escape(tex)}</annotation></semantics></math>"
    )


# ------------------------------------------------------------------------------------------------------------ sections
def conclusion() -> str:
    u, n, o = R["lag"]["USO"], R["lag"]["UNG"], R["same_oil"]["2010-07"]
    p, m = R["periods"]["funds"], R["macro"]["inflation"]
    s = R["spring_2020"]
    end = s["since_2019"][-1]
    return (
        "<div class='box'><h2>先看结论</h2><ul>"
        f"<li><b>油价没跌，原油基金跌掉八成多。</b>2007 到 2023 年，近月原油期货价从 {u['first_price']:.0f} 美元到 {u['last_price']:.0f} 美元"
        f"（{pc(u['price_total'])}），原油基金 USO 却是 {pc(u['fund_total'])}。2008 到 2023 年，天然气价跌了 {pc(abs(n['price_total']), sign=False)}，天然气基金 UNG 跌了 {pc(abs(n['fund_total']), 1, False)}。"
        "基金手里是每月要换一次的期货，不是油和气本身。</li>"
        f"<li><b>落后的钱，大部分花在换月上：下个月的合约更贵，每换一次就少拿几份。</b>UNG 每年落后 {abs(n['gap_mean']) * 100:.1f} 个百分点，换月价差占 {abs(n['slope_mean']) * 100:.1f} 个；"
        f"USO 每年落后 {abs(u['gap_mean']) * 100:.1f} 个，价差占 {abs(u['slope_mean']) * 100:.1f} 个，而且 2009、2016、2020 三年就占了全部落后的 {pc(u['worst_share'], sign=False)}。这是给过去算账，不是预测。</li>"
        f"<li><b>怎么换月，差别很大。</b>同样是美国原油，2010-07 到 2025-09，只拿近月的 USO 是 {pc(o['total']['USO'])}，把钱分在 12 个月份上的 USL 是 {pc(o['total']['USL'])}。"
        f"差距大半来自 2020 年：到 2021 年底，油价比 2019 年底高 {pc(end['price'], sign=False)}，USO 还低 {pc(abs(end['USO']), sign=False)}。去掉 2020 年，USL 每年只多 {(o['per_year_without_2020']['USL'] - o['per_year_without_2020']['USO']) * 100:.0f} 个百分点。</li>"
        f"<li><b>一篮子商品和通胀同起同落，黄金不是。</b>拿十二个月的收益和同期的物价涨幅比，相关（1 是完全同步，0 是没关系）一篮子是 {num(m['GSG']['corr'])}，黄金是 {num(m['GLD']['corr'])}；油价本身就算在物价里，所以前一个数天生偏高。"
        f"股票最差的 {R['periods']['bad_months']} 个月里正好反过来：一篮子也跌（调到同样 10% 波动，平均 {pc(p['GSG']['bad_mean'], 1)}），黄金平均 {pc(p['GLD']['bad_mean'], 1)}。</li>"
        "<li><b>对这个想法意味着什么：</b>“近月更贵的商品，拿着能赚钱”这个想法（IDEA-053）早先测过：拿价差给五只基金排队，猜不出下个月谁好，还不如只看谁平时波动小。"
        "价差能解释过去为什么亏，不等于能猜以后。这一页没有重测，也没有看到要改这个结果的理由。</li></ul></div>"
    )


def sec_what() -> str:
    e = {r["day"]: r for r in R["example"]["NG"]["rows"]}["2011-09-14"]
    o = {r["day"]: r for r in R["example"]["CL"]["rows"]}["2022-06-14"]
    a, b = e["c1"], e["c2"]
    old, new = 1000 / a, 1000 / b
    y = {r["year"]: r for r in R["lag"]["UNG"]["rows"]}[2011]
    yearly = (a / b) ** 12 - 1
    rows = []
    what = {
        "USO": "期货",
        "UNG": "期货",
        "USL": "期货，分在 12 个月份",
        "BNO": "期货",
        "DBO": "期货",
        "GSG": "一篮子期货，能源占大头",
        "DBA": "几种农产品期货",
        "CORN": "期货，分在几个月份",
        "WEAT": "期货，分在几个月份",
        "SOYB": "期货，分在几个月份",
        "CPER": "期货",
        "GLD": "金条",
        "SLV": "银条",
        "PPLT": "铂条",
        "PALL": "钯条",
        "SPY": "股票",
        "IEF": "国债",
    }
    for t, v in R["products"].items():
        back = v["won_back"] or "到 2025-09 还没有"
        rows.append([NAME[t], what[t], v["first"][:7], pc(v["per_year"], 1), pc(v["vol"], sign=False), pc(v["fall"], 1), f"{v['fall_from'][:7]} → {v['fall_to'][:7]}", back[:7] if back[0] == "2" else back])  # fmt: skip
    mi = "<mi>{}</mi>".format
    ln = "<mi>ln</mi><mo>(</mo><mn>1</mn><mo>+</mo>{}<mo>)</mo>".format
    formula = math_block(
        r"\ln(1+R)=\ln\frac{P_1}{P_0}+\ln(1+b)+g",
        ln(mi("R")) + "<mo>=</mo><mi>ln</mi><mfrac><msub><mi>P</mi><mn>1</mn></msub><msub><mi>P</mi><mn>0</mn></msub></mfrac><mo>+</mo>"
        + ln(mi("b")) + "<mo>+</mo>" + mi("g"),
    )  # fmt: skip
    u = {r["year"]: r for r in R["lag"]["USO"]["rows"]}[2016]
    sym = [
        ("R", mi("R"), "基金一年的收益，含分红", f"USO 2016 年：{pc(u['fund'], 1)}"),
        ("P_0,\\ P_1", "<msub><mi>P</mi><mn>0</mn></msub><mo>,</mo><msub><mi>P</mi><mn>1</mn></msub>", "上一年底和这一年底的近月期货价", f"涨了 {pc(u['price'], sign=False)}"),
        ("b", mi("b"), "闲钱买短期国债得到的利息", pc(u["bills"], 1)),
        ("g", mi("g"), "落后的部分：换月价差、管理费、换月日子不同，都在里面；负数 = 基金落后", num(u["gap"] * 100, 0) + " 个百分点（对数）"),
    ]  # fmt: skip
    notation = (
        "<section class='notation'><h3>符号说明</h3><table><tr><th>符号</th><th>意思</th><th>例子（USO，2016 年）</th></tr>"
        + "".join(f"<tr><td>{math_block(s, i, False)}</td><td>{m}</td><td>{x}</td></tr>" for s, i, m, x in sym)
        + "</table></section>"
    )  # fmt: skip
    return (
        h2("这是什么东西")
        + "<p>油和天然气没法放进保险柜，所以这类基金买的是<b>期货</b>：约定下个月按某个价交货的合约。合约会到期，基金不想真的收货，"
        "就得在到期前卖掉旧的、买进下一个月的，这叫<b>换月</b>。黄金、白银基金不一样，它们存着真的金条银条，不用换月。</p>"
        "<p><b>谁在拿，对面是谁。</b>买的多半是没有期货账户、想在股票账户里押油价或防通胀的人。换月时站在对面的，是有仓库的贸易商：买便宜的近月、卖贵的下个月，把货存一个月，赚中间的差价。"
        "所以基金的钱有三个来源：期货价自己的涨跌，闲钱的利息，和换月的得失。</p>"
        f"<p><b>一次换月的例子（真实价格，天然气，2011-09-14）。</b>快到期的合约卖 {a:.3f} 美元，下一个月的要 {b:.3f} 美元。手里有 1,000 美元：卖出 {old:.1f} 份，"
        f"只能买回 {new:.1f} 份，份数少了 {pc(1 - new / old, 1, False)}。换月那一刻没有亏钱，亏在后面：假设每个月都这样，贵买来的合约到期时又落回 {a:.2f} 美元，"
        f"那么天然气价格一分没变，一年换 12 次，钱就少了 {pc(abs(yearly), sign=False)}。实际上 2011 年近月价格跌了 {pc(abs(y['price']), sign=False)}，UNG 跌了 {pc(abs(y['fund']), sign=False)}。</p>"
        f"<p>反过来也有：2022-06-14 近月原油 {o['c1']:.2f} 美元，下一个月只要 {o['c2']:.2f} 美元，换月时份数反而多了 {pc(o['c1'] / o['c2'] - 1, 1, False)}。"
        "下个月更贵，叫<b>升水</b>，多半是眼下货太多、要付仓库钱；下个月更便宜，叫<b>贴水</b>，多半是眼下缺货。</p>"
        "<p>把一年的收益拆开：</p>" + f"<div class='formula'>{formula}</div>" + notation
        + table("拿期货的基金大多没有涨回原来的高点（截至 2025-09）", ["基金", "里面是什么", "开始", "每年收益", "一年波动", "最深跌幅", "从哪到哪", "什么时候涨回来"], rows)
        + "<p class='small'>每年收益按各自的历史算，起点不同，不能直接比高低。最深跌幅按每天的收盘算。最后两行是用来对照的股票和国债。</p>"
    )  # fmt: skip


def sec_lag() -> str:
    fig = make_subplots(
        rows=2,
        cols=1,
        vertical_spacing=0.13,
        subplot_titles=("原油：USO 和近月期货价", "天然气：UNG 和近月期货价"),
    )
    for i, t in enumerate(("USO", "UNG"), 1):
        r = R["lag"][t]["rows"]
        x = [k["year"] for k in r]
        fig.add_trace(bar(x, hundred(k["price"] for k in r), "近月期货价的涨跌", GREY, showlegend=i == 1, legendgroup="p"), i, 1)  # fmt: skip
        fig.add_trace(bar(x, hundred(k["fund"] for k in r), "基金的收益", TEAL, showlegend=i == 1, legendgroup="f"), i, 1)  # fmt: skip
        fig.update_yaxes(title_text="一年涨跌（%）", row=i, col=1)
    fig.update_layout(barmode="group", bargap=0.25)
    u, n = R["lag"]["USO"], R["lag"]["UNG"]
    U = {r["year"]: r for r in u["rows"]}
    N = {r["year"]: r for r in n["rows"]}
    first = chart(
        f"{u['years']} 年里 USO 有 {u['years_behind']} 年落后，UNG {n['years']} 年里有 {n['years_behind']} 年落后",
        fig,
        "每年两根条：灰的是期货价从年底到年底的变化，蓝绿的是同一年基金的收益。蓝绿比灰低，就是落后。",
        f"2009 年最典型：油价涨 {pc(U[2009]['price'], sign=False)}，USO 只涨 {pc(U[2009]['fund'], sign=False)}；天然气价几乎没动（{pc(N[2009]['price'])}），UNG 跌 {pc(abs(N[2009]['fund']), sign=False)}。"
        f"2016 年油价涨 {pc(U[2016]['price'], sign=False)}，USO 只涨 {pc(U[2016]['fund'], sign=False)}。也有反过来的年份：2022 年油价只涨 {pc(U[2022]['price'], sign=False)}，USO 涨 {pc(U[2022]['fund'], sign=False)}，"
        "因为那一年近月比远月贵。",
        560,
        top=62,
    )
    f2 = go.Figure()
    lim = [-95, 25]
    f2.add_trace(go.Scatter(x=lim, y=lim, mode="lines", line=dict(color=GREY, width=2, dash="dot"), name="完全相等", hoverinfo="skip"))  # fmt: skip
    mark = {"USO": {2009, 2016, 2020, 2022}, "UNG": {2009, 2012, 2020, 2023}}
    for t, col in (("USO", ORANGE), ("UNG", TEAL)):
        r = R["lag"][t]["rows"]
        f2.add_trace(
            go.Scatter(
                x=hundred(k["slope"] for k in r),
                y=hundred(k["gap"] for k in r),
                mode="markers+text",
                name=NAME[t],
                marker=dict(color=col, size=10, line=dict(color="white", width=1)),
                text=[str(k["year"]) if k["year"] in mark[t] else "" for k in r],
                textposition=["top left" if t == "UNG" or k["year"] == 2022 else "bottom right" for k in r],
                customdata=[k["year"] for k in r],
                hovertemplate="%{customdata} 年：价差 %{x:.0f}，比期货价多赚 %{y:.0f}<extra>" + NAME[t] + "</extra>",
            )
        )  # fmt: skip
    f2.update_xaxes(title="全年换月价差（百分点，负 = 下月更贵）", range=[-95, 28])
    f2.update_yaxes(title="基金比期货价多赚（百分点）", range=[-102, 28])
    second = chart(
        "一年落后多少，几乎就等于那一年的换月价差；只有 2020 年的 USO 例外",
        f2,
        "一个点是一年。横轴把那一年每天“近月比下个月贵百分之几”平均起来乘 12，负数就是下个月更贵；纵轴是基金比期货价多赚几个百分点（已扣掉利息），负数就是落后。点落在虚线上，落后就全部来自换月。",
        f"UNG 的相关是 {n['corr_gap_slope']:.3f}，USO 去掉 2020 年是 {u['corr_without_2020']:.3f}。2020 年 USO 落后 {abs(U[2020]['gap']) * 100:.0f} 个百分点，"
        f"价差只能解释 {abs(U[2020]['slope']) * 100:.0f} 个，剩下的多半是因为它在最低点附近改拿了更远的月份（见“分布”一节）。",
        430,
    )
    rows = []
    for t, v in (("USO", u), ("UNG", n)):
        rows.append([NAME[t], f"{v['rows'][0]['year']}–{v['rows'][-1]['year']}", pc(v["price_total"]), pc(v["bills_total"]), pc(v["fund_total"], 1), num(v["gap_mean"] * 100, 1), num(v["gap_median"] * 100, 1), "、".join(str(k) for k in v["worst_years"]), num(v["gap_mean_without_worst"] * 100, 1)])  # fmt: skip
    tab = table("UNG 几乎年年落后，USO 集中在三年（写着“每年落后”的列和最后一列，单位是百分点，按对数算）", ["基金", "年份", "期货价合计", "国债利息合计", "基金合计", "每年落后（平均）", "每年落后（中位数）", "最差的三年", "去掉这三年"], rows)  # fmt: skip
    o = R["same_oil"]["2010-07"]
    names = ["USO", "DBO", "USL", "BNO"]
    f3 = go.Figure()
    for k, lab, col in (("per_year", "全部月份", TEAL), ("per_year_without_2020", "去掉 2020 年", GREY)):  # fmt: skip
        v = hundred(o[k][t] for t in names)
        f3.add_trace(bar([TWO[t] for t in names], v, lab, col, 1, text=[num(a, 1) + "%" for a in v], textposition="outside"))  # fmt: skip
    f3.update_layout(barmode="group")
    f3.update_yaxes(title="每年收益（%）", range=[-10.5, 6.5])
    third = chart(
        "同样是油，只拿近月的 USO 最差，主要差在 2020 年",
        f3,
        f"四只油基金在同一段时间（2010-07 到 2025-09，{o['months']} 个月）的每年收益。BNO 拿的是欧洲定价的布伦特油，另外三只都是美国原油。",
        f"USO 每年 {pc(o['per_year']['USO'], 1)}，USL 每年 {pc(o['per_year']['USL'], 1)}，两只跟的是同一种油。去掉 2020 年，USO 就和 DBO 差不多了，和 USL 的差距从每年 {(o['per_year']['USL'] - o['per_year']['USO']) * 100:.0f} 个百分点缩到 "
        f"{(o['per_year_without_2020']['USL'] - o['per_year_without_2020']['USO']) * 100:.0f} 个。",
        330,
    )
    rest = {
        k: (v["gap_mean"] - v["slope_mean"]) * 100 for k, v in (("USO", u), ("UNG", n))
    }
    ev = R["same_oil"]["equal_vol"]
    third += table(
        "调到同样 10% 的波动，分散月份的 USL 好过 USO，但股票大跌时一样跌（2010-07 到 2025-09，已减去短期国债利息）",
        ["基金", "每年多赚", "夏普比", "最深跌幅", f"股票最差的 {ev['USO']['n_bad']} 个月平均"],
        [[NAME[t], pc(ev[t]["per_year"], 1), num(ev[t]["sharpe"]), pc(ev[t]["fall"]), pc(ev[t]["bad_mean"], 1)] for t in names],
    )  # fmt: skip
    third += (
        "<p class='small'>调到同样波动，是用整段时间的波动去缩放，只为了好比较，当时做不到。<b>夏普比</b>是“每承担一份波动，比存短期国债多赚几份”，0 等于白冒险。"
        f"USL 比 USO 好（{num(ev['USL']['sharpe'])} 对 {num(ev['USO']['sharpe'])}），但股票最差的月份里两只跌得差不多：换月的方法能省下平时的损失，躲不开油价本身的风险。</p>"
    )
    share = (
        f"UNG 每年落后 {abs(n['gap_mean']) * 100:.1f} 个百分点，其中换月价差占 {abs(n['slope_mean']) * 100:.1f} 个，剩下约 {abs(rest['UNG']):.1f} 个是管理费和别的开销。"
        f"USO 每年落后 {abs(u['gap_mean']) * 100:.1f} 个，换月价差占 {abs(u['slope_mean']) * 100:.1f} 个，剩下的 {abs(rest['USO']):.1f} 个大多是 2020 年那一次。"
    )
    share += f"三个年份占了 USO 全部落后的 {pc(u['worst_share'], sign=False)}；UNG 是 {pc(n['worst_share'], sign=False)}，它几乎每年都在亏这笔钱。"
    return (
        h2("比期货价落后多少，哪些年")
        + "<p>这里拿来对照的是美国能源信息署公布的<b>近月期货价</b>，不是油罐里现货的价格。研究库里没有现货价，所以这一页量不出“离现货差多少”，"
        "只量“离最近一个月的期货差多少”。这个来源到 2024 年 4 月为止，所以只比到 2023 年。</p>"
        + first
        + second
        + tab
        + f"<p>{share}</p>"
        + third
    )


def sec_dist() -> str:
    mids = np.arange(-9.75, 10, 0.5)
    normal = [0.5 * (math.erf((b + 0.25) / 2**0.5) - math.erf((b - 0.25) / 2**0.5)) for b in mids]  # fmt: skip
    ts = ["USO", "UNG", "GSG", "GLD"]
    fig = make_subplots(rows=2, cols=2, subplot_titles=[NAME[t] for t in ts], vertical_spacing=0.17, horizontal_spacing=0.09)  # fmt: skip
    for i, t in enumerate(ts):
        h = C["hist"][t]
        r, c = i // 2 + 1, i % 2 + 1
        y = [k / h["n"] * 100 for k in h["counts"]]
        fig.add_trace(go.Bar(x=mids, y=[v or None for v in y], name="真实的日子", marker_color=TEAL, showlegend=i == 0, hovertemplate="离平均 %{x:.1f} 倍波动：%{y:.2f}% 的日子<extra></extra>"), r, c)  # fmt: skip
        keep = [(a, b * 100) for a, b in zip(mids, normal) if b * 100 > 0.015]
        fig.add_trace(go.Scatter(x=[a for a, _ in keep], y=[b for _, b in keep], mode="lines", line=dict(color=ORANGE, width=2), name="同样宽的正态分布", showlegend=i == 0, hoverinfo="skip"), r, c)  # fmt: skip
        fig.update_yaxes(type="log", range=[-1.8, 1.5], tickvals=[0.1, 1, 10], ticktext=["0.1", "1", "10"], row=r, col=c)  # fmt: skip
        fig.update_xaxes(range=[-11, 11], row=r, col=c)
    fig.update_yaxes(title_text="占多少天（%）", col=1)
    fig.update_xaxes(title_text="离平均几倍波动", row=2)
    fig.update_layout(bargap=0.05)
    D = R["distribution"]
    first = chart(
        "四只基金的极端日子都比正态分布多好几倍",
        fig,
        "横轴是一天的涨跌相当于平时波动的几倍，纵轴是这种日子占多少（刻度每格十倍，方便看两头）。橙线是同样宽的正态分布，它在 4 倍以外几乎没有日子。最左、最右一格把更远的日子也算在内。",
        f"USO 超过 3 倍波动的日子有 {D['USO']['beyond3']} 天，正态分布只该有 {D['USO']['beyond3_normal']:.0f} 天；黄金 {D['GLD']['beyond3']} 天对 {D['GLD']['beyond3_normal']:.0f} 天。"
        f"USO 的尾巴大半来自一个春天：去掉 2020 年 2 到 5 月，尾巴厚度（超额峰度，正态是 0）从 {D['USO']['kurt']:.1f} 降到 {D['USO']['kurt_without_spring_2020']:.1f}；黄金去掉也不变（{D['GLD']['kurt']:.1f} 和 {D['GLD']['kurt_without_spring_2020']:.1f}）。",
        520,
        top=62,
    )
    rows = []
    for t in ["USO", "UNG", "GSG", "DBA", "GLD", "SLV", "CPER", "SPY"]:
        v = D[t]
        rows.append([NAME[t], f"{v['n']:,}", pc(v["sd"], 1, False), num(v["skew"], 1), num(v["kurt"], 1), num(v["kurt_without_spring_2020"], 1), f"{v['worst'][0][0]}　{pc(v['worst'][0][1], 1)}", f"{v['best'][0][0]}　{pc(v['best'][0][1], 1)}", f"{v['worst_month'][0]}　{pc(v['worst_month'][1])}", f"{v['best_month'][0]}　{pc(v['best_month'][1])}"])  # fmt: skip
    tab = table("除了天然气，各只的尾巴都厚；最差的日子多在 2008 和 2020 年", ["基金", "天数", "一天的波动", "偏向", "尾巴厚度", "去掉 2020 年春", "最差一天", "最好一天", "最差一月", "最好一月"], rows)  # fmt: skip
    tab += "<p class='small'><b>偏向</b>：负数是大跌比大涨更极端，正数反过来，0 是两边一样。<b>尾巴厚度</b>：正态分布是 0，越大说明极端的日子越多、越远。</p>"
    five = table(
        "USO 最差的五天全在 2020 年三、四月，UNG 散在好几年",
        ["名次", "USO 最差", "USO 最好", "UNG 最差", "UNG 最好"],
        [[f"{i + 1}"] + [f"{D[t][k][i][0]}　{pc(D[t][k][i][1], 1)}" for t in ("USO", "UNG") for k in ("worst", "best")] for i in range(5)],
    )  # fmt: skip
    s = R["spring_2020"]
    days = s["since_2019"]
    pick = [r for r in days if r["day"] in ("2020-02-20", "2020-03-31", "2020-04-28", "2020-06-30", "2020-12-31", "2021-12-31")]  # fmt: skip
    f2 = go.Figure()
    for k, lab, col in (("price", "近月期货价", GREY), ("USO", "USO（只拿近月）", ORANGE), ("USL", "USL（分在 12 个月份）", TEAL)):  # fmt: skip
        f2.add_trace(bar([r["day"][:4] + "<br>" + r["day"][5:] for r in pick], hundred(r[k] for r in pick), lab, col))  # fmt: skip
    f2.update_layout(barmode="group")
    f2.update_xaxes(type="category")
    f2.update_yaxes(title="比 2019 年底（%）", range=[-95, 35])
    last, low = pick[-1], pick[2]
    second = chart(
        "2020 年大跌以后，油价到 2021 年底涨回来了，USO 没有",
        f2,
        "每组三根条，都从 2019-12-31 算起。灰是期货价，橙是 USO，蓝绿是同样买美国原油但分散在 12 个月份的 USL。",
        f"到 2020-04-28，油价跌 {pc(abs(low['price']), sign=False)}，USO 跌 {pc(abs(low['USO']), sign=False)}，差不多。之后到年底油价涨了 {pc(s['price_from_2020_04_28_to_year_end'], sign=False)}，USO 只涨 {pc(s['uso_from_2020_04_28_to_year_end'], sign=False)}："
        f"它在最低点附近把钱挪到了更远、跌得更少的月份，反弹时也就涨得少。到 2021 年底油价 {pc(last['price'])}，USL {pc(last['USL'])}，USO {pc(last['USO'])}。",
        360,
    )
    P = s["prices"]
    ptab = table(
        "2020-04-20 最近一个月跌成负数，后面的月份第二天跌得更狠（原油期货价，美元一桶）",
        ["日子", "最近一个月", "第二个月", "第三个月", "第四个月"],
        [[k] + [num(v[str(i)], 2, False) for i in range(1, 5)] for k, v in P.items() if k in ("2019-12-31", "2020-03-31", "2020-04-17", "2020-04-20", "2020-04-21", "2020-04-28", "2020-06-30")],
    )  # fmt: skip
    a, b = s["april_20_21"]["USO"]
    note = (
        f"<p>2020-04-20 最近一个月的合约收在 −37.63 美元：没人有地方放油，持有人倒贴钱也要脱手。那天 USO 只跌 {pc(abs(a), sign=False)}，因为它已经不拿快到期的那一个月。"
        f"第二天轮到后面的月份：第二个月从 {P['2020-04-20']['2']:.2f} 跌到 {P['2020-04-21']['2']:.2f} 美元，第三个月从 {P['2020-04-20']['3']:.2f} 跌到 {P['2020-04-21']['3']:.2f} 美元，USO 跌 {pc(abs(b), sign=False)}。"
        f"整个四月：USO {pc(s['april']['USO'])}，USL {pc(s['april']['USL'])}，黄金 {pc(s['april']['GLD'])}，美国股票 {pc(s['april']['SPY'])}。</p>"
    )
    return h2("分布") + first + tab + five + second + ptab + note


def sec_macro() -> str:
    m = R["macro"]
    inf = m["inflation"]
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.07, subplot_titles=("物价比一年前涨了多少", "一篮子商品 GSG 过去十二个月的收益", "黄金 GLD 过去十二个月的收益"))  # fmt: skip
    for i, (k, col) in enumerate((("cpi_yoy_monthly", INK), ("gsg_12m", TEAL), ("gld_12m", ORANGE)), 1):  # fmt: skip
        v = {a: b for a, b in C[k].items() if a >= "2008-04"}
        fig.add_trace(go.Scatter(x=list(v), y=list(v.values()), mode="lines", line=dict(color=col, width=2), hovertemplate="%{x|%Y-%m}：%{y:.1f}%<extra></extra>"), i, 1)  # fmt: skip
        fig.update_yaxes(title_text="一年涨跌（%）", row=i, col=1)
    for a, b in (("2008-01", "2009-06-30"), ("2020-03", "2020-04-30")):
        fig.add_vrect(x0=max(a, "2008-04"), x1=b, fillcolor=GREY, opacity=0.25, line_width=0)  # fmt: skip
    first = chart(
        "一篮子商品和物价同起同落，黄金跟得很松",
        fig,
        "三张小图共用时间轴，每张自己的刻度。灰条是美国经济衰退。上面和中间的形状像不像，就是两者跟得紧不紧。",
        f"同一个十二个月里，一篮子和物价涨幅的相关是 {num(inf['GSG']['corr'])}，原油 {num(inf['USO']['corr'])}，农产品 {num(inf['DBA']['corr'])}，黄金 {num(inf['GLD']['corr'])}，国债 {num(inf['IEF']['corr'])}。"
        f"{inf['GSG']['n']} 个月的窗口互相重叠，真正独立的只有约 {inf['GSG']['n_years']} 年；只用整年算，一篮子是 {num(inf['GSG']['corr_calendar_years'])}。要记得油价本身就在物价里，这不是两件独立的事。"
        f"国债的 {num(inf['IEF']['corr'])} 几乎全靠 2021 年以后那一次通胀：只算到 2020 年是 {num(inf['IEF']['corr_to_2020'])}。一篮子不靠那一次（到 2020 年 {num(inf['GSG']['corr_to_2020'])}）；黄金到 2020 年还有 {num(inf['GLD']['corr_to_2020'])}，后来散了。",
        560,
        legend=False,
        top=28,
    )
    b = m["bands"]
    bands = ["低于 2%", "2% 到 4%", "高于 4%"]
    ts = ["GSG", "DBA", "GLD", "SPY", "IEF"]
    f2 = go.Figure()
    for k, col in zip(bands, (GREY, TEAL, ORANGE)):
        f2.add_trace(bar([TWO[t] for t in ts], hundred(b[t][k]["mean"] for t in ts), f"物价涨幅 {k}（{b['GSG'][k]['n']} 个月）", col, 1))  # fmt: skip
    f2.update_layout(barmode="group")
    f2.update_yaxes(title="折成一年（%，10% 波动）")
    g = b["GSG"]
    second = chart(
        "物价涨得快的月份，农产品最好，股票和国债平均是亏的",
        f2,
        "把每个月按<b>当月</b>的物价同比涨幅分成三组，看同一个月的收益（已减去短期国债利息，每只都调到一年 10% 的波动，好比较）。这是同一个月里的事，当月的物价要到下个月才公布，不能照着买。",
        f"物价涨幅超过 4% 的月份，一篮子折年 {pc(g['高于 4%']['mean'])}，股票 {pc(b['SPY']['高于 4%']['mean'])}。但这 {g['高于 4%']['n']} 个月只来自两段：2007-11 到 2008-09，和 2021-04 到 2023-05，等于两个例子。"
        f"一篮子的中位数是 {pc(g['高于 4%']['median'])}，涨的月份只有 {pc(g['高于 4%']['up'], sign=False)}，好成绩靠少数几个月；农产品稳一些，折年 {pc(b['DBA']['高于 4%']['mean'])}，{pc(b['DBA']['高于 4%']['up'], sign=False)} 的月份是涨的。黄金三组差不多。",
        360,
    )
    lag = m["cpi_lag"]
    f3 = go.Figure()
    x = ["同一个月", "晚 1 个月", "晚 2 个月", "晚 3 个月"]
    for k, lab, col in (("CL", "原油", ORANGE), ("RB", "汽油", TEAL)):
        f3.add_trace(bar(x, [v["corr"] for v in lag[k]], lab, col, 2, "", text=[num(v["corr"]) for v in lag[k]], textposition="outside"))  # fmt: skip
    f3.update_layout(barmode="group")
    f3.update_yaxes(title="和物价月涨幅的相关", range=[0, 0.75])
    s = lag["RB_slopes"]
    third = chart(
        "油价先动，物价在当月和下个月跟上，两个月后基本结束",
        f3,
        "先算油价（近月期货的月平均价）这个月涨了多少，再看同一个月、下个月、再下个月的物价涨幅。条越高跟得越紧。2006-01 到 2024-03。",
        f"汽油期货价一个月涨 10%，物价当月多涨 {s['same'] * 10:.2f}%，下个月再多涨 {s['next'] * 10:.2f}%（t 值 {s['same_t']:.1f} 和 {s['next_t']:.1f}，{s['n']} 个月）。去掉 2020 年春天，相关差不多（当月 {num(lag['RB'][0]['without_spring_2020'])}）。"
        "反方向（物价出来以后基金怎么走）没有看，那属于预测。",
        330,
    )
    sm = m["same_month"]
    rows = []
    for t in EIGHT:
        rows.append([NAME[t]] + [num(sm[k][t][w]) for k in ("dollar", "real_yield", "credit") for w in ("to_2021", "from_2022")])  # fmt: skip
    gy = m["gold_real_yield"]
    tab = table(
        "美元涨、商品跌的关系，2022 年以后只剩金银还清楚（同一个月的相关；到 2021 年 176 个月，2022 年起 45 个月）",
        ["基金", "美元　到 2021", "美元　2022 起", "真实利率　到 2021", "真实利率　2022 起", "信用利差　到 2021", "信用利差　2022 起"],
        rows,
    )  # fmt: skip
    text = (
        f"<p><b>美元。</b>到 2021 年，美元涨、商品跌很清楚（一篮子 {num(sm['dollar']['GSG']['to_2021'])}）；2022 年以后没了（{num(sm['dollar']['GSG']['from_2022'])}）。这是没想到的，可能和 2022 年油价、美元一起涨有关，这里没有单独查。黄金和美元的反向关系还在（{num(sm['dollar']['GLD']['from_2022'])}）。</p>"
        f"<p><b>真实利率</b>（十年期国债利率减去市场预期的通胀）。黄金和它当月反着走，两段都是：真实利率一个月升 0.1 个百分点，黄金当月平均少 {abs(gy['to_2021']['slope']) * 10:.1f}%（到 2021）和 {abs(gy['from_2022']['slope']) * 10:.1f}%（2022 起）。"
        f"但水平脱开了：2022 年起真实利率升了 {gy['from_2022']['real_yield_change']:.1f} 个百分点，黄金反而涨了 {pc(gy['from_2022']['gold'], sign=False)}。月度关系还在，长期涨势不能用它解释。</p>"
        f"<p><b>信用利差</b>（中等评级公司债比国债多付的利率，越大说明大家越怕公司还不起钱）。利差拉大的月份，一篮子商品跌（{num(sm['credit']['GSG']['corr'])}，全部 {sm['credit']['GSG']['n']} 个月），方向和股票一样（{num(sm['credit']['SPY']['corr'])}）；黄金几乎无关（{num(sm['credit']['GLD']['corr'])}）。</p>"
    )
    rc = R["recessions"]
    sp = rc["split_2008"]
    names = list(rc["funds"])
    rec = table(
        "两次衰退里原油和一篮子都大跌，黄金和国债都涨（原始收益，没有调整波动）",
        ["基金", "2008-01 到 2009-06", "其中 2008 年 6 月以前", "其中 2008 年 7 月以后", "2020-03 到 2020-04"],
        [[NAME[t], pc(rc["funds"][names[0]][t]), pc(sp["before"][t]), pc(sp["after"][t]), pc(rc["funds"][names[1]][t])] for t in EIGHT],
    )  # fmt: skip
    op = rc["oil_peak"]
    rtext = (
        f"<p>2008 年那次，商品倒得比股票晚：衰退头六个月一篮子还涨了 {pc(sp['before']['GSG'], sign=False)}，股票已经跌了 {pc(abs(sp['before']['SPY']), sign=False)}；七月以后一篮子跌 {pc(abs(sp['after']['GSG']), sign=False)}，比股票还深。"
        f"油价的最高月平均价在 2008-06，比衰退开始晚 {op[1]['months_after_nber_peak']} 个月；2001 年那次早 {abs(op[0]['months_after_nber_peak'])} 个月，2020 年那次早 {abs(op[2]['months_after_nber_peak'])} 个月。三次三个样，没有固定的先后（只在衰退开始前一年以内找最高点）。</p>"
    )
    fd = R["fed"]
    fed = table(
        "两次降息期间能源大跌、黄金涨；两次加息期间没有共同方向（第一次动到最后一次动，原始收益）",
        ["基金"] + list(fd),
        [[NAME[t]] + [pc(v[t]) for v in fd.values()] for t in EIGHT] + [["近月原油期货价"] + [pc(v["crude"]) for v in fd.values()]],
    )  # fmt: skip
    ftext = (
        "<p>两次降息期间，原油、天然气和一篮子都跌了两成以上，农产品跌不到一成，黄金反而涨；这两次降息都碰上了衰退。两次加息期间没有共同的方向。四段都是个例，不能当规律。2024 年 9 月开始的降息到数据结束时还没走完，没有列。"
        f"2015 到 2018 年加息期间油价涨了 {pc(fd['加息 2015-12 到 2018-12']['crude'], sign=False)}，USO 却是 {pc(fd['加息 2015-12 到 2018-12']['USO'])}，又是亏在换月上。</p>"
    )
    return (
        h2("和宏观的关系") + first + second + third + tab + text + rec + rtext + fed + ftext
    )


def sec_periods() -> str:
    y = R["periods"]["years"]
    yrs = [str(k) for k in range(2008, 2026)]
    z = [[y[t][k] * 100 for k in yrs] for t in EIGHT]
    fig = go.Figure(
        go.Heatmap(
            z=list(map(list, zip(*z))),
            y=yrs,
            x=[SHORT[t] for t in EIGHT],
            zmin=-60,
            zmax=60,
            colorscale=RED_BLUE,
            showscale=False,
            text=[[f"{v:+.0f}".replace("-", "−") for v in r] for r in zip(*z)],
            texttemplate="%{text}",
            textfont=dict(size=11),
            customdata=[[NAME[t] for t in EIGHT] for _ in yrs],
            hovertemplate="%{customdata} %{y} 年：%{z:+.1f}%<extra></extra>",
            xgap=2,
            ygap=2,
        )
    )  # fmt: skip
    fig.update_yaxes(autorange="reversed", type="category")
    fig.update_xaxes(side="top", tickangle=0, tickfont=dict(size=11))
    neg = sum(v < 0 for v in (y["UNG"][k] for k in yrs))
    first = chart(
        f"天然气基金 18 年里 {neg} 年亏钱；2021、2022 年是一篮子最好的两年",
        fig,
        "每格是那一年的总收益（%，没有调整波动）。红褐是亏，蓝绿是赚，颜色越深越多。2025 年只到九月。",
        f"一篮子 GSG 在 2014、2015 年各跌 {pc(abs(y['GSG']['2014']), sign=False)} 和 {pc(abs(y['GSG']['2015']), sign=False)}，2021、2022 年涨 {pc(y['GSG']['2021'], sign=False)} 和 {pc(y['GSG']['2022'], sign=False)}。一篮子的好收益集中在少数几年，中间要等很久。",
        560,
        legend=False,
        top=40,
    )
    f = R["periods"]["funds"]
    ps = ["2007-2013", "2014-2019", "2020-2025"]
    order = sorted(EIGHT, key=lambda t: -f[t]["sharpe"])
    rows = [[NAME[t], num(f[t]["sharpe"]), pc(f[t]["fall"]), pc(f[t]["bad_mean"], 1)] + [num(f[t][p]["sharpe"]) for p in ps] + [pc(f[t][p]["fall"]) for p in ps] for t in order]  # fmt: skip
    tab = table(
        "调到同样 10% 的波动，黄金和股票差不多，原油和一篮子是白冒险（2007-05 到 2025-09，已减去短期国债利息）",
        ["基金", "夏普比", "最深跌幅", f"股票最差的<br>{R['periods']['bad_months']} 个月平均", "夏普比<br>07–13 年", "夏普比<br>14–19 年", "夏普比<br>20–25 年", "跌幅<br>07–13 年", "跌幅<br>14–19 年", "跌幅<br>20–25 年"],
        rows,
    )  # fmt: skip
    return (
        h2("不同时期")
        + first
        + "<p>各基金的波动差很多（天然气一年近 50%，国债不到 7%），直接比收益不公平。下表把每只都缩放到一年 10% 的波动，用的是整段时间的波动，只为了好比较，当时做不到。"
        "</p>"
        + tab
        + f"<p>整段看，黄金的夏普比（{num(f['GLD']['sharpe'])}）和美国股票（{num(f['SPY']['sharpe'])}）差不多，最深跌幅还小一点；一篮子（{num(f['GSG']['sharpe'])}）和原油（{num(f['USO']['sharpe'])}）是白冒险，天然气（{num(f['UNG']['sharpe'])}）是一直在亏。"
        f"一篮子三段的夏普比是 {num(f['GSG'][ps[0]]['sharpe'])}、{num(f['GSG'][ps[1]]['sharpe'])}、{num(f['GSG'][ps[2]]['sharpe'])}，好坏取决于哪一段；中间那段差，主要是 2014、2015 年油价自己跌了一大半。</p>"
    )


def sec_relations() -> str:
    P, L = R["periods"], R["relations"]
    f = P["funds"]
    ts = sorted(EIGHT, key=lambda t: f[t]["bad_mean"])
    fig = go.Figure()
    for k, lab, col in (("bad_mean", "平均", TEAL), ("bad_median", "中位数", GREY)):
        v = hundred(f[t][k] for t in ts)
        fig.add_trace(go.Bar(y=[NAME[t] for t in ts], x=v, name=lab, orientation="h", marker_color=col, text=[num(a, 1) + "%" for a in v], textposition="outside", cliponaxis=False, hovertemplate="%{y}：%{x:+.1f}%<extra>" + lab + "</extra>"))  # fmt: skip
    fig.update_layout(barmode="group")
    fig.update_xaxes(title="当月收益（%，都调到一年 10% 波动）", range=[-5.8, 2.2])
    first = chart(
        "股票最差的月份里，只有黄金和国债平均是正的",
        fig,
        f"挑出 2007-05 到 2025-09 美国股票最差的十分之一月份（{P['bad_months']} 个），看同一个月别的东西怎么样。",
        f"一篮子平均 {pc(f['GSG']['bad_mean'], 1)}，{P['bad_months']} 个月里只有 {f['GSG']['bad_up']} 个月是涨的；黄金平均 {pc(f['GLD']['bad_mean'], 1)}，{f['GLD']['bad_up']} 个月涨。国债平均 {pc(f['IEF']['bad_mean'], 1)}，中位数只有 {pc(f['IEF']['bad_median'], 1)}，说明平均靠少数几个月：去掉 2008 年只剩 {pc(P['ief_bad_mean_without_2008'], 1)}，其中 2022 年的 {P['bad_2022']['n']} 个月，国债有 {P['bad_2022']['ief_down']} 个月跟着跌。",
        430,
    )
    rows = []
    for t in EIGHT:
        r = [NAME[t]]
        for o in ("SPY", "IEF"):
            for k in ("all", "without_spring_2020", "bad"):
                r.append(num(L[k][o].get(t)))
        rows.append(r)
    tab = table(
        f"原油和一篮子跟股票同向、跟国债反向，黄金和股票几乎无关（月度相关，{L['n']} 个月；股票最差的 {L['n_bad']} 个月）",
        ["基金", "和股票", "去掉 2020 年春", "股票最差的月份", "和国债", "去掉 2020 年春", "股票最差的月份"],
        rows,
    )  # fmt: skip
    y = L["both_fell_years"]["2022"]
    m = L["both_fell_months"]
    p = L["by_period"]
    text = (
        f"<p><b>股票和国债一起跌的时候。</b>2008 年以来只有 2022 这一年两样都亏：股票 {pc(y['SPY'])}，国债 {pc(y['IEF'])}，一篮子 {pc(y['GSG'])}，原油基金 {pc(y['USO'])}，黄金 {pc(y['GLD'])}。一篮子在这一年帮了大忙，但只有一个例子。"
        f"换成单个月看就不一样了（原始收益）：股票和国债同月下跌的有 {m['n']} 个月，一篮子平均 {pc(m['mean']['GSG'], 1)}，只有 {m['up']['GSG']} 个月涨；黄金平均 {pc(m['mean']['GLD'], 1)}。所以“股票和国债一起跌时商品能顶住”，按整年看成立过一次，按单个月看不成立。</p>"
        f"<p><b>关系会变。</b>一篮子和股票的相关从 2007–2013 年的 {num(p['SPY']['2007-2013']['GSG'])} 降到 2020–2025 年的 {num(p['SPY']['2020-2025']['GSG'])}。一篮子和国债一直是反着的（{num(L['all']['IEF']['GSG'])}），和前面“物价涨得快时一个好一个差”对得上。"
        f"“一篮子”也不分散：GSG 和 USO 的相关是 {num(L['pair_all']['USO-GSG'])}，能源占了大头；和黄金只有 {num(L['pair_all']['GSG-GLD'])}。</p>"
    )
    return h2("和股票、国债的关系") + first + tab + text


def sec_season() -> str:
    s = R["season"]
    n, g = s["NG"], s["RB"]
    fig = make_subplots(rows=2, cols=2, vertical_spacing=0.17, horizontal_spacing=0.12, subplot_titles=(f"天然气价（{n['years']} 年）", f"汽油价（{g['years']} 年）", "天然气：下月合约", "汽油：下月合约"))  # fmt: skip
    for c, v in ((1, n), (2, g)):
        fig.add_trace(bar(MONTHS, hundred(v["mean"]), "平均", TEAL, 1, showlegend=c == 1, legendgroup="a"), 1, c)  # fmt: skip
        fig.add_trace(go.Scatter(x=MONTHS, y=hundred(v["median"]), mode="markers", name="中位数", marker=dict(color=INK, size=7), showlegend=c == 1, legendgroup="b", hovertemplate="%{x}：%{y:+.1f}%<extra>中位数</extra>"), 1, c)  # fmt: skip
        fig.add_trace(bar(MONTHS, hundred(v["gap_mean"]), "平均", TEAL, 1, showlegend=False, legendgroup="a"), 2, c)  # fmt: skip
        fig.add_trace(go.Scatter(x=MONTHS, y=hundred(v["gap_median"]), mode="markers", name="中位数", marker=dict(color=INK, size=7), showlegend=False, legendgroup="b", hovertemplate="%{x}：%{y:+.1f}%<extra>中位数</extra>"), 2, c)  # fmt: skip
    fig.update_yaxes(title_text="比当年平均（%）", row=1, col=1)
    fig.update_yaxes(title_text="比近月贵多少（%）", row=2, col=1)
    fig.update_xaxes(tickvals=[f"{k}月" for k in (1, 4, 7, 10)])
    first = chart(
        "天然气年底贵、汽油春夏贵，期货价早就把季节算进去了",
        fig,
        "上排：每个月的近月价比同一年的平均价高多少。下排：在那个月份里，下一个月的合约比近月贵多少。柱是平均，黑点是中位数，两者差得远说明被几个年份带偏。",
        f"汽油更有规律：四月、五月、六月都是 {g['years']} 年里有 {min(g['above'][3:6])} 年高于当年平均。天然气没那么稳：十一月 {n['years']} 年里有 {n['above'][10]} 年高，一月只有 {n['above'][0]} 年高，平均是被少数几年拉高的。"
        f"九月、十月天然气的下个月合约平均贵 {pc(n['gap_mean'][8], sign=False)} 和 {pc(n['gap_mean'][9], sign=False)}，二月汽油贵 {pc(g['gap_mean'][1], sign=False)}：想赚“冬天涨价”的人，换月时已经先付了这笔钱。",
        540,
        top=62,
    )
    return (
        h2("天然气和汽油的季节")
        + first
        + "<p class='small'>这里的“当年平均”要到年底才知道，所以只能用来描述，不能照着买卖。汽油数据只有一个来源，没有第二家可以核对。基金自己按月份的收益没有看：那已经是一条买卖规则了。</p>"
    )


def sec_card() -> str:
    s = R["signal"]
    fig = make_subplots(rows=2, cols=1, vertical_spacing=0.15, subplot_titles=("原油", "天然气"))  # fmt: skip
    for i, (k, col) in enumerate((("CL", ORANGE), ("NG", TEAL)), 1):
        v = s[k]["by_year"]
        fig.add_trace(bar([int(a) for a in v], hundred(v.values()), {"CL": "原油", "NG": "天然气"}[k], col), i, 1)  # fmt: skip
        fig.update_yaxes(title_text="占多少月底（%）", range=[0, 105], row=i, col=1)
        fig.update_xaxes(range=[1992.3, 2023.7], row=i, col=1)
    c, n = s["CL"], s["NG"]
    first = chart(
        "近月比下个月贵的时候：原油成片出现，天然气零零散散",
        fig,
        "每根条是那一年 12 个月底里，有几成是“近月比下个月贵”（缺货的样子）。没有条就是一个月都没有。",
        f"原油 1993 年以来有 {pc(c['share_all'], sign=False)} 的月底是这样，2010 年后是 {pc(c['share_card_window'], sign=False)}，常常连着几年有、连着几年没有。天然气只有 {pc(n['share_all'], sign=False)}，而且集中在 11 月到 1 月和 6 月，"
        f"2010 年后来回翻了 {n['flips_card_window']} 次：多半是季节，不是缺货。每天都算和只算月底差不多（原油 {pc(c['share_sessions_card_window'], sign=False)} 对 {pc(c['share_card_window'], sign=False)}）。",
        430,
        legend=False,
        top=28,
    )
    tab = table(
        "当时记录的结果：排队猜不出下个月谁好（2026-11-08，样本 2010-07 到 2025-03）",
        ["看什么", "结果", "说明什么"],
        [
            ["得分次序和下个月收益次序，对得上吗", "对不上", "和随便排没有分别"],
            ["和更简单的排法比", "都输了", "只看波动大小、只看过去一年涨跌，都比它排得准"],
            ["只买排第一的那只", "亏", "扣掉现金利息和成本后是负的，也不如五只平均买"],
            ["五只基金平均买（对照）", "不赚不亏", "同一段时间，刚好和放在现金里一样"],
            ["买靠前的，同时卖空一样多靠后的", "小赚", "必须同时卖空，只买不卖得不到"],
            ["结论", "没过", "事先写好的门槛没有达到"],
        ],
        numbers=False,
    )  # fmt: skip
    tab += "<p class='small'>三个组合都已减去短期国债利息和买卖成本。这次测试用的远近月价来自交易所，按授权这里只写结论，不写数字。</p>"
    return (
        h2("用到这一页的想法：近月更贵的商品，拿着能赚钱吗（IDEA-053）")
        + "<p><b>想法。</b>油田、矿山怕价格跌，愿意便宜一点把以后的产量先卖掉；谁接过来，谁就替他们担风险，应当得到报酬。眼下缺货时，近月比远月贵，拿着期货每次换月还能多换到几份。"
        "所以给五只基金（原油、天然气、黄金、白银、铜）按“近月比下个月贵多少”排队，每月买排第一的那只。付钱的人是要保价的生产商，和急着要货的买家。</p>"
        + first
        + "<p><b>为什么这个排队没什么可排的。</b>按当时的记录，黄金、白银几乎没有近月更贵的月底，铜也很少。金属能一直存着，下个月的价就是这个月的价加上利息，不反映缺不缺货。"
        "结果五只基金的次序几乎是固定的：金属在中间，天然气垫底，只有原油在动。</p>"
        + tab
        + "<p><b>和这一页的关系。</b>前面说明价差能把<b>同一年</b>的亏损算清楚；这个测试问的是能不能猜<b>下个月</b>。两件事不矛盾：今天的价差谁都看得见，如果大家已经按它出价，它就只解释过去，不再告诉你下个月。"
        "测试已经做完，这一页没有再算任何“信号之后的收益”。</p>"
    )


def sec_data() -> str:
    p = R["products"]
    rows = [
        ["基金、股票、国债的每日总收益", "雅虎财经", "各基金开始日到 2025-09-30", "已检查。CPER（铜）有 "
         f"{p['CPER']['no_volume_days']} 天没有成交，其中 2014-12-04 和 2015-02-02 的价是错的；没成交的日子并到下一个有成交的日子，月收益不受影响。USO 2020 年 8 股并 1 股、UNG 2018 年 4 股并 1 股，这里用总收益，不受影响"],
        ["原油、天然气、汽油的前四个月期货价", "美国能源信息署", "1993-01 到 2024-04-05", "官方已停更，只能看历史。汽油没有第二家可以核对，只用在两张图里：油价带动物价，和季节。2020-04-20 近月原油是负数，算不出百分比，那一天不在换月价差里"],
        ["物价、美元、真实利率、信用利差、短期利率", "圣路易斯联储", "到 2025-09-30", "用的是现在能查到的修订后数字，不是当时公布的，所以只用来描述。数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪"],
        ["衰退起止", "美国国家经济研究局", "2001 年起三次", "事后很久才公布，当时不知道"],
    ]  # fmt: skip
    return (
        h2("数据从哪来、哪里有问题")
        + table("用了什么", ["数据", "来源", "时间", "要注意的"], rows, numbers=False)
        + "<ul><li><b>没有现货价。</b>原油、天然气、汽油的现货价，和黄金、白银、铜的现货价，研究库里都没有。所以原油和天然气用近月期货价代替；别的基金没有对照价，只报告它们自己的收益。</li>"
        "<li><b>没有 DBC。</b>这只大型一篮子基金不在库里，用同类的 GSG；汽油基金 UGA 也没有。</li>"
        "<li><b>已经关掉的基金不在里面。</b>活下来的基金看起来会比真实情况好一些。</li>"
        "<li><b>落后的部分没有再细分。</b>管理费、换月的具体日子、2020 年换到更远月份，都和换月价差合在一个数里。</li></ul>"
    )


def sec_ideas() -> str:
    a = R["same_oil"]["2008-01"]
    o, q = a["per_year"], a["per_year_without_three"]
    return (
        h2("能衍生的想法") + "<p>只是想法，没有测试过。每条写明谁付钱、看到什么就算错。</p><ol>"
        f"<li><b>要拿油，就拿分散在各个月份的那种。</b>2008 年以来 USL 比 USO 每年多 {(o['USL'] - o['USO']) * 100:.1f} 个百分点；去掉 2009、2016、2020 三年，只剩 {(q['USL'] - q['USO']) * 100:.1f} 个。一大半是在油多得没处放的那几年省下来的。付钱的是只认近月、每月同一时间换月的基金的持有人。"
        "<br>看到什么算错：下一次近月比远月便宜很多的时候，分散的没有少亏；或者它在缺货的年份少赚的钱，抵掉了在油多的年份少亏的钱。</li>"
        "<li><b>把“通胀保护”和“股灾保护”分开找。</b>一篮子商品和物价同起同落，但股票大跌时也跌；黄金和物价关系很松，股票大跌时却稳。付钱的是怕物价涨、愿意少赚一点换保护的人。"
        "<br>看到什么算错：再来一段物价涨幅超过 4% 的时期，商品没有涨；现在只有两段，本来就很少。</li>"
        "<li><b>量缺货要看整年的价差，不看下个月。</b>天然气的下个月价差大半是季节。拿同一个月份、隔一年的两个合约比，季节就抵消了。付钱的是急着要货的买家。"
        "<br>看到什么算错：换成整年价差以后，它还是跟着月份来回翻。</li></ol>"
    )


def sec_unknown() -> str:
    return (
        h2("还不知道的") + "<ul><li>离真正的现货差多少：要先有现货价。</li>"
        "<li>农产品、铜、一篮子基金的亏损里，换月占多少：要有那些商品的期货价，而且能公开的来源。</li>"
        "<li>2024 年 4 月以后，原油和天然气的价差还是不是老样子：这个来源停了。</li>"
        "<li>2022 年以后美元和商品的反向关系为什么没了，是 2022 年那一年的特例，还是长期的变化。只有 45 个月，说不清。</li>"
        "<li>下一次股票和国债一起跌的时候商品还顶不顶得住：整年的例子只有 2022 年。</li></ul>"
    )


def build() -> Path:
    top = conclusion()
    body = [sec_what(), sec_lag(), sec_dist(), sec_macro(), sec_periods(), sec_relations(), sec_season(), sec_card(), sec_data(), sec_ideas(), sec_unknown()]  # fmt: skip
    toc = "<p class='toc'>" + "".join(f"<a href='#s{n}'>{n} {t.split('（')[0]}</a>" for n, t in _toc) + "</p>"  # fmt: skip
    page = (
        "<!doctype html><html lang='zh'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>商品基金：为什么拿着会亏 · 数据探索</title>"
        f"<style>{CSS}</style>{plotly_script()}</head><body>"
        "<h1>商品基金：为什么拿着会亏</h1>"
        "<p class='sub'>数据探索 · 2026-12-23 · 数据到 2025-09-30（能源期货价到 2024-04-05）· 只描述发生过的事，不预测，不是投资建议</p>"
        + top
        + toc
        + "".join(body)
        + FIT_LEGENDS
        + "</body></html>"
    )
    OUT.write_text(page + "\n")
    return OUT


if __name__ == "__main__":
    out = build()
    print(out.name, f"{out.stat().st_size / 1024:.0f} KB,", _fig[0], "charts,", _tab[0], "tables")  # fmt: skip

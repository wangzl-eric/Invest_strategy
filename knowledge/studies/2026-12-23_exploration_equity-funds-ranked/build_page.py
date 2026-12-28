"""Build the page of the equity-fund exploration (G279, 2026-12-23): 2026-12-23_股票基金互比_数据探索.html.

Numbers come from ``results.json`` (exploration.py). Typed by hand: the p-values after the multiple-testing correction
and the thesis of each card (cards IDEA-006, 051, 054, 055, 056, 062 and the reports of their recorded runs), and the
public events named beside two months.

Run: PYTHONPATH=. python knowledge/studies/2026-12-23_exploration_equity-funds-ranked/build_page.py
"""

from __future__ import annotations

import itertools
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.eda import explore as ex
from knowledge.shared.page_look import FONT, INK

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-23_股票基金互比_数据探索.html"
R = json.loads((HERE / "results.json").read_text())
N, G = R["names"], R["groups"]
S = {i: R[f"s{i}"] for i in range(1, 11)}
BLUE, ORANGE, GREEN, AMBER, GREY = "#257de0", "#f47230", "#00a37f", "#d08c00", "#8a94a3"
DIV = [[0, "#1c5fb0"], [0.25, "#8fbdf0"], [0.5, "#ffffff"], [0.75, "#f9b48d"], [1, "#d2521a"]]  # fmt: skip
SEQ = [[0, "#f3f7fc"], [0.5, "#7db0ec"], [1, "#12407a"]]
CARDS = ("006", "051", "054", "055", "056", "062")
SHORT = {
    "006": "再平衡",
    "051": "美元",
    "054": "油价冲击",
    "055": "油价扩散",
    "056": "日历",
    "062": "长期反转",
}
BH = {"006": 0.495, "051": 1.0, "054": 0.914, "055": 1.0, "056": 0.923, "062": 1.0}
MOODY = "数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪。"


# ------------------------------------------------------------------------------------------------------------ words
def pct(x, k=1):
    return "—" if x is None else f"{x * 100:.{k}f}%".replace("-", "−")


def spct(x, k=1):
    return "—" if x is None else f"{x * 100:+.{k}f}%".replace("-", "−")


def num(x, k=2):
    return (
        "—"
        if x is None
        else f"{x + 0.0 if abs(x) >= 0.5 * 10**-k else 0:.{k}f}".replace("-", "−")
    )


def snum(x, k=2):
    return "—" if x is None else f"{x:+.{k}f}".replace("-", "−")


def ser(d):
    return pd.Series(d["values"], index=d["index"], dtype=float)


def frame(d):
    return pd.DataFrame(d["values"], index=d["index"], columns=d["columns"], dtype=float)  # fmt: skip


def when(m):
    return pd.PeriodIndex(m, freq="M").to_timestamp()


COUNT = {"图": 0, "表": 0}


def cap(kind, title, how, means, body, note=""):
    COUNT[kind] += 1  # the number itself is set at the end, in page order
    n = f"<p class='kind'>{note}</p>" if note else ""
    return f"<div class='item'><p class='cap'>{kind} @{kind}@　{title}</p>{n}{body}<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p></div>"


def tbl(title, head, rows, how, means, note="", fold=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    body = f"<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>"
    if fold:
        body = f"<details><summary>{fold}</summary>{body}</details>"
    return cap("表", title, how, means, body, note)


def chart(title, fig, how, means, note="", height=400, wide=0, hover="x unified", margin=None):  # fmt: skip
    fig.update_layout(
        template="plotly_white",
        font=dict(family=FONT, size=12, color=INK),
        margin=margin or dict(l=52, r=12, t=34, b=40),
        height=height,
        legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0),
        hovermode=hover,
        dragmode=False,
    )
    if fig.layout.annotations:  # panel titles at the left, the legend above them
        fig.update_annotations(x=0, xanchor="left", font_size=13)
        fig.update_layout(margin_t=64, legend_y=1.07)
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    div = fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        div_id=f"chart{COUNT['图'] + 1}",
        config={**ex.PLOTLY_CONFIG, "plotlyServerURL": "", "showSendToCloud": False},
    )
    if wide:
        div = f"<div class='scroll'><div style='min-width:{wide}px'>{div}</div></div>"
    return cap("图", title, how, means, div, note)


def shade(fig, first, **where):
    for p, t in R["recessions"]:
        if p >= first:
            fig.add_vrect(x0=pd.Period(p, "M").to_timestamp(), x1=pd.Period(t, "M").to_timestamp(how="end"), fillcolor="#8c959f", opacity=0.22, line_width=0, **where)  # fmt: skip


def heat(z, x, y, text, zlim, scale, unit, hover):
    return go.Figure(
        go.Heatmap(z=z, x=x, y=y, text=text, texttemplate="%{text}", colorscale=scale, zmin=zlim[0], zmax=zlim[1], xgap=1, ygap=1, colorbar=dict(title=unit, thickness=10, len=0.7), hovertemplate=hover + "<extra></extra>")  # fmt: skip
    )


# ------------------------------------------------------------------------------------------------------------ sections
def head_box():
    s1, s2, s8, s9 = S[1], S[2], S[8], S[9]
    long = s1["long_by_period"]
    st = s2["states"]
    m = S[4]["rel"]["美元涨跌"]["美国大盘"]
    sv = [abs(v["corr"]) for v in S[4]["rel"]["制造业调查变动"].values()]
    bp = s2["by_period"]
    gp = S[4]["usd_given_pool"]["all"]
    return f"""<div class="box"><h2 class="first">先看结论</h2><ol>
<li><b>这一池子基金大半是同一件东西。</b>13 只最老的国家基金，近三十年里每月涨跌的 {pct(long['全部']['pc1'], 0)} 是一起涨、一起跌。所以给所有基金打同一个分数的做法（美元、油价冲击两张卡），其实只是在猜全球股市的方向，不是在比谁强谁弱。</li>
<li><b>最强和最弱之间的差距，比九十年代窄了四成。</b>同样 13 只基金，同一个月里最强三分之一比最弱三分之一平均多 {num(bp['1996–2000']['long13']['mean'] * 100, 1)} 个百分点（1996–2000 年），2010 年以后只有 {num(bp['2010–2019']['long13']['mean'] * 100, 1)} 个百分点；恐慌指数高的月份比低的月份宽（2001 年以来 {num(st['恐慌指数高']['same13_since_2001']['mean'] * 100, 1)} 对 {num(st['恐慌指数低']['same13_since_2001']['mean'] * 100, 1)}）。</li>
<li><b>排在最前和最后的，常常是同一批基金。</b>巴西有 {pct(s2['ends']['EWZ']['top'], 0)} 的月份在前三分之一，也有 {pct(s2['ends']['EWZ']['bottom'], 0)} 的月份在后三分之一：它不是强，是晃得大。22 只国家基金里，谁晃得大、谁就常在两头（名次相关 {num(s2['ends_vs_own_swing']['rank_corr'])}，1 是完全一致）；先除以各自的晃动幅度再排，巴西两头都降到 {pct(s2['ends']['EWZ']['top_scaled'], 0)}，接近平均的三分之一。</li>
<li><b>和各组强弱走得最近的是美元，不是费城的制造业调查。</b>美国大盘基金相对池子的强弱，和美元同月涨跌的相关是 {snum(m['corr'])}（{m['n']} 个月，去掉两次危机还是 {snum(S[4]['rel_no_crisis']['美元涨跌']['美国大盘']['corr'])}）。其中一截只是因为美元涨的月份股市多半在跌，而美国基金跌得少；扣掉池子的涨跌，还剩 {snum(gp['美国大盘']['corr'])}。剩下的有多少只是汇率换算，还没拆开。和制造业调查的变动，八组里最大也只有 {num(max(sv))}。</li>
<li><b>六张卡里只有三张真的在排名次，三份名次互不相干，录入的测试都没有通过。</b>三份名次两两同向的比例是 {pct(s9['055-062']['share'], 0)}、{pct(s9['055-056']['share'], 0)}、{pct(s9['056-062']['share'], 0)}，和抛硬币差不多（长期反转和另外两份只有三只基金重叠）。长期反转的名单几乎不换（越南 {pct(ser(s8['062']['top_share'])['VNM'], 0)} 的月份在前三分之一），日历那张每年大体重复同一份月历，油价扩散那张的名单，油价一转向就几乎整个倒过来。</li>
</ol></div>"""


def what():
    c, mk = R["coverage"], S[1]["market"]
    fund = {t: g for g, ts in G.items() for t in ts}
    order = [t for ts in G.values() for t in ts] + ["VGK", "EFA", "EEM"]
    core = {"SPY", "IWM", "EFA", "EEM", "EWJ", "VGK", "INDA", "QUAL", "USMV", "IWD", "IWN", "IWO"}  # fmt: skip
    ctry = set(ser(S[8]["062"]["top_share"]).index)
    rows = [
        [
            f"{N[t]}（{t}）",
            fund.get(t, "一篮子国家"),
            c[t]["first"][:7],
            "是" if t in core else "",
            "是" if t in ctry else "",
            num(mk[t]["beta"]),
            pct(mk[t]["r2"], 0),
        ]  # fmt: skip
        for t in order
    ]
    x = S[2]["widest"][3]
    ends = [w for w in S[2]["widest"] if w["month"] == "2022-11"][0]
    assert x == ends
    t1 = tbl(
        "池子里的 31 只基金：大多数跟着池子走，沙特、越南、印度尼西亚、印度跟得最少",
        [
            "基金（代码）",
            "这一页的分组",
            "数据从哪天起",
            "在 12 只核心里",
            "在 22 只国家里",
            "池子涨 1%，它涨多少",
            "池子解释它几成",
        ],
        rows,
        "“池子”是另外 30 只基金的简单平均，从 2001 年或基金上市后算起，按月。最后一列是：这只基金每月的涨跌，有几成跟着池子走。",
        f"英国、法国、德国有八成以上跟着池子走；沙特只有 {pct(mk['KSA']['r2'], 0)}，越南 {pct(mk['VNM']['r2'], 0)}。巴西的反应最大：池子涨 1%，它平均涨 {num(mk['EWZ']['beta'])}%。",
        "一篮子国家的三只（欧洲、美加以外发达国家、新兴市场）留在池子里，但不进分组平均，因为它们装的就是同样那些国家。",
        "展开 31 行",
    )
    rows2 = [
        ["再平衡", "标普 500 和长期国债", "不排。一个买、一个卖", "这个月股票比债券多涨了多少，每月最后五个工作日才亮"],
        ["美元", "五只海外股票基金和一只新兴市场债券基金", "不排。六只同一个分数", "美元三个月跌了多少"],
        ["油价冲击", "六只股票基金", "不排。六只同一个分数", "油价一个月跌了多少"],
        ["油价扩散", "12 只核心股票基金", "排", "每只基金自己对油价的敏感度，乘油价一个月的涨跌"],
        ["日历", "12 只核心股票基金", "排", "过去二十年里，同一段日期这只基金平均涨多少"],
        ["长期反转", "22 只国家基金", "排", "五年前到一年前这段时间跌得多，分数就高"],
    ]
    t2 = tbl(
        "六张卡各在做什么：三张在猜方向，三张在排名次",
        ["卡", "买卖什么", "在基金之间排名次吗", "分数是什么"],
        rows2,
        "第三列最要紧。“不排”的卡，所有基金同一天拿到同一个分数，要么全买，要么全卖。",
        "这六个分数里没有一个是动量、低波动或质量。“高质量”和“低波动”只是池子里两只基金的名字，不是分数。所以六份名次是否一致，只能拿后三张来比；前三张只能看方向是否相同。",
    )
    return f"""<h2 id="s1">一、这是什么东西</h2>
<p>池子里是 31 只在美国上市、用美元买卖的股票基金。一只国家基金装着那个国家的大公司，它的涨跌等于<b>当地股票的涨跌加上当地货币对美元的涨跌</b>。持有人有两种：长期配置的机构和个人，以及借它快进快出、表达对一个国家看法的交易者。</p>
<p>“比强弱”就是买看好的几只，同时卖出看坏的几只。全球股市一起涨跌的部分抵消掉，剩下的是两边的差。<b>一个真实的例子：</b>2022 年 11 月，市场开始预期中国放开防疫，中国大盘基金一个月涨了 {pct(x['best_r'])}，沙特基金跌了 {pct(-x['worst_r'])}，31 只平均涨 {pct(x['pool31'])}。各用 1 万美元买前者、卖后者，当月赚约 {round((x['best_r'] - x['worst_r']) * 10000, -2):,.0f} 美元；方向放反，就亏这么多。这是事后挑出来的一个月，只用来看差距能有多大。</p>
{t2}{t1}"""


def shape():
    s1, s2, s3 = S[1], S[2], S[3]
    d = s3["dist"]
    keys = {"池子平均": "池子平均，按月", "单只基金减池子平均": "单只基金减池子平均，按月"}
    fig = make_subplots(rows=2, cols=1, subplot_titles=list(keys.values()), vertical_spacing=0.16)  # fmt: skip
    from math import erf

    for i, k in enumerate(keys, 1):
        h = s3["hist"][k]
        e = np.array(h["edges"])
        mid = (e[:-1] + e[1:]) / 2
        nm = [100 * 0.5 * (erf(b / 2**0.5) - erf(a / 2**0.5)) for a, b in zip(e[:-1], e[1:])]  # fmt: skip
        fig.add_bar(x=mid, y=100 * np.array(h["share"]), marker_color=BLUE, name="实际", showlegend=i == 1, row=i, col=1, hovertemplate="%{y:.1f}%")  # fmt: skip
        fig.add_scatter(x=mid, y=nm, mode="lines", line=dict(color=ORANGE, width=2), name="同样宽度的正态", showlegend=i == 1, row=i, col=1, hovertemplate="%{y:.1f}%")  # fmt: skip
        fig.update_yaxes(title_text="占全部月份（%）", row=i, col=1)
    fig.update_xaxes(title_text="离平均几个标准差（两端合并了更远的）", row=2, col=1)
    fig.update_layout(bargap=0.08)
    p, q, dd = d["池子平均"], d["单只基金减池子平均"], d["池子平均（日）"]
    big = ser(s3["big_by_fund"])
    c1 = chart(
        "池子的尾巴偏向下跌；单只基金的强弱两头都长",
        fig,
        "蓝柱是实际，橙线是同样宽度的正态分布。看两端：柱子高过橙线，就是极端月份比正态多。",
        f"池子一个月的标准差是 {pct(p['sd'])}（约三分之二的月份离平均不超过这么多），偏度 {num(p['skew'])}（负数：大跌比大涨多）。单只基金减池子以后标准差 {pct(q['sd'])}，偏度 {snum(q['skew'])}，几乎对称，但超过三个标准差的有 {q['beyond3']:.0f} 次，正态只该有 {q['normal3']:.0f} 次。这 {q['beyond3']:.0f} 次里巴西一家占 {big['EWZ']:.0f} 次。",
        f"2001-01 到 2025-09，{p['n']:.0f} 个月；单只基金共 {q['n']:,.0f} 个基金月。",
        height=520,
    )

    def lst(d, k=4, f=spct):
        return "；".join(f"{a} {f(b)}" for a, b in list(zip(d["index"], d["values"]))[:k])  # fmt: skip

    def rel(x, k=4):
        return "；".join(f"{m} {N[t]} {spct(v)}" for m, t, v in x[:k])

    t1 = tbl(
        "最好和最坏的日子：整池子的极端在 2008 和 2020 年，单只基金的极端来自本国的事",
        ["", "最差", "最好"],
        [
            ["池子，一天", lst(s3["worst_days"]), lst(s3["best_days"])],
            ["池子，一个月", lst(s3["worst_months"]), lst(s3["best_months"])],
            ["单只减池子，一个月", rel(s3["rel_low"]), rel(s3["rel_high"])],
        ],
        "第三行是一只基金比池子平均多涨或少涨多少。",
        f"池子一天最多跌 {pct(-dd['min'])}、涨 {pct(dd['max'])}，都在 2008 年和 2020 年的危机里；日收益的超额峰度是 {num(dd['excess_kurtosis'], 0)}（正态是 0，越大说明极端日子越多），月收益只有 {num(p['excess_kurtosis'], 1)}。单只基金的最好和最坏，是巴西大选月（2002-10、2018-10）和中国政策转向（2022 年 10、11 月）这类本国的事，多半不跟全球危机走（巴西 2020-03 是例外）。",
    )
    # --- alike
    cm = frame(s1["corr31"])
    order = [t for ts in G.values() for t in ts]
    order = order[:7] + ["VGK"] + order[7:] + ["EFA", "EEM"]
    cm = cm.loc[order, order]
    lab = [N[t] for t in order]
    f2 = heat(cm.to_numpy(), lab, lab, None, (0, 1), SEQ, "相关", "%{y} 和 %{x}：%{z:.2f}")  # fmt: skip
    f2.data[0].texttemplate = None
    f2.update_yaxes(autorange="reversed", tickfont_size=10, dtick=1)
    f2.update_xaxes(tickangle=-60, tickfont_size=10, dtick=1)
    lo, hi = s1["pairs_low"][0], s1["pairs_high"][1]
    av = ser(s1["average_of_fund"])
    c2 = chart(
        "美国和欧洲各是一大块深色；中国、沙特、越南、印度尼西亚自成一格",
        f2,
        "颜色越深，两只基金每月越是一起涨跌。1 是完全一样，0 是互不相干。手机上可以左右拖动。",
        f"31 只两两相关平均 {num(s1['corr31_mean'])}。最像的是美国大公司和美国高质量（{num(hi[2])}），几乎是同一只；最不像的是中国大盘和沙特（{num(lo[2])}）。12 只核心里七只是美国的不同风格，所以那里能比的东西少：同样的月份里，12 只核心的强弱差平均 {num(s2['core_vs_country']['core12']['mean'] * 100, 1)} 个百分点，22 只国家有 {num(s2['core_vs_country']['country']['mean'] * 100, 1)} 个（2013-08 以来 {s2['core_vs_country']['core12']['n']} 个月）。",
        f"2015-10 到 2025-09，{s1['corr31_months']} 个月，31 只都有数据的一段。",
        height=700,
        wide=760,
        hover="closest",
    )
    r = frame(s1["rolling"])
    f3 = go.Figure()
    x = when(r.index)
    f3.add_scatter(x=x, y=100 * r["pc1"], mode="lines", line=dict(color=BLUE, width=2), name="一起涨跌占几成", hovertemplate="%{y:.0f}%")  # fmt: skip
    f3.add_scatter(x=x, y=100 * r["corr"], mode="lines", line=dict(color=ORANGE, width=2), name="两两相关的平均", hovertemplate="%{y:.0f}%")  # fmt: skip
    shade(f3, "1999-04")
    f3.update_yaxes(title_text="%", range=[30, 100])
    L = s1["long_by_period"]
    top = r["pc1"].idxmax()
    c3 = chart(
        "同涨同跌的成分平时占六七成，2008 和 2020 年一下子跳到八成以上",
        f3,
        "每一点用过去 36 个月算。蓝线是主成分分析的第一项：把 13 只基金的涨跌拆成若干种互不重叠的动法，“一起动”这一种占全部的几成。灰色是美国经济衰退。",
        f"最高是到 {top} 为止的三年，{pct(r['pc1'].max(), 0)}；最低是到 {r['pc1'].idxmin()} 为止的三年，{pct(r['pc1'].min(), 0)}。整段平均 {pct(L['全部']['pc1'], 0)}，去掉 2008-09 到 2009-03 和 2020-02 到 04 也有 {pct(L['全部']['pc1_no_crisis'], 0)}。2008 年那次跳上去以后，到 2014 年下半年才落回七成左右，因为 2011 年欧洲债务危机又接上了；2020 年以后也一直在七成以上。一起动得越厉害，留给比强弱的就越少。",
        "13 只 1996 年就有的国家基金（美国、日本、墨西哥、加拿大、英国、德国、法国、瑞士、澳大利亚、香港、新加坡、意大利、西班牙），月收益。",
    )
    # --- the gap
    g = ser(s2["gap13"])
    f4 = go.Figure()
    f4.add_bar(x=when(g.index), y=100 * g, marker_color="#a9cdf5", name="当月", hovertemplate="%{y:.1f}")  # fmt: skip
    f4.add_scatter(x=when(g.index), y=100 * g.rolling(12).mean(), mode="lines", line=dict(color=ORANGE, width=2), name="过去 12 个月平均", hovertemplate="%{y:.1f}")  # fmt: skip
    shade(f4, "1999-04")
    f4.update_layout(bargap=0.1)
    f4.update_yaxes(title_text="百分点")
    b = s2["by_period"]
    st = s2["states"]
    w = s2["widest"]
    c4 = chart(
        "强弱差距在 1998 年前后最宽，后来窄了四成，危机和政策急转时会突然张开",
        f4,
        "柱子是同一个月里最强三分之一的平均减最弱三分之一的平均。强弱按这个月自己的涨跌分，所以它永远是正数，不是哪个策略的收益。",
        f"同样 13 只基金，四个时期的平均是 {num(b['1996–2000']['long13']['mean'] * 100, 1)}、{num(b['2001–2009']['long13']['mean'] * 100, 1)}、{num(b['2010–2019']['long13']['mean'] * 100, 1)}、{num(b['2020–2025']['long13']['mean'] * 100, 1)} 个百分点（中位数 {num(b['1996–2000']['long13']['median'] * 100, 1)}、{num(b['2001–2009']['long13']['median'] * 100, 1)}、{num(b['2010–2019']['long13']['median'] * 100, 1)}、{num(b['2020–2025']['long13']['median'] * 100, 1)}）。用 22 只国家基金看，最宽的十个月里有七个在 1998 到 2001 年初，另外三个是 2020-03、2022-10 和 2022-11。",
        "13 只国家基金，1996-04 到 2025-09，354 个月。",
    )
    assert sum(z["month"] <= "2001-01" for z in w) == 7
    rows = []
    for k in ("恐慌指数低", "恐慌指数中", "恐慌指数高", "不在衰退", "衰退", "池子最差十分之一的月", "其余的月", "池子最好十分之一的月"):  # fmt: skip
        v = st[k]
        a, c = v["gap"], v["same13_since_2001"]
        rows.append([k, a["n"], num(a["mean"] * 100, 1), num(a["median"] * 100, 1), c["n"], num(c["mean"] * 100, 1), num(c["median"] * 100, 1)])  # fmt: skip
    mm = s2["mid_month"]
    t2 = tbl(
        "什么月份差距宽：恐慌指数高的月份、衰退的月份，还有大涨的月份",
        ["当月的状态", "月数", "22 只国家：平均", "中位", "月数（2001 年起）", "同样 13 只：平均", "中位"],
        rows,
        "单位是百分点。左边是全部国家基金，数目从 13 只慢慢加到 22 只；右边固定 13 只、去掉九十年代，用来看结论是不是数目变多或九十年代造成的。恐慌指数是期权价格里含着的、对标普 500 未来一个月波动的预期，按月平均分三档。这张表里的“池子”是这 22 只国家基金的平均。",
        f"两种算法方向一致：恐慌高的月份比低的月份宽四成左右。没想到的是，大涨的月份（{num(st['池子最好十分之一的月']['gap']['mean'] * 100, 1)}）比大跌的月份（{num(st['池子最差十分之一的月']['gap']['mean'] * 100, 1)}）还宽：可能是大跌时大家一起跌，反弹时有的弹得多、有的弹得少。衰退只有 28 个月，来自三次。",
        f"每个月的收益改从第 10 个交易日算到下个月第 10 个交易日，差距平均是 {num(mm['tenth_session']['mean'] * 100, 1)}，月末是 {num(mm['month_end']['mean'] * 100, 1)}：结论不靠月末这一天。",
    )
    # --- both ends
    e = pd.DataFrame(s2["ends"]).T.astype(float)
    e = e.loc[(e["top"] + e["bottom"]).sort_values().index]
    f5 = go.Figure()
    y = [N[t] for t in e.index]
    for t, yy in zip(e.index, y):
        f5.add_scatter(x=[100 * e.top[t], 100 * e.bottom[t]], y=[yy, yy], mode="lines", line=dict(color="#c9d1db", width=2), showlegend=False, hoverinfo="skip")  # fmt: skip
    f5.add_scatter(x=100 * e["top"], y=y, mode="markers", marker=dict(color=BLUE, size=10), name="在前三分之一", hovertemplate="%{x:.0f}% 的月份在前三分之一")  # fmt: skip
    f5.add_scatter(x=100 * e["bottom"], y=y, mode="markers", marker=dict(color=ORANGE, size=10, symbol="diamond"), name="在后三分之一", hovertemplate="%{x:.0f}% 的月份在后三分之一")  # fmt: skip
    f5.update_xaxes(title_text="占它有数据的月份（%）", range=[20, 50])
    c5 = chart(
        "巴西、沙特、韩国、中国既常在最前、也常在最后；英国、法国很少在两头",
        f5,
        "蓝点和橙点都靠右，说明这只基金既常在最前、也常在最后。名次按当月自己的涨跌排，两头各取同样多的基金，平均每只各有三分之一的月份。",
        f"最靠下的英国两头各只有约四分之一的月份。最靠上的巴西是 {pct(e.top['EWZ'], 0)} 和 {pct(e.bottom['EWZ'], 0)}。墨西哥在前面的时候多些（{pct(e.top['EWW'], 0)} 对 {pct(e.bottom['EWW'], 0)}），越南在后面的时候多些（{pct(e.top['VNM'], 0)} 对 {pct(e.bottom['VNM'], 0)}），但没有一只能常年只待在一头。晃动幅度的名次和占两头次数的名次相关 {num(s2['ends_vs_own_swing']['rank_corr'])}。把每只和池子的差先除以它自己的晃动幅度，巴西变成 {pct(e.top_scaled['EWZ'], 0)} 和 {pct(e.bottom_scaled['EWZ'], 0)}，沙特 {pct(e.top_scaled['KSA'], 0)} 和 {pct(e.bottom_scaled['KSA'], 0)}；越南还是偏后（{pct(e.top_scaled['VNM'], 0)} 对 {pct(e.bottom_scaled['VNM'], 0)}），所以越南是偏弱，不只是晃得大。",
        "22 只国家基金，各自从上市起到 2025-09（沙特只有 120 个月）。",
        height=640,
        hover="closest",
    )
    del av
    return f"""<h2 id="s2">二、分布：多像，差多少，谁在两头</h2>
<h3>整池子和单只基金的形状</h3>{c1}{t1}
<h3>它们有多像</h3>{c2}{c3}
<h3>最强和最弱差多少，什么时候张开</h3>{c4}{t2}{c5}"""


def macro():
    s4, s5 = S[4], S[5]
    var = list(s4["rel"])
    grp = list(G)
    z = [[s4["pool"][v]["corr"]] + [s4["rel"][v][g]["corr"] for g in grp] for v in var]
    t = [[s4["pool"][v]["t"]] + [s4["rel"][v][g]["t"] for g in grp] for v in var]
    text = [[("0.00" if abs(a) < 0.005 else f"{a:+.2f}".replace("-", "−")) + ("*" if abs(b) > 2 else "") for a, b in zip(p, q)] for p, q in zip(z, t)]  # fmt: skip
    # one more row under the dollar: the same relation after the pool's own move is taken out of both sides
    gp, gn = s4["usd_given_pool"]["all"], s4["usd_given_pool"]["no_crisis"]
    at = var.index("美元涨跌") + 1
    var.insert(at, "美元（扣掉池子）")
    z.insert(at, [None] + [gp[g]["corr"] for g in grp])
    text.insert(at, [""] + [snum(gp[g]["corr"]) + ("*" if abs(gp[g]["t"]) > 2 else "") for g in grp])  # fmt: skip
    x = ["整个池子"] + [f"{g}" for g in grp]
    f1 = heat(z, x, var, text, (-0.8, 0.8), DIV, "相关", "%{y} 和 %{x}：%{z:+.2f}")
    f1.update_yaxes(autorange="reversed")
    f1.add_vline(x=0.5, line_color=INK, line_width=2)
    rel, nc = s4["rel"], s4["rel_no_crisis"]
    res = "资源型发达"
    n = [v["美国大盘"]["n"] for v in s4["rel"].values()]
    c1 = chart(
        "美元涨的月份，美国基金领先、其他新兴市场落后；制造业调查几乎分不出高下",
        f1,
        "第一列是整个池子的涨跌，右边八列是各组减去池子以后的强弱，都和同一个月里宏观数字的变动比。橙色是同向，蓝色是反向；带星号的 t 值超过 2（粗略说，碰巧出现的机会不到二十分之一）。“美元（扣掉池子）”这一行，是先去掉池子整体涨跌的影响，再看美元和各组强弱还剩多少关系。",
        f"不算“扣掉池子”那一行，右边 56 格里有 {s4['rel_count']['over2']} 格带星号，碰巧只该有 3 格左右；去掉两次危机还有 {s4['rel_no_crisis_count']['over2']} 格。最强的一行是美元，但有一截是假象：美元涨的月份池子多半在跌（{num(s4['pool']['美元涨跌']['corr'])}），而美国和日本的基金本来就晃得小、跌得少。扣掉池子以后，美国大盘从 {snum(rel['美元涨跌']['美国大盘']['corr'])} 降到 {snum(gp['美国大盘']['corr'])}（去掉危机 {snum(gn['美国大盘']['corr'])}），日本从 {snum(rel['美元涨跌']['日本']['corr'])} 降到 {snum(gp['日本']['corr'])}。通胀上行的月份，澳大利亚和加拿大相对领先（{snum(rel['通胀变动'][res]['corr'])}，去掉危机 {snum(nc['通胀变动'][res]['corr'])}）；实际利率上行的月份它们相对落后（{snum(rel['十年实际利率变动'][res]['corr'])}，去掉危机 {snum(nc['十年实际利率变动'][res]['corr'])}）。基金用美元计价，美元涨，海外基金换算回来就少，所以剩下的关系里也有一部分只是换算，不全是经济。",
        f"月度，2001-01 起；实际利率从 2003 年、美元和油价基金从 2006 年起（{min(n)} 到 {max(n)} 个月）。制造业调查是费城联储的整体活动指数：本机没有供应管理协会的采购经理指数，用它代替。通胀是消费者物价比一年前涨了多少，实际利率是扣掉通胀预期以后的国债利率，信用利差是信用较差的公司（Baa 级）比最好的公司（Aaa 级）借钱多付的利率；表里都用它们一个月的变动。{MOODY}",
        height=460,
        wide=760,
        hover="closest",
    )
    rows = []
    for k, v in s4["states"].items():
        gg = {g: v["groups"][g]["mean"] for g in grp}
        md = {g: v["groups"][g]["median"] for g in grp}
        hi, lo = max(gg, key=gg.get), min(gg, key=gg.get)
        rows.append([k, v["n"], f"{spct(v['pool']['mean'], 2)}（{spct(v['pool']['median'], 2)}）", f"{hi} {spct(gg[hi], 2)}（{spct(md[hi], 2)}）", f"{lo} {spct(gg[lo], 2)}（{spct(md[lo], 2)}）"])  # fmt: skip
    st = s4["states"]
    t1 = tbl(
        "同一个月里的经济状态和各组强弱：整个池子差得多，组和组之间差得少",
        ["当月的状态", "月数", "池子一个月平均（中位）", "相对最强的一组", "相对最弱的一组"],
        rows,
        "都是同一个月的事，不是“先看到状态，再买”。衰退按美国国家经济研究局（NBER）事后公布的日期；加息期和降息期从第一次动到最后一次动。",
        f"制造业调查在零以下的月份，池子平均只涨 {pct(st['制造业调查低于零']['pool']['mean'], 2)}，在零以上涨 {pct(st['制造业调查高于零']['pool']['mean'], 2)}：这份调查分得出整个股市的好坏月份，分不出谁比谁强。通胀高于 3% 的月份池子几乎不涨（{pct(st['通胀高于 3%']['pool']['mean'], 2)}），这时巴西、墨西哥、南非、沙特这一组相对最强，香港和新加坡相对最弱。组间差大多不到一个百分点，有几格平均和中位不同号，别当成规律。",
    )
    rows = []
    for g in grp:
        row = [g]
        for k in ("2001-03", "2007-12", "2020-02"):
            z = s5[k]["groups"].get(g)
            if z is None:
                row.append("基金还太新")
                continue
            mark = "，窗口开头" if z["at_edge"] else ""
            hi, lo = (f"{z[x]:+d}".replace("-", "−") for x in ("high_vs_peak", "low_vs_trough"))  # fmt: skip
            row.append(f"高 {z['high']}（{hi}{mark}）<br>低 {z['low']}（{lo}）<br>跌 {pct(-z['fall'], 0)}")  # fmt: skip
        rows.append(row)
    a1, a2, a3 = (s5[k] for k in ("2001-03", "2007-12", "2020-02"))
    t2 = tbl(
        "三次衰退前后谁先掉头：2009 和 2020 年各组同月见底，2001 年那次前后差了一年半",
        [
            "组",
            "2001-03 到 2001-11 的衰退",
            "2007-12 到 2009-06 的衰退",
            "2020-02 到 2020-04 的衰退",
        ],
        rows,
        "括号里：最高的月份比衰退开始早（−）或晚（+）几个月，最低的月份比衰退结束早（−）或晚（+）几个月。最高点在衰退开始前 18 个月到开始后 6 个月（最晚到衰退结束）里找，最低点找到衰退结束后 18 个月。",
        f"2007–2009 年，日本最早见顶（2007-02），巴西、墨西哥、南非这组最晚（2008-05），但八组都在 2009-02 见底，比衰退结束早 4 个月。2020 年都在 3 月见底。2001 年那次不同：最低点从 2001-09 一直拖到 2003-04。费城联储调查的最低点分别是 {a1['survey_low']['month']}、{a2['survey_low']['month']}、{a3['survey_low']['month']}，信用利差最宽是 {a1['credit_wide']['month']}、{a2['credit_wide']['month']}、{a3['credit_wide']['month']}。只有三次，每次先后都不同，说不出稳定的间隔。",
        MOODY,
    )
    return f"""<h2 id="s3">三、和宏观的关系：谁跟着什么动</h2>{c1}{t1}{t2}"""


def periods():
    s6 = S[6]
    grp = list(G)
    y = frame(s6["years"])
    col = [str(c) for c in y.index]
    z = 100 * y[grp].to_numpy().T
    f1 = heat(z, col, grp, [["0" if abs(v) < 0.5 else f"{v:+.0f}".replace("-", "−") for v in r] for r in z], (-30, 30), DIV, "百分点", "%{x} 年 %{y}：比池子 %{z:+.1f} 个百分点")  # fmt: skip
    f1.update_yaxes(autorange="reversed")
    f1.update_xaxes(type="category", tickangle=0, tickvals=col[::2])
    us = y["美国大盘"]
    a = sum(us.loc["2003":"2009"] > 0) if us.index.dtype == object else int((us.loc[2003:2009] > 0).sum())  # fmt: skip
    b = int((us.loc[2010:2021] > 0).sum())
    py = ser(s6["pool_years"])
    c1 = chart(
        "领先是一轮一轮的：2003–2009 年多是巴西那一组和资源国，2010–2021 年多是美国",
        f1,
        "每格是这一组这一年比池子平均多涨（橙）或少涨（蓝）几个百分点，颜色到 30 封顶。2025 年只到 9 月。手机上可以左右拖动。",
        f"2003 到 2009 年的七年里，美国大盘只有 {a} 年强过池子（2008 年）；2010 到 2021 年的十二年里有 {b} 年。一轮长达七到十二年，二十五年里只有两三轮，从两三轮里归纳出来的规律没有多少证据。",
        f"2001 到 2025-09，按年。池子自己最好的一年是 2003 年（{spct(py[2003], 0)}），最差是 2008 年（{spct(py[2008], 0)}）。",
        height=380,
        wide=760,
        hover="closest",
    )
    rows6 = s6["rows"]
    f2 = go.Figure()
    for p, c in zip(("2001–2009", "2010–2019", "2020–2025"), ("#9fc6f3", BLUE, "#12407a")):  # fmt: skip
        f2.add_bar(y=grp, x=[rows6[g]["periods"][p]["sharpe"] for g in grp], name=p, marker_color=c, orientation="h", hovertemplate=p + "：%{x:.2f}<extra></extra>")  # fmt: skip
    f2.update_layout(barmode="group", bargap=0.25)
    f2.update_yaxes(autorange="reversed")
    f2.update_xaxes(title_text="夏普比率：一年超出现金的收益 ÷ 波动")
    A, B = rows6["美国大盘"]["periods"], rows6["其他新兴"]["periods"]
    c2 = chart(
        "承担同样的波动：2001–2009 年最好的一组，2010–2019 年变成最差；美国大盘从零升到第一",
        f2,
        "夏普比率是每承担一份波动换来多少超出现金的收益。0.4 是说波动 10% 的一年平均多赚 4%，0 是白担风险。",
        f"美国大盘从 {num(A['2001–2009']['sharpe'])} 升到 {num(A['2010–2019']['sharpe'])}，巴西、墨西哥、南非、沙特这组从 {num(B['2001–2009']['sharpe'])} 落到 {num(B['2010–2019']['sharpe'])}。2020 年以后各组的差距小了，从 0.18 到 0.59。凡是只用后十五年数据的比较，都会觉得美国永远该在上面。",
        "月收益，减三个月国库券利率。108、120、69 个月。",
        height=460,
        hover="closest",
    )
    rows = [[k, pct(v["vol"], 0), spct(v["ann"]), num(v["sharpe"]), pct(v["dd"]["depth"], 0), f"{v['dd']['from']} 到 {v['dd']['to']}", spct(v["bad"])] for k, v in rows6.items()]  # fmt: skip
    t = tbl(
        "调到同样 10% 波动以后，美国大盘赚得最多，日本最少；各组都在 2009-02 跌到最低",
        ["组", "原来一年波动", "调整后一年超出现金", "夏普比率", "最深跌幅（月末）", "从哪月到哪月", "池子最差十分之一的月，平均"],
        rows,
        f"把每一组放大或缩小到一年波动 10%，再比。放大倍数用了整段数据，只用来展示，当时没法知道。最深跌幅按月末算，月中跌得更深：没调整过的美国大盘按月末跌 {pct(-s6['us_fall_month_end_vs_daily']['month_end'], 0)}，按每天算跌 {pct(-s6['us_fall_month_end_vs_daily']['daily'], 0)}。",
        f"夏普比率从日本的 {num(rows6['日本']['sharpe'])} 到美国大盘的 {num(rows6['美国大盘']['sharpe'])}。美国大盘不是更抗跌：同样波动下它的最深跌幅是 {pct(rows6['美国大盘']['dd']['depth'], 0)}，比池子平均（{pct(rows6['池子平均']['dd']['depth'], 0)}）还深。坏月份里各组都跌 4% 到 5%，没有哪组能躲开。",
        f"2001-01 到 2025-09，297 个月，坏月份 {s6['n_bad']} 个。",
    )
    return f"""<h2 id="s4">四、不同时期：赢家怎样轮换</h2>{c1}{c2}{t}"""


def others():
    s7 = S[7]
    o = ["标普 500", "七到十年国债", "黄金", "油价基金", "美元"]
    rows = []
    for g in s7["all"]:
        rows.append([g] + [f"{num(s7['all'][g].get(k))} → {num(s7['bad'][g].get(k))}" if k in s7["all"][g] else "它自己" for k in o])  # fmt: skip
    m = s7["bad_mean"]
    p, q, r = s7["all"]["池子平均"], s7["bad"]["池子平均"], s7["no_crisis"]["池子平均"]
    t = tbl(
        "和股票以外的东西：最像的是反过来的美元，国债几乎不相干",
        ["组"] + o,
        rows,
        "每格两个数：左边是全部月份的相关，右边只看标普 500 最差的十分之一月份。",
        f"池子和美元的相关是 {num(p['美元'])}，坏月份里 {num(q['美元'])}。和油价基金从 {num(p['油价基金'])} 升到 {num(q['油价基金'])}（去掉两次危机，全部月份是 {num(r['油价基金'])}）：股市大跌时油价跟着跌，起不到缓冲。那 {s7['n_bad']} 个坏月份里，池子平均跌 {pct(-m['池子平均'])}，油价基金跌 {pct(-m['油价基金'])}，国债涨 {pct(m['七到十年国债'])}，黄金涨 {pct(m['黄金'])}，美元涨 {pct(m['美元'])}。右边的数只来自 {s7['n_bad']} 个月，差 0.2 以内别当真。",
        f"2006-05 到 2025-09，{s7['n']} 个月。美元是美联储的广义美元指数（对二十多种货币）。",
    )
    return f"""<h2 id="s5">五、和别的东西的关系</h2>{t}"""


def signals():
    s8, s9, s10 = S[8], S[9], S[10]
    f = make_subplots(rows=3, cols=1, shared_xaxes=False, vertical_spacing=0.1, subplot_titles=["再平衡：股票这个月多占了几个百分点", "美元：过去三个月美元跌了多少（跌为正）", "油价冲击：过去一个月油价基金跌了多少（跌为正）"])  # fmt: skip
    for i, x in enumerate((ser(s8["006"]["series"]), ser(s8["051"]["month_end"]), ser(s8["054"]["month_end"])), 1):  # fmt: skip
        f.add_bar(x=when(x.index), y=100 * x, marker_color=[BLUE if v > 0 else ORANGE for v in x], showlegend=False, hovertemplate="%{x|%Y-%m}：%{y:.1f}<extra></extra>", row=i, col=1)  # fmt: skip
        f.update_yaxes(title_text="百分点" if i == 1 else "%", row=i, col=1)
        shade(f, "2007-01", row=i, col=1)
    f.update_layout(bargap=0.05)
    a, b, c = s8["006"], s8["051"]["spells"], s8["054"]["spells"]
    c1 = chart(
        "三个“猜方向”的分数：大多数时候很小，几次危机里最大",
        f,
        "每根柱子是月末那天的分数。上图蓝色表示股票多了，该卖股票、买国债；中图和下图蓝色表示该买股票，橙色表示该卖。灰色是衰退。",
        f"三个分数都由少数几段撑起来：再平衡最大的几次是 2008-10、2020-03、2002-09；美元是 2008 年四季度和 2009 年二季度；油价是 2008 年和 2020 年（2020 年 3 月底，油价基金一个月跌去近六成）。美元和油价冲击常常相反：两个分数相关 {num(s8['dollar_vs_oil']['corr'])}，只有 {pct(s8['dollar_vs_oil']['same_sign'], 0)} 的月份同向，因为美元跌的时候油价多半在涨。",
        "存下来的录入分数，到 2025-03；没有重新计算，只有美元那格 12 月 27 日改成了按指数公布的日子读。中图和下图是对数变动，所以油价基金跌近六成在图上是 86。",
        height=720,
        hover="closest",
    )
    # --- 062
    h = frame(s8["062"]["by_year"])
    o = h.mean(axis=1).sort_values(ascending=False).index
    h = h.loc[o]
    f2 = heat(100 * h.to_numpy(), [str(x) for x in h.columns], [N[t] for t in o], None, (0, 100), DIV, "名次", "%{x} 年 %{y}：%{z:.0f}")  # fmt: skip
    f2.data[0].texttemplate = None
    f2.update_yaxes(autorange="reversed", dtick=1)
    f2.update_xaxes(type="category", tickvals=[str(x) for x in h.columns][::2], tickangle=0)  # fmt: skip
    v = s8["062"]
    ts = ser(v["top_share"])
    c2 = chart(
        "长期反转的名单换得很慢：越南和印度尼西亚多数时候在上面，美国 2014 年后一直在下面",
        f2,
        "100（橙）是四年里跌得最多、分数最高，0（蓝）是涨得最多。每格是一年里各月末名次的平均；空白是历史还不够五年。",
        f"这个月在前三分之一的基金，下个月还有 {pct(v['kept_1m'], 0)} 留在那里（随便抽只有 {pct(v['kept_chance'], 0)}），隔一年的名次相关还有 {num(v['rank_corr_12m'])}，其中一部分是必然的，因为两次用的四年里有三年重叠。越南 {pct(ts['VNM'], 0)} 的月份在前三分之一，印度尼西亚 {pct(ts['EIDO'], 0)}，日本 {pct(ts['EWJ'], 0)}；印度只有 {pct(ts['INDA'], 0)}。按四年一段算，二十四年里只有六段互不重叠的历史。",
        "22 只国家基金，2001 到 2025-03，存下来的分数。",
        height=600,
        wide=700,
        hover="closest",
        margin=dict(l=70, r=12, t=20, b=40),
    )
    # --- 055
    v5 = s8["055"]
    f3 = go.Figure()
    per = {k: ser(x) for k, x in v5["beta_by_period"].items()}
    o = ser(v5["beta_mean"]).sort_values().index
    for (k, x), col, sy in zip(per.items(), ("#9fc6f3", BLUE, "#12407a"), ("circle", "square", "diamond")):  # fmt: skip
        f3.add_scatter(x=10 * x.reindex(o), y=[N[t] for t in o], mode="markers", marker=dict(color=col, size=10, symbol=sy), name=k, hovertemplate=k + "：%{x:.2f} 个百分点<extra></extra>")  # fmt: skip
    f3.add_vline(x=0, line_color=INK, line_width=1)
    f3.update_xaxes(title_text="油价涨 10% 时多涨几个百分点")
    bp = ser(v5["beta_plus"])
    c3 = chart(
        "油价扩散：欧洲和新兴市场几乎一直更爱油价，低波动几乎一直更怕；名单翻面，是因为油价换了方向",
        f3,
        "点在零的右边：油价涨时，它比单看标普 500 该有的涨得更多。三种颜色是三个时期。标普 500 自己按算法永远是零。",
        f"新兴市场 {pct(bp['EEM'], 0)} 的月份为正，美国低波动只有 {pct(bp['USMV'], 0)}；中间的会变，美国小盘价值从负变成了正。分数等于敏感度乘油价涨跌，所以油价方向没变的相邻两个月，名次相关 {snum(v5['rank_corr_same_oil']['mean'])}（{v5['rank_corr_same_oil']['n']} 次）；油价一转向就是 {snum(v5['rank_corr_oil_turned']['mean'])}（{v5['rank_corr_oil_turned']['n']} 次），整张名单倒过来。它更像一个“猜油价会不会接着走”的单一赌注，不像 12 只基金的比较。月末和月中读到的名次相关也只有 {num(v5['month_end_vs_mid'])}。",
        "由存下来的分数除以存下来的油价变动得到，没有重新估计；油价变动不到 0.5% 的日子不算。2007-04 到 2025-03。",
        height=460,
        hover="closest",
    )
    # --- 056
    v6 = s8["056"]
    h = frame(v6["by_calendar_month"])
    h.columns = [f"{x}月" for x in h.columns]
    f4 = heat(100 * h.to_numpy(), list(h.columns), [N[t] for t in h.index], [[f"{x:.0f}" for x in r] for r in 100 * h.to_numpy()], (0, 100), DIV, "名次", "%{x}末 %{y}：%{z:.0f}")  # fmt: skip
    f4.update_yaxes(autorange="reversed")
    c4 = chart(
        "日历那张每年大体重复同一份月历：某个月末看好谁，差不多是固定的",
        f4,
        "每格是 2015 年以来，这个月月末它在 12 只里的平均名次：100（橙）最看好，0（蓝）最看坏。如果名单每年都换，格子都会在 50 附近。",
        f"三月末的欧洲和新兴市场、九月末的印度，几乎年年排在最上面。隔一年，名次的相关是 {num(v6['rank_corr_12m'])}；隔一个月却是 {num(v6['rank_corr_1m'])}，前三分之一只有 {pct(v6['kept_1m'], 0)} 留下。所以近二十年的记录并不是二百多次独立的判断，更接近十二个判断重复了近二十遍，而且每月都要换掉大半名单。",
        "存下来的分数，2015-01 到 2025-03。",
        height=430,
        wide=620,
        hover="closest",
    )
    # --- agree
    rows = []
    for i, x in enumerate(CARDS):
        r = [SHORT[x]]
        for j, y in enumerate(CARDS):
            if j <= i:
                r.append("" if j < i else "—")
                continue
            q = s9[f"{x}-{y}"]
            r.append("没有共同的股票基金" if not q["n"] else f"<b>{pct(q['share'], 0)}</b>，t {num(q['t'], 1)}<br>{len(q['funds'])} 只，{q['months']} 个月")  # fmt: skip
        rows.append(r)
    rows = [r for r in rows[:-1]]
    t1 = tbl(
        "六张卡两两是否同向：三份名次互不相干，油价的两张卡大多相反",
        [""] + [SHORT[x] for x in CARDS],
        rows,
        "每格是两张卡在共同的基金上方向相同的比例，50% 等于抛硬币。排名次的卡，高于当天中间名次算看好。t 值按月算，绝对值超过 2 才算和 50% 分得开。",
        f"三份名次之间是 {pct(s9['055-056']['share'], 0)}、{pct(s9['055-062']['share'], 0)}、{pct(s9['056-062']['share'], 0)}，互不相干；长期反转和另外两份只有美国、日本、印度三只重叠。油价冲击和油价扩散只有 {pct(s9['054-055']['share'], 0)} 同向：前者说油价涨了就卖股票，后者说油价涨了就买对油价最敏感的那几只。再平衡和油价冲击在标普 500 上有 {pct(s9['006-054']['share'], 0)} 同向，因为股票和油价常常同月涨，两张卡都会说“卖”。",
        "月末那天的分数，存下来的，到 2025-02。",
    )
    # --- recorded tests
    y51 = ser(s10["051"]["signal_by_year"])  # unscaled, above cash
    assert set(y51.nlargest(2).index) == {2020, 2022}
    b51 = s10["051"]["books"]
    assert (
        b51["signal"]["sharpe"] < b51["equal_weight"]["sharpe"] and y51.idxmin() == 2010
    )
    rows = []
    for k in CARDS:
        q, bk = s10[k]["primary"], s10[k]["books"]
        a1, a2 = bk["signal"], bk["equal_weight"]
        rows.append([SHORT[k], f"{q['mean']:+.3f}".replace("-", "−"), num(q["tstat"]), num(q["tstat_nonoverlap"]), num(BH[k], 3), "没有通过", f"{num(a1['sharpe'])} / {num(a2['sharpe'])}", f"{pct(a1['dd']['depth'], 0)} / {pct(a2['dd']['depth'], 0)}", f"{spct(a1['bad'])} / {spct(a2['bad'])}"])  # fmt: skip
    t2 = tbl(
        "录入的测试说了什么：没有一张通过；长期反转的方向是反的",
        [
            "卡",
            "分数和之后收益的相关",
            "t 值",
            "不重叠窗口的 t 值",
            "多重检验后的 p 值",
            "结论",
            "夏普：卡 / 平均买入",
            "最深跌幅（月末）：卡 / 平均买入",
            "坏月份平均：卡 / 平均买入",
        ],
        rows,
        "前五列照抄当时录入的结果，测试到 2025-03-25 为止，这里没有重做。t 值要明显大于 2 才算过。p 值是全靠运气也能看到这么好结果的机会，要小于 0.05；同类的想法试得越多，碰巧看着好的就越多，所以“多重检验后”的 p 值会调高。“不重叠窗口”只取互不重叠的 21 天，免得同一段涨跌数很多遍。“平均买入”是把同样的基金平均买下、一直拿着。后三列用当时存下来的每日组合重画（美元那张用改正过的）：都已扣交易成本、都减现金、都调到一年 10% 波动，坏月份是平均买入最差的十分之一月份。",
        f"方向对而且 t 值最大的是再平衡（t {num(s10['006']['primary']['tstat'])}），也分不出和运气的差别。长期反转的 t 是 {num(s10['062']['primary']['tstat'])}，负号的意思是：当年跌得最多的国家后来继续落后，和想法相反。美元那张在坏月份反而赚 {pct(s10['051']['books']['signal']['bad'])}，但它的相关是负的，夏普也不如平均买入。它最好的两年（组合没放大时）是 2020 年（{spct(y51[2020], 0)}）和 2022 年（{spct(y51[2022], 0)}），2008 年亏 {pct(-y51[2008], 0)}，2010 年亏 {pct(-y51[2010], 0)}。所以别把它当成好消息。12 月 27 日更正：当时的账把美元指数看早了几天，那时夏普是 0.28、最深跌 16%；这里的后三列已经按真正公布的日子重算。",
        "再平衡的平均买入是标普 500 和长期国债各半，只在每月最后五天持有。相关一列里，再平衡看后一天，其余看后 21 个交易日。放大到 10% 波动用了整段数据，只为展示：油价扩散、日历、长期反转的组合要放大约两倍。",
    )
    e6 = s8["006"]["example"]

    def card(title, who, looked, said):
        return f"<h3>{title}</h3><ul><li><b>想法和谁付钱：</b>{who}</li><li><b>信号长什么样：</b>{looked}</li><li><b>录入的测试：</b>{said}</li></ul>"

    def rec(k, days, extra):
        q = s10[k]["primary"]
        return f"相关 {snum(q['mean'], 3)}，t {num(q['tstat'])}，{q['n_obs']:,} 个交易日（{s10[k]['sample']['first_score']} 到 {s10[k]['sample']['last_score']}），多重检验后的 p 值 {num(BH[k], 3)}，没有通过。{extra}"  # fmt: skip

    t5, t6 = ser(s8["055"]["top_share"]), ser(s8["056"]["top_share"])
    c006 = card(
        "再平衡：大机构月底把股票卖回六成",
        "很多养老金规定股票占六成、债券占四成。股票涨多了，月底就得卖股票、买债券。付钱的是这些有配置区间的大机构：它们为了守规矩，不挑价钱。",
        f"每月最后五个工作日才亮，占全部交易日的 {pct(a['share_on'], 0)}，共 {a['months']} 个月。{pct(a['plus'], 0)} 的月份是股票多了，该卖。偏离通常很小，中位只有 {num(a['abs']['median'] * 100)} 个百分点，超过 1 个百分点的占 {pct(a['over_1pp'], 0)}。最大的一次是 {e6['month']}：标普 500 跌 {pct(-e6['spy'])}，国债跌 {pct(-e6['ief'])}，60 元股票变成 {num(e6['eq'], 1)} 元，40 元债券变成 {num(e6['bd'], 1)} 元，股票只占 {pct(e6['weight'])}，要补买约 {num(e6['buy'], 1)} 元。",
        rec("006", 0, ""),
    )
    c051 = card(
        "美元：美元走弱以后，海外资产会不会跑赢",
        "很多海外企业和银行借的是美元。美元跌，它们的债变轻，信用放松。付钱的是背着美元债的借款人和靠美元融资的银行：美元涨时，它们被迫卖资产。",
        f"美元过去三个月跌了就全买六只，涨了就全卖。{pct(b['on_plus'], 0)} 的日子是买，一年换向 {num(b['switches_per_year'], 0)} 次，一半撑不过两周（中位 {b['median_spell']:.0f} 个交易日），最长的一段 {b['longest']} 个交易日。",
        rec(
            "051",
            0,
            "后来发现美元指数一周才公布一次，当时按每天可得来算，用得太早。这几个检验数字照抄当时的，没有重做；这一页上美元的分数和账 12 月 27 日已经按公布的日子改正，结论不变。",
        ),
    )
    c054 = card(
        "油价冲击：股市是不是过一阵才反应油价",
        "油价上涨抬高成本、压低消费，如果投资者没有马上算进去，股票会慢慢跌。付钱的是没有注意到油价影响的股票持有人。",
        f"油价一个月跌了就全买六只，涨了就全卖。{pct(c['on_plus'], 0)} 的日子是买，一年换向 {num(c['switches_per_year'], 0)} 次，中位只撑 {c['median_spell']:.0f} 天。分布很歪（偏度 {num(s8['054']['skew'], 1)}）：油价跌起来又急又深，所以最大的“买”在 2008、2014、2018 和 2020 年的几次油价急跌里。",
        rec("054", 0, "什么都不判断、平均买入这六只，用同样的算法就有 0.095，比这个分数还高。"),
    )
    c055 = card(
        "油价扩散：对油价敏感的股市，会不会慢慢补涨",
        "买一个国家的股票，往往也买进了它对油价的敏感，但很多人没有掂量过。付钱的就是这些持有人。",
        f"在前三分之一最多的是印度（{pct(t5['INDA'], 0)}）、美国低波动（{pct(t5['USMV'], 0)}）、新兴市场（{pct(t5['EEM'], 0)}），最少的是标普 500（{pct(t5['SPY'], 0)}）。印度和低波动排前，是因为它们也常在最后（{pct(ser(s8['055']['bottom_share'])['INDA'], 0)} 和 {pct(ser(s8['055']['bottom_share'])['USMV'], 0)}）：油价方向一变就对调。",
        rec("055", 0, ""),
    )
    c056 = card(
        "日历：同一段日子的强弱，会不会年年重来",
        "有些市场在特定月份有报税、分红、发行或假期的压力。付钱的是想躲开某个市场“难熬的月份”、愿意付保险费的投资者。",
        f"每天有一份名单，至少要五年历史，2005-08 起才凑得齐六只。在前三分之一最多的是新兴市场（{pct(t6['EEM'], 0)}）和美国高质量（{pct(t6['QUAL'], 0)}），最少的是美国小盘成长（{pct(t6['IWO'], 0)}）。名单按月换、按年重来。",
        rec("056", 0, "当时的失效检查还发现，高波动时期它更差。"),
    )
    c062 = card(
        "长期反转：多年跌得最多的国家会不会回来",
        "基金经理按三到五年的成绩考核，连年落后的国家没人敢留。付钱的是被成绩单逼着卖出输家的管理人。",
        f"名单最稳，月末和月中读到的名次相关 {num(v['month_end_vs_mid'])}。各国自己的长期平均只解释名次变化的 {pct(v['own_average_share'], 0)}：几年之内名单几乎不动，二十年里还是会轮换，巴西 2009 年前后垫底、2015 年前后登顶。",
        rec("062", 0, "方向和想法相反；熊市里更差（当时的失效检查）。"),
    )
    return f"""<h2 id="s6">六、六个信号：什么时候亮，由什么撑着，测试说了什么</h2>
<p>这六张卡早已测试过。下面只看<b>分数本身</b>：多大、多久换一次、谁常在上面。分数之后的收益，只引用当时录入的结果。</p>
{t2}{t1}
<h3>三张猜方向的卡</h3>{c1}{c006}{c051}{c054}
<h3>三张排名次的卡</h3>{c055}{c3}{c056}{c4}{c062}{c2}"""


def data():
    c = R["coverage"]
    old = ["EWC", "EWS", "EWA", "EWL"]
    rows = [
        [
            "31 只股票基金，加国债、黄金、原油基金",
            "雅虎财经，日收益含分红，从 1993 或上市日到 2025-09-30",
            f"国家基金早年成交少，有收盘价不动的日子：加拿大 {pct(c['EWC']['zero_days'])}、新加坡 {pct(c['EWS']['zero_days'])} 的日子收益是零，标普 500 只有 {pct(c['SPY']['zero_days'])}。英国基金 1997 到 2000 年有缺口。沙特 2017 年 5 月以前没有成交的日子按缺失处理。所以日频的数只用来看池子的极端日子，其余都用月。",
        ],  # fmt: skip
        [
            "利率、物价、美元指数、恐慌指数、国库券利率",
            "FRED（圣路易斯联储）",
            "用今天能查到的数，不是当时公布的数。描述可以，交易不行。恐慌指数只用来给月份分组，没有画出来。",
        ],
        ["信用利差", "穆迪 Baa 减 Aaa，经 FRED", MOODY],
        ["制造业调查", "费城联储，经季节调整，从 1995 年读起", "本机没有供应管理协会的指数。费城只是一个地区，单月噪音大。"],
        ["六张卡的分数和组合", "当时录入测试时存下来的文件，到 2025-03-25", "只读、只重画，没有再算一次。"],
    ]
    t = tbl(
        "最大的毛病是基金数目一路在变：1996 年 13 只国家基金，2015 年才到 22 只",
        ["什么", "从哪来", "要小心什么"],
        rows,
        "第三列是会影响结论的地方。",
        "最大的限制是基金数目在变：1996 年只有 13 只，2015 年才到 22 只国家。强弱差距的年代比较，这一页用固定的 13 只核对过；分组的逐年比较没有，早年每组只有一到几只基金。另外，今天还在交易的基金才在池子里，已经关掉的没有算进来。",
    )
    assert max(c[x]["zero_days"] for x in old) == c["EWC"]["zero_days"]
    return f"""<h2 id="s7">七、数据从哪来，哪里有问题</h2>{t}"""


def ideas():
    return """<h2 id="s8">八、能衍生的想法（只是想法，没有测试）</h2>
<ol>
<li><b>先把货币和股票拆开，再谈美元。</b>海外基金和美元反着走，有多少只是换算？用同一国家、对冲了汇率的基金和没对冲的基金比一比就知道。<b>谁付钱：</b>如果对冲以后还有关系，付钱的是背着美元债的海外企业和银行。<b>什么会推翻它：</b>对冲以后相关接近零，那就只是换算，不值得做成信号。</li>
<li><b>用资源国股票补股票组合的通胀短板。</b>通胀上行、实际利率下行的月份，澳大利亚和加拿大相对领先，去掉两次危机还在。<b>谁付钱：</b>通胀突然上来时，重仓长期成长股、没有资源股的投资者。<b>什么会推翻它：</b>扣掉大宗商品价格以后这个关系消失，那不如直接持有商品。</li>
<li><b>名次先除以各自的波动。</b>巴西常年占着两头，任何按涨跌排的名次都会被它牵着走。除掉波动以后，恐慌时张开的差距才能看出是不是错杀。<b>谁付钱：</b>恐慌时整篮子赎回新兴市场基金、不分好坏一起卖的人。<b>什么会推翻它：</b>除掉波动以后，恐慌月份的差距不再变宽，说明只是大家都晃得大了，没有错杀。这一页只看了除以波动以后谁在两头，没有看恐慌的月份。</li>
</ol>"""


def unknown():
    return """<h2 id="s9">九、还不知道的</h2>
<ul>
<li>美元和各组强弱的关系，扣掉池子以后剩下的那部分里，换算占多少、经济占多少。要有对冲汇率的基金或各国本币指数才能拆。</li>
<li>领先的轮换为什么一轮有七到十二年。二十五年只看到两三轮，无法分辨是盈利、估值还是美元在推。</li>
<li>长期反转的方向为什么是反的。可能是国家之间的落后本来就会持续，也可能是越南、印度尼西亚这几只一直在名单上的基金自己的问题；这一页没有拆，也不能用同一份历史再测一次。</li>
<li>真正的采购经理指数会不会比费城联储的调查更能分出高下。本机没有这份数据。</li>
</ul>"""


def main():
    css = (
        "body{background:#fff}nav a,.toc a{color:#1553a8}summary{cursor:pointer;color:#1553a8;padding:4px 0}.first{margin-top:.2em;border:0}.scroll{overflow-x:auto;-webkit-overflow-scrolling:touch}.item{margin:20px 0 26px}"
        ".item table td{font-variant-numeric:tabular-nums}li{margin:4px 0}h3{margin-top:1.8em}"
    )
    body = "".join(
        [
            what(),
            shape(),
            macro(),
            periods(),
            others(),
            signals(),
            data(),
            ideas(),
            unknown(),
        ]
    )
    names = ("这是什么东西", "分布", "和宏观的关系", "不同时期", "和别的东西的关系", "六个信号", "数据和毛病", "能衍生的想法", "还不知道的")  # fmt: skip
    toc = "<div class='toc'>" + "　".join(f"<a href='#s{i}'>{n}</a>" for i, n in enumerate(names, 1)) + "</div>"  # fmt: skip
    page = (
        ex.page_head("股票基金互相比：谁强谁弱（数据探索）", plotly_script(), css)
        + "<h1>股票基金互相比：谁强谁弱</h1><p class='kind'>数据探索 · 2026-12-23，12 月 27 日更正美元那张卡的分数和账 · 数据到 2025-09-30（六张卡存下来的分数到 2025-03-25）· 只描述发生过什么，没有测试任何买卖规则。</p>"
        + head_box()
        + toc
        + body
        + "</body></html>\n"
    )
    for kind in COUNT:
        n = itertools.count(1)
        page = re.sub(f"@{kind}@", lambda _: str(next(n)), page)
    page = "\n".join(line.rstrip() for line in page.splitlines()) + "\n"
    OUT.write_text(page, encoding="utf-8")
    print("wrote", OUT.name, f"{len(page.encode()) / 1e6:.1f} MB, {COUNT}")


if __name__ == "__main__":
    main()

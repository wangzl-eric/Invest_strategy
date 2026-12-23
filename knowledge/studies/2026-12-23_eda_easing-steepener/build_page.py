"""The Chinese exploration page of IDEA-099 (G279, 2026-12-23), from results.json (survey.py).

Nothing is computed here but rounding and the normal curve; the failure table reads eda_results.json. No formula, no growth curve: the 3-month to
10-year steepener has no model id. Run: PYTHONPATH=. python knowledge/studies/2026-12-23_eda_easing-steepener/build_page.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.eda.explore import nber_cycles, page_head
from knowledge.shared.page_look import INK, LOOKS

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-23_IDEA-099_降息做陡曲线_数据探索.html"
R = json.loads((HERE / "results.json").read_text())
BLUE, ORANGE, GREEN, YELLOW = (
    LOOKS["explore"].sign,
    LOOKS["event"].sign,
    LOOKS["data"].sign,
    LOOKS["screen"].ground,
)
GREY = LOOKS["note"].sign
CYC = {
    "1995-96": "1995–96",
    "1998": "1998",
    "2001-03": "2001–03",
    "2007-08": "2007–08",
    "2019-20": "2019–20",
}
CONFIG = {
    "displaylogo": False,
    "responsive": True,
    "plotlyServerURL": "",
    "displayModeBar": False,
}
_n = {"图": 0, "表": 0}


def sg(x, k=2):
    """A signed number with a true minus sign; zero carries no sign."""
    if x is not None and round(x, k) == 0:
        return f"{0:.{k}f}"
    return (
        "—"
        if x is None
        else f"{round(x + math.copysign(1e-9, x), k) + 0.0:+.{k}f}".replace("-", "−")
    )


def nm(x, k=2):
    return "—" if x is None else f"{x + math.copysign(1e-9, x):.{k}f}".replace("-", "−")


def pc(x, k=1):
    if round(100 * x, k) == 0:
        return f"{0:.{k}f}%"
    return f"{100 * x:+.{k}f}%".replace("-", "−")


def two(how, means):
    return (
        f"<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
    )


def table(title, head, rows, how, means):
    _n["表"] += 1
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (
        f"<p class='cap'>表 {_n['表']}　{title}</p><div class='tw'><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>"
        + two(how, means)
    )


def chart(title, fig, how, means, height=340, legend=True, x="", y=""):
    _n["图"] += 1
    fig.update_layout(
        template="plotly_white",
        height=height,
        showlegend=legend,
        hovermode="closest",
        font=dict(family="PingFang SC, sans-serif", size=12, color=INK),
        margin=dict(l=8, r=10, t=46 if legend else 16, b=36),
        legend=dict(
            orientation="h", x=0, y=1.02, yanchor="bottom", traceorder="normal"
        ),
        bargap=0.28,
    )
    fig.update_xaxes(automargin=True, title=x or None, title_font_size=12)
    fig.update_yaxes(
        automargin=True,
        title=y or None,
        title_font_size=12,
        zeroline=True,
        zerolinecolor="#777",
        zerolinewidth=1,
    )
    div = fig.to_html(full_html=False, include_plotlyjs=False, config=CONFIG)
    return f"<p class='cap'>图 {_n['图']}　{title}</p>{div}" + two(how, means)


def bar(x, y, name, color, unit="个百分点", text=True, k=2, **kw):
    return go.Bar(
        x=x,
        y=y,
        name=name,
        marker_color=color,
        text=[sg(v, k) for v in y] if text else None,
        textposition="outside" if text else None,
        cliponaxis=False,
        textfont_size=11,
        hovertemplate="%{x}<br>" + name + "：%{y:+.2f} " + unit + "<extra></extra>",
        **kw,
    )


# ------------------------------------------------------------------------------------------------------------ sections
L = R["low_to_high"]
T = R["turning_points"]
P = R["pressure"]
M = R["macro"]
D = R["distribution"]
B = R["books"]
S = R["state"]
SUM = R["low_to_high_sum"]  # summed before rounding
SV, SPLIT = R["same_volatility"], P["cut_split"]
E = {
    r["check"]: r["numbers"]
    for r in json.loads((HERE / "eda_results.json").read_text())
}
CUTQ = P["by_kind"]["cut"]
EX = P["example_2007Q4"]
C12 = {
    k: v["done_when_known"] for k, v in T.items() if v["done_when_known"] is not None
}


def conclusion():
    lo, hi = min(C12.values()), max(C12.values())
    a, b = SPLIT["1995-98"], SPLIT["2001-20"]
    v0 = SV["0.00"]
    return (
        "<h2 id='s1'>1. 先看结论</h2><div class='box'><ul>"
        f"<li><b>曲线确实会变陡，但拿着这个仓位几乎没赚到。</b>1993–2021 年有五轮降息。从曲线最平的一天到最陡的一天（两头都是事后挑的），斜率一共升了 {nm(SUM['slope_rise'], 1)} 个百分点，"
        f"借钱持有的做陡仓位只赚了 {nm(SUM['steepener_paid'], 1)}，五轮里亏了三轮。</li>"
        f"<li><b>钱被短端那条腿吃掉了。</b>3 个月国库券的收益率平均比隔夜资金利率低 {nm(-R_GAP, 2)} 个百分点。借隔夜的钱买国库券，每低 0.25 个百分点，拿一年就要付掉 1 个百分点的斜率。</li>"
        f"<li><b>“3 个月国库券低估了降息”，数据不支持，但也没有彻底否定。</b>真的降了息的 {CUTQ['n']} 个季度里，季初买的国库券有 {CUTQ['n'] - CUTQ['positive']} 个季度跑不赢隔夜利率，中位数少赚 {nm(-CUTQ['median'], 2)} 个百分点（都折成一年的利率）。"
        f"1995–98 年的 {a['n']} 个季度全亏；2001 年以后 {b['n']} 个季度里有 {b['bill_positive']} 个赚，中位数多赚 {nm(b['bill_median'], 2)}。</li>"
        f"<li><b>问题不在“知道得太晚”。</b>等到能确认美联储在降息时，变陡只走完了 {lo:.0%} 到 {hi:.0%}。</li>"
        f"<li><b>对这张卡意味着什么：建议关闭。</b>它把上一个想法的短端从 2 年期换成 3 个月，结果更差。同样五段时间、同样 10% 的波动，3 个月那种平均一年赚 {v0['3m10y']['a_year_at_10_vol']:.1%}，2 年那种赚 {v0['2s10s']['a_year_at_10_vol']:.1%}"
        f"（日期是事后挑的，只能比高低）。借钱要便宜 0.3 个百分点左右，两种才打平。</li></ul></div>"
        "<p class='kind'>这一页是数据探索，不是回测：没有看“确认降息之后这笔交易赚不赚”。国债收益率从 1993 年读到 2021 年底，2022 年以后留给最后的检验，没有打开。只看了买国库券这种做法，用利率期货来做没有测。</p>"
    )


R_GAP = None  # set in main: average bill yield minus the funds rate


def what():
    ex = (
        f"<p><b>一个真实的例子：2007 年第四季度。</b>每条腿都做到“利率动 0.01 个百分点，赚或亏 1 万美元”。这要买约 {EX['bill_notional_m_per_10k_dv01'] / 100:.1f} 亿美元的 3 个月国库券，"
        f"同时卖空约 {EX['note_notional_m_per_10k_dv01'] * 100:.0f} 万美元的 10 年期国债：国库券太短，要 {EX['bill_notional_m_per_10k_dv01'] / EX['note_notional_m_per_10k_dv01']:.0f} 倍的本金才有同样的敏感度。</p>"
        f"<ul><li>9 月 28 日国库券收益率 {nm(EX['y3'])}%。这个季度美联储降了两次息，国库券收益率降到 {nm(EX['y3_end'])}%，看上去短端赚了。</li>"
        f"<li>但买国库券的钱是隔夜借来的，全季平均要付 {nm(EX['overnight'])}%，比国库券给的多 {nm(EX['overnight'] - EX['y3'])} 个百分点。扣掉它，短端这条腿亏 {nm(-EX['short_leg'])} 个点。</li>"
        f"<li>10 年期利率从 {nm(EX['y10'])}% 降到 {nm(EX['y10_end'])}%，卖空它的这条腿亏 {nm(-EX['long_leg'])} 个点。</li>"
        f"<li>合计亏 {nm(-EX['steepener'])} 个点，也就是约 {-EX['dollars'] * 100:.0f} 万美元，而这是一个降了两次息的季度。</li></ul>"
    )
    fig = go.Figure()
    yrs = list(P["carry_by_year"])
    fig.add_trace(
        bar(
            yrs,
            [P["carry_by_year"][y]["short_leg"] for y in yrs],
            "3 个月这条腿",
            BLUE,
            "个点",
            text=False,
        )
    )
    fig.add_trace(
        bar(
            yrs,
            [P["carry_by_year"][y]["long_leg"] for y in yrs],
            "10 年这条腿",
            ORANGE,
            "个点",
            text=False,
        )
    )
    fig.update_layout(barmode="relative")
    fig.update_xaxes(tickangle=0, nticks=8)
    c = chart(
        "曲线什么都不动，拿着就要付钱，最贵的几年一年约两个点",
        fig,
        "每年取中位数，零线以下是成本。1 个点 = 曲线变陡 1 个百分点能赚的钱。两种颜色加起来是整个仓位一年的成本。",
        "1995–2001 年和 2006–2008 年一年要付 1 到 2 个点，几乎全来自国库券。2009 年以后两种利率贴在一起，成本降到半个点左右。成本最贵的几年正好包括三轮降息（1998、2001、2007–08）。",
        y="一年的持有收益（个点）",
    )
    return (
        "<h2 id='s2'>2. 这是什么东西</h2>"
        "<p><b>做陡仓位</b>是两条腿：买短期债（短端利率跌就赚），卖空长期债（长端利率涨就赚）。两条腿对利率的敏感度做成一样大，所以利率整体平移不赚不亏，"
        "只有“长端减短端”的差距（也就是<b>斜率</b>）变大才赚。这里短端是 3 个月国库券，长端是 10 年期国债。</p>"
        "<p><b>谁在这个市场里：</b>货币市场基金和各国央行拿着国库券，把它当现金和抵押品用，愿意接受低一点的利率；养老金、保险公司拿着长期债。"
        "原来的想法是：前一批人总是低估美联储会降多少，所以降息一开始就做陡，能赚到他们的误差。</p>"
        "<p><b>全页的单位“点”：</b>曲线变陡 1 个百分点，仓位赚 1 个点。</p>"
        + ex
        + c
        + f"<p class='kind'>还有一项没算进去：债券会随时间变短，利率通常沿曲线往下滑一点，拿着的人多赚一点。粗略估计，3 个月这条腿一年多赚约 {nm(P['rough_roll_down_10y_points_a_year']['front_leg_median_all'])} 个点，卖空 10 年的那条腿多付约 {nm(P['rough_roll_down_10y_points_a_year']['median_all'])} 个点，合起来对仓位略有利，但改变不了结论。交易成本也没有算。</p>"
    )


def dist():
    s = pd.Series(D["steepener_months"]) * 100
    sd = s.std()
    edges = np.arange(-10, 10.01, 1.0)
    n, _ = np.histogram(s, edges)
    mid = (edges[:-1] + edges[1:]) / 2

    def cdf(v):
        return 0.5 * (1 + math.erf((v - s.mean()) / sd / math.sqrt(2)))

    exp = [len(s) * (cdf(b) - cdf(a)) for a, b in zip(edges[:-1], edges[1:])]
    fig = go.Figure(
        go.Bar(
            x=mid,
            y=n,
            name="实际的月数",
            marker_color=BLUE,
            hovertemplate="%{x:+.1f}% 附近：%{y} 个月<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=mid,
            y=exp,
            name="同样宽的正态分布",
            mode="lines",
            line=dict(color=ORANGE, width=2, shape="spline"),
            hovertemplate="正态应有 %{y:.1f} 个月<extra></extra>",
        )
    )
    fig.update_layout(bargap=0.06)
    m = D["monthly_books_at_10_vol"]["steep3"]

    def fm(d):
        return "、".join(
            f"{k[:4]} 年 {int(k[5:])} 月（{sg(100 * v[0], 1)}%）"
            for k, v in list(d.items())[:3]
        )

    def fd(d):
        return "、".join(f"{k}（{sg(v)}）" for k, v in list(d.items())[:3])

    return (
        "<h2 id='s3'>3. 分布</h2>"
        + chart(
            "一直拿着的做陡仓位，每月赚亏的分布：整体偏在零的左边",
            fig,
            "柱子是 347 个月里各有多少个月落在这一格，紫红线是同样宽的正态分布。横轴是月收益，已扣融资成本，放大到一年波动 10%。",
            f"形状接近正态（偏度 {sg(m['skew'])}，超额峰度 {nm(m['excess_kurtosis'])}），没有特别厚的尾巴。问题是中间就在零以下：平均每月 {sg(100 * m['mean'], 2)}%。这不是运气差的几个月，是每个月都在付的成本。",
            x="月收益（%）",
            y="月数",
        )
        + (
            f"<ul><li><b>最差的三个月：</b>{fm(D['worst_months'])}。2008 年 12 月是长期国债大涨，斜率一个月变平 0.78 个百分点。</li>"
            f"<li><b>最好的三个月：</b>{fm(D['best_months'])}。</li>"
            f"<li><b>斜率变平最多的三天（百分点）：</b>{fd(D['worst_days_slope_flatter'])}。</li>"
            f"<li><b>变陡最多的三天：</b>{fd(D['best_days_slope_steeper'])}。这几天大多是 2007–08 年抢购国库券，国库券利率一天能跌半个百分点，一两天内又弹回来。</li></ul>"
            "<p class='kind'>放大到 10% 波动用的是整段历史的波动，只为了好比较，不是一个能执行的规则。</p>"
        )
    )


def shade(fig, first):
    for _, r in nber_cycles().iterrows():
        a = pd.Period(str(r["peak"])[:7], "M") + 1
        b = pd.Period(str(r["trough"])[:7], "M")
        if b.to_timestamp() > pd.Timestamp(first):
            fig.add_vrect(
                x0=a.to_timestamp(),
                x1=b.to_timestamp(how="end"),
                fillcolor=GREY,
                opacity=0.22,
                line_width=0,
            )


def macro():
    h = R["paths"]["history"]
    fig = go.Figure(
        go.Scatter(
            x=h["date"],
            y=h["slope"],
            mode="lines",
            line=dict(color=BLUE, width=2),
            name="斜率",
            hovertemplate="%{x|%Y-%m-%d}：%{y:.2f} 个百分点<extra></extra>",
        )
    )
    shade(fig, "1993-01-01")
    for n, t in T.items():
        fig.add_vline(x=t["first_cut"], line=dict(color=ORANGE, width=1.5, dash="dash"))
    c1 = chart(
        "10 年减 3 个月的利率差：每轮降息都从很平的地方开始变陡",
        fig,
        "青线是斜率，灰带是经济衰退（美国国家经济研究局的定义），紫红色虚线是每轮第一次降息。",
        "五轮第一次降息时，斜率都在 0.6 以下，2001 年是倒挂的，2019 年在零附近。变陡是真的，图上看得很清楚。但这条线不是收益：它没有扣掉拿着仓位的成本。",
        legend=False,
        y="百分点",
    )
    fig = go.Figure()
    for n, col in zip([k for k in T if T[k]["known"]], (BLUE, ORANGE, GREEN, YELLOW)):
        p = R["paths"][n]
        fig.add_trace(
            go.Scatter(
                x=p["x"],
                y=p["y"],
                mode="lines",
                name=CYC[n],
                line=dict(color=col, width=2),
                customdata=p["date"],
                hovertemplate=CYC[n] + " %{customdata}<br>斜率 %{y:.2f}<extra></extra>",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=p["x"][-1:],
                y=p["y"][-1:],
                mode="markers",
                showlegend=False,
                marker=dict(color=col, size=9),
                hovertemplate=CYC[n] + "：确认降息的那天<extra></extra>",
            )
        )
    fig.add_vline(x=0, line=dict(color=INK, width=1, dash="dash"))
    c2 = chart(
        "能确认降息的那天，变陡只走完了两成到三成半",
        fig,
        "0 是第一次降息那天，圆点是月末第一次能确认“半年里降了超过 0.75 个百分点”的那天。线画到圆点为止，后面的没有画。",
        "确认的时间比第一次降息晚 2 到 4 个月。2007 年的曲线在降息前半年就开始变陡；其余三轮都是到了降息前后一个月才见底。1995–96 年没有圆点：三次降息加起来正好 0.75，规则没有触发。",
        x="距第一次降息的月数",
        y="斜率（百分点）",
    )
    rows = []
    for n, t in T.items():
        rows.append(
            [
                CYC[n],
                t["first_cut"],
                sg(t["slope_low"]),
                sg(t["slope_high"]),
                nm(t["rise"]),
                "没有触发" if not t["known"] else t["known"],
                "—" if not t["known"] else f"{t['done_when_known']:.0%}",
            ]
        )
    t1 = table(
        "五轮降息：变陡有多少发生在“能确认”之前",
        ["哪一轮", "第一次降息", "最平时的斜率", "最陡时的斜率", "一共升", "能确认的日子", "那时已走完"],
        rows,
        "最平和最陡的日子是事后挑的，所以“还剩多少”是上限，不是这个规则能赚到的。",
        "走完的只有两成到三成半，剩下的不少。所以“确认得太晚”不是这个想法失败的原因。另外，1998 年的降息总数也正好是 0.75，规则触发只是因为实际成交的利率偏离目标 0.04 个百分点：门槛恰好压在常见的降息幅度上，结果靠运气。",
    )
    fig = go.Figure()
    names = {
        "slope_low": "斜率最平",
        "first_cut": "第一次降息",
        "known": "能确认降息",
        "announced": "官方宣布衰退",
    }
    ks = [k for k in M["cycles"] if "nber_peak" in M["cycles"][k]]
    for (k, lab), col in zip(names.items(), (BLUE, ORANGE, GREEN, GREY)):
        v = [M["cycles"][c][f"{k}_months_from_peak"] for c in ks]
        fig.add_trace(
            go.Scatter(
                x=v,
                y=[CYC[c] for c in ks],
                mode="markers",
                name=lab,
                marker=dict(
                    color=col,
                    size=13,
                    symbol={
                        "slope_low": "circle",
                        "first_cut": "diamond",
                        "known": "square",
                        "announced": "x",
                    }[k],
                ),
                hovertemplate="%{y} " + lab + "：衰退开始后 %{x:+d} 个月<extra></extra>",
            )
        )
    fig.add_vline(x=0, line=dict(color=INK, width=1, dash="dash"))
    fig.update_yaxes(autorange="reversed", type="category")
    c3 = chart(
        "和衰退的先后：曲线见底和降息都在衰退之前，官方宣布最晚",
        fig,
        "0 是衰退开始的月份（经济见顶）。左边是提前几个月，右边是晚几个月。",
        f"三次衰退里，最平点提前 3 到 9 个月，第一次降息提前 2 到 7 个月，能确认降息的日子提前 0 到 3 个月，官方宣布晚 4 到 12 个月。但 1995 和 1998 年降了息却没有衰退。确认降息的 {S['P8_state_overlap']['on']} 个月里有 {S['P8_state_overlap']['also_recession']} 个月是衰退：六成时间，这个状态说的就是“经济在衰退”。",
        height=260,
        x="距衰退开始的月数",
    )
    INF = M["cut_months_by_inflation"]
    fig = go.Figure()
    xs = [
        f"通胀高于 3%<br>（{INF['above_3']['n']} 个月）",
        f"通胀 3% 或以下<br>（{INF['below_3']['n']} 个月）",
    ]
    for k, lab, col in (
        ("y3", "3 个月利率", BLUE),
        ("y10", "10 年利率", ORANGE),
        ("slope", "斜率", GREEN),
    ):
        fig.add_trace(bar(xs, [INF[a][k] for a in ("above_3", "below_3")], lab, col))
    c4 = chart(
        "降息的月份里，通胀高时斜率升得多些，仓位却赚得差不多",
        fig,
        "只看有降息的 30 个月，按当时过去一年的物价涨幅分两组。柱子是当月利率平均动了多少。",
        f"通胀高于 3% 时，10 年利率平均升 {nm(INF['above_3']['y10'])}，否则降 {nm(-INF['below_3']['y10'])}。方向和“通胀高时长端会涨”一致，但高通胀那组只来自 2001 和 2007–08 两段，说不准。扣掉成本后，两组的仓位当月只赚 {nm(INF['above_3']['steepener'])} 和 {nm(INF['below_3']['steepener'])}。",
        y="当月变动（百分点）",
    )
    rows = [
        [
            CYC[k],
            v["credit_spread_low"][:7],
            v["slope_low"][:7],
            v["first_cut"][:7],
            f"{nm(v['funds_before'])}%",
            f"{nm(v['inflation_month_before'], 1)}%",
            f"{nm(v['real_10y'], 1)}%",
        ]
        for k, v in M["cycles"].items()
    ]
    t2 = table(
        "每轮降息之前的样子",
        ["哪一轮", "信用利差最窄", "斜率最平", "第一次降息", "降息前的政策利率", "过去一年通胀", "10 年利率减通胀"],
        rows,
        "前两列只在第一次降息前 12 个月到后 3 个月里找最低点，更早的低点看不到。信用利差是低评级公司债比国债多付的利率。",
        "五轮都是信用利差先见底、斜率后见底，早 0 到 13 个月（2007 年只早一周）。但 1998、2001 和 2019 年这三轮，利差的低点就在查找范围的头一个月里，真正的低点可能更早，所以“早几个月”只是下限。2019 年那轮开始时政策利率只有 2.4%，能降的空间最小。",
    )
    return "<h2 id='s4'>4. 和宏观的关系</h2>" + c1 + c2 + t1 + c3 + t2 + c4


def money():
    fig = go.Figure()
    xs = [CYC[k] for k in L]
    fig.add_trace(
        bar(xs, [v["slope_rise"] for v in L.values()], "斜率升了多少", BLUE, "个点", k=1)
    )
    fig.add_trace(
        bar(xs, [v["steepener_paid"] for v in L.values()], "仓位赚了多少", ORANGE, "个点", k=1)
    )
    c1 = chart(
        "从最平到最陡：斜率升了很多，仓位没赚到",
        fig,
        "两根柱用同样的单位。时间两头是事后挑的：斜率最平和最陡的日子。",
        f"五轮合计 {nm(SUM['slope_rise'], 1)} 对 {nm(SUM['steepener_paid'], 1)}。2007–08 年斜率升得第二多，仓位却亏得最多：那时大家抢国库券，它的利率比隔夜利率平均低 0.52 个百分点。只有 2019–20 年差距几乎为零（0.03），仓位才基本赚到。",
        y="个点",
    )
    fig = go.Figure()
    fig.add_trace(bar(xs, [T[k]["short_leg"] for k in L], "3 个月利率下降", BLUE, k=1))
    fig.add_trace(bar(xs, [T[k]["long_leg"] for k in L], "10 年利率上升", ORANGE, k=1))
    c2 = chart(
        "变陡靠哪一头：三轮靠短端降，两轮靠长端升",
        fig,
        "同样从最平到最陡。青柱为正表示短端利率下降，紫红柱为正表示长端利率上升，两根相加就是斜率的升幅。",
        "深度降息的三轮（2001、2007、2019）几乎全靠短端。1995–96 和 1998 年短端没怎么动，是长期利率自己升上去的，和“市场低估降息”没有关系。",
        y="百分点",
    )
    q = {k: v for k, v in P["quarters"].items() if v["kind"] == "cut"}
    lab = [k.replace("Q", " 年第 ") + " 季" for k in q]
    fig = go.Figure(
        go.Bar(
            x=[k[2:4] + "Q" + k[-1] for k in q],
            y=[v["gain"] for v in q.values()],
            marker_color=[BLUE if v["gain"] > 0 else ORANGE for v in q.values()],
            customdata=[
                [a, v["bill"], v["overnight"]] for a, v in zip(lab, q.values())
            ],
            hovertemplate="%{customdata[0]}<br>季初国库券 %{customdata[1]:.2f}%，隔夜平均 %{customdata[2]:.2f}%<br>差 %{y:+.2f}<extra></extra>",
        )
    )
    fig.update_xaxes(type="category", tickangle=-60, tickfont_size=10)
    qq = P["by_kind"]["quiet"]
    b = SPLIT["2001-20"]
    c3 = chart(
        "真的降了息的 19 个季度：1995–98 年全亏，2001 年以后有赚有亏",
        fig,
        "每根柱 = 季初国库券的收益率减去这个季度隔夜利率的平均，零以上（青色）说明市场低估了降息。横轴 95Q3 = 1995 年第三季度。",
        f"8 个季度为正，11 个为负，中位数 {sg(CUTQ['median'])} 个百分点（都折成一年的利率）。没动利率的 {qq['n']} 个季度中位数是 {sg(qq['median'])}，所以降息的季度并不更好。但分开看不一样：1995–98 年市场猜多了降息，五个季度全亏；2001 年以后 {b['n']} 个季度里 {b['bill_positive']} 个赚，中位数 {sg(b['bill_median'])}，亏的几次又大（2007 年第四季、2008 年第二季），平均还是 {sg(b['bill_mean'])}。"
        f"换一种拿法，每天都换成新的 3 个月国库券，19 个季度里 {SPLIT['all']['leg_positive']} 个赚，中位数 {sg(SPLIT['all']['leg_median'])}，也就是不赚不亏。借钱的利率只要便宜 {nm(-CUTQ['median'])} 个百分点，图上的中位数就回到零。",
        legend=False,
        y="百分点",
    )
    rows = []
    for c, lab in (
        ("0.00", "按联邦基金利率借钱"),
        ("0.10", "便宜 0.10 个百分点"),
        ("0.20", "便宜 0.20 个百分点"),
        ("0.30", "便宜 0.30 个百分点"),
    ):
        a, d = SV[c]["3m10y"], SV[c]["2s10s"]
        rows.append(
            [
                lab,
                pc(a["a_year_at_10_vol"]),
                pc(d["a_year_at_10_vol"]),
                sg(a["points"], 1),
                sg(d["points"], 1),
            ]
        )
    ro = R["same_volatility_roll"]
    t = table(
        "同样五段时间，短端用 3 个月还是 2 年",
        ["借钱的利率", "3 个月：一年赚", "2 年：一年赚", "3 个月：合计点数", "2 年：合计点数"],
        rows,
        f"前两列把两种仓位调到同样 10% 的波动再比，这才公平：3 个月那种的波动本来大七成。后两列是没调过的、五段加起来赚的点数；斜率各升了 {nm(SUM['slope_rise'], 1)} 和 {nm(SUM['slope_2s10s_rise'], 1)}。日期是事后挑的，按 3 个月对 10 年的斜率挑，所以只能比高低，不能当成能赚到的钱。",
        f"借钱便宜 0.10 或 0.20，3 个月那种会好很多，但还是不如 2 年那种；要便宜 0.3 左右才打平。用国债做抵押借钱，通常比联邦基金利率便宜，便宜多少，2018 年以前没有免费的公开数据。把“债券变短多赚的一点”粗略加上，合计变成 {nm(ro['3m10y']['points'], 1)} 对 {nm(ro['2s10s']['points'], 1)}，高低不变。",
    )
    z, fl, pr, en = (
        E["zero_bound_pins_front"],
        E["long_end_rallies_more"],
        E["cuts_already_priced"]["1998"],
        E["state_ends_late"]["after_last_cut_months"],
    )
    q10 = E["bill_in_quarters_with_a_cut"]["funded_result_points_of_yield"]["short_10y"]
    inf = M["cut_months_by_inflation"]
    t2 = table(
        "事先写下的五种失败情形，数据里有没有",
        ["什么时候会失败", "有没有", "看到了什么"],
        [
            [
                "利率已经降到零，短端动不了",
                "有",
                f"零利率时，3 个月利率只能解释斜率变动的 {z['inside']['r2_3m']:.0%}，平时是 {z['outside']['r2_3m']:.0%}",
            ],
            [
                "避险时长期国债涨得更多",
                "有，很大",
                f"和 10 年期国债价格几乎反着走（同样波动下，国债赚 1，它亏 {nm(-fl['beta_on_10y_equal_vol'])}）；有降息的季度，卖空 10 年这条腿平均亏 {nm(-q10['mean'])} 个点",
            ],
            [
                "降息早就算进价格里了",
                "1998 年是",
                f"第一次降息前，国库券已经比政策利率低 {nm(pr['priced_by_bill'])}，之后一年只降了 {nm(pr['came_in_12m'])}。前一个数里有一部分是现金溢价，不全是预期",
            ],
            [
                "降息停了，状态却关得晚",
                "有，但没碰上加息",
                f"最后一次降息后还会多开 0 到 {max(en.values())} 个月；1993 年以后没有一轮真的碰上加息",
            ],
            ["通胀高时降息", "说不准", f"只有 {inf['above_3']['n']} 个月，全在 2001 和 2007–08 年"],
        ],
        "每一行是这个想法提出时就写下的一种失败方式，右边是 1993–2021 年的数字。",
        "五种里有四种找得到，但都不是主因。主因没有事先写下：买国库券的钱，借来的成本比国库券给的利息高。",
    )
    return (
        "<h2 id='s5'>5. 斜率升了，钱去哪了</h2>"
        + c1
        + c2
        + c3
        + f"<div class='fit'>{t}{t2}</div>"
    )


def eras():
    ks = ["1993-1999", "2000-2009", "2010-2021"]
    nmz = {"3m10y": "3 个月对 10 年做陡", "2s10s": "2 年对 10 年做陡", "short_10y": "只卖空 10 年"}
    fig = go.Figure()
    for (k, lab), col in zip(nmz.items(), (BLUE, ORANGE, GREEN)):
        fig.add_trace(
            bar(
                [e.replace("-", "–") for e in ks],
                [B[e][k]["sharpe"] for e in ks],
                lab,
                col,
                "",
                k=2,
            )
        )
    c = chart(
        "分三个年代，一直拿着做陡：3 个月那一种每段都亏",
        fig,
        "夏普比率 = 每承担一份波动，一年赚多少。零以下是亏。三种仓位都已扣融资成本，整段波动调到 10%。",
        f"3 个月对 10 年三段分别是 {nm(B[ks[0]]['3m10y']['sharpe'])}、{nm(B[ks[1]]['3m10y']['sharpe'])}、{nm(B[ks[2]]['3m10y']['sharpe'])}。2 年对 10 年在 2000–2009 年是正的（{nm(B[ks[1]]['2s10s']['sharpe'])}），那十年有两轮深度降息。这些数也靠借钱的利率：便宜 0.10 个百分点，3 个月对 10 年整段的夏普从 {nm(SV['0.00']['3m10y']['always_held_sharpe'])} 变成 {nm(SV['0.10']['3m10y']['always_held_sharpe'])}，便宜 0.25 就接近零（{sg(SV['0.25']['3m10y']['always_held_sharpe'])}）。",
        y="夏普比率",
    )
    w = B["1993-2021"]
    rows = [
        [
            lab,
            pc(w[k]["mean_a_year"]),
            nm(w[k]["sharpe"]),
            pc(w[k]["max_drawdown"], 0),
            pc(w[k]["stress_mean"]),
            pc(w[k]["stress_median"]),
            pc(w[k]["other_mean"]),
        ]
        for k, lab in nmz.items()
    ]
    t = table(
        "1993–2021 年一直拿着，同样 10% 波动",
        ["仓位", "一年平均", "夏普比率", "最大跌幅", "信用最紧张的 36 个月，平均", "同，中位数", "其他月份，平均"],
        rows,
        "信用最紧张的月份 = 信用利差扩大最多的十分之一，一次扩大 0.18 个百分点以上。这里没有股票数据，用它代替“市场最差的月份”。",
        "3 个月对 10 年不是保险：信用紧张时平均每月亏得更多，因为那时长期国债大涨，卖空的一腿亏钱，国库券也更贵。36 个月里只有 7 个月赚钱；最好的四个月里，2001 年 9 月、2008 年 1 月和 2020 年 3 月有大幅降息，2008 年 9 月是国库券被抢购。",
    )
    m = M["same_month"]
    fig = go.Figure()
    xs = [
        f"降息<br>（{m['cut']['n']} 个月）",
        f"加息<br>（{m['hike']['n']} 个月）",
        f"其他<br>（{m['other']['n']} 个月）",
    ]
    fig.add_trace(
        bar(xs, [m[k]["slope"] for k in ("cut", "hike", "other")], "斜率当月变动", BLUE)
    )
    fig.add_trace(
        bar(
            xs,
            [m[k]["steepener"] for k in ("cut", "hike", "other")],
            "仓位当月赚亏",
            ORANGE,
            "个点",
        )
    )
    c2 = chart(
        "就算只在降息的当月拿着，三分之二也被成本吃掉",
        fig,
        "按当月美联储做了什么分组（事后才知道），看同一个月的平均。",
        f"降息的月份斜率平均升 {nm(m['cut']['slope'])}，仓位只赚 {nm(m['cut']['steepener'])}（中位数 {nm(m['cut']['steepener_median'])}）。其余 317 个月，仓位平均每月亏 0.09 到 0.14。",
        y="个点",
    )
    return "<h2 id='s6'>6. 不同时期</h2>" + c + t + c2


def others():
    c, w = B["corr"], B["corr_with_credit_widening"]
    rows = [
        ["只卖空 10 年期国债", nm(c["steep3"]["short10"]), "六成的波动来自“赌长期利率涨”"],
        ["2 年对 10 年做陡", nm(c["steep3"]["steep2"]), "名字像，走法差不少：差别就在国库券"],
        ["信用利差扩大", nm(w["3m10y"]), "信用变差时略亏"],
    ]
    return "<h2 id='s7'>7. 和别的东西的关系</h2>" + table(
        "3 个月对 10 年做陡，和别的东西同月的相关",
        ["和什么比", "相关系数", "意思"],
        rows,
        "1 是完全同向，0 是没关系，负数是反向。347 个月，都是同一个月的数。",
        "两条腿的敏感度做成一样大，并没有变成一个纯粹的“斜率”仓位，因为长端的波动比短端大。股票、美元和商品这一页没有比：只用了美联储数据库里的利率、物价和利差，没有读那些价格。",
    )


def data():
    q = S["funds_noise_abs"]
    return (
        "<h2 id='s8'>8. 数据从哪来、哪里有问题</h2><ul>"
        f"<li><b>来源：</b>圣路易斯联储的公开数据库（FRED）：联邦基金利率、3 个月国库券、2 年和 10 年国债收益率、消费物价、信用利差。{S['P1']['y10']['n']:,} 个交易日，从 {R['window'][0]} 到 {R['window'][1]}，最长空 4 天。衰退日期来自美国国家经济研究局。</li>"
        "<li><b>数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪。</b>这里只用了 Baa 与 10 年国债的利差。</li>"
        "<li><b>借钱的利率是最大的不确定。</b>这里用联邦基金利率。拿国债做抵押借钱通常更便宜，2018 年以前没有免费的公开序列，所以“亏”可能算重了。便宜 0.10 个百分点，五轮合计从 1.1 变成 4.6；但要便宜 0.3 左右，3 个月才追上 2 年期。</li>"
        f"<li><b>政策利率在季末会跳。</b>季末那天平均偏离五日均值 {nm(q['quarter_end'])} 个百分点，平常只有 {nm(q['other_days'])}。拿某一天的读数和 0.75 的门槛比，会被它左右。月末读和提前十个交易日读，45 个月里有 40 个月一致。</li>"
        "<li><b>收益是用收益率推出来的。</b>假设一直拿着正好 3 个月和正好 10 年的债，没有买卖价差。债券变短多赚的那一点没算进图里，只做了粗估，因为手里没有 1 个月和 6 个月国库券的利率，3 个月附近的坡度只能用 2 年期代替，可能估小了。</li>"
        "<li><b>哪些年份是干净的：</b>1993–2021 年这一段已经被一个相近的想法（2 年对 10 年）用过，这张卡就是从那次结果里来的，所以这里的数字不能当证明。1970–1992 年的国债收益率留给最后的检验，这里没有打开；不过那个相近的想法读过其中 1976 年以后的 2 年和 10 年收益率。"
        "1960 年代没有人用这个问题看过，也没有打开。2022 年以后同样没有打开，不过另一页美债探索里画过那几年的利率差，所以它已经不算完全没看过。</li></ul>"
    )


def ideas():
    return (
        "<h2 id='s9'>9. 能衍生的想法</h2><p>都没有检验过。</p><ol>"
        "<li><b>把短端换成 2 年期，用隔夜利率算成本。</b>谁付钱：按美联储公布的路径把钱借出去一两年的人。推翻它的结果：降息确认以后扣掉成本不赚钱，或者全靠一轮。难处是没有新的历史可查：2 年期收益率从 1976 年才有，1976–2021 年已经看过，只剩 2022 年以后这一轮。</li>"
        "<li><b>用联邦基金利率期货代替国库券。</b>它直接押“实际利率比预期低”，没有国库券的溢价。谁付钱：怕利率不降、买保护的浮动利率借款人。推翻它的结果：降息季度里，期货隐含的利率并不比实际高。手里的数据从 2010 年开始，只有一轮降息，更早的要另买。</li>"
        f"<li><b>反过来，赚国库券的溢价。</b>现金放在隔夜借出，而不是国库券，平均一年多 {nm(-R_GAP)} 个百分点，2007–08 年约多 0.5。谁付钱：必须持有国库券的货币基金和央行。推翻它的结果：扣掉税和基金费用后差不多，或者最紧张的时候拿不回钱。这是现金怎么放的问题，不是一个策略。</li></ol>"
    )


def unknown():
    return (
        "<h2 id='s10'>10. 还不知道的</h2><ul>"
        "<li>用国债抵押借钱，1993–2017 年到底比联邦基金利率便宜多少。便宜 0.25，五轮合计就从 1.1 变成 9.9；超过 0.3，“3 个月不如 2 年”就要改写。</li>"
        "<li>2001 年以后，3 个月国库券是不是真的开始低估降息。14 个季度里 8 个赚，太少，分不清。</li>"
        "<li>确认降息以后，这笔交易在每一轮里赚还是亏。这属于正式检验，这里故意没有算。</li>"
        "<li>1970 年代和 1980 年代的降息是不是一样。那时通胀高得多，国库券和隔夜利率的差距也可能更大。</li>"
        "<li>降息加高通胀会怎样：只有 10 个月，都在 2001 和 2007–08 年。</li></ul>"
    )


def main():
    global R_GAP
    R_GAP = P["bill_minus_funds_mean"]
    parts = [
        conclusion(),
        what(),
        dist(),
        macro(),
        money(),
        eras(),
        others(),
        data(),
        ideas(),
        unknown(),
    ]
    heads = [
        "先看结论",
        "这是什么东西",
        "分布",
        "和宏观的关系",
        "斜率升了，钱去哪了",
        "不同时期",
        "和别的东西的关系",
        "数据从哪来、哪里有问题",
        "能衍生的想法",
        "还不知道的",
    ]
    toc = (
        "<div class='toc'><b>目录</b>　"
        + "　".join(f"<a href='#s{i}'>{i} {h}</a>" for i, h in enumerate(heads, 1))
        + "</div>"
    )
    css = (
        ".tw{overflow-x:auto;-webkit-overflow-scrolling:touch}.how{color:#57606a}.box li{margin:7px 0}.toc a{white-space:nowrap}"
        "@media (max-width:760px){.tw table{display:table;width:max-content;max-width:none}.tw td,.tw th{max-width:11em}.fit .tw table{width:100%}.fit .tw td,.fit .tw th{max-width:none;padding:5px 5px}}"
    )
    html = (
        page_head("IDEA-099 降息做陡曲线 · 数据探索", plotly_script(), css)
        + "<h1>美联储开始降息后，押“曲线变陡”能赚钱吗（IDEA-099）· 数据探索</h1>"
        + "<p class='kind'>2026-12-23 · 美国国债，3 个月对 10 年 · 1993 年 1 月到 2021 年 12 月</p>"
        + parts[0]
        + toc
        + "".join(parts[1:])
        + "</body></html>"
    )
    OUT.write_text(html + "\n")
    print(OUT.name, f"{OUT.stat().st_size / 1e6:.1f} MB", _n)


if __name__ == "__main__":
    main()

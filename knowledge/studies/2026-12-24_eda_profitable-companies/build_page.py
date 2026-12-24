"""The Chinese exploration page of IDEA-115 (G289, 2026-12-24), from results.json (survey.py) and eda_results.json.

Nothing is computed here but rounding, ratios of saved numbers and the normal curve. No growth curve: neither the factor nor
QUAL has a model id. QUAL's average return over the market is in one section only, from p7_detail.json: the declared look, run once.
Run: PYTHONPATH=. python knowledge/studies/2026-12-24_eda_profitable-companies/build_page.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import plotly.graph_objects as go

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.eda.explore import nber_cycles, page_head
from knowledge.shared.page_look import INK, LOOKS

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-24_IDEA-115_高盈利公司_数据探索.html"
R = json.loads((HERE / "results.json").read_text())
K = {
    r["check"]: r["numbers"]
    for r in json.loads((HERE / "eda_results.json").read_text())
}
BLUE, ORANGE, GREEN = (
    LOOKS["explore"].sign,
    LOOKS["event"].sign,
    LOOKS["data"].sign,
)
GREY = LOOKS["note"].sign
CONFIG = {
    "displaylogo": False,
    "responsive": True,
    "plotlyServerURL": "",
    "displayModeBar": False,
}
L = json.loads((HERE / "p7_detail.json").read_text())["P7-1"]  # the one look
_n = {"图": 0, "表": 0}
SWIPE = "<span class='ph'>手机上可以左右滑动这张表。</span>"


def sg(x, k=2):
    """A signed number with a true minus sign; zero carries no sign."""
    if round(x, k) == 0:
        return f"{0:.{k}f}"
    return f"{x:+.{k}f}".replace("-", "−")


def nm(x, k=2):
    return f"{x:.{k}f}".replace("-", "−")


def pc(x, k=1):
    """A share as a signed percentage."""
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


def bars(xs, ys, err, colors, text, hover):
    """Bars with one standard error up and down; the number stands beyond the line, on the bar's own side of zero."""
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=xs,
            y=ys,
            marker_color=colors,
            error_y=dict(type="data", array=err, color="#555", thickness=1.4, width=4),
            customdata=hover,
            hovertemplate="%{x}<br>%{customdata}<extra></extra>",
        )
    )
    gap = 0.02 * (max(ys) - min(ys) + 2 * max(err))
    at = [v + e if v >= 0 else v - e - gap for v, e in zip(ys, err)]
    fig.add_trace(
        go.Scatter(
            x=xs,
            y=at,
            mode="text",
            text=text,
            textposition=["top center" if v >= 0 else "bottom center" for v in ys],
            textfont_size=12,
            cliponaxis=False,
            hoverinfo="skip",
        )
    )
    low = min(min(v, 0) - e for v, e in zip(ys, err))
    top = max(max(v, 0) + e for v, e in zip(ys, err))
    room = top - low
    fig.update_yaxes(range=[low - 0.17 * room, top + 0.14 * room])
    return fig


# ------------------------------------------------------------------------------------------------------------ sections
Q = R["qual"]["full"]
F, A, M = R["series"]["factor"], R["series"]["factor_after"], R["series"]["market"]
NO = R["without_2000_02"]
ST = R["states"]
W = ST["worst_market"]
W0 = R["worst_without_2000_02"]
W1 = R["worst_without_2000_02_own_beta"]
P, B, X = R["prize"], R["book"], R["example"]
SOFT = K["softens_the_base_book"]
LOAD = Q["coef"]["RMW"]
LEFT = 1 - Q["r2_market"]
FALL = {f["peak"][:4]: f for f in R["fund_falls"]}
N21 = R["without_2021"]
L_SE = (
    100 * L["vol_year"] / (L["n"] / 12) ** 0.5
)  # one standard error of the look's yearly mean
L_YEAR = {k: 100 * v for k, v in L["by_year"].items()}


def look_without(year):
    """The look's yearly mean without one year (2014 holds five months)."""
    n = L["n"] - (5 if year == "2014" else 12)
    return 12 * (100 * L["mean_month"] * L["n"] - L_YEAR[year]) / n


def conclusion():
    return (
        "<h2 id='s1'>1. 先看结论</h2><div class='box'>"
        "<p><b>问的是什么：</b>有些人爱买有故事、像彩票的股票，把不赚钱的公司买贵了。那么把股票仓位从“整个大盘”换成“赚钱多的公司”，能不能赚到这些人多付的钱，恐慌时又少跌一点？能直接买的是一只高盈利公司基金，代码 QUAL。</p><ul>"
        f"<li><b>现象看得到，但一半多来自两段行情。</b>买赚钱多的公司、同时卖空赚钱少的公司，1993 年 1 月到 2025 年 7 月，扣掉大盘的影响以后平均每年赚 {nm(A['mean'], 1)}%。去掉网络股破灭的 2000 到 2002 年，还有 {nm(NO['after']['mean'], 1)}%；再去掉 2021 年，剩 {nm(N21['and_2000_02']['mean'], 1)}%。（不占本金，没扣成本；波动分别是一年 {nm(A['vol'], 1)}%、{nm(NO['after']['vol'], 1)}% 和 {nm(N21['and_2000_02']['vol'], 1)}%。）再去掉 2021 年这一步，是看了结果以后才加的；它只让这个规律显得更弱。</li>"
        f"<li><b>只买不卖空的基金，只拿到一小点。</b>上面那种买卖每多赚 1%，QUAL 只多涨 {nm(LOAD, 2)}%。照过去的平均算，一年大约值 {nm(P['a_year'], 1)} 到 {nm(P['a_year_after_market'], 1)} 个百分点，还只是股票那部分钱。它每月的涨跌有 {100 * Q['r2_market']:.0f}% 由大盘决定。</li>"
        f"<li><b>实际赚到的，也分不清是不是零。</b>事先约定只看一次的检验做了：2014 年 8 月到 2021 年 12 月，QUAL 平均每年比同样风险的标普 500 多赚 {nm(100 * L['mean_year'], 1)} 个百分点，误差却有 {nm(L_SE, 1)}。去掉最好的 2015 年，就变成 {sg(look_without('2015'), 1)}。</li>"
        f"<li><b>它也不更抗跌。</b>2020 年春天标普 500 基金跌 {nm(-X['SPY'], 1)}%，QUAL 跌 {nm(-X['QUAL'], 1)}%；2022 年是 {nm(-FALL['2022']['SPY'], 1)}% 对 {nm(-FALL['2022']['QUAL'], 1)}%。底仓（一直拿着、以短期国债和公司债为主的组合）2014 年以后最难受的 {SOFT['worst_months']} 个月里，它 7 个月比同样风险的大盘好，7 个月更差。</li>"
        f"<li><b>建议：关闭这个想法，底仓不用改。</b>底仓平均只有 {nm(B['SPY_mean'], 1)}% 的钱在标普 500 基金里，全部换掉，照上面的算法一年只多约 0.01 个百分点；底仓真正怕的是债券下跌，换了也一样。多付的钱看起来主要在小公司、在要卖空的那一边，大公司基金够不着。</li></ul></div>"
        "<p class='kind'>这一页是数据探索，不是回测。第 8 节是那一次事先约定的检验，其余各节都只看同一个月里的事。</p>"
    )


def what():
    d = dict((a, (b, c)) for a, b, c in R["months_factor"]["best"])["2000-11"]
    return (
        "<h2 id='s2'>2. 这是什么东西</h2>"
        "<p><b>高盈利公司基金（QUAL）：</b>只买美国大中型公司，一百多家。它跟着一个公开的指数走，挑公司看三样：净资产收益率高（股东的 1 元钱一年赚得多）、负债低、每年的利润稳。一年换两次名单，年费约 0.15%。"
        "2013 年 7 月上市。2015 年 9 月前后指数换了规则：先在每个行业里挑好公司，再让各行业的比重和大盘一样，所以它不会特别偏向科技。"
        "<b>这一段的规则、日期和费用是凭一般了解写的，没有对照指数公司的原文；</b>下面的数字都来自价格。</p>"
        "<p><b>谁拿着它：</b>想要股票、又想躲开烂公司的个人和机构。大盘涨它就涨，大盘跌它就跌；只有“好公司比大盘涨得多”的时候，它才多赚一点。</p>"
        "<p><b>盈利因子：</b>买进赚钱多的公司，同时卖空赚钱少的公司，两边金额一样大。它是一把尺子，用来量“赚钱的比不赚钱的多涨多少”。一半的公司是小公司，还要卖空，所以买不到现成的。它不占本金，收益不用再减现金利率。</p>"
        f"<p><b>一个真实的例子。</b>2000 年 11 月大盘跌 {nm(-d[1], 1)}%，盈利因子赚 {nm(d[0], 1)}%：没有利润的网络股被抛售，卖空它们的一边大赚。再看基金：2020 年 2 月 19 日放 10,000 元进 QUAL，到 3 月 23 日剩 {10000 * (1 + X['QUAL'] / 100):,.0f} 元；放进标普 500 基金（SPY）剩 {10000 * (1 + X['SPY'] / 100):,.0f} 元。那次大家什么都卖，盈利因子也亏了 {nm(-X['factor'], 1)}%。</p>"
        "<p><b>“扣掉大盘”是什么意思。</b>大盘跌的时候盈利因子常常赚，一部分只是因为它卖空的那边跌得更多。要看它自己的本事，先把跟着大盘走的那份减掉：</p>"
        "<div class='math'><math xmlns='http://www.w3.org/1998/Math/MathML' display='block'><semantics><mrow><msub><mi>e</mi><mi>t</mi></msub><mo>=</mo><msub><mi>F</mi><mi>t</mi></msub><mo>−</mo><mi>β</mi><mo>·</mo><msub><mi>M</mi><mi>t</mi></msub></mrow>"
        "<annotation encoding='application/x-tex'>e_t=F_t-\\beta\\cdot M_t</annotation></semantics></math></div>"
        f"<p class='kind'><b>符号说明：</b><i>e</i> 是扣掉大盘以后剩下的；<i>F</i> 是盈利因子当月的收益；<i>M</i> 是大盘当月高出现金的收益；<i>t</i> 是月份；<i>β</i>（贝塔）是大盘涨 1% 时它平均跟着动多少，整段是 {nm(R['beta_factor'])}。例如大盘跌 10%，它光凭 <i>β</i> 就该赚 {nm(-10 * R['beta_factor'], 1)}%。<i>β</i> 用全部月份一次算出来，只能拿来描述，不能拿来交易；它各个年代也不一样，从 −0.43（2000 年代）到 +0.02（2020 年以后）。</p>"
    )


def fund():
    add = Q["rmw_adds"]
    sv = Q["active_r2_without_rmw"]
    parts = [
        ("盈利因子", 100 * add, BLUE),
        ("大盘、大小、贵贱", 100 * sv, GREY),
        ("说不清的", 100 * (1 - Q["active_r2_all"]), GREY),
    ]
    fig = go.Figure(
        go.Bar(
            y=[a for a, _, _ in parts],
            x=[v for _, v, _ in parts],
            orientation="h",
            marker_color=[c for _, _, c in parts],
            text=[f"{v:.1f}%" for _, v, _ in parts],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}：%{x:.1f}%<extra></extra>",
        )
    )
    fig.update_xaxes(range=[0, 100])
    fig.update_yaxes(autorange="reversed")
    t = R["tech"]["full"]
    c1 = chart(
        f"大盘以外的那 {100 * LEFT:.0f}%，盈利因子也只解释了不到十分之一",
        fig,
        f"QUAL 每月的涨跌先拿掉跟着大盘走的 {100 * Q['r2_market']:.0f}%，剩下的 {100 * LEFT:.0f}% 当作 100，看是什么让它动。“大小、贵贱”指小公司对大公司、便宜公司对贵公司。{Q['n']} 个月，2013 年 8 月到 2025 年 7 月。",
        f"它和大盘不一样的地方，八成以上说不清，多半是具体挑了哪些公司，既不是盈利因子，也不是大型科技股。科技股比大盘多涨多少，单独只解释 {100 * t['tech_alone']:.0f}%，盈利因子单独解释 {100 * t['factor_alone']:.0f}%。所以“QUAL 就是科技股”这个说法不对，“QUAL 就是大盘”更接近事实。不过分散买大公司的基金，大多都有九成以上由大盘决定，所以关键不是 97%，是剩下那点里有多少盈利因子。",
        height=210,
        legend=False,
        x="占剩下那部分的比例（%）",
    )
    fs = R["funds_same_months"]
    nms = {
        "QUAL": "高盈利<br>QUAL",
        "USMV": "低波动<br>USMV",
        "SCHD": "红利<br>SCHD",
        "XLP": "日用品<br>XLP",
        "XLK": "科技<br>XLK",
    }
    v = [fs[k]["coef"]["RMW"] for k in nms]
    c2 = chart(
        "低波动、红利、日用品基金，含的盈利因子反而更多",
        bars(
            list(nms.values()),
            v,
            [fs[k]["coef"]["RMW"] / fs[k]["t"]["RMW"] for k in nms],
            [BLUE] + [GREY] * 4,
            [sg(a) for a in v],
            [
                f"含量 {sg(fs[k]['coef']['RMW'], 3)}，是误差的 {sg(fs[k]['t']['RMW'], 1)} 倍<br>大盘涨 1%，它平均涨 {nm(fs[k]['beta_alone'])}%<br>涨跌的 {100 * fs[k]['r2_market']:.0f}% 由大盘决定"
                for k in nms
            ],
        ),
        f"“含量”是盈利因子多赚 1% 时，这只基金平均多涨百分之几（大盘、大小、贵贱的影响已经分开）。同样的 {Q['n']} 个月。线段是一个误差，也就是这个数本身有多不稳。看数据前定的线是 0.15。",
        f"QUAL 是 {nm(LOAD, 3)}，低于 0.15。误差有 {nm(LOAD / Q['t']['RMW'], 2)}，所以不能断定它真的在线以下；但就算取 0.2，一年也只值 {nm(0.2 * F['mean'], 1)} 到 {nm(0.2 * A['mean'], 1)} 个百分点，放进底仓不到 0.02 个百分点，结论不变。日用品基金含 {nm(fs['XLP']['coef']['RMW'], 2)}，可它也只有大盘六成的涨跌，是另一种东西。",
        legend=False,
        y="盈利因子的含量",
    )
    rl = R["rolling_loading"]
    fig = go.Figure(
        go.Scatter(
            x=rl["x"],
            y=rl["y"],
            mode="lines",
            line=dict(color=BLUE, width=2),
            hovertemplate="到 %{x|%Y 年 %m 月} 的三年：%{y:.2f}<extra></extra>",
        )
    )
    fig.add_hline(y=0.15, line=dict(color=ORANGE, width=1.5, dash="dash"))
    fig.add_annotation(
        x=0.02,
        xref="paper",
        y=0.15,
        text="事先定的线 0.15",
        showarrow=False,
        yshift=10,
        xanchor="left",
        font=dict(color=ORANGE, size=12),
    )
    fig.update_yaxes(rangemode="tozero")
    lo, hi = min(rl["y"]), max(rl["y"])
    q = R["qual"]
    c3 = chart(
        "含量在 2018 到 2020 年高过 0.15 那条线，后来又掉到线下",
        fig,
        "每一点是往回看 36 个月算出来的含量。第一点是 2016 年 7 月，因为基金 2013 年 7 月才上市。",
        f"三年一算，最低 {nm(lo)}，最高 {nm(hi)}；最高的时候一年约值 {nm(hi * F['mean'], 1)} 个百分点，但没有留住。换规则以前的 {q['before_2015_09']['n']} 个月是 {nm(q['before_2015_09']['coef']['RMW'])}，以后的 {q['after_2015_09']['n']} 个月是 {nm(q['after_2015_09']['coef']['RMW'])}。把月份改成从每月第十个交易日算起是 {nm(q['months_from_10th']['coef']['RMW'])}，用每天的数据是 {nm(q['daily']['coef']['RMW'])}，都差不多，所以不是月末取数造成的。",
        height=300,
        legend=False,
        y="盈利因子的含量",
    )
    f = (
        "<p><b>这份含量值多少钱。</b>把含量乘上盈利因子过去的平均，就是它应该交给基金的那份：</p>"
        "<div class='math'><math xmlns='http://www.w3.org/1998/Math/MathML' display='block'><semantics><mrow><mi>g</mi><mo>=</mo><mi>b</mi><mo>·</mo><mover><mi>F</mi><mo>¯</mo></mover><mo>=</mo>"
        f"<mn>{LOAD:.3f}</mn><mo>×</mo><mn>{F['mean']:.2f}</mn><mi>%</mi><mo>≈</mo><mn>{P['a_year']:.2f}</mn><mi>%</mi></mrow>"
        f"<annotation encoding='application/x-tex'>g=b\\cdot\\bar F={LOAD:.3f}\\times {F['mean']:.2f}\\%\\approx {P['a_year']:.2f}\\%</annotation></semantics></math></div>"
        f"<p class='kind'><b>符号说明：</b><i>g</i> 是一年大约多出的收益；<i>b</i> 是含量；<i>F</i> 上面一横是盈利因子平均一年的收益，1993 年 1 月到 2025 年 7 月，没扣成本。换成扣掉大盘以后的平均（{nm(A['mean'], 2)}%），是 {nm(P['a_year_after_market'], 2)}%：和同样风险的大盘比，这个更对得上。只用 2013 年 8 月以后的平均，是 {nm(P['a_year_2013'], 2)}%。放进 60% 股票、40% 国债的组合，把股票全换掉，约 {nm(P['whole_fund_in_60_40'], 1)}% 到 {nm(0.6 * P['a_year_after_market'], 1)}%。这个算法没有用到 QUAL 自己赚了多少。</p>"
    )
    return "<h2 id='s3'>3. 基金里到底有多少“高盈利”</h2>" + c1 + c2 + f + c3


def dist():
    v = np.array(R["hist_factor"])
    mean, sd = v.mean(), v.std(ddof=1)
    edges = np.arange(-20, 15.1, 1.0)
    seen, _ = np.histogram(v, bins=edges)
    mid = (edges[:-1] + edges[1:]) / 2
    cdf = [0.5 * (1 + math.erf((e - mean) / sd / math.sqrt(2))) for e in edges]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=mid,
            y=seen,
            name="真实的月份",
            marker_color=BLUE,
            hovertemplate="%{x:.1f}% 附近：%{y} 个月<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=mid,
            y=np.round(len(v) * np.diff(cdf), 2),
            mode="lines",
            name="同样宽的正态分布",
            line=dict(color=ORANGE, width=2),
            hovertemplate="%{x:.1f}% 附近：该有 %{y:.1f} 个月<extra></extra>",
        )
    )
    s, dd = R["sigma_months"], R["dist"]
    c = chart(
        "平时很安静，极端的月份全挤在 1999 到 2002 年",
        fig,
        f"盈利因子每个月的收益，每根柱子宽 1 个百分点，{len(v)} 个月，1993 年 1 月到 2025 年 7 月，原来的大小，没有放大缩小。",
        f"平均每月 {nm(mean)}%，波动 {nm(sd, 1)}%。离平均超过三倍波动的有 {s['beyond_3sd']} 个月，正态分布只该有 1 个，而这 {s['beyond_3sd']} 个月都在 1999 到 2002 年。左边的尾巴稍长（偏度 {nm(dd['factor']['skew'], 1)}）；两头比正态分布厚得多（超额峰度 {nm(dd['factor']['kurt'], 1)}，大盘是 {nm(dd['market']['kurt'], 1)}，正态是 0）。所以讲它的平均，一定要把这四年拿出来另看。",
        x="一个月的收益（%）",
        y="月数",
    )
    m, d = R["months_factor"], R["days_factor"]

    def cell(r):
        return (
            f"{r[0]}　{pc(r[1] / 100)}<br><span class='kind'>大盘 {pc(r[2] / 100)}</span>"
        )

    t = table(
        "最差和最好的月份、日子，旁边是同一个月或同一天的大盘",
        ["名次", "最差的月", "最好的月", "最差的日", "最好的日"],
        [
            [
                i + 1,
                cell(m["worst"][i]),
                cell(m["best"][i]),
                cell(d["worst"][i]),
                cell(d["best"][i]),
            ]
            for i in range(5)
        ],
        "盈利因子当月或当天的收益；大盘是美国全部股票高出现金的部分。" + SWIPE,
        f"最差的是 2000 年 2 月，一个月亏 {nm(-m['worst'][0][1], 1)}%：网络股的最后一冲，没有利润的公司涨得最猛。接下来一个月它就赚回 {nm(dict((a, b) for a, b, _ in m['best'])['2000-03'], 1)}%。变动最大的 20 天里有 {R['factor_1999_2002_share_of_top20_days']} 天在 1999 到 2002 年。近年最突出的是 2022 年 5 月 9 日：大盘跌 3.5%，它赚 4.2%。",
    )
    return (
        "<h2 id='s4'>4. 分布</h2><p>这一节和下一节看的是盈利因子，不是基金。基金的历史只有 12 年，而且几乎就是大盘。</p>"
        + c
        + t
    )


def macro():
    names = [
        ("recession", "经济衰退"),
        ("expansion", "经济扩张"),
        ("cpi_above_3", "通胀高于 3%"),
        ("cpi_below_3", "通胀不到 3%"),
        ("fed_up", "三个月里加息"),
        ("fed_flat", "利率没怎么动"),
        ("fed_down", "三个月里降息"),
        ("spread_wider", "信用利差扩大"),
        ("real_up", "实际利率大升"),
        ("real_down", "实际利率大降"),
        ("worst_market", "大盘最差一成"),
        ("best_market", "大盘最好一成"),
        ("bonds_fell_too", "股债一起跌"),
        ("stocks_fell_bonds_rose", "股跌债涨"),
    ]
    fig = go.Figure()
    ys = [f"{b}（{ST[a]['factor']['n']}）" for a, b in names]
    for key, label, color in (
        ("factor", "原来的收益", GREY),
        ("after", "扣掉大盘以后", BLUE),
    ):
        fig.add_trace(
            go.Bar(
                y=ys,
                x=[ST[a][key]["mean"] for a, _ in names],
                orientation="h",
                name=label,
                marker_color=color,
                error_x=dict(
                    type="data",
                    array=[ST[a][key]["se"] for a, _ in names],
                    color="#555",
                    thickness=1,
                    width=2,
                ),
                customdata=[
                    [sg(ST[a][key]["median"]), f"{ST[a][key]['above']:.0%}"]
                    for a, _ in names
                ],
                hovertemplate="%{y}<br>平均 %{x:.2f}%，中位数 %{customdata[0]}%<br>赚钱的月份 %{customdata[1]}<extra>"
                + label
                + "</extra>",
            )
        )
    fig.update_yaxes(autorange="reversed")
    b = ST["bonds_fell_too"]
    c1 = chart(
        "大盘跌得最狠的月份它最赚，但股债一起跌的时候，扣掉大盘就什么都不剩",
        fig,
        "每组是这类月份里盈利因子当月的平均收益，括号里是月数，线段是一个误差。都是同一个月里的事，不是预测。加息降息指三个月变动超过 0.25 个百分点，信用利差扩大指一个月 0.1 以上，实际利率大升大降指 0.2 以上。",
        f"大盘最差的 {W['factor']['n']} 个月，它平均赚 {nm(W['factor']['mean'], 1)}%，中位数 {nm(W['factor']['median'], 1)}%。扣掉大盘只剩 {nm(W['after']['mean'], 1)}%。</p><p class='means'>恐慌里“钱回到赚钱的公司”，只在网络股破灭那次看得清楚。去掉 2000 到 2002 年，大盘最差的月份剩 {W0['after']['n']} 个，结果要看怎么扣大盘：按整段的 <i>β</i> 扣，平均 {sg(W0['after']['mean'], 1)}%；按去掉那三年以后的 <i>β</i>（{nm(R['without_2000_02']['beta'])}）扣，{sg(W1['mean'], 1)}%，误差 {nm(W1['se'], 1)}。换个算法连正负都变，就不能靠它。</p><p class='means'>股票和债券一起跌的 {b['factor']['n']} 个月是底仓最怕的，扣掉大盘后平均 {sg(b['after']['mean'], 1)}%，中位数接近零。通胀高于 3% 的月份平均多一些（{nm(ST['cpi_above_3']['after']['mean'], 1)}% 对 {nm(ST['cpi_below_3']['after']['mean'], 1)}%），但一共比了 14 组，总会有一两组好看，不能当真。",
        height=640,
        x="当月平均收益（%）",
    )
    j = R["junk_list"]
    fig = go.Figure()
    for k, label, color in ((2, "原来的收益", GREY), (3, "扣掉大盘以后", BLUE)):
        fig.add_trace(
            go.Bar(
                x=[r[0] for r in j],
                y=[r[k] for r in j],
                name=label,
                marker_color=color,
                customdata=[r[1] for r in j],
                hovertemplate="%{x}：%{y:.1f}%<br>大盘 +%{customdata:.1f}%<extra>"
                + label
                + "</extra>",
            )
        )
    fig.update_xaxes(type="category", tickangle=-60)
    g = ST["junk_rally"]
    c2 = chart(
        "垃圾股反弹的月份它多半亏钱，原因几乎全是大盘涨得太快",
        fig,
        f"“垃圾股反弹”：大盘已经从一年里的高点跌了 15% 以上，然后一个月涨 5% 以上。{g['factor']['n']} 个月全部列出。",
        f"平均亏 {nm(-g['factor']['mean'], 1)}%，{g['factor']['n']} 个月里 {round((1 - g['factor']['above']) * g['factor']['n'])} 个月亏。扣掉大盘以后平均是 {sg(g['after']['mean'], 1)}%，没有另外的亏损。2009 年春天常被拿来当例子，其实三个月合起来只亏 {nm(-K['junk_rally']['spring_2009_sum'], 1)}%；亏得最多的是 2002 年 11 月。更伤人的是狂热期：1998 年 10 月到 2000 年 2 月，它一共亏了 {nm(-K['mania']['1998-10..2000-02'], 0)}%。",
        height=330,
        y="当月收益（%）",
    )
    rc = list(R["rec_each"].values())
    ls, mc = R["factor_then_spread"], R["macro_corr"]
    txt = (
        "<p><b>三次衰退：</b>"
        f"2001 年盈利因子赚 {nm(rc[0]['factor'], 1)}%（大盘 {pc(rc[0]['market'] / 100)}），2008 到 2009 年赚 {nm(rc[1]['factor'], 1)}%（大盘 {pc(rc[1]['market'] / 100)}），2020 年赚 {nm(rc[2]['factor'], 1)}%（大盘 {pc(rc[2]['market'] / 100)}）。三次都没亏，但只有三次，2020 年那次只有两个月（3 月大跌、4 月大涨）。"
        "衰退日期用美国国家经济研究局的定义。</p>"
        f"<p><b>谁先动。</b>信用利差（评级较低的 Baa 公司债比最高评级 Aaa 多付的利率）扩大时，盈利因子当月略微赚钱，相关 {sg(ls['factor'][0])}；它比利差早一个月动的相关是 {sg(ls['factor'][1])}，再早就没有了。大盘早一个月动的相关是 {sg(ls['market'][1])}，强得多：想提前看出信用出事，看大盘就够了。（利差是每月的平均数，大盘是月末的数，大盘显得早，一部分是这个原因。）</p>"
        f"<p><b>利率。</b>利率和它几乎没有关系：和实际利率变动的相关是 {sg(mc['real']['factor'])}，和十年期国债收益率变动是 {sg(mc['nominal']['factor'])}。长期利率上升得快的时候，原本担心 QUAL 会比大盘跌得多：2014 年以后这样的月份有 {K['rates_up']['months']} 个，它和同样风险的标普 500 平均只差 {sg(K['rates_up']['QUAL_less_SPY'])} 个百分点，中位数差 {sg(K['rates_up']['median'])}，看不出这个毛病。</p>"
        "<p class='kind'>实际利率是十年期通胀保值国债的收益率，2003 年起。数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪。这里只用两者的差。</p>"
    )
    return "<h2 id='s5'>5. 和宏观的关系</h2>" + c1 + txt + c2


def eras():
    lab = {
        "1993-99": "1993–<br>1999",
        "2000-09": "2000–<br>2009",
        "2010-19": "2010–<br>2019",
        "2020-25": "2020–<br>2025.7",
    }
    fig = go.Figure()
    for key, label, color in (
        ("market", "大盘", ORANGE),
        ("raw", "盈利因子", GREY),
        ("after", "盈利因子，扣掉大盘", BLUE),
    ):
        ys = [10 * R["decade"][k][key]["sharpe"] for k in lab]
        fig.add_trace(
            go.Bar(
                x=list(lab.values()),
                y=ys,
                name=label,
                marker_color=color,
                text=[nm(v, 1) for v in ys],
                textposition="outside",
                cliponaxis=False,
                customdata=[
                    [
                        R["decade"][k][key]["mean"],
                        R["decade"][k][key]["vol"],
                        R["decade"][k][key]["t"],
                    ]
                    for k in lab
                ],
                hovertemplate="一年 %{y:.1f}%（10% 波动）<br>原来：一年 %{customdata[0]:.1f}%，波动 %{customdata[1]:.1f}%<br>平均是误差的 %{customdata[2]:.1f} 倍<extra>"
                + label
                + "</extra>",
            )
        )
    d = R["decade"]
    c1 = chart(
        "扣掉大盘以后，四个年代都赚钱，但单看哪一段都不算稳",
        fig,
        "三样东西在每个年代都调到一年 10% 的波动，看平均一年赚多少。大盘是高出现金的部分；都没扣成本。调整用的是整个年代的波动，只为了好比较。",
        f"大盘最差的 2000 年代，盈利因子原来的收益最高。1990 年代它原来几乎没赚，扣掉大盘才是正的。扣掉大盘后，每段的平均是误差的 {nm(min(v['after']['t'] for v in d.values()), 1)} 到 {nm(max(v['after']['t'] for v in d.values()), 1)} 倍（不到 2 倍就很难说不是运气）；四段合起来 {A['n']} 个月是 {nm(A['t'], 1)} 倍，去掉 2000 到 2002 年是 {nm(NO['after']['t'], 1)} 倍。",
        y="一年的收益（%，10% 波动）",
    )
    y = R["years"]
    fig = go.Figure(
        go.Bar(
            x=[int(k) for k in y],
            y=[v["after"] for v in y.values()],
            marker_color=[BLUE if v["after"] >= 0 else ORANGE for v in y.values()],
            customdata=[[v["raw"], v["market"], v["n"]] for v in y.values()],
            hovertemplate="%{x} 年：%{y:.1f}%<br>没扣大盘 %{customdata[0]:.1f}%<br>大盘 %{customdata[1]:.1f}%，%{customdata[2]} 个月<extra></extra>",
        )
    )
    for _, c in nber_cycles().iterrows():
        a = c["peak"].year + c["peak"].month / 12 - 0.5
        b = c["trough"].year + c["trough"].month / 12 - 0.5
        if a >= 1993:
            fig.add_vrect(x0=a, x1=b, fillcolor="rgba(120,120,120,0.22)", line_width=0, layer="below")  # fmt: skip
    lost = [k for k, v in y.items() if v["after"] < 0]
    c2 = chart(
        f"33 个年份里亏了 {len(lost)} 年，最惨的一年是 1999 年",
        fig,
        "盈利因子扣掉大盘以后每年的收益（每月相加），原来的波动，没扣成本。灰带是经济衰退。2025 年只到 7 月。",
        f"亏钱的年份是 {'、'.join(lost)} 年。1999 年亏 {nm(-y['1999']['after'], 0)}%，紧接着 2000 到 2002 年三年共赚 {nm(sum(y[k]['after'] for k in ('2000', '2001', '2002')), 0)}%；2021 年是全部年份里最好的一年，赚 {nm(y['2021']['after'], 0)}%。等得起 1999 年的人才拿得到 2000 年。2013 年论文发表以后，平均每年从 {nm(K['after_publication']['before'], 1)}% 降到 {nm(K['after_publication']['after'], 1)}%；再去掉 2021 年只剩 {nm(N21['since_2013_07']['mean'], 1)}%，和它的误差一样大，分不清是不是零。",
        legend=False,
        y="一年的收益（%）",
    )
    rows = [
        [
            n,
            nm(v["sharpe"]),
            pc(v["at10"] / 100),
            pc(v["maxdd10"] / 100, 0),
            pc(v["worst_months10"] / 100),
        ]  # fmt: skip
        for n, v in (
            ("大盘", M),
            ("盈利因子", F),
            ("盈利因子，扣掉大盘", A),
            ("同上，去掉 2000–2002", NO["at10"]),
        )
    ]
    t1 = table(
        "同样 10% 波动下放在一起比",
        ["", "夏普比率", "平均一年", "最大回撤", "大盘最差一成月份的平均"],
        rows,
        "1993 年 1 月到 2025 年 7 月，高出现金，没扣成本，调整用整段的波动。夏普比率是平均收益除以波动，越高越划算。最大回撤按月末算。对手：美股整个大盘；同样的日子：1993 年 1 月到 2025 年 7 月；同样的成本：几行都没扣；同样的现金利息：大盘扣掉了短期利率，盈利因子不占本金；同样的波动：几行都放到一年 10%；为什么拿它来比：底仓现在拿的股票就是大盘，要问的是换掉它值不值。盈利因子买不到现成的，它的数不能当成能赚到的钱；能买的基金怎么比，见后面那次检验。"
        + SWIPE,
        f"扣掉大盘后，它的夏普比率（{nm(A['sharpe'])}）比大盘（{nm(M['sharpe'])}）高一点，但最大回撤也更深：从 1998 年底跌到 2000 年 2 月，2001 年 7 月才补回来。最后一行把前后两段接在一起，回撤也就跟着接长了。它不是保险，是另一种会亏很久的风险。",
    )
    fr = [
        [
            f"{r['peak'][:7]} 到 {r['trough'][:7]}",
            pc(r["market"] / 100),
            pc(r["factor"] / 100),
            pc(r["after"] / 100),
            pc(r["back_market"] / 100),
            pc(r["back_after"] / 100),
        ]
        for r in R["falls"]
    ]
    up = sum(r["factor"] > 0 for r in R["falls"])
    up2 = sum(r["after"] > 0 for r in R["falls"])
    t2 = table(
        f"大盘跌 15% 以上的 {len(fr)} 次：原来的收益 {up} 次赚钱，扣掉大盘 {up2} 次",
        ["大盘从高点到低点", "大盘", "盈利因子", "扣掉大盘", "回升时大盘", "回升时扣掉大盘"],
        fr,
        "按每天的数据，从最高点到最低点；后两列是从低点到大盘回到原来的高度。扣掉大盘的一列是每天相加。" + SWIPE,
        "2000 到 2002 年那次远远超过其他几次。2018 年底和 2020 年春天那两次，扣掉大盘是亏的；1998 年和 2025 年跌得同样快，却是赚的。所以不能指望它在急跌里一定管用。每次的长短不同，不能把各行直接平均。",
    )
    return "<h2 id='s6'>6. 不同时期</h2>" + t1 + c1 + c2 + t2


def others():
    o = R["other"]
    names = {
        "stocks": "大盘（1993 年起）",
        "IEF": "7–10 年国债（2002 年起）",
        "TLT": "20 年以上国债（2002 年起）",
        "dollar": "美元（2006 年起）",
        "GLD": "黄金（2004 年起）",
        "GSG": "商品（2006 年起）",
    }
    t = table(
        "盈利因子和别的资产，同一个月里",
        ["", "相关", "扣掉大盘后的相关", "大盘最差月份里的相关", "那些月份它自己的平均"],
        [
            [
                n,
                sg(o[k]["factor"]),
                sg(o[k]["after"]),
                sg(o[k]["factor_in_worst"]),
                pc(o[k]["other_in_worst"] / 100),
            ]
            for k, n in names.items()
        ],
        "相关系数：1 是完全同步，−1 是完全相反，0 是没有关系。最差月份是大盘最差的一成，"
        + f"{o['stocks']['n_worst']} 个月，晚开始的资产只有 {o['GLD']['n_worst']} 到 {o['IEF']['n_worst']} 个月。最后一列是那一行的资产自己的平均收益。"
        + SWIPE,
        f"看全部月份，除了大盘，没有一样的相关超过 0.2。它不是债券，也不是黄金的替身。和其他选股办法比，它最像“大公司减小公司”（和小公司因子的相关是 {sg(R['factor_corr']['SMB'])}）：被卖空的一边动起来像小公司。大公司基金拿不到多少，这应该是一个原因。",
    )
    ff = R["fund_falls"]
    lab = [f"{r['peak'][:4]}<br>{int(r['peak'][5:7])} 月" for r in ff]
    fig = go.Figure()
    for key, label, color in (
        ("SPY_beta", "同样风险的标普 500", GREY),
        ("QUAL", "高盈利 QUAL", BLUE),
        ("USMV", "低波动 USMV", ORANGE),
    ):
        fig.add_trace(
            go.Bar(
                x=lab,
                y=[r[key] for r in ff],
                name=label,
                marker_color=color,
                customdata=[[r["peak"], r["trough"]] for r in ff],
                hovertemplate="%{customdata[0]} 到 %{customdata[1]}<br>%{y:.1f}%<extra>"
                + label
                + "</extra>",
            )
        )
    better = sum(r["QUAL"] > r["SPY_beta"] for r in ff)
    c1 = chart(
        "六次大跌里，QUAL 和同样风险的大盘几乎一样深",
        fig,
        "标普 500 基金从高点跌 10% 以上的每一次，从高点那天到低点那天，含分红。横轴是开始下跌的年月。“同样风险”是按 QUAL 平均跟大盘动多少，配同样多的标普 500 加现金。",
        f"六次里 {better} 次 QUAL 跌得少一些，{len(ff) - better} 次跌得更多；2022 年利率大涨，它多跌 {nm(FALL['2022']['SPY_beta'] - FALL['2022']['QUAL'], 1)} 个百分点。低波动基金多数时候跌得明显少，看起来主要因为它平时就只有大盘七成的涨跌；2020 年连它也没躲开。",
        height=360,
        y="从高点到低点（%）",
    )
    bw = R["book_worst"]
    fig = go.Figure()
    for key, label, color in (
        ("SPY", "同样风险的标普 500", GREY),
        ("QUAL", "高盈利 QUAL", BLUE),
        ("IEF", "7–10 年国债", ORANGE),
    ):
        fig.add_trace(
            go.Bar(
                x=[r["month"] for r in bw],
                y=[r[key] for r in bw],
                name=label,
                marker_color=color,
                customdata=[r["book"] for r in bw],
                hovertemplate="%{x}：%{y:.1f}%<br>旧底仓 %{customdata:.1f}%<extra>"
                + label
                + "</extra>",
            )
        )
    fig.update_xaxes(type="category", tickangle=-60)
    n_ief = sum(r["IEF"] < 0 for r in bw)
    c2 = chart(
        "底仓最难受的月份，多半是国债在跌，换一只股票基金帮不上忙",
        fig,
        f"旧底仓 2014 年以后最差的 {len(bw)} 个月，从左到右由重到轻。旧底仓大部分是短期国债、保值国债和公司债，标普 500 基金平均只占 {nm(B['SPY_mean_2014'], 1)}%（2014 年以后；从头算是 {nm(B['SPY_mean'], 1)}%）。都高出现金，没扣换仓成本。",
        f"{len(bw)} 个月里 {n_ief} 个月国债是跌的。QUAL 平均一个月跌 {nm(-SOFT['QUAL'], 1)}%，同样风险的标普 500 跌 {nm(-SOFT['SPY_same_beta'], 1)}%，好坏各一半。股票和国债一起跌的 {SOFT['both_fell_months']} 个月里，QUAL 只有 {SOFT['both_fell_share_QUAL_better']:.0%} 的时候比大盘好。它没有改变底仓害怕的东西。",
        height=360,
        y="当月收益（%）",
    )
    return "<h2 id='s7'>7. 和别的东西的关系</h2>" + t + c1 + c2


def look():
    y = L_YEAR
    best = max(y, key=y.get)
    fig = go.Figure(
        go.Bar(
            x=[f"’{k[2:]}" for k in y],
            y=list(y.values()),
            marker_color=[BLUE if v >= 0 else ORANGE for v in y.values()],
            text=[sg(v, 1) for v in y.values()],
            textposition="outside",
            cliponaxis=False,
            customdata=[look_without(k) for k in y],
            hovertemplate="%{x}：%{y:.1f} 个百分点<br>去掉这一年，平均每年 %{customdata:.1f}<extra></extra>",
        )
    )
    fig.update_xaxes(type="category", tickangle=0)
    fig.update_yaxes(range=[-4, 5])
    c = chart(
        f"有四年多赚、四年少赚，平均的那一点全靠 {best} 年",
        fig,
        "横轴是年份，’14 是 2014 年，只有 8 到 12 月。QUAL 每年比同样风险的标普 500 多赚多少（每月的差额相加），原来的波动，没扣买卖成本，基金年费已经在价格里。",
        f"{best} 年一年就多 {nm(y[best], 1)} 个百分点，比八年加起来的 {nm(sum(y.values()), 1)} 个还多。去掉它，平均每年是 {sg(look_without(best), 1)}；去掉别的任何一年，平均都还是正的，但最高也只有 {nm(max(look_without(k) for k in y), 1)}，和误差差不多大。",
        height=300,
        legend=False,
        y="多赚（百分点）",
    )
    return (
        "<h2 id='s8'>8. 只看一次的检验：QUAL 到底有没有多赚</h2>"
        "<p><b>问的是什么。</b>看数据以前就写好，只做一次：每个月底用过去 252 个交易日算出 QUAL 跟着标普 500 动多少，下个月就拿它和同样风险的标普 500（加现金）比，看平均多赚多少。只看到 2021 年 12 月，2022 年以后的平均没有算。</p>"
        f"<p><b>答案。</b>{L['n']} 个月，2014 年 8 月到 2021 年 12 月，平均每年多 {nm(100 * L['mean_year'], 2)} 个百分点。这个差额自己的波动是一年 {nm(100 * L['vol_year'], 1)}%，所以平均数的误差有 {nm(L_SE, 2)}：平均只有误差的 {nm(L['t'], 1)} 倍（t 值），一般要到 2 倍才算看得清。</p>"
        f"<p><b>跌的时候呢。</b>标普 500 最差的 {L['months_in_spy_worst_tenth']} 个月，它平均每月还少赚 {nm(-100 * L['mean_in_spy_worst_tenth'], 2)} 个百分点，没有更抗跌。差额累计起来，最深回落过 {nm(-100 * L['largest_fall'], 1)}%。</p>"
        + c
        + f"<p><b>这意味着什么。</b>它没有证明这个想法，也没有证明 QUAL 一定不多赚：真有一年 {nm(P['a_year'], 1)} 到 {nm(P['a_year_after_market'], 1)} 个百分点，七年多的数据也看不出来。事先写好的读法是：平均为正但不到误差的 1 倍，什么都不支持。建议不变。</p>"
    )


def data():
    c, g = R["coverage"], R["coverage_factor"]
    return (
        "<h2 id='s9'>9. 数据从哪来、哪里有问题</h2><ul>"
        f"<li><b>盈利因子、大盘、现金：</b>达特茅斯学院 Kenneth French 教授的公开数据库，1993 年 1 月到 2025 年 7 月，{g['months']} 个月、{g['days']:,} 个交易日，没有缺失。每天的数连乘成月，和它自己的月数据最多差 {nm(R['daily_adds_to_monthly'])} 个百分点。更早的年份留给以后的检验，没有打开。</li>"
        f"<li><b>基金：</b>雅虎财经的每日价格，含分红。QUAL 从 {c['QUAL']['first']} 起，{c['QUAL']['days']:,} 天，没有缺失；标普 500 基金从 1993 年起。它和 French 的大盘每月相关 {nm(R['spy_vs_factor_market_month'], 3)}，两家数据对得上。所有数据到 2025 年 9 月 30 日为止。</li>"
        "<li><b>宏观数据：</b>物价、政策利率、国债收益率、美元来自圣路易斯联储的公开数据库（FRED）。</li>"
        "<li><b>赚钱的和不赚钱的两边没有分开：</b>数据只给两边相减的一个数，而且一半是小公司。所以“大公司里、只买不卖空，还剩多少”没法直接算，只能通过基金间接看。这份分开的数据是免费的，手里还没有。</li>"
        "<li><b>没有估值：</b>看不出好公司现在贵不贵。只知道 QUAL 略微偏向贵的公司（和便宜公司因子的关系是 "
        + nm(Q["coef"]["HML"])
        + "）。</li>"
        "<li><b>因子的数没扣成本：</b>卖空不赚钱的小公司很贵，真实能拿到的会少。</li>"
        "<li><b>基金的历史短：</b>12 年，没有经历过 2000 年和 2008 年。</li></ul>"
    )


def ideas():
    return (
        "<h2 id='s10'>10. 能衍生的想法</h2><p>都没有检验过，是看了上面的结果以后才想到的。</p><ol>"
        "<li><b>小公司里换一只有盈利门槛的基金。</b>多付的钱主要在不赚钱的小公司里。标普小盘 600 指数要求公司先有利润才能进，罗素 2000 不要求；两只基金都能买，不用卖空，手里也有价格（指数的规则还要核对原文）。谁付钱：买亏钱小公司当彩票的人。推翻它的结果：两只基金的差距，跟着盈利因子动得不比 QUAL 多。</li>"
        "<li><b>把大公司单独拿出来看。</b>下载分大小、分盈利的公开数据，看大公司里赚钱的那一边，比同样风险的大盘到底多赚多少，能看到 1993 年，不受基金年头短的限制。谁付钱：买亏钱大公司的人。推翻它的结果：去掉 2000 到 2002 年就没有了。</li></ol>"
        "<p class='kind'>日用品和低波动基金含的盈利因子更多，但它们首先是涨跌比大盘小的股票，那是另一个已经试过、检验不达标的想法，这里不再提。</p>"
    )


def unknown():
    return (
        "<h2 id='s11'>11. 还不知道的</h2><ul>"
        "<li>QUAL 长期到底能不能多赚一点。七年多太短，看不出一年半个百分点的差别；而且它和大盘不同的部分有八成多说不清，就算以后多赚了，也不能都算是“高盈利”给的。</li>"
        "<li>大公司里只买不卖空，长期能剩下多少。要等分开的数据。</li>"
        "<li>好公司现在是不是已经太贵。手里没有估值。</li>"
        "<li>指数换规则的准确日期和现在的名单，没有核对原文。</li>"
        "<li>2022 年 QUAL 多跌的那 3 个百分点，是利率还是个别大公司造成的。没有个股数据，分不出来。</li></ul>"
    )


def main():
    parts = [conclusion(), what(), fund(), dist(), macro(), eras(), others(), look(), data(), ideas(), unknown()]  # fmt: skip
    heads = [
        "先看结论",
        "这是什么东西",
        "基金里到底有多少“高盈利”",
        "分布",
        "和宏观的关系",
        "不同时期",
        "和别的东西的关系",
        "只看一次的检验",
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
        ".ph{display:none}.math{overflow-x:auto;margin:10px 0}.tw{overflow-x:auto;-webkit-overflow-scrolling:touch}.how{color:#57606a}.box li{margin:7px 0}.toc a{white-space:nowrap}"
        "@media (max-width:760px){.ph{display:inline}.tw table{display:table;width:max-content;max-width:none}.tw td,.tw th{max-width:11em}}"
    )
    html = (
        page_head("IDEA-115 高盈利公司 · 数据探索", plotly_script(), css)
        + "<h1>把大盘换成赚钱多的公司，能多赚、少跌吗（IDEA-115 高盈利公司）· 数据探索</h1>"
        + "<p class='kind'>2026-12-24 · 盈利因子 1993 年 1 月到 2025 年 7 月 · 高盈利公司基金 QUAL 2013 年 7 月到 2025 年 9 月</p>"
        + parts[0]
        + toc
        + "".join(parts[1:])
        + "</body></html>"
    )
    OUT.write_text(html + "\n")
    print(OUT.name, f"{OUT.stat().st_size / 1e6:.1f} MB", _n)


if __name__ == "__main__":
    main()

"""The Chinese exploration page of IDEA-114 (G290, 2026-12-24), from results.json (survey.py) and p7_detail.json (run_looks.py).

Nothing is computed here but rounding, sums of saved numbers and the normal curve. No growth curve: the momentum factor alone has
no model id. Run: PYTHONPATH=. python knowledge/studies/2026-12-23_eda_month-end-chasing/build_page.py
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
OUT = HERE / "2026-12-24_IDEA-114_追涨看不看月末_数据探索.html"
R = json.loads((HERE / "results.json").read_text())
D = json.loads((HERE / "p7_detail.json").read_text())
ONE, TWO = D["P7-1"], D["P7-2"]
P = R["post_hoc"]
M = P["macro"]["states"]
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
E, MID, D1, DIP = ONE["end"], ONE["mid"], ONE["diff"], ONE["k15_16"]
BC, BB, D2 = TWO["completed"], TWO["running"], TWO["diff"]
ERA = P["eras"]
ALL = ERA["1963-2000"]
CR, CO = M["credit_widest"], M["credit_other"]


def conclusion():
    return (
        "<h2 id='s1'>1. 先看结论</h2><div class='box'><ul>"
        "<li><b>问的是什么：</b>过去一年涨得多的股票（赢家）常常接着涨，这叫动量。这里猜的原因是：基金客户看着月报追涨，赢家赢了一整个月，月报一出来钱就搬过去，下个月把赢家再推高一截。付钱的是晚来的客户，赚钱的是早就拿着赢家的人。如果猜对了，“上个整月谁赢”应该最管用，而且在每月最后一天看最准。</li>"
        f"<li><b>月末看，并没有更准。</b>过去 21 个交易日每多赚 1%，之后 21 个交易日平均多赚 {nm(E['b'])}%（每月最后一天看）和 {nm(MID['b'])}%（月中看）。只差 {nm(D1['b'])}%，而这个差本身的误差有 {nm(D1['se'])}%，等于没有差别（1963–2000 年，美国个股，没扣成本）。</li>"
        f"<li><b>管用的是这个月到今天，不是上个整月。</b>站在月中往月底看：这个月到今天多赚 1%，剩下的日子平均多赚 {nm(BB['b'])}%；上个整月多赚 1%，剩下的日子平均是 {sg(BC['b'])}%，和零分不清。两者的差距是误差的 {nm(-D2['t'], 1)} 倍，方向和猜想相反。</li>"
        "<li><b>建议关闭这张卡。</b>看数据之前写好的规则是：只要“这个月到今天”明显比“上个整月”管用，就关闭。有一环没有查到：手里没有基金的资金流数据，所以客户的钱到底有没有在月报之后搬家，仍然不知道。</li>"
        "<li><b>对底仓意味着什么：</b>什么都不用改。以前在 2001 年以后的基金里看到过：“赢家最近一个月赚了钱，才做动量”这个开关，在月末看最准。这次换了一批没看过的年份，没有得到支持，所以“只在月末看”不能写进任何规则。这也不等于证明了当初只是运气。</li></ul></div>"
        "<p class='kind'>这一页是数据探索，不是回测：没有任何一条交易规则，动量因子本身也买不到。1963–2000 年这段数据，对这个问题已经用掉了。</p>"
    )


def what():
    x = P["example"]
    return (
        "<h2 id='s2'>2. 这是什么东西</h2>"
        "<p><b>动量因子</b>：每天买进过去一年涨得多的美国股票（赢家），同时卖空涨得少的（输家），两边金额一样大。排名时最近一个月的涨跌不算在内。赢家比输家多涨，它就赚；大盘一起涨跌，大致互相抵消，但抵得并不干净。"
        "它不占本金，所以下面的收益都不用再减现金利率；也都没有扣交易成本。</p>"
        "<p><b>谁在这个市场里：</b>赢家一边常有追涨的基金和它们的客户，输家一边有被赎回、只好卖股票的基金。开放式基金在 1980 年只持有美国股票的 4.6%，到 2000 年持有 24.4%（French 2008 年的论文）。"
        "所以如果真是基金客户在付钱，后来的年份应该更明显。</p>"
        f"<p><b>一个真实的例子：2000 年 11 月 15 日。</b>这天离月底还有 {x['k']} 个交易日，是“月中”。往回数 21 个交易日，从 10 月 18 日算起，动量因子一共亏 {nm(-100 * x['past21'], 1)}%。可是这 21 天里只有 {x['sessions_running']} 天属于 11 月，另外 {x['sessions_before']} 天属于 10 月：</p>"
        f"<ul><li>已经结束的 10 月，整月亏 {nm(-100 * x['completed'], 1)}%。看月报的人只知道这个数。</li><li>还没结束的 11 月，到这天为止赚 {nm(100 * x['running'], 1)}%。</li></ul>"
        "<p>两个数方向相反。追月报的人该离开赢家，看最近几天的人该留下。<b>这一页要分清的就是：接下来跟着哪一个走。</b></p>"
        "<p><b>“月末看”和“月中看”：</b>月末看，是站在每月最后一个交易日；月中看，是站在离月底还有 8 到 12 个交易日的那五天。都是往回数 21 个交易日，再往后数 21 个，看后面跟不跟着前面走。</p>"
        "<p><b>全页的单位“跟随度”：</b>过去多赚 1%，之后平均多赚百分之几。0 是没有关系，0.10 是多赚 0.10%，负数是反着走。<b>“误差”</b>（统计上叫标准误）是这个数本身有多不稳：数字不到误差的两倍，一般就不能说它和零有分别。</p>"
    )


def looks():
    cv = ONE["curve"]
    ks = [r["k"] for r in cv]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=ks + ks[::-1],
            y=[r["b"] + r["se"] for r in cv] + [r["b"] - r["se"] for r in cv][::-1],
            fill="toself",
            fillcolor="rgba(11,127,163,0.13)",
            line=dict(width=0),
            hoverinfo="skip",
            name="上下一个误差",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=ks,
            y=[r["b"] for r in cv],
            mode="lines+markers",
            name="数据里看到的",
            line=dict(color=BLUE, width=2),
            marker=dict(size=6),
            customdata=[[sg(r["t"]), r["n"]] for r in cv],
            hovertemplate="还剩 %{x} 天：%{y:.3f}<br>是误差的 %{customdata[0]} 倍，%{customdata[1]} 个月<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=ks,
            y=[r["predicted_share"] * E["b"] for r in cv],
            mode="lines",
            name="“看月报追涨”该有的样子",
            line=dict(color=ORANGE, width=2, dash="dash"),
            hovertemplate="还剩 %{x} 天：该有 %{y:.3f}<extra></extra>",
        )
    )
    fig.update_xaxes(autorange="reversed", dtick=4)
    c1 = chart(
        "一个月里哪天看都差不多，月末那天并不突出",
        fig,
        "横轴从左到右是一个月从头走到尾，0 是月末最后一天。纵轴是跟随度，前后各 21 个交易日。紫红色虚线按想法画，高度用月末那天的数。",
        f"虚线是个碗：月初和月末高，月中只剩一半，离月末 15、16 天约六成。数据里看不出碗：后面三分之二个月都在 0.01 到 0.06 之间，月初那几天在零附近或以下。离月末 15、16 天合起来是 {sg(DIP['b'], 3)}，想法要求它在零以上。不过每一天的误差都有 0.05 到 0.11，比碗的深浅还大，单凭这张图还不能说碗一定不存在。分出高下的是下一张图。",
        x="这个月还剩几个交易日",
        y="跟随度",
    )
    c2 = chart(
        "站在月中看月底：跟的是这个月到今天，不是上个整月",
        bars(
            ["上个整月<br>（月报上的数）", "这个月到今天"],
            [BC["b"], BB["b"]],
            [BC["se"], BB["se"]],
            [ORANGE, BLUE],
            [sg(BC["b"]), sg(BB["b"])],
            [f"{sg(v['b'], 3)}，是误差的 {sg(v['t'], 1)} 倍" for v in (BC, BB)],
        ),
        f"每个月离月底还有 8 到 12 个交易日的那五天，看之后到月底的收益跟着谁。一共 {D2['n']:,} 天，来自 455 个月。上下线段是一个误差。",
        f"想法要求左边比右边高。结果反过来，差 {nm(-D2['b'])}，是误差的 {nm(-D2['t'], 1)} 倍。这不算很强，但事先写好的线是 1.65 倍，已经过了，结论就由这一条决定。左边接近零，也可能是因为看月报的钱在月初几天就搬完了；但那样解释不了右边为什么高。",
        height=300,
        legend=False,
        y="跟随度",
    )
    cut = [
        ("全部<br>月份", ONE["diff"]),
        ("1963–<br>1981", ONE["early"]["diff"]),
        ("1982–<br>2000", ONE["late"]["diff"]),
        ("去掉<br>季末月", ONE["no_quarter_ends"]["diff"]),
        ("去掉年末<br>年初*", ONE["no_year_turn"]["diff"]),
        ("空出<br>一天", ONE["skip_first"]["diff"]),
    ]
    c3 = chart(
        "六种取法里，月末都没有明显好过月中",
        bars(
            [a for a, _ in cut],
            [v["b"] for _, v in cut],
            [v["se"] for _, v in cut],
            [BLUE] + [GREY] * 5,
            [sg(v["b"]) for _, v in cut],
            [f"{sg(v['b'], 3)}，是误差的 {sg(v['t'], 1)} 倍" for _, v in cut],
        ),
        "柱子是“月末看的跟随度”减“月中看的跟随度”，正数支持想法。线段是一个误差。*去掉的是 11 月、12 月和 1 月。“空出一天”是第二天的收益不算，因为看完收盘最早第二天才能买。",
        f"每根柱子都比自己的误差短，没有一根能和零分清。去掉 3、6、9、12 月，或者去掉年末年初，差距还变成负的。1982 年以后基金变大，差距确实高一点，但前后两段只差误差的 {nm(ONE['late_minus_early']['t'], 1)} 倍，说明不了什么。",
        legend=False,
        y="月末减月中（跟随度）",
    )
    st, pay = ONE["stretches"], ONE["pay_by_stretch"]
    nm4 = {
        "first4": "头四天",
        "middle": "中间",
        "k9_to_4": "离月末<br>9 到 4 天",
        "last4": "最后四天",
    }
    c4 = chart(
        "从月末看，能延续的那一点都在头四天",
        bars(
            list(nm4.values()),
            [st[k]["b"] for k in nm4],
            [st[k]["se"] for k in nm4],
            [BLUE] + [GREY] * 3,
            [sg(st[k]["b"], 3) for k in nm4],
            [
                f"{sg(st[k]['b'], 3)}，是误差的 {sg(st[k]['t'], 1)} 倍<br>平均每天赚 {pay[k] * 1e4:.1f} 个基点"
                for k in nm4
            ],
        ),
        f"把月末看的 {nm(E['b'], 3)} 拆到下个月的四段日子里，加起来就是它（还有不到 0.002 落在再下一个月）。鼠标停上去能看到每一段平均每天赚多少，1 个基点是 0.01%。",
        f"头四天 {sg(st['first4']['b'], 3)}，后面三段合起来是负的。两种说法都能解释它：看了月报的人马上搬钱，会集中在头几天；上个月最后几天的走势还没走完，也会这样。所以这张图分不出谁对，它也只是同一次检验里的细分，不能单独当成一个发现。",
        legend=False,
        height=300,
        y="跟随度的一份",
    )
    f = (
        "<p><b>那条虚线怎么来的。</b>假设下个月每一天都只回应上个整月，力量平均分到每一天。还剩 <i>k</i> 天的时候，过去 21 天里有 <i>k</i> 天属于上个整月，未来 21 天里也有 <i>k</i> 天在回应它，其余的配成另一对：</p>"
        "<div class='math'><math xmlns='http://www.w3.org/1998/Math/MathML' display='block'><semantics><mrow><mi>b</mi><mo stretchy='false'>(</mo><mi>k</mi><mo stretchy='false'>)</mo><mo>=</mo><mi>b</mi><mo>·</mo>"
        "<mfrac><mrow><msup><mi>k</mi><mn>2</mn></msup><mo>+</mo><msup><mrow><mo>(</mo><mn>21</mn><mo>−</mo><mi>k</mi><mo>)</mo></mrow><mn>2</mn></msup></mrow><msup><mn>21</mn><mn>2</mn></msup></mfrac></mrow>"
        "<annotation encoding='application/x-tex'>b(k)=b\\cdot\\frac{k^2+(21-k)^2}{21^2}</annotation></semantics></math></div>"
        "<p class='kind'><b>符号说明：</b><i>b(k)</i> 是还剩 <i>k</i> 个交易日时看到的跟随度；<i>b</i> 是月末那天的跟随度；21 是一个月的交易日数。例如 <i>k=10</i>，得 <i>221/441</i>，约一半。</p>"
    )
    return "<h2 id='s3'>3. 月末看和月中看，差在哪</h2>" + c1 + f + c2 + c3 + c4


def dist():
    v = np.array(P["monthly"]["values"]) * 100
    mean, sd = v.mean(), v.std(ddof=1)
    edges = np.arange(-12, 16.1, 1.0)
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
    far = int((np.abs(v - mean) > 3 * sd).sum())
    c = chart(
        "多数月份赚一点，两头比正态分布更远",
        fig,
        "每根柱子宽 1 个百分点。已经放大缩小到一年 10% 的波动；倍数用整段 1963–2000 年算出来，只为了好比较。",
        f"{len(v)} 个月里 {ALL['negative_months']:.0%} 是亏的，平均每月赚 {nm(mean)}%。离平均超过 {3 * sd:.1f} 个百分点（三个标准差）的有 {far} 个月，正态分布只该有 1 个左右。左右两边差不多厚（偏度 {sg(ALL['skew'], 1)}），变动最大的五个月里有四个是赚的。",
        x="一个月的收益（%）",
        y="月数",
    )
    w, b = P["monthly"]["worst"], P["monthly"]["best"]
    dw, db = P["daily"]["worst"], P["daily"]["best"]
    s = P["daily"]["sd"]

    def cell(d, i, k=1):
        a, x = list(d.items())[i]
        return f"{a}　{pc(x, k)}"

    t = table(
        "最好和最差的月份、日子",
        ["名次", "最差的月", "最好的月", "最差的日", "最好的日"],
        [[i + 1, cell(w, i), cell(b, i), cell(dw, i), cell(db, i)] for i in range(6)],
        "月份是 10% 波动下的收益；日子是因子原来的收益，没有放大缩小。" + SWIPE,
        f"最差的月是 1975 年 1 月。常见的解释是：股市刚从大熊市里反弹，跌得最惨的股票涨得最猛，卖空它们的一边大亏（这一页没有核对）。最差的六天里，三天在 2000 年 3、4 月网络股见顶的时候，两天在 1987 年 10 月股灾。平常一天的波动是 {100 * s:.2f}%，2000 年 4 月 12 日一天亏掉它的 {-list(dw.values())[0] / s:.0f} 倍。",
    )
    return "<h2 id='s4'>4. 分布</h2>" + c + t


def macro():
    names = [
        ("recession", "经济衰退", 0),
        ("expansion", "经济扩张", 0),
        ("cpi_below_3", "通胀低于 3%", 1),
        ("cpi_3_to_6", "通胀 3% 到 6%", 1),
        ("cpi_6_up", "通胀 6% 以上", 1),
        ("fed_easing", "半年里降息 0.5 以上", 0),
        ("fed_quiet", "政策利率没怎么动", 0),
        ("fed_hiking", "半年里加息 0.5 以上", 0),
        ("real_below_0", "实际利率低于 0", 1),
        ("real_0_to_3", "实际利率 0 到 3%", 1),
        ("real_3_up", "实际利率 3% 以上", 1),
        ("credit_widest", "信用利差扩得最多", 0),
        ("credit_other", "其余月份", 0),
    ]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=[f"{b}（{M[a]['n']}）" for a, b, _ in names],
            x=[100 * M[a]["mean"] for a, _, _ in names],
            orientation="h",
            marker_color=[GREEN if c else BLUE for _, _, c in names],
            error_x=dict(
                type="data",
                array=[100 * M[a]["se"] for a, _, _ in names],
                color="#555",
                thickness=1.4,
                width=3,
            ),
            customdata=[
                [f"{M[a]['negative']:.0%}", pc(M[a]["worst"]), sg(100 * M[a]["median"])]
                for a, _, _ in names
            ],
            hovertemplate="%{y}<br>平均 %{x:.2f}%，中位数 %{customdata[2]}%<br>亏钱的月份 %{customdata[0]}，最差 %{customdata[1]}<extra></extra>",
        )
    )
    fig.update_yaxes(autorange="reversed")
    c1 = chart(
        "通胀和加息降息几乎不影响它，信用利差扩得最多的月份平均是亏的",
        fig,
        "每根柱子是这类月份里动量因子当月平均赚多少（10% 波动），括号里是月数，线段是一个误差。加息降息的“0.5”是 0.5 个百分点。都是同一个月里的事，不是预测。两种颜色只是把五组分开。",
        f"信用利差扩得最多的 {CR['n']} 个月平均亏 {nm(-100 * CR['mean'])}%，其余月份赚 {nm(100 * CO['mean'])}%。但前者的中位数是 {sg(100 * CR['median'])}%：过半的月份还是赚的，平均数是被少数几次大亏拉下来的，例如 1975 年 1 月。衰退时平均也少赚一些（{nm(100 * M['recession']['mean'])}% 对 {nm(100 * M['expansion']['mean'])}%），但误差有 {nm(100 * M['recession']['se'])}，分不清。也别看得太重：一共比了 13 组，只有这一组突出，而且利差变动和它的相关只有 {sg(P['macro']['correlation']['all']['d_credit_gap'])}，1982 年以后几乎是零。",
        height=470,
        legend=False,
        x="当月平均收益（%）",
    )
    y = P["yearly"]
    fig = go.Figure(
        go.Bar(
            x=[int(k) for k in y],
            y=[100 * v for v in y.values()],
            marker_color=[BLUE if v >= 0 else ORANGE for v in y.values()],
            hovertemplate="%{x} 年：%{y:.1f}%<extra></extra>",
        )
    )
    for _, c in nber_cycles().iterrows():
        a = c["peak"].year + c["peak"].month / 12 - 0.5
        b = c["trough"].year + c["trough"].month / 12 - 0.5
        if a >= 1963 and b <= 2001:
            fig.add_vrect(
                x0=a, x1=b, fillcolor="rgba(120,120,120,0.22)", line_width=0, layer="below"
            )  # fmt: skip
    lost = [k for k, v in y.items() if v < 0]
    deep = min(y, key=y.get)
    c2 = chart(
        f"38 年里只有 {len(lost)} 年亏，亏得最多的是衰退快结束的 1975 年",
        fig,
        "每年的收益，10% 波动，没扣成本。灰带是经济衰退（美国国家经济研究局的定义）。",
        f"{'、'.join(lost)} 这 {len(lost)} 年亏钱，{deep} 年亏 {nm(-100 * y[deep], 1)}%，1987 年只亏 {nm(-100 * y['1987'], 1)}%，图上几乎看不见。赚得最多的是 1973 年，衰退在那年 11 月开始。1975 年的亏损集中在 1 月。常见的解释是熊市见底时输家反弹得更快，卖空的那边吃亏；这一页没有读大盘数据，没有核对。",
        legend=False,
        y="一年的收益（%）",
    )
    return (
        "<h2 id='s5'>5. 和宏观的关系</h2><p><b>几个词：</b>实际利率是政策利率减过去一年的物价涨幅。信用利差这里是评级较低（Baa）的公司债比评级最高（Aaa）的公司债多付的利率，市场越怕违约，它越大。</p>"
        + c1
        + c2
        + "<p class='kind'>谁先动、早几个月，这一页没有查：那要拿宏观数据去对之后的收益，超出了事先写好的范围。</p>"
    )


def eras():
    rows = [
        [
            k.replace("-", "–"),
            v["n"],
            pc(v["mean_a_year"]),
            nm(v["sharpe"]),
            pc(v["largest_fall"]),
            f"{pc(v['worst_month'])}（{v['worst_month_when']}）",
            f"{v['negative_months']:.0%}",
        ]
        for k, v in ERA.items()
    ]
    rows[-1] = [f"<b>{c}</b>" for c in rows[-1]]
    t = table(
        "分年代看动量因子（10% 波动，没扣成本）",
        ["年份", "月数", "平均一年", "夏普比率", "最大回撤", "最差的月", "亏钱的月"],
        rows,
        "夏普比率是平均收益除以波动，越高越划算。最大回撤是从最高点跌到最低点，按月末算。" + SWIPE,
        "四个年代都赚钱，1970 和 1980 年代差一些。1990 年代赚得最多，但最大的回撤也在最后：2000 年 2 月底到 5 月底三个月跌了 17%，年底才补回来。这些数没扣成本。而且动量到 1993 年才被写成论文，这几十年大半在大家知道它之前，以后未必这么好。",
    )
    v = P["volatility_by_year"]
    fig = go.Figure(
        go.Bar(
            x=[int(k) for k in v],
            y=[100 * a for a in v.values()],
            marker_color=BLUE,
            hovertemplate="%{x} 年：%{y:.1f}%<extra></extra>",
        )
    )
    w, c = ONE["by_volatility"]["wild"], ONE["by_volatility"]["calm"]
    c1 = chart(
        "它平时很安静，2000 年的波动是平常的三倍",
        fig,
        "因子原来的波动，用每天的收益算，折成一年。没有放大缩小。",
        f"多数年份在 4% 到 10% 之间，2000 年是 {100 * v['2000']:.0f}%。安静和不安静的时候，延续也不一样：最不安静的五分之一月份（{w['n']} 个）从月末看，跟随度是 {sg(w['b'])}，其余 {c['n']} 个月是 {sg(c['b'])}。事先说好这一条只看大小，不下结论。",
        legend=False,
        y="一年的波动（%）",
    )
    m = P["by_calendar_month"]
    c2 = chart(
        "一月是唯一平均亏钱的月份",
        bars(
            list(m),
            [100 * a["mean"] for a in m.values()],
            [100 * a["se"] for a in m.values()],
            [ORANGE if k == "1" else BLUE for k in m],
            [sg(100 * a["mean"], 1) for a in m.values()],
            [
                f"月，平均 {sg(100 * a['mean'])}%，{a['n']} 年里 {round(a['negative'] * a['n'])} 年亏"
                for a in m.values()
            ],
        ),
        "38 年里每个月份的平均收益，10% 波动。线段是一个误差。",
        f"一月平均亏 {nm(-100 * m['1']['mean'], 1)}%，38 年里亏了 {round(m['1']['negative'] * 38)} 年；十二月最好。常见的解释是：年底为了抵税卖掉输家，一月这些股票反弹。所以上面专门试过去掉年末年初，月末仍然没有更准。",
        legend=False,
        x="月份",
        y="当月平均收益（%）",
    )
    return "<h2 id='s6'>6. 不同时期</h2>" + t + c1 + c2


def others():
    q = R["P8"]
    c = P["macro"]["correlation"]
    rows = [
        [n, sg(c["all"][k]), sg(c["early"][k]), sg(c["late"][k])]
        for k, n in {
            "d_bill": "3 个月国库券利率的变动",
            "d_funds_rate": "政策利率的变动",
            "inflation": "过去一年的通胀",
            "real_rate": "实际利率",
            "d_credit_gap": "信用利差的变动",
        }.items()
    ]
    t = table(
        "动量因子和同一个月的利率、通胀、信用：几乎不相关",
        ["同一个月里的", "1963–2000", "1963–1981", "1982–2000"],
        rows,
        "数字是相关系数，1 是完全同步，−1 是完全相反，0 是没有关系。" + SWIPE,
        "最大的也只有 0.15 左右，而且前后两半不一样。它赚不赚钱，和利率、通胀走到哪基本没关系。",
    )
    return (
        "<h2 id='s7'>7. 和别的东西的关系</h2>"
        + t
        + f"<p><b>和自己过去一年比：</b>月末看，“上个月赚没赚”和“过去一年赚没赚”方向相同的占 {q['same_sign']:.0%}。两者毫无关系时也会有 56% 左右，因为 60% 的月份和 {q['year_positive']:.0%} 的年份本来就是赚的。所以“上个月”是一个快得多的状态，不是过去一年的翻版。</p>"
        "<p><b>这里缺了一大块：</b>和股市、国债、美元、商品的相关，以及股市最差的那些月里它怎么样，都没有算。1970–1992 年的美国股市和国债收益率、1972 年以后的汇率、1970–1992 年的商品期货都留给以后的检验，不能打开；剩下头尾两小段年份，事先也没有写进计划。"
        "所以这一页的动量收益没有扣掉大盘的影响，这一点会不会改变结论，不知道。</p>"
    )


def data():
    a = R["P1"]
    return (
        "<h2 id='s8'>8. 数据从哪来、哪里有问题</h2><ul>"
        f"<li><b>动量因子：</b>达特茅斯学院 Kenneth French 教授的公开数据库，每日，1963 年 1 月 2 日到 2000 年 12 月 29 日，{R['sessions']:,} 个交易日，没有缺失，最长空 {a['longest_gap_days']} 天。1968 年只有 {a['sessions_per_year'][0]} 天，因为交易所每周三停市处理积压的单据。</li>"
        "<li><b>它每天重新排队选股，</b>不是月末才换，所以数据本身不会造出一个“月末效应”。</li>"
        "<li><b>它买不到：</b>要卖空很多小股票，没有扣成本，而且要晚几周才公布。它只能用来看一种行为存不存在。</li>"
        "<li><b>赢家和输家分不开：</b>数据只有两边合起来的一个数。基金只能拿赢家，延续如果都在输家那边，基金持有人就拿不到。</li>"
        "<li><b>宏观数据：</b>物价、联邦基金利率、3 个月国库券来自圣路易斯联储的公开数据库（FRED），衰退日期来自美国国家经济研究局。数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪。这里只用两者的差。</li>"
        "<li><b>哪些年份是干净的：</b>1963–2000 年在这个问题上原来没有人看过，现在看过了，不能再用来证明同一件事。1962 年和更早的留着没有打开。2001 年以后和提出这个想法的那批数据重叠，也没有打开。</li>"
        "<li><b>哪些是后加的：</b>两次检验和它们的细分，是看数据之前就写好的。分布、年代、月份和宏观这几节是看完检验以后加的，只是描述。</li></ul>"
    )


def ideas():
    c = ONE["by_volatility"]["calm"]
    return (
        "<h2 id='s9'>9. 能衍生的想法</h2><p>都没有检验过，也都是看了结果以后才想到的，所以要换一批数据来查。</p><ol>"
        "<li><b>只看最近一两周，不看整月。</b>谁付钱：手里有大单、要分好几天才买得完的机构，自己把价格推着走。推翻它的结果：最近十天对后面十天的说明力不比上个月强，或者每周换仓的成本把它吃光。</li>"
        f"<li><b>只在安静的市场里做动量。</b>谁付钱：安静时太早卖掉赢家的人。推翻它的结果：换到欧洲、日本，安静和不安静的差别（这里是 {sg(c['b'])} 对 {sg(ONE['by_volatility']['wild']['b'])}）消失。</li>"
        "<li><b>把赢家和输家拆开看。</b>谁付钱：赢家一边是晚来的追涨者，输家一边是急着赎回的客户。推翻它的结果：延续全在输家那边，只能做多的基金拿不到。</li></ol>"
    )


def unknown():
    return (
        "<h2 id='s10'>10. 还不知道的</h2><ul>"
        "<li>月报出来以后，基金客户的钱到底有没有搬家。这是整个想法的第一环，手里没有每日或每周的资金流，没有查到。如果钱在月初头几天就搬完，这里的两次检验也分不出来；能说的只是，没有看到支持它的证据。</li>"
        "<li>“这个月到今天更管用”是不是前后两半年份都成立。事先没有写进计划，所以没有拆开算。</li>"
        "<li>2001 年以后，那个开关为什么在月末看最准、在离月末 15、16 天看最差。这里没有找到支持，但也不能证明那只是运气：一个是个股，一个是基金，年份也不同。</li>"
        "<li>扣掉大盘的影响以后，结论会不会变。</li>"
        "<li>“这个月到今天”的说明力，能不能盖过换仓的成本。这里没有算成本，也没有算任何交易规则。</li></ul>"
    )


def main():
    parts = [
        conclusion(),
        what(),
        looks(),
        dist(),
        macro(),
        eras(),
        others(),
        data(),
        ideas(),
        unknown(),
    ]
    heads = [
        "先看结论",
        "这是什么东西",
        "月末看和月中看，差在哪",
        "分布",
        "和宏观的关系",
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
        ".ph{display:none}.math{overflow-x:auto;margin:10px 0}.tw{overflow-x:auto;-webkit-overflow-scrolling:touch}.how{color:#57606a}.box li{margin:7px 0}.toc a{white-space:nowrap}"
        "@media (max-width:760px){.ph{display:inline}.tw table{display:table;width:max-content;max-width:none}.tw td,.tw th{max-width:11em}}"
    )
    html = (
        page_head("IDEA-114 追涨看不看月末 · 数据探索", plotly_script(), css)
        + "<h1>追涨的钱，是跟着月报走，还是跟着最近的走势走（IDEA-114）· 数据探索</h1>"
        + "<p class='kind'>2026-12-24 · 美国个股的动量因子 · 1963 年 1 月到 2000 年 12 月</p>"
        + parts[0]
        + toc
        + "".join(parts[1:])
        + "</body></html>"
    )
    OUT.write_text(html + "\n")
    print(OUT.name, f"{OUT.stat().st_size / 1e6:.1f} MB", _n)


if __name__ == "__main__":
    main()

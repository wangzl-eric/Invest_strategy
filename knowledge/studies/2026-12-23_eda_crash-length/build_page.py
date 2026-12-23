"""The Chinese exploration page of IDEA-009 from crash_length.json: nothing is computed here but sums for the text.

2026-12-23: session explore-idea009 (goal G279).
Usage (repo root): python knowledge/studies/2026-12-23_eda_crash-length/build_page.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.page_look import FONT, INK, LINK, LOOKS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / "2026-12-23_IDEA-009_跌多久与保护_数据探索.html"
BLUE, ORANGE, GREEN, AMBER, GREY = "#257de0", "#f47230", "#00b894", "#f2a600", "#8c959f"
KIND = {"fast": ("短跌", ORANGE), "middle": ("中等", AMBER), "slow": ("长跌", BLUE)}
NAMES = {
    "slow": "慢趋势组合",
    "faster": "较快趋势组合",
    "breakout": "突破趋势组合",
    "USD": "美元指数",
    "GLD": "黄金",
    "IEF": "7–10 年国债",
    "TLT": "20 年以上国债",
    "SHY": "1–3 年国债",
    "SPY": "标普 500",
}
_fig, _tab, _toc = [0], [0], []

CSS = f"""
body{{font-family:{FONT};color:{INK};background:#fff;margin:0 auto;max-width:920px;padding:0 14px 60px;line-height:1.7;font-size:15.5px}}
.band{{background:{LOOKS['explore'].ground};color:{LOOKS['explore'].words};margin:0 -14px 14px;padding:16px 18px}}
.band h1{{font-size:23px;line-height:1.35;margin:4px 0}}.band p{{margin:2px 0;font-size:13.5px}}
h2{{font-size:19px;border-bottom:1px solid #d0d7de;padding-bottom:4px;margin-top:38px}}h3{{font-size:16px;margin:22px 0 4px}}
.small{{color:#57606a;font-size:13px}}.box{{border-left:4px solid {LOOKS['explore'].sign};padding:4px 16px;background:#f5fafc}}
.box li{{margin:7px 0}}ul{{padding-left:22px}}.wide{{overflow-x:auto;max-width:100%}}a{{color:{LINK}}}
table{{border-collapse:collapse;font-size:13px;margin:4px 0}}th,td{{border:1px solid #d0d7de;padding:4px 7px;vertical-align:top}}
th{{background:#f6f8fa;text-align:left}}.tight td{{white-space:nowrap}}.tight th{{min-width:3.2em}}
.tight td:first-child{{position:sticky;left:0;background:#fff}}.tight th:first-child{{position:sticky;left:0}}td.n{{text-align:right}}
.cap{{font-weight:600;margin:22px 0 4px;font-size:14.5px}}.how,.means{{font-size:14px;margin:4px 0}}.how{{color:#57606a}}
.toc a{{display:inline-block;margin:2px 12px 2px 0;font-size:13.5px}}.plotly-graph-div{{max-width:100%}}
"""

# a legend that wraps on a narrow screen must not sit on the plot
FIT = """<script>
function fitLegends(){document.querySelectorAll('.js-plotly-plot').forEach(function(g){
 var l=g.querySelector('.legend');if(!l)return;
 var b=l.getBoundingClientRect().bottom-g.getBoundingClientRect().top;
 var need=Math.ceil(b)+(g.querySelector('.annotation-text')?28:6),top=g._fullLayout.margin.t;
 if(need>top){var H=g._fullLayout.height+need-top;g.style.height=H+'px';Plotly.relayout(g,{'margin.t':need,height:H}).then(function(){g.style.height=Math.ceil(g.querySelector('.main-svg').getBoundingClientRect().height)+'px';});}});}
window.addEventListener('load',function(){setTimeout(fitLegends,100)});
window.addEventListener('resize',function(){setTimeout(fitLegends,400)});
</script>"""


def h2(title: str) -> str:
    n = len(_toc) + 1
    _toc.append((n, title))
    return f"<h2 id='s{n}'>{title}</h2>"


def table(title, head, rows) -> str:
    _tab[0] += 1
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join(
        "<tr>"
        + "".join(c if str(c).startswith("<td") else f"<td>{c}</td>" for c in r)
        + "</tr>"
        for r in rows
    )
    return (
        f"<p class='cap'>表 {_tab[0]}　{title}</p><div class='wide'><table class='tight'>"
        f"<thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>"
    )


def shade(v, top=35.0) -> str:
    """One cell: blue above zero, red below, deeper for more."""
    if v is None:
        return "<td class='n'>无</td>"
    a = min(abs(v) / top, 1) * 0.55
    rgb = "37,125,224" if v > 0 else "214,60,60"
    return f"<td class='n' style='background:rgba({rgb},{a:.2f})'>{num(v)}</td>"


def num(v, d=1) -> str:
    t = f"{v:+.{d}f}"
    return (t[1:] if not t.strip("+-0.") else t).replace("-", "−")


def chart(title, fig, how, means, height, legend=True, top=20, bottom=36) -> str:
    _fig[0] += 1
    fig.update_layout(
        template="plotly_white",
        font=dict(family=FONT, size=12, color=INK),
        margin=dict(l=8, r=10, t=max(top, 58) if legend else top, b=bottom),
        height=height,
        showlegend=legend,
        hoverlabel=dict(font=dict(family=FONT, size=12)),
        legend=dict(orientation="h", x=0, yref="container", y=0.995, yanchor="top"),
    )
    fig.update_yaxes(automargin=True, zerolinecolor="#a8a8a8")
    fig.update_xaxes(automargin=True, zerolinecolor="#a8a8a8")
    div = fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        config={
            "displayModeBar": False,
            "responsive": True,
            "displaylogo": False,
            "plotlyServerURL": "",
        },
    )
    return (
        f"<p class='cap'>图 {_fig[0]}　{title}</p>{div}<p class='how'><b>怎么看：</b>{how}</p>"
        f"<p class='means'><b>说明什么：</b>{means}</p>"
    )


def two(c) -> str:
    """The name on two lines, so that six of them stand side by side on a phone."""
    return (
        NAMES[c]
        .replace("趋势组合", "<br>趋势")
        .replace("年", "年<br>", 1)
        .replace("元指", "元<br>指")
    )


def short(f) -> str:
    return f["high"][:7]


def conclusion(r) -> str:
    c, a, z = r["claims"], r["outside"], r["second_look"]
    s, u, t = c["slow"], c["USD"], c["IEF"]
    turned = {h[:4]: worth(x) for h, x in z["falls"].items() if x["kind"] == "slow"}
    return h2("先看结论") + (
        "<div class='box'><ul>"
        "<li><b>跟着涨跌走的趋势规则，短跌里不保护，长跌里才赚。</b>2006 年以来标普 500 有九次跌掉一成以上。都放到一年 10% 的波动、减去现金利息来比，"
        f"看过去 12 个月涨跌的“慢趋势组合”，在三个月内跌完的四次平均亏 {-s['fast']:.1f}%，在半年以上的三次平均赚 {s['slow']:.1f}%。"
        f"轮流去掉任何一次，差距都不小于 {s['gap_min']:.1f} 个百分点。</li>"
        "<li><b>三次长跌里有两次，是因为来得及转身；但不是越久赚得越多。</b>"
        f"和“从见顶那天起一动不动”相比，转身在 2007–09 年值 {turned['2007']:.0f} 个百分点，在 2022 年值 {turned['2022']:.0f} 个，在 2015–16 年一点不值："
        f"那次赚钱靠的是见顶以前就在做空的油和农产品。最久的 2007–09 年只赚 {fall(r, '2007')['vol10']['slow']:.1f}%；三到五个月的两次亏得最多，平均 {-s['middle']:.1f}%。</li>"
        f"<li><b>美元也是跌得越久赚得越多，而且比慢趋势更整齐。</b>长跌平均赚 {u['slow']:.1f}%，短跌赚 {u['fast']:.1f}%，九次里八次上涨。"
        "但它不需要等：一开始跌它就涨，拖得久只是多涨些日子。"
        f"代价是大跌以外的日子每年亏 {-a['USD']['outside']:.1f}%，而且这里用的是指数，买不到。</li>"
        f"<li><b>国债看不出长短的规律。</b>7–10 年国债在长跌里平均赚 {t['slow']:.1f}%，在短跌里赚 {t['fast']:.1f}%；"
        f"去掉 2022 年，差距变成 {num(t['gap_max'])} 个百分点，去掉 2007 年变成 {num(t['gap_min'])}。更像是看下跌的原因：2022 年股市是被加息压下来的，国债一起跌。但这样的例子只有一次。</li>"
        "<li><b>建议把这张卡收窄到趋势规则。</b>跌的时候没人知道会跌多久，所以它不能拿来择时，"
        "只能告诉我们：组合里的趋势部分，不能算作半年以内下跌的保护；算半年以上的，也只该算转身那一块。</li></ul></div>"
    )


def fall(r, year) -> dict:
    return next(x for x in r["falls"] if x["high"].startswith(year))


def worth(x) -> float:
    """What changing the positions after the high was worth, in points (daily returns added up)."""
    return x["total"] - x["all_already_held"]


def what(r) -> str:
    f = next(x for x in r["falls"] if x["high"].startswith("2022"))
    g = next(x for x in r["falls"] if x["high"].startswith("2020"))
    b, e = f["books"]["slow"], g["books"]["slow"]
    k = r["assets"]["slow"]["multiple"]
    z, own = r["second_look"]["falls"], r["second_look"]["gap_own_vol10"]["slow"]
    return (
        h2("这是什么东西") + "<p>股票组合跌的时候，另外拿着的、指望它上涨的东西，叫保护。这里比较四类：</p><ul>"
        "<li><b>国债。</b>持有人是银行、养老金和外国央行。经济变差时央行降息，旧国债的固定利息变得更值钱，价格上涨。通胀高时反过来。</li>"
        "<li><b>黄金。</b>没有利息，涨跌主要看实际利率（利率减去通胀预期）和避险买盘。</li>"
        "<li><b>美元。</b>世界上很多人借的是美元，出事时要买回美元还债，所以常在危机里上涨。这里用的是美联储的广义美元指数，"
        "它不是一只基金，买不到，也不含两国利息的差。</li>"
        "<li><b>趋势规则。</b>涨了一段的资产就持有，跌了一段的就做空，18 只基金一起做。持有人是期货基金和用它做保护的机构。"
        "“慢”的看过去 12 个月（不含最近一个月），每 21 个交易日调一次；“较快”的看 8 天到 256 天的几组均线。</li></ul>"
        "<p>趋势规则有一个别的保护没有的毛病：<b>迟到</b>。股市在高点那天，过去一年一定是涨的，所以它手里也拿着股票。"
        "要等下跌拖得够久，把过去一年的涨幅抵掉，它才会转成做空。</p>"
        "<h3>两个真实的例子</h3>"
        f"<p>2020 年 2 月 19 日，股市见顶，慢趋势组合手里的股票占组合的 {e['weight_high'] * k * 100:.0f}%。23 个交易日后标普 500 已经跌了 "
        f"{-g['depth']:.0f}%，它手里还有 {e['weight_low'] * k * 100:.0f}% 的股票，一路没有转，自己亏了 {-g['vol10']['slow']:.1f}%。</p>"
        f"<p>2022 年 1 月 3 日，股市见顶，它手里的股票占 {b['weight_high'] * k * 100:.0f}%。{b['turn_held']} 个交易日后转成做空，而下跌一共走了 "
        f"{f['sessions']} 个交易日。这一次它赚了 {f['vol10']['slow']:.1f}%。</p>"
        "<h3>怎么放在一起比</h3>"
        "<p>1–3 年国债一年只动 1.5%，黄金动 18%，直接比没有意义。所以每一种都乘上一个固定的倍数，变成一年 10% 的波动，再减去现金利息（美元指数本身不含利息，不用减）。"
        "倍数是用 2006 年到 2025 年整段数据算出来的，只为了画图，不是一个能实际执行的做法。"
        f"放到整段一样，不等于每次下跌里都一样：2020 年那 23 天里，慢趋势组合的波动是一年 {z['2020-02-19']['vol_inside']['slow']:.0f}%。如果改成每次下跌里都是 10%，"
        f"长跌减短跌的差距从 {r['claims']['slow']['gap']:.1f} 变成 {own['gap']:.1f} 个百分点，方向不变。</p>"
        "<p>一次下跌的算法：标普 500（含分红）从一年里的最高点跌掉 10% 以上算一次，长度是从高点到最低点的交易日数。"
        "63 天以内（约三个月）叫短跌，127 天以上（约半年）叫长跌，两者之间叫中等。高点和低点都是事后才知道的。</p>"
    )


ORDER = ["slow", "faster", "USD", "GLD", "IEF", "TLT"]


def falls(r) -> str:
    F = [f for f in r["falls"] if f["vol10"]["slow"] is not None]
    fig = make_subplots(
        3,
        2,
        subplot_titles=[NAMES[c] for c in ORDER],
        shared_xaxes=True,
        shared_yaxes=True,
        horizontal_spacing=0.05,
        vertical_spacing=0.08,
    )
    for i, c in enumerate(ORDER):
        for kind, (label, color) in KIND.items():
            use = [f for f in F if f["kind"] == kind]
            fig.add_scatter(
                x=[f["sessions"] for f in use],
                y=[round(f["vol10"][c], 2) for f in use],
                mode="markers+text",
                text=[f["high"][2:4] for f in use],
                textposition="top center",
                textfont=dict(size=10),
                marker=dict(size=10, color=color),
                name=label,
                legendgroup=kind,
                showlegend=i == 0,
                customdata=[[f["high"], f["low"]] for f in use],
                hovertemplate="%{customdata[0]} 到 %{customdata[1]}<br>%{x} 个交易日，%{y:+.1f}%<extra>"
                + NAMES[c]
                + "</extra>",
                row=i // 2 + 1,
                col=i % 2 + 1,
            )
    fig.update_xaxes(
        type="log",
        tickvals=[10, 20, 50, 100, 200, 400],
        range=[math.log10(7), math.log10(480)],
    )
    fig.update_xaxes(title="下跌的交易日数", row=3)
    fig.update_yaxes(range=[-32, 48], ticksuffix="%")
    order = ["slow", "faster", "USD", "GLD", "IEF", "TLT", "SHY"]
    rows = []
    for f in r["falls"]:
        rows.append(
            [
                f["high"],
                f["low"],
                f"<td class='n'>{f['sessions']}</td>",
                KIND[f["kind"]][0],
                f"<td class='n'>{num(f['depth'])}</td>",
                f"<td class='n'>{num(f['depth'] / f['sessions'], 2)}</td>",
                f"<td class='n'>{f['cash']:.1f}</td>",
            ]
            + [shade(f["vol10"][c]) for c in order]
        )
    c = r["claims"]
    loo = go.Figure()
    names = ["faster", "breakout", "slow", "USD", "GLD", "SHY", "IEF", "TLT"]
    for q in names:
        v = c[q]
        loo.add_scatter(
            x=[v["gap_min"], v["gap_max"]],
            y=[NAMES[q]] * 2,
            mode="lines",
            line=dict(color="#a9c9f3", width=9),
            showlegend=False,
            hoverinfo="skip",
        )
    loo.add_scatter(
        x=[round(c[q]["gap"], 2) for q in names],
        y=[NAMES[q] for q in names],
        mode="markers+text",
        text=[num(c[q]["gap"]) for q in names],
        textposition="top center",
        marker=dict(color=INK, size=9),
        customdata=[
            [
                num(c[q]["gap_min"]),
                c[q]["gap_min_without"][:7],
                num(c[q]["gap_max"]),
                c[q]["gap_max_without"][:7],
            ]
            for q in names
        ],
        hovertemplate="%{y}：%{x:+.1f}<br>最低 %{customdata[0]}（去掉 %{customdata[1]}）<br>最高 %{customdata[2]}（去掉 %{customdata[3]}）<extra></extra>",
    )
    loo.add_vline(x=0, line=dict(color=INK, width=1))
    loo.update_yaxes(autorange="reversed")
    loo.update_xaxes(range=[-23, 33], title="长跌平均减短跌平均（百分点）")
    return h2(
        "每一次下跌，一行一行看"
    ) + "<p>1993 年以来有 14 次，其中 2006 年以后的 9 次所有保护都有数据。次数很少，所以逐次列出来，再看去掉任何一次会怎样。</p>" + table(
        "标普 500 的每一次大跌，和同一段日子里各种保护的收益（%，10% 波动，减现金）",
        ["高点", "低点", "交易日", "长短", "跌幅 %", "每天 %", "现金利息 %"] + [NAMES[q] for q in order],
        rows,
    ) + "<p class='small'>“无” = 那时还没有这只基金或这个组合，不拿别的数据来补。标普 500 的跌幅是含分红的原始数，没有调波动。" "现金利息是同一段日子里三个月国库券的收益，2000–2002 年拿现金就有 9.6%。</p>" + chart(
        "慢趋势只在三次长跌里赚，美元越久越高，黄金很弱，国债看不出规律",
        fig,
        "每个点是一次下跌，旁边两位数是年份（2018 年有两次，1 月和 9 月）。越靠右跌得越久（横轴每一格翻倍左右），越靠上赚得越多。",
        "慢趋势组合左边和中间的点都在零以下，右边三个在零以上，但最右边的 2007 年只比零高一点。国债右边的三个点散得很开：2007 年很高，2022 年很低。"
        f"美元和长度的次序相关是 {c['USD']['rank']:.2f}，慢趋势是 {c['slow']['rank']:.2f}，7–10 年国债是 {c['IEF']['rank']:.2f}（1 = 完全按长短排）。",
        760,
        top=80,
    ) + chart(
        "去掉一次下跌，趋势和美元的结论不变，国债的会反过来",
        loo,
        "黑点是九次都算时，长跌平均比短跌平均多赚多少。蓝条是轮流去掉一次后，这个数最低和最高到哪里。蓝条跨过零，就是一次下跌能改掉结论。",
        f"慢趋势最低也有 {num(c['slow']['gap_min'])}，较快趋势 {num(c['faster']['gap_min'])}，美元 {num(c['USD']['gap_min'])}。三种国债都跨过零："
        "去掉 2022 年变正，去掉 2007 年变负。九次下跌不足以给国债下“长短有用”的结论。",
        400,
        legend=False,
        bottom=46,
    )


def delay(r) -> str:
    use, z = [f for f in r["falls"] if f["books"]], r["second_look"]["falls"]
    still = go.Figure()
    for label, key, col in (
        ("真实的收益", "total", BLUE),
        ("从见顶那天起一动不动", "all_already_held", ORANGE),
    ):
        still.add_bar(
            x=[short(f) for f in use],
            y=[round(z[f["high"]][key], 2) for f in use],
            name=label,
            marker_color=col,
            hovertemplate="%{x}：%{y:+.1f}<extra>" + label + "</extra>",
        )
    still.update_xaxes(type="category", tickangle=-45)
    still.update_yaxes(title="百分点")
    still.update_layout(bargap=0.3)
    fig = make_subplots(
        3,
        3,
        subplot_titles=[f"{short(f)}<br>{f['sessions']} 天" for f in use],
        shared_yaxes=True,
        horizontal_spacing=0.04,
        vertical_spacing=0.11,
    )
    for i, f in enumerate(use):
        p = r["paths"][f["high"]]
        for q, color in (("slow", BLUE), ("faster", ORANGE)):
            fig.add_scatter(
                x=p["session"],
                y=p["w_" + q],
                mode="lines",
                line=dict(color=color, width=2),
                name=NAMES[q],
                legendgroup=q,
                showlegend=i == 0,
                hovertemplate="第 %{x} 天：%{y:.0f}%<extra>" + NAMES[q] + "</extra>",
                row=i // 3 + 1,
                col=i % 3 + 1,
            )
    fig.update_yaxes(ticksuffix="%", zeroline=True, nticks=5)
    fig.update_xaxes(nticks=4)
    fig.update_annotations(font=dict(size=11))
    parts = list(use[0]["books"]["slow"]["classes_vol10"])
    color = {
        "股票": ORANGE,
        "国债": BLUE,
        "信用债": "#6a4ce2",
        "能源、铜和农产品": AMBER,
        "金银": GREEN,
    }
    bar = go.Figure()
    for c in parts:
        bar.add_bar(
            x=[short(f) for f in use],
            y=[round(f["books"]["slow"]["classes_vol10"][c], 2) for f in use],
            name=c,
            marker=dict(color=color[c], line=dict(color="#fff", width=1)),
            hovertemplate="%{x}：%{y:+.1f}<extra>" + c + "</extra>",
        )
    bar.add_scatter(
        x=[short(f) for f in use],
        y=[round(sum(f["books"]["slow"]["classes_vol10"].values()), 2) for f in use],
        mode="markers",
        name="合计",
        marker=dict(symbol="diamond", size=9, color=INK),
        hovertemplate="%{x}：合计 %{y:+.1f}<extra></extra>",
    )
    bar.update_layout(barmode="relative", bargap=0.35)
    bar.update_xaxes(type="category", tickangle=-45)
    bar.update_yaxes(title="百分点")
    seven = [f for f in use if f["books"]["slow"]["rebound_vol10"] is not None]
    reb = make_subplots(
        1, 2, subplot_titles=[NAMES["slow"], NAMES["faster"]], shared_yaxes=True
    )
    for i, q in enumerate(("slow", "faster")):
        for label, key, col in (("下跌那段", None, BLUE), ("反弹收回一半那段", "r", ORANGE)):
            reb.add_bar(
                x=[
                    round(f["books"][q]["rebound_vol10"] if key else f["vol10"][q], 2)
                    for f in seven
                ],
                y=[short(f) for f in seven],
                orientation="h",
                name=label,
                legendgroup=label,
                showlegend=i == 0,
                marker_color=col,
                hovertemplate="%{y}：%{x:+.1f}%<extra>" + label + "</extra>",
                row=1,
                col=i + 1,
            )
    reb.update_yaxes(autorange="reversed", type="category")
    reb.update_xaxes(ticksuffix="%", range=[-30, 42])
    reb.update_layout(bargap=0.3)
    x = {short(f): f for f in use}
    b07 = x["2007-10"]["books"]["slow"]
    fast = [f for f in use if f["kind"] == "fast"]
    diff = np.mean([f["vol10"]["faster"] - f["vol10"]["slow"] for f in fast])
    return (
        h2("为什么会这样：规则迟到了多久")
        + chart(
            "短跌结束时，慢趋势组合手里还拿着股票",
            fig,
            "每小格是一次下跌，从高点那天走到最低点。线是组合里股票的净比重：零以上是持有，零以下是做空。各格的横轴长短不同。",
            "慢的那条在四次短跌里都没有碰到零。三次长跌里它分别用了 103、78 和 47 个交易日才第一次转成做空；2015 年那次转得很浅，中间还转回去过。较快的那条转得早，"
            f"所以在四次短跌里每次都比慢的好，平均好 {diff:.1f} 个百分点；但它自己平均仍亏 {-r['claims']['faster']['fast']:.1f}%。快一点只能少亏，补不上短跌。",
            620,
            top=84,
        )
        + chart(
            "长跌里的收益，大半不是来自股票",
            bar,
            "每根柱子把慢趋势组合在一次下跌里的收益按资产拆开，菱形是合计。同样按 10% 波动；这里把每天的收益直接相加、不滚利，所以合计和表 1 略有出入。",
            f"2015–16 年赚的几乎都来自能源、铜和农产品（{num(x['2015-07']['books']['slow']['classes_vol10']['能源、铜和农产品'])} 个百分点），"
            f"2022 年也有约一半（{num(x['2022-01']['books']['slow']['classes_vol10']['能源、铜和农产品'])}）。"
            f"2007–09 年不同：股票 {num(x['2007-10']['books']['slow']['classes_vol10']['股票'])}，是最大的一块。三次加起来，股票只占约四分之一。"
            "短跌里最大的一块亏损是橙色的股票。",
            450,
            top=84,
            bottom=56,
        )
        + chart(
            "转身只在两次长跌里值钱：2007–09 年和 2022 年",
            still,
            "蓝色是慢趋势组合真实的收益。橙色是假如从见顶那天起，仓位一动不动，同样这些日子会怎样。两根的差，就是转身值多少。同样按 10% 波动，每天的收益直接相加。",
            f"短跌里两根几乎一样长，平均只差 {np.mean([worth(z[f['high']]) for f in fast]):.1f} 个百分点：还没来得及转，下跌就结束了。2007–09 年转身值 {worth(z['2007-10-09']):.0f} 个百分点，2022 年值 {worth(z['2022-01-03']):.0f} 个。"
            f"2015–16 年不值：见顶那天它已经在做空能源、铜和农产品（占组合的 {-z['2015-07-20']['goods_weight_high']:.0f}%），一直拿着不动也能赚 {z['2015-07-20']['goods_already_held']:.0f} 个百分点，"
            "那是早一年就开始的油价下跌，不是因为股市跌得久。所以三次长跌里，只有两次是“时间换来的保护”。",
            450,
            top=84,
            bottom=56,
        )
        + chart(
            "反弹会拿走长跌里赚到的一部分，2009 年是全部拿走还不够",
            reb,
            "蓝色是下跌那段的收益，橙色是从最低点到收回一半跌幅那段的收益。2025 年的组合数据到 4 月 24 日为止，反弹没有走完，不列。",
            f"2007–09 年跌得最深最久，慢趋势组合下跌时只赚了 {x['2007-10']['vol10']['slow']:.1f}%，反弹时亏了 {-b07['rebound_vol10']:.1f}%，合起来是亏的。"
            "2016 和 2022 年的反弹也亏，但没有亏光。",
            470,
            top=84,
        )
        + "<h3>只管股票的趋势开关，省下的多半是“股票少”</h3>"
        f"<p>另一种常见做法是给 60% 股票、40% 国债的组合装一个开关：股票趋势向下就卖掉。存下来的结果里，它在 2007–09 年少亏 {x['2007-10']['switch']:.1f} 个百分点。"
        f"但它平均只拿 {x['2007-10']['switch_weight_average'] * 100:.0f}% 的股票，不是 60%。如果一直就拿这么多、从不开关，也能少亏 {x['2007-10']['switch_level']:.1f} 个百分点。"
        f"真正靠时机省下的是 {x['2007-10']['switch_timing']:.1f} 个百分点，而在另外八次下跌里，时机只带来 −2.6 到 +4.3 个百分点。</p>"
    )


def distribution(r) -> str:
    h, a = r["histogram"], r["assets"]
    edges = np.array(h["edges"])
    mid = (edges[:-1] + edges[1:]) / 2
    cdf = np.array([0.5 * (1 + math.erf(e / math.sqrt(2))) for e in edges])
    show = ["slow", "faster", "USD", "GLD", "IEF", "TLT"]
    fig = make_subplots(
        3,
        2,
        subplot_titles=[NAMES[c] for c in show],
        shared_xaxes=True,
        shared_yaxes=True,
        horizontal_spacing=0.05,
        vertical_spacing=0.08,
    )
    for i, c in enumerate(show):
        n = sum(h[c])
        at = dict(row=i // 2 + 1, col=i % 2 + 1)
        fig.add_bar(
            x=mid,
            y=[v or None for v in h[c]],
            marker_color=BLUE,
            name="实际天数",
            legendgroup="a",
            showlegend=i == 0,
            hovertemplate="%{x:.2f} 个标准差附近：%{y} 天<extra></extra>",
            **at,
        )
        want = n * np.diff(cdf)
        fig.add_scatter(
            x=mid,
            y=[round(float(v), 3) if v > 0.3 else None for v in want],
            mode="lines",
            line=dict(color=INK, width=2),
            name="同样宽窄的正态分布",
            legendgroup="b",
            showlegend=i == 0,
            hoverinfo="skip",
            **at,
        )
    fig.update_yaxes(
        type="log",
        range=[-0.35, 3.3],
        tickvals=[1, 10, 100, 1000],
        ticktext=["1", "10", "100", "1000"],
    )
    fig.update_xaxes(zeroline=False)
    fig.update_xaxes(title="当天收益是几个标准差", row=3)
    fig.update_layout(bargap=0.06)
    rows = [
        [
            NAMES[c],
            f"<td class='n'>{a[c]['raw_vol']:.1f}</td>",
            f"<td class='n'>{num(a[c]['skew'], 2)}</td>",
            f"<td class='n'>{a[c]['kurt']:.1f}</td>",
            f"{a[c]['worst_days'][0][0]}（{num(a[c]['worst_days'][0][1])}）",
            f"{a[c]['worst_days'][1][0]}（{num(a[c]['worst_days'][1][1])}）",
            f"{a[c]['best_days'][0][0]}（{num(a[c]['best_days'][0][1])}）",
        ]
        for c in ["slow", "faster", "USD", "GLD", "IEF", "TLT", "SHY", "SPY"]
    ]
    return (
        h2("分布：平常的一天和最坏的一天")
        + chart(
            "每一种保护的极端日子都比正态分布多",
            fig,
            "横轴是当天收益有几个标准差，竖轴是天数，每一格是 10 倍。黑线是同样宽窄的正态分布该有的天数，柱子伸到黑线外面就是肥尾。",
            f"慢趋势组合的左边比右边长（偏度 {num(a['slow']['skew'], 2)}，零是左右对称）：它的坏日子比好日子更极端。"
            "一个被当成保险的东西，自己却有大亏的日子。国债的两边大致对称。",
            720,
            top=84,
            bottom=46,
        )
        + table(
            "一年的波动、尾巴，和最坏最好的日子（%，减现金，没有调波动，2006-01 到 2025-04）",
            ["", "一年波动", "偏度", "超额峰度", "最坏一天", "第二坏", "最好一天"],
            rows,
        )
        + "<p class='small'>超额峰度：零是正态分布，越大说明极端的日子越多。</p>"
        "<p>慢趋势组合最坏的一天是 2020 年 3 月 12 日，正是 2020 年那次短跌的中间：那天标普 500 跌了 9.6%。</p>"
    )


def macro(r) -> str:
    F, any_ = r["falls"], r["second_look"]["yield_down_any_stretch"].values()
    fig = go.Figure(
        go.Bar(
            x=[short(f) for f in F],
            y=[round(f["yields_bp"]["DGS10"] / 100, 2) for f in F],
            marker_color=[ORANGE if f["cpi"] > 4 else BLUE for f in F],
            customdata=[[f["cpi"], f["sessions"]] for f in F],
            hovertemplate="%{x}：%{y:+.2f} 个百分点<br>通胀 %{customdata[0]:.1f}%，%{customdata[1]} 个交易日<extra></extra>",
        )
    )
    fig.update_xaxes(type="category", tickangle=-45)
    fig.update_yaxes(title="10 年利率变化（百分点）")

    def bp(v):
        return (
            "<td class='n'>无</td>"
            if v is None
            else f"<td class='n'>{num(v / 100, 2)}</td>"
        )

    def lag(v, after, before, unit, none="无衰退"):
        if v is None:
            return none
        return "同时" if v == 0 else f"{after if v > 0 else before} {abs(v)} {unit}"

    rows = [
        [
            short(f),
            KIND[f["kind"]][0],
            f"<td class='n'>{f['cpi']:.1f}</td>",
            f"<td class='n'>{f['cpi_low']:.1f}</td>",
            bp(f["fed_year_before_bp"]),
            bp(f["yields_bp"]["DFF"]),
            bp(f["yields_bp"]["DGS2"]),
            bp(f["yields_bp"]["DGS10"]),
            bp(f["yields_bp"]["DFII10"]),
            bp(f["yields_bp"]["BAA10Y"]),
            lag(f["spread_top_after_low"], "低点后", "低点前", "天"),
            lag(f["recession_after_high_months"], "高点后", "高点前", "个月"),
        ]
        for f in F
    ]
    return (
        h2("和宏观的关系")
        + chart(
            "通胀低的时候，股市大跌多半伴随利率下降；2022 年相反",
            fig,
            "每根柱子是从高点到最低点，10 年期国债利率变了多少。零以下 = 利率下降 = 国债涨价。橙色是下跌开始时通胀超过 4% 的那一次。",
            f"通胀不高于 4% 的 13 次里有 10 次利率下降；随便挑一段同样长的日子，利率下降的只有 {min(any_):.0%} 到 {max(any_):.0%}。例外的三次是 1997 年 2 月、1999 年 7 月和 2018 年 1 月，这三次前后美联储都在加息。"
            "高通胀只有 2022 年一次，利率升了 2.28 个百分点。所以国债能不能保护，像是看什么把股市压下来，但反面的例子只有这一次，还不能算定论。",
            360,
            legend=False,
            bottom=56,
        )
        + table(
            "每次下跌时的宏观（通胀为同比 %，其余为百分点）",
            [
                "高点",
                "长短",
                "通胀，高点",
                "通胀，低点",
                "联邦基金利率，之前一年",
                "联邦基金利率，下跌中",
                "2 年利率",
                "10 年利率",
                "10 年实际利率",
                "信用利差",
                "利差最宽",
                "衰退开始",
            ],
            rows,
        )
        + "<p class='small'>信用利差是 Baa 级公司债利率减 10 年期国债利率。数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪。"
        "“利差最宽”是从高点到股市收复失地之间利差最大的那天，离股市低点几个交易日。衰退日期来自美国国家经济研究局（NBER）。</p>"
        "<ul><li><b>衰退。</b>三次碰上衰退：2000 年股市早 12 个月见顶，2007 年早 2 个月，2020 年同月。其中两次是最长的两次下跌。"
        "2000 年那次，衰退在 2001 年 11 月就结束了，股市又跌了 11 个月。</li>"
        "<li><b>美联储。</b>2000、2007、2020 年下跌中大幅降息（4.25、4.71、1.44 个百分点）；2022 年下跌中加息 3 个百分点。有基金数据的三次里，国债前两次赚、2022 年亏。</li>"
        "<li><b>实际利率。</b>2022 年 10 年实际利率升了 2.6 个百分点，黄金跌了；别的八次变化不到 0.7 个百分点，黄金六次涨、两次小跌。</li>"
        "<li><b>信用利差。</b>14 次里 13 次变宽。它最宽的那天多在股市最低点前后，有时早很多（2008 年 12 月，股市低点前 63 个交易日），没有稳定的先后，"
        "所以不能拿来判断会不会跌很久。</li>"
        "<li><b>恐慌指数。</b>短跌的日子里，有 40% 的天恐慌指数（VIX，期权价格里隐含的未来一个月波动）比近一个月的低点高出一半以上；长跌里只有 10%。短跌像惊吓，长跌像慢慢磨。</li></ul>"
    )


def periods(r) -> str:
    eras = list(r["eras"])
    show = ["slow", "faster", "USD", "GLD", "IEF", "TLT"]
    fig = go.Figure()
    for e, color in zip(eras, ["#0b3f82", BLUE, "#a9c9f3"]):
        fig.add_bar(
            x=[two(c) for c in show],
            y=[round(r["eras"][e][c], 2) for c in show],
            name=e.replace("2025", "2025-04"),
            marker_color=color,
            hovertemplate="%{x}：%{y:+.1f}%<extra>" + e + "</extra>",
        )
    fig.update_yaxes(ticksuffix="%")
    fig.update_xaxes(tickangle=0, tickfont=dict(size=11))
    o = r["outside"]
    cost = go.Figure()
    order = ["USD", "IEF", "faster", "SHY", "TLT", "breakout", "GLD", "slow"]
    for label, key, color in (("大跌里面的日子", "inside", BLUE), ("其他日子", "outside", ORANGE)):
        cost.add_bar(
            y=[NAMES[c] for c in order],
            x=[round(o[c][key], 2) for c in order],
            orientation="h",
            name=label,
            marker_color=color,
            text=[num(o[c][key]) for c in order],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}：%{x:+.1f}%<extra>" + label + "</extra>",
        )
    cost.update_yaxes(autorange="reversed")
    cost.update_xaxes(ticksuffix="%", range=[-12, 32])
    a = r["assets"]
    rows = [
        [
            NAMES[c],
            f"<td class='n'>{a[c]['sharpe']:.2f}</td>",
            f"<td class='n'>{num(a[c]['drawdown'])}</td>",
            f"<td class='n'>{num(a[c]['worst_months'], 1)}</td>",
        ]
        for c in [
            "SPY",
            "GLD",
            "IEF",
            "TLT",
            "SHY",
            "USD",
            "slow",
            "faster",
            "breakout",
        ]
    ]
    return (
        h2("不同时期，和平时的代价")
        + chart(
            "国债在 2020 年以后从赚变亏；三个时期都为正的只有黄金和转得较快的趋势规则",
            fig,
            "一年平均收益，10% 波动，减现金。三种深浅是三个时期。",
            "国债在 2020 年以前每年赚 1% 到 6%，之后每年亏 4% 多。美元和慢趋势在 2006–2009 年整段是亏的，尽管那几年有最大的下跌："
            "美元在 2006、2007、2009 年跌掉的，比 2008 年涨的多。",
            380,
            bottom=60,
        )
        + chart(
            "美元和国债在大跌里赚、平时不赚；慢趋势正好相反",
            cost,
            "蓝色是九次大跌（高点到最低点）里的日子，橙色是其他日子，都折成一年的平均收益。4856 天里有 981 天在大跌里。",
            f"保险应该长得像第一行：出事时赚 {o['USD']['inside']:.0f}%，平时付 {-o['USD']['outside']:.1f}%。慢趋势组合在大跌里反而亏 {-o['slow']['inside']:.1f}%，"
            f"平时赚 {o['slow']['outside']:.1f}%：把九次合起来，它不是保险。平时赚的也不多，整段的夏普比率只有 0.19，19 年的数据还分不清它和零（t 值约 0.8，一般要到 2 才算分得清）。",
            470,
            bottom=40,
        )
        + table(
            "同样 10% 波动下的整段表现（2006-01 到 2025-04，减现金，没有扣交易成本；美元指数本来就不含利息，所以没有减）",
            ["", "夏普比率", "最大回撤 %", "股市最差的一成月份，平均每月 %"],
            rows,
        )
        + "<p class='small'>夏普比率 = 每承担一分波动赚多少。最后一列是标普 500 最差的 24 个月（共 231 个月）里的平均。</p>"
    )


def others(r) -> str:
    a = r["assets"]
    order = ["slow", "faster", "USD", "GLD", "IEF", "TLT", "SHY"]
    fig = go.Figure()
    for label, key, color in (
        ("全部月份", "corr", BLUE),
        ("股市最差的一成月份", "corr_worst", ORANGE),
    ):
        fig.add_bar(
            y=[NAMES[c] for c in order],
            x=[round(a[c][key], 3) for c in order],
            orientation="h",
            name=label,
            marker_color=color,
            text=[num(a[c][key], 2) for c in order],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}：%{x:+.2f}<extra>" + label + "</extra>",
        )
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(range=[-0.9, 0.7])
    m = r["months_corr"]
    keys = ["slow", "faster", "USD", "GLD", "IEF", "TLT"]
    rows = [
        [NAMES[x]]
        + [
            shade(m[x][y] * 100, 100).replace(num(m[x][y] * 100), num(m[x][y], 2))
            for y in keys
        ]
        for x in keys
    ]
    return (
        h2("和别的东西的关系")
        + chart(
            "只有美元和转得较快的趋势规则，在股市最差的月份里明显反着走",
            fig,
            "和标普 500 月收益的相关：−1 是完全反着走，+1 是完全一起走。橙色只看股市最差的 24 个月。",
            "24 个月很少，橙色柱子只能看方向。慢趋势在最差的月份里还略微和股市一起走，因为短跌时它手里有股票。黄金在最差的月份里也偏向一起跌。",
            400,
            bottom=60,
        )
        + table("这些保护互相之间的月相关", [""] + [NAMES[y] for y in keys], rows)
        + "<p>两种国债几乎是同一个东西。美元和黄金反着走，两样一起拿会互相抵掉一部分。这批数据里大宗商品只出现在趋势组合里面，没有单独拿出来比。</p>"
        "<p><b>长短是不是只是深浅的影子？</b>14 次下跌里，长度和深度的次序相关是 "
        f"{r['more']['length_depth_rank_all']:.2f}：跌得久的多半也跌得深，碰上衰退的也多。慢趋势的收益跟着长度走（"
        f"{r['claims']['slow']['rank']:.2f}），和深度没有关系（{num(r['more']['depth_rank']['slow'], 2)}）；美元和两者都有关系（{r['claims']['USD']['rank']:.2f} 和 {r['more']['depth_rank']['USD']:.2f}），九次下跌分不开。</p>"
    )


def data() -> str:
    return h2("数据从哪来、哪里有问题") + (
        "<ul><li><b>基金：</b>标普 500、三只国债、黄金基金的日收益，含分红，来自雅虎财经。标普 500 从 1993-01-29 起，国债从 2002-07-30 起，黄金从 2004-11-18 起，中间没有缺日。</li>"
        "<li><b>利率、通胀、美元指数：</b>FRED（圣路易斯联储）。美元指数从 2006-01-02 起；它描述的是当天，但至少晚一个工作日才公布（官方每周发一次）。"
        "这里只描述当时发生了什么，所以按它描述的那天算；真要拿来做信号，必须用公布的那天。</li>"
        "<li><b>趋势组合：</b>用以前检验时存下来的每日收益和仓位，没有重新跑，也没有扣交易成本；扣掉以后每次下跌多亏或少赚 0.8 个百分点以内。数据到 2025-04-24。</li>"
        "<li><b>1987 年看不到。</b>历史上最快的一次大跌，落在留给最后检验的那段数据里（1970–1992 年），而且那时还没有这只基金。它的缺席很重要：有趋势组合数据的短跌只有四次，没有一次像它那么快。没有用别的数据顶替。</li>"
        "<li><b>2000–2002 年</b>只有现金和利率，没有基金收益。用利率去推算一只当时不存在的国债基金，是造数据，所以没有做。</li>"
        "<li><b>这批下跌以前见过。</b>动手之前，已经从别的研究里看过下跌的日期，以及长期国债、黄金和美元的收益，所以不算从零开始。没看过的是趋势组合在每次下跌里的收益和仓位。</li>"
        "<li><b>换个算法：</b>如果用不含分红的价格定下跌，会多出 2023 年 7 月到 10 月那一次（−10.3%）。慢趋势在长跌和短跌之间的差距变成 21.7，结论不变；国债和黄金则去掉一次就能翻。</li></ul>"
    )


def ideas(r) -> str:
    k = r["assets"]["slow"]["multiple"]
    fast = [f for f in r["falls"] if f["books"] and f["kind"] == "fast"]
    lost = np.mean([f["books"]["slow"]["stock_part"] for f in fast]) * k
    less = r["more"]["beta_part"]["USD"]
    few = np.mean([less[f["high"]] for f in r["falls"] if f["books"] and f["kind"] == "slow"])  # fmt: skip
    u = r["claims"]["USD"]["slow"]
    return h2("能衍生的想法") + (
        "<p>只是想法，都没有检验。</p><ul>"
        f"<li><b>趋势部分不自己买股票。</b>短跌里慢趋势最大的一块亏损是它自己的股票，平均 {num(lost)} 个百分点，而组合的其他部分本来就有股票。"
        "谁付钱：没有人，这只是少拿重复的风险，平时会少赚股票的钱；其他资产在短跌里也亏，所以它只是少亏，不会变成赚。什么能推翻它：和“直接把组合的股票降低同样多”比，如果没有更好，就不值得做。</li>"
        "<li><b>国债只在下跌不是利率引起时算保护。</b>谁付钱：衰退时抢着买国债的人。什么能推翻它：在标普 500 以外的市场，通胀高时的大跌里国债照样上涨。"
        "这里高通胀的例子只有 2022 年一次。</li>"
        "<li><b>美元做保护。</b>谁付钱：借了美元、出事时要买回来的人。什么能推翻它：换成真能买的产品、算上两国利息差以后，平时的代价比大跌里赚的还多；"
        f"或者不如直接少拿股票（同样这些日子，少拿等量的股票在长跌里平均只省 {few:.1f}%，美元赚 {u:.1f}%，但还没有算利息差和买卖成本）。现在的数据库里没有能买的美元产品。</li></ul>"
    )


def unknown() -> str:
    return h2("还不知道的") + (
        "<ul><li>九次下跌里只有三次长跌，其中转身真正值钱的只有两次。下一次长跌里它会不会赚，这里说不了。</li>"
        "<li>门槛到底在哪。108 天还亏、143 天就赚，中间没有例子。</li>"
        "<li>美国以外的市场是不是一样。别国股市的下跌可以增加例子，但很多和美国是同一次。</li>"
        "<li>期权在同样这些日子里值多少。它不会迟到，但平时要付保费；这里没有放进来比。</li></ul>"
    )


def build() -> Path:
    r = json.loads((HERE / "crash_length.json").read_text())
    top = conclusion(r)
    body = [what(r), falls(r), delay(r), distribution(r), macro(r), periods(r), others(r), data(), ideas(r), unknown()]  # fmt: skip
    toc = (
        "<div class='toc'>"
        + "".join(f"<a href='#s{n}'>{t}</a>" for n, t in _toc)
        + "</div>"
    )
    html = (
        "<!doctype html><html lang='zh'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>IDEA-009 跌多久与保护 · 数据探索</title>"
        f"<style>{CSS}</style>{plotly_script()}</head><body>"
        "<div class='band'><p>数据探索 · IDEA-009</p><h1>股市跌得越久，保护赚得越多吗</h1>"
        "<p>2026-12-23 · 标普 500 自 1993 年以来的 14 次大跌 · 数据到 2025-09-30 · 只描述当时发生了什么，不是回测</p></div>"
        + top
        + toc
        + "".join(body)
        + FIT
        + "</body></html>"
    )
    OUT.write_text(html + "\n")
    return OUT


if __name__ == "__main__":
    out = build()
    print(out.name, f"{out.stat().st_size / 1024:.0f} KB,", _fig[0], "charts,", _tab[0], "tables")  # fmt: skip

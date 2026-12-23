"""The Chinese exploration page of IDEA-063 (goal G268): the numbers of survey.py and the saved checks.

Nothing is computed about what a fund did after a cheap month. Data to 2025-09-30.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import yaml
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import plotly_script

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / "2026-12-22_IDEA-063_通胀保值债_数据探索.html"
INK, GREY = "#1f2328", "#8c959f"
BLUE, ORANGE, AQUA, GOLD = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"
PERIOD_COLOR = {"2005-2013": "#9ec5f4", "2014-2021": "#5598e7", "2022-2025": "#184f95"}
Y22 = [
    ("SPY", "标普 500 "),
    ("HYG", "高收益债"),
    ("IEF", "7–10 年国债"),
    ("TIP", "TIP "),
]
FUND = {
    "TIP": "TIP（通胀保值债）",
    "IEF": "IEF（7–10 年国债）",
    "TLT": "TLT（长期国债）",
    "SPY": "SPY（标普 500）",
    "HYG": "HYG（高收益债）",
    "EEM": "EEM（新兴市场股票）",
    "GLD": "GLD（黄金）",
    "USO": "USO（原油）",
}
YIELD = {"nom": ("名义利率", INK), "real": ("实际利率", BLUE), "be": ("通胀补偿", ORANGE)}
_fig, _tab, _toc = [0], [0], []


def num(x, d: int = 2) -> str:
    return "—" if x is None or pd.isna(x) else f"{x:.{d}f}"


def signed(x, d: int = 2) -> str:
    return "—" if x is None or pd.isna(x) else f"{x:+.{d}f}"


def pct(x, d: int = 1) -> str:
    if x is None or pd.isna(x):
        return "—"
    return f"{round(x * 100, d) + 0.0:.{d}f}%"  # + 0.0: never "-0.0%"


def h2(title: str) -> str:
    n = len(_toc) + 1
    _toc.append((n, title))
    return f"<h2 id='s{n}'>{n}　{title}</h2>"


def table(title, head, rows) -> str:
    _tab[0] += 1
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (
        f"<p class='cap'>表 {_tab[0]}　{title}</p><div class='wide'><table class='tight'>"
        f"<thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>"
    )


# a wrapped legend on a narrow screen must not sit on the plot or on a sub-title
FIT_LEGENDS = """<script>
function fitLegends() {
  document.querySelectorAll('.js-plotly-plot').forEach(function (g) {
    var legend = g.querySelector('.legend');
    if (!legend) return;
    var bottom = legend.getBoundingClientRect().bottom - g.getBoundingClientRect().top;
    var need = Math.ceil(bottom) + (g.querySelector('.annotation-text') ? 28 : 6);
    var top = g._fullLayout.margin.t;
    if (need > top) Plotly.relayout(g, {'margin.t': need, height: g._fullLayout.height + need - top});
  });
}
window.addEventListener('load', function () { setTimeout(fitLegends, 100); });
window.addEventListener('resize', function () { setTimeout(fitLegends, 400); });
</script>"""


def chart(title, fig, how, means, height, legend=True, top=14) -> str:
    _fig[0] += 1
    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, sans-serif", size=11, color=INK),
        margin=dict(l=8, r=8, t=top, b=30),
        height=height,
        showlegend=legend,
        hovermode="closest",
        legend=dict(orientation="h", x=0, yref="container", y=0.995, yanchor="top"),
    )
    if legend:
        fig.update_layout(margin=dict(t=max(top, 58)))
    fig.update_yaxes(automargin=True)
    fig.update_xaxes(automargin=True)
    div = fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        config={"displayModeBar": False, "responsive": True},
    )
    return (
        f"<p class='cap'>图 {_fig[0]}　{title}</p>{div}<p class='how'><b>怎么看：</b>{how}</p>"
        f"<p class='means'><b>说明什么：</b>{means}</p>"
    )


def line(x, y, name, color, width=1.4, dash=None, unit="%", **kw):
    return go.Scatter(
        x=x,
        y=y,
        name=name,
        mode="lines",
        line=dict(color=color, width=width, dash=dash),
        hovertemplate="%{x|%Y-%m}：%{y:.2f}" + unit + "<extra>" + name + "</extra>",
        **kw,
    )


def shade(fig, **kw):
    nber = yaml.safe_load((ROOT / "knowledge/shared/eda/nber_cycles.yaml").read_text())
    for c in nber["recessions"]:
        a = pd.Timestamp(str(c["peak"])[:7] + "-01") + pd.offsets.MonthBegin(1)
        b = pd.Timestamp(str(c["trough"])[:7] + "-01") + pd.offsets.MonthEnd(1)
        if b >= pd.Timestamp("2003-01-01"):
            fig.add_vrect(x0=a, x1=b, fillcolor=GREY, opacity=0.18, line_width=0, **kw)


def sec_what(s) -> str:
    y = s["yields_month"]
    fig = go.Figure()
    for k, (name, color) in YIELD.items():
        fig.add_trace(line(y["dates"], y[k], name, color))
    cheap = set(s["cheap_months"])
    pts = [(d, v) for d, v in zip(y["dates"], y["be"]) if d[:7] in cheap]
    fig.add_trace(
        go.Scatter(
            x=[p[0] for p in pts],
            y=[p[1] for p in pts],
            name="“便宜”的月末",
            mode="markers",
            marker=dict(color=AQUA, size=6),
            hovertemplate="%{x|%Y-%m}：%{y:.2f}%<extra>便宜的月末</extra>",
        )
    )
    shade(fig)
    fig.update_yaxes(ticksuffix="%")
    return (
        h2("这是什么东西")
        + "<p>普通国债付固定利息。通胀保值国债（TIPS）的本金跟着 CPI 调整，所以它的利率低一些，叫<b>实际利率</b>；通胀另外给。"
        "<b>通胀补偿</b> = 名义利率 − 实际利率，也就是市场为通胀多要的那一块（英文 breakeven）：以后实际通胀比它高，拿 TIPS 更划算。"
        "TIP 是一只 TIPS 的 ETF，IEF 是 7 到 10 年普通国债的 ETF。</p>"
        "<p><b>卡的想法：</b>缺钱的时候，人们先卖难卖的东西。TIPS 比国债难卖，于是被打折，表现为通胀补偿异常地低；钱荒过去后折价收回。"
        "卡里“便宜”的定义是：通胀补偿比它自己过去五年的中位数低 0.30 个百分点以上的月末。</p>"
        + chart(
            "十年期的三条利率（月末），灰色是衰退",
            fig,
            "黑线名义利率，蓝线实际利率，橙线是两者之差；青色点是“便宜”的月末（48 个）。",
            "通胀补偿大部分时间在 1.5% 到 3% 之间，掉下来最深的两次是 2008 年底和 2020 年 3 月。"
            "2014 到 2016 年也有一长串“便宜”（23 个月末），但那时股市波动平均并不高。",
            330,
        )
    )


def sec_years(s) -> str:
    ys = s["years"]
    x = [y["year"] for y in ys]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=x,
            y=[y["from_real"] * 100 for y in ys],
            name="实际利率变动带来的",
            marker_color=BLUE,
            hovertemplate="%{x}：%{y:.1f}%<extra>实际利率带来的</extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            x=x,
            y=[y["rest"] * 100 for y in ys],
            name="其余（利息、通胀调整等）",
            marker_color="#cde2fb",
            hovertemplate="%{x}：%{y:.1f}%<extra>其余</extra>",
        )
    )
    for key, name, color, symbol in (
        ("tip", "TIP 全年", INK, "circle"),
        ("cpi", "当年 CPI 通胀", ORANGE, "diamond"),
    ):
        fig.add_trace(
            go.Scatter(
                x=x,
                y=[y[key] * 100 for y in ys],
                name=name,
                mode="markers",
                marker=dict(color=color, size=8, symbol=symbol),
                hovertemplate="%{x}：%{y:.1f}%<extra>" + name + "</extra>",
            )
        )
    fig.update_layout(barmode="relative")
    fig.update_yaxes(ticksuffix="%")
    by = {y["year"]: y for y in ys}
    rows = [
        [
            y["year"],
            pct(y["cpi"]),
            pct(y["tip"]),
            pct(y["ief"]),
            signed(y["d_real"]),
            pct(y["from_real"]),
            pct(y["rest"]),
        ]
        for y in ys
        if y["cpi"] >= 0.03 or y["year"] in (2008, 2009)
    ]
    return (
        h2("它是不是“抗一年通胀”的东西")
        + chart(
            "TIP 每个日历年的涨跌，拆成两块（2025 年只到 9 月末，CPI 只到 8 月）",
            fig,
            "深蓝柱是实际利率变动按平均敏感度折算出来的部分（实际利率升 1 个百分点，TIP 约跌 "
            f"{abs(s['slope_full']['b_real']) * 100:.1f}%），浅蓝柱是剩下的；黑点是两块之和（全年实际涨跌），橙色菱形是当年通胀。",
            f"全年涨跌几乎跟着实际利率走（21 个完整年份的相关 {signed(s['year_corr']['d_real'])}），和当年通胀看不出关系"
            f"（相关 {signed(s['year_corr']['cpi'])}；这个数不稳，去掉 2022 年是 {signed(s['year_corr']['cpi_without_2022'])}）。"
            f"21 年里有 {s['year_corr']['years_below_cpi']} 年它没跑赢当年通胀。2022 年通胀 {pct(by[2022]['cpi'])}，TIP 跌 "
            f"{pct(abs(by[2022]['tip']))}：实际利率一年升了 {num(by[2022]['d_real'])} 个百分点，这一块就是 "
            f"{pct(by[2022]['from_real'])}。跟着通胀走的是它和普通国债的差：TIP 减 IEF 和当年通胀的相关是 "
            f"{signed(s['year_corr']['gap_cpi'])}（去掉 2008 年 {signed(s['year_corr']['gap_cpi_without_2008'])}），比如 2021 年比 IEF 多 "
            f"{(by[2021]['tip'] - by[2021]['ief']) * 100:.1f} 个点，2022 年少亏 {round(by[2022]['tip'] * 100, 1) - round(by[2022]['ief'] * 100, 1):.1f} 个点。"
            f"反过来，2008 年 IEF 涨 {pct(by[2008]['ief'])} 而 TIP 是 {pct(by[2008]['tip'])}。",
            340,
            top=14,
        )
        + table(
            "通胀 3% 以上的年份，外加 2008、2009",
            ["年", "CPI 通胀", "TIP", "IEF", "实际利率变化（点）", "其中实际利率", "其余"],
            rows,
        )
    )


def sec_payout(s) -> str:
    m, lags = s["payout_month"], s["payout_lags"]
    fig = make_subplots(
        rows=2,
        cols=1,
        row_heights=[0.6, 0.4],
        vertical_spacing=0.16,
        subplot_titles=["过去 12 个月的派息和通胀（% / 年）", "当月派息和几个月前的 CPI 涨幅：相关系数"],
    )
    for k, name, color in (
        ("tip_payout_12m", "TIP 派息", BLUE),
        ("ief_payout_12m", "IEF 派息", GREY),
        ("cpi_12m_lag3", "CPI 通胀（往后移 3 个月）", ORANGE),
    ):
        fig.add_trace(
            line(
                m["dates"], [None if v is None else v * 100 for v in m[k]], name, color
            ),
            row=1,
            col=1,
        )
    fig.add_trace(
        go.Bar(
            x=[f"{r['lag']} 个月前" for r in lags],
            y=[r["corr"] for r in lags],
            name="TIP 相关",
            marker_color=BLUE,
            showlegend=False,
            hovertemplate="%{x}：%{y:.2f}<extra>TIP</extra>",
        ),
        row=2,
        col=1,
    )
    fig.add_trace(
        go.Bar(
            x=[f"{r['lag']} 个月前" for r in lags],
            y=[r["corr_ief"] for r in lags],
            name="IEF 相关",
            marker_color=GREY,
            showlegend=False,
            hovertemplate="%{x}：%{y:.2f}<extra>IEF</extra>",
        ),
        row=2,
        col=1,
    )
    zero = s["payout_zero_by_month"]
    return (
        h2("通胀的钱从哪里进来")
        + chart(
            "基金每月付出来的钱（总回报减价格回报）",
            fig,
            "上图：TIP 的派息（蓝）、IEF 的派息（灰）、往后移 3 个月的 CPI 通胀（橙）。下图：当月派息和 0 到 4 个月前的月度 CPI 涨幅有多同步。",
            f"TIP 的派息跟着大约 3 个月前的通胀走（相关 {num(lags[3]['corr'])}），IEF 没有这回事。通胀的钱是按月、滞后地付出来的，"
            f"数额比价格的波动小得多，一年的涨跌仍由实际利率决定。261 个月里有 {sum(zero)} 个月几乎没有派息，其中 "
            f"{sum(zero[:3])} 个在 1 到 3 月。",
            430,
        )
        + "<p class='small'>TIPS 的本金跟的是<b>未季调</b> CPI；库里只有季调后的，所以这里的同步程度是近似的。年初常常不派息，"
        "和未季调物价年末偏弱这一点对得上，但库里没有数据直接验证。</p>"
    )


def sec_dist(s) -> str:
    m = s["month_returns"]
    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.09,
        subplot_titles=["TIP", "IEF", "TIP 减 IEF"],
    )
    for i, (k, color) in enumerate(
        (("TIP", BLUE), ("IEF", GREY), ("TIP-IEF", ORANGE)), 1
    ):
        fig.add_trace(
            go.Histogram(
                x=[v * 100 for v in m[k] if v is not None],
                name=k,
                marker_color=color,
                xbins=dict(start=-9, end=9, size=0.5),
                hovertemplate="%{x}%：%{y} 个月<extra>" + k + "</extra>",
            ),
            row=i,
            col=1,
        )
    fig.update_xaxes(ticksuffix="%")
    d = s["dist"]
    rows = []
    for freq, fz in (("daily", "日"), ("monthly", "月")):
        for k in ("TIP", "IEF", "TIP-IEF"):
            a, b = d[f"{freq}|{k}|all"], d[f"{freq}|{k}|ex_stress"]
            rows.append(
                [
                    fz,
                    k,
                    f"{pct(a['sd'], 2)} / {pct(b['sd'], 2)}",
                    f"{signed(a['skew'])} / {signed(b['skew'])}",
                    f"{num(a['kurt'], 1)} / {num(b['kurt'], 1)}",
                ]
            )
    worst = []
    for i in range(5):
        row = [i + 1]
        for freq in ("daily", "monthly"):
            for k in ("TIP", "IEF", "TIP-IEF"):
                day, v = d[f"{freq}|{k}|all"]["worst"][i]
                row.append(f"{day[:10] if freq == 'daily' else day[:7]}<br>{pct(v)}")
        worst.append(row)
    pa, pb = d["daily|TIP-IEF|all"], d["daily|TIP-IEF|ex_stress"]
    ma, mb = d["monthly|TIP-IEF|all"], d["monthly|TIP-IEF|ex_stress"]
    return (
        h2("收益长什么样（分布和尾部）")
        + chart(
            "月收益分布（2004-01 到 2025-09）",
            fig,
            "三个小图同一个横轴。注意左边离主体很远的那几根。下面会用到两个数：超额峰度越大，极端日子比正态分布多得越多；偏度为负，表示大跌比大涨更大。",
            f"TIP 减 IEF（也就是买 TIPS、卖同期限国债）平时很温和，左尾几乎全来自两次抛售：去掉 2008 年 9–12 月和 2020 年 3 月，"
            f"它的日收益超额峰度从 {num(pa['kurt'], 1)} 降到 {num(pb['kurt'], 1)}，月收益偏度从 {signed(ma['skew'])} 变成 "
            f"{signed(mb['skew'])}。",
            430,
            legend=False,
            top=30,
        )
        + table("波动、偏度、超额峰度（每格：全部 / 去掉两次抛售）", ["频率", "什么", "标准差", "偏度", "超额峰度"], rows)
        + table(
            "最差的五天和五个月",
            ["名次", "日 TIP", "日 IEF", "日 TIP−IEF", "月 TIP", "月 IEF", "月 TIP−IEF"],
            worst,
        )
    )


def sec_tail(s) -> str:
    t = s["tails"]
    fig = go.Figure()
    names = {"full": "全部日子", "down": "股市大跌日", "up": "股市大涨日"}
    for k, color in (("TIP", BLUE), ("IEF", GREY)):
        fig.add_trace(
            go.Bar(
                x=list(names.values()),
                y=[t[k]["beta"][a]["beta"] for a in names],
                name=FUND[k],
                marker_color=color,
                hovertemplate="%{x}：%{y:.3f}<extra>" + k + "</extra>",
            )
        )
    fig.update_layout(barmode="group")
    rows = []
    for e_t, e_i in zip(t["TIP"]["exceed"], t["IEF"]["exceed"]):
        rows.append(
            [
                f"两边都落在最差/最好 {int(e_t['q'] * 100)}% 的日子",
                f"{num(e_t['lower_corr'])} / {num(e_t['upper_corr'])}",
                f"{num(e_i['lower_corr'])} / {num(e_i['upper_corr'])}",
            ]
        )
    crash = [
        [m, pct(v["SPY"]), pct(v["TIP"]), pct(v["IEF"])]
        for m, v in s["crash_months"].items()
    ]
    return (
        h2("股市大跌的时候")
        + chart(
            "对标普 500 的敏感度（按日，2004-01 起）",
            fig,
            "柱子是“股市涨跌 1%，这只基金跟着走多少”。大跌/大涨日是标普日收益超过 2 个标准差的日子（大跌 145 天）。",
            f"股市大跌的 {t['TIP']['down_days']['n']} 天里，IEF 平均涨 {t['IEF']['down_days']['mean'] * 100:.2f}%，"
            f"{t['IEF']['down_days']['share_up'] * 100:.0f}% 的日子是涨的；TIP 平均只涨 {t['TIP']['down_days']['mean'] * 100:.2f}%，"
            f"{t['TIP']['down_days']['share_up'] * 100:.0f}% 的日子是涨的。换成敏感度，IEF 是 "
            f"{signed(t['IEF']['beta']['down']['beta'])}，TIP 是 {signed(t['TIP']['beta']['down']['beta'])}（和零分不开）。"
            "国债在股灾里还能挡一点，TIPS 基本不动，帮不上忙。",
            280,
        )
        + table("同时极端时的相关（左尾 / 右尾）", ["条件", "TIP 和 SPY", "IEF 和 SPY"], rows)
        + table("三个难熬的月份", ["月份", "SPY", "TIP", "IEF"], crash)
    )


def sec_squeeze(s) -> str:
    names = list(s["squeezes"])
    fig = make_subplots(
        rows=2,
        cols=2,
        shared_yaxes=True,
        row_heights=[0.68, 0.32],
        vertical_spacing=0.17,
        horizontal_spacing=0.04,
        subplot_titles=[
            "2008-09 起",
            "2020-02 起",
            "股市波动",
            "",
        ],
    )
    for c, n in enumerate(names, 1):
        w = s["squeezes"][n]
        for k, (name, color) in YIELD.items():
            fig.add_trace(
                go.Scatter(
                    x=w["dates"],
                    y=w[k],
                    name=name,
                    mode="lines",
                    legendgroup=k,
                    showlegend=c == 1,
                    line=dict(color=color, width=1.5),
                    hovertemplate="%{x|%m-%d}：%{y:+.2f} 点<extra>" + name + "</extra>",
                ),
                row=1,
                col=c,
            )
        fig.add_trace(
            go.Scatter(
                x=w["dates"],
                y=[None if v is None else v * 100 for v in w["spy_vol"]],
                mode="lines",
                line=dict(color=GREY, width=1.3),
                showlegend=False,
                hovertemplate="%{x|%m-%d}：%{y:.0f}%<extra>实现波动率</extra>",
            ),
            row=2,
            col=c,
        )
        fig.add_hline(y=0, line=dict(color=GREY, width=0.8), row=1, col=c)
    fig.update_xaxes(tickformat="%y-%m", nticks=5)
    return h2("两次抛售逐日看") + chart(
        "三条利率相对第一天的变化（百分点）",
        fig,
        "蓝线（实际利率）往上而黑线（名义利率）往下，就是“TIPS 被卖、国债被买”。下排是同期股市有多乱（标普 500 的 21 日实现波动率，年化）。",
        "2008 年实际利率最多比 9 月初高 1.46 个点（11 月 21 日），名义利率最多低 1.66 个点，通胀补偿最多掉 2.01 个点。"
        "2020 年 3 月同样的形状小一号（实际利率 +0.71，通胀补偿 −1.13），到 6 月末实际利率反而比 2 月初低 0.59。"
        "到观察期末，两次的通胀补偿都只比开始时低 0.3 个点左右，大部分收回了。",
        470,
        top=34,
    )


def sec_six(s) -> str:
    ep = s["episodes"]
    x = [f"{e['first'][:7]}<br>（{e['cheap_months']} 个便宜月）" for e in ep]
    fig = go.Figure()
    for k, key in (("real", "d_real"), ("nom", "d_nom"), ("be", "d_be")):
        name, color = YIELD[k]
        fig.add_trace(
            go.Bar(
                x=x,
                y=[e[key] for e in ep],
                name=name,
                marker_color=color,
                hovertemplate="%{x}：%{y:+.2f} 点<extra>" + name + "</extra>",
            )
        )
    fig.update_layout(barmode="group")
    fig.add_hline(y=0, line=dict(color=GREY, width=0.8))
    return (
        h2("六段“便宜”，是哪条利率在动")
        + chart(
            "每一段里通胀补偿跌得最急的 21 个交易日，三条利率各变了多少（百分点）",
            fig,
            "通胀补偿（橙）跌，可以是实际利率（蓝）升，也可以是名义利率（黑）降。只有前一种像抛售。",
            "六段里只有 2008-09 和 2020-03 是实际利率大幅上升（+0.93、+0.71）。其余四段实际利率没升（−0.35 到 0.00），"
            "是名义利率自己在降。所以“通胀补偿低”这个信号量到的大多不是折价。",
            330,
        )
        + "<p class='small'>这张图用的是 2026-12-01 那次记录下来的算法和数（利率按公布日记，比发生日晚一天）。</p>"
    )


def sec_cycle(s) -> str:
    cyc = s["cycles"]
    order = [0, 1, 2, 3]
    fig = make_subplots(
        rows=2,
        cols=2,
        shared_yaxes="all",
        vertical_spacing=0.14,
        horizontal_spacing=0.04,
        subplot_titles=[cyc[i]["title"] for i in order],
    )
    for i in order:
        c, row, col = cyc[i], i // 2 + 1, i % 2 + 1
        for k, (name, color) in YIELD.items():
            fig.add_trace(
                go.Scatter(
                    x=c["k"],
                    y=c[k],
                    name=name,
                    mode="lines",
                    legendgroup=k,
                    showlegend=i == 0,
                    line=dict(color=color, width=1.5),
                    hovertemplate="第 %{x} 个月：%{y:+.2f} 点<extra>" + name + "</extra>",
                ),
                row=row,
                col=col,
            )
        fig.add_vline(x=0, line=dict(color=GREY, width=0.8), row=row, col=col)
        if -12 <= c["announced_k"] <= 12:
            fig.add_vline(
                x=c["announced_k"],
                line=dict(color=AQUA, width=1.2, dash="dot"),
                row=row,
                col=col,
            )
    rows = [
        [
            c["title"],
            c["announced"],
            f"{c['announced_k']:+d} 个月",
            f"{signed(c['real'][-1])} / {signed(c['be'][-1])} / {signed(c['nom'][-1])}",
        ]
        for c in cyc
    ]
    return (
        h2("商业周期：衰退前后")
        + chart(
            "衰退开始和结束前后 12 个月，三条利率相对那个月的变化（百分点）",
            fig,
            "横轴 0 是衰退开始或结束的月份，0 处所有线归零；绿色虚线是 NBER 宣布的月份（落在窗口里才画）。",
            "通胀补偿在 2007-12 开始后的一年掉了 2.20 个点，在 2020-02 开始后的一年反而高了 0.74 个点；实际利率两次也反向"
            "（+0.41 和 −0.43）。只有两次衰退，看不出固定的样子。",
            430,
            top=34,
        )
        + table(
            "NBER 什么时候宣布，之后 12 个月的变化", ["节点", "宣布日", "比节点晚", "实际 / 补偿 / 名义（点）"], rows
        )
        + "<p class='small'>宣布都晚 4 到 15 个月，不能拿衰退日期当实时信号。</p>"
    )


def sec_cpi(s) -> str:
    m = s["breakeven_month"]
    fig = go.Figure()
    fig.add_trace(line(m["dates"], m["cpi_yoy"], "CPI 通胀（过去 12 个月）", ORANGE, 1.2))
    fig.add_trace(line(m["dates"], m["be"], "十年通胀补偿", BLUE, 1.6))
    fig.add_trace(line(m["dates"], m["expected"], "模型估的十年预期通胀", AQUA, 1.4))
    fig.update_yaxes(ticksuffix="%")
    rows = [
        [
            r["period"],
            r["n"],
            f"{r['level_bp']:.0f}",
            num(r["level_r2"]),
            f"{r['change_bp']:.0f}",
            num(r["change_r2"]),
        ]
        for r in s["breakeven_cpi"]
    ]
    by = {r["period"]: r for r in s["breakeven_cpi"]}
    return (
        h2("和通胀数据的关系")
        + chart(
            "通胀、通胀补偿、模型预期（月末）",
            fig,
            "橙线是刚发生的通胀，蓝线是市场对未来十年的补偿，绿线是克利夫兰联储模型估的预期（模型，不是观测值）。",
            f"通胀在 −2.0% 到 9.0% 之间大起大落，蓝线 93% 的月末停在 1.5% 到 3% 之间。当年通胀每多 1 个点，通胀补偿平均只多 "
            f"{by['2004-2025']['level_bp']:.0f} 个基点；2022 年以后更少（{by['2022-2025']['level_bp']:.0f} 个基点）。"
            "市场把那一轮通胀看成暂时的。",
            320,
        )
        + table(
            "通胀每多 1 个点，通胀补偿多几个基点", ["时期", "月数", "按水平", "R²", "按 12 个月变化", "R²"], rows
        )
    )


def sec_announce(s) -> str:
    a = s["announce"]
    names = {"CPI": "CPI 公布日", "NFP": "非农公布日", "FOMC": "议息日（事先排定）", "other": "其他日子"}
    x = [f"{names[r['kind']]}<br>{r['n']} 天" for r in a]
    fig = go.Figure()
    for k, name, color in (("real", "实际利率", BLUE), ("be", "通胀补偿", ORANGE)):
        fig.add_trace(
            go.Bar(
                x=x,
                y=[r[k] for r in a],
                name=name,
                marker_color=color,
                error_y=dict(
                    type="data",
                    array=[2 * r[k + "_se"] for r in a],
                    thickness=1,
                    color=GREY,
                ),
                hovertemplate="%{x}：%{y:.1f} 个基点<extra>" + name + "</extra>",
            )
        )
    fig.update_layout(barmode="group")
    by = {r["kind"]: r for r in a}
    return h2("什么消息动哪条利率") + chart(
        "一天里平均动多少（绝对值，基点，2003 到 2025-09）",
        fig,
        "只看大小，不看方向。细线是上下两个标准误。“其他日子”是三类公布日之外的日子。",
        f"CPI 日动得多的是通胀补偿（{num(by['CPI']['be'], 1)} 对 {num(by['other']['be'], 1)}），"
        f"议息日和非农日动得多的是实际利率（{num(by['FOMC']['real'], 1)}、{num(by['NFP']['real'], 1)} 对 "
        f"{num(by['other']['real'], 1)}）。TIP 的价格风险主要在实际利率上，所以议息和就业比 CPI 更要紧。",
        300,
    )


def sec_loadings(s) -> str:
    funds = ["TIP", "IEF", "TLT", "SPY", "HYG", "EEM", "GLD", "USO"]
    L = {(r["fund"], r["period"]): r for r in s["loadings"]}
    L23 = {r["fund"]: r for r in s["loadings_2023"]}
    fig = make_subplots(
        rows=2,
        cols=1,
        vertical_spacing=0.13,
        subplot_titles=["对实际利率（%，每 1 个百分点）", "对通胀补偿（%，每 1 个百分点）"],
    )
    for i, key in enumerate(("b_real", "b_be"), 1):
        for period, color in PERIOD_COLOR.items():
            fig.add_trace(
                go.Bar(
                    x=funds,
                    y=[L[f, period][key] for f in funds],
                    name=period,
                    marker_color=color,
                    legendgroup=period,
                    showlegend=i == 1,
                    hovertemplate="%{x} " + period + "：%{y:.1f}%<extra></extra>",
                ),
                row=i,
                col=1,
            )
        fig.add_hline(y=0, line=dict(color=GREY, width=0.8), row=i, col=1)
    fig.update_layout(barmode="group")

    def per_fund(cell):
        return [
            [FUND[f]] + [cell(L[f, p]) for p in PERIOD_COLOR] + [cell(L23[f])]
            for f in funds
        ]

    head = ["基金"] + list(PERIOD_COLOR) + ["2023-01 起（稳健性）"]
    rows = per_fund(lambda r: f"{r['b_real']:.1f}")
    how_sure = "".join(
        "<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>"
        for r in per_fund(lambda r: f"t {r['t_real']:.1f}，R² {r['r2']:.2f}")
    )
    return (
        h2("还有谁跟着实际利率走")
        + chart(
            "当月回报对当月两条利率变化的敏感度",
            fig,
            "例如 −11.6 表示：实际利率当月升 1 个百分点（通胀补偿不变），这只基金当月平均跌 11.6%。同一个月里一起变动，不是预测。",
            "2022 年以来，标普 500（−11.6，2014–2021 是 −2.8）、新兴市场股票（−11.1）、高收益债（−7.1）、黄金（−6.3）和国债"
            f"一起对实际利率下跌。去掉 2022 年再看，标普仍是 {L23['SPY']['b_real']:.1f}。黄金还跟着实际利率走，但比 "
            "2014–2021（−16.7）弱。",
            520,
        )
        + table("实际利率升 1 个百分点，各基金平均涨跌多少（%）", head, rows)
        + "<details><summary>这些数有多准（t 和 R²，点开）</summary><p class='small'>t 的绝对值大约超过 2 才算和零分得开；"
        "R² 是这只基金的涨跌里有多大一份跟着这两条利率走，1 是全部。</p><div class='wide'><table class='tight'><thead><tr>"
        + "".join(f"<th>{x}</th>" for x in head)
        + f"</tr></thead><tbody>{how_sure}</tbody></table></div></details>"
        + "<div class='box'><b>对一个同时拿着这些东西的底仓：</b>股票、信用债、国债看起来是三份风险，实际利率快速上升时它们一起跌："
        + "、".join(f"{n}跌 {abs(s['year_2022'][f]) * 100:.1f}%" for f, n in Y22)
        + f"，都在 2022 年。黄金那年只跌 {abs(s['year_2022']['GLD']) * 100:.1f}%：它也跟着实际利率走，但大部分涨跌来自别处（R² 0.19）。"
        "2014–2021 年股票几乎不跟实际利率走（t −1.5），那时的分散比现在多。这是一个需要盯着的共同敞口，"
        "不是一个交易信号；样本只有 45 个月。</div>"
    )


def sec_returns() -> str:
    rows = {r["check"]: r for r in json.loads((HERE / "eda_results.json").read_text())}
    items = [
        (
            "cheap_days_are_stress_days",
            "便宜的日子是不是钱荒的日子",
            "折价大的日子里，高波动出现的次数是平时的 1.7 倍，没到事先要求的 2 倍；折价大的 38 个月里只有 9 个是高波动月",
        ),
        ("real_yield_rises_in_the_fall", "跌的时候是不是实际利率在升", "六段里两段；合起来 26% 的下跌来自实际利率"),
        (
            "liquidity_part_tracks_stress_not_oil",
            "折价部分跟钱荒走还是跟油价走",
            "两个差不多：按月变化 VIX t 4.5、油价 t −3.2",
        ),
        ("liquidity_part_reverts", "折价会不会收回", "12 个月自相关 0.34；中位 1 个月减半"),
        ("pair_carries_the_liquidity_part", "TIP 减 IEF 能不能拿到这部分", "能：同月 R² 0.76"),
        (
            "cheap_months_mostly_oil",
            "便宜月份是不是多半由油价崩盘造成",
            "按事先的规则只有 2%；事后按整段看是 50%（事后读法，不算数）",
        ),
        ("gap_widens_before_it_closes", "折价会不会先扩大", "2008 年会（两个月后到 2.4 倍），2020 年不会"),
        ("duration_mismatch", "利率上升时两只基金久期不同的风险", "小：名义利率升 0.5 个点，这对组合动 0.19%"),
        ("fed_buying_removes_the_discount", "美联储买债是不是让折价收回", "看不出（t 0.6）"),
    ]
    zh = {"holds": "成立", "undecided": "没定", "refuted": "被推翻"}
    body = [[q, zh[rows[k]["status"]], a] for k, q, a in items]
    return (
        h2("卡里的每一环，2026-12-01 查过什么")
        + table("九条检验（记录不变，没有重跑）", ["问题", "结果", "要点"], body)
        + "<p class='how'><b>怎么看：</b>“成立/没定/被推翻”是按跑数之前写好的线判的。后面几条问的是“失灵条件有没有出现”，其中“被推翻”表示事先写的那个失灵没有出现。</p>"
        "<p class='means'><b>说明什么：</b>机制在钱荒时出现，但九条里只有两条成立，关键的“谁、压力、痕迹”三条都没定。</p>"
    )


def sec_advice() -> str:
    return (
        h2("研究员建议和局限")
        + "<p><b>建议：维持关闭，不做筛选。</b>经济上，卡要赚的是“替缺钱的人接手难卖债券”的补偿，这笔钱只在钱荒时出现，22 年两次，"
        "其中 2008 年又占了大头；卡用的信号（通胀补偿低）量到的多半是名义利率下降，那时没有人被迫卖，也就没有人付钱给耐心的持有者。"
        "两次事件分不出运气和规律。值得带走的是给底仓的两条提醒：TIPS 不保证一整年跑得过通胀（通胀高的那两年只是比普通国债好一些），股灾里也帮不上忙；实际利率是现在几类资产的共同敞口。"
        "研究主管 2026-12-22 定：关闭。</p>"
        "<ul><li>钱荒只有两次；衰退只有两次。</li>"
        "<li>库里没有一级交易商持仓，也没有 TIPS 成交量（纽约联储免费公布，还没下载），看不到谁在被迫卖。</li>"
        "<li>预期通胀是模型估的。CPI 只有季调后的。</li>"
        "<li>议息日只算事先排定的。敏感度是同期关系，不能用来预测。</li>"
        "<li>没有看“便宜之后涨了多少”，没有筛选，没有回测，没有净值曲线。</li></ul>"
        "<p class='small'>数据：FRED（T10YIE、DFII10、DGS10、CPIAUCSL、CPILFESL；圣路易斯联储）；EXPINF10YR 来自克利夫兰联储的"
        "通胀预期模型（经 FRED）；衰退日期和宣布日：NBER；公布日历：库内美国宏观事件表；ETF 日线：yfinance。代码和全部数字在研究库的 "
        "IDEA-063 文件夹。</p>"
    )


def conclusion(s) -> str:
    by = {y["year"]: y for y in s["years"]}
    return (
        "<div class='box'><b>结论（研究主管，2026-12-22）：关闭。研究员也这样建议。</b><ul>"
        "<li><b>想法：</b>通胀补偿异常地低时，是缺钱的人在抛售难卖的通胀保值债，之后会涨回来。</li>"
        "<li><b>数据说：</b>抛售折价是真的，但 22 年只有两次（2008 年 9 月、2020 年 3 月）。其余的“便宜”主要是名义利率自己在降，"
        "这个信号量错了东西。</li>"
        f"<li><b>新看到的，一：</b>TIP 一整年的涨跌看实际利率（相关 {signed(s['year_corr']['d_real'])}），不看当年通胀（"
        f"{signed(s['year_corr']['cpi'])}）；它比普通国债强多少才跟着通胀走（{signed(s['year_corr']['gap_cpi'])}）。2022 年通胀 {pct(by[2022]['cpi'])}，它跌了 {pct(abs(by[2022]['tip']))}（同年 IEF 跌得更多，{pct(abs(by[2022]['ief']))}）。</li>"
        "<li><b>新看到的，二：</b>股市大跌的日子它基本不动，帮不上忙；2022 年以来股票、高收益债和国债都跟着同一个实际利率走，黄金跟得松一些。</li>"
        "<li><b>为什么没有曲线：</b>这张卡停在数据探索。只有两次事件，事先定了不看“便宜之后涨了多少”，没有筛选和回测，"
        "所以没有净值曲线。</li>"
        "<li><b>什么能改变结论：</b>拿到一级交易商的 TIPS 持仓和成交量，能直接看到谁在被迫卖、什么时候卖完。</li></ul></div>"
    )


CSS = """
body{font-family:-apple-system,"PingFang SC",sans-serif;color:#1f2328;margin:0 auto;max-width:900px;padding:12px 14px 60px;line-height:1.65;font-size:15px}
h1{font-size:22px;line-height:1.35}h2{font-size:18px;border-bottom:1px solid #d0d7de;padding-bottom:4px;margin-top:34px}h3{font-size:15px}
.sub,.small{color:#57606a;font-size:13px}.box{border:2px solid #0969da;border-radius:10px;padding:8px 14px;background:#f6f8fa}
.box li{margin:6px 0}.wide{overflow-x:auto;max-width:100%}
table{border-collapse:collapse;font-size:13px;margin:4px 0}th,td{border:1px solid #d0d7de;padding:4px 7px;vertical-align:top}
th{background:#f6f8fa;text-align:left}.tight td{white-space:nowrap}.cap{font-weight:600;margin:18px 0 4px;font-size:14px}
.how,.means{font-size:13.5px;margin:4px 0}.how{color:#57606a}
.toc a{display:inline-block;margin:2px 10px 2px 0;font-size:13.5px}.plotly-graph-div{max-width:100%}
"""


def build() -> Path:
    s = json.loads((HERE / "survey_results.json").read_text())
    body = [
        sec_what(s),
        sec_years(s),
        sec_payout(s),
        sec_dist(s),
        sec_tail(s),
        sec_squeeze(s),
        sec_six(s),
        sec_cycle(s),
        sec_cpi(s),
        sec_announce(s),
        sec_loadings(s),
        sec_returns(),
        sec_advice(),
    ]
    toc = (
        "<div class='toc'><b>目录</b><br>"
        + "".join(f"<a href='#s{n}'>{n} {t}</a>" for n, t in _toc)
        + "</div>"
    )
    html = (
        "<!doctype html><html lang='zh'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>IDEA-063 通胀保值债 · 数据探索</title>"
        f"<style>{CSS}</style>{plotly_script()}</head><body>"
        "<h1>通胀保值债便宜的时候，是有人缺钱，还是市场预期通胀低了（IDEA-063）· 数据探索</h1>"
        "<p class='sub'>2026-12-22 · 数据到 2025-09-30 · 这是探索页，不是回测报告</p>"
        + conclusion(s)
        + toc
        + "".join(body)
        + FIT_LEGENDS
        + "</body></html>"
    )
    OUT.write_text(html + "\n")
    return OUT


if __name__ == "__main__":
    print(
        build(),
        f"{OUT.stat().st_size / 1024:.0f} KB",
        "figures",
        _fig[0],
        "tables",
        _tab[0],
    )

"""G244 page: 货币利差赚的是什么钱 (2026-12-22, researcher session rf-team-g160-bond-state). Reads data/ made by currency_carry.py.

Every number in the conclusion box and in each "说明什么" line is tagged with the saved value it comes from (N); check_page.py
reads the page and the saved file again and shares no code with this file. The page stays on this Mac (CME-derived).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.table_fold import short

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
NAME = "2026-12-22_IDEA-067_货币利差_数据探索.html"
OUT = DATA / NAME
COPY = Path.home() / "PA Investment" / "研究报告" / NAME
J = json.loads((DATA / "results.json").read_text())
INK = "#1f2328"
ROOTS = ["6A", "6B", "6C", "6E", "6J", "6M", "6N", "6S"]
CN = {
    "6A": "澳元",
    "6B": "英镑",
    "6C": "加元",
    "6E": "欧元",
    "6J": "日元",
    "6M": "墨西哥比索",
    "6N": "新西兰元",
    "6S": "瑞士法郎",
}
BLUE, RED, GREY, AMBER = "#0969da", "#cf222e", "#8c959f", "#bf8700"


def value(path: str):
    x = J
    for k in path.split("."):
        x = x[int(k)] if isinstance(x, list) else x[k]
    return x


def N(path: str, fmt: str = "+.1f", scale: float = 1.0, unit: str = "") -> str:
    shown = format(value(path) * scale, fmt) + unit
    return f'<span data-src="{path}" data-fmt="{fmt}" data-scale="{scale}" data-unit="{unit}">{shown}</span>'


def P(path: str, fmt: str = "+.1f") -> str:
    return N(path, fmt, 100, "%")


def read(name: str, **kw) -> pd.DataFrame:
    return pd.read_csv(DATA / name, **kw)


def table(num, title, head, rows, how, means) -> str:
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    tail = (
        f"<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
        if how
        else ""
    )
    return (
        f"<p class='cap'>表 {num}　{title}</p><div class='wide'><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody>"
        f"</table></div>{tail}"
    )


def chart(
    num, title, fig, how, means, height, legend=True, top=44, legend_y=1.0
) -> str:
    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, sans-serif", size=11, color=INK),
        margin=dict(l=8, r=10, t=top, b=30),
        height=height,
        showlegend=legend,
        legend=dict(orientation="h", y=legend_y, x=0, yanchor="bottom"),
        hovermode="closest",
    )
    fig.update_yaxes(automargin=True)
    fig.update_xaxes(automargin=True)
    div = fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        config={"displayModeBar": False, "responsive": True},
    )
    return (
        f"<p class='cap'>图 {num}　{title}</p>{div}<p class='how'><b>怎么看：</b>{how}</p>"
        f"<p class='means'><b>说明什么：</b>{means}</p>"
    )


def one_scale(fig, lo, hi) -> None:
    fig.update_yaxes(range=[lo, hi])


# ------------------------------------------------------------------------------------------------------------ parts
def head_box() -> str:
    a, b, c = J["link_a"], J["link_b"], J["link_c"]
    assert a["holds"] and b["holds"] and c["holds"], "the box says all three links hold"
    return f"""<div class='box'><b>先看这里</b><ol>
<li><b>利差是真的。</b>利率最高的三个货币和最低的三个，每年相差的利息到 2021 年底一般是 {P('link_a.train.median_gap')}，2022 年以后是 {P('link_a.later.median_gap')}；每个月末都不低于 2%。</li>
<li><b>能看到谁在另一头。</b>多数星期里，对冲基金确实站在高利率货币那一边，做市商站在另一边（表 0）。真正付钱的是怕汇率变动、要锁价的公司，这里看不见。</li>
<li><b>风险也是真的。</b>股市最差的那 5% 的日子里，高利率的三个货币当天平均 {P('link_c.all.top', '+.2f')}，低利率的三个 {P('link_c.all.bottom', '+.2f')}；前后两半时间都是这样。</li>
<li><b>要小心：这几乎是一个不动的仓位。</b>墨西哥比索、新西兰元几乎总在高的一头，日元、瑞士法郎、欧元几乎总在低的一头。所以检验读到的，主要是这几个货币这些年走得怎样。<a href='2026-12-23_IDEA-067_货币利差_回测.html'>后来的检验</a>证实了这一点。</li>
<li><b>收到的利差可能被汇率吃掉。</b>到 2021 年底，墨西哥比索每年收到利差 {P('split.train.6M.received')}，汇率这头是 {P('split.train.6M.move', '+.1f')}，合计 {P('split.train.6M.total')}。</li>
</ol></div>"""


def section_intro() -> str:
    return (
        "<h2>1 这笔交易在做什么</h2><p><b>货币利差交易</b>：持有利率高的货币、卖出利率低的货币。汇率不动时，赚的就是两国短期利率之差（下面叫"
        "<b>利差</b>）。这里用八个货币的期货。从近月和下一季合约的价差，可以读出那个国家的利率比美国高多少；正数就是比美国高。"
        "</p><p>故事要成立，得有三个前提：<b>有钱可赚</b>（利差够大）；<b>有人在另一头</b>（看得到谁拿哪一头）；<b>这是担风险的报酬</b>（股市最差的日子里，高利率货币跌得更多）。怎么算成立，在看数据之前就写好了。</p>"
        + table(
            0,
            "这个故事要成立的三个前提",
            ["前提", "问题", "事先写的条件", "结果"],
            [
                ["有钱可赚", "利率最高三个和最低三个差多少", "到 2021 年底，至少一半的月末不低于每年 2%", "成立"],
                ["有人在另一头", "对冲基金和做市商各拿哪一头", "多数星期里，对冲基金拿高利率那头，做市商拿另一头", "成立"],
                ["这是担风险的报酬", "股市最差 5% 的日子", "高利率三个跌得更多，前后两半都是", "成立"],
            ],
            "",
            "",
        )
    )


def section_gaps() -> str:
    g = read("gap_month_end.csv", index_col=0, parse_dates=True) * 100
    other = read("oecd_minus_bill.csv", index_col=0) * 100
    other.index = pd.PeriodIndex(other.index, freq="M").to_timestamp(how="end")
    fig = make_subplots(
        rows=4,
        cols=2,
        subplot_titles=[CN[r] for r in ROOTS],
        vertical_spacing=0.075,
        horizontal_spacing=0.09,
    )
    for i, r in enumerate(ROOTS):
        row, col = i // 2 + 1, i % 2 + 1
        fig.add_trace(
            go.Scatter(
                x=g.index,
                y=g[r],
                name="期货读出的利差",
                line=dict(color=BLUE, width=1.6),
                showlegend=i == 0,
                legendgroup="f",
            ),
            row,
            col,
        )
        if r in other:
            fig.add_trace(
                go.Scatter(
                    x=other.index,
                    y=other[r],
                    name="两国三个月利率相减",
                    line=dict(color=AMBER, width=1.1, dash="dot"),
                    showlegend=i == 0,
                    legendgroup="o",
                ),
                row,
                col,
            )
        else:
            fig.add_annotation(
                text="没有对照数据",
                x=0.98,
                y=0.06,
                xref="x domain",
                yref="y domain",
                xanchor="right",
                showarrow=False,
                font=dict(color=AMBER),
                row=row,
                col=col,
            )
        fig.add_hline(y=0, line=dict(color=GREY, width=0.8), row=row, col=col)
    for i, name in enumerate(fig.layout.annotations[: len(ROOTS)]):
        name.update(
            x=[0, 0.545][i % 2] + 0.006, xanchor="left", yanchor="top", align="left"
        )
    lo, hi = np.floor(min(g.min().min(), other.min().min())), np.ceil(
        max(g.max().max(), other.max().max())
    )
    one_scale(fig, lo, hi)
    rc = J["rates_check"]
    means = (
        f"两条线几乎一起动（相关在 {N('rates_check.6B.correlation', '.2f')} 到 {N('rates_check.6A.correlation', '.2f')} 之间，1 是完全同步）。从期货读出的总是低一点：日元平均差 {P('rates_check.6J.mean_difference', '+.2f')}，瑞士法郎 {P('rates_check.6S.mean_difference', '+.2f')}，欧元 "
        f"{P('rates_check.6E.mean_difference', '+.2f')}，加元只有 {P('rates_check.6C.mean_difference', '+.2f')}。一个原因是两条线用的美元利率不同。日元、瑞郎、欧元差得更多，常见的解释是在外汇市场借美元更贵，这里没有核对。墨西哥和新西兰没有对照数据。"
    )
    assert all(
        v["mean_difference"] < 0 for v in rc.values()
    ), "futures gap below the rates gap"
    return "<h2>2 每个货币的利差，和另一种量法对照</h2>" + chart(
        1,
        "每个货币的利率比美国高多少（每年，%）",
        fig,
        "蓝线是从期货读出的，黄点线是两国三个月利率直接相减，用来核对。线在 0 以上，拿着这个货币能收利差；在 0 以下要倒贴。",
        means,
        980,
        top=92,
        legend_y=1.045,
    )


def section_link_a() -> str:
    t = read("link_a_monthly.csv", index_col=0, parse_dates=True)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=t.index,
            y=t.gap * 100,
            name="最高三个减最低三个的利差",
            line=dict(color=BLUE, width=1.8),
        )
    )
    fig.add_hline(
        y=2,
        line=dict(color=RED, width=1, dash="dash"),
        annotation_text="事先定的线：每年 2%",
        annotation_position="bottom right",
    )
    for a, b, kind in [(p["from"], p["to"], p["kind"]) for p in J["macro"]["phases"]]:
        fig.add_vrect(
            x0=a + "-01",
            x1=b + "-28",
            fillcolor=AMBER if kind == "加息" else BLUE,
            opacity=0.10,
            line_width=0,
            annotation_text=kind,
            annotation_position="top left",
        )
    fig.update_yaxes(title_text="年化，%", rangemode="tozero")
    rows = []
    for y, v in J["link_a"]["by_year"].items():

        def names(xs):
            return "、".join(CN[x.split(":")[0]] for x in xs)

        rows.append(
            [y, f"{v['median_gap'] * 100:.1f}%", names(v["top"]), names(v["bottom"])]
        )
    means = (
        f"利差一直在：最低的月末 {P('link_a.train.min_gap', '.1f')}，2021 年以前一般是 {P('link_a.train.median_gap', '.1f')}。"
        f"2022 年 3 月到 2023 年 7 月美联储加息时，一般是 {N('macro.phases.2.median_gap', '.1f', 1, '%')}；2022 年 1 月到 2025 年 9 月是 "
        f"{P('link_a.later.median_gap', '.1f')}。如果汇率完全不动，这笔交易每冒一份险能拿 {N('link_a.train.median_ratio', '.2f')} 份钱（2022 年以后 {N('link_a.later.median_ratio', '.2f')}）：这是理想情况，不是赚到的钱。"
    )
    return (
        "<h2>3 前提一：有多少钱可赚</h2>"
        + chart(
            2,
            "利率最高三个与最低三个货币的利差（月末）",
            fig,
            "蓝线在红虚线上面，那个月就够格。阴影是美联储加息（黄）和降息（蓝）的阶段。",
            means,
            360,
            legend=False,
        )
        + table(
            1,
            "每年利差最高和最低的常客",
            ["年", "利差中位数", "利率高的一头", "利率低的一头"],
            rows,
            "一行一年。名字按出现月数从多到少。",
            "名单很少换：高的一头是墨西哥比索、新西兰元、澳元（2019 年以后加元、英镑先后换进过），低的一头主要是瑞士法郎、日元、欧元。",
        )
    )


def section_link_b() -> str:
    b = J["link_b"]
    rows = []
    for r in ROOTS:
        m = b["mean_net"][r]
        rows.append(
            [
                CN[r],
                f"{m['lev'] * 100:+.0f}%",
                f"{m['dealer'] * 100:+.0f}%",
                f"{m['am'] * 100:+.0f}%",
                f"{b['share_weeks_lev_long'][r] * 100:.0f}%",
            ]
        )
    d = read("cot.csv", parse_dates=["date"])
    fig = make_subplots(
        rows=2, cols=1, subplot_titles=["日元", "墨西哥比索"], vertical_spacing=0.12
    )
    for i, r in enumerate(["6J", "6M"]):
        x = d[d.root == r]
        for key, label, color in (("lev", "对冲基金", RED), ("dealer", "做市商", BLUE)):
            fig.add_trace(
                go.Scatter(
                    x=x.date,
                    y=x[key] * 100,
                    name=label,
                    line=dict(color=color, width=1.2),
                    showlegend=i == 0,
                    legendgroup=key,
                ),
                i + 1,
                1,
            )
        fig.add_hline(y=0, line=dict(color=GREY, width=0.8), row=i + 1, col=1)
    lo, hi = (
        d[d.root.isin(["6J", "6M"])][["lev", "dealer"]].min().min() * 100,
        d[d.root.isin(["6J", "6M"])][["lev", "dealer"]].max().max() * 100,
    )
    one_scale(fig, np.floor(lo / 10) * 10, np.ceil(hi / 10) * 10)
    fig.update_yaxes(title_text="净头寸/持仓量，%")
    means = f"""共 {N('link_b.weeks', '.0f')} 周。多数星期里，对冲基金确实站在高利率货币那一边，做市商站在另一边。数字在表 2b：它把每周的利差名次和持仓名次对一遍，1 是完全同向，-1 是完全反向。比索上最清楚：对冲基金平均净多 {P('link_b.mean_net.6M.lev', '+.0f')}，资产管理机构净多 {P('link_b.mean_net.6M.am', '+.0f')}，做市商 {P('link_b.mean_net.6M.dealer', '+.0f')}，也就是净空。"""
    who = table(
        "2b",
        "谁站在高利率那一头（每周利差名次和持仓名次的相关）",
        ["谁", "一般的一周", "同向的星期占几成"],
        [
            [
                "八种货币，对冲基金",
                N("link_b.all.lev.median", "+.2f"),
                P("link_b.all.lev.share_above_0", ".0f"),
            ],
            ["八种货币，做市商", N("link_b.all.dealer.median", "+.2f"), "—"],
            ["八种货币，资产管理机构", N("link_b.all.am.median", "+.2f"), "—"],
            [
                "去掉比索，对冲基金",
                N("link_b.without_peso.lev.median", "+.2f"),
                P("link_b.without_peso.lev.share_above_0", ".0f"),
            ],
            [
                "去掉比索，做市商",
                N("link_b.without_peso.dealer.median", "+.2f"),
                P("link_b.without_peso.dealer.share_above_0", ".0f"),
            ],
            [
                "去掉比索，资产管理机构",
                N("link_b.without_peso.am.median", "+.2f"),
                P("link_b.without_peso.am.share_above_0", ".0f"),
            ],
        ],
        "正数是站在高利率那一边，负数是站在另一边。",
        "对冲基金和做市商一正一负；去掉比索以后还是相对，做市商那边弱一些。资产管理机构的正数只来自比索。",
    )
    return (
        "<h2>4 前提二：谁拿哪一头</h2><p>美国监管机构 CFTC 每周公布期货持仓，分成做市商、资产管理机构和对冲基金这几类。这里只看谁拿着什么；当时要晚一周才能知道。</p>"
        + table(
            2,
            "各货币的平均净头寸（占持仓量，2010-06 到 2025-09）",
            ["货币", "对冲基金", "做市商", "资产管理机构", "对冲基金净多的周占比"],
            rows,
            "正数是净多（押该货币涨或收它的利差），负数是净空。",
            "对冲基金在新西兰元、比索、澳元、英镑上平均净多，在日元、加元、欧元、瑞郎上平均净空，和利差高低大体一致。",
        )
        + chart(
            3,
            "日元和比索：持仓随时间",
            fig,
            "两个小图用同一个刻度。红线是对冲基金，蓝线是做市商；两条几乎总是反着走，说明做市商接了另一头。",
            means,
            520,
            top=72,
            legend_y=1.07,
        )
        + who
    )


def section_distribution() -> str:
    d = J["distribution"]
    rows = [
        [
            CN[r],
            f"{v['vol'] * 100:.1f}%",
            f"{v['skew_daily']:+.1f}",
            f"{v['kurt_daily']:.1f}",
            f"{v['skew_monthly']:+.1f}",
            f"{v['kurt_monthly']:.1f}",
            str(v["beyond_4_sigma"]),
        ]
        for r, v in d["currencies"].items()
    ]
    daily = read("returns_daily.csv", index_col=0, parse_dates=True)
    fig = make_subplots(
        rows=4,
        cols=2,
        subplot_titles=[CN[r] for r in ROOTS],
        vertical_spacing=0.06,
        horizontal_spacing=0.09,
    )
    edges = np.arange(-6.25, 6.26, 0.5)
    mid = (edges[:-1] + edges[1:]) / 2
    normal = np.exp(-(mid**2) / 2) / np.sqrt(2 * np.pi) * 0.5
    for i, r in enumerate(ROOTS):
        x = daily[r].dropna()
        z = ((x - x.mean()) / x.std()).clip(-6, 6)
        share = np.histogram(z, bins=edges)[0] / len(z)
        row, col = i // 2 + 1, i % 2 + 1
        fig.add_trace(
            go.Bar(
                x=mid,
                y=share,
                name="实际",
                marker_color=BLUE,
                showlegend=i == 0,
                legendgroup="a",
            ),
            row,
            col,
        )
        fig.add_trace(
            go.Scatter(
                x=mid,
                y=normal,
                name="正态分布",
                line=dict(color=RED, width=1.4),
                showlegend=i == 0,
                legendgroup="n",
            ),
            row,
            col,
        )
    fig.update_yaxes(type="log", range=[-4.3, -0.5], tickformat=".2~%")
    events = {
        ("2011-09-06", "6S"): "瑞士央行宣布欧元兑瑞郎下限",
        ("2016-06-24", "6B"): "英国脱欧公投结果",
        ("2016-11-09", "6M"): "美国大选",
        ("2025-04-04", "6A"): "对等关税后的抛售",
        ("2020-03-09", "6M"): "油价暴跌、疫情抛售",
        ("2024-06-07", "6M"): "墨西哥大选后一周",
        ("2011-08-11", "6S"): "瑞士央行放风要盯住欧元",
        ("2020-03-18", "6B"): "美元荒",
        ("2015-01-15", "6S"): "瑞士央行取消下限",
        ("2011-08-09", "6S"): "欧债危机，避险买瑞郎",
        ("2020-03-25", "6M"): "美国刺激法案前后反弹",
        ("2022-12-20", "6J"): "日本央行放宽收益率控制",
        ("2025-04-10", "6S"): "关税暂缓次日，避险买瑞郎",
        ("2022-06-16", "6S"): "瑞士央行意外加息",
        ("2016-06-24", "6J"): "脱欧当天避险买日元",
        ("2020-03-26", "6M"): "反弹",
    }
    worst = [
        [
            kind,
            x["date"],
            CN[x["root"]],
            f"{x['ret'] * 100:+.1f}%",
            events.get((x["date"], x["root"]), ""),
        ]
        for kind, key in (("最差", "worst"), ("最好", "best"))
        for x in d[key][:5]
    ]
    means = (
        "最大的单日多是政策、政治事件或市场恐慌：瑞郎在 2015-01-15 一天涨 "
        f"{P('distribution.best.0.ret', '.0f')}（{N('distribution.best.0.sigmas', '.0f')} 个标准差），英镑脱欧公投后一天 {P('distribution.worst_sigmas.0.ret')}，"
        f"比索美国大选后 {P('distribution.worst.2.ret')}。按月看，墨西哥比索最偏向大跌一侧：月收益偏度 "
        f"{N('distribution.currencies.6M.skew_monthly')}。日元反过来，日偏度为正（{N('distribution.currencies.6J.skew_daily')}）。"
    )
    return (
        "<h2>5 收益分布和尾部</h2><p>每个货币单独看，收益是拿着期货合约、对美元的收益。<b>偏度</b>为负，是大跌比大涨多；<b>峰度</b>越高，极端的日子越多，0 是普通的钟形分布。</p>"
        + short(
            table(
                3,
                "各货币的波动、偏度、峰度（2010-06 到 2025-09）",
                ["货币", "年化波动", "日偏度", "日峰度", "月偏度", "月峰度", "超过 4 个标准差的天数"],
                rows,
                "钟形分布的偏度和峰度都是 0，超过 4 个标准差大约 60 年才轮到一天。",
                "八个货币的极端日子都比钟形分布多。瑞郎的极端日子主要就是央行放弃汇率下限那一天，2015 年 1 月 15 日；去掉它，仍然比钟形分布多得多。",
            ),
            keep=[0, 1, 2, 3, 6],
        )
        + chart(
            4,
            "每天的涨跌怎么分布（和钟形曲线比）",
            fig,
            "纵轴是对数：每往下一格少十倍，这样尾部看得见。蓝柱高出红线的地方，是正态分布低估的极端日子；两端的柱子收纳 6 个标准差以外的日子。",
            "两端蓝柱都明显高于红线，尤其是日元、比索、英镑。",
            820,
            top=72,
            legend_y=1.04,
        )
        + table(
            4,
            "最差和最好的五天",
            ["", "日期", "货币", "当天", "发生了什么"],
            worst,
            "事件是按日期对照的说明，日期和涨跌幅从数据里读出。",
            means,
        )
    )


def section_link_c() -> str:
    c = J["link_c"]
    rows = [
        [
            label,
            str(c[k]["days"]),
            f"{c[k]['spy'] * 100:+.2f}%",
            f"{c[k]['top'] * 100:+.2f}%",
            f"{c[k]['bottom'] * 100:+.2f}%",
            f"{c[k]['share_top_below'] * 100:.0f}%",
        ]
        for k, label in (("all", "全部"), ("first_half", "前一半"), ("second_half", "后一半"))
    ]
    per = c["per_currency"]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=[CN[r] for r in ROOTS],
            x=[per[r]["mean_worst_days"] * 100 for r in ROOTS],
            orientation="h",
            marker_color=BLUE,
        )
    )
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title_text="股市最差 5% 日子里的当日平均涨跌，%")
    rows2 = [
        [
            CN[r],
            f"{per[r]['corr_calm']:+.2f}",
            f"{per[r]['corr_stress']:+.2f}",
            f"{per[r]['share_up_worst_days'] * 100:.0f}%",
        ]
        for r in ROOTS
    ]
    means = (
        f"高利率三个在 {P('link_c.all.share_top_below', '.0f')} 的坏日子里跌得比低利率三个多。单看货币：比索平均 {P('link_c.per_currency.6M.mean_worst_days', '+.2f')}，"
        f"澳元 {P('link_c.per_currency.6A.mean_worst_days', '+.2f')}，日元 {P('link_c.per_currency.6J.mean_worst_days', '+.2f')}（"
        f"{P('link_c.per_currency.6J.share_up_worst_days', '.0f')} 的坏日子上涨），瑞郎 {P('link_c.per_currency.6S.mean_worst_days', '+.2f')}。"
        "这像卖保险：平时收钱，股市出事时赔。"
    )
    return "<h2>6 前提三：股市最差的日子</h2><p>取标普 500 ETF（SPY）当日跌幅最大的 5% 交易日，看上个月末利差最高和最低的三个货币当天怎样。" "期货结算比股市收盘早约一小时。</p>" + table(
        5,
        "股市最差 5% 的日子：高利率三个和低利率三个当天平均涨跌",
        ["样本", "天数", "SPY 平均", "利率高的三个", "利率低的三个", "高利率跌得更多的天数"],
        rows,
        f"负数是跌。门槛：SPY 当天跌超过 {abs(c['cut']) * 100:.1f}%。前后两半在 {c['middle_date']} 分开。",
        "前后两半一样：高利率货币跟着股市跌，低利率货币基本不动。",
    ) + chart(
        5,
        "各货币在股市坏日子里的当日平均涨跌",
        fig,
        "向左是跟着股市跌，向右是逆着涨。排列和利差高低无关。",
        means,
        340,
        legend=False,
    ) + table(
        6,
        "与 SPY 日收益的相关：平静期和紧张期",
        ["货币", "平静期", "紧张期", "坏日子里上涨的比例"],
        rows2,
        "紧张期指 SPY 前 21 天波动最高的两成日子。相关越高，越像股票风险。",
        "澳元、比索、加元、新西兰元和股市同涨同跌，紧张时更紧；日元是负相关，瑞郎接近零。",
    )


def section_squeezes() -> str:
    s = read("squeezes.csv", index_col=0, parse_dates=True)
    keys = [
        ("2015-08", "2015 年 8 月"),
        ("2020-03", "2020 年 3 月"),
        ("2024-07", "2024 年夏"),
    ]
    lines = [*ROOTS, "SPY"]
    fig = make_subplots(
        rows=len(lines),
        cols=3,
        column_titles=[k[1] for k in keys],
        shared_xaxes=True,
        shared_yaxes=True,
        vertical_spacing=0.012,
        horizontal_spacing=0.025,
    )
    for i, r in enumerate(lines):
        name = CN.get(r, "标普500")
        for j, (k, _) in enumerate(keys):
            x = s[s.window == k]
            line = dict(color=GREY if r == "SPY" else BLUE, width=1.4)
            fig.add_trace(
                go.Scatter(x=x.index, y=x[r], line=line, showlegend=False, name=name),
                i + 1,
                j + 1,
            )
            fig.add_hline(
                y=100,
                line=dict(color=GREY, width=0.7, dash="dot"),
                row=i + 1,
                col=j + 1,
            )
        fig.update_yaxes(
            title_text=name.replace("墨西哥", "").replace("士法", ""),
            title_standoff=2,
            row=i + 1,
            col=1,
        )
    one_scale(
        fig,
        np.floor(s[lines].min().min() / 5) * 5,
        np.ceil(s[lines].max().max() / 5) * 5,
    )
    fig.update_xaxes(tickformat="%m-%d", nticks=2, tickangle=-60)
    means = (
        f"2020 年 3 月最狠：比索最深 {N('squeezes.2020-03.6M.low', '+.0f', 1, '%')}，SPY {N('squeezes.2020-03.SPY.low', '+.0f', 1, '%')}。"
        f"2024 年夏天是日元套息平仓：日元最高 {N('squeezes.2024-07.6J.high', '+.0f', 1, '%')}，比索最深 {N('squeezes.2024-07.6M.low', '+.0f', 1, '%')}。"
        f"2015 年 8 月日元 {N('squeezes.2015-08.6J.end', '+.0f', 1, '%')}，比索 {N('squeezes.2015-08.6M.end', '+.0f', 1, '%')}。三次里日元都涨、墨西哥比索都跌。"
    )
    return "<h2>7 三次挤兑，逐日看</h2>" + chart(
        6,
        "各货币期货价格，窗口首日 = 100",
        fig,
        "一列是一次事件，一行一个货币，全部同一纵轴。虚线是起点 100。三个窗口的首末日："
        + "、".join(
            f"{J['squeezes'][k]['first']} 到 {J['squeezes'][k]['last']}" for k, _ in keys
        )
        + "。涨跌幅都从首日算起，换一个首日数字会变（2015 年那次比索尤其如此）。",
        means,
        1100,
        legend=False,
    )


def section_split() -> str:
    s = J["split"]
    rows = []
    for r in ROOTS:
        a, b = s["train"][r], s["later"][r]
        rows.append(
            [
                CN[r],
                *[
                    f"{x[k] * 100:+.1f}%"
                    for x in (a, b)
                    for k in ("received", "move", "total")
                ],
            ]
        )
    fig = make_subplots(
        rows=2,
        cols=1,
        subplot_titles=["2010-06 到 2021-12", "2022-01 到 2025-09"],
        vertical_spacing=0.14,
    )
    for i, w in enumerate(["train", "later"]):
        for key, label, color in (
            ("received", "收到的利差", AMBER),
            ("move", "汇率变动", GREY),
            ("total", "合计", BLUE),
        ):
            fig.add_trace(
                go.Bar(
                    x=[CN[r] for r in ROOTS],
                    y=[s[w][r][key] * 100 for r in ROOTS],
                    name=label,
                    marker_color=color,
                    showlegend=i == 0,
                    legendgroup=key,
                ),
                i + 1,
                1,
            )
    vals = [s[w][r][k] * 100 for w in s for r in ROOTS for k in s[w][r]]
    one_scale(fig, np.floor(min(vals)) - 0.5, np.ceil(max(vals)) + 0.5)
    fig.update_yaxes(title_text="每年，%")
    fig.update_layout(barmode="group")
    means = (
        f"2021 年以前，八个里多数合计为负或接近零，汇率那一块多数是负的（美元走强）。比索收到 {P('split.train.6M.received')}、汇率 {P('split.train.6M.move')}。"
        f"2022 年以后比索合计 {P('split.later.6M.total')}，日元 {P('split.later.6J.total')}（其中利差 {P('split.later.6J.received')}，其余是贬值）。"
    )
    return (
        "<h2>8 每个货币实际拿到了什么</h2><p>把单个货币的总收益拆成两块：收到的利差，和其余部分（汇率变动，里面还含曲线移动的小影响）。"
        "</p>"
        + table(
            7,
            "每年平均（%），对美元",
            [
                "货币",
                "收利差 10–21",
                "汇率 10–21",
                "合计 10–21",
                "收利差 22–25",
                "汇率 22–25",
                "合计 22–25",
            ],
            rows,
            "收利差 + 汇率 = 合计。用对数收益，除以年数。",
            "2021 年以前，比索的利差几乎全部、澳元的不少被贬值抵消，新西兰元没有。",
        )
        + chart(
            7,
            "拆开看",
            fig,
            "黄柱是收到的利差，灰柱是汇率，蓝柱是合计。上下两个小图同一纵轴。",
            means,
            600,
            top=72,
            legend_y=1.06,
        )
    )


def section_persistence() -> str:
    ranks = read("ranks.csv", index_col=0)
    fig = go.Figure(
        go.Heatmap(
            z=ranks[ROOTS].T.values,
            x=pd.PeriodIndex(ranks.index, freq="M").to_timestamp(),
            y=[CN[r] for r in ROOTS],
            colorscale=[[0, "#f6f8fa"], [1, "#0a3069"]],
            zmin=1,
            zmax=8,
            colorbar=dict(
                title="名次", tickvals=[1, 8], ticktext=["1 最低", "8 最高"], thickness=10
            ),
        )
    )
    fig.update_yaxes(autorange="reversed")
    p = J["persistence"]
    rows = [[f"{k} 个月", f"{v:.2f}"] for k, v in p["rank_autocorrelation"].items()]
    rows2 = [
        [
            CN[r],
            f"{p['share_top3'][r] * 100:.0f}%",
            f"{p['share_bottom3'][r] * 100:.0f}%",
        ]
        for r in ROOTS
    ]
    means = f"名次极少变：平均每年只有 {N('persistence.new_in_top3_per_year', '.1f')} 个货币新进前三。拿它和“过去 12 个月谁涨得多”的名次比，相关只有 {N('persistence.momentum_rank_correlation', '+.2f')}（{P('persistence.momentum_share_positive', '.0f')} 的月份为正），两个信号大部分不同。"
    return (
        "<h2>9 名次能保持多久，和动量有多像</h2>"
        + chart(
            8,
            "每个月末各货币的利差名次",
            fig,
            "一行一个货币，颜色越深利差名次越高。整行颜色几乎不变，说明仓位几乎不动。",
            means,
            360,
            legend=False,
        )
        + table(8, "利差名次与若干个月后名次的相关", ["相隔", "相关"], rows, "1 表示名次完全没变。", "一年后名次几乎还是原样。")
        + table(
            9,
            "有几成月份排在最高三个、最低三个",
            ["货币", "最高三个", "最低三个"],
            rows2,
            "按月末。",
            "比索、新西兰元几乎一直在最高三个里；日元、瑞郎一直在最低三个里。",
        )
    )


def section_macro() -> str:
    m = read("macro.csv", index_col=0)
    x = pd.PeriodIndex(m.index, freq="M").to_timestamp()
    fig = make_subplots(
        rows=3,
        cols=1,
        subplot_titles=["最高三个减最低三个的利差（%）", "美国两年期收益率（%）", "美国通胀，同比（%）"],
        vertical_spacing=0.09,
    )
    for i, col in enumerate(["gap", "DGS2", "inflation"]):
        fig.add_trace(
            go.Scatter(
                x=x, y=m[col], line=dict(color=BLUE, width=1.5), showlegend=False
            ),
            i + 1,
            1,
        )
        fig.add_vrect(
            x0="2020-02-01",
            x1="2020-04-30",
            fillcolor=RED,
            opacity=0.18,
            line_width=0,
            row=i + 1,
            col=1,
        )
    means = (
        f"利差的宽窄跟着美国两年期收益率走：两条线的高低相关 {N('macro.corr_gap_dgs2', '+.2f')}，每月的变化相关只有 "
        f"{N('macro.corr_gap_dgs2_changes', '+.2f')}（两条线都走得很慢，高低的相关容易偏大）。跟通胀的相关弱一些（{N('macro.corr_gap_inflation', '+.2f')}）。"
        "样本里只有一次 NBER 衰退（2020-02 到 2020-04，宣布于 2020-06），不够讲“衰退里会怎样”。"
    )
    return "<h2>10 宏观：利差跟着什么走</h2>" + chart(
        9,
        "利差、美国两年期收益率、通胀",
        fig,
        "三个小图各自一个纵轴。红色竖条是 NBER 认定的衰退。",
        means,
        640,
        legend=False,
    )


def section_end() -> str:
    return (
        "<h2>11 站得住的、站不住的</h2><ul>"
        "<li><b>站得住：</b>利差长期存在；对冲基金拿高利率一头；高利率货币在股市坏日子里跌得多，低利率货币反而稳或涨。故事的三个前提在数据里都看得到；这份风险给的报酬够不够，看<a href='2026-12-23_IDEA-067_货币利差_回测.html'>后来的检验</a>：没过。</li>"
        "<li><b>站不住或没证实：</b>谁在付钱（套保者）在期货持仓里看不到；排名几乎固定，样本实际上是六个货币的一段历史；"
        "到 2021 年底，比索收到的利差被汇率全部抵消。</li></ul>"
        "<h2>12 给别的想法（只记下，没有检验）</h2><ol>"
        "<li><b>日元、瑞郎当股票仓位的保护。</b>坏日子里日元多数上涨。代价是平时利差为负（日元 2021 年以前每年 "
        f"{P('split.train.6J.received')}，2022 年以后 {P('split.later.6J.received')}），要把这个代价算进去。</li>"
        "<li><b>看利差的变化，不看水平。</b>水平几乎不动；两国利差在扩大还是收窄，是另一个会动的信号。</li>"
        "<li><b>波动突升时减高利率货币。</b>三次挤兑里比索、新西兰元都跌过；能不能事先看出来是另一个题目。</li></ol>"
    )


def section_method() -> str:
    filled = J["filled_month_ends"]
    assert filled == [
        {"date": "2013-12-31", "root": "6M"}
    ], "the text names the one filled month-end"
    return (
        "<h2>13 数据和出处</h2><details><summary>点开看</summary><ul>"
        "<li>期货：CME 货币期货（Databento，核对过），2010-06 到 2025-09；2010 年以前和 2025 年 9 月以后的没有看，留着以后检验。</li>"
        "<li>利率：FRED 上的 OECD 三个月利率（六国，核对过）、美国国库券、两年期、通胀、联邦基金利率。持仓：CFTC 金融期货持仓（核对过）。股市：SPY（Yahoo，核对过）。</li>"
        "<li>利差=近月与下一季月期货价差的年化对数，记在结算价所属的交易日上。比索在 2013-12-31 没有结算价（供应商缺口），"
        "这个月末用它此前最近一个结算价（最多回看 5 个交易日）。</li>"
        "<li>这一页没有算这笔交易赚多少，也没有扣成本。第 8 节按货币拆开的收益，已经算作看过一次收益，如实记下。</li>"
        "<li>事件说明按日期对照，没有逐条查新闻原文；“在外汇市场借美元更贵”这个解释没有用数据核对。</li><li>卡片 IDEA-067；研究员会话 rf-team-g160-bond-state，任务 G244；含期货结算价算出的数，所以只留在本机。</li></ul></details>"
    )


def main() -> None:
    css = (
        "body{font-family:-apple-system,'PingFang SC',sans-serif;max-width:1080px;margin:16px auto;padding:0 14px;color:#1f2328;line-height:1.65;overflow-wrap:anywhere;background:#fff}"
        "h1{font-size:1.35em}h2{font-size:1.18em;margin-top:1.8em;border-bottom:1px solid #d0d7de;padding-bottom:4px}"
        ".wide{overflow-x:auto;-webkit-overflow-scrolling:touch}table{border-collapse:collapse;width:100%;margin:6px 0;font-size:.85em}"
        "th,td{border:1px solid #d0d7de;padding:4px 7px;text-align:left;vertical-align:top;overflow-wrap:normal;min-width:4em}th{background:#f6f8fa}"
        "td:first-child,th:first-child{position:sticky;left:0;background:#f6f8fa;min-width:5em}"
        ".cap{font-weight:600;margin:16px 0 2px}.kind{color:#57606a;font-size:.85em}.how,.means{font-size:.92em;margin:3px 0}"
        ".box{border-left:4px solid #0969da;background:#f0f6ff;padding:8px 14px;margin:12px 0}.plotly-graph-div{max-width:100%}"
    )
    parts = [
        head_box(),
        section_intro(),
        section_gaps(),
        section_link_a(),
        section_link_b(),
        section_distribution(),
        section_link_c(),
        section_squeezes(),
        section_split(),
        section_persistence(),
        section_macro(),
        section_end(),
        section_method(),
    ]
    title = "买高利率货币、卖低利率货币，赚的是什么钱？利差是真的，风险也是真的"
    html = (
        '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{title}</title><style>{css}</style>{plotly_script()}</head><body><h1>{title}</h1>"
        "<p class='kind'>探索 · 2026-12-22 · 数据到 2025-09 · 只在本机看</p>"
        + "\n".join(parts)
        + "</body></html>"
    )
    for path in (OUT, COPY):
        path.parent.mkdir(exist_ok=True)
        path.write_text(html + "\n")
        print("wrote", path, f"{len(html) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()

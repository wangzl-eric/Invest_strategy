"""The Chinese exploration page of IDEA-072 (goal G267): the tables of survey.py and the saved checks and looks.

No look is run here: rank ICs are read from p7_looks.json. Data to 2025-09-30.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import survey
import yaml
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import plotly_script

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / "2026-12-22_IDEA-072_类别内的动量_数据探索.html"
INK = "#1f2328"
GREY = "#8c959f"
CLASS = survey.NAMES
ORDER = list(CLASS)
COLOR = dict(
    zip(ORDER, ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"])
)
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
_fig, _tab, _toc = [0], [0], []


def num(x, d: int = 2) -> str:
    return "—" if x is None or pd.isna(x) else f"{x:.{d}f}"


def signed(x, d: int = 2) -> str:
    return "—" if x is None or pd.isna(x) else f"{x:+.{d}f}"


def pct(x, d: int = 0) -> str:
    return "—" if x is None or pd.isna(x) else f"{x * 100:.{d}f}%"


def h2(title: str) -> str:
    n = len(_toc) + 1
    _toc.append((n, title))
    return f"<h2 id='s{n}'>{n}　{title}</h2>"


def table(title, head, rows, how, means, tight=False) -> str:
    _tab[0] += 1
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (
        f"<p class='cap'>表 {_tab[0]}　{title}</p><div class='wide'><table class='{'tight' if tight else ''}'>"
        f"<thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>"
        f"<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
    )


def chart(title, fig, how, means, height, legend=True, top=14) -> str:
    _fig[0] += 1
    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, sans-serif", size=11, color=INK),
        margin=dict(l=8, r=8, t=top, b=30),
        height=height,
        showlegend=legend,
        legend=dict(orientation="h", x=0, yref="container", y=0.995, yanchor="top"),
        hovermode="closest",
    )
    if legend:
        fig.update_layout(margin=dict(t=max(top, 52)))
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


def recessions() -> list:
    nber = yaml.safe_load((ROOT / "knowledge/shared/eda/nber_cycles.yaml").read_text())
    out = []
    for c in nber["recessions"]:
        a = pd.Timestamp(str(c["peak"])[:7] + "-01") + pd.offsets.MonthBegin(1)
        b = pd.Timestamp(str(c["trough"])[:7] + "-01") + pd.offsets.MonthEnd(1)
        if b >= pd.Timestamp("2001-01-01"):
            out.append((a, b))
    return out


def panels(
    frame: pd.DataFrame, titles: list, name: str, shade: bool = False
) -> go.Figure:
    """Six small charts, one per class, all on the same vertical scale."""
    fig = make_subplots(
        rows=3,
        cols=2,
        subplot_titles=titles,
        shared_yaxes="all",
        shared_xaxes="all",
        vertical_spacing=0.08,
        horizontal_spacing=0.04,
    )
    for i, c in enumerate(ORDER):
        r, k = i // 2 + 1, i % 2 + 1
        s = frame[c].dropna()
        fig.add_trace(
            go.Scatter(
                x=s.index,
                y=s.round(4),
                mode="lines",
                line=dict(color=BLUE, width=1.4),
                name=CLASS[c],
                hovertemplate="%{x|%Y-%m}：%{y}<extra>" + CLASS[c] + name + "</extra>",
            ),
            row=r,
            col=k,
        )
        fig.add_hline(y=0, line=dict(color=GREY, width=0.8), row=r, col=k)
        if shade:
            for a, b in recessions():
                fig.add_vrect(
                    x0=a, x1=b, fillcolor=GREY, opacity=0.18, line_width=0, row=r, col=k
                )
    fig.update_annotations(font_size=11)
    fig.update_xaxes(range=["2001-01-01", "2025-09-30"])
    return fig


def saved() -> tuple:
    rows = {r["check"]: r for r in json.loads((HERE / "eda_results.json").read_text())}
    looks = {r["look_id"]: r for r in json.loads((HERE / "p7_looks.json").read_text())}
    return rows, looks


def conclusion() -> str:
    return (
        "<div class='box'><b>结论：关闭（研究主管 2026-12-22 定）。</b><ul>"
        "<li><b>想法：</b>同一类资产里（比如都是利率 ETF），过去一年涨得最多的（跳过最近一个月），下个月继续跑赢同类，因为钱是慢慢追过去的。</li>"
        "<li><b>数据说：</b>方向对，但小到和零分不开。训练期（到 2021-12-31）类内名次和下个月收益的排序相关是 +0.009，和零分不开（t 0.50；t 是平均数除以误差，过 2 才算看得清），是计划里写的 0.0185 的一半。</li>"
        "<li><b>比“一张大名单”多出来的部分是负的：</b>−0.030（t −2.37）。两种排名不一致时，“弱类别里最好的”输给了“强类别里中不溜的”。按事先定的规矩，这一条就要关闭。</li>"
        "<li><b>类里的“赢家”很大程度上跟着市场风险走：</b>债券涨过之后，利率类的赢家是长久期；跌过之后是短久期。</li>"
        "<li><b>没看到钱跟着来：</b>名次出来以后，赢家和输家的成交额变化几乎一样（对数差 +0.001，t 0.1）。这是成交额，不是申购赎回；库里没有基金份额数据。</li>"
        "<li><b>为什么没有曲线：</b>没有做筛选，也没有回测。事先定的规矩是第二次看收益不大于 0 就停在这里；再画一条“赢家减输家”的净值线等于多看一次收益，而这本账不会有人去做。</li>"
        "<li><b>什么能改变结论：</b>先把大盘的影响从每只基金里扣掉再排名（论文里叫残差动量）。那是一张新卡，不在本卡里做。</li></ul></div>"
    )


def sec_idea() -> str:
    return (
        h2("想法是什么")
        + "<p>104 只 ETF 分成六类。每个月末，在<b>每一类内部</b>按过去 12 个月、跳过最近 1 个月的涨幅排名（叫 12-1），"
        "买各类前三分之一。对照的做法是把 104 只放进<b>一张大名单</b>里排名。论文里股票和期货的类内动量是有的；这张卡问的是 ETF 上有没有。</p>"
        "<p><b>谁付钱：</b>钱在消息出来几个月后才追进一类里涨得好的基金，早拿着的人赚这段。<b>什么时候失灵：</b>熊市之后的反弹、"
        "资金面突然收紧、高波动时一类东西一起动、这个做法太多人用。</p>"
    )


def sec_winner(s) -> str:
    out = h2("类里的“赢家”到底是什么")
    mean, updown = s["meaning"]["abs"], s["meaning"]["updown"]
    counts = s["counts"]
    chance = {}
    for c in ORDER:
        n = counts[c][counts[c] >= 4]
        chance[c] = float(np.sqrt(2 / (np.pi * (n - 1))).mean())
    fig = go.Figure()
    for key, label, color in (
        ("beta_spy", "对 SPY 的敏感度", BLUE),
        ("beta_ief", "对 IEF（中期国债）的敏感度", ORANGE),
        ("vol", "波动率", AQUA),
    ):
        fig.add_trace(
            go.Bar(
                x=[CLASS[c] for c in ORDER],
                y=[round(mean.loc[c, key], 3) for c in ORDER],
                name=label,
                marker_color=color,
            )
        )
    fig.add_trace(
        go.Scatter(
            x=[CLASS[c] for c in ORDER],
            y=[round(chance[c], 3) for c in ORDER],
            mode="markers",
            marker=dict(symbol="line-ew", size=30, line=dict(width=2.5, color=INK)),
            name="两个无关的排名平均也有这么大",
        )
    )
    fig.update_yaxes(range=[0, 0.8])
    fig.update_layout(barmode="group", bargap=0.25)
    out += chart(
        "名次和基金自身特征有多像（每个月末排序相关的绝对值，再取平均）",
        fig,
        "柱子越高，说明类内名次和这个特征越是一回事（不管正负）。黑色短横是基金数这么少时，纯属碰巧也会有的大小。特征都用过去 252 天。",
        "利率类最明显（0.70，碰巧是 0.31）：名次很大程度上就是久期。其余各类也明显高于碰巧的水平。类内名次在很大程度上是在按“带多少市场风险”排。",
        360,
        top=70,
    )
    fig = go.Figure()
    for key, label, color in (
        ("up", "这一类的大盘过去涨了", BLUE),
        ("down", "大盘过去跌了", ORANGE),
    ):
        fig.add_trace(
            go.Bar(
                x=[CLASS[c] for c in ORDER],
                y=[round(updown.loc[c, key], 3) for c in ORDER],
                name=label,
                marker_color=color,
            )
        )
    fig.update_yaxes(range=[-0.8, 0.8], zeroline=True)
    fig.update_layout(barmode="group")
    out += chart(
        "正负号跟着大盘翻（名次和敏感度的排序相关，带正负）",
        fig,
        "正数：赢家是敏感度高的基金；负数：赢家是敏感度低的。利率类看对 IEF 的敏感度，其余看对 SPY 的。涨跌按排名用的那 11 个月算。",
        "大盘跌过之后，每一类的赢家都偏向敏感度低的那几只。利率和信用在涨过之后又翻成偏高敏感度。所以名单不是固定的“强者”，它跟着上一年大盘的方向换边。",
        340,
    )
    out += table(
        "上图的数字",
        ["类别", "参照", "大盘涨过之后", "大盘跌过之后", "月末数（涨 / 跌）"],
        [
            [
                CLASS[c],
                updown.loc[c, "yardstick"],
                signed(updown.loc[c, "up"]),
                signed(updown.loc[c, "down"]),
                f"{int(updown.loc[c, 'months_up'])} / {int(updown.loc[c, 'months_down'])}",
            ]
            for c in ORDER
        ],
        "和图一样，列出数字和每种情况有多少个月末。",
        "信用类跌过之后只有 30 个月末，这一格最不牢。",
    )
    series = s["meaning"]["series"]
    frame = pd.DataFrame(
        {
            c: series[(c, "beta_ief" if survey.YARDSTICK[c] == "IEF" else "beta_spy")]
            .rolling(12, min_periods=6)
            .mean()
            for c in ORDER
        }
    )
    fig = panels(
        frame,
        [f"{CLASS[c]}（{survey.YARDSTICK[c]}）" for c in ORDER],
        "",
        shade=True,
    )
    fig.update_yaxes(range=[-1, 1])
    out += chart(
        "同一个相关，按时间看（过去 12 个月的平均）",
        fig,
        "六张小图同一个纵轴。0 以上赢家偏高敏感度，0 以下偏低。灰底是美国衰退期。",
        "翻边不是一两次，而是反复发生，衰退前后并不比平时更猛。拿着这张名单的人，实际拿的是“上一年的方向继续”。",
        640,
        legend=False,
        top=28,
    )
    return out


def sec_who(s) -> str:
    out = h2("赢家和输家是谁，能当多久")
    w, m = s["winners"], s["ctx"].m
    rows, labels, marks = [], [], []
    for c, names in survey.within.members(m.cls).items():
        block = w.loc[[n for n in names if n in w.index]]
        block = block.loc[block.mean(axis=1).sort_values(ascending=False).index]
        marks.append((len(labels), len(labels) + len(block), CLASS[c]))
        labels += list(block.index)
        rows.append(block)
    z = pd.concat(rows)
    fig = go.Figure(
        go.Heatmap(
            z=z.round(2).values,
            x=[str(y) for y in z.columns],
            y=labels,
            zmin=-1,
            zmax=1,
            colorscale=[[0, "#b2182b"], [0.5, "#f0efec"], [1, "#2166ac"]],
            colorbar=dict(
                title="", thickness=8, tickvals=[-1, 0, 1], ticktext=["输", "中", "赢"]
            ),
            hovertemplate="%{y} %{x}：%{z}<extra></extra>",
        )
    )
    for a, b, name in marks:
        fig.add_hline(y=a - 0.5, line=dict(color=INK, width=1.2))
        fig.add_annotation(
            x=1,
            xref="paper",
            y=labels[a],
            text=name,
            showarrow=False,
            xanchor="right",
            font=dict(size=11, color=INK),
            bgcolor="rgba(255,255,255,0.85)",
        )
    fig.update_yaxes(autorange="reversed", tickfont=dict(size=11), dtick=1)
    fig.update_xaxes(side="top")
    out += chart(
        "每一年每只基金当赢家还是当输家",
        fig,
        "每格是这一年里这只基金在本类前三分之一的月份比例，减去在后三分之一的比例。深蓝：整年是赢家；深红：整年是输家。黑线分类别。空白是还没有数据。",
        "颜色成片，但隔几年就换色：没有哪只基金长期当赢家，也没有哪只长期当输家。",
        1180,
        legend=False,
        top=8,
    )
    st = s["stays"]
    fig = go.Figure()
    for c in ORDER:
        fig.add_trace(
            go.Scatter(
                x=["1 个月", "3 个月", "6 个月", "12 个月"],
                y=[round(st.loc[c, h], 3) for h in (1, 3, 6, 12)],
                mode="lines+markers",
                name=CLASS[c],
                line=dict(color=COLOR[c], width=2),
                marker=dict(size=8),
            )
        )
    fig.add_hline(
        y=1 / 3,
        line=dict(color=GREY, dash="dash"),
        annotation_text="随便抽是 1/3",
        annotation_position="bottom left",
    )
    fig.update_yaxes(range=[0, 0.9], tickformat=".0%")
    out += chart(
        "这个月的赢家，过几个月还是赢家的比例",
        fig,
        "横轴是往后几个月，纵轴是还在本类前三分之一的比例。虚线是纯碰巧的水平。",
        "一个月后约八成，半年约一半，一年后回到碰巧附近。名单换得不快，所以交易不多；但一年左右就整个换了一遍。",
        340,
        top=70,
    )
    out += table(
        "上图的数字",
        ["类别", "1 个月", "3 个月", "6 个月", "12 个月"],
        [[CLASS[c]] + [pct(st.loc[c, h]) for h in (1, 3, 6, 12)] for c in ORDER],
        "和图一样。",
        "六类几乎一个样。名次能维持本身不说明能赚钱：相邻两个月末的 11 个月窗口有 10 个月是重叠的。",
    )
    return out


def sec_spread(s) -> str:
    out = h2("类里拉得开吗，有没有东西可排")
    spr = s["spread"]
    fig = panels(spr.where(s["counts"] >= 3), [CLASS[c] for c in ORDER], "")
    fig.update_yaxes(tickformat=".0%", range=[0, 0.7])
    out += chart(
        "同一类基金的 12-1 收益差多远（标准差）",
        fig,
        "每个月末，一类里各只基金过去 11 个月收益的标准差。越高，第一名和最后一名差得越多。六张图同一个纵轴。",
        "商品和行业拉得开，利率、信用、美国风格大部分时间贴着底。后三类里排名次，名次之间没多少差别。2020–2021 年六类同时变宽；2008–2009 年变宽的主要是商品和信用。",
        620,
        legend=False,
        top=28,
    )
    out += table(
        "中位数",
        ["类别", "基金数（2021 年起）", "收益标准差中位数", "开始能排名的月份"],
        [
            [
                CLASS[c],
                s["audit"]["by_class"][c]["funds"],
                pct(spr[c].where(s["counts"][c] >= 3).median(), 1),
                s["first_month"][c],
            ]
            for c in ORDER
        ],
        "“开始能排名”是这一类第三只基金有了一年多历史的月份。",
        "利率类前三分之一只有两三只基金，一只的意外就是整类的结果。",
    )
    return out


def sec_dist(s) -> str:
    out = h2("六类本身长什么样")
    monthly, d = s["monthly"], s["dist"]
    fig = go.Figure()
    for c in ORDER:
        x = monthly[c].dropna()
        fig.add_trace(
            go.Box(
                y=x.round(4),
                name=CLASS[c],
                marker=dict(color=COLOR[c], size=4),
                line=dict(width=1.3),
                boxpoints="outliers",
                hovertext=[str(i.date())[:7] for i in x.index],
            )
        )
    fig.update_yaxes(tickformat=".0%")
    out += chart(
        "每月收益的分布（类内等权）",
        fig,
        "箱子是中间一半的月份，须线外的点是特别好或特别差的月份。六类同一个纵轴。",
        "股票三类和商品最差的一个月是 −20% 到 −24%（都是 2008 年 10 月）。利率类窄得多。信用类平时很窄，偶尔跳出很远的点：尾巴最肥。",
        360,
        legend=False,
    )
    out += table(
        "分布的数字（月收益，2001 年起）",
        ["类别", "年化波动", "偏度", "超额峰度", "最差一个月"],
        [
            [
                CLASS[c],
                pct(d.loc[c, "vol"]),
                num(d.loc[c, "skew"]),
                num(d.loc[c, "kurt"], 1),
                f"{pct(d.loc[c, 'worst'])}（{d.loc[c, 'worst_month']}）",
            ]
            for c in ORDER
        ],
        "偏度为负：大跌比大涨更猛。超额峰度越大，极端月份比正态分布多得越多。",
        "利率类几乎对称；信用类峰度 8.6，风险集中在少数几个月。",
    )
    fig = go.Figure()
    for key, label, color in (
        ("beta_up", "SPY 大涨的日子", BLUE),
        ("beta_down", "SPY 大跌的日子", ORANGE),
    ):
        fig.add_trace(
            go.Bar(
                x=[CLASS[c] for c in ORDER],
                y=[round(float(d.loc[c, key]), 3) for c in ORDER],
                name=label,
                marker_color=color,
            )
        )
    fig.update_layout(barmode="group")
    out += chart(
        "尾部：大跌日和大涨日各类跟 SPY 走多少",
        fig,
        "柱子是 SPY 最极端日子里这一类对 SPY 的敏感度。橙色高于蓝色：跌的时候跟得更紧。",
        "股票、商品、信用都是跌时跟得更紧；利率类两边都在 0 附近。排名换不掉这一层风险。",
        320,
    )
    out += table(
        "和两个大盘的关系",
        [
            "类别",
            "对 SPY（±标准误）",
            "对 IEF（±标准误）",
            "最差 5% 日子的相关",
            "最好 5% 日子的相关",
        ],
        [
            [
                CLASS[c],
                f"{num(d.loc[c, 'beta_spy'])} ± {num(d.loc[c, 'beta_spy_se'])}",
                f"{num(d.loc[c, 'beta_ief'])} ± {num(d.loc[c, 'beta_ief_se'])}",
                num(d.loc[c, "corr_low5"]),
                num(d.loc[c, "corr_high5"]),
            ]
            for c in ORDER
        ],
        "敏感度 1 表示大盘动 1% 它动 1%，每次只对一个大盘算。后两列是和 SPY 的相关。",
        "信用和股票最差的日子相关很高；利率类是唯一和股票不同路的一类。",
    )
    return out


def sec_gap(s) -> str:
    out = h2("熊市之后：赢家是不是变成了“安静的基金”")
    gap = s["beta_gap"].rolling(3, min_periods=1).mean()
    fig = panels(
        gap,
        [f"{CLASS[c]}（对 {survey.YARDSTICK[c]}）" for c in ORDER],
        "",
        shade=True,
    )
    fig.update_yaxes(range=[-2.5, 2.5])
    out += chart(
        "赢家的敏感度减输家的敏感度（3 个月平均）",
        fig,
        "0 以下：赢家比输家安静；0 以上：赢家比输家更猛。灰底是衰退期。六张图同一个纵轴。",
        "行业和信用在 2008–2009、2022 年明显为负（赢家更安静），行业在 2001–2002、2020 年也是；国家基金大部分时间在 0 附近。利率类幅度最大，衰退时长债抗跌，赢家就是长债。反弹开始时，股票和信用的名单站在反弹的对面，这是事先写的第一条失效条件。",
        640,
        legend=False,
        top=28,
    )
    return out


def sec_one_list(s) -> str:
    out = h2("一张大名单和六张小名单差在哪")
    share = s["one_list"]["share"]
    fig = go.Figure()
    for c in ORDER:
        fig.add_trace(
            go.Bar(
                x=[str(y) for y in share.index],
                y=share[c].round(3),
                name=CLASS[c],
                marker=dict(color=COLOR[c], line=dict(color="white", width=1)),
            )
        )
    fig.update_layout(barmode="stack")
    fig.update_yaxes(tickformat=".0%", range=[0, 1])
    out += chart(
        "大名单的前三分之一由哪些类组成（每年平均）",
        fig,
        "每根柱子是 100%，颜色是各类占的份额。六张小名单的做法里，每一类永远都有名额。",
        "大名单给各类的名额年年不同：利率类在 2013、2017、2018、2021、2024 年几乎没有名额，2008 年占到 22%。也就是说它顺便在挑类别，类内名单放弃了这件事。",
        380,
        top=90,
    )
    a, f = share.mean(), s["one_list"]["funds"].mean()
    out += table(
        "平均份额",
        ["类别", "大名单前三分之一里占", "这一类基金数占"],
        [[CLASS[c], pct(a[c]), pct(f[c])] for c in ORDER],
        f"两列都按年平均。大名单的成员里有 {pct(s['one_list']['differ'])} 不在自己类的前三分之一。",
        "两种做法约七成重合，不一样的三成正是第二次看收益看的东西。",
    )
    r = s["redundancy"]
    out += table(
        "类内名次和别的排名有多像（每月排序相关的平均）",
        ["对照", "相关"],
        [
            ["一张大名单的 12-1 名次（筛选要超过的基准）", num(r["one_list_12_1"])],
            ["离 52 周高点的远近（只算股票三类，IDEA-064）", num(r["nearness_high_equity"])],
            ["波动率倒数（越安静名次越高）", num(r["inverse_volatility"])],
        ],
        "1 是完全一样，0 是无关。",
        "和大名单 0.79，大部分是同一个东西。和低波动平均下来接近 0，是因为两个方向轮流出现（见第 2 节）。",
    )
    return out


def sec_states(s) -> str:
    out = h2("不同宏观环境下")
    st = s["states"]
    label = {
        "recession": "衰退",
        "cpi_above_3": "通胀高于 3%",
        "ten_year_up": "十年期利率在升",
        "spy_vol_above_20": "SPY 波动高于 20%",
    }
    months = st.sum().astype(int)
    head = ["类别"] + [f"{label[k]}（{months[k]} 个月）" for k in label]
    out += table(
        "类内收益差（标准差）：状态内 / 状态外",
        head,
        [
            [CLASS[c]]
            + [
                f"{pct(s['spread_by_state'][(c, k)][0], 1)} / {pct(s['spread_by_state'][(c, k)][1], 1)}"
                for k in label
            ]
            for c in ORDER
        ],
        "斜杠前是处在这个状态的月末，斜杠后是其余月末。通胀是 12 个月 CPI；利率按过去 63 天升降；波动用过去 63 天。",
        "多数差别很小。信用类在衰退里拉开得多（10.3% 对 6.0%），利率类在股市高波动时拉开（6.5% 对 4.6%）。",
        tight=True,
    )
    out += table(
        "赢家减输家的敏感度：状态内 / 状态外",
        head,
        [
            [CLASS[c]]
            + [
                f"{signed(s['gap_by_state'][(c, k)][0])} / {signed(s['gap_by_state'][(c, k)][1])}"
                for k in label
            ]
            for c in ORDER
        ],
        "负数：赢家比输家安静。",
        "衰退里行业和信用的赢家安静得多（−0.57 对 −0.05、−0.57 对 +0.12），利率反过来（+0.70 对 +0.10）。通胀高时利率类赢家换成短债（−0.30 对 +0.35）。"
        "衰退只有 28 个月，分三段。",
        tight=True,
    )
    return out


def sec_trading(s) -> str:
    t = s["trading"]
    return h2("做这本账要交易多少") + table(
        "每类买前三分之一的账本（只算持仓和成本，不算收益）",
        ["类别", "平均持有几只", "每月换掉", "每只单边成本（中位，基点）", "一年成本（基点）"],
        [
            [
                CLASS[c],
                num(t.loc[c, "funds_held"], 1),
                pct(t.loc[c, "turnover_month"]),
                num(t.loc[c, "cost_bp_median_fund"], 1),
                num(t.loc[c, "cost_bp_year"], 0),
            ]
            for c in ORDER
        ],
        "按 10 万美元本金和每只 ETF 实测的价差加佣金（下限 2 个基点）。1 个基点是万分之一。",
        "一年 24–40 个基点，不高。但第一次看到的排序相关本身和零分不开，成本不是决定因素。",
    )


def sec_returns(s, rows, looks) -> str:
    out = h2("看收益的两次，和事先写好的九条检验")
    p1, p2 = looks["P7-1"], looks["P7-2"]
    out += table(
        "两次看收益（只用训练期，到 2021-12-31，251 个月末，往后 21 天）",
        ["看什么", "排序相关", "t 值", "单侧 p → 同类校正后"],
        [
            [
                label,
                signed(r["ic_mean"], 3),
                num(r["t"]),
                f"{num(r['p_value'])} → {num(r['bh_adjusted_p'])}",
            ]
            for label, r in (
                ("第一次：类内名次对类内相对收益", p1),
                ("第二次：扣掉大名单名次后剩下的部分对收益", p2),
            )
        ],
        "排序相关是每个月末名次和下个月收益名次的相关，再取平均；0 是没有预测力。",
        "第一次太小，第二次是负的。先用编出来的数据检查过这个算法本身（结论只用真实数据）：只有类别本身有动量时，第二个数是明显的负数；类内动量很强时它也只有 +0.031，所以这一关本来就严。",
    )
    parts = s["parts"]
    labels = [CLASS[c] for c in ORDER] + list(parts["period"])
    vals = [parts["class"][c] for c in ORDER] + list(parts["period"].values())
    fig = go.Figure(
        go.Bar(
            x=labels,
            y=[round(v["ic"], 4) for v in vals],
            marker_color=[BLUE] * 6 + [ORANGE] * 3,
            error_y=dict(
                type="data",
                array=[
                    round(2 * abs(v["ic"] / v["t"]), 4) if v["t"] else 0 for v in vals
                ],
                color=INK,
                thickness=1,
            ),
        )
    )
    fig.update_yaxes(range=[-0.15, 0.12], zeroline=True)
    out += chart(
        "把第一次的 +0.009 拆开看",
        fig,
        "蓝柱：每一类自己的排序相关；橙柱：按时间段（全部基金）。黑线是上下两个标准误，跨过 0 就是分不出正负。这是同一个记录下来的数的分解，不是新的看收益。",
        "九根柱子的黑线全部跨过 0。没有哪一类、哪一段撑得起这张卡。",
        340,
        legend=False,
    )
    out += table(
        "上图的数字",
        ["部分", "排序相关", "t 值", "月末数"],
        [
            [a, signed(v["ic"], 3), num(v["t"], 1), v["months"]]
            for a, v in zip(labels, vals)
        ],
        "和图一样。",
        "最高是美国行业 +0.029（t 1.1），最低是利率 −0.051（t −1.2）。",
    )
    label = {
        "who_flow_after_rank": ("谁付钱：名次出来后赢家多吸到成交额", "赢家减输家 > 0"),
        "pressure_rank_persistence": ("压力：名次能维持", "相邻月末相关 ≥0.8"),
        "trace_turnover_skew": ("痕迹：赢家换手高于输家", "多数年份 >1"),
        "p7_within_class_rank_ic": ("收益：类内名次能排出下个月", "> 0，约 0.0185"),
        "p7_beyond_one_list": ("收益：比大名单多出东西", "> 0"),
        "fail_bear_rebound_beta": ("失效条件：熊市反弹时赢家是安静基金", "相关更负"),
        "fail_high_vol_dispersion": ("失效条件：高波动时类内没东西可排", "离散更小、相关更高"),
        "fail_post_2021_count": ("失效条件：2021 年后拥挤", "只数月末"),
        "fail_funding": ("失效条件：资金紧张时动量账本乱晃", "波动更大"),
    }
    seen = {
        "who_flow_after_rank": "+0.001（t 0.1）",
        "pressure_rank_persistence": "0.85",
        "trace_turnover_skew": "72% 的年份，中位年 1.05",
        "p7_within_class_rank_ic": "+0.009（t 0.5）",
        "p7_beyond_one_list": "−0.030（t −2.4）",
        "fail_bear_rebound_beta": "−0.47 对 −0.02（只有 16 个月末）",
        "fail_high_vol_dispersion": "相关 0.62 对 0.57；离散反而更大 11.8% 对 8.5%",
        "fail_post_2021_count": "57 个月末",
        "fail_funding": "14.7% 对 14.2%",
    }
    cn = {"holds": "成立", "undecided": "没定", "refuted": "被推翻"}
    out += table(
        "九条检验",
        ["检验", "事先定的判法", "结果", "读到的数"],
        [
            [label[k][0], label[k][1], cn.get(r["status"], r["status"]), seen[k]]
            for k, r in rows.items()
        ],
        "判法在 2026-12-03 写好，数据是 2026-12-22 才读的。“没定”表示没到任何一边的线。",
        "三条成立、三条没定、三条被推翻。被推翻的里有决定性的一条：比大名单多不出东西。",
    )
    return out


def sec_review() -> str:
    return (
        h2("为什么没过，加什么可能有用")
        + "<h3>哪里没过</h3><p>第二次看收益：−0.030（线是 0，t −2.37）。更早的一环也没过：赢家的成交额没有比输家多涨，看不到新钱流向赢家。</p>"
        "<h3>数据里的原因</h3><ul>"
        "<li>类内名次很大程度上是“上一年大盘涨还是跌”：跌过之后赢家是敏感度低的（行业 −0.52、信用 −0.59、利率 −0.68），涨过之后利率和信用翻成高的（+0.45、+0.24）。大盘一转向，名单就错边。</li>"
        "<li>利率、信用、美国风格三类里基金彼此太像（收益差 3.7%–4.9%），没什么可排。</li>"
        "<li>没有哪一类、哪一段时间的排序相关明显大于 0，所以不是某一次事件毁掉的。</li>"
        "<li>赢家的成交额没有相对增加：六类里最多也只差 3.5%。</li></ul>"
        "<h3>换一个范围会怎样</h3><p>另一个范围是一张大名单。它单独的预测力没有重新看（那要多看一次收益）；能说的是两者不一样的部分，类内做法是亏的。</p>"
        "<h3>可以加什么</h3><p>先扣掉每只基金跟着本类大盘走的部分，只按剩下的部分排名（论文里叫残差动量，2011 年那篇做的是个股）。"
        "理由：慢钱的故事说的是基金自己的消息，不是大盘方向。这是看过结果后才想到的，必须开新卡、单独算一次，并且我排得很靠后：没看到钱来，名次排得再干净也不会让它来。</p>"
    )


def sec_limits(s) -> str:
    a = s["audit"]
    return (
        h2("数据和局限")
        + f"<ul><li>{a['funds']} 只 ETF 的日线（来自 yfinance，核对过，有几处小问题，不影响结论），{a['sessions']} 个交易日到 2025-09-30；"
        f"起点之后没有缺失的收益；{a['funds_with_a_split'] - 1} 只基金有过拆分或合并（{a['split_days'] - 1} 次），换手率已按同一股数换算；EWC 在 2000-08-24 的一次大额分红也被这条规则当成了拆分，只影响它自己 2002 年以前的换手率。</li>"
        "<li>名单是今天还在的基金，关掉的不在里面，这会让动量看起来偏好。</li>"
        "<li>成交量不是资金流入流出：库里没有份额数据，看不到申购赎回。</li>"
        "<li>2021 年以后只有 45 个月（2022-01 起），看收益时完全没用。</li>"
        "<li>类别划分沿用平台已有的分法，没有试别的分法。</li>"
        "<li>没有回测，没有净值曲线。</li></ul>"
        "<p class='small'>宏观状态：FRED 的 CPIAUCSL、DGS10（按当时公布时间）；衰退日期：NBER。"
        "77 只股票基金本身的尾部图见 IDEA-068 的探索页。代码和全部数字在研究库的 IDEA-072 文件夹。</p>"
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
    s = survey.build()
    rows, looks = saved()
    body = [
        sec_idea(),
        sec_winner(s),
        sec_who(s),
        sec_spread(s),
        sec_dist(s),
        sec_gap(s),
        sec_one_list(s),
        sec_states(s),
        sec_trading(s),
        sec_returns(s, rows, looks),
        sec_review(),
        sec_limits(s),
    ]
    toc = (
        "<div class='toc'><b>目录</b><br>"
        + "".join(f"<a href='#s{n}'>{n} {t}</a>" for n, t in _toc)
        + "</div>"
    )
    html = (
        "<!doctype html><html lang='zh'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>IDEA-072 类别内的动量 · 数据探索</title>"
        f"<style>{CSS}</style>{plotly_script()}</head><body>"
        "<h1>同一类资产里，去年的赢家下个月还赢吗（IDEA-072）· 数据探索</h1>"
        "<p class='sub'>2026-12-22 · 数据到 2025-09-30，看收益只用到 2021-12-31 · 这是探索页，不是回测报告</p>"
        + conclusion()
        + toc
        + "".join(body)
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

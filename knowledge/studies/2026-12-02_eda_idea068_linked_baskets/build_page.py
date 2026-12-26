"""The Chinese exploration page of IDEA-068 (goal G266): descriptive tables of survey.py and the saved checks and looks.

No look is run here: rank ICs are read from p7_looks.json. Data to 2025-09-30.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import survey

from knowledge.shared.book_chart import plotly_script

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-22_IDEA-068_关联的篮子_数据探索.html"
INK = "#1f2328"
BLUE, ORANGE, GREEN, PURPLE, GREY = (
    "#0969da",
    "#bc4c00",
    "#1a7f37",
    "#8250df",
    "#8c959f",
)
SHORT = {
    "US style": "风格规模",
    "US sectors": "行业",
    "US industries": "细分行业",
    "Countries": "国家",
    "Global themes": "全球主题",
}
SPLIT = {
    "all": "全部 77 只",
    "us": "美国基金",
    "country": "国家和地区基金",
    "country_same_hours": "其中：同纽约时间的 4 只",
}
COLOR = {"all": INK, "us": BLUE, "country": ORANGE, "country_same_hours": PURPLE}
PERIOD = ["2001-2007", "2008-2012", "2013-2019", "2020-2025"]
_fig, _tab, _toc = [0], [0], []


def num(x, d: int = 2) -> str:
    return "—" if x is None or pd.isna(x) else f"{x:.{d}f}"


def pct(x, d: int = 1) -> str:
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
        f"<p class='cap'>表 {_tab[0]}　{title}</p><div class='wide'><table class='{'tight' if tight else ''}'><thead><tr>{h}</tr></thead><tbody>{b}</tbody>"
        f"</table></div><p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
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


def saved() -> tuple:
    rows = {r["check"]: r for r in json.loads((HERE / "eda_results.json").read_text())}
    looks = json.loads((HERE / "p7_looks.json").read_text())
    return rows, looks


def conclusion() -> str:
    return (
        "<div class='box'><b>结论：关闭（研究主管 2026-12-22 定）。</b><ul>"
        "<li><b>想法：</b>一只基金的“关联篮子”（过去一年和它走得最像的 5 只）先涨了、它自己没跟上，下个月它应该补涨，因为盯着它的人看新消息看得慢。</li>"
        "<li><b>数据说：</b>消息当天就一起反映完了。全部 77 只基金的 5 天相关是 0.858，1 天相关是 0.849，只差 0.009（事先定的线是 0.02）；美国基金只差 0.002。</li>"
        "<li><b>滞后以前有过：</b>2001–2007 年冷清的国家基金里很明显（国家基金差 0.051），2008 年以后基本没有了。</li>"
        "<li><b>预测力很弱：</b>训练期（到 2021-12-31）分数和下个月收益的排序相关 +0.022（t 1.66）；在成交少的一半基金里只有 +0.010，方向和机制说的相反。它也不跟着滞后走：2001–2007 年 0.025，2008–2012 年 0.045（那时已经没有滞后），2013–2021 年 0.007。</li>"
        "<li><b>什么能改变结论：</b>用经济上的关联（谁向谁买货、谁和谁做贸易）代替“走得像”的关联。库里没有这类数据，那是另一张卡。</li></ul></div>"
    )


def sec_idea(s) -> str:
    ex = s["example"]
    links = "、".join(f"{k} {v * 100:+.1f}%" for k, v in ex["linked"].items())
    return (
        h2("想法和一个真实的例子")
        + "<p>每个月末，对每只股票 ETF：找出过去 252 个交易日里和它日收益相关最高的 5 只别的基金（几乎一样的复制品，相关 0.95 以上，不算），"
        "算这 5 只最近 21 个交易日的平均收益，再扣掉这只基金自己同期涨跌能解释的部分。剩下的就是分数：<b>别人涨了而它没涨，分数高</b>。</p>"
        f"<p><b>例子（{ex['date']}，当月分数差距最大的一只）：</b>保险行业基金 {ex['fund']} 过去一个月 {ex['own_21'] * 100:+.1f}%，"
        f"它的 5 只关联基金平均 {ex['S'] * 100:+.1f}%（{links}）。按这张卡的想法，{ex['fund']} 落后了、该补涨。"
        "但保险公司和原材料、小盘价值股收到的并不是同一条消息：差距大，多半是对同一轮反弹的敏感度不同。这里故意不看它后来怎么走：那就是偷看结果。</p>"
    )


def sec_failure(s) -> str:
    alt = s["alternatives"]
    names = {
        "as planned: 5 links, copies left out": "5 只关联，去掉复制品（卡片的做法）",
        "1 link": "只用 1 只",
        "10 links": "用 10 只",
        "5 links, copies kept": "5 只，保留复制品",
        "5 links chosen after removing SPY": "扣掉大盘（SPY）影响后再选 5 只",
    }
    body = [
        [names[i], num(r["all"], 3), num(r["us"], 3), num(r["country"], 3)]
        for i, r in alt.iterrows()
    ]
    body.append(["用前一年的数据选关联（不和检验期重叠）", "0.006", "−0.001", "0.012"])
    return (
        h2("失败复盘")
        + "<h3>断在哪一环</h3><p>第一环“谁在慢”：如果持有人反应慢，一周收益之间的相关应该明显高于一天的。实际只高 0.009（线 0.02），美国基金 0.002。"
        "后面的环节并不差：每个月末各基金的分数拉得开（中位数 3.2 个百分点），关联关系一个月后还有 91% 保留，但这个分数对下个月说得很少。</p>"
        "<h3>数据里为什么</h3><ul>"
        "<li><b>消息当天就到了。</b>美国基金和事先选好的关联篮子，1 天相关 0.888，5 天 0.893，21 天 0.885；国家基金 0.834、0.843、0.834。</li>"
        "<li><b>美国基金的“关联篮子”大多就是大盘</b>，没有人会对大盘反应迟钝。</li>"
        "<li><b>以前的滞后出现在冷清的基金上。</b>2001–2007 年国家基金典型每天只成交 250 万美元，2008 年以后是 6,400 万到 8,400 万美元。冷清基金的收盘价常常是很早的一笔旧成交："
        "“价格旧”和“持有人反应慢”在收盘价里长得一样，分不开。</li>"
        "<li><b>差距大通常是敏感度不同，不是消息没传到。</b>见上面保险基金的例子。</li></ul>"
        "<p><b>一个要如实说的例外：</b>和纽约同一时段交易的 4 只国家基金，2020–2025 年仍有 0.024 的差（58% 的月末达标），到 10 天升上去、21 天又落回。4 只撑不起一张 77 只的卡。</p>"
        "<p><b>多少个案例：</b>四个时段里只有 2001–2007 有滞后。分数那点预测力也不是早年的滞后带来的：主管把已经记账的第一次看收益按年代拆开（同一个数的拆分，没有多看一次），2001–2007 年 0.025，2008–2012 年 0.045，2013–2021 年 0.007。</p>"
        "<h3>换一种做法会怎样</h3>"
        + table(
            "关联篮子的其他选法：5 天相关减 1 天相关，2001–2025",
            ["选法", "全部", "美国", "国家和地区"],
            body,
            "数字是“一周比一天高多少”，事先定的线是 0.02。没有看任何收益。",
            "换几种选法都到不了线，美国基金怎么选都接近 0。结论不是某个参数选出来的。",
        )
        + "<h3>可以补什么</h3><p>只剩一个假设：关联应该是经济上的（产业上下游、贸易往来），不是价格走得像。这样的两只可能当天并不一起动，正好是“走得像”的规则找不到的。"
        "需要投入产出表或贸易矩阵，库里没有，而且这 77 只是 ETF，不是原论文里没人盯的个股；我不建议先做它。</p>"
    )


def sec_lag(s) -> str:
    c = s["curve"]
    c = c[c.period == "2001-2025"]
    out = h2("到底有没有滞后")
    fig = go.Figure()
    for g in ("all", "us", "country"):
        x = c[c.group == g].sort_values("k")
        base = float(x[x.k == 1]["corr"].iloc[0])
        fig.add_scatter(
            x=x.k,
            y=x["corr"] - base,
            name=SPLIT[g],
            mode="lines+markers",
            line=dict(color=COLOR[g], width=2),
        )
    fig.add_hline(
        y=0.02,
        line=dict(color=GREY, dash="dash", width=1),
        annotation_text="事先定的线 0.02",
        annotation_font_size=10,
    )
    fig.update_xaxes(title="把几天的收益加在一起算相关", tickvals=[1, 2, 3, 5, 10, 21])
    fig.update_yaxes(title="比 1 天的相关高多少", range=[-0.015, 0.045])
    out += chart(
        "时间窗口越长，相关高多少（2001–2025）",
        fig,
        "横轴是累计几个交易日，纵轴是这个窗口的相关减去 1 天的相关。关联篮子用上一个月末选好的，不偷看。消息如果要几天才传到，线应该往上爬。",
        "没有一条线过 0.02，到 21 天都回到 0。最高的是国家基金 10 天时的 0.018，贴着线；美国基金最高不到 0.008。",
        320,
    )
    gp = s["gap_periods"]
    fig = go.Figure()
    for g in SPLIT:
        fig.add_bar(
            x=PERIOD,
            y=[gp[p][g]["gap"] for p in PERIOD],
            name=SPLIT[g],
            marker_color=COLOR[g],
        )
    fig.add_hline(y=0.02, line=dict(color=GREY, dash="dash", width=1))
    fig.update_yaxes(title="5 天相关减 1 天相关")
    out += chart(
        "按时段看：滞后只在 2001–2007 年明显",
        fig,
        "每组柱子是一个时段的平均差；虚线是 0.02。这里的关联篮子按卡片原样，在同一个 252 天里选。",
        "2001–2007 国家基金 0.051、同时区的 4 只 0.074；2008 年以后除了那 4 只在 2020–2025 的 0.024，都接近 0 或为负。",
        340,
    )
    wd = s["gap_by_group"]
    fig = go.Figure()
    for g in ("us", "country"):
        x = wd[g].rolling(12).mean().dropna()
        fig.add_scatter(
            x=x.index, y=x, name=SPLIT[g], line=dict(color=COLOR[g], width=1.8)
        )
    fig.add_hline(y=0, line=dict(color=GREY, width=1))
    fig.add_hline(y=0.02, line=dict(color=GREY, dash="dash", width=1))
    fig.update_yaxes(title="5 天减 1 天（12 个月平均）")
    out += chart(
        "逐月看滞后是什么时候没的",
        fig,
        "每个点是过去 12 个月末的平均。高于虚线表示一周比一天明显更同步。",
        "国家基金的那条在 2008 年前高高在上，之后掉到 0 附近来回，最近两年又抬到 0.02 附近；美国基金 2004 年以后贴着 0。这个衰减比卡片担心的“2021 年以后”早得多。",
        320,
    )
    tp = s["traded_by_period"]
    fig = go.Figure()
    fig.add_bar(
        x=list(tp.index[1:]),
        y=tp["gap_least_traded"].iloc[1:],
        name="成交最少的三分之一",
        marker_color=ORANGE,
    )
    fig.add_bar(
        x=list(tp.index[1:]),
        y=tp["gap_most_traded"].iloc[1:],
        name="成交最多的三分之一",
        marker_color=BLUE,
    )
    fig.add_hline(y=0.02, line=dict(color=GREY, dash="dash", width=1))
    fig.update_yaxes(title="5 天相关减 1 天相关")
    out += chart(
        "按成交金额分：滞后在没人买卖的基金里",
        fig,
        "每个月末按过去 63 天的日均成交额把基金分三份，比最少和最多的两份。",
        "2001–2007 最冷清的三分之一高 0.062，最热闹的只高 0.008；之后两份都接近 0。当年那种“慢”很难真的买到：价格就是旧成交价。",
        320,
    )
    return out


def sec_links(s) -> str:
    out = h2("谁和谁关联")
    share = s["links"]["share"]
    labels = [SHORT[g] for g in share.index]
    fig = go.Figure(
        go.Heatmap(
            z=share.to_numpy(),
            x=labels,
            y=labels,
            colorscale="Blues",
            zmin=0,
            zmax=1,
            showscale=False,
            text=(share * 100).round(0).astype(int).astype(str).to_numpy() + "%",
            texttemplate="%{text}",
        )
    )
    fig.update_yaxes(autorange="reversed", title="基金所在组")
    fig.update_xaxes(title="它的关联基金来自哪一组", side="bottom")
    out += chart(
        "关联来自哪里（全部月末合计）",
        fig,
        "一行是一组基金，横向各格加起来 100%：它们的 5 只关联基金分别来自哪些组。",
        "美国行业基金 65% 的关联是风格和规模基金（大盘类），细分行业 56%；国家基金 81% 找的是别的国家基金。对美国基金来说，“关联篮子”大多就是大盘。",
        340,
        legend=False,
    )
    hubs = s["links"]["hubs"].head(12)[::-1]
    fig = go.Figure(
        go.Bar(x=hubs.values, y=list(hubs.index), orientation="h", marker_color=BLUE)
    )
    fig.update_xaxes(title="平均每个月末有多少只基金把它当关联")
    out += chart(
        "被关联最多的 12 只（枢纽）",
        fig,
        "条越长，越多基金的分数里包含它的收益。77 只基金每只挑 5 只，平均每只被挑中约 5 次。",
        "标普等权（RSP）、标普 500（SPY）、大盘价值（IWD）、中盘（IJH）四只基金，每个月各被 17 到 20 只挑中。美国基金的分数很大程度是在和同几只大盘基金比。",
        340,
        legend=False,
    )
    sv = s["links"]["survive"]
    fig = go.Figure(
        go.Scatter(
            x=list(sv),
            y=list(sv.values()),
            mode="lines+markers",
            line=dict(color=BLUE, width=2),
        )
    )
    fig.update_xaxes(title="过了几个月", tickvals=list(sv))
    fig.update_yaxes(title="原来的关联还在的比例", tickformat=".0%", range=[0, 1])
    out += chart(
        "一条关联能维持多久",
        fig,
        "今天的 5 只关联里，过了几个月还在名单里的比例。",
        "一个月后 91%，一年后 63%，五年后还有 51%。关联本身很稳定，问题不在选得不稳。",
        280,
        legend=False,
    )
    return out


def sec_dist(s) -> str:
    out = h2("收益分布和尾部")
    fig = go.Figure()
    for g, x in s["tails"]["monthly"].items():
        q = x.quantile([0.01, 0.25, 0.5, 0.75, 0.99])
        fig.add_box(
            y=[SHORT[g]],
            q1=[q[0.25]],
            median=[q[0.5]],
            q3=[q[0.75]],
            lowerfence=[q[0.01]],
            upperfence=[q[0.99]],
            orientation="h",
            name=SHORT[g],
            marker_color=BLUE,
        )
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title="一只基金一个月的收益", tickformat=".0%")
    out += chart(
        "各组基金月收益的分布（2001–2025）",
        fig,
        "盒子是中间一半的月份，竖线是中位数，两端的须是第 1 和第 99 百分位。最差单月见下表。",
        "细分行业和全球主题的两端远比大盘类宽：单只基金一个月跌超过 10% 的比例，细分行业 6.4%、全球主题 11.5%，风格基金 2.1%。",
        320,
        legend=False,
    )
    bg = s["tails"]["by_group"]
    rows = [
        [
            SHORT[g],
            f"{int(r['fund_months']):,}",
            pct(r["vol_annual"]),
            num(r["skew"]),
            num(r["excess_kurtosis"], 1),
            pct(r["share_below_minus10"]),
            f"{pct(r['worst'])}（{r['worst_fund']} {r['worst_month']}）",
        ]
        for g, r in bg.iterrows()
    ]
    out += table(
        "月收益的形状",
        ["组", "基金·月", "年化波动", "偏度", "超额峰度", "单月跌超 10%", "最差单月"],
        rows,
        "偏度为负表示大跌比大涨多；超额峰度越高，极端月份越多（正态分布是 0）。",
        "除全球主题外都是左偏、厚尾；最差的月份集中在 2020 年 3 月。石油服务基金 OIH 那个月跌了 55%。",
        tight=True,
    )
    tb = s["tails"]["tail"]
    fig = go.Figure()
    fig.add_bar(
        x=[SHORT[g] for g in tb.index],
        y=tb["beta_down"],
        name="SPY 大跌日",
        marker_color=ORANGE,
    )
    fig.add_bar(
        x=[SHORT[g] for g in tb.index],
        y=tb["beta_up"],
        name="SPY 大涨日",
        marker_color=BLUE,
    )
    fig.update_yaxes(title="对 SPY 的敏感度（beta）")
    out += chart(
        "大盘大跌和大涨那些天，各组跟多少",
        fig,
        "只取 SPY 最差和最好的那些天，看它涨跌 1% 时各基金跟着走多少，再按组平均；1 表示和大盘同幅度，再按组平均。1 表示和大盘同幅度。",
        "每一组在大跌日的敏感度都高于大涨日：细分行业 1.17 对 0.83，国家基金 1.22 对 1.03。换到行业或国家基金并没有分散掉下跌。",
        320,
    )
    return out


def sec_states(s) -> str:
    out = h2("崩盘、衰退、通胀和利率")
    tog = s["together"]
    rec = s["states"]["recession"]
    fig = go.Figure(
        go.Scatter(
            x=tog.index, y=tog["corr63"], line=dict(color=BLUE, width=1.6), name="两两相关"
        )
    )
    on = rec[rec == 1].index
    for _, block in pd.Series(on).groupby(
        (pd.Series(on).diff() > pd.Timedelta(days=40)).cumsum()
    ):
        fig.add_vrect(
            x0=block.iloc[0] - pd.Timedelta(days=30),
            x1=block.iloc[-1],
            fillcolor=GREY,
            opacity=0.18,
            line_width=0,
        )
    fig.update_yaxes(title="77 只基金两两相关的平均")
    out += chart(
        "这些基金有多同步（63 天窗口，灰色是 NBER 衰退）",
        fig,
        "每个月末算过去 63 天所有基金两两日收益相关的平均。越接近 1，挑哪只都差不多。",
        "衰退里平均 0.63，平时 0.56；2008、2011、2020 年最同步。同步时一切一起动，分数里能区分的东西更少。",
        300,
        legend=False,
    )
    ctx = s["ctx"]
    fig = go.Figure(
        go.Scatter(
            x=ctx.spread.index,
            y=ctx.spread,
            line=dict(color=ORANGE, width=1.6),
            name="差距的离散度",
        )
    )
    for date, label in (("2008-12-31", "2008–09"), ("2020-03-31", "2020-03")):
        fig.add_annotation(
            x=date, y=0.095, text=label, showarrow=False, font=dict(size=10)
        )
    fig.update_yaxes(title="差距的四分位距", tickformat=".0%", range=[0, 0.102])
    out += chart(
        "基金和它的关联篮子之间的差距有多大",
        fig,
        "差距 = 关联篮子近 21 天收益 减 基金自己的；线是每个月末各基金差距的中间一半有多宽。",
        "恐慌月份差距突然拉大（2020 年 3 月 8.2%），一般月份 3% 左右。但雷曼、2009 低点和新冠这三个月末，5 天相关反而低于 1 天：拉大的是敏感度差异，不是迟到的消息。",
        300,
        legend=False,
    )
    m = s["macro"].set_index(["state", "measure"])
    states = [
        ("recession", "NBER 衰退中"),
        ("spy_vol_above_20", "SPY 63 日实际波动超过 20%"),
        ("cpi_above_3", "CPI 同比超过 3%（当时已公布）"),
        ("ten_year_up", "10 年期利率比 63 天前高"),
    ]
    measures = [
        ("corr63", 2),
        ("linked_spy", 2),
        ("spread", 3),
        ("gap_range", 3),
        ("weekly_minus_daily", 3),
    ]
    rows = []
    for key, label in states:
        cells = [
            f"{num(m.loc[(key, k), 'inside'], d)} / {num(m.loc[(key, k), 'outside'], d)}"
            for k, d in measures
        ]
        n = int(m.loc[(key, "corr63"), "n_inside"])
        rows.append([f"{label}（{n} 个月末）"] + cells)
    out += table(
        "不同环境下（每格：状态中 / 状态外）",
        ["状态", "基金之间有多同步", "篮子有多像大盘", "各基金收益差多远", "和篮子的差距有多大", "5 天比 1 天高多少"],
        rows,
        "每格前一个数是处在该状态的月末平均，后一个是其他月末。",
        "衰退和高波动时：更同步、关联篮子更像大盘、差距更大，5 天减 1 天只高一点（衰退 0.016 对 0.008），仍低于 0.02。通胀和利率状态几乎看不出区别。",
        tight=True,
    )
    return out


def sec_checks(s, rows, looks) -> str:
    out = h2("事先写好的九条检验和两次看收益")
    label = {
        "weekly_correlation_exceeds_daily": ("谁在慢：一周相关高于一天", "差 ≥0.02 成立，≤0 推翻"),
        "own_and_linked_part_ways": ("压力：基金和篮子确实拉得开", "中位离散度够大"),
        "links_are_stable": ("痕迹：关联能维持", "一个月、一年后仍在"),
        "p7_score_rank_ic": ("收益：分数能排出下个月", "排序相关 >0.015"),
        "p7_score_rank_ic_less_traded": ("收益：冷清的一半更强", "高于全体"),
        "everything_moves_together_in_a_spike": ("失效条件：恐慌时一起动", "相关高出 ≥0.10"),
        "linked_set_is_the_market_in_high_vol": ("失效条件：高波动时篮子就是大盘", "高出 ≥0.05"),
        "liquid_baskets_have_no_lag": ("失效条件：热门基金没有滞后", "比冷门低 ≥0.02"),
        "lag_shrinks_after_2021": ("失效条件：2021 年后滞后缩小", "小 ≥0.01"),
    }
    cn = {"holds": "成立", "undecided": "说不清", "refuted": "被推翻"}
    body = [
        [label[k][0], label[k][1], cn.get(r["status"], r["status"])]
        for k, r in rows.items()
    ]
    out += table(
        "九条检验",
        ["检验", "事先定的判法", "结果"],
        body,
        "判法在 2026-12-02 写好并提交，数据是 2026-12-22 才读的。“说不清”表示方向对但没到线。",
        "三条成立（拉得开、关联稳定、分数略高于 0.015），六条说不清，没有一条被推翻。按计划的读法，这既不算支持也不算否定；关闭是判断，理由写在最上面。",
    )
    names = {"P7-1": "第一次：全部 77 只", "P7-2": "第二次：成交少的一半"}
    body = [
        [
            names[r["look_id"]],
            f"{r['ic_mean']:+.3f}",
            num(r["t"]),
            f"{num(r['p_value'], 3)} → {num(r['bh_adjusted_p'])}",
        ]
        for r in looks
    ]
    out += table(
        "两次看收益（只用训练期，到 2021-12-31，251 个月末）",
        ["看什么", "排序相关", "t 值", "碰巧的概率（校正前 → 校正后）"],
        body,
        "排序相关是每个月末分数和下个月收益的名次相关，再取平均。校正是因为同一类想法已经看过好几次；校正后要低于约 5% 才算数，这里是 12% 和 39%。",
        "+0.022 高于事先猜的 0.015，略低于同一批基金上动量（约 0.024），筛选规则要求超过它。成交少的一半反而更弱，和机制相反。第三次看没有用。",
    )
    return out


def sec_limits(s) -> str:
    a = s["audit"]
    return (
        h2("数据和局限")
        + f"<ul><li>77 只股票 ETF 的日线（来自 yfinance，核对过，有几处小问题，不影响结论），{a['first_session']} 到 {a['last_session']}；分数从 2001-01 起，{a['month_ends']} 个月末；"
        f"开头只有 {a['funds_scored_first']} 只够历史，末尾 {a['funds_scored_last']} 只。</li>"
        "<li>名单是今天还在的基金，关掉的不在里面。</li>"
        "<li>关联是统计出来的（走得像），不是经济上的上下游。</li>"
        "<li>冷清基金的收盘价可能是旧成交价，和“反应慢”分不开。</li>"
        "<li>2022 年以后只有 45 个月，且没有用它看过任何收益。</li>"
        "<li>没有量差距能持续多久：那要用到基金之后的收益。没有回测，没有交易成本。</li></ul>"
        "<p class='small'>宏观状态：FRED 的 CPIAUCSL、DGS10（按当时公布时间）；衰退日期：NBER。代码和全部数字在研究库的 IDEA-068 文件夹。</p>"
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
    s["gap_periods"] = survey.gap_periods(s["gap_by_group"])
    s["traded_by_period"] = survey.traded_by_period(s["ctx"])
    rows, looks = saved()
    body = [
        sec_idea(s),
        sec_failure(s),
        sec_lag(s),
        sec_links(s),
        sec_dist(s),
        sec_states(s),
        sec_checks(s, rows, looks),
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
        "<title>IDEA-068 关联的篮子领先落后者 · 数据探索</title>"
        f"<style>{CSS}</style>{plotly_script()}</head><body>"
        "<h1>关联的篮子涨了，落后的那只会补涨吗（IDEA-068）· 数据探索</h1>"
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

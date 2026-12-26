"""The Chinese exploration page of IDEA-098 (G288, 2026-12-24), from results.json (survey.py), eda_results.json, p7_detail.json (the one look, run_looks.py) and second_reading.json (its recomputation).

Nothing is computed here but rounding, the normal curve and sums of the saved monthly series of the look. No growth curve: neither the always-held mix nor a neutral book has a model id.
Run: PYTHONPATH=. python knowledge/studies/2026-12-24_eda_country-bond-carry/build_page.py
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
OUT = HERE / "2026-12-24_IDEA-098_各国国债互比_数据探索.html"
R = json.loads((HERE / "results.json").read_text())
E = {
    r["check"]: r["numbers"]
    for r in json.loads((HERE / "eda_results.json").read_text())
}
BLUE, ORANGE, GREEN, GREY = (
    LOOKS["explore"].sign,
    LOOKS["event"].sign,
    LOOKS["data"].sign,
    LOOKS["note"].sign,
)
CN = {
    "AU": "澳大利亚",
    "CA": "加拿大",
    "CH": "瑞士",
    "DE": "德国",
    "FR": "法国",
    "GB": "英国",
    "JP": "日本",
    "SE": "瑞典",
    "US": "美国",
}
AVG = ["AU", "CA", "DE", "FR", "GB", "SE", "US"]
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
    if x is not None and round(x, k) == 0:
        x = 0.0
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
        constraintext="none",
        hovertemplate="%{x}<br>" + name + "：%{y:+.2f} " + unit + "<extra></extra>",
        **kw,
    )


# ------------------------------------------------------------------------------------------------------------ sections
X, H, S7, C7 = R["example"], R["hold_all"], R["size_seven"], R["cost_seven"]
ST, PL, SETS, M = R["stress"], R["places"], R["sets"], R["macro"]
RC = E["ranks_last_and_turn"]["rank_corr"]
GAP = E["slopes_differ"]
ONE = E["seven_is_not_one_position"]
BAD, FS = R["bad_months"], E["failures_on_seven"]
L = json.loads((HERE / "p7_detail.json").read_text())
MONEY, ALL7, NOUS = L["money"], L["all_seven"], L["without"]["US"]
ALONE = L["score_on_yield_change_alone"]
V = json.loads((HERE / "second_reading.json").read_text())
YEARS = 8  # duration of each side, in years: points of yield become percent of capital
SER = pd.DataFrame(L["series"], index=L["series_columns"]).T
# the periods of the exploration (survey.SPANS), fixed before the look was run
SPAN = {
    "1987–1992": ("1987-01", "1992-12"),
    "1993–1998": ("1993-01", "1998-12"),
    "1999–2007": ("1999-01", "2007-12"),
    "2008–2012": ("2008-01", "2012-12"),
    "2013–2021": ("2013-01", "2021-12"),
}


def span(k):
    """Carry, yield change, total and volatility of the money line in percent of capital a year, for one period."""
    x = (
        SER.loc[SPAN[k][0] : SPAN[k][1], ["carry", "yield_change", "total"]].astype(
            float
        )
        * YEARS
    )
    return {**(12 * x.mean()).to_dict(), "vol": x["total"].std() * math.sqrt(12)}


LAST = span("2013–2021")


def size(vol):
    """Bonds held for 10% volatility a year, long plus short, in times of capital; ``vol`` is that of one capital a side."""
    return 2 * 10 / vol


YEAR = SER["total"].astype(float).groupby(SER.index.str[:4]).sum() * YEARS


def conclusion():
    y = ONE["seven_2009_18"]
    m, z = MONEY, ONE["seven_2002_21"]
    return (
        "<h2 id='s1'>1. 先看结论</h2><div class='box'><ul>"
        f"<li><b>买曲线陡的国家的国债、卖曲线平的，赚钱吗？1987 到 2021 年合起来赚过一点，最后九年没赚到。</b>曲线陡，是说一国的 10 年期利率比 3 个月利率高出很多；高出的这一块就是利差，借短期的钱、拿长期国债，利率不动时一年就多收这么多。这 35 年里，七个国家，每边各拿一份本金那么多的十年期国债，一年平均赚 {nm(m['mean_year'] * YEARS, 1)}%（已扣短期利率，没扣交易成本，波动 {nm(m['vol_year'] * YEARS, 1)}%）。2013 到 2021 年是一年 {sg(LAST['total'], 1)}%。</li>"
        f"<li><b>检验达标，但它主要说明“利差收到手了”，不是“陡能预测涨跌”。</b>每个月按陡的程度给国家排队。名次和后来利率变动的相关是 {nm(ALONE['ic'])}，毫无关系；把每月收到的利差加进收益，相关才变成 {nm(ALL7['ic'])}（是它自己误差的 {nm(ALL7['t'], 1)} 倍，2 倍以上就不太像碰巧）。排队用的是利差，收益里也有利差，所以就算利率完全乱动，这个数也会是正的。达标的意思只有一个：收到的利差，没有被后来的利率变动全部吃掉。换成钱，一年 {nm(m['mean_year'] * YEARS, 1)}% 是它自己误差的 {nm(V['money_year']['total']['t'], 1)} 倍，只是勉强看清。</li>"
        f"<li><b>一年多收 {nm(m['carry_year'] * YEARS, 1)}%，吐回 {nm(-m['yield_year'] * YEARS, 1)}%，但吐回多少量得很不准。</b>误差有上下 {nm(V['money_year']['yield']['error'] * YEARS, 1)} 个百分点，真实的数从一点没吐到几乎吐光都有可能。按道理，付钱的是只买本国国债的养老金、保险公司和银行：外国的债给得再多，他们也不换。这是解释，这里的数据看不到是谁在付。</li>"
        f"<li><b>不只是一直买美国、卖澳大利亚，但这一对最要紧。</b>去掉美国，相关是 {nm(NOUS['ic'])}，没有变弱。一年 {nm(m['mean_year'] * YEARS, 1)}% 里，各国固定的平均位置只贡献 {nm(V['fixed_place'] * YEARS, 1)}%，其余来自换国家。但有美国数据的月份里，同时买美国、卖澳大利亚的占 {V['us_long_au_short']['months'] / V['us_long_au_short']['of_months_with_us']:.0%}，赚了那段时间的 {V['us_long_au_short']['share_of_gain']:.0%}。另外，在利率上升的 {len(V['years_yields_rose']['years'])} 个年份，一年只赚 {nm(V['years_yields_rose']['money'] * YEARS, 1)}%，下降的 {V['years_yields_fell']['count']} 个年份是 {nm(V['years_yields_fell']['money'] * YEARS, 1)}%。</li>"
        f"<li><b>为什么最后九年不赚。</b>各国的曲线越来越像，2013 年以后一年只收得到 {nm(LAST['carry'], 1)}%，2020 年一年就亏了 {nm(-YEAR['2020'], 1)}%，等于好几年的利差。垫子薄了，利率一次大的变动就能把它亏光。</li>"
        f"<li><b>要很大的杠杆，近年还常常是同一个仓位。</b>要做到一年 10% 的波动（大约每三年有一年，赚亏偏离平均超过 10%），买的和卖的国债加起来，按 1987 到 2021 年算是本金的 {nm(size(m['vol_year'] * YEARS), 1)} 倍，按 2013 到 2021 年算是 {nm(size(LAST['vol']), 1)} 倍：1999 年以后，各国利率的变动有八成左右是一起的，一买一卖抵消以后，剩下的波动很小。2009 到 2018 年里，{y['both']:.0%} 的月份都是美国在最陡一头、澳大利亚在最平一头。</li>"
        "<li><b>建议：卡片留着，再验一次才算数，现在不放进组合。</b>下一步只做一件事：用真实的期货价格，在能交易的六个国家（澳、加、德、法、英、美）再验一次，包括还没看过的 2022 到 2025 年。手里核对过的期货价格只有美、英、加、德四国，而且只到 2010 年 5 月，要先补齐。现在利差这么薄，不值得只为这一个想法去买数据；等别的研究也要用这些期货时一起做。如果期货上扣掉成本不赚，就关掉。</li>"
        f"<li><b>对底仓的意义：不是保险。</b>股市最差的 {m['months_in_worst_tenth_of_stocks']} 个月，它平均一个月 {sg(m['mean_month_in_worst_tenth_of_stocks'] * YEARS, 1)}%：不亏，但也挡不住什么。而且 {z['us_steep']:.0%} 的月份里美国在最陡一头，买的是美国国债，和底仓已有的是同一个方向（2002–2021 年）。</li></ul></div>"
        "<p class='kind'>这一页是数据探索加一次事先写好的检验，不是策略回测：收益是用收益率推出来的，不是真实成交的价格。检验只做了一次，没有换过别的写法；另一个人用自己写的程序从原始数据重算，每一行都对上。</p>"
    )


def what():
    f, u = X["FR"], X["US"]
    p = R["roll"]
    ex = (
        "<p><b>一个真实的例子：2025 年 8 月，法国。</b></p>"
        f"<ul><li>法国 10 年期国债收益率 {nm(f['ten'])}%，欧元 3 个月利率 {nm(f['three'])}%。差 {nm(f['slope'])} 个百分点，这就是<b>斜率</b>。</li>"
        f"<li>一张法国 10 年期国债期货对应 10 万欧元。利率什么都不变，拿一年赚约 {f['slope'] * 1000:,.0f} 欧元，一个月约 {f['slope'] * 1000 / 12:.0f} 欧元。期货不用先付本金，所以赚的是债券利息<b>减去</b>短期借钱的成本。</li>"
        f"<li>10 年期利率每涨 0.1 个百分点，亏约 {f['loss_10bp'] * 1000:.0f} 欧元。涨 {f['cushion_bp'] / 100:.2f} 个百分点，一年的利差就亏光了。</li>"
        f"<li>同一个月，美国的斜率只有 {nm(u['slope'])}，持有美国国债期货几乎什么也拿不到。</li>"
        f"<li>还有一项叫<b>滚动收益</b>：债券一年后变短一年，利率通常沿曲线往下滑一点，价格就涨一点。按一条直线算，法国一年约多 {nm(f['roll_year_line'])}%。这是高估：用美国 5 年到 10 年那一段核对，真实的只有直线的六成左右（{nm(p['piece_mean'])} 对 {nm(p['line_mean'])}）。后面的数字都没有算它，所以陡的国家被低估了一点。</li>"
        "<li><b>汇率几乎不在里面。</b>期货只有保证金和盈亏是外币，十万欧元的本金并没有换成欧元。</li></ul>"
    )
    rows = [
        [
            CN[c],
            nm(v["ten"]),
            nm(v["three"]),
            nm(v["slope"]),
            nm(v["loss_10bp"]),
            nm(v["cushion_bp"] / 100),
        ]
        for c, v in sorted(X.items(), key=lambda t: -t[1]["slope"])
    ]
    t = table(
        "九个国家，2025 年 8 月：拿着各国的 10 年期国债，一年赚什么",
        ["国家", "10 年期利率", "3 个月利率", "斜率 = 一年的利差（%）", "利率涨 0.1，亏（%）", "涨多少就亏光（百分点）"],
        rows,
        "按斜率从大到小排。最后一列是安全垫：10 年期利率一年里涨过这个数，利差就不够赔。",
        f"法国最陡，和德国用同一个短期利率，长期利率却高 {nm(X['FR']['ten'] - X['DE']['ten'])} 个百分点。多出来的不是央行周期，主要是市场担心法国的财政。所以“陡”有两种来源，第二种是承担了违约风险。",
    )
    fig = go.Figure()
    cs = list(CN)
    fig.add_trace(
        bar(
            [CN[c] for c in cs],
            [R["example_low"][c]["slope"] for c in cs],
            "2006 年 12 月",
            GREY,
            text=False,
        )
    )
    fig.add_trace(
        bar(
            [CN[c] for c in cs],
            [X[c]["slope"] for c in cs],
            "2025 年 8 月",
            BLUE,
            text=False,
        )
    )
    c = chart(
        "同一批国家，两个时点的斜率：名次大半换了",
        fig,
        "柱子是 10 年期利率减 3 个月利率。零以下叫倒挂：拿着长债反而倒贴。",
        "2006 年底日本最陡、澳大利亚和英国倒挂；2025 年法国最陡、美国最平。名次靠各国央行走到哪一步，不是国家的固定特征。",
        y="百分点",
    )
    return (
        "<h2 id='s2'>2. 这是什么东西</h2>"
        "<p>两边都是十年期国债期货。买的一边挑<b>斜率</b>（10 年期利率减 3 个月利率）大的国家，卖的一边挑斜率小的国家。两边的久期（利率涨 1 个百分点亏百分之几）做成一样大。"
        "赚的是两边利差的差，亏在买的国家利率涨得比卖的国家多。</p>" + ex + t + c
    )


def look():
    def row(name, v):
        return [
            name,
            sg(v["money_year"] * YEARS, 1) + "%",
            sg(v["ic"]),
            sg(v["t"], 1),
            f"{v['n']}",
        ]

    m, w, us = MONEY, L["without"], L["by_us_place"]
    head = ["怎么算", "一年赚", "名次的相关", "t 值", "月数"]
    intro = (
        "<p><b>怎么做的。</b>七个国家：澳大利亚、加拿大、德国、法国、英国、瑞典、美国（美国从 1993 年起）。每个月按“10 年期利率减 3 个月利率”从陡到平排队。"
        "数字要到月底才全知道，所以中间空一个月，再看下一个月谁的国债赚得多。买入价用空出来那个月的平均价，等于那个月里每天买一点。收益扣掉七国的平均，全球利率一起涨跌不算。</p>"
        "<p><b>换成钱的时候</b>，每月买最陡的两国、卖最平的两国。每边拿的国债等于一份本金，久期 8 年：利率涨 1 个百分点，买的那边亏 8%，卖的那边赚 8%。</p>"
        f"<p><b>一个真实的月份。</b>1989 年 11 月是最差的一个月，亏 {nm(-m['five_worst'][0]['total'] * YEARS, 1)}%。买的一边有瑞典，那个月瑞典利率比别国涨得多，一个国家就占了其中 {nm(-m['five_worst'][0]['its_part'] * YEARS, 1)}%。</p>"
        "<p><b>什么算推翻，是看结果以前写好的：</b>相关是零或负；去掉美国后是零或负；去掉任何一个别的国家、或者去掉 2011–12 年后是零或负；利率变动把利差全部吐回去；或者 t 值不到 1.65。五条没有一条成立，所以<b>达标</b>。达标说明什么、不说明什么，看表 3。</p>"
    )
    rows = [row("去掉美国", w["US"]), row("七国全部", ALL7)]
    rows += [row("去掉" + CN[c], w[c]) for c in AVG if c != "US"]
    rows += [row("去掉 2011–12 年（欧债危机）", L["without_2011_12"])]
    t1 = table(
        "去掉哪一个国家都还在",
        head,
        rows,
        "名次的相关：1 是陡的一定赚得多，0 是毫无关系。t 值是平均数除以它自己的误差，2 以上不太像碰巧。第二列是每边一份本金、8 年久期，已扣短期利率，没扣交易成本。1987 年 2 月到 2021 年 12 月。",
        f"先看第一行。美国多数月份排在最陡，最怕这件事只是“一直买美国”；去掉它，相关从 {nm(ALL7['ic'])} 变成 {nm(NOUS['ic'])}，钱从 {nm(ALL7['money_year'] * YEARS, 1)}% 变成 {nm(NOUS['money_year'] * YEARS, 1)}%，还在。瑞典没有十年期期货可以交易，去掉它剩下的六国也还有 {nm(w['SE']['money_year'] * YEARS, 1)}%。"
        f"0.07 有多弱：{(SER['total'].astype(float) > 0).mean():.0%} 的月份赚钱，只比扔硬币好一点，要靠很多个月慢慢积累。",
    )
    sp, my = V["rank_against_return_split"]["seven"], V["money_year"]
    rows = [
        [
            k,
            sg(sp[c]),
            sg(my[c]["mean"] * YEARS, 1) + "%",
            nm(my[c]["error"] * YEARS, 1),
            why,
        ]
        for k, c, why in (
            ("收到的利差", "carry", "差不多是定好的：陡就是利差大"),
            ("后来的利率变动", "yield", "这一行才是市场的回答"),
            ("合计", "total", "检验看的是这一行"),
        )
    ]
    t1 += table(
        "这个结果有多少是算术：正的部分全是利差",
        ["收益的两部分", "对相关的贡献", "一年的钱", "误差（百分点）", "是什么"],
        rows,
        f"把收益拆成两块，两块加起来就是合计。为了能相加，这里拿名次和收益本身比，不是和收益的名次比，所以合计是 {nm(sp['total'])}，不是表 2 的 {nm(ALL7['ic'])}。误差是一年平均数上下可能差多少；平均数要有误差的两倍，才不太像碰巧。",
        f"就算利率完全乱动，相关也会是正的，约 {nm(sp['carry'])}；实际更低，因为陡的国家后来利率涨得多一点，扣掉了 {nm(-sp['yield'])}。只看名次，利率变动和陡不陡无关（0.00）；算上幅度就是负的，因为几次大的变动是反着来的。所以不能说“曲线陡，这国的债券就会涨”。能说的是：市场没有把利差全收回去。这一点也只是勉强看清：合计一年 {nm(my['total']['mean'] * YEARS, 1)}%，是误差的 {nm(my['total']['t'], 1)} 倍。",
    )
    r, f_, g = V["years_yields_rose"], V["years_yields_fell"], V["us_long_au_short"]
    rows = [
        [
            k,
            sg(v["carry"] * YEARS, 1) + "%",
            sg(v["yield"] * YEARS, 1) + "%",
            sg(v["money"] * YEARS, 1) + "%",
            sg(v["ic"]),
            sg(v["t"], 1),
        ]
        for k, v in (
            (f"七国利率平均上升的 {len(r['years'])} 年", r),
            (f"七国利率平均下降的 {f_['count']} 年", f_),
        )
    ]
    t1 += table(
        "利率上升的年份，利差吐回去一大半",
        ["年份", "利差", "利率变动", "合计", "名次的相关", "t 值"],
        rows,
        "按当年七国利率平均是升是降，把 35 年分成两堆。都是一年的数，大小和前面一样。检验之后才分的，不算证据。",
        f"两堆年份收到的利差一样多，差别在后来的利率：上升的年份吐回 {nm(-r['yield'] * YEARS, 1)}%，下降的年份没有吐。35 年里利率大体一路往下，这帮了忙。但按月份分就看不出这个差别（上升的月份一年 {nm(V['months_yields_rose']['money'] * YEARS, 1)}%，下降的月份 {nm(V['months_yields_fell']['money'] * YEARS, 1)}%），所以只当提醒。2022 年利率涨得最猛，正好是还没看过的一段。",
    )
    t1 += (
        "<p><b>是不是一个固定仓位。</b>"
        f"不是。把每个国家平均站的位置固定下来，一年只赚 {nm(V['fixed_place'] * YEARS, 1)}%；换来换去的部分赚 {nm(V['changing_place'] * YEARS, 1)}%。美国自己只贡献 {nm(V['by_country']['US']['all'] * YEARS, 1)}%，最多的是澳大利亚，{nm(V['by_country']['AU']['all'] * YEARS, 1)}%。"
        f"但同时买美国、卖澳大利亚的 {g['months']} 个月（占有美国数据的月份的 {g['months'] / g['of_months_with_us']:.0%}）赚了那段时间的 {g['share_of_gain']:.0%}，这一对还是最重要的一对。</p>"
    )
    fig = go.Figure(
        go.Bar(
            x=list(YEAR.index),
            y=list(YEAR.values),
            marker_color=[BLUE if v > 0 else ORANGE for v in YEAR],
            hovertemplate="%{x} 年：%{y:+.1f}%<extra></extra>",
        )
    )
    fig.update_xaxes(type="category", nticks=8, tickangle=0)
    c = chart(
        f"{len(YEAR)} 年里 {(YEAR > 0).sum()} 年是赚的，最后九年合起来是亏的",
        fig,
        "每根柱子是一年的收益：买最陡的两国、卖最平的两国，每边一份本金、8 年久期，已扣短期利率，没扣交易成本。青色赚，紫红色亏。1987 年只有 11 个月。",
        f"好年景集中在 1991 到 2013 年。2020 年亏 {nm(-YEAR['2020'], 1)}%，是最差的一年。最大的一次跌幅是 {nm(m['largest_fall'] * YEARS, 0)}%，从 1989 年 9 月跌到 1991 年 7 月，一年后才补回来。",
        legend=False,
        y="一年，占本金的 %",
    )
    rows = [
        [
            k,
            sg(v["carry"], 1) + "%",
            sg(v["yield_change"], 1) + "%",
            sg(v["total"], 1) + "%",
            nm(v["vol"], 1) + "%",
            nm(size(v["vol"]), 1),
        ]
        for k, v in ((k, span(k)) for k in SPAN)
    ]
    rows.append(
        [
            "全部",
            sg(m["carry_year"] * YEARS, 1) + "%",
            sg(m["yield_year"] * YEARS, 1) + "%",
            sg(m["mean_year"] * YEARS, 1) + "%",
            nm(m["vol_year"] * YEARS, 1) + "%",
            nm(size(m["vol_year"] * YEARS), 1),
        ]
    )
    f = 2 / S7["gross"]
    lo, hi = C7["cost_low"] * f, C7["cost_high"] * f
    t2 = table(
        "钱来自利差；利差越来越薄",
        ["时期", "利差", "利率变动", "合计", "波动", "10% 波动要几倍本金"],
        rows,
        "都是一年的数。合计 = 收到的利差 + 后来的利率变动（四舍五入，可能差 0.1）。利率变动为负，是说买的国家利率涨得比卖的国家多，把利差吐回去一部分。单位是占本金的百分比，没扣交易成本。最后一列：要做到一年 10% 的波动，买的和卖的国债加起来是本金的几倍。五个时期是检验以前就分好的；按它们加总是检验之后做的。",
        f"利差从一年 {nm(span('1987–1992')['carry'], 1)}% 薄到 {nm(LAST['carry'], 1)}%。中间二十年利率变动还帮了忙，2013 年以后反过来，吐回的比收到的还多。交易成本按这个大小算，一年约 {nm(lo, 1)}% 到 {nm(hi, 1)}%：对全部 35 年不要紧，对最近这点利差就吃掉两成到一半。",
    )
    names = {
        "1987-1989": "1987–89 年",
        "1990-1999": "1990–99 年",
        "2000-2009": "2000–09 年",
        "2010-2019": "2010–19 年",
        "2020-2021": "2020–21 年",
    }
    rows = [row(names[k], v) for k, v in L["by_decade"].items()]
    rows += [
        row("美国是最陡的一国", us["us_steepest"]),
        row("美国不是最陡的一国", us["us_present_not_steepest"]),
        row("美国加入以前（到 1993 年初）", us["before_the_us"]),
    ]
    t3 = table(
        "按年代、按美国站在哪里分",
        head,
        rows,
        "和前一张表同样的算法，只是把月份分开。上面五行按年代，下面三行按美国的位置。",
        f"1990 到 2019 年三个十年都是正的，头三年和最后两年是负的，但那两段都短，t 值不到 1，说明不了什么。美国是最陡一国的月份，相关是 {nm(us['us_steepest']['ic'])}，不是的时候只有 {nm(us['us_present_not_steepest']['ic'])}，t 值 {nm(us['us_present_not_steepest']['t'], 1)}：去掉美国以后关系还在，但它最清楚的时候正好是美国最陡的时候，这一点要留心。",
    )
    s = 10 / (m["vol_year"] * YEARS)
    hp = H["periods"]["全部"]
    rows = [
        [
            "买陡卖平（最陡两国减最平两国）",
            nm(m["mean_year"] * YEARS * s, 1) + "%",
            nm(m["sharpe"]),
            nm(m["largest_fall"] * YEARS * s, 0) + "%",
            sg(m["mean_month_in_worst_tenth_of_stocks"] * YEARS * s, 1) + "%",
        ],
        [
            "七国国债一直全拿着",
            nm(hp["ret"], 1) + "%",
            nm(hp["sharpe"]),
            nm(hp["max_dd"], 0) + "%",
            sg(hp["worst_stock_mean"], 1) + "%",
        ],
    ]
    t4 = table(
        "和什么都不挑、一直拿着七国国债比",
        ["做法", "一年平均", "夏普比率", "最大跌幅", "股灾时每月"],
        rows,
        "两行都是 1987–2021 年，已扣短期利率，没扣交易成本，按整段历史放大到一年 10% 的波动，只为好比较。夏普比率是每担一份波动一年赚多少。最后一列是八国股指平均跌得最多的 42 个月，平均一个月赚多少。对手：七国国债一直全拿着；同样的日子：1987 到 2021 年（买陡卖平从 1987 年 2 月起 419 个月，全拿着多算了 1 月这一个月）；同样的成本：两行都没扣交易成本；同样的现金利息：两行都扣掉了短期利率；同样的波动：一年 10% 和 10%；为什么拿它来比：什么都不挑、只拿着这几国国债，是最简单的做法。",
        "单独看，买陡卖平不如一直拿着。但一直拿着的钱大半来自 35 年里利率一路下降，不能指望再来一次；买陡卖平两边久期相同，全球利率一起降，它不直接赚。两行的夏普都偏高约一到两成，因为月平均的数据把波动抹平了。",
    )
    return "<h2 id='s3'>3. 检验：陡的国家后来赚得多吗</h2>" + intro + t1 + c + t2 + t3 + t4


def dist():
    s = pd.Series(list(H["monthly"].values())) * H["scale"]
    edges = np.arange(-11, 11.01, 1.0)
    n, _ = np.histogram(s, edges)
    mid = (edges[:-1] + edges[1:]) / 2

    def cdf(v):
        return 0.5 * (1 + math.erf((v - s.mean()) / s.std() / math.sqrt(2)))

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
            y=[len(s) * (cdf(b) - cdf(a)) for a, b in zip(edges[:-1], edges[1:])],
            name="同样宽的正态分布",
            mode="lines",
            line=dict(color=ORANGE, width=2, shape="spline"),
            hovertemplate="正态应有 %{y:.1f} 个月<extra></extra>",
        )
    )
    d = H["dist"]

    def ms(x):
        return "、".join(
            f"{k[:4]} 年 {int(k[5:])} 月（{sg(v * H['scale'], 1)}%）"
            for k, v in list(x.items())[:3]
        )

    c = chart(
        "七国国债一直全拿着，每月赚亏的分布：接近正态",
        fig,
        f"{d['n']:.0f} 个月（1987–2021 年），七国各拿一样大的久期，已扣短期利率，放大到一年波动 10%。美国从 1993 年算起。",
        f"偏度 {sg(d['skew'])}（0 是左右对称，负数是大亏比大赚多一点），超额峰度 {nm(d['excess_kurtosis'])}（0 是和正态一样，越大极端月份越多），尾巴只厚一点。最差三个月：{ms(H['worst'])}；最好三个月：{ms(H['best'])}。这是“资产本身”，还不是这张卡的做法。",
        x="月收益（%）",
        y="月数",
    )
    P = H["periods"]
    rows = [
        [
            k,
            nm(v["ret"], 1) + "%",
            nm(v["sharpe"]),
            nm(v["max_dd"], 0) + "%",
            sg(v["worst_stock_mean"], 1) + f"%（{v['worst_stock_n']} 个月）",
        ]
        for k, v in P.items()
    ]
    t = table(
        "七国国债全拿着，分年代",
        ["年代", "一年平均", "夏普比率", "最大跌幅", "股市最差的月份，平均每月"],
        rows,
        "已扣短期利率，没扣交易成本，整段波动调到 10%（用整段历史算，只为好比较）。夏普比率是每担一份波动一年赚多少。股市最差的月份是八国股指平均跌得最多的十分之一。",
        f"夏普 {nm(P['全部']['sharpe'])}，t 值 {nm(H['t_mean'])}（平均数是它自己误差的几倍，2 以上才算站得住；相邻月连着动已经算进去）。夏普没有算进去：月平均数据相邻月的相关有 {nm(H['acf1'])}，波动被低估，夏普约高估一到两成。这 35 年利率一路往下，利差只占一年 {nm(P['全部']['ret'], 1)}% 里的 {nm(P['全部']['carry_part'], 1)}%，其余来自利率下降，不能指望再来一次。"
        "公开论文里，这种全拿着的国债（夏普 0.74）也比只按利差做国家之间互比（0.52）好；那两个数是别人算的，没有扣成本，这里没有重做。",
    )
    rows = []
    for c0, v in R["stays"].items():
        q = R["panels"]["P1"]["slope_dist"][c0]
        rows.append(
            [
                CN[c0],
                nm(v["mean_slope"]),
                f"{v['inverted']:.0%}",
                f"{nm(q['min'], 1)} 到 {nm(q['max'], 1)}",
            ]
        )
    t2 = table(
        "九条曲线各自平均有多陡",
        ["国家", "平均斜率（到 2021 年）", "倒挂的月份", "最低到最高（到 2025 年 8 月）"],
        rows,
        "单位百分点。各国起点不同：美国 1993 年，瑞士 1999 年，日本 2002 年，其余 1986 年底，所以平均数不能直接排名次。",
        "英国有近四成的月份倒挂，瑞士几乎从不。瑞典最低的 −8.9 是 1992 年 9 月保卫汇率时短期利率冲高造成的。美国偏高有一部分是口径：它的短端是国库券，别国是银行间利率，后者多含一点银行的信用风险。",
    )
    return "<h2 id='s4'>4. 分布</h2>" + c + t + t2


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


def line(s, color, name, unit="个百分点"):
    return go.Scatter(
        x=[k + "-01" for k in s],
        y=list(s.values()),
        mode="lines",
        name=name,
        line=dict(color=color, width=2),
        hovertemplate="%{x|%Y-%m} " + name + "：%{y:.2f} " + unit + "<extra></extra>",
    )


def macro():
    seven = M["own_rate"]
    fig = go.Figure()
    cs = [c for c in CN]
    for (k, lab), col in zip(
        {"降了 0.5 点以上": "央行在降", "变动不到 0.5 点": "没怎么动", "升了 0.5 点以上": "央行在升"}.items(),
        (BLUE, GREY, ORANGE),
    ):
        fig.add_trace(
            bar(
                [CN[c] for c in cs],
                [seven[k]["by_country"][c] for c in cs],
                lab,
                col,
                text=False,
            )
        )
    pa = R["parts"]["all"]
    a, b, c_ = (seven[k] for k in seven)
    c1 = chart(
        "多数国家，央行刚降过息曲线就陡",
        fig,
        "每国按“自己的 3 个月利率过去一年动了多少”分三种月份，柱子是那些月份斜率的中位数。日本没有降过 0.5 以上，所以缺一根。",
        f"九国合起来，降息之后斜率中位数 {nm(a['median'])}，没动 {nm(b['median'])}，加息之后 {nm(c_['median'])}；英国和日本是例外。一个国家在队伍里往上走，几乎全是短期利率的功劳：相对斜率和相对短期利率一年的变动，相关是 {nm(pa['corr_short'])}。斜率本来就是减去短期利率算出来的，所以相关为负不稀奇；有用的是另一半：短期利率相对降 1 个百分点，10 年期利率只跟着降约 {nm(pa['ten_per_short'])} 个，补不回来。",
        y="斜率（百分点）",
    )
    fig = go.Figure(line(R["gap"], BLUE, "差距"))
    shade(fig, "1986-12-01")
    fig.update_yaxes(range=[0, 9])
    n = M["nber"]
    p = M["cpi"]
    c2 = chart(
        "最陡和最平的差距：到 2021 年，一段比一段窄",
        fig,
        "青线是最陡三分之一国家的平均斜率减最平三分之一的。灰带是美国的经济衰退。1992 年 9 月的尖峰是瑞典保卫汇率。",
        f"平均 3.2 个百分点（1994 年 5 月以前）、1.7（到 2014 年）、0.8（2015–2021 年）。各国通胀和央行越来越像，能赚的差距就越来越小。2022–25 年回到中位数 {nm(GAP['median_2022_25'])}。",
        legend=False,
        y="百分点",
    )
    rows = [
        [
            "美国经济衰退",
            f"{n['months_us']} / {n['months']}",
            nm(n["us_slope_recession"]),
            nm(n["us_slope_other"]),
            nm(n["gap_recession"]),
            nm(n["gap_other"]),
        ],
        [
            "美国通胀高于 3%",
            f"{p['high_n']}",
            nm(p["us_slope_high"]),
            nm(p["us_slope_low"]),
            nm(p["gap_high"]),
            nm(p["gap_low"]),
        ],
    ]
    t = table(
        "衰退和通胀时，曲线什么样",
        ["什么时候", "月数", "美国斜率：当时", "其余月份", "各国差距：当时", "其余月份"],
        rows,
        "单位百分点，月平均，到 2021 年。衰退那行的两个月数分别属于美国斜率（1993 年起）和各国差距（1986 年底起）。",
        "衰退时美联储降息，美国曲线更陡；通胀高时加息，曲线更平。各国之间的差距只变了一点点：衰退和通胀是大家一起经历的，拉开差距的是谁先动、动多少。别国的通胀和政策利率手里没有，所以别国的实际利率算不出来。",
    )
    r = M["recessions"]
    rows = []
    for k, lab in (
        ("1990-07", "1990"),
        ("2001-03", "2001"),
        ("2007-12", "2008"),
        ("2020-02", "2020"),
    ):
        for w, wl in (("before12", "前一年"), ("trough", "衰退结束")):
            v = r[k][w]
            rows.append(
                [f"{lab}，{wl}"]
                + [nm(v[c], 1) for c in ("US", "CA", "GB", "DE", "FR", "AU")]
            )
    t2 = table(
        "四次美国衰退：各国的曲线不是同时变陡",
        ["", "美国", "加拿大", "英国", "德国", "法国", "澳大利亚"],
        rows,
        "数字是斜率（百分点）。每次衰退看两个月：开始前一年，和结束的那个月。1990 年没有打开美国的数据。",
        "2008 年大家一起从平变陡。2001 年北美和英国变陡，德国、法国反而平了一点。1990 年德国刚统一、正在加息，曲线越来越平，英国、加拿大、澳大利亚的倒挂却在缓解。2020 年短期利率已经很低，谁的曲线都没动多少。各国不同步，才有东西可以互比。",
    )
    k, k2 = M["credit"], M["credit_no_treasury"]
    fig = go.Figure()
    for v, lab, col in (
        (k, "低评级公司债减美国国债", GREY),
        (k2, "低评级减高评级公司债", BLUE),
    ):
        fig.add_trace(
            bar(
                [CN[c] for c in AVG],
                [v["mean_by_country"][c] for c in AVG],
                lab,
                col,
                "%",
                k=1,
                text=col == BLUE,
            )
        )
    c3 = chart(
        "信用紧张的月份：美国国债多赚一点，没有第一眼看上去那么多",
        fig,
        f"信用利差扩大最多的 {k['months']} 个月，1993–2021 年，每国国债当月比七国平均多赚多少（8 年久期，没有放大）。利差有两种算法，各挑各的月份。“低评级”是投资级里最低的一档。",
        f"灰柱里美国多赚 {nm(k['mean_by_country']['US'])}%，但有一大半是算法造成的：那种利差要减去美国国债利率，美国国债一涨，利差自己就变大。青柱换成两种公司债相减，里面没有国债，美国只多赚 {nm(k2['mean_by_country']['US'])}%，法国少赚 {nm(-k2['mean_by_country']['FR'])}%。数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪。",
        y="当月，%",
    )
    return "<h2 id='s5'>5. 和宏观的关系</h2>" + c1 + c2 + t + t2 + c3


def rank():
    Y = PL["year"]
    ys = [y for y in Y if int(y) >= 1987]
    cs = list(CN)[::-1]
    z = [[None if Y[y][c] is None else 100 * Y[y][c] for y in ys] for c in cs]
    fig = go.Figure(
        go.Heatmap(
            x=ys,
            y=[CN[c] for c in cs],
            z=z,
            zmin=0,
            zmax=100,
            xgap=1,
            ygap=1,
            colorscale=[[0, BLUE], [0.5, "#f6f4ef"], [1, ORANGE]],
            colorbar=dict(
                orientation="h",
                y=1.02,
                yanchor="bottom",
                thickness=10,
                len=0.7,
                x=0.4,
                tickvals=[0, 50, 100],
                ticktext=["最陡", "中间", "最平"],
            ),
            hovertemplate="%{y} %{x}：%{z:.0f}（0 最陡，100 最平）<extra></extra>",
        )
    )
    fig.update_xaxes(type="category", nticks=10, tickangle=0)
    s = R["stays"]
    c1 = chart(
        "每年各国站在队伍的哪一头",
        fig,
        "青色是曲线最陡，紫红色是最平，浅色在中间，空白是没有数据。每格是一年 12 个月的平均名次。",
        f"颜色大多几年一换：德国从 1980 年代末的最陡走到九十年代初的最平，英国最平了整整 {s['GB']['longest_flat']} 个月（到 2008 年 11 月），之后翻到另一头。例外是 2009–2018 年：美国一直青，日本一直紫红。",
        height=360,
        legend=False,
    )
    fig = go.Figure()
    xs = [int(k) for k in R["ranks"]]
    fig.add_trace(
        go.Scatter(
            x=xs,
            y=list(R["ranks"].values()),
            mode="lines",
            line=dict(color=BLUE, width=2),
            name="名次的相关",
            hovertemplate="%{x} 个月后：%{y:.2f}<extra></extra>",
        )
    )
    fig.update_yaxes(range=[0, 1.02])
    c2 = chart(
        "名次能用几个月，三年后基本忘光",
        fig,
        "横轴是隔了几个月，纵轴是前后两次名次的相关：1 是完全没变，0 是毫无关系。1986 年底到 2021 年。",
        f"数据要晚一个多月才知道，一个月后名次还有 {nm(RC['1m'])} 的相关，所以晚一点不要紧。每个国家自己的长期平均只解释名次变化的 {E['ranks_last_and_turn']['fixed_average_share']:.0%}；但 2002 年以后凑齐九国的这一段，这个比例升到 {PL['fixed_share_nine']:.0%}。",
        legend=False,
        x="相隔的月数",
        y="相关",
    )
    fig = go.Figure()
    cc = list(CN)
    fig.add_trace(
        go.Bar(
            x=[CN[c] for c in cc],
            y=[100 * s[c]["steep"] for c in cc],
            name="在最陡一头",
            marker_color=BLUE,
            hovertemplate="%{x} 在最陡一头：%{y:.0f}% 的月份<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            x=[CN[c] for c in cc],
            y=[100 * s[c]["flat"] for c in cc],
            name="在最平一头",
            marker_color=ORANGE,
            hovertemplate="%{x} 在最平一头：%{y:.0f}% 的月份<extra></extra>",
        )
    )
    c3 = chart(
        "两头的常客：美国在最陡，日本在最平",
        fig,
        "每个国家有数据的月份里（到 2021 年），有百分之几落在最陡或最平的三分之一。",
        f"美国 {s['US']['steep']:.0%} 的月份在最陡一头，最长连续 {s['US']['longest_steep']} 个月（到 2018 年 3 月）；日本 {s['JP']['flat']:.0%} 在最平一头。去掉这两国，剩下七国的差距从 {nm(PL['gap_nine'])} 降到 {nm(PL['gap_without_us_jp'])} 个百分点，差距还在。"
        f"九国凑齐以后（2002–2021 年），澳大利亚也有 {ONE['nine_australia_flat_2002_21']:.0%} 的月份在最平一头。"
        f"但如果给美国扣掉 0.5 个百分点的口径差，它在最陡一头的时间就从 {PL['us_steep_share']:.0%} 掉到 {PL['us_steep_share_minus_half']:.0%}，在最平一头的升到 {PL['us_flat_share_minus_half']:.0%}：美国的名次经不起口径变化。",
        y="占月份的 %",
    )
    return "<h2 id='s6'>6. 谁陡谁平，能维持多久</h2>" + c1 + c2 + c3


def eras():
    P = R["size"]["periods"]
    ks = list(P)
    fig = go.Figure(
        bar(ks, [P[k]["gross"] for k in ks], "要几倍的国债", BLUE, "倍", text=False)
    )
    fig.data[0].text = [nm(P[k]["gross"], 1) for k in ks]
    fig.data[0].textposition = "outside"
    c = chart(
        "同样 10% 的波动，需要的国债从本金的两倍涨到九倍",
        fig,
        f"七国里三分之一对三分之一，把每一种分法都算一遍再平均（七国时 {S7['splits']:.0f} 种），看久期抵消后还剩多少波动。柱子是两边国债合起来是本金的几倍。月平均数据偏平滑，已按美国日数据修正（乘 {nm(R['size']['smoothing']['ratio'])}）。",
        "各国利率越走越像，剩下的波动越小，要的杠杆就越大。2013–2021 年最难做：要近九倍，能赚的差距却最小。2022 年以后略有好转。",
        legend=False,
        y="本金的倍数",
    )
    rows = [
        [
            k,
            f"{v['countries']}",
            f"{v['common']:.0%}",
            nm(v["gap"]),
            nm(v["gross"], 1),
            nm(v["carry_at_10"], 1) + "%",
        ]
        for k, v in P.items()
    ]
    t = table(
        "分时期：共同的部分、差距、杠杆",
        ["时期", "国家数", "利率变动里共同的部分", "陡减平（百分点）", "本金的倍数", "利率不动时一年拿到"],
        rows,
        "都是口径一致的七国（1987–92 年没有美国，六国）。最后一列是 10% 波动下，只要相对利率不动一年能收到的利差；它不是预期收益，陡的国家利率可能涨得更多。",
        "共同的部分从四成升到八成。最后一列从四到七个点降到三个点左右：差距小了，杠杆补不回来。",
    )
    e = E["euro_split_uncovered"]
    g = {k: v for k, v in R["euro"]["yield_gap"].items() if k >= "1999-01"}
    fig = go.Figure(line(g, ORANGE, "法国减德国"))
    fig.update_yaxes(rangemode="tozero")
    w = e["worst3_2011_12"]
    c2 = chart(
        "2011–12 年：同一种货币，法国和德国的国债也会分家",
        fig,
        "10 年期国债收益率，法国减德国。两国用同一个央行、同一个短期利率。",
        f"1999–2007 年只差 {nm(e['yield_gap_median_1999_2007'])}，2011 年 11 月到 {nm(e['yield_gap_high'])}。那个月买法国、卖德国亏 {nm(-w['2011-11'])}%（8 年久期，没有放大），平常一个月上下只有 {nm(e['usual_month_sd'])}%。法国在 2012 年曲线是九国最陡，陡里有一部分是违约风险：把久期抵消掉，这种亏损不会消失。"
        f"整个想法不靠这两年：2011–12 年的差距中位数 {nm(E['not_2011_12']['in_2011_12'])}，其余年份 {nm(E['not_2011_12']['outside'])}。意大利和西班牙手里没有数据，那里的裂口更大。",
        legend=False,
        y="百分点",
    )
    return "<h2 id='s7'>7. 不同时期</h2>" + c + t + c2


def others():
    fig = go.Figure()
    fig.add_trace(
        bar(
            [CN[c] for c in AVG],
            [ST["worst"]["mean"][c] for c in AVG],
            f"股市最差的 {ST['worst']['n']} 个月",
            BLUE,
            "%",
            k=1,
        )
    )
    b7 = BAD["mean_of_seven_and_stocks_fell"]
    fig.add_trace(
        bar(
            [CN[c] for c in AVG],
            [b7["by_country"][c] for c in AVG],
            f"股票和国债一起跌的 {b7['months']} 个月",
            ORANGE,
            "%",
            k=1,
        )
    )
    r2 = E["seven_comparable"]["stock_r2"]
    p = ST["spread"]
    c1 = chart(
        "股灾里钱往美国国债跑；股债一起跌时，美国没有什么特别",
        fig,
        "每国国债当月比七国平均多赚或少赚多少（8 年久期，没有放大，到 2021 年）。没有按斜率分。股市最差：八国股指平均跌超 3.8%。股债一起跌：八国股指平均在跌，七国国债平均也在跌（从 1993 年起）。",
        f"普通股灾里美国多赚 {nm(ST['worst']['mean']['US'])}%（中位数 {nm(ST['worst']['median']['US'])}%）；股债一起跌时它和别国差不多（{sg(b7['us'])}%）。如果改成只挑“美国国债跌”的月份，美国会少赚 {nm(-BAD['treasuries_and_stocks_fell']['us'])}%，看上去像是做空美国能防股债齐跌；可是美国国债跌、股票涨的 {BAD['treasuries_fell_stocks_rose']['months']} 个月，它也少赚 {nm(-BAD['treasuries_fell_stocks_rose']['us'])}%。所以那只是“挑了美国跌的月份，美国当然落后”，和股票无关。股票只能解释美国这一块波动的 {r2['US']:.0%}，别国不到 5%，所以这不是换了名字的股票仓位。",
        y="当月，%",
    )
    rows = [
        ["股市最差的月份", nm(p["worst_to_2021"]), "拉得更开"],
        ["股票和美国国债都跌，到 2021 年", nm(p["both_to_2021"]), "略开"],
        [
            f"股票和美国国债都跌，2022–25 年（{p['both_2022_25_n']} 个月）",
            nm(p["both_2022_25"]),
            "拉得更开",
        ],
        ["其余月份，到 2021 年", nm(p["other_to_2021"]), "平常"],
    ]
    t0 = table(
        "坏月份里，各国之间拉开多大",
        ["什么月份", "各国当月收益的分散程度（%）", ""],
        rows,
        "分散程度是七国当月收益之间的标准差，8 年久期。越大，这个仓位赚亏的幅度越大，不说明方向。",
        f"越是坏月份，各国走得越散，这时杠杆最难受。全球利率涨得最猛的 {ST['rate_shock']['months']} 个月也一样，分散从 {nm(ST['rate_shock']['spread_other'])} 升到 {nm(ST['rate_shock']['spread_in'])}。原来还担心两件事，都没有看到，但月份不多：股市波动冲高的 {FS['vol_spike']['months']} 个月，各国利率的相关是 {nm(FS['vol_spike']['in_state'])}，平时 {nm(FS['vol_spike']['other'])}，没有更同步；美元大涨的 {FS['dollar_rally']['months']} 个月，外国国债当月比美国多赚 {nm(FS['dollar_rally']['in_state'])}%，没有一起输给美国。",
    )
    k = R["panels"]["P8"]["rank_corr"]
    rows = [
        ["短期利率低的国家排前面", sg(k["短期利率低"]), "有一半像：陡的国家多半是低利率国家"],
        ["过去一年短期利率降得多的排前面", sg(k["短期利率 12 个月降得多"]), "只有一点像"],
        ["10 年期利率高的排前面", sg(k["十年期收益率高"]), "不是一回事"],
        ["过去一年 10 年期利率降得多的排前面（趋势）", sg(k["十年期收益率 12 个月降得多"]), "不是一回事"],
    ]
    t = table(
        "按斜率排队，和别的排法像不像",
        ["别的排法", "两种名次的相关", "意思"],
        rows,
        "每个月把九国按两种办法各排一次，看名次的相关，再取平均。1 是一样，0 是没关系。到 2021 年，只比名次，没有比收益。",
        "斜率不是换个说法的“买高利率”，也不是趋势。但它和“短期利率低”有一半重合，而货币的利差交易正好相反，做空的就是低利率的货币。两种仓位一起拿，会有一部分抵消，这一点没有验证。",
    )
    return "<h2 id='s8'>8. 和别的东西的关系</h2>" + c1 + t0 + t


CONTRACTS = [
    ["美国", "芝加哥期货交易所", "10 万美元", "1/64 点 = 15.6 美元", "对得上"],
    ["德国", "欧洲期货交易所", "10 万欧元", "0.01 = 10 欧元", "对得上，只有 40 个月"],
    ["法国", "欧洲期货交易所（2012 年起）", "10 万欧元", "0.01 = 10 欧元", "没有核对"],
    ["英国", "洲际交易所（伦敦）", "10 万英镑", "0.01 = 10 英镑", "对得上"],
    ["加拿大", "蒙特利尔交易所", "10 万加元", "0.01 = 10 加元", "对得上"],
    ["澳大利亚", "澳大利亚证券交易所", "10 万澳元", "0.005 个百分点，约 40 澳元", "没有核对"],
    ["日本", "大阪交易所", "1 亿日元", "0.01 = 1 万日元", "对不上：跟着 7 年期走"],
    ["瑞士", "欧洲期货交易所", "10 万瑞士法郎", "0.01 = 10 法郎", "没有核对，成交清淡"],
    ["瑞典", "没有活跃的 10 年期期货", "—", "—", "不能直接做"],
]


def cost():
    t = table(
        "在哪里交易，多大一张",
        ["国家", "交易所", "一张对应", "最小跳动", "我们的算法和期货对得上吗"],
        CONTRACTS,
        "交易所和合约大小是公开规格，2026 年 12 月 24 日凭所知写下，没有联网核对，下单前要再查。最后一列是用收益率推出来的月收益，和 2010 年 5 月以前真实期货的比较。",
        "九国里能直接做、又核对过的只有美国、德国、英国、加拿大。日本一张约合六十多万美元（按 1 美元 150 日元），是别国的六七倍，小账户配不平。",
    )
    k, lo, hi = C7, C7["cost_low"], C7["cost_high"]
    rows = [
        ["利差，利率不动时（中位数）", nm(k["carry_median_pct"], 1) + "%"],
        [
            "利差，四分之一到四分之三的月份",
            f"{nm(k['carry_q25'], 1)}% 到 {nm(k['carry_q75'], 1)}%",
        ],
        ["换国家的成本", f"{nm(k['trade_low'], 1)}% 到 {nm(k['trade_high'], 1)}%"],
        [
            "一年四次换到下一张合约的成本",
            f"{nm(k['roll_low'], 1)}% 到 {nm(k['roll_high'], 1)}%",
        ],
        ["成本合计", f"{nm(lo, 1)}% 到 {nm(hi, 1)}%"],
    ]
    t2 = table(
        "2002–2021 年，七国、10% 波动、两边共约八倍国债，一年收多少、付多少",
        ["项目", "占本金"],
        rows,
        "2002 年 4 月到 2021 年。成本按一个最小跳动算：低的一头是美国那样（约 0.015%），高的一头是澳大利亚那样（约 0.04%）。",
        f"成本占利差的一成到三成，大头不是换国家（{k['months_no_change']:.0%} 的月份一个国家都不用换），而是杠杆大、每季度要全部换一次合约。没算保证金占用、冲击成本，也没算外币盈亏换汇。",
    )
    return "<h2 id='s9'>9. 在哪里做，要花多少</h2>" + t + t2


def data():
    A = R["approx_single"]
    pr = R["approx_pairs"]
    me = R["month_end"]
    rows = [
        [
            CN[c],
            A[c]["from"][:4],
            f"{A[c]['months']}",
            nm(A[c]["corr"]),
            nm(A[c]["duration_fut"], 1),
            nm(A[c]["duration_par"], 1),
        ]
        for c in A
    ]
    t = table(
        "用收益率推出来的收益，和真实期货比",
        ["国家", "从哪年", "月数", "月收益的相关", "期货实际的久期", "十年期国债的久期"],
        rows,
        "期货取每周最后一个价格，在月里平均，再和月平均收益率推出来的同一个月比，到 2010 年 5 月为止。相关 1 是完全一致。",
        f"美国、英国、加拿大、德国都在 {nm(min(A[c]['corr'] for c in ('US', 'GB', 'CA', 'DE')))} 以上，两国之差也有 {nm(pr['GB-DE']['corr'])} 到 {nm(pr['GB-CA']['corr'])}。日本只有 {nm(A['JP']['corr'])}，原因有两个：期货跟着约 7 年的债走，而且日本这条收益率是月末读数。",
    )
    fc = E["slope_is_futures_carry"]
    return (
        "<h2 id='s10'>10. 数据从哪来、哪里有问题</h2><ul>"
        "<li><b>收益率：</b>经合组织的 10 年期国债收益率和 3 个月银行间利率，经圣路易斯联储的公开数据库（FRED）；美国用 10 年期国债和 3 个月国库券，1993 年起。都到 2025 年 8 月。六国从 1986 年 12 月凑齐，美国 1993 年 1 月、瑞士 1999 年 7 月、日本 2002 年 4 月加入。中间没有缺月。</li>"
        f"<li><b>新发现的问题：瑞士和日本的 10 年期收益率不是月平均，是月末读数。</b>月平均的数据，这个月的变动和上个月有约 0.3 的相关，这两国是 {nm(me['CH']['own_lag'])} 和 {nm(me['JP']['own_lag'])}；它们和美国<b>月末</b>利率的关系（{nm(me['CH']['us_month_end'])}、{nm(me['JP']['us_month_end'])}）也比和美国月平均的（{nm(me['CH']['us_average'])}、{nm(me['JP']['us_average'])}）近，其余七国正相反。日本期货也说同一件事：和期货的月末价相关 {nm(me['JP']['future_last_week'])}，和月平均价只有 {nm(me['JP']['future_average'])}。"
        f"后果很大：同一个国家，用月末减去用月平均，凭空就有一年 {nm(me['false_spread_vol_pct'], 1)}% 的“差异”（8 年久期），和两国之间真实的差异（一年 4% 到 5%）一样大。所以本页凡是用到收益的地方只用其余七国，斜率和名次仍用九国。</li>"
        f"<li><b>月平均还有一个毛病：</b>数字被抹平了，波动低估约 {R['size']['smoothing']['ratio'] - 1:.0%}，相邻月会连着动。所以从知道名次到开始算收益，中间要空一个月。八个外国没有日数据，月末和月中的差别看不到；美国的斜率，第十个交易日和月末读，一般差 {nm(R['panels']['P1']['us_tenth_session_minus_month_end']['sd'])}，最多差过 {nm(R['panels']['P1']['us_tenth_session_minus_month_end']['max_abs'])}。</li>"
        "<li><b>口径不一：</b>美国短端是国库券，别国是银行间利率，2007–08 年差得最多，美国看上去比实际陡。</li>"
        "<li><b>国家不一样：</b>原来的想法里有意大利、西班牙和韩国，手里没有；多了澳大利亚、瑞典和瑞士。没有用别的数据去补。</li>"
        f"<li><b>期货价格：</b>公开的 pysystemtrade 数据，只核对过 2010 年 5 月以前的每周和每月收益，之后没有用。本来还想用近月和远月的价差直接核对斜率，按月对不上：日本第二张合约的价格 {fc['JP']['weeks_second_price_unchanged_post_hoc']:.0%} 的星期没变过，是旧价；其余国家的价格在动，对不上的原因没有查清。美国和英国按年取中位数，两者的相关有 {nm(fc['US']['corr_year_medians_post_hoc'])} 和 {nm(fc['GB']['corr_year_medians_post_hoc'])}，加拿大只有 {nm(fc['CA']['corr_year_medians_post_hoc'])}。</li>"
        "<li><b>股票和衰退：</b>八国股指（经合组织，月平均，不含分红）；衰退日期来自美国国家经济研究局。数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪。</li>"
        "<li><b>以前看过什么：</b>加拿大、澳大利亚、法国、瑞典国债的 12 个月趋势和后来三个月的收益，看过两次，到 2021 年，都看不出关系。德国、英国、日本看过同样算法的国债收益、股债相关、12 个月和 1 个月趋势，到 2021 年 11 月。那些都是一个国家和自己比，没有一次把国家放在一起按斜率排。</li></ul>"
        + t
    )


def ideas():
    a, b = SETS["七国：同一口径"], SETS["六国：有十年期期货"]
    return (
        "<h2 id='s11'>11. 能衍生的想法</h2><p>这三个都没有检验过。</p><ol>"
        f"<li><b>和自己的过去比，而不是国家之间比高低。</b>每国的斜率减去自己过去十年（至少五年）的平均，再排队。这样就没有“永远买美国”：固定平均只剩 {PL['fixed_share_own_history']:.0%}，一年后名次的相关仍有 {nm(PL['rank_corr_own_history_12'])}。谁付钱：同样是只买本国债的机构，在本国央行刚降过息、长债最没人要的时候。推翻它的结果：比原始排队还差，或者只在一个国家有用。</li>"
        f"<li><b>把底仓的一部分美国久期换成别国的。</b>只在美国曲线是最平的一头时才换，久期总量不变。谁付钱：不管贵贱都要买美债避险的人。推翻它的结果：换过以后收益没有更高，或者股灾里少掉的保护比多收的利差更贵。这不是防股债齐跌的办法：那种月份里美国没有比别国更差。</li>"
        "<li><b>欧元区内部的利差单独做。</b>法国、意大利、西班牙对德国，用同一个短期利率，差的全是财政风险。谁付钱：不许持有低评级国债的银行和保险公司。推翻它的结果：收益全来自 2012 年央行出手以后的几个月。意大利和西班牙的数据要先补。</li></ol>"
        f"<p class='kind'>为什么不直接只留能交易的六国（澳、加、德、法、英、美）：2002–2021 年里美国 {b['most_steep'][1]:.0%} 的月份最陡、澳大利亚 {b['most_flat'][1]:.0%} 最平，排队又变回固定仓位。加上瑞典的七国也好不了多少（{a['most_steep'][1]:.0%} 和 {a['most_flat'][1]:.0%}）。去掉美国，差距从 {nm(ONE['gap_2002_21'])} 降到 {nm(ONE['gap_2002_21_without_us'])} 个百分点，所以检验时一定要带上“没有美国”那一行；第 3 节看了，去掉美国还在。</p>"
    )


def unknown():
    return (
        "<h2 id='s12'>12. 还不知道的</h2><ul>"
        "<li><b>换成真实的期货价格还赚不赚。</b>检验用的是收益率推出来的收益。美国、英国、加拿大、德国和期货对得上；澳大利亚、法国、瑞典没有核对过。</li>"
        "<li><b>2022 年以后还赚不赚。</b>没有看，留给下一次。那几年各国的差距回到了中位数 "
        + nm(GAP["median_2022_25"])
        + " 个百分点，比之前宽。</li>"
        "<li><b>最后九年不赚，是暂时的还是不会回来了。</b>九年太短，分不清。利差薄了是事实；要是各国央行以后又各走各的，它才会厚回来。</li>"
        "<li>瑞士和日本的月平均收益率是什么样。手里只有月末读数，要换一个来源。</li>"
        "<li>法国、澳大利亚的期货和收益率对不对得上：没有核对过的期货历史。</li>"
        "<li>2010 年以后真实期货的收益、现在的买卖价差和保证金：没有数据。</li>"
        "<li>别国的滚动收益到底有多大：每国只有两个期限，画不出曲线。</li></ul>"
    )


def main():
    secs = [
        ("先看结论", conclusion),
        ("这是什么东西", what),
        ("检验：陡的国家后来赚得多吗", look),
        ("分布", dist),
        ("和宏观的关系", macro),
        ("谁陡谁平，能维持多久", rank),
        ("不同时期", eras),
        ("和别的东西的关系", others),
        ("在哪里做，要花多少", cost),
        ("数据从哪来、哪里有问题", data),
        ("能衍生的想法", ideas),
        ("还不知道的", unknown),
    ]
    parts = [f() for _, f in secs]
    toc = (
        "<div class='toc'><b>目录</b>　"
        + "　".join(f"<a href='#s{i}'>{i} {h}</a>" for i, (h, _) in enumerate(secs, 1))
        + "</div>"
    )
    css = (
        ".tw{overflow-x:auto;-webkit-overflow-scrolling:touch}.how{color:#57606a}.box li{margin:7px 0}.toc a{white-space:nowrap}"
        "@media (max-width:760px){.tw table{display:table;width:max-content;max-width:none}.tw td,.tw th{max-width:9em}}"
    )
    html = (
        page_head("IDEA-098 各国国债互比 · 数据探索", plotly_script(), css)
        + "<h1>买曲线陡的国家、卖曲线平的国家，值不值得做（IDEA-098）· 数据探索和一次检验</h1>"
        + "<p class='kind'>2026-12-24 · 九个国家的十年期国债，只看利差，不看趋势 · 1986 年 12 月到 2025 年 8 月（收益只看到 2021 年）· 含一次检验</p>"
        + parts[0]
        + toc
        + "".join(parts[1:])
        + "</body></html>"
    )
    OUT.write_text(html + "\n")
    print(OUT.name, f"{OUT.stat().st_size / 1e6:.1f} MB", _n)


if __name__ == "__main__":
    main()

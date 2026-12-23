"""The Chinese exploration page "US Treasuries, how long to hold" (G279, 2026-12-23, exploration agent for the lead).

Draws ``results.json`` (written by ``maturity.py``); nothing is computed here except differences and shares of those
numbers. Usage (repo root):
    python knowledge/studies/2026-12-23_exploration_treasury-maturity/build_page.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.eda.explore import nber_cycles
from knowledge.shared.page_look import FONT, INK, LINK, LOOKS, favicon

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-23_美债拿多长_数据探索.html"
MARKET = "../2026-12-22_exploration_treasuries/2026-12-22_美债_数据探索.html"
R = json.loads((HERE / "results.json").read_text())
LOOK = LOOKS["explore"]
GREY, ORANGE, TEAL, BLUE = "#8c959f", "#d9622b", "#0b7fa3", "#1553a8"
TENORS = ["2", "5", "10", "30"]
YEARS = {"2": "2 年", "5": "5 年", "10": "10 年", "30": "30 年"}
RAMP = {"2": "#8fcbdc", "5": "#3d9cb8", "10": "#0b6884", "30": "#06323f"}
FUND = {
    "SHY": "1–3 年国债基金（SHY）",
    "IEF": "7–10 年国债基金（IEF）",
    "TLT": "20 年以上国债基金（TLT）",
    "TIP": "通胀保值国债基金（TIP）",
}
SIGNAL = {
    "carry": "049　持有收益",
    "policy": "050 的替代　政策利率减 2 年期",
    "supply": "005　长端对短端的供给压力",
    "trend": "趋势　过去 12 个月涨没涨",
}
_fig, _tab, _toc = [0], [0], []

CSS = f"""
body{{font-family:{FONT};color:{INK};background:#fff;margin:0 auto;max-width:920px;padding:0 16px 60px;line-height:1.7;font-size:15.5px}}
header{{background:{LOOK.ground};border-left:8px solid {LOOK.sign};padding:16px 18px;margin:0 -16px 18px}}
header p{{margin:4px 0;color:{LOOK.words}}}h1{{font-size:24px;line-height:1.35;margin:2px 0 6px}}
h2{{font-size:19px;border-bottom:2px solid {LOOK.sign};padding-bottom:4px;margin-top:40px}}h3{{font-size:16px;margin:22px 0 4px}}
a{{color:{LINK}}}.small{{color:#57606a;font-size:13.5px}}
.box{{border:2px solid {LOOK.sign};border-radius:8px;padding:6px 16px;background:#f6fbfd}}.box li{{margin:9px 0}}
.wide{{overflow-x:auto;max-width:100%}}table{{border-collapse:collapse;font-size:13.5px;margin:4px 0}}
th,td{{border:1px solid #d0d7de;padding:5px 8px;vertical-align:top;text-align:left}}th{{background:{LOOK.ground};color:{LOOK.words}}}
.num td{{white-space:nowrap}}.num td+td{{text-align:right}}.cap{{font-weight:600;margin:22px 0 4px}}
.how,.means{{margin:4px 0;font-size:14.5px}}.how{{color:#57606a}}
@media (max-width:600px){{body{{font-size:15px}}table{{font-size:12.5px}}th,td{{padding:4px 5px}}th{{min-width:3.4em}}}}
.toc a{{display:inline-block;margin:2px 14px 2px 0}}.plotly-graph-div{{max-width:100%}}
"""

# a wrapped legend on a narrow screen must not sit on the plot or on a panel title
FIT_LEGENDS = """<script>
function fitLegends() {
  document.querySelectorAll('.js-plotly-plot').forEach(function (g) {
    var legend = g.querySelector('.legend');
    if (!legend) return;
    var bottom = legend.getBoundingClientRect().bottom - g.getBoundingClientRect().top;
    var need = Math.ceil(bottom) + (g.querySelector('.annotation-text') ? 28 : 6);
    var top = g._fullLayout.margin.t;
    if (need > top) {
      var tall = g._fullLayout.height + need - top;
      g.style.height = tall + 'px';
      Plotly.relayout(g, {'margin.t': need, height: tall});
    }
  });
}
window.addEventListener('load', function () { setTimeout(fitLegends, 100); });
window.addEventListener('resize', function () { setTimeout(fitLegends, 400); });
</script>"""


# ------------------------------------------------------------------------------------------------------------- pieces
def h2(title: str) -> str:
    n = len(_toc) + 1
    _toc.append((n, title))
    return f"<h2 id='s{n}'>{n}　{title}</h2>"


def p(text: str, cls: str = "") -> str:
    return f"<p class='{cls}'>{text}</p>" if cls else f"<p>{text}</p>"


def table(title, head, rows, num=True) -> str:
    _tab[0] += 1
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    cls = " class='num'" if num else ""
    return (
        f"<p class='cap'>表 {_tab[0]}　{title}</p><div class='wide'><table{cls}>"
        f"<thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>"
    )


def chart(title, fig, how, means, height, legend=True, top=14) -> str:
    _fig[0] += 1
    fig.update_layout(
        template="plotly_white",
        font=dict(family=FONT, size=12, color=INK),
        margin=dict(l=8, r=8, t=max(top, 58) if legend else top, b=30),
        height=height,
        showlegend=legend,
        hovermode="closest",
        legend=dict(orientation="h", x=0, yref="container", y=0.995, yanchor="top"),
    )
    fig.update_yaxes(automargin=True)
    fig.update_xaxes(automargin=True)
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


def pc(x, n=1, sign=False) -> str:
    return f"{x:{'+' if sign else ''}.{n}f}%".replace("-", "−")


def nu(x, n=2, sign=False) -> str:
    return f"{x:{'+' if sign else ''}.{n}f}".replace("-", "−")


def recessions(fig, first="1993-01", **kw) -> None:
    for _, c in nber_cycles().iterrows():
        if c["trough"] >= pd.Period(first, "M"):
            fig.add_vrect(
                x0=(c["peak"] + 1).start_time,
                x1=c["trough"].end_time,
                fillcolor=GREY,
                opacity=0.22,
                line_width=0,
                **kw,
            )


def inflation_years():
    """(years, of which opposite) with the year's inflation below 2%, and the same for the rest."""
    t = pd.DataFrame(R["years"]["rows"])
    a, b = t[t["cpi"] < 2], t[t["cpi"] >= 2]
    return (len(a), int((a["corr"] <= 0).sum())), (len(b), int((b["corr"] <= 0).sum()))


# ------------------------------------------------------------------------------------------------------------ sections
def conclusion() -> str:
    a = R["split"]["parts"]["1993–2025"]
    b = R["scorecards"]["bonds"]
    f, g = R["scorecards"]["funds"], R["scorecards"]["bonds_in_funds_window"]
    e = R["macro"]["two_easings"]
    falls = [-100 * b[m]["max_drawdown_10"] for m in TENORS]
    s = R["signals"]
    v = R["falls"]["2022"]["same_vol"]
    u = R["falls"]["2022"]["bonds"]
    low, high = inflation_years()
    n = s["window"][2]
    ag = s["agree"]
    return (
        "<div class='box'><h3>先看结论</h3><ul>"
        "<li><b>拿得越长，赚得越多；每冒一份险，却是拿得越短赚得越多，不过后一条不牢。</b>1993 年 2 月到 2025 年 9 月，2、10、30 年期每年比现金多赚 "
        f"{pc(100 * a['2']['excess'])}、{pc(100 * a['10']['excess'])}、{pc(100 * a['30']['excess'])}；夏普比率（多赚的钱除以波动，越高越划算）是 "
        f"{nu(b['2']['sharpe'])}、{nu(b['10']['sharpe'])}、{nu(b['30']['sharpe'])}；放到同样 10% 的波动上，按月末看，最深都跌过 {min(falls):.0f}% 到 {max(falls):.0f}%。"
        f"不牢在三处：2001–2003 年和 2007–2008 年两轮降息只占 {100 * e['months'] / b['2']['months']:.0f}% 的时间，却给了 2 年期 {100 * e['share']['2']:.0f}% 的钱；"
        f"2020 年以后，同样波动下亏得最多的就是它；真实的 1–3 年基金从 2004 年算起，夏普只有 {nu(f['SHY']['sharpe'])}（同一段时间算出来的 2 年期是 {nu(g['2']['sharpe'])}）。</li>"
        f"<li><b>10 年期多赚的 {pc(100 * a['10']['excess'])} 里，约四分之三来自票息和“滚动”，这两样买入那天就看得见。</b>"
        f"30 年期不同：{100 * a['30']['move'] / a['30']['excess']:.0f}% 来自利率一路下行，以后不能指望再来一次。"
        "对 049 号卡来说：它读的票息和滚动确实是平均报酬的大头，但长债每个月涨跌多少，主要看利率变化，那是它读不到的。</li>"
        f"<li><b>三张卡都在回答“拿多长”，读数却很少一致。</b>{n} 个月末里，三个读数同时说“拿长”的只有 {s['cards_same']} 个"
        f"（{100 * s['cards_same'] / n:.0f}%），同时说“拿短”的一个也没有。分开看，049 有 {100 * s['own']['carry']['long_share']:.0f}% 的月末说拿长，"
        f"几乎等于一直拿着；050 的替代读数（政策利率减 2 年期利率）只有 {100 * s['own']['policy']['long_share']:.0f}%，两者方向相同的月末只有 {100 * ag['carry']['policy']['same']:.0f}%。</li>"
        f"<li><b>换期限躲不开 2022 年那种下跌。</b>放到同样的波动上，2、5、10、30 年期从 2021 年底到 2022 年 10 月分别亏 "
        f"{nu(-v['2'], 0)}%、{nu(-v['5'], 0)}%、{nu(-v['10'], 0)}%、{nu(-v['30'], 0)}%。2013 年躲得开：那次短端利率几乎没动。"
        f"没缩放的时候，2022 年 2 年期只亏 {nu(-u['2']['total'], 0)}%，30 年期亏 {nu(-u['30']['total'], 0)}%，但那是因为短债本来风险就小。"
        "对 005 号卡这种只在期限之间挑的做法：换到短端等于少拿风险，不是找到了避风港。</li>"
        f"<li><b>通胀低，股债几乎总是反向；通胀不低，就分不清了。</b>年通胀低于 2% 的 {low[0]} 年里有 {low[1]} 年反向，债券能给股票当保险；"
        f"高于 2% 的 {high[0]} 年里 {high[1]} 年反向、{high[0] - high[1]} 年同向。1993–1997 年通胀不到 3%，股债却同向；2011 年通胀 3.1%，反向得最厉害。"
        "所以只看通胀，判断不了长债能不能给股票当保险。三张卡的读数里都没有这一项。</li></ul></div>"
    )


def sec_what() -> str:
    c = R["curves"]["2010-12-31"]
    t, k = c["still"]["10"], c["curve"]
    names = {
        "2006-12-29": ("2006 年底", GREY),
        "2010-12-31": ("2010 年底", TEAL),
        "2023-06-30": ("2023 年 6 月", ORANGE),
        "2025-09-30": ("2025 年 9 月", INK),
    }
    fig = go.Figure()
    x = ["3 个月", "2 年", "5 年", "10 年", "30 年"]
    for day, (name, col) in names.items():
        fig.add_trace(
            go.Scatter(
                x=x,
                y=list(R["curves"][day]["curve"].values()),
                name=name,
                mode="lines+markers",
                line=dict(color=col, width=2),
                hovertemplate="%{x}：%{y:.2f}%<extra>" + name + "</extra>",
            )
        )
    fig.update_yaxes(title="收益率（%）", rangemode="tozero")
    fig.update_xaxes(title="离到期还有多久")
    rows = []
    for day, (name, _) in names.items():
        for m in ("2", "10", "30"):
            s = R["curves"][day]["still"][m]
            rows.append(
                [
                    name,
                    YEARS[m],
                    pc(s["coupon"], 2, True),
                    pc(s["roll"], 2, True),
                    pc(s["coupon"] + s["roll"], 2, True),
                    nu(s["cushion"], 2, True),
                ]
            )
    end = R["curves"]["2025-09-30"]["still"]
    return (
        h2("这是什么东西")
        + p(
            "国债是借钱给美国政府。“拿多长”就是借多久：1–3 年、7–10 年，还是 20 年以上。借得越久，利率一变，价格动得越多。"
            "利率上升 1 个百分点，2 年期大约跌 2%，10 年期大约跌 8%，30 年期大约跌 16%。愿意借长的人因此要一点补偿，"
            "这点补偿叫期限溢价。谁付？想把利率锁定很多年的借款人，首先是财政部自己。"
        )
        + p(
            "谁拿着？各国央行、保险公司、养老金、银行和基金，其中很多人不是为了赚这点补偿，而是规定要拿。普通人买得到的是基金："
            "1–3 年（代码 SHY）、7–10 年（IEF）、20 年以上（TLT），还有本金跟着物价走的通胀保值国债（TIP）。"
        )
        + p(
            "期限溢价没有报价，只能估。不用模型的办法是看“持有收益”：假如整条曲线一年不动，这只债券会比现金多赚多少。它有两块：<br>"
            "<b>票息</b>：债券的利率减去短期国库券的利率。<br>"
            "<b>滚动</b>：过了一年，10 年期变成 9 年期。曲线向上翘的时候，9 年期的利率更低，所以价格会涨一点。"
        )
        + p(
            f"<b>真实的例子。</b>2010 年 12 月 31 日，3 个月国库券 {pc(k['DTB3'], 2)}，5 年期 {pc(k['DGS5'], 2)}，10 年期 {pc(k['DGS10'], 2)}。"
            f"在 5 年和 10 年之间连直线，9 年期约 {pc(t['yield_one_shorter'], 2)}。买 10 年期拿一年，曲线不动的话："
            f"票息多赚 {pc(t['coupon'])}，滚动多赚 {pc(t['roll'])}，合计 {pc(t['coupon'] + t['roll'])}。"
            f"所有利率要一起上升 {nu(t['cushion'])} 个百分点，才会把它吃光。这 {nu(t['cushion'])} 就是“垫子”。"
        )
        + chart(
            "同样是 10 年期：2010 年底曲线很陡，垫子厚；2023 年曲线倒挂，垫子是负的",
            fig,
            "横轴是期限，纵轴是当天的收益率。线向右上翘（2010 年底），拿长债有票息和滚动可赚；线向右下斜（2023 年 6 月，叫倒挂），曲线不动的话，拿长债还不如拿现金。",
            f"2010 年底 10 年期有 {nu(t['cushion'])} 个百分点的垫子，2023 年 6 月是 {nu(R['curves']['2023-06-30']['still']['10']['cushion'])}，"
            f"2025 年 9 月底只有 {nu(end['10']['cushion'])}。后面要讲的 049 号卡，读的就是这个数。",
            380,
        )
        + table(
            "假如曲线一年不动，会比现金多赚多少（百分点）；垫子 = 利率一起升多少会把它吃光",
            ["日期", "期限", "票息", "滚动", "合计", "垫子"],
            rows,
        )
        + p(
            f"曲线、拍卖、持有人和利率的长历史，见<a href='{MARKET}'>美债市场那一页</a>，这里不重画。",
            "small",
        )
    )


def sec_cards() -> str:
    s = R["signals"]
    o, m = s["own"], s["carry_made_of"]
    e = s["example"]
    w = s["supply_weakest"]
    q = s["supply_examples"]["2021-06-30"]
    total = sum(q[k]["supply"] for k in q)
    left = q["TLT"]["supply"] - q["TLT"]["fed"]
    last = s["lines"]["policy"]
    pol = dict(zip(last["x"], last["y"]))["2025-03-31"]
    fig = make_subplots(
        rows=4,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.06,
        subplot_titles=[
            SIGNAL["carry"] + "（每份风险的垫子，百分点）",
            "050 的替代　政策利率减 2 年期（百分点）",
            "005　长端减短端的得分（标准差的倍数）",
            "趋势　12 个月前到 1 个月前的涨幅（%）",
        ],
    )
    for i, k in enumerate(SIGNAL, 1):
        d = s["lines"][k]
        y = np.array(d["y"], dtype=float)
        for part, col, name in (
            (np.where(y > 0, y, 0), TEAL, "说拿长"),
            (np.where(y > 0, 0, y), ORANGE, "说拿短"),
        ):
            fig.add_trace(
                go.Scatter(
                    x=d["x"],
                    y=part,
                    fill="tozeroy",
                    mode="lines",
                    line=dict(color=col, width=1, shape="hv"),
                    name=name,
                    legendgroup=name,
                    showlegend=i == 1,
                    customdata=y,
                    hovertemplate="%{x|%Y-%m}：%{customdata:.2f}<extra>"
                    + name
                    + "</extra>",
                ),
                row=i,
                col=1,
            )
    recessions(fig, "2003-01", row="all", col=1)
    fig.update_annotations(font_size=12, x=0, xanchor="left")
    return (
        h2("三张卡各读什么")
        + p("三张卡都已经检验过，下面的结果是当时的记录，没有重做。这里新做的只有一件事：把读数画出来，数一数，比一比，不看谁对。")
        + "<h3>049　久期的持有收益，就是看得见的期限溢价</h3>"
        + p("<b>想法。</b>垫子厚的时候拿长债，薄的时候少拿。付钱的是想锁定长期利率的借款人；保险公司、养老金和央行不计较价格地买，会把这份钱压薄。")
        + p(
            f"<b>读数怎么来。</b>2025 年 3 月 31 日，7–10 年国债基金：收益率比国库券低 {pc(-e['IEF']['carry'], 2)}，滚动 {pc(e['IEF']['roll'], 2, True)}，"
            f"加起来除以久期 7.3（利率变 1 个百分点，价格大约变 7.3%），得 {nu(e['IEF']['score'], 3)} 个百分点：垫子几乎没有。"
        )
        + p(
            f"<b>长什么样。</b>267 个月末里 {100 * o['carry']['long_share']:.0f}% 是正的，22 年只换向 {o['carry']['turns']} 次。负的时候集中在两段："
            f"2006 年 8 月到 2007 年 3 月，2022 年 10 月到 2024 年 10 月，都是曲线倒挂。平均来看，7–10 年基金的读数里票息占 {pc(m['IEF']['carry'], 2)}，"
            f"滚动占 {pc(m['IEF']['roll'], 2)}；1–3 年基金的滚动（{pc(m['SHY']['roll'], 2)}）比票息（{pc(m['SHY']['carry'], 2)}）还大。"
        )
        + p(
            "<b>记录的结果。</b>卡上试过两种用法。第一种是决定什么时候拿：统计检验过线（2026-10-28），读数和以后收益的相关是 0.223，t 值 2.64。"
            "但它不能当策略用。一直拿着不动就有 0.180，它只多出 0.043，分不清是不是运气（t 值 0.74）。做成可交易的版本，夏普 0.361，一直拿着 7–10 年基金是 0.365。"
            "而且前半段相关 0.410，后半段只剩 0.036。第二种是比较哪个期限更好：没过，相关 −0.064（t 值 −1.76），方向还反了。"
        )
        + "<h3>050　期货定价的利率路径，低估了整轮周期</h3>"
        + p(
            "<b>想法。</b>美联储的加息和降息一旦开始，通常比市场当时想的走得更远。市场定价要降息，就拿长债。它没有被迫付钱的人，只有看错的人，"
            "这是它最弱的地方。"
        )
        + p(
            f"<b>读数怎么来。</b>原来的信号用联邦基金期货（押注政策利率的合约），交易所的数据不能放在这里，所以图里是卡上写明的替代：政策利率减 2 年期国债利率。"
            f"大于零，表示市场觉得以后利率会更低。2025 年 3 月底是 {nu(pol, 2, True)} 个百分点。<b>它不是那张卡的信号，只是相近的东西。</b>"
        )
        + p(
            f"<b>长什么样。</b>只有 {100 * o['policy']['long_share']:.0f}% 的月末说拿长。最长的一段“拿短”连着 {o['policy']['longest_short']} 个月"
            "（2008 年 4 月到 2019 年 2 月）。2015 年以前政策利率在零附近，2 年期不可能比它低多少，读数就卡住了，这正是卡上事先写的失效条件；"
            "2016 到 2018 年是另一回事：市场一直在等下一次加息，2 年期总比政策利率高。"
        )
        + p(
            "<b>记录的结果。</b>没过（2026-10-28，用期货的那一版，2010 年 6 月到 2025 年 4 月）：读数和以后的收益几乎没有关系，前半段和后半段的方向还相反；"
            "做成可交易的版本，不如把几只国债基金平均拿着。具体数字是用交易所数据算的，这里不写。"
        )
        + "<h3>005　谁失去了不计较价格的买家，谁就最弱</h3>"
        + p("<b>想法。</b>财政部在某一段多发债，央行又少买，那一段就得降价才卖得掉。付钱的是不计较价格的持有人：央行、保险公司、养老金。")
        + p(
            f"<b>读数怎么来。</b>数过去 63 个交易日。2021 年 6 月底，财政部共发 {total:,.0f} 亿（十亿美元计为 {total:.0f}）。".replace(
                f"{total:,.0f} 亿（十亿美元计为 {total:.0f}）",
                f"{total * 10:,.0f} 亿美元付息国债",
            )
            + f"其中 10 年以上 {q['TLT']['supply'] * 10:,.0f} 亿，央行同期增持 {q['TLT']['fed'] * 10:,.0f} 亿，留给别人的是 {left * 10:,.0f} 亿，占总发行的 "
            f"{100 * q['TLT']['share']:.1f}%。再和这一段自己过去三年比：比平时多就给低分。那天是 {nu(q['TLT']['score'])}，和平时差不多。"
        )
        + p(
            f"<b>长什么样。</b>三个读数里它最爱变：长端对短端 21 年换向 {o['supply']['turns']} 次；最弱的一段轮流当，{w['months']} 个月末里短端 "
            f"{w['weakest']['SHY']} 次、长端 {w['weakest']['TLT']} 次、中段 {w['weakest']['IEF']} 次。"
            f"读数很怕制度变化：2006 年 2 月 30 年期国债停发四年多后恢复发行，长端一下子多了 140 亿，读数掉到 {nu(o['supply']['low'][1], 1)} 倍标准差；"
            "读数是和过去三年比出来的，2020 年央行大买之后，这把尺子变得很宽，读数从此贴着零走。"
        )
        + p(
            "<b>记录的结果。</b>没过（2026-11-04）：读数的排名和以后收益的排名，相关 −0.073（t 值 −1.51），方向是反的；去掉期限长短的影响后是 −0.010（t 值 −0.19），等于没有。"
            "2004 年 4 月到 2025 年 3 月看着有 5,214 天，但每次要看以后一个季度，互不重叠的只有 83 段。"
        )
        + chart(
            "049 几乎总说拿长，050 的替代大半说拿短，005 来回变",
            fig,
            "每格一个读数，每月末一个点。青色在零以上，表示说“拿长”；橙色在零以下，表示说“拿短”。灰条是美国经济衰退。",
            f"049 几乎总是青色，050 的替代大半是橙色，005 来回变，趋势在两者之间（{100 * o['trend']['long_share']:.0f}% 说拿长）。"
            "049 和 050 的替代天生相反：曲线陡，持有收益就厚，同时 2 年期也高于政策利率。",
            760,
        )
    )


def sec_agree() -> str:
    s = R["signals"]
    short = {"carry": "049", "policy": "050 的替代", "supply": "005", "trend": "趋势"}
    rows = []
    for a in SIGNAL:
        row = [short[a]]
        for b in SIGNAL:
            c = s["agree"][a][b]
            row.append(
                "—" if a == b else f"{100 * c['same']:.0f}%（{100 * c['chance']:.0f}%）"
            )
        rows.append(row)
    gap = max(
        abs(c["same"] - c["same_days"]) for r in s["agree"].values() for c in r.values()
    )
    n = s["window"][2]
    v = s["votes"]
    return (
        h2("它们多常说同一件事")
        + table(
            f"两个读数方向相同的月末占多少；括号里是两个读数毫无关系时、碰巧也会有的比例（{s['window'][0]} 到 {s['window'][1]}，{n} 个月末）",
            ["", *short.values()],
            rows,
        )
        + p(
            f"<b>说明什么：</b>049 和 050 的替代只有 {100 * s['agree']['carry']['policy']['same']:.0f}% 的月份同向，远低于碰巧的 "
            f"{100 * s['agree']['carry']['policy']['chance']:.0f}%，它们是同一条曲线的正反面。其余几对都离碰巧不到 6 个百分点，等于互不相干。"
            f"四个读数全说拿长的有 {v['4']} 个月末，全说拿短的一个也没有。把三张卡“投票”合成一个，多数时候只是互相抵消。"
        )
        + p(
            f"月末会不会特殊？同一张表用全部 {s['n_days']:,} 个交易日再算一遍，每一格的差别都不超过 {100 * gap:.0f} 个百分点。",
            "small",
        )
    )


def histogram(tag: str, step: float, edge: float, unit: str, high: float):
    d = R["distribution"][tag]
    fig = make_subplots(
        rows=2,
        cols=2,
        horizontal_spacing=0.08,
        vertical_spacing=0.14,
        subplot_titles=[
            "1–3 年（SHY）",
            "7–10 年（IEF）",
            "20 年以上（TLT）",
            "通胀保值（TIP）",
        ],
        shared_yaxes=True,
        shared_xaxes=True,
    )
    bins = np.arange(-edge, edge + step / 2, step)
    mid = (bins[1:] + bins[:-1]) / 2
    for i, k in enumerate(("SHY", "IEF", "TLT", "TIP")):
        v = np.array(d[k]["values"])
        h, _ = np.histogram(np.clip(v, -edge + 1e-9, edge - 1e-9), bins)
        z = [
            0.5
            * (
                math.erf((b - d[k]["mean"]) / d[k]["sd"] / math.sqrt(2))
                - math.erf((a - d[k]["mean"]) / d[k]["sd"] / math.sqrt(2))
            )
            for a, b in zip(bins[:-1], bins[1:])
        ]
        at = dict(row=i // 2 + 1, col=i % 2 + 1)
        fig.add_trace(
            go.Bar(
                x=mid,
                y=100 * h / len(v),
                name="实际",
                marker_color=TEAL,
                showlegend=i == 0,
                customdata=h,
                hovertemplate="%{x:.1f}% 附近："
                + "%{customdata} 个"
                + unit
                + "<extra></extra>",
            ),
            **at,
        )
        fig.add_trace(
            go.Scatter(
                x=mid,
                y=[100 * q for q in z],
                name="同样宽的正态分布",
                mode="lines",
                line=dict(color=ORANGE, width=2),
                showlegend=i == 0,
                hoverinfo="skip",
            ),
            **at,
        )
    fig.update_layout(bargap=0.04)
    fig.update_yaxes(title=f"占全部{unit}的 %", col=1)
    fig.update_xaxes(range=[-edge, edge])
    fig.update_yaxes(range=[0, high])
    fig.update_xaxes(title=f"一{unit}的收益（%）", row=2)
    fig.update_annotations(font_size=12.5)
    return fig


def sec_distribution() -> str:
    w, m = R["distribution"]["week"], R["distribution"]["month"]
    rows = []
    for tag, d, unit in (("周", w, "周"), ("月", m, "月")):
        for k in FUND:
            x = d[k]
            rows.append(
                [
                    f"{tag}　{k}",
                    nu(x["skew"], 2, True),
                    nu(x["kurt"], 1, True),
                    f"{x['beyond3']} / {x['n']}",
                    nu(x["es5"], 1),
                    nu(x["gain5"], 1),
                    f"{x['worst'][0][0]}（{pc(x['worst'][0][1])}）",
                    f"{x['best'][0][0]}（{pc(x['best'][0][1], 1, True)}）",
                ]
            )
    normal3 = 0.0027 * w["SHY"]["n"]
    return (
        h2("涨跌的分布：周和月")
        + p(
            f"四只基金先放到同一把尺子上：各乘一个数，让每年的波动都是 10%。1–3 年基金要放大 {nu(R['scorecards']['funds']['SHY']['multiple'], 1)} 倍，"
            f"20 年以上的缩到 {nu(R['scorecards']['funds']['TLT']['multiple'])} 倍。缩放用的是整段时间，只为了好比较，不是一种可以照做的交易。"
            "凡是写着“同样波动”的地方，用的都是这把尺子，收益也都减去了现金。"
            f"按天的两头，最差的十天和当时的原因，见<a href='{MARKET}'>美债市场那一页</a>。"
        )
        + chart(
            "按周看：短债和通胀保值债的极端周最多",
            histogram("week", 0.5, 7, "周", 23),
            "青色是实际，橙色线是同样宽窄的正态分布（钟形曲线）。看两头：青色高出橙线，就是极端的周比钟形曲线预计的多。超过 ±7% 的放进最边上一格。",
            f"标准差是平时波动的宽度，这里一周约 {nu(w['SHY']['sd'], 1)}%。正态分布下，{w['SHY']['n']:,} 周里离平均超过三倍标准差的应有 {normal3:.0f} 周；1–3 年基金有 {w['SHY']['beyond3']} 周，"
            f"20 年以上有 {w['TLT']['beyond3']} 周。短债平时几乎不动，政策预期一变就跳，所以放大之后并不更安稳。",
            520,
        )
        + chart(
            "按月看：长债的尾巴偏向大涨，通胀保值债偏向大跌",
            histogram("month", 1.5, 12, "月", 33),
            "读法和上一张图一样：青色是实际，橙色线是正态分布。一格是 1.5 个百分点，超过 ±12% 的放进最边上一格。",
            f"偏度（正数表示大涨比大跌极端）：20 年以上 {nu(m['TLT']['skew'], 2, True)}，1–3 年 {nu(m['SHY']['skew'], 2, True)}，通胀保值 {nu(m['TIP']['skew'], 2, True)}。"
            "长债最好的几个月都在 2008 年底和 2011 年。通胀保值债最差的一个月是 2008 年 10 月：那个月市场抢现金，它不容易马上卖掉，价格被压得很低。",
            520,
        )
        + table(
            f"同样 10% 波动下的两头（{m['from']} 到 {m['to']}；周的日期是那一周的星期五）",
            [
                "",
                "偏度",
                "超额峰度",
                "超过三倍标准差",
                "最差 5% 平均亏",
                "最好 5% 平均赚",
                "最差",
                "最好",
            ],
            rows,
        )
        + p(
            "超额峰度大于零，表示极端值比钟形曲线多。单只基金没有缩放的最差一周：1–3 年 "
            f"{pc(w['SHY']['worst_raw'])}，20 年以上 {pc(w['TLT']['worst_raw'])}。",
            "small",
        )
    )


def sec_macro() -> str:
    m = R["macro"]
    st = m["states"]
    order = list(st)[::-1]
    fig = go.Figure()
    for k, col in (("30", RAMP["30"]), ("2", RAMP["2"])):
        fig.add_trace(
            go.Bar(
                y=[f"{n}（{st[n]['months']} 个月）" for n in order],
                x=[st[n][k]["mean_year"] for n in order],
                orientation="h",
                name=YEARS[k] + "期",
                marker_color=col,
                customdata=[
                    [st[n][k]["median_month"], st[n][k]["t"], 100 * st[n][k]["up"]]
                    for n in order
                ],
                hovertemplate="%{y}<br>平均一年 %{x:.1f}%；月中位数 %{customdata[0]:.2f}%；"
                "t = %{customdata[1]:.1f}；上涨月份 %{customdata[2]:.0f}%<extra></extra>",
            )
        )
    fig.update_layout(legend_traceorder="reversed", bargap=0.25)
    fig.update_xaxes(title="比现金多赚，折成一年，%")
    rec, hi = m["recessions"], m["high_inflation_by_year"]
    states = chart(
        "加息还是降息，分得开债券的好坏；通胀是高是低，分得没那么清",
        fig,
        "每一行是一种月份，条是债券在同一个月里的收益。浅色 2 年期，深色 30 年期，放在同样的波动上。这是事后对照，不能拿来预测：周期的起止要事后才知道。",
        f"降息周期里 2 年期平均一年 {pc(st['降息周期']['2']['mean_year'], 0, True)}，加息周期 {pc(st['加息周期']['2']['mean_year'], 0, True)}（t 值 "
        f"{nu(st['降息周期']['2']['t'], 1)} 和 {nu(st['加息周期']['2']['t'], 1)}；t 值是平均数相当于自己误差的几倍，超过 2 才不太像运气）；30 年期同方向，但只有一半左右。2 年期利率本来就是市场对政策的预期，所以不意外。"
        f"通胀高于 3% 的 {st['通胀高于 3%']['months']} 个月平均并不亏，因为里面混着 2000 年、2008 年（2 年期 +20%、+24%）和 2022 年（−32%）。",
        560,
    )
    cyc = m["cycles"]
    cuts = [c for c in cyc if c["kind"] == "降息"]
    two = [c for c in cuts if c["from"] in ("2001-01", "2007-09")]
    last = cuts[-1]
    by = {c["from"]: c for c in cyc}
    states += table(
        "每一轮加息和降息里，比现金多赚多少（同样 10% 波动，把每个月的收益直接相加，%）",
        ["从哪月到哪月", "方向", "几个月", "2 年期", "10 年期", "30 年期"],
        [
            [
                f"{c['from']} → {c['to']}",
                c["kind"],
                c["months"],
                *[nu(c[k], 0, True) for k in ("2", "10", "30")],
            ]
            for c in cyc
        ],
    ) + p(
        f"<b>说明什么：</b>平均数是少数几轮撑起来的。降息的好处，2 年期有 {100 * sum(c['2'] for c in two) / sum(c['2'] for c in cuts):.0f}% 来自 2001–2003 年和 2007–2008 年两轮；"
        f"最近一轮（2024 年 9 月起，算到 2025 年 9 月）2 年期反而亏 {nu(-last['2'], 0)}%，30 年期亏 {nu(-last['30'], 0)}%。"
        f"加息也不是每轮都亏：2015–2018 年那轮加得慢，三年里 2 年期还多赚 {nu(by['2015-12']['2'], 0)}%；2004–2006 年短端亏 {nu(-by['2004-06']['2'], 0)}%，30 年期却赚 {nu(by['2004-06']['30'], 0)}%。"
    )
    lead = m["lead"]
    fig = go.Figure()
    for sid, name, col in (
        ("DGS2", "2 年期", RAMP["2"]),
        ("DGS10", "10 年期", RAMP["10"]),
    ):
        fig.add_trace(
            go.Bar(
                x=lead[sid]["lag"],
                y=lead[sid]["corr"],
                name=name,
                marker_color=col,
                hovertemplate="早 %{x} 个月：%{y:.2f}<extra>" + name + "</extra>",
            )
        )
    fig.update_xaxes(title="债券利率比政策利率早几个月", dtick=1)
    fig.update_yaxes(title="月变动之间的相关系数")
    months = sorted(t["months"] for t in m["turns"])
    leads = chart(
        "先动的是 2 年期，政策利率在后面一到三个月跟上",
        fig,
        "每根条：这个月债券利率的变动，和若干个月以后政策利率的变动，有多同步（1 是完全同步，0 是没关系）。",
        f"2 年期在早 1 个月处最高（{nu(max(lead['DGS2']['corr']))}），一年之后还有 {nu(lead['DGS2']['corr'][-1])}；10 年期最高只有 {nu(max(lead['DGS10']['corr']))}。"
        "短端大半是对政策的预期，长端掺了别的东西。",
        340,
    ) + table(
        "11 次政策转向：2 年期（月平均）在第一次行动之前多久见到最低或最高",
        ["第一次行动", "方向", "2 年期见底或见顶", "当时水平", "行动那个月", "早几个月"],
        [
            [
                t["first_move"],
                t["kind"],
                t["extreme"],
                pc(t["level"], 2),
                pc(t["at_move"], 2),
                t["months"],
            ]
            for t in m["turns"]
        ],
    )
    leads += p(
        f"<b>说明什么：</b>每次都是 2 年期先转，早 {months[0]} 到 {months[-1]} 个月，中间那次是 {months[len(months) // 2]} 个月。"
        "这里的最低点和最高点是事后在前 24 个月里挑出来的，当时没人知道那就是底或顶（1994 年之前只有 13 个月可看）。"
        "所以这张表说的是“市场总比美联储早”，不是“看 2 年期就能抢先”。"
    )
    r = m["real"]
    fig = go.Figure()
    for key, name, col in (
        ("after_cpi", "10 年期利率减过去一年通胀", TEAL),
        ("tips", "10 年期通胀保值国债的利率", ORANGE),
    ):
        fig.add_trace(
            go.Scatter(
                x=r[key]["x"],
                y=r[key]["y"],
                name=name,
                mode="lines",
                line=dict(color=col, width=2),
                hovertemplate="%{x}：%{y:.2f}%<extra>" + name + "</extra>",
            )
        )
    recessions(fig)
    fig.add_hline(y=0, line=dict(color=INK, width=1))
    fig.update_yaxes(title="%，月平均")
    real = chart(
        "有近五分之一的月份，10 年期利率还抵不过通胀",
        fig,
        "两种扣通胀的办法。青线减的是已经发生的通胀，橙线是市场对以后十年的报价。灰条是衰退。",
        f"青线 {r['months']} 个月里有 {r['negative_months']} 个月在零以下，最低是 {int(r['low'][0][:4])} 年 {int(r['low'][0][5:])} 月的 {pc(r['low'][1])}。"
        f"同一个月橙线是 {pc(r['low'][2])}，没有那么低：市场当时认为通胀会回落。2025 年 9 月两条线是 {pc(r['last'][1])} 和 {pc(r['last'][2])}。"
        "“利率高不高”取决于用哪一把尺子。",
        360,
    )
    return (
        h2("和宏观的关系")
        + p("下面都是同一个月里一起发生的事，或者利率在前、政策在后。没有计算“看到某种状态之后，债券会怎样”。")
        + states
        + p(
            f"三次衰退里债券都涨，前两次是越短涨得越多：2008 年那次，同样波动下 2 年期累计 {pc(rec['2007-12–2009-06']['2'], 0, True)}，30 年期 "
            f"{pc(rec['2007-12–2009-06']['30'], 0, True)}；2001 年是 {pc(rec['2001-03–2001-11']['2'], 0, True)} 和 {pc(rec['2001-03–2001-11']['30'], 0, True)}；"
            f"2020 年差不多（{pc(rec['2020-02–2020-04']['2'], 0, True)} 和 {pc(rec['2020-02–2020-04']['30'], 0, True)}）。只有三次、{st['衰退']['months']} 个月，次序别当规律。"
            f"通胀方向也有一点关系：通胀在降的月份 10 年期平均一年 {pc(st['通胀在降']['10']['mean_year'], 1, True)}，在升的 {pc(st['通胀在升']['10']['mean_year'], 1, True)}。"
            f"通胀高的年份差别极大，2011 年 10 年期 {pc(hi['2011']['10'], 0, True)}，2022 年 {pc(hi['2022']['10'], 0, True)}。"
        )
        + leads
        + real
    )


def sec_periods() -> str:
    parts = R["split"]["parts"]
    names = [k for k in parts if k != "1993–2025"]
    fig = make_subplots(
        rows=2,
        cols=2,
        subplot_titles=[n + (" 年 9 月" if n.endswith("2025") else "") for n in names],
        shared_yaxes="all",
        horizontal_spacing=0.06,
        vertical_spacing=0.13,
    )
    for i, n in enumerate(names):
        for key, name, col in (
            ("coupon", "票息减现金", RAMP["10"]),
            ("roll", "滚动", RAMP["2"]),
            ("move", "利率变化", ORANGE),
        ):
            fig.add_trace(
                go.Bar(
                    x=[YEARS[m] for m in TENORS],
                    y=[100 * parts[n][m][key] for m in TENORS],
                    name=name,
                    marker_color=col,
                    showlegend=i == 0,
                    legendgroup=name,
                    hovertemplate="%{x}：%{y:+.2f}%<extra>" + name + "</extra>",
                ),
                row=i // 2 + 1,
                col=i % 2 + 1,
            )
    fig.update_layout(barmode="relative")
    fig.update_annotations(font_size=12.5)
    fig.update_yaxes(title="每年，%", col=1)
    a = parts["1993–2025"]
    q = parts["2020–2025"]
    split = chart(
        "2020 年以前票息和滚动一直在付钱，之后几乎没了，利率又往上走",
        fig,
        "每格一个年代，每根柱子是一个期限比现金每年多赚的钱，拆成三块。橙色在零以上是利率下行送的，在零以下是利率上行拿走的。没有缩放。",
        f"前三个年代橙色大多在帮忙，2020 年以后 30 年期每年被拿走 {nu(-100 * q['30']['move'], 1)} 个百分点，票息和滚动只付了 {nu(100 * (q['30']['coupon'] + q['30']['roll']), 1)}；2 年期的票息和滚动合起来是 {nu(100 * (q['2']['coupon'] + q['2']['roll']), 1)}。"
        "049 号卡只看得见两种蓝色，看不见橙色。",
        560,
    ) + table(
        "整段 1993-02 到 2025-09：每年比现金多赚的钱从哪来（按收益率算出来的，百分点）",
        ["期限", "票息减现金", "滚动", "利率变化", "合计", "利率变化占"],
        [
            [
                YEARS[m],
                nu(100 * a[m]["coupon"]),
                nu(100 * a[m]["roll"]),
                nu(100 * a[m]["move"]),
                nu(100 * a[m]["excess"]),
                f"{100 * a[m]['move'] / a[m]['excess']:.0f}%",
            ]
            for m in TENORS
        ],
    )
    b = R["scorecards"]
    per = b["by_period"]
    fig = go.Figure()
    for m in TENORS:
        fig.add_trace(
            go.Bar(
                x=list(per),
                y=[per[n][m]["sharpe"] for n in per],
                name=YEARS[m],
                marker_color=RAMP[m],
                customdata=[
                    [
                        100 * per[n][m]["max_drawdown_10"],
                        100 * per[n][m]["excess_year"],
                        per[n][m]["t"],
                    ]
                    for n in per
                ],
                hovertemplate="%{x}：%{y:.2f}<br>同样波动下最大回撤 %{customdata[0]:.0f}%；"
                "没缩放每年 %{customdata[1]:+.1f}%；t = %{customdata[2]:.1f}<extra>"
                + YEARS[m]
                + "</extra>",
            )
        )
    fig.add_hline(y=0, line=dict(color=INK, width=1))
    fig.update_yaxes(title="夏普比率")
    x = b["bonds"]
    d = b["paired"]["30"]
    even = d["diff_year"] / (x["2"]["multiple"] - 1)
    same = chart(
        "每冒一份险赚多少：2 年期在前三个年代最高，2020 年以后最低",
        fig,
        "柱子越高，每冒一份险多赚得越多。颜色越深，期限越长。零以下是亏。",
        f"2 年期在前三个年代是 {nu(per['1993–2001']['2']['sharpe'])}、{nu(per['2002–2009']['2']['sharpe'])}、{nu(per['2010–2019']['2']['sharpe'])}，"
        f"之后是 {nu(per['2020–2025']['2']['sharpe'])}。2022 年美联储一年加息四个多百分点，短端利率升得最多，2 年期按同样波动也就赔得最重。",
        360,
    ) + table(
        "同样 10% 波动下，四个期限整段的成绩（按收益率算出来的，392 个月；30 年期少 2 个月）",
        [
            "期限",
            "没缩放，每年多赚",
            "要乘几倍",
            "夏普比率",
            "最大回撤（按月末）",
            "回撤从哪月到哪月",
            "股市最差 40 个月：平均 / 中位数",
            "其中上涨",
        ],
        [
            [
                YEARS[m],
                pc(100 * x[m]["excess_year"]),
                nu(x[m]["multiple"], 1),
                nu(x[m]["sharpe"]),
                pc(100 * x[m]["max_drawdown_10"], 0),
                f"{x[m]['dd_from']} → {x[m]['dd_to']}",
                f"{pc(100 * x[m]['bad_stock_mean_10'], 1, True)} / {pc(100 * x[m]['bad_stock_median_10'], 1, True)}",
                f"{x[m]['bad_stock_up']} / {x[m]['bad_stock_n']}",
            ]
            for m in TENORS
        ],
    )
    f, g = b["funds"], b["bonds_in_funds_window"]
    e = R["macro"]["two_easings"]
    line = [(f"{FUND[k]}", f[k]) for k in FUND]
    line += [("按收益率算出来的 2 年期", g["2"]), ("标普 500 基金（SPY）", b["spy"])]
    fund = (
        p("最大回撤是从最高点到最低点亏掉多少。这里只用月末的数，月中跌得更深的看不到。", "small")
        + p(
            f"<b>三点保留。</b>第一，2 年期的领先大半靠两轮降息。2001–2003 年和 2007–2008 年合起来 {e['months']} 个月，给了 2 年期 {100 * e['share']['2']:.0f}% 的钱，"
            f"给 30 年期 {100 * e['share']['30']:.0f}%。去掉这 {e['months']} 个月，夏普是 {nu(e['sharpe_rest']['2'])} 对 {nu(e['sharpe_rest']['30'])}，差距小了一大半。"
        )
        + p(
            f"第二，2 年期比 30 年期每年多出 {nu(d['diff_year'], 1)} 个百分点（同样波动），t 值只有 {nu(d['t'], 1)}，还不能说一定不是运气。"
            f"而且 2 年期要借 {nu(x['2']['multiple'] - 1, 1)} 倍的钱才有 10% 的波动：借钱的利率只要比国库券高 {nu(even, 1)} 个百分点，这个优势就没了。"
        )
        + p(
            f"第三，真实基金没这么好（见下表）。1–3 年基金的夏普只有 {nu(f['SHY']['sharpe'])}，前面 2 年期的 {nu(x['2']['sharpe'])} 是从 1993 年算的，两个数不能直接比。"
            f"同样从 2004 年算起，算出来的 2 年期是 {nu(g['2']['sharpe'])}，所以差别大半是年代不同。"
            f"其余是基金每年少赚 {nu(100 * (g['2']['excess_year'] - f['SHY']['excess_year']))} 个百分点：费用占 0.15，剩下的可能是算法在 3 个月和 2 年之间连直线，把短端的滚动算高了。"
        )
        + table(
            f"真实基金，同样 10% 波动，减现金（2004-01 到 2025-09，{f['SHY']['months']} 个月）",
            [
                "",
                "没缩放，每年多赚",
                "要乘几倍",
                "夏普比率",
                "最大回撤（按月末）",
                f"股市最差 {f['SHY']['bad_stock_n']} 个月：平均 / 中位数",
                "其中上涨",
            ],
            [
                [
                    n,
                    pc(100 * v["excess_year"]),
                    nu(v["multiple"], 1),
                    nu(v["sharpe"]),
                    pc(100 * v["max_drawdown_10"], 0),
                    f"{pc(100 * v['bad_stock_mean_10'], 1, True)} / {pc(100 * v['bad_stock_median_10'], 1, True)}",
                    f"{v['bad_stock_up']} / {v['bad_stock_n']}",
                ]
                for n, v in line
            ],
        )
        + p(
            f"<b>说明什么：</b>放到同样波动上，1–3 年基金反而跌得最深（{pc(100 * f['SHY']['max_drawdown_10'], 0)}），比标普 500 基金还深。短债看着稳，是因为平时波动小；放大到同样的波动，它一样会大跌。"
        )
    )
    return h2("不同时期：钱从哪来，哪个期限划算") + split + same + fund


def sec_falls() -> str:
    f = R["falls"]
    fig = make_subplots(
        rows=1,
        cols=3,
        shared_yaxes=True,
        horizontal_spacing=0.03,
        subplot_titles=["1994 年", "2013 年", "2022 年"],
    )
    for i, k in enumerate(f, 1):
        b = f[k]["bonds"]
        for key, name, col in (
            ("coupon", "收到的票息", TEAL),
            ("price", "价格", ORANGE),
        ):
            fig.add_trace(
                go.Bar(
                    x=[m for m in TENORS],
                    y=[b[m][key] for m in TENORS],
                    name=name,
                    marker_color=col,
                    showlegend=i == 1,
                    hovertemplate="%{x} 年期：%{y:+.1f}%<extra>" + name + "</extra>",
                ),
                row=1,
                col=i,
            )
        fig.add_trace(
            go.Scatter(
                x=[m for m in TENORS],
                y=[b[m]["total"] for m in TENORS],
                mode="markers",
                marker=dict(color=INK, size=9, symbol="diamond"),
                name="合计",
                showlegend=i == 1,
                hovertemplate="%{x} 年期合计：%{y:+.1f}%<extra></extra>",
            ),
            row=1,
            col=i,
        )
    fig.update_layout(barmode="relative")
    fig.update_annotations(font_size=12.5)
    fig.update_xaxes(type="category", title="期限（年）")
    fig.update_yaxes(title="整段涨跌，%", col=1)
    rows = []
    for k, x in f.items():
        v, r = x["same_vol"], x["rise"]
        rows.append(
            [
                f"{x['from']} → {x['to']}",
                nu(r["DGS2"], 1, True),
                nu(r["DGS10"], 1, True),
                nu(r["DGS30"], 1, True),
                *[pc(v[m], 0, True) for m in TENORS],
            ]
        )
    u = f["2022"]["funds"]
    return (
        h2("三次大跌：1994、2013、2022")
        + chart(
            "1994 年的票息挡住了一大块跌幅，2022 年几乎没有票息可挡",
            fig,
            "每格一次下跌，从 10 年期利率的月末最低点到最高点。青色是这段时间收到的票息，橙色是价格的变化，黑色菱形是合计。没有缩放，按收益率算出来的。",
            f"1994 年 10 年期价格跌 {nu(-f['1994']['bonds']['10']['price'], 0)}%，票息收回 {nu(f['1994']['bonds']['10']['coupon'], 0)}%；"
            f"2022 年价格跌 {nu(-f['2022']['bonds']['10']['price'], 0)}%，票息只有 {nu(f['2022']['bonds']['10']['coupon'], 0)}%。起点利率越低，垫子越薄。",
            420,
        )
        + table(
            "利率升了多少（百分点），以及放到同样 10% 波动以后各涨跌多少",
            [
                "从哪月到哪月",
                "2 年期升",
                "10 年期升",
                "30 年期升",
                "2 年期涨跌",
                "5 年期涨跌",
                "10 年期涨跌",
                "30 年期涨跌",
            ],
            rows,
        )
        + p(
            "<b>说明什么：</b>1994 和 2022 年是美联储真的在加息，短端升得比长端多，每个期限按同样波动都亏 15%–29%，换期限没有用。"
            "2013 年美联储只是说要少买债，短端几乎没动，亏的是 5 年期和更长的，拿 2 年期的躲过去了。所以“拿短一点更安全”，只在 2013 年这种下跌里成立。"
        )
        + p(
            f"真实基金对照：2022 年那一段 1–3 年基金 {pc(u['SHY'])}，7–10 年 {pc(u['IEF'])}，20 年以上 {pc(u['TLT'])}，通胀保值 {pc(u['TIP'])}，同期标普 500 基金 {pc(u['SPY'])}。",
            "small",
        )
    )


def sec_others() -> str:
    y = R["years"]
    t = pd.DataFrame(y["rows"])
    fig = go.Figure()
    low, high = inflation_years()
    spot = {2002: "bottom center", 2014: "middle left", 2010: "middle right"}
    spot |= {2024: "bottom center", 2000: "middle right", 2016: "bottom center"}
    for flag, name, col in (
        (t["corr"] > 0, "股债同向的年份", ORANGE),
        (t["corr"] <= 0, "股债反向的年份", TEAL),
    ):
        g = t[flag]
        fig.add_trace(
            go.Scatter(
                x=g["cpi"],
                y=g["corr"],
                mode="markers+text",
                text=[f"{int(v) % 100:02d}" for v in g["year"]],
                textposition=[spot.get(int(v), "top center") for v in g["year"]],
                textfont=dict(size=10),
                customdata=g["year"],
                marker=dict(color=col, size=9),
                name=name,
                hovertemplate="%{customdata} 年：通胀 %{x:.1f}%，相关 %{y:.2f}<extra></extra>",
            )
        )
    fig.add_hline(y=0, line=dict(color=INK, width=1))
    fig.update_xaxes(title="当年平均通胀，%")
    fig.update_yaxes(title="当年股票和债券的相关系数")
    yearly = chart(
        "通胀低于 2% 的年份股债几乎都反向，高于 2% 就分不清了",
        fig,
        "一个点是一年，旁边是年份的后两位。横轴是消费者物价比一年前涨多少。纵轴用一年约 52 周的标普 500 基金涨跌，和 10 年期利率变动的相反数，算相关；零以上表示股债一起涨跌。",
        f"通胀和相关的相关系数是 {nu(y['corr_all'])}，去掉 2021–2023 年是 {nu(y['corr_without_2021_23'])}。低于 2% 的 {low[0]} 年里 {low[1]} 年反向，高于 2% 的 {high[0]} 年里只有 {high[1]} 年。"
        "但 1993–1997 年（通胀 2.3%–3.0%）全部同向，2025 年前九个月通胀 2.7% 又回到反向（−0.41）。只看通胀高低，会把 1990 年代判错。",
        460,
    )
    o = R["others"]
    b = o["bad_months"]
    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.08,
        subplot_titles=[
            "1–3 年基金（SHY）",
            "20 年以上基金（TLT）",
            "通胀保值基金（TIP）",
        ],
    )
    x = [r["month"] for r in b]
    for i, k in enumerate(("SHY", "TLT", "TIP"), 1):
        v = [r[k] for r in b]
        fig.add_trace(
            go.Bar(
                x=x,
                y=v,
                marker_color=[TEAL if q > 0 else ORANGE for q in v],
                customdata=[r["SPY"] for r in b],
                hovertemplate="%{x}：%{y:+.1f}%（标普 500 基金 %{customdata:.1f}%）<extra></extra>",
            ),
            row=i,
            col=1,
        )
    fig.update_xaxes(type="category", tickangle=-60)
    fig.update_yaxes(title="当月 %", range=[-15, 12])
    fig.update_annotations(font_size=12, x=0, xanchor="left")
    old = [r for r in b if "2008-01" <= r["month"] <= "2020-03"]
    y22 = [r for r in b if r["month"].startswith("2022")]
    names = {
        "SPY": "标普 500",
        "dollar": "美元指数",
        "GSG": "商品",
        "GLD": "黄金",
        "credit": "信用利差的变动",
    }
    rows = []
    for k in FUND:
        rows.append(
            [k]
            + [
                f"{nu(o['all'][k][c], 2, True)} / {nu(o['bad'][k][c], 2, True)}"
                for c in names
            ]
        )
    return (
        h2("和别的东西的关系")
        + yearly
        + chart(
            "股市最差的月份里，国债在 2008–2020 年多半涨，2022 年一次也没涨",
            fig,
            "横轴是 2006 年 8 月以来标普 500 基金最差的十分之一月份，按时间排。柱子是那个月三只基金的收益（同样 10% 波动，减现金）。青色是涨，橙色是跌。",
            f"2008–2020 年的 {len(old)} 个月里，1–3 年基金涨了 {sum(r['SHY'] > 0 for r in old)} 次，20 年以上涨了 {sum(r['TLT'] > 0 for r in old)} 次；"
            f"2022 年的 {len(y22)} 个月，三只基金一次都没涨。通胀保值债在 2008 年 9、10 月和 2020 年 3 月也跌，它的“保值”不包括市场抢现金的时候。",
            640,
            legend=False,
            top=24,
        )
        + table(
            f"同一个月的相关系数：全部 {o['n']} 个月 / 股市最差的 {o['n_bad']} 个月（{o['from']} 到 {o['to']}）",
            ["基金", *names.values()],
            rows,
        )
        + p(
            "<b>说明什么：</b>国债和商品反向（−0.27 到 −0.35），和黄金同向，和美元几乎没关系。信用利差变宽（企业借钱变贵）的月份国债涨，"
            f"越短越明显：1–3 年 {nu(o['all']['SHY']['credit'], 2, True)}，20 年以上 {nu(o['all']['TLT']['credit'], 2, True)}。"
            "这几个数要打点折扣：利差就是企业利率减 10 年期国债利率，国债利率一跌，利差自己就会变宽。"
            f"通胀保值债是另一种东西：和股票同向（{nu(o['all']['TIP']['SPY'], 2, True)}），股市最差的月份更同向（{nu(o['bad']['TIP']['SPY'], 2, True)}）。"
            "最差的月份只有 23 个，后一个数字误差很大。"
        )
        + p("数据：穆迪 Baa 收益率，经 FRED（圣路易斯联储）；版权归穆迪。只用了它和 10 年期国债的利差。", "small")
    )


def sec_data() -> str:
    c = R["split"]["check"]
    return (
        h2("数据从哪来，哪里有问题") + "<ul>"
        "<li><b>利率、政策利率、物价、美元：</b>圣路易斯联储的 FRED 数据库，1993 年 1 月起。更早的国债利率库里有，但留作以后的检验，这里没有打开。</li>"
        "<li><b>基金和标普 500：</b>雅虎财经的日线，含派息。1–3、7–10、20 年以上三只从 2002 年 7 月开始，通胀保值从 2003 年 12 月。</li>"
        "<li><b>三张卡的读数：</b>当时检验保存下来的文件，只读不重算；持有收益到 2025-04-28，供给到 2025-03-25。</li>"
        "<li><b>衰退日期：</b>美国国家经济研究局。</li></ul>"
        + p(
            "<b>1993 年起的债券收益是算出来的。</b>每个月末按当天利率买一只新的 2、5、10、30 年国债，一个月后按那天的曲线重新定价。"
            "它没有费用，也没有买卖价差。和真实基金对一遍："
        )
        + table(
            "算出来的债券和真实基金，重合的月份",
            ["基金 / 算出来的", "月数", "相关", "每年收益", "每年波动"],
            [
                [
                    f"{k} / {YEARS[m]}",
                    c[k]["months"],
                    nu(c[k]["corr"], 3),
                    f"{pc(100 * c[k]['fund_year'])} / {pc(100 * c[k]['bond_year'])}",
                    f"{pc(100 * c[k]['fund_vol'])} / {pc(100 * c[k]['bond_vol'])}",
                ]
                for k, m in (("SHY", "2"), ("IEF", "10"), ("TLT", "30"))
            ],
        )
        + "<ul><li>走势几乎一样（相关 0.99），算出来的每年高 0.2 到 0.7 个百分点：期限略长，也没有费用。看次序和形状可以，看绝对水平请用基金。</li>"
        "<li>30 年期国债 2001 年 10 月宣布停发，2006 年 2 月恢复。2002 年 2 月到 2006 年 2 月之间没有正式的 30 年期利率，库里那几年的数怎么来的，没有核实。"
        "两头接口处有台阶，所以 30 年期去掉了 2002-02 和 2006-02 两个月；2002–2009 年那一格里的 30 年期要打折扣看。</li>"
        "<li>曲线只有 3 个月、2、5、10、30 年五个点，中间连直线。3 个月到 2 年那一段其实是弯的，所以 2 年期的滚动偏高。</li>"
        "<li>期限溢价本身没有画：库里没有纽约联储的估计。持有收益只能近似它，里面还混着对加息的预期。</li>"
        "<li>缺：10 年期以外的通胀保值利率、保险公司和养老金买多少长债。缺的没有用别的数据代替。</li></ul>"
    )


def sec_ideas() -> str:
    x = R["scorecards"]
    gap, times = x["paired_5_30"], x["bonds"]["5"]["multiple"] - 1
    return (
        h2("能衍生的想法") + p("只是想法，没有检验。") + "<ol>"
        "<li><b>不能借钱的人把长债买贵了。</b>养老金和保险公司不能加杠杆，想多赚只好买更长的债，付出的代价是每份风险的报酬更低。"
        f"做法是同样波动下多拿 5 年期、少拿 30 年期。这一页看到的差距是每年 {nu(gap['diff_year'], 1)} 个百分点，t 值 {nu(gap['t'], 1)}，本来就不牢。"
        f"推翻它：5 年期要借 {nu(times, 1)} 倍的钱，真实的借钱成本比国库券高 {nu(gap['diff_year'] / times, 1)} 个百分点，差距就没了；或者差距只来自 2001 和 2007 年那两轮降息。</li>"
        "<li><b>把持有收益里“等着加息”的那部分扣掉。</b>049 的弱点是分不清两种陡：一种是借款人真的多付钱，一种是市场等着加息。"
        "扣掉 2 年期和政策利率的差，剩下的更像真正的报酬。付钱的仍是要锁定长期利率的借款人。推翻它：扣完之后和一直拿着没有差别，或者好处全来自 2022 年一次。"
        "050 的替代读数已经在这一页看过，所以它不能算全新的证据。</li>"
        "<li><b>决定股债同向还是反向的，也许是市场在怕什么，不是通胀多高。</b>1990 年代通胀不高，股债仍同向，那时市场怕的是加息。"
        "怕衰退的时候债券能保险，持有人愿意为这份保险少拿收益。推翻它：用当时就能看到的量（比如通胀预期的波动）也分不开 1993–1997 年和 2010 年代。</li></ol>"
    )


def sec_unknown() -> str:
    return (
        h2("还不知道的") + "<ul>"
        "<li>2 年期每冒一份险赚得更多，有多少是真的报酬，有多少只是碰上了两轮又快又深的降息。392 个月里只有五轮加息、六轮降息，样本太少。</li>"
        "<li>三张卡读数不一致，是因为各看一面，还是因为都没有信息。这一页只数方向，没有看谁对。</li>"
        "<li>2020 年以后票息和滚动几乎消失（10 年期合计每年不到 0.5 个百分点），以后会不会回到以前的水平。</li>"
        "<li>1993 年以前的长熊市里，这些次序还在不在。那段数据留着没看。</li></ul>"
    )


def build() -> Path:
    body = [
        sec_what(),
        sec_distribution(),
        sec_macro(),
        sec_periods(),
        sec_falls(),
        sec_others(),
        sec_cards(),
        sec_agree(),
        sec_data(),
        sec_ideas(),
        sec_unknown(),
    ]
    toc = (
        "<p class='toc'>"
        + "".join(f"<a href='#s{n}'>{n} {t}</a>" for n, t in _toc)
        + "</p>"
    )
    page = (
        "<!doctype html><html lang='zh'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>美国国债：拿多长 · 数据探索</title><link rel='icon' href=\"{favicon('explore')}\">"
        f"<style>{CSS}</style>{plotly_script()}</head><body>"
        "<header><p>数据探索 · 不是回测，没有检验任何交易规则</p><h1>美国国债：拿多长</h1>"
        "<p>1993 年 1 月到 2025 年 9 月 · 2、5、10、30 年期国债和四只基金 · 对应卡片 005、049、050 · 做于 2026-12-23</p></header>"
        + conclusion()
        + toc
        + "".join(body)
        + FIT_LEGENDS
        + "</body></html>"
    )
    OUT.write_text(page + "\n")
    return OUT


if __name__ == "__main__":
    out = build()
    kb = out.stat().st_size / 1024
    print(out.name, f"{kb:.0f} KB,", _fig[0], "charts,", _tab[0], "tables")

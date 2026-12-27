"""The Chinese exploration page of credit spreads and funding against stocks (G279, 2026-12-23).

Every number comes from ``results/*.json`` (written by ``credit_funding.py``) or is a recorded result quoted from the two
cards. Usage (repo root): python knowledge/studies/2026-12-23_exploration_credit-funding-vs-stocks/build_page.py
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.eda.explore_nb import SLOTS
from knowledge.shared.page_look import FONT, INK, LINK, LOOKS

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-23_信用利差和资金面_数据探索.html"
R = json.loads((HERE / "results/results.json").read_text())
S = json.loads((HERE / "results/series.json").read_text())
BLUE, ORANGE, GREEN, AMBER = SLOTS[:4]
SIGN, GREY = LOOKS["explore"].sign, "#8a94a0"
MOODY = "数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪。"
PAGES = "../"
P110 = PAGES + "2026-12-21_eda_fallen-angels/2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html"
P111 = PAGES + "2026-12-21_eda_credit-cycle/2026-12-22_IDEA-111_信用周期定信用仓位_数据探索.html"
P100 = (
    PAGES + "2026-12-16_eda_credit-spread-hedged/2026-12-19_IDEA-100_久期对冲信用利差_数据探索.html"
)
SIGNALS = "../../../alpha_research/research/signals/"
B016 = SIGNALS + "reserve_drain_idea016/2026-11-07_IDEA-016_缩表停滞即收紧_筛选.html"
B017 = SIGNALS + "credit_equity_wedge_idea017/2026-11-12_IDEA-017_利差窄时弃信用选股_筛选.html"
_fig, _tab, _toc = [0], [0], []

CSS = f"""
body{{font-family:{FONT};color:{INK};background:#fff;margin:0 auto;max-width:900px;padding:12px 14px 60px;line-height:1.7;font-size:15px}}
h1{{font-size:23px;line-height:1.35}}h2{{font-size:18.5px;border-bottom:2px solid {LOOKS['explore'].ground};padding-bottom:4px;margin-top:38px}}h3{{font-size:15.5px;margin:22px 0 4px}}
a{{color:{LINK}}}.sub,.small{{color:#56616e;font-size:13px}}
.box{{border-left:4px solid {SIGN};border-radius:4px;padding:6px 16px;background:{LOOKS['explore'].ground}}}.box li{{margin:7px 0}}.box ul{{padding-left:18px}}
.wide{{overflow-x:auto;max-width:100%}}table{{border-collapse:collapse;font-size:13px;margin:4px 0}}
th{{min-width:3.4em}}th,td{{border:1px solid #d5dce3;padding:4px 7px;vertical-align:top}}th{{background:#f1f6f8;text-align:left}}.tight td{{white-space:nowrap}}
.cap{{font-weight:600;margin:22px 0 4px;font-size:14.5px}}.how,.means{{font-size:14px;margin:4px 0}}.how{{color:#56616e}}
.toc a{{display:inline-block;margin:2px 12px 2px 0;font-size:13.5px}}.plotly-graph-div{{max-width:100%}}
"""

FIT_LEGENDS = """<script>
function fitLegends() {
  document.querySelectorAll('.js-plotly-plot').forEach(function (g) {
    var legend = g.querySelector('.legend');
    if (!legend) return;
    var bottom = legend.getBoundingClientRect().bottom - g.getBoundingClientRect().top;
    var need = Math.ceil(bottom) + (g.querySelector('.annotation-text') ? 28 : 6);
    var top = g._fullLayout.margin.t;
    if (need > top) {
      var h = g._fullLayout.height + need - top;
      Plotly.relayout(g, {'margin.t': need, height: h}).then(function () {
        var drawn = g.querySelector('.main-svg').getBoundingClientRect().height;
        g.style.height = drawn + 'px';
        g.parentElement.style.minHeight = drawn + 'px';
      });
    }
  });
}
window.addEventListener('load', function () { setTimeout(fitLegends, 100); });
window.addEventListener('resize', function () { setTimeout(fitLegends, 400); });
</script>"""


# ------------------------------------------------------------------------------------------------- pieces
def h2(title: str) -> str:
    n = len(_toc) + 1
    _toc.append((n, title))
    return f"<h2 id='s{n}'>{n}　{title}</h2>"


def table(title, head, rows, tight=True) -> str:
    _tab[0] += 1
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    cls = " class='tight'" if tight else ""
    return (
        f"<p class='cap'>表 {_tab[0]}　{title}</p><div class='wide'><table{cls}>"
        f"<thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>"
    )


def chart(title, fig, how, means, height, legend=False, top=14, moody=False) -> str:
    _fig[0] += 1
    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, sans-serif", size=11.5, color=INK),
        margin=dict(l=8, r=10, t=top, b=34),
        height=height,
        showlegend=legend,
        hovermode="closest",
        legend=dict(orientation="h", x=0, yref="container", y=0.995, yanchor="top"),
    )
    if legend:
        fig.update_layout(margin=dict(t=max(top, 50)))
    fig.update_yaxes(automargin=True)
    fig.update_xaxes(automargin=True)
    div = fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        config={
            "displayModeBar": False,
            "displaylogo": False,
            "responsive": True,
            "plotlyServerURL": "",
        },
    )
    src = f"<p class='small'>{MOODY}</p>" if moody else ""
    return (
        f"<p class='cap'>图 {_fig[0]}　{title}</p>{div}{src}<p class='how'><b>怎么看：</b>{how}</p>"
        f"<p class='means'><b>说明什么：</b>{means}</p>"
    )


def p(*x) -> str:
    return "".join(f"<p>{t}</p>" for t in x)


def pc(v, d=1, sign=False) -> str:
    return f"{v * 100:{'+' if sign else ''}.{d}f}%".replace("-", "−")


def nm(v, d=2, sign=False) -> str:
    return f"{v:{'+' if sign else ''}.{d}f}".replace("-", "−")


def ym(day: str) -> str:
    return f"{day[:4]} 年 {int(day[5:7])} 月"


def ymd(day: str) -> str:
    return f"{ym(day)} {int(day[8:10])} 日"


def days(a: str, b: str) -> int:
    """Days from ``a`` to ``b``."""
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


O, H, M, G, DI, SH = (
    R["order"],
    R["hy"],
    R["macro"],
    R["signals"],
    R["dist"],
    R["share"],
)
FALLS = O["falls"]
LEVEL = {"spread": "0.80", "loan": "20", "fund": "0.50"}
ALARM = {k: O["alarms"][k][v] for k, v in LEVEL.items()}
COUNT = {(c["who"], c["level"]): c for c in O["counts"]}
SHARE = {x["name"]: x for x in SH["periods"]}
ALL, CALM, BAD = (
    SHARE["全部"],
    SHARE["全部，去掉 2008 和 2020 年两次危机"],
    SHARE["只看两次危机"],
)
HM, HC = H["monthly"]["HYG"]["all"], H["monthly"]["HYG"]["calm"]
BOOK = H["book"]
REC = [("2001-03-31", "2001-11-30"), ("2007-12-31", "2009-06-30"), ("2020-02-29", "2020-04-30")]  # fmt: skip
F07 = next(f for f in FALLS if f["peak"][:4] == "2007")
STEP = SH["steps"]["rows"]
Q0 = next(x["corr"] for x in SH["quarter"] if x["who"] == "信用利差" and x["lag"] == 0)
EVERY = [a for v in ALARM.values() for a in v]
INSIDE = [
    a for a in EVERY if any(f["peak"] <= a["known"] <= f["trough"] for f in FALLS)
]
AHEAD = [a for a in EVERY if any(0 < days(a["known"], f["peak"]) <= 365 for f in FALLS)]
SPREAD_FREE = [a for a in ALARM["spread"] if a["fall"] is None]


# ------------------------------------------------------------------------------------------------- sections
def top() -> str:
    late = [f["spread"]["days_after_high"] for f in FALLS if f["spread"]]
    lows = [-f["low_minus_high_days"] for f in FALLS]
    free = SPREAD_FREE
    known = [-x["year_dd_known"] for x in ALARM["spread"]]
    return (
        "<div class='box'><p><b>先看结论</b></p><ul>"
        f"<li><b>信用利差的警报都响在股市见顶以后。</b>1993 年以来，标普 500 基金有 {len(FALLS)} 次跌掉 20% 以上。"
        f"利差警报（比过去一年的最低值高出 0.80 个百分点）在其中 {len(late)} 次响过，比股市最高点晚 {late[0]}、{late[1]}、{late[2]} 天；2022 年那次没有响。"
        f"利差自己的最低点倒是都在股市最高点之前（早 {min(lows)} 到 {max(lows)} 天），但当时没有人知道那就是最低点。"
        "对两张卡：等警报响了再减股票，下跌已经开始。</li>"
        f"<li><b>{len(ALARM['spread'])} 次利差警报里有 {len(free)} 次没有碰上 20% 的大跌。</b>其中 1998 年和 2018 年差一点（约 19%）。"
        f"七次警报响的当天，股市已经比一年里的最高点低 {pc(min(known), 0)} 到 {pc(max(known), 0)}。所以警报说的是“股市已经在跌”，不等于“这是一次大跌”。</li>"
        f"<li><b>利差和股票只有一部分是一回事，看的时间越长越像。</b>利差一个月的变化，只有 {pc(ALL['r2'], 0)} 能由同一个月的股票解释；"
        f"换成一个季度，是 {pc(Q0 ** 2, 0)}。按月看，两次危机里是 {pc(BAD['r2'], 0)}，其余时间 {pc(CALM['r2'], 0)}。"
        f"把上个月的股票和国债收益率也算进去，到 {pc(STEP[2]['all'], 0)}，还有一半多说不清。</li>"
        f"<li><b>高收益债扣掉同一时间的股票和国债以后，没有多赚。</b>2007 年 5 月到 2025 年 9 月，剩下的部分每年 {pc(HM['alpha_year'])}。"
        f"它的 t 值是 {nm(HM['alpha_t'], 1)}（{HM['n']} 个月；不到正负 2，就分不清是不是零）。去掉 2009 年这一年，是每年 {pc(H['left_no2009'])}。"
        "所以“企业风险不必放在信用里”说得通；能不能看利差挑时候，是另一个问题，这一页没有检验。</li>"
        f"<li><b>资金面没有稳定地走在股票前面。</b>到三次股市最高点那天，准备金占银行资产的比例一年里有升有降（"
        f"{nm(G['016']['at_falls'][0]['at_high'], 1, True)}、{nm(G['016']['at_falls'][1]['at_high'], 1, True)}、"
        f"{nm(G['016']['at_falls'][2]['at_high'], 1, True)} 个百分点）。它主要记录央行有没有在大举买债。隔夜利率的警报响过 "
        f"{len(ALARM['fund'])} 次，只有 2007 年那次在大跌之前不久响起（早 {-F07['fund']['days_after_high']} 天）。</li>"
        "</ul></div>"
    )


def sec_what() -> str:
    e = H["example"]
    lv = DI["level"]
    b = HM["beta"]
    return (
        h2("这是什么东西")
        + p(
            f"<b>信用利差</b>是企业借钱比政府借钱多付的利息。这里用穆迪 Baa 级公司债收益率减去 10 年期国债收益率。Baa 是投资级里最低的一档。"
            f"{ymd(lv['last_day'])}它是 {nm(lv['last'])} 个百分点：同样借一百块，这类公司一年比政府多付约 {nm(lv['last'], 1)} 块。"
            f"1993 年以来它平均 {nm(lv['mean'])}，最窄 {nm(lv['min'])}（{ym(lv['min_day'])}），最宽 {nm(lv['max'])}（{ym(lv['max_day'])}）。",
            "它里面不全是“怕公司还不上钱”。穆迪挑的公司债离到期都在 20 年以上，减掉的却是 10 年期国债，所以长短期国债利率之间的差距一变，利差也会跟着变。",
            "<b>银行贷款调查</b>是美联储每季度问各家银行：对大中型企业的贷款标准收紧了还是放松了。数字是“收紧的银行占比减去放松的银行占比”。"
            f"{DI['loan']['last_q'].replace('Q', ' 年第 ')} 季度是 {nm(DI['loan']['last'], 1)}，意思是收紧的比放松的多不到一成。",
            f"<b>资金面</b>看两样。一是银行放在央行的准备金占银行总资产的比例，2025 年 9 月约 {nm(G['016']['parts']['2025-09-30']['ratio'], 1)}%。"
            "二是隔夜利率减三个月国库券利率：差得越大，说明大家越愿意为安全的短期国债付高价，钱越紧。但大家预期要降息时，这个差也会变大。",
            "<b>高收益债</b>是评级低于投资级的公司债。这里用一只大的高收益债基金，代码 HYG。持有人是想多拿利息的个人、养老金和保险公司。"
            "平时靠利息赚钱；公司还不上钱、或者大家一起抛售时亏钱。",
        )
        + "<h3>一个真实的月份：2020 年 3 月</h3>"
        + p(
            f"利差从 {nm(e['spread_before'])} 拉到 {nm(e['spread_after'])} 个百分点。同一个月，标普 500 基金跌 {pc(-e['SPY'])}，"
            f"7 到 10 年国债基金涨 {pc(e['IEF'])}，高收益债基金跌 {pc(-e['HYG'])}。",
            f"按整段历史，一块钱高收益债大约等于 {nm(b['SPY'])} 块股票加 {nm(b['IEF'])} 块中期国债。这样一份股债搭配当月亏 {pc(-e['mix'])}。"
            f"高收益债比它多亏 {pc(-e['left'])}，这一块才是信用自己的损失。",
        )
    )


def shade(fig, rows):
    for r in range(1, rows + 1):
        for a, b in REC:
            fig.add_vrect(
                x0=a, x1=b, fillcolor="rgba(110,110,110,0.28)", line_width=0, row=r, col=1  # fmt: skip
            )
        for f in FALLS:
            fig.add_vrect(
                x0=f["peak"], x1=f["trough"], fillcolor="rgba(37,125,224,0.13)", line_width=0, row=r, col=1  # fmt: skip
            )


def sec_first() -> str:
    fig = make_subplots(
        rows=4,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.055,
        subplot_titles=(
            "标普 500 基金离最高点多远（%）",
            "信用利差（百分点）",
            "银行贷款标准：收紧减放松（%）",
            "隔夜利率减三个月国库券（百分点，20 日平均）",
        ),
    )
    names = ("离最高点", "信用利差", "贷款标准", "隔夜减国库券")
    for i, (k, c) in enumerate(
        (("dd", BLUE), ("spread", ORANGE), ("loan", GREEN), ("fund", AMBER)), 1
    ):
        fig.add_trace(
            go.Scatter(
                x=S[k]["x"],
                y=S[k]["y"],
                mode="lines",
                line=dict(color=c, width=2, shape="hv" if k == "loan" else "linear"),
                hovertemplate="%{x|%Y-%m-%d}：%{y:.2f}<extra>"
                + names[i - 1]
                + "</extra>",
            ),
            row=i,
            col=1,
        )
    for i, k in ((2, "spread"), (3, "loan"), (4, "fund")):
        fig.add_trace(
            go.Scatter(
                x=[a["alarm"] for a in ALARM[k]],
                y=[a["at_alarm"] for a in ALARM[k]],
                mode="markers",
                marker=dict(color=INK, size=9, symbol="triangle-down"),
                hovertemplate="警报 %{x|%Y-%m-%d}：%{y:.2f}<extra></extra>",
            ),
            row=i,
            col=1,
        )
    shade(fig, 4)
    fig.update_xaxes(range=["1993-01-01", "2025-12-31"])
    fig.update_annotations(font_size=12, x=0, xanchor="left")
    names_f = [f"{ym(f['peak'])}" for f in FALLS]
    s22 = next(f for f in FALLS if f["peak"][:4] == "2022")
    out = (
        h2("谁先动：股市大跌和衰退前后")
        + p(
            "先把规矩说清楚。<b>大跌</b>：标普 500 基金（含分红）从最高点跌掉 20% 以上。<b>利差警报</b>：利差比过去一年的最低值高出 0.80 个百分点。"
            "<b>贷款警报</b>：收紧的银行比放松的多出 20% 以上。<b>资金警报</b>：隔夜利率比三个月国库券高出 0.50 个百分点。"
            "响过以后中断超过一年，再响才算新的一次。",
            "<b>怎么算“碰上”：</b>一次警报是一段日子，利差从之前的最低点算到之后的最高点，另外两种从响的那天算到之后的最高点。这段日子和大跌的日子有重叠，就算碰上。"
            "这是事后对日期，没有计算警报之后股票赚了还是亏了。",
        )
        + chart(
            f"三种读数一共响了 {len(EVERY)} 次警报，{len(INSIDE)} 次响在大跌途中，大跌前一年内响起的只有 {len(AHEAD)} 次",
            fig,
            "蓝色底是四次大跌（从最高点到最低点），灰色底是美国国家经济研究局认定的三次衰退，黑色三角是警报第一天。",
            f"四次大跌的最高点在 {'、'.join(names_f)}。前三次大跌里，利差都是在蓝底里面冲到最高。贷款标准也是跌了以后才收得最紧。"
            "大跌前一年内响起的，只有 2007 年 5 月的资金警报。1997 年那次资金警报断断续续响到 2001 年，跨过了 2000 年的最高点，但它早了近三年，说不出是什么时候。",
            760,
            top=26,
            moody=True,
        )
    )
    # dates around the stock high
    fig = go.Figure()
    y = [f"{f['peak'][:7]}" for f in FALLS]

    def pts(name, vals, color, sym, days):
        fig.add_trace(
            go.Scatter(
                x=[None if v is None else v / 30.44 for v in vals],
                y=y,
                mode="markers",
                name=name,
                marker=dict(color=color, size=12, symbol=sym),
                customdata=days,
                hovertemplate=name + " %{customdata}：离股市最高点 %{x:.1f} 个月<extra></extra>",
            )
        )

    pts(
        "利差最低",
        [f["low_minus_high_days"] for f in FALLS],
        ORANGE,
        "circle-open",
        [f["spread_low_day"] for f in FALLS],
    )
    for k, n, c in (("spread", "利差警报", ORANGE), ("loan", "贷款调查警报（公布日）", GREEN)):
        pts(
            n,
            [f[k]["days_after_high"] if f[k] else None for f in FALLS],
            c,
            "circle",
            [f[k]["known"] if f[k] else "" for f in FALLS],
        )
    pts(
        "股市最低",
        [f["trough_minus_high_days"] for f in FALLS],
        BLUE,
        "diamond",
        [f["trough"] for f in FALLS],
    )
    fig.add_vline(x=0, line=dict(color=INK, width=1.5))
    fig.update_xaxes(title="离股市最高点几个月（负数在前，正数在后）", zeroline=False)
    fig.update_yaxes(type="category", autorange="reversed", title="股市最高点")
    lows = [-f["low_minus_high_days"] for f in FALLS]
    out += chart(
        "利差的最低点在股市最高点之前，利差的警报在之后",
        fig,
        "竖线是股市最高点那天。空心橙点是利差最低的那天，实心橙点是警报响的那天，绿点是贷款调查公布警报的那天，蓝色菱形是股市最低点。",
        f"从股市最高点前 12 个月找起，利差最低点比股市最高点早 {lows[0]}、{lows[1]}、{lows[2]}、{lows[3]} 天，但“这是最低点”要等利差走宽以后才知道。"
        f"能当天看见的是警报，它晚 {FALLS[0]['spread']['days_after_high']}、{FALLS[1]['spread']['days_after_high']}、"
        f"{FALLS[2]['spread']['days_after_high']} 天。2022 年利差最高只到 {nm(s22['spread_high'])}，比低点高 "
        f"{nm(s22['spread_high'] - s22['spread_low'])}，没到警报线：那次下跌主要来自利率上升，不是怕公司还不上钱。",
        330,
        legend=True,
        moody=True,
    )
    rows = []
    for n in O["nber"]:

        def cell(k):
            v = n[k + "_m"]
            if v is None:
                return "没有"
            w = "同月" if v == 0 else (f"早 {-v} 个月" if v < 0 else f"晚 {v} 个月")
            return f"{n[k]}（{w}）"

        rows.append([n["peak"], cell("stock_high"), cell("spread"), cell("loan"), cell("fund"), n["announced"]])  # fmt: skip
    out += table(
        "三次衰退前后，各种读数的日期（括号里是和衰退前经济顶点那个月相比）",
        ["经济顶点", "股市最高点", "利差警报", "贷款警报（公布日）", "资金警报", "官方宣布衰退"],
        rows,
    )
    out += p(
        "只有三次衰退，一次一个样，不能取平均。股市最高点每次都不晚于经济顶点。利差警报两次早、一次晚。贷款警报一次早、两次晚。"
        f"资金警报在 1997 到 2001 年断断续续，超过警报线的日子只占 {pc(O['fund_1997_on'], 0)}，所以“早 45 个月”没有用处。"
        f"更早的衰退里利差最低点早多少个月，见<a href='{P110}'>高收益信用与堕落天使</a>那一页，这里不重复。"
        f"2007 年还有一个细节：股市最高点那天利差已经从 {nm(F07['spread_low'])} 走到 {nm(F07['spread_at_high'])}。那一次信用确实先松动，只是还没到警报线。"
    )
    # every spread alarm: how far stocks already stood below their one-year high that day
    fig = go.Figure()
    for hit, name, c in (
        (True, "碰上了 20% 的大跌", BLUE),
        (False, "没有碰上", GREY),
    ):
        rows4 = [a for a in ALARM["spread"] if bool(a["fall"]) == hit]
        fig.add_trace(
            go.Bar(
                x=[a["alarm"][:7] for a in rows4],
                y=[a["year_dd_known"] * 100 for a in rows4],
                name=name,
                marker_color=c,
                customdata=[a["alarm"] for a in rows4],
                hovertemplate="%{customdata}：%{y:.1f}%<extra></extra>",
            )
        )
    fig.update_xaxes(
        type="category",
        title="警报月份",
        categoryorder="array",
        categoryarray=[a["alarm"][:7] for a in ALARM["spread"]],
    )
    fig.update_yaxes(title="警报当天，离过去一年最高点（%）", ticksuffix="%")
    a18 = next(a for a in ALARM["spread"] if a["alarm"][:4] == "2018")
    known = [-a["year_dd_known"] for a in ALARM["spread"]]
    missed = [a for a in SPREAD_FREE if a["near"]]
    none = [a for a in SPREAD_FREE if not a["near"]]
    assert [a["alarm"][:4] for a in missed] == ["1998", "2018"] and len(none) == 2
    out += "<h3>响了却没有大跌，有几次</h3>" + chart(
        f"{len(ALARM['spread'])} 次利差警报，{len(SPREAD_FREE)} 次没有碰上大跌；响的那天股市都已经低于最高点",
        fig,
        "每根柱子是一次警报，长度是警报当天股市已经比过去一年的最高点低多少。蓝色那几次，前后日期和 20% 的大跌重叠；灰色没有。",
        f"警报当天股市已经低了 {pc(min(known), 0)} 到 {pc(max(known), 0)}，没有一次响在股市最高点。灰色四次里，1998 年和 2018 年碰上的是约 19% 的下跌，差一点；"
        f"2010 年和 2015 年都没有。2011 年夏天股市也跌过 {pc(-O['fall_2011'], 1)}，但那时还没回到 2007 年的高点，按这里的规矩不算新的大跌。2018 年的警报在 {ymd(a18['alarm'])}，比股市最低点还晚三天。",
        330,
        legend=True,
        moody=True,
    )
    lab3 = {"spread": "利差比一年低点高", "loan": "贷款标准净收紧", "fund": "隔夜减国库券"}
    unit = {"spread": " 个百分点", "loan": "%", "fund": " 个百分点"}
    rows = [
        [
            f"{lab3[c['who']]} {c['level']}{unit[c['who']]}",
            c["alarms"],
            f"{c['falls_hit']} / {c['falls']}",
            c["alarms"] - c["with_fall"],
            c["with_recession"],
        ]
        for c in O["counts"]
    ]
    c6 = COUNT[("spread", "0.60")]
    out += table(
        "把警报线调高调低，次数怎么变",
        ["警报线", "响了几次", "碰上的大跌", "没碰上大跌", "碰上衰退"],
        rows,
    )
    a98 = ALARM["loan"][0]
    loan_late = [f["loan"]["days_after_high"] for f in FALLS if f["loan"]]
    out += p(
        f"利差的警报线放低到 0.60，就能接住 2022 年，四次大跌全碰上，另有 {c6['alarms'] - c6['with_fall']} 次没碰上。"
        "这条线是看着历史挑的，不能当成规则。"
        f"隔夜减国库券的线从 0.50 提到 0.70，次数反而多了一次：线高了，1997 到 2001 年那一长段断成了两段。",
        f"贷款调查响了 {len(ALARM['loan'])} 次。碰上大跌的三次，都在股市最高点之后 {loan_late[0]}、{loan_late[1]}、{loan_late[2]} 天才公布。1998 年那次公布时股市离最高点只差 {pc(-a98['stock_dd_known'], 1)}，"
        "跌势已经过去；2020 年那次公布在股市最低点两个月以后，按日期重叠的规矩算作“没碰上大跌”。",
    )
    return out


def sec_share() -> str:
    names = ["1993–2002", "2003–2012", "2013–2021", "2022–2025"]
    lab = names + ["全部", "去掉两次危机", "只看两次危机"]
    vals = [SHARE[n]["r2"] for n in names] + [ALL["r2"], CALM["r2"], BAD["r2"]]
    num = [SHARE[n]["n"] for n in names] + [ALL["n"], CALM["n"], BAD["n"]]
    fig = go.Figure(
        go.Bar(
            y=lab,
            x=[v * 100 for v in vals],
            orientation="h",
            marker_color=[ORANGE] * 4 + [SIGN] * 3,
            text=[pc(v, 0) for v in vals],
            textposition="outside",
            cliponaxis=False,
            customdata=num,
            hovertemplate="%{y}：%{x:.1f}%（%{customdata} 个月）<extra></extra>",
        )
    )
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title="利差月变化里能由同月股票解释的比例（%）", range=[0, 60])
    fr = {x["name"]: x for x in SH["freq"]}
    d5 = {x["back"]: x for x in SH["dates"]}
    out = h2("利差的波动里，有多少就是股票") + p(
        "把利差每个月的变化，和同一个月股票的涨跌放在一起。能解释的比例是 100%，两者就是一回事；是 0%，就毫无关系。"
        "举个例子：2008 年 10 月股票跌 16.5%，利差拉宽 1.53 个百分点，这种月份把比例拉高。"
    )
    big = {x["month"]: x for x in SH["big_months"]}
    out = out.replace("16.5%", pc(-big["2008-10"]["spy"])).replace(
        "1.53 个", nm(big["2008-10"]["ds"]) + " 个"
    )
    out += chart(
        f"同月股票只解释利差月变化的两成；四个时期差别很大，从 {pc(min(vals[:4]), 0)} 到 {pc(max(vals[:4]), 0)}",
        fig,
        "每条是一段时间。橙色是四个时期，青色是全部、去掉两次危机（2008 年 9 月到 2009 年 6 月，2020 年 2 月到 6 月）和只看这两次。",
        f"全部 {ALL['n']} 个月是 {pc(ALL['r2'], 0)}。危机里 {pc(BAD['r2'], 0)}，但那只有 {BAD['n']} 个月。平时利差有八成多的动静，同月的股票解释不了。"
        f"时间拉长，两者更像：一天 {pc(fr['一天']['r2'], 0)}，一周 {pc(fr['一周（5 天）']['r2'], 0)}，一个季度 {pc(Q0 ** 2, 0)}；"
        f"去掉危机所在的六个季度，也有 {pc(SH['quarter_calm']['r2'], 0)}。",
        330,
        moody=True,
    )
    sc = SH["scatter"]
    cr = [i for i, m in enumerate(sc["m"]) if "2008-09" <= m <= "2009-06" or "2020-02" <= m <= "2020-06"]  # fmt: skip
    ok = [i for i in range(len(sc["m"])) if i not in set(cr)]
    fig = go.Figure()
    for n, ix, c, z in (("平时", ok, "#9aa5b1", 6), ("两次危机", cr, ORANGE, 9)):
        fig.add_trace(
            go.Scatter(
                x=[sc["x"][i] for i in ix],
                y=[sc["y"][i] for i in ix],
                mode="markers",
                name=n,
                marker=dict(color=c, size=z, opacity=0.75),
                customdata=[sc["m"][i] for i in ix],
                hovertemplate="%{customdata}：股票 %{x:.1f}%，利差 %{y:+.2f}<extra></extra>",
            )
        )
    fig.update_xaxes(title="当月股票涨跌（%）")
    fig.update_yaxes(title="当月利差变化（百分点）")
    w = SH["worst_months"]
    out += chart(
        "股票大跌的月份利差多半走宽，别的月份关系很弱",
        fig,
        "每点是一个月。越靠左股票跌得越多，越靠上利差拉得越宽。橙点是两次危机。",
        f"股票最差的 {w['n']} 个月（平均跌 {pc(-w['spy'])}）里，{pc(w['share_up'], 0)} 的月份利差走宽，平均走宽 {nm(w['ds_mean'])}，"
        f"中位数 {nm(w['ds_median'])}。平均比中位数大，是 2008 年 10 月和 2020 年 3 月两个月拉上去的。",
        380,
        legend=True,
        moody=True,
    )
    fig = go.Figure()
    for n, k, c in (("全部月份", "corr", ORANGE), ("去掉两次危机", "corr_calm", SIGN)):
        fig.add_trace(
            go.Bar(
                x=["同一个月"] + [f"{i} 个月前" for i in range(1, 7)],
                y=[x[k] for x in SH["lags"]],
                name=n,
                marker_color=c,
                hovertemplate="%{x}的股票：%{y:.2f}<extra>" + n + "</extra>",
            )
        )
    fig.update_yaxes(title="和本月利差变化的相关系数")
    lg = SH["lags"]
    lq = {x["lag"]: x["corr"] for x in SH["quarter"] if x["who"] == "贷款调查"}
    out += chart(
        "股票先动，利差当月和下个月跟上，两个月以后就没有了",
        fig,
        "横轴是股票涨跌发生在几个月以前。柱子向下，表示股票跌、利差走宽。相关系数在 −1 到 1 之间，0 表示没有关系。",
        f"同月 {nm(lg[0]['corr'])}，上个月 {nm(lg[1]['corr'])}，两个月前 {nm(lg[2]['corr'])}。可能的原因是公司债成交少、报价慢，要拖到下个月才反映。"
        f"贷款调查更慢：它的季度变化和同季股票几乎无关（{nm(lq[0])}），和上个季度的股票是 {nm(lq[1])}。"
        "反过来“今天的利差能不能预告以后的股票”是另一种问题，要正式检验，这里没有算。",
        330,
        legend=True,
        moody=True,
    )
    st = SH["steps"]
    out += "<h3>剩下的是什么</h3>" + table(
        "一样一样加进去，能解释利差月变化的多少",
        ["用什么解释", "公司债减 10 年期国债", "公司债减 30 年期国债"],
        [[x["name"], pc(x["ten"], 0), pc(x["thirty"], 0)] for x in st["rows"]],
    )
    ten, thirty = (st["rows"][2][k] - st["rows"][1][k] for k in ("ten", "thirty"))
    out += p(
        f"两列用同样的 {st['n']} 个月。2002 年 2 月到 2006 年 2 月没有正式的 30 年期国债收益率，这段没有算。左边一列换成全部 {st['n_all']} 个月，是 {pc(STEP[0]['all'], 0)}、{pc(STEP[1]['all'], 0)}、{pc(STEP[2]['all'], 0)}，几乎一样。",
        "<b>怎么读。</b>国债收益率突然下降时，利差会变宽，和公司好坏无关。原因有两个：公司债的报价跟得慢；公司债的期限比 10 年期国债长。"
        f"改成减 30 年期国债，两边期限接近，国债收益率添上的解释力就从 {ten * 100:.0f} 个百分点降到 {thirty * 100:.0f} 个百分点。"
        "可见常用的这条利差里，有一块其实是长短期国债利率的差距。",
        "2009 年 3 月 18 日是报价跟得慢的例子：那天股票涨、利差却拉宽，见“分布”一节的表。",
        f"读数的日子也有影响：都用月末，比例是 {pc(d5[0]['r2'], 0)}；改在月末前 5 个交易日读，是 {pc(d5[5]['r2'], 0)}；"
        f"前 10 天 {pc(d5[10]['r2'], 0)}，前 15 天 {pc(d5[15]['r2'], 0)}。所以“同月股票解释多少”，准确的说法是两成到三成。",
    )
    return out


def sec_dist() -> str:
    m, d = DI["spread_month"], DI["spread_day"]
    h = DI["hist"]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=h["mid"],
            y=h["count"],
            name="实际月数",
            marker_color=ORANGE,
            hovertemplate="变化约 %{x:+.2f}：%{y} 个月<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=h["mid"],
            y=h["normal"],
            name="同样宽度的正态分布",
            mode="lines",
            line=dict(color=INK, width=2),
            hovertemplate="正态：%{y:.1f} 个月<extra></extra>",
        )
    )
    fig.update_layout(bargap=0.06)
    fig.update_xaxes(title="利差一个月的变化（百分点）")
    fig.update_yaxes(title="月数")
    out = h2("分布：平时很静，出事时跳得很大") + chart(
        "利差的月变化：中间太集中，右边拖着长尾巴",
        fig,
        "柱子是实际的月数（最边上两根含更极端的月份），黑线是同样平均值和宽度的正态分布，也就是“正常情况下该有的样子”。",
        f"{int(m['n'])} 个月里，最大一次拉宽 {nm(m['max'])}，最大一次收窄 {nm(-m['min'])}。偏度 {nm(m['skew'], 1)}（正数表示走宽的意外比收窄的意外大），"
        f"超额峰度 {nm(m['excess_kurtosis'], 0)}（正态是 0，越大表示极端月份越多）。按天看，超过四倍标准差的有 {d['beyond4']} 天，正态分布下八千多天里连一天都不到。",
        340,
        legend=True,
        moody=True,
    )
    rows = [
        [
            x["day"],
            nm(x["ds"], 2, True),
            pc(x["spy"], 1, True),
            nm(x["dy"], 2, True),
        ]
        for x in DI["widest_days"] + DI["tightest_days"]
    ]
    out += table(
        "利差一天变化最大的日子：前六行走宽，后六行收窄",
        ["日期", "利差变化（百分点）", "当天股票", "当天 10 年期国债收益率变化"],
        rows,
    )
    out += p(
        "走宽最大的六天里，五天股票是跌的。例外是 2009 年 3 月 18 日：当天 10 年期国债收益率掉了 0.51 个百分点，"
        "公司债没跟上，利差就“走宽”了，股票反而涨。2008 年 9 月 15 日也是这样，那天国债收益率掉了 0.27 个百分点。收窄最大的六天里，三天是国债收益率一天跳升了 0.2 个百分点以上。"
        f"高收益债基金自己的分布和最差的日子，在<a href='{P110}'>高收益信用与堕落天使</a>里。",
        f"贷款调查的数字在 {nm(DI['loan']['min'], 0)} 到 {nm(DI['loan']['max'], 0)} 之间，中位数 {nm(DI['loan']['median'], 1)}，"
        f"超过 20 的季度占 {pc(DI['loan']['above20'], 0)}。隔夜利率减国库券的中位数只有 {nm(DI['fund']['median'])}，"
        f"最大的几天是 {'、'.join(x['day'] for x in DI['fund']['top'][:4])}：两次在 2008 年危机里，另外两次赶上年中结账，是账面需要，不是危机。",
    )
    return out


def sec_macro() -> str:
    n = M["nber"]
    pol = M["policy"]
    lab = [
        f"{'加息' if x['kind'] == 'hike' else '降息'} {x['start'][:4]}"
        + ("" if x["start"][:4] == x["end"][:4] else f"–{x['end'][2:4]}")
        for x in pol
    ]
    fig = go.Figure()
    for k, name, c in (("hike", "加息期", AMBER), ("cut", "降息期", BLUE)):
        ix = [i for i, x in enumerate(pol) if x["kind"] == k]
        fig.add_trace(
            go.Bar(
                y=[lab[i] for i in ix],
                x=[pol[i]["spread_chg"] for i in ix],
                orientation="h",
                name=name,
                marker_color=c,
                text=[nm(pol[i]["spread_chg"], 2, True) for i in ix],
                textposition="outside",
                cliponaxis=False,
                customdata=[[pol[i]["spread_start"], pol[i]["spread_end"]] for i in ix],
                hovertemplate="%{y}：从 %{customdata[0]:.2f} 到 %{customdata[1]:.2f}<extra></extra>",
            )
        )
    fig.update_yaxes(categoryorder="array", categoryarray=lab, autorange="reversed")
    fig.update_xaxes(title="整个加息或降息期间利差变了多少（百分点）", range=[-2.2, 4.7])
    hk = [x for x in pol if x["kind"] == "hike"]
    down = sum(x["spread_chg"] < 0 for x in hk)
    c = M["cpi"]
    rel = {x["who"]: x for x in M["relations"]}
    h22 = next(x for x in pol if x["start"] == "2022-03")
    out = h2("和宏观的关系") + chart(
        "加息时利差多半收窄，两次大幅走宽都在降息期里",
        fig,
        "每条是一轮加息或降息，长度是从开始前一个月底到结束那个月底利差变了多少。",
        f"{len(hk)} 轮加息里 {down} 轮利差收窄：央行加息往往因为经济好。2007 到 2008 年和 2019 到 2020 年走宽，是因为经济出事央行才降息，"
        "不是降息弄宽的。每一轮都只有一个样本，只能看方向。",
        430,
        legend=True,
        moody=True,
    )
    out += table(
        "利差在不同经济状态下的水平（百分点）",
        ["状态", "月数", "平均", "中位数"],
        [
            ["衰退期", n["n_in"], nm(n["spread_in"]), nm(n["spread_in_median"])],
            ["非衰退期", n["n_out"], nm(n["spread_out"]), nm(n["spread_out_median"])],
        ]
        + [[f"通胀 {x['name']}", x["n"], nm(x["mean"]), nm(x["median"])] for x in c],
    )
    out += p(
        f"<b>衰退。</b>衰退期利差的中位数是 {nm(n['spread_in_median'])}，平时 {nm(n['spread_out_median'])}。衰退期只有 {n['n_in']} 个月，来自三次。",
        f"<b>通胀。</b>利差宽的时候往往是通胀低的时候（低于 2% 时中位数 {nm(c[0]['median'])}，高于 3% 时 {nm(c[2]['median'])}）。"
        "低通胀的月份很多落在 2008 年之后经济疲弱的几年，未必是通胀本身让利差变宽。",
        f"<b>实际利率</b>（通胀保值国债 10 年期收益率）和利差同月变化的相关只有 {nm(rel['DFII10']['corr_spread'])}，去掉两次危机（2008 年 9 月到 2009 年 6 月，2020 年 2 月到 6 月）是 "
        f"{nm(rel['DFII10']['corr_spread_calm'])}。危机里实际利率会因为抛售而上升，把平时的反向关系盖住了。",
        f"<b>工业产出。</b>利差和工业产出一年增速的相关，在产出晚 {M['output']['best_lag']} 个月时最强（{nm(M['output']['corr'])}），同月也有 "
        f"{nm(M['output']['corr0'])}。利差比产出早一点点，两者基本同步。",
        f"<b>贷款标准和利差会分开走。</b>2022 到 2023 年加息，银行从放松的多 {nm(-h22['loan_start'], 0)}% 变成收紧的多 {nm(h22['loan_end'], 0)}%，"
        f"利差却从 {nm(h22['spread_start'])} 收到 {nm(h22['spread_end'])}。银行怕，债券市场不怕；到 2025 年 9 月，官方没有认定新的衰退。"
        f"信用周期怎么走得更细，见<a href='{P111}'>信用周期定信用仓位</a>。",
    )
    return out


def sec_hy() -> str:
    d = H["daily"]["HYG"]
    yr = H["years"]
    fig = go.Figure(
        go.Bar(
            x=[str(x["year"]) for x in yr],
            y=[x["left"] * 100 for x in yr],
            marker_color=[SIGN if x["left"] >= 0 else ORANGE for x in yr],
            hovertemplate="%{x} 年：%{y:.1f}%<extra></extra>",
        )
    )
    fig.update_xaxes(
        type="category", title="年份（2007 年从 5 月起，2025 年到 9 月）", tickangle=-60
    )
    fig.update_yaxes(title="一年里各月相加（%）")
    neg = sum(x["left"] < 0 for x in yr)
    y09 = next(x for x in yr if x["year"] == 2009)
    best = H["left_best"][0]
    P = {x["name"]: x for x in H["periods"]}
    names = {
        "HYG": "高收益债",
        "mix": "同等的股债搭配",
        "SPY": "标普 500",
        "IEF": "中期国债",
        "left": "扣掉股债后剩下的",
    }
    b = HM["beta"]
    out = (
        h2("高收益债扣掉股票和国债以后，还剩什么")
        + p(
            f"做法：把高收益债基金每个月高出现金的收益，拆成“同一个月的股票”“同一个月的中期国债”和剩下的部分。股票和国债能解释 {pc(HM['r2'], 0)} 的波动。"
            f"一块钱高收益债约等于 {nm(b['SPY'])} 块股票加 {nm(b['IEF'])} 块国债。剩下的部分如果长期为正，才说明承担信用风险另有报酬。"
        )
        + chart(
            f"{len(yr)} 年里有 {neg} 年剩下的部分是负的，好年份主要是 2009 年",
            fig,
            "每根柱子是当年高收益债比“同等的股债搭配”多赚（青色）或少赚（橙色）多少。搭配的比例用整段历史算，当时不可能知道，所以这是描述，不是能照做的策略。",
            f"全部 {HM['n']} 个月平均每年 {pc(HM['alpha_year'])}，t 值 {nm(HM['alpha_t'], 1)}：t 值在 ±2 以内，就分不清是不是零。"
            f"2009 年一年 {pc(y09['left'], 1, True)}，最好的一个月是 {best['month']}（{pc(best['v'], 1, True)}），央行刚出手救信用市场。"
            f"只去掉 2009 年，是每年 {pc(H['left_no2009'])}；去掉两次危机，是 {pc(HC['alpha_year'])}（t 值 {nm(HC['alpha_t'], 1)}）。",
            340,
        )
    )
    n3 = {"HYG": "高收益债（HYG）", "SHYG": "短期高收益债（SHYG）", "BKLN": "银行贷款（BKLN）", "LQD": "投资级公司债（LQD）"}  # fmt: skip
    rows = []
    for k in ("HYG", "SHYG", "BKLN", "LQD"):
        a, c, dd = (H["monthly"][k][w] for w in ("all", "calm", "common"))
        rows.append(
            [
                n3[k],
                f"{a['start']} 起，{a['n']} 个月",
                nm(a["beta"]["SPY"]),
                nm(a["beta"]["IEF"]),
                f"{pc(a['alpha_year'])}（{nm(a['alpha_t'], 1)}）",
                f"{pc(c['alpha_year'])}（{nm(c['alpha_t'], 1)}）",
                f"{pc(dd['alpha_year'])}（{nm(dd['alpha_t'], 1)}）",
            ]
        )
    out += table(
        "四只信用基金：等于多少股票、多少国债，每年剩下多少（括号里是 t 值）",
        ["基金", "数据", "股票份数", "国债份数", "各自全部", "各自，去掉两次危机", "2013-11 起，四只都有"],
        rows,
    )
    bt = d["lagged"]["beta"]
    out += p(
        "四只基金上市的年份不同，标着“各自”的两列不能上下比；最后一列是同样的 "
        f"{H['monthly']['SHYG']['common']['n']} 个月，可以比。四只都是负的，没有一只的 t 值超过正负 2。",
        f"按天算也一样：同一天的股票和国债扣掉以后，高收益债每年剩 {pc(d['same']['alpha_year'])}（t 值 {nm(d['same']['alpha_t'], 1)}）。"
        f"债券报价慢，前一天的股票还会影响今天（{nm(bt['SPY1'])}，t 值 {nm(d['lagged']['t']['SPY1'], 1)}），算进去以后是 {pc(d['lagged']['alpha_year'])}。"
        "收益里已经扣了基金自己的管理费。另一只大的高收益债基金 JNK 不在数据库里，没有用别的来源补。",
    )
    out += h2("不同时期，同样的波动下比")
    rows = [
        [
            x["name"],
            names[x["who"]],
            pc(x["mean10"], 1, True),
            nm(x["sharpe"]),
            pc(x["maxdd10"], 0),
            f"{pc(x['worst_mean10'], 1, True)}（{x['worst_n']}）",
        ]  # fmt: skip
        for x in H["book_periods"]
    ] + [
        [
            "全部",
            names[k],
            pc(BOOK[k]["mean10"], 1, True),
            nm(BOOK[k]["sharpe"]),
            pc(BOOK[k]["maxdd10"], 0),
            f"{pc(BOOK[k]['worst_tenth_mean10'], 1, True)}（{H['worst_n']}）",
        ]  # fmt: skip
        for k in ("HYG", "mix", "SPY", "IEF")
    ]
    out += table(
        "都调到一年 10% 波动以后，高出现金的收益",
        ["时期", "资产", "每年", "夏普比率", "最大回撤（按月底算）", "股市最差月份的平均（月数）"],
        rows,
    )
    out += p(
        "这里的 10% 波动是用整段历史统一放大或缩小的，只为了好比较，不是可以照做的仓位；单看一段时期，波动不会正好是 10%。最大回撤只看每个月底，月中跌得更深的看不到。夏普比率是每承担一份波动换来多少收益，越高越好。"
        f"2007 到 2012 年高收益债略好于同等的股债搭配，之后两段都更差：剩下的部分分别是每年 {pc(P['2007–2012']['alpha_year'], 1, True)}、"
        f"{pc(P['2013–2021']['alpha_year'], 1, True)}、{pc(P['2022–2025']['alpha_year'], 1, True)}。没有一段的 t 值超过 2。",
        f"<b>高收益债里的“股票份数”变少了。</b>一块钱高收益债在三段时期里分别等于 {nm(P['2007–2012']['beta']['SPY'])}、{nm(P['2013–2021']['beta']['SPY'])}、"
        f"{nm(P['2022–2025']['beta']['SPY'])} 块股票。图 9 全程用 {nm(HM['beta']['SPY'])}，等于在 2013 年以后多扣了股票，那几年的负数因此偏大。"
        "这一段里的三个数各用自己时期的比例，没有这个问题。",
    )
    return out


def sec_relation() -> str:
    order = ["SPY", "mix", "HYG", "left", "IEF"]
    names = ["标普 500", "同等的股债搭配", "高收益债", "扣掉股债后剩下的", "中期国债"]
    fig = go.Figure()
    for k, n, c in (
        ("worst_tenth_mean10", "平均", BLUE),
        ("worst_tenth_median10", "中位数", "#9cc4f1"),
    ):
        fig.add_trace(
            go.Bar(
                x=names,
                y=[BOOK[o][k] * 100 for o in order],
                name=n,
                marker_color=c,
                hovertemplate="%{x}：%{y:.1f}%<extra>" + n + "</extra>",
            )
        )
    fig.update_yaxes(title="当月高出现金的收益（%）")
    wn = {"SPY": "标普 500（SPY）", "IEF": "中期国债（IEF）", "HYG": "高收益债（HYG）", "LQD": "投资级公司债（LQD）", "GLD": "黄金（GLD）", "GSG": "商品（GSG）", "DTWEXBGS": "美元（对一篮子货币）"}  # fmt: skip
    rel = {x["who"]: x for x in M["relations"]}
    out = h2("和别的东西的关系") + chart(
        "股市最差的月份里，同样波动的高收益债亏得接近股票",
        fig,
        f"取 2007 年 5 月以来股票最差的十分之一（{H['worst_n']} 个月），各资产都先调到一年 10% 波动，看这些月里平均和居中的一个月。",
        f"高收益债平均 {pc(BOOK['HYG']['worst_tenth_mean10'])}，股票 {pc(BOOK['SPY']['worst_tenth_mean10'])}。扣掉股债后剩下的那部分，平均 "
        f"{pc(BOOK['left']['worst_tenth_mean10'])}，中位数 {pc(BOOK['left']['worst_tenth_median10'], 1, True)}：信用自己的亏损集中在少数几个月，"
        f"最差的是 {'、'.join(x['month'] for x in H['left_worst'][:3])}。",
        350,
        legend=True,
    )
    out += table(
        "同一个月里，谁和利差一起动，谁和股票一起动（相关系数，−1 到 1）",
        ["资产", "数据从", "和利差变化", "同一段时间，股票和利差", "和利差变化，去掉两次危机", "和股票", "股市最差十分之一月份的平均"],
        [
            [
                wn[k],
                rel[k]["start"],
                nm(rel[k]["corr_spread"]),
                nm(rel[k]["spy_spread_same"]),
                nm(rel[k]["corr_spread_calm"]),
                "—" if k == "SPY" else nm(rel[k]["corr_spy"]),
                f"{pc(rel[k]['worst_mean'], 1, True)}"
                + (
                    f"（{rel[k]['worst_n']} 个月）"
                    if k == "SPY"
                    else f"（股票 {pc(rel[k]['spy_worst_same'], 1)}，{rel[k]['worst_n']} 个月）"
                ),
            ]
            for k in ("SPY", "HYG", "GSG", "LQD", "GLD", "DTWEXBGS", "IEF")
        ],
    )
    out += p(
        f"利差走宽的月份，商品跌（{nm(rel['GSG']['corr_spread'])}）、美元涨（{nm(rel['DTWEXBGS']['corr_spread'])}）、国债涨"
        f"（{nm(rel['IEF']['corr_spread'])}）。黄金几乎无关（{nm(rel['GLD']['corr_spread'])}）。商品和利差的关系比股票弱一些（同一段时间里股票是 {nm(rel['GSG']['spy_spread_same'])}），方向一样：两者都怕经济变差。"
        "各资产的历史长短不同，要和旁边那一列“同一段时间”的股票比，不要上下比。"
        "国债那一项要打折扣，因为利差本来就是减去国债收益率算出来的。"
    )
    return out


def zero_line(key, color, unit, name, start="2003-06-01"):
    s = S[key]
    fig = go.Figure(
        go.Scatter(
            x=s["x"],
            y=s["y"],
            mode="lines",
            line=dict(color=color, width=2),
            hovertemplate="%{x|%Y-%m-%d}：%{y:.2f}<extra>" + name + "</extra>",
        )
    )
    for f in FALLS:
        if f["trough"] > start:
            fig.add_vrect(x0=f["peak"], x1=f["trough"], fillcolor="rgba(37,125,224,0.13)", line_width=0)  # fmt: skip
    fig.add_hline(y=0, line=dict(color=INK, width=1.5))
    fig.update_xaxes(range=[s["x"][0], s["x"][-1]])
    fig.update_yaxes(title=unit, zeroline=False)
    return fig


def sec_cards() -> str:
    a, b = G["016"], G["017"]
    pa = a["parts"]
    q0, q1 = pa["2021-12-31"], pa["2025-09-30"]
    long_ = sorted(a["spells_drain"], key=lambda x: -x["n"])[:3]
    ys = {int(k): v for k, v in b["year_share"].items()}
    off = [y for y, v in ys.items() if v == 0 and y > 2003]
    out = h2("两张卡的信号长什么样，当时的检验说了什么")
    out += "<h3>第一张卡（IDEA-016）：央行资产负债表不动，就是在收紧</h3>"
    out += p(
        "<b>想法。</b>现金和财政部的存款会随经济长大，它们都占央行的负债。央行总资产不变，留给银行的准备金就会慢慢变少，而银行越大需要的准备金越多。"
        "<b>谁付钱：</b>只看央行资产总额的投资者，把“没有变化”当成中性，其实钱在变紧。",
        f"<b>信号。</b>准备金除以银行总资产，看它比一年前多了还是少了。{a['start'][:4]} 年到 {ym(a['end'])}，{pc(a['share_drain'], 0)} 的日子在减少。"
        f"最长的三段是 {'、'.join(x['a'][:7] + ' 到 ' + x['b'][:7] for x in long_)}。它换方向很慢，近二十年里只有七段持续三个月以上的收紧期。",
    )
    ev = a["at_falls"]
    out += chart(
        "准备金信号：2008 年和 2020 年都是股市先跌，它才猛升",
        zero_line("chg", SIGN, "一年变化（百分点）", "准备金比例一年变化"),
        "线在零以上表示一年来准备金相对银行变多，零以下表示变少。蓝色底是三次股市大跌。",
        f"股市最高点那天的读数是 {nm(ev[0]['at_high'], 2, True)}、{nm(ev[1]['at_high'], 2, True)}、{nm(ev[2]['at_high'], 2, True)}，方向不一。"
        f"2007 年底准备金只占银行资产的约 {nm(pa['2007-12-31']['ratio'], 2)}%，所以 2007 年的读数近乎零，说不出松紧。"
        f"到 2009 年 3 月股市最低点，它升到 {nm(ev[0]['at_low'], 1, True)}：先跌，央行再买债放钱。2010 到 2014 年的几次上升也来自央行买债，那时股市并没有大跌。股票比最高点低一成以上的日子里，它有 "
        f"{pc(a['share_dd10_supply'], 0)} 在上升，其余日子 {pc(a['share_other_supply'], 0)}。",
        340,
    )
    out += p(
        f"2010 年以后，它和过去一年股票涨跌的相关是 {nm(a['corr_past_no08'])}；把 2008 年算进来只剩 {nm(a['corr_past'])}。"
        "因为 2008 年是股票跌、准备金猛增，之后几轮购债是股票涨、准备金也增。同一个读数，两个时期含义相反。",
        f"准备金也不等于央行资产。2021 年底到 2025 年 9 月，央行资产从 {nm(q0['fed'], 2)} 万亿减到 {nm(q1['fed'], 2)} 万亿美元，少了 {nm(q0['fed'] - q1['fed'], 2)} 万亿；"
        f"准备金只少了 {nm(q0['res'] - q1['res'], 2)} 万亿，因为货币基金存在央行的钱先少了 {nm(q0['rrp'] - q1['rrp'], 2)} 万亿。",
        "<b>当时的检验（2026 年 11 月，已经结束，不再重做）。</b>没过。信号和之后约三个月收益的相关是 0.148（t 值 2.30），看着不小，"
        "但把同时试过的想法数算进去，纯碰运气也有 17.3% 的机会，要求是不超过 6.7%。它也输给了最简单的等权持有。前一半时间相关 0.255，后一半只有 0.042。"
        f"<a href='{B016}'>检验结果页</a>",
        "<b>这一页补上的理解。</b>后一半变弱，可能和“同一个读数前后含义相反”有关。这是解释，不是新证据。",
    )
    out += "<h3>第二张卡（IDEA-017）：利差很窄而股票估值一般时，风险放股票不放信用</h3>"
    out += p(
        "<b>想法。</b>保险、养老金和债券指数基金按规定必须买公司债，再贵也买，所以利差会被压得太窄；股票没有这样的买家。"
        "同样承担企业的风险，这时股票给得更多。<b>谁付钱：</b>这些必须买债的机构。",
        "<b>信号。</b>利差有多窄（在过去十年里排第几）减去股票有多贵（企业股票总市值除以国内生产总值，在过去十年里排第几）。大于零就偏向股票、避开信用。"
        f"{b['start'][:4]} 年到 {ym(b['end'])}，{pc(b['share_pos'], 0)} 的日子大于零，平均 {nm(b['mean'])}。"
        f"它集中在 2005 到 2007 年、2009 到 2011 年、2017 年和 2023 年以后，{'、'.join(str(y) for y in off)} 年整年没有大于零。",
    )
    ev = b["at_falls"]
    out += chart(
        "利差对估值的信号：三次股市最高点那天都在零附近",
        zero_line("wedge", ORANGE, "信号（−1 到 1）", "信号"),
        "线在零以上表示利差比股票估值显得更贵，应当拿股票不拿信用。蓝色底是三次股市大跌。",
        f"三次最高点那天的读数是 {'、'.join(nm(x['at_high'], 2) for x in ev)}，离零都很近，等于没有表态。{ym(b['min']['day'])}它跌到 {nm(b['min']['v'], 1)}："
        "利差是十年里最宽的，股票却还算十年里最贵的。原因是市值数据公布得晚，当时能看到的还是 2019 年的数。信号在最乱的时候读的是旧估值。",
        340,
        moody=True,
    )
    out += p(
        "<b>当时的检验（2026 年 11 月，已经结束，不再重做）。</b>没过。信号排序和之后收益排序的相关是 −0.104（t 值 −1.60），跟碰运气分不开，也输给过去一年涨跌的动量做法。负号不是说反着用就对：信号偏向股票和偏向公司债的日子里，之后一个季度股票跑赢的机会都是 67%，等于什么也没分出来；它多数日子偏向公司债，而股票多数时候赢，所以是负数（2026-12-27 改的说法，数字没变）。"
        "央行购债的时期这个数更低（−0.300，其余时间 0.014）。"
        f"<a href='{B017}'>检验结果页</a>",
        f"<b>这一页补上的理解。</b>卡里“信用不如股票”的那一半有道理：高收益债扣掉股票和国债后每年 {pc(HM['alpha_year'])}，没有多赚。"
        "没有得到支持的是“用利差的宽窄来挑时候”。",
    )
    return out


def sec_data() -> str:
    r = R["ranges"]
    rows = [
        ["股票、国债、信用、黄金、商品基金", "雅虎财经，含分红的日收益", f"标普 500 从 {r['SPY'][0]}，HYG 从 {r['HYG'][0]}", "已核对；商品基金只用于相关"],
        ["Baa 利差", "穆迪，经 FRED", f"读 {r['BAA10Y'][0]} 起，{r['BAA10Y'][2]:,} 天", "只展示利差，不展示原始收益率"],
        ["银行贷款调查", "美联储，经 FRED", f"读 {r['DRTSCILM'][0][:7]} 起，{r['DRTSCILM'][2]} 个季度", "约 55 天后公布；这里用最新修订值"],
        ["准备金、央行资产、财政存款", "美联储周报，经 FRED", f"{r['WRESBAL'][0]} 起", "每周三的数"],
        ["隔夜利率、三个月国库券", "美联储，经 FRED", "读 1993 年起", "季末、年中会跳"],
        ["10 年期、30 年期国债收益率", "美联储，经 FRED", "读 1993 年起", "30 年期在 2002 年 2 月到 2006 年 2 月不是正式数字，没有用"],
        ["两张卡的信号", "当时检验存下的文件", "2003 或 2006 年到 2025 年 3 月", "只读出来重画，没有重新计算"],
    ]  # fmt: skip
    return (
        h2("数据从哪来、哪里有问题")
        + table("用到的数据", ["数据", "来源", "时间", "要知道的"], rows, tight=False)
        + p(
            "<b>全部截止到 2025 年 9 月 30 日。</b>FRED 是圣路易斯联储的公开数据库。1993 年以前的股票和国债留给将来的检验，没有打开。",
            "<b>缺芝加哥联储金融状况指数。</b>数据库里没有正式收录。旧文件里只有 2024 年 3 月以后的 104 周，里面没有衰退，也没有核对过，所以没有用。",
            "<b>缺 JNK 基金、担保隔夜融资利率的长历史、欧洲美元利差。</b>高收益部分只能靠 HYG，资金面只能用隔夜利率减国库券代替，它还混着大家对降息的预期。",
            "<b>没有用洲际交易所的高收益利差指数。</b>它的授权不允许公开展示，历史也短。这里的利差是投资级最低一档，不是高收益债自己的利差。",
            "<b>贷款调查和宏观数据是修订后的数字</b>，当时的人看到的可能略有不同。描述历史没有问题，做信号就要用当时公布的版本。",
        )
        + p(MOODY)
    )


def sec_ideas() -> str:
    q0, q1 = (
        G["016"]["parts"]["2021-12-31"],
        G["016"]["parts"]["2025-09-30"],
    )
    return (
        h2("能衍生的想法")
        + p("都只是想法，没有检验。")
        + "<ul><li><b>组合里的高收益债，换成同等的股票加国债。</b>不择时，一直这样拿。谁付钱：想要高票息、又不能直接买股票的资金，它们为“利息”这个形式多付了价。"
        f"什么会推翻它：把管理费和换仓成本算进去以后，搭配不再更好；或者 2009 年那样的反弹（剩下的部分一年 {pc(next(x for x in H['years'] if x['year'] == 2009)['left'], 0, True)}）在组合里不可缺少。</li>"
        f"<li><b>只看利差里和股票、国债都无关的那部分。</b>把同月和上个月的股票、国债收益率都算进去，利差的月变化还有 {pc(1 - STEP[2]['all'], 0)} 说不清。谁付钱：急着卖掉不好卖的公司债的基金。"
        "什么会推翻它：这部分只是报价慢，换成按季度看就消失。</li>"
        f"<li><b>资金面把货币基金存在央行的钱也算进来。</b>2021 年底以来准备金只少了 {nm(q0['res'] - q1['res'], 1)} 万亿，加上这笔钱是少了 "
        f"{nm(q0['res'] + q0['rrp'] - q1['res'] - q1['rrp'], 1)} 万亿。谁付钱：季末急着借钱、愿意多付利息的交易商。"
        "什么会推翻它：两者相加变少时，隔夜资金并没有变贵。这需要目前缺的隔夜融资利率历史。</li></ul>"
    )


def sec_unknown() -> str:
    return h2("还不知道的") + (
        "<ul><li>今天的利差、贷款调查或准备金能不能预告以后的股票。这一页只对了日期、看了同月和更早的股票，没有往后看。</li>"
        f"<li>只有四次大跌、三次衰退。“警报晚于最高点”在三次里都成立，三次仍然太少。</li>"
        "<li>警报解除（利差收窄到什么程度）和股市见底谁先谁后，没有看。</li>"
        "<li>金融状况指数把股价本身也算了进去，它和股票的重合应该比利差更高。没有数据，不能证实。</li>"
        f"<li>投资级和高收益信用扣掉国债以后各自怎么走，见<a href='{P100}'>久期对冲信用利差</a>。</li></ul>"
    )


def build() -> Path:
    body = [
        sec_what(),
        sec_dist(),
        sec_first(),
        sec_macro(),
        sec_share(),
        sec_hy(),
        sec_relation(),
        sec_cards(),
        sec_data(),
        sec_ideas(),
        sec_unknown(),
    ]
    toc = (
        "<p class='toc'>"
        + "".join(f"<a href='#s{n}'>{n} {t}</a>" for n, t in _toc)
        + "</p>"
    )
    title = "信用利差和资金面：和股票是不是一回事"
    html = (
        "<!DOCTYPE html><html lang='zh'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>{title}</title><style>{CSS}</style>{plotly_script()}</head><body>"
        f"<h1>{title}</h1><p class='sub'>数据探索 · 2026-12-23 · 数据到 2025-09-30 · 只描述历史，没有检验任何做法</p>"
        "<p class='sub'>对应两张卡：IDEA-016（银行准备金变少，就是在收紧）和 IDEA-017（利差很窄时，风险放股票不放信用）。</p>"
        + top()
        + toc
        + "".join(body)
        + FIT_LEGENDS
        + "</body></html>"
    )
    OUT.write_text(html + "\n")
    return OUT


if __name__ == "__main__":
    out = build()
    print(f"{out.stat().st_size / 1024:.0f} KB, {_fig[0]} charts, {_tab[0]} tables")

# 2026-12-13: written by researcher etf-pairs-rv (goal G131), after steps 1 to 3 of eda_plan.md and before any look.
# 2026-12-13, evening: the page is in Chinese (the owner reads it) and opens with the failure review.
"""The interactive page of IDEA-093 in Chinese, and the baseline numbers its tables quote.

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_liquidity_gate/liq_page.py            # report/2026-12-14_IDEA-093_抢美元信号转现金_数据探索.html

Every number in the page's text comes from `facts`; a name the template uses and `facts` lacks stops the build. Runs no
look and no backtest: what the alarms paid is read from data/looks.json and data/scopes.json. Nothing after 2021-12-31 is
read except three counts saved in eda_results.json. No chart shows the return curve of a gated book (plan §8).
The pictures in figures/ are from the English version of this page (commit 216f0e0a) and belong to eda.md.
The chart helpers come from the page of IDEA-089, whose folder is closed.
"""

from __future__ import annotations

import base64
import gzip
import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "report"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import checks as ck  # noqa: E402
import liq_inputs as li  # noqa: E402
import liq_rules as sq  # noqa: E402
import liq_scopes as sc  # noqa: E402

from knowledge.shared.book_chart import BookSpec, book_chart  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "stress_gate_figures", HERE.parent / "2026-12-13_eda_stress_gate" / "figures.py"
)
old = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(old)

layout, refline, table = old.layout, old.refline, old.table
pc, num, dump = old.pc, old.num, old.dump
BLUE, ORANGE, AQUA, YELLOW = old.BLUE, old.ORANGE, old.AQUA, old.YELLOW
MAGENTA, GREEN, VIOLET, RED = old.MAGENTA, old.GREEN, old.VIOLET, old.RED
INK, INK2, GRID, MUTED = old.INK, old.INK2, old.GRID, old.MUTED
FALSE = "#8d8d8d"

# --------------------------------------------------------------------------------- names
GATES = {"pair": "VIX 加美元", "five": "五个信号", "vix": "只看 VIX"}
SCOPE = {
    "whole": "整本",
    "credit_tips": "四只基金",
    "stocks": "股票",
    "treasuries": "国债",
    "inflation": "TIPS",
    "credit": "信用债",
    "commodities": "商品",
}
CLASSES = list(sq.SLEEVES)
KIND = {
    "in time": ("准时", BLUE, "circle", 11),
    "late": ("迟到", ORANGE, "diamond", 11),
    "false": ("误报", FALSE, "circle", 7),
}
SIGN = {
    "protection": "买保护的价格",
    "dollars": "美元和现金",
    "credit": "信用",
    "fund_liquidity": "基金好不好卖",
    "safe_assets": "避险资产也跌",
}
WORDS = {
    "vix_curve": "VIX 曲线",
    "dollar": "美元指数",
    "bills": "国库券对联邦基金利率",
    "baa": "Baa 利差",
    "credit_funds": "信用债基金",
    "impact": "价格冲击",
    "range_spread": "日内波幅",
    "volume": "成交量",
    "breadth": "下跌 ETF 的占比",
    "failed_hedges": "失灵的对冲",
    "tips": "TIPS 对盈亏平衡通胀",
}
FUND = {
    "credit": {"EMB": "新兴市场美元债", "HYG": "高收益债", "LQD": "投资级公司债"},
    "inflation": {"TIP": "通胀保值国债"},
    "stocks": {
        "SPY": "美国大盘股",
        "IWM": "美国小盘股",
        "EFA": "发达市场股",
        "EEM": "新兴市场股",
        "EWJ": "日本股",
    },
    "treasuries": {"TLT": "20 年以上国债", "IEF": "7–10 年国债", "SHY": "1–3 年国债"},
    "commodities": {
        "GLD": "黄金",
        "SLV": "白银",
        "USO": "原油",
        "DBA": "农产品",
        "GSG": "大宗商品指数",
    },
}
BOOK = {
    "Plain core": "核心底仓",
    "Trend book": "趋势底仓",
    "60/40": "60/40",
    "SPY": "SPY",
}
PRICES = {
    "SPY": INK,
    "IEF": VIOLET,
    "GLD": YELLOW,
    "LQD": BLUE,
    "HYG": ORANGE,
    "EMB": AQUA,
    "TIP": MAGENTA,
}
CLASS_COLOR = {
    "stocks": INK,
    "treasuries": VIOLET,
    "inflation": MAGENTA,
    "credit": BLUE,
    "commodities": YELLOW,
}

#: What was in the news at each alarm. My own attribution, for orientation only.
NEWS = {
    "2008-07-07": "两房告急",
    "2008-08-01": "两房告急，美元从低点回升",
    "2008-09-10": "雷曼倒下前五天",
    "2008-09-15": "雷曼破产",
    "2008-09-16": "雷曼破产次日，AIG 获救",
    "2008-10-03": "救市法案通过，全球仍在暴跌",
    "2008-11-13": "救市资金不再买坏资产，花旗告急",
    "2009-01-21": "英美银行国有化担忧",
    "2009-02-03": "银行国有化担忧",
    "2009-02-18": "美股跌向三月低点",
    "2009-10-29": "反弹半年后的回调",
    "2009-11-03": "反弹半年后的回调",
    "2010-01-26": "沃尔克规则，中国收紧，希腊",
    "2010-02-08": "希腊债务",
    "2010-04-28": "希腊被降到垃圾级",
    "2010-05-07": "闪崩次日，希腊",
    "2010-05-10": "闪崩之后，希腊",
    "2010-11-29": "爱尔兰求援",
    "2011-03-17": "福岛核事故",
    "2011-06-17": "希腊第二轮救助",
    "2011-07-29": "美国债务上限，欧债",
    "2011-08-05": "美国评级被下调，欧债",
    "2011-09-23": "欧债危机",
    "2011-10-21": "欧债危机",
    "2013-02-26": "意大利大选僵局",
    "2013-06-21": "美联储要缩减购债，利率急升",
    "2013-10-09": "美国政府停摆",
    "2014-01-28": "新兴市场货币下跌",
    "2014-08-01": "阿根廷违约，高收益债赎回",
    "2014-08-04": "阿根廷违约，高收益债赎回",
    "2014-10-13": "增长担忧，国债闪涨",
    "2014-12-15": "油价暴跌，卢布危机",
    "2015-01-15": "瑞郎脱钩",
    "2015-01-16": "瑞郎脱钩",
    "2015-07-09": "希腊公投，中国股市下跌",
    "2015-07-10": "希腊公投，中国股市下跌",
    "2015-08-24": "人民币贬值，全球股市暴跌",
    "2015-08-27": "人民币贬值，全球股市暴跌之后",
    "2015-09-30": "中国和大宗商品",
    "2015-12-21": "高收益债基金停止赎回之后",
    "2016-01-08": "中国股市熔断，油价下跌",
    "2016-01-11": "中国股市熔断，油价下跌",
    "2016-06-27": "英国脱欧公投",
    "2016-06-28": "英国脱欧公投",
    "2016-11-04": "美国大选",
    "2017-04-17": "法国大选",
    "2018-02-06": "做空波动率的基金崩盘",
    "2018-02-09": "做空波动率的基金崩盘",
    "2018-03-26": "对华关税",
    "2018-10-12": "2018 年四季度下跌",
    "2018-10-26": "2018 年四季度下跌",
    "2018-12-10": "2018 年四季度下跌",
    "2019-05-09": "对华关税",
    "2019-08-06": "贸易战，人民币破 7",
    "2019-08-07": "贸易战，人民币破 7",
    "2020-02-26": "新冠，抢现金",
    "2020-02-27": "新冠，抢现金",
    "2020-03-10": "新冠，油价战",
    "2020-10-28": "第二波疫情，美国大选",
}
#: The pair's 24 exits outside the two known runs, by where the bad news came from (my own attribution).
ORIGIN = {
    "europe": [
        "2010-04-28", "2010-05-07", "2010-11-29", "2011-06-17", "2011-08-05",
        "2013-02-26", "2015-01-15", "2015-07-09", "2016-06-27",
    ],
    "emerging": [
        "2010-01-26", "2014-01-28", "2014-08-01", "2014-12-15", "2015-08-27", "2016-01-08",
        "2019-08-06",
    ],
    "banks": ["2008-08-01", "2009-01-21", "2009-02-03", "2009-02-18"],
    "fed": ["2009-10-29", "2013-06-21", "2018-02-09", "2018-10-26"],
}  # fmt: skip
SQUEEZE = {
    "2008-09-02": ("雷曼前后", "人人记得的那一次。股票、TIPS、信用债、商品一起跌，美元涨了 12%。国债没有跟着跌，IEF 只低了 0.9%。"),
    "2014-11-26": ("欧佩克不减产", "只有一天符合定义，当时市场很平静。油价大跌，带着能源公司的债一起跌，美元本来就强。我不知道有谁在被迫卖。"),
    "2018-01-26": ("做空波动率的基金崩盘", "两天符合定义，起点是极平静的市场。替身组合当时的仓位最大，有净值的 5.4 倍，因为之前 63 天太安静。"),
    "2020-02-26": ("新冠，抢现金", "这个想法就来自这一次。信用债基金和 TIPS 跟着股票一起跌，Baa 利差走阔了平常的 12 倍，美联储在三月第三周把它止住。"),
}  # fmt: skip
RUNS = [("2008-09-02", "2008-12-31", "2008 年秋"), ("2020-02-20", "2020-05-29", "2020 年 3 月")]  # fmt: skip
SHORT = [("2014-11-26", "2014-11"), ("2018-01-26", "2018-01")]
YEARS = [
    dict(dtickrange=[None, "M1"], value="%Y-%m-%d"),
    dict(dtickrange=["M1", "M6"], value="%Y-%m"),
    dict(dtickrange=["M12", None], value="%Y"),
]


def axis(title: str = "", **kw) -> dict:
    """The shared axis, with dates written the same way at every zoom."""
    if kw.get("type") == "date":
        kw = {"tickformatstops": YEARS, **kw}
    return old.axis(title, **kw)


def day(d) -> str:
    return f"{pd.Timestamp(d):%Y-%m-%d}"


def share(x: float) -> str:
    return pc(x, 0).lstrip("+")


def cost(x: float, n: int = 2) -> str:
    """A yearly cost: the number without a sign."""
    return pc(-x, n).lstrip("+")


def apart(years: float, short: bool = False) -> str:
    """How far apart two runs may lie before the gate costs more than it saves."""
    if years <= 0:
        return "回不了本" if not short else "回不了"
    return f"{years:.1f} 年" if years < 10 else f"{years:.0f} 年"


# --------------------------------------------------------------------------------- baseline: recorded books, to 2021
def baseline(ctx) -> tuple[dict, dict]:
    """The recorded books beside the 60/40 and SPY, to the end of 2021, on two windows: since 2005 with the trend book,
    and since 2012 with the plain core as well."""
    ret = ctx.bars.panel["ret"]
    mix = old.sixty_forty(ret["SPY"], ret["IEF"])
    books = ck.books(ctx)
    res, curves = {}, {}
    for name, first, held in (
        ("since 2005", books["trend"].excess.index[0], ("trend",)),
        ("since 2012", books["core"].excess.index[0], ("core", "trend")),
    ):
        idx = ctx.bars.days[(ctx.bars.days >= first) & (ctx.bars.days <= li.SEEN_END)]
        idx = idx.intersection(mix.index)
        rf = ctx.bars.cash.reindex(idx).fillna(0.0)
        raw = {}
        if "core" in held:
            raw["Plain core"] = books["core"].excess.reindex(idx).fillna(0.0) + rf
        raw["Trend book"] = (
            old.recorded_book().reindex(idx).fillna(0.0)
        )  # the run's headline series
        raw.update({"60/40": mix.loc[idx], "SPY": ret["SPY"].loc[idx]})
        r = {"window": [str(idx[0].date()), str(idx[-1].date())], "days": len(idx)}
        r["recorded"] = {k: old.stats_of(v, rf, raw["SPY"]) for k, v in raw.items()}
        c = {}
        for scale in ("vol10", "dd10"):
            r[scale], c[scale] = {}, {}
            for k, v in raw.items():
                ex = v - rf
                mult = (
                    0.10 / float(ex.std() * np.sqrt(252))
                    if scale == "vol10"
                    else old.k_for_drawdown(ex, rf, 0.10)
                )
                s = rf + mult * ex
                r[scale][k] = {"k": round(mult, 2), **old.stats_of(s, rf, raw["SPY"])}
                c[scale][k] = s
        r["crash_legs"] = [
            {
                "peak": str(a.date()),
                "trough": str(b.date()),
                **{
                    k: round(float((1 + v.loc[(idx > a) & (idx <= b)]).prod() - 1), 4)
                    for k, v in raw.items()
                },
            }
            for a, b in old.crash_legs(raw["SPY"])
        ]
        res[name], curves[name] = r, c
    return res, curves


def fig_curves(curves: dict, res: dict, scale: str) -> dict:
    """Growth of 1 on a log axis with the fall from the peak under it."""
    color = {"Plain core": BLUE, "Trend book": AQUA, "60/40": ORANGE, "SPY": INK2}
    data = []
    dates = [day(d) for d in next(iter(curves.values())).index]
    for k, r in curves.items():
        eq, dd = (1 + r).cumprod(), old.drawdown(r)
        name = f"{BOOK[k]}（×{res[scale][k]['k']:.2f}）"
        data.append(
            dict(
                type="scatter", mode="lines", x=dates, y=[round(float(v), 4) for v in eq], name=name, legendgroup=k,
                line=dict(color=color[k], width=2), hovertemplate="%{y:.2f}",
            )
        )  # fmt: skip
        data.append(
            dict(
                type="scatter", mode="lines", x=dates, y=[round(100 * float(v), 2) for v in dd], name=name,
                legendgroup=k, showlegend=False, yaxis="y2", line=dict(color=color[k], width=1.5),
                hovertemplate="回撤 %{y:.1f}%",
            )
        )  # fmt: skip
    return {
        "data": data,
        "layout": layout(
            460,
            showlegend=True,
            hovermode="x unified",
            hoversubplots="axis",
            margin=dict(l=58, r=18, t=34, b=36),
            xaxis=axis(type="date", showgrid=False, anchor="y2", hoverformat="%Y-%m-%d"),
            yaxis=axis("起点为 1 的净值，对数刻度", type="log", domain=[0.40, 1.0], tickvals=[0.8, 1, 1.5, 2, 3, 4, 5], fixedrange=True),
            yaxis2=axis("离前高的回撤", ticksuffix="%", domain=[0.0, 0.34], fixedrange=True),
        ),
    }  # fmt: skip


MODEL = {
    "Plain core": ("M-163", "股、债、商品按风险平价，没有趋势闸门"),
    "Trend book": ("M-010", "股、债、商品按风险平价，再乘趋势闸门"),
    "60/40": ("M-001", "SPY 60%、IEF 40%，每月再平衡"),
    "SPY": ("M-002", "只拿 SPY，买入持有"),
}


def book_curves(curves: dict, cash: pd.Series, name: str, label: str) -> str:
    """The books at 10% volatility on the shared book chart. Its scripts wait until page.js has unpacked Plotly."""
    color = {"Plain core": BLUE, "Trend book": AQUA, "60/40": ORANGE, "SPY": INK2}
    words = {"60/40": "60/40 股债", "SPY": "一直拿标普 500（SPY）"}
    frame = pd.DataFrame(curves)
    html = book_chart(
        frame,
        {
            k: BookSpec(f"{MODEL[k][0]} {words.get(k, BOOK[k])}", MODEL[k][1], color[k], main=k == "Trend book")
            for k in frame
        },
        cash=cash.reindex(frame.index).fillna(0.0),
        cash_name="国库券",
        element_id=name,
        fig_label=label,
        table_label="数字表",
        caption="倍数从你选的起点重新算，所以会和下面的表差一点",
    )  # fmt: skip
    return html.replace("<script>", '<script type="text/plain" class="late">')


# --------------------------------------------------------------------------------- charts: the failure review
def told(x: dict) -> str:
    """One exit in words, for a pointer."""
    return (
        f"{NEWS[x['on']]}<br>{KIND[x['kind']][0]}：{x['on']} 收盘报警，{x['back']} 收盘后买回，"
        f"在外 {x['sessions']} 个交易日"
    )


def fig_alarms(scopes: dict, scope: str) -> dict:
    """What each exit paid on one part of the mix, after three times the cost. One row per rule; the same scale for every
    part, so that the parts can be compared by eye."""
    data, notes = [], []
    tops = {"pair": (0.70, 1.0), "five": (0.35, 0.65), "vix": (0.0, 0.30)}
    for i, (gate, name) in enumerate(GATES.items()):
        rows = scopes["rules"][gate]["exits"]
        axis_of = f"y{i + 1}" if i else "y"
        paid = {x["on"]: round(100 * x["paid"][scope], 2) for x in rows}
        stems_x = [v for d in paid for v in (d, d, None)]
        stems_y = [v for p in paid.values() for v in (0, p, None)]
        data.append(dict(type="scatter", mode="lines", x=stems_x, y=stems_y, yaxis=axis_of, line=dict(color="#c9c9c9", width=1.5), showlegend=False, hoverinfo="skip"))  # fmt: skip
        for kind, (label, color, symbol, size) in KIND.items():
            some = [x for x in rows if x["kind"] == kind]
            data.append(
                dict(
                    type="scatter", mode="markers", name=label, legendgroup=kind, showlegend=i == 0, yaxis=axis_of,
                    x=[x["on"] for x in some] or [None], y=[paid[x["on"]] for x in some] or [None],
                    marker=dict(size=size, color=color, symbol=symbol, line=dict(width=2 if size > 8 else 1, color="#ffffff")),
                    hovertext=[f"<b>{pc(x['paid'][scope])}</b> 只护{SCOPE[scope]}，整本 {pc(x['paid']['whole'])}<br>{told(x)}" for x in some],
                    hoverinfo="text",
                )
            )  # fmt: skip
        c = scopes["rules"][gate]["mix"][scope]
        notes.append(
            dict(
                xref="paper", yref="paper", x=0, y=tops[gate][1], xanchor="left", yanchor="bottom", showarrow=False,
                text=f"<b>{name}</b>：平均每次 {pc(c['average_exit_outside'], 2)}，{c['exits_outside']} 次里赚 {c['gained_outside']} 次",
                font=dict(size=12, color=INK),
            )
        )  # fmt: skip
    shapes = [
        dict(type="rect", yref="paper", y0=0, y1=1, x0=a, x1=b, fillcolor="#fde3e3", line=dict(width=0), layer="below")
        for a, b, _ in RUNS
    ] + [
        dict(type="line", yref="paper", y0=0, y1=1, x0=d, x1=d, line=dict(color=INK2, width=1, dash="2px,3px"), layer="below")
        for d, _ in SHORT
    ]  # fmt: skip
    foot = dict(name="when", yref="paper", y=0, yanchor="bottom", showarrow=False, font=dict(size=11, color=INK2), bgcolor="rgba(255,255,255,.8)")  # fmt: skip
    notes += [dict(foot, x=RUNS[0][1], text=RUNS[0][2], xanchor="left", xshift=3)]
    notes += [dict(foot, x=RUNS[1][0], text=RUNS[1][2], xanchor="right", xshift=-3)]
    notes += [dict(foot, x=d, text=t, xanchor="right", xshift=-3) for d, t in SHORT]
    y = dict(range=[-7.5, 15], tickvals=[-5, 0, 5, 10], ticktext=["−5%", "0", "+5%", "+10%"], zeroline=True, zerolinecolor=INK2, zerolinewidth=1, fixedrange=True)  # fmt: skip
    return {
        "data": data,
        "layout": layout(
            560,
            showlegend=True,
            margin=dict(l=44, r=14, t=56, b=34),
            legend=dict(orientation="h", x=0, y=1.045, yanchor="bottom", font=dict(color=INK)),
            xaxis=axis(type="date", range=["2008-04-01", "2021-12-31"], showgrid=False, anchor="y3"),
            yaxis=axis(domain=list(tops["pair"]), **y),
            yaxis2=axis(domain=list(tops["five"]), **y),
            yaxis3=axis(domain=list(tops["vix"]), **y),
            shapes=shapes,
            annotations=notes,
        ),
    }  # fmt: skip


def fig_why(squeezes: dict) -> dict:
    """How far each ETF fell in the two known runs, in units of its own yearly volatility on the first squeeze day: what a
    book that shares its risk evenly loses per unit of risk it gave to the fund."""
    runs = [("2008-09-02", "2008 年秋", BLUE), ("2020-02-26", "2020 年 3 月", ORANGE)]
    at, ticks, pos = {}, [], 0.0
    for names in FUND.values():
        for t, name in names.items():
            at[t] = -pos
            four = t in sc.SCOPES["credit_tips"]
            ticks.append(f"<b>{name} {t}</b>" if four else f"{name} {t}")
            pos += 1
        pos += 0.6
    times = {
        d: {t: -r["fell"] / r["volatility"] for t, r in squeezes[d].items()}
        for d, _, _ in runs
    }
    link_x = [v for t in at for v in (*(round(times[d][t], 2) for d, _, _ in runs), None)]  # fmt: skip
    link_y = [v for t in at for v in (at[t], at[t], None)]
    data = [dict(type="scatter", mode="lines", x=link_x, y=link_y, line=dict(color="#c9c9c9", width=2), hoverinfo="skip", showlegend=False)]  # fmt: skip
    for d, label, color in runs:
        rows = squeezes[d]
        data.append(
            dict(
                type="scatter", mode="markers", name=label, x=[round(times[d][t], 2) for t in at], y=list(at.values()),
                marker=dict(size=11, color=color, line=dict(width=2, color="#ffffff")),
                hovertext=[
                    f"<b>{num(times[d][t], 1)} 倍</b> {t}，{label}<br>"
                    f"之后{'跌' if rows[t]['fell'] < 0 else '涨'} {100 * abs(rows[t]['fell']):.1f}%，事前一年波动 {100 * rows[t]['volatility']:.1f}%<br>"
                    f"仓位是净值的 {100 * rows[t]['weight']:.0f}%，让组合{'亏' if rows[t]['lost'] < 0 else '赚'} {100 * abs(rows[t]['lost']):.1f}%"
                    for t in at
                ],
                hoverinfo="text",
            )
        )  # fmt: skip
    zero = dict(type="line", x0=0, x1=0, yref="paper", y0=0, y1=1, layer="below", line=dict(color=INK2, width=1))  # fmt: skip
    return {
        "data": data,
        "layout": layout(
            560,
            showlegend=True,
            margin=dict(l=10, r=18, t=34, b=44),
            xaxis=axis("跌幅是自己一年波动的几倍", range=[-1.6, 10.2], dtick=2, fixedrange=True),
            yaxis=axis(showgrid=False, tickvals=list(at.values()), ticktext=ticks, tickfont=dict(color=INK, size=11), range=[-pos + 0.2, 0.8], fixedrange=True),
            shapes=[zero],
        ),
    }  # fmt: skip


def fig_paths(scopes: dict, rule: str) -> dict:
    """One dot per exit: how far the book still fell after it, and how much it rose from there to the buy-back."""
    rows = scopes["rules"][rule]["exits"]
    data = []
    c = float(np.mean([x["cost"] for x in rows]))
    xs = np.linspace(c, 0.18, 60)
    data.append(
        dict(
            type="scatter", mode="lines", name="不赚不亏", x=[round(100 * v, 2) for v in xs],
            y=[round(100 * ((1 - c) / (1 - v) - 1), 2) for v in xs], line=dict(color=INK2, width=1.5, dash="6px,4px"), hoverinfo="skip",
        )
    )  # fmt: skip
    for kind, (label, color, symbol, size) in KIND.items():
        some = [x for x in rows if x["kind"] == kind]
        data.append(
            dict(
                type="scatter", mode="markers", name=label,
                x=[round(-100 * x["fell"], 2) for x in some] or [None], y=[round(100 * x["rose"], 2) for x in some] or [None],
                marker=dict(size=max(size, 9), color=color, symbol=symbol, opacity=0.9, line=dict(width=1.5, color="#ffffff")),
                hovertext=[
                    f"<b>整本 {pc(x['paid']['whole'])}</b><br>又跌 {-100 * x['fell']:.1f}%，第 {x['to_low']} 个交易日见底，到买回反弹 {100 * x['rose']:.1f}%<br>{told(x)}"
                    if x["to_low"] else f"<b>整本 {pc(x['paid']['whole'])}</b><br>退出后没有再跌，到买回涨了 {100 * x['rose']:.1f}%<br>{told(x)}"
                    for x in some
                ],
                hoverinfo="text",
            )
        )  # fmt: skip
    say = dict(showarrow=False, font=dict(size=12, color=INK2), bgcolor="rgba(255,255,255,.8)")  # fmt: skip
    return {
        "data": data,
        "layout": layout(
            400,
            showlegend=True,
            margin=dict(l=58, r=18, t=34, b=44),
            xaxis=axis("退出之后整本又跌了多少", range=[-0.6, 18.4], ticksuffix="%", fixedrange=True),
            yaxis=axis("从最低点到买回反弹了多少", range=[-0.4, 9.4], ticksuffix="%", fixedrange=True),
            annotations=[
                dict(say, x=4.6, y=8.6, xanchor="left", text="线的上方：退出亏钱"),
                dict(say, x=11.6, y=1.6, xanchor="left", text="线的下方：退出赚钱"),
            ],
        ),
    }  # fmt: skip


def fig_strip(scopes: dict) -> dict:
    """The readings on the day each alarm of the pair rang: does anything tell the timely ones apart?"""
    rows = scopes["rules"]["pair"]["exits"]
    names = {"dollar": WORDS["dollar"], "vix_curve": WORDS["vix_curve"], **SIGN}
    del names["protection"]  # the same number as the VIX curve
    rng = np.random.default_rng(0)
    off = rng.uniform(-0.22, 0.22, len(rows))
    keys = [*names, "average"]
    at = {k: len(keys) - 1 - i for i, k in enumerate(keys)}
    data = []
    for kind, (label, color, symbol, size) in reversed(KIND.items()):
        x, y, text = [], [], []
        for k in keys:
            for j, e in enumerate(rows):
                if e["kind"] != kind:
                    continue
                r = e["readings"]
                v = float(np.mean([r[s] for s in SIGN])) if k == "average" else r[k]
                x.append(round(v, 3))
                y.append(round(at[k] + (off[j] if kind == "false" else 0), 3))
                text.append(f"<b>{v:.2f}</b> {names.get(k, '五个信号平均')}<br>{told(e)}")  # fmt: skip
        data.append(
            dict(
                type="scatter", mode="markers", name=label, x=x, y=y, hovertext=text, hoverinfo="text",
                marker=dict(size=size, color=color, symbol=symbol, opacity=0.95 if size > 8 else 0.6, line=dict(width=2 if size > 8 else 0.5, color="#ffffff")),
            )
        )  # fmt: skip
    return {
        "data": data,
        "layout": layout(
            360,
            showlegend=True,
            margin=dict(l=10, r=18, t=34, b=44),
            xaxis=axis("报警当天的读数：以往有多大比例的日子比这天平静", range=[0, 1.03], fixedrange=True),
            yaxis=axis(tickvals=list(at.values()), ticktext=[names.get(k, "五个信号平均") for k in keys], tickfont=dict(color=INK), range=[-0.6, len(keys) - 0.4], fixedrange=True),
        ),
    }  # fmt: skip


# --------------------------------------------------------------------------------- charts: counts, power, model
def fig_counts(results: dict) -> dict:
    """Counted squeezes against what calm markets give by accident."""
    n = results["more_than_bad_luck"]["numbers"]
    rows = []
    for key, name in (
        ("older", "1993 到 2007<br>（旧定义）"),
        ("seen", "2008 到 2021"),
        ("unseen", "2022 到 2025<br>（只数次数）"),
    ):
        got, mean, low, high = re.fullmatch(
            r"(\d+) vs\s+([\d.]+)\s+\(80% range (\d+) to (\d+)\)",
            n[f"{key}_counted_vs_by_accident"],
        ).groups()
        rows.append((name, int(got), float(mean), int(low), int(high)))
    rows = rows[::-1]
    y = [r[0] for r in rows]
    data = [
        dict(
            type="scatter", mode="markers", name="平静市场里碰巧的次数",
            x=[r[2] for r in rows], y=y, marker=dict(size=10, color=MUTED),
            error_x=dict(type="data", symmetric=False, array=[r[4] - r[2] for r in rows], arrayminus=[r[2] - r[3] for r in rows], color=MUTED, thickness=8, width=0),
            hovertext=[f"碰巧平均 <b>{r[2]:.1f}</b> 次，十次里有八次在 {r[3]} 到 {r[4]} 之间" for r in rows], hoverinfo="text",
        ),
        dict(
            type="scatter", mode="markers+text", name="实际数到", x=[r[1] for r in rows], y=y,
            marker=dict(size=14, color=BLUE, line=dict(width=2, color="#ffffff")), text=[f"<b>{r[1]}</b>" for r in rows],
            textposition="top center", textfont=dict(color=INK, size=13), hovertext=[f"数到 <b>{r[1]}</b> 次" for r in rows], hoverinfo="text",
        ),
    ]  # fmt: skip
    return {
        "data": data,
        "layout": layout(
            290,
            showlegend=True,
            margin=dict(l=10, r=18, t=58, b=44),
            xaxis=axis("抢现金的次数", range=[-0.3, 6.6], dtick=1, zeroline=False),
            yaxis=axis(showgrid=False, tickfont=dict(color=INK), range=[-0.5, 2.6]),
        ),
    }  # fmt: skip


def fig_power(power: dict) -> dict:
    """Pass probability of one final run by the number of squeezes it could read; luck as measured (plan §6)."""
    ns = list(range(1, 25))
    data = []
    for name, key, color in (
        ("五个信号，很少退出", "luck_rate_five", AQUA),
        ("VIX 加美元，12% 的日子在外面", "luck_rate_pair", BLUE),
    ):
        luck = power[key]
        y = [round(sq.pass_probability(n, luck, 0.067 / 4), 3) for n in ns]
        need = [sq.needed(n, luck, 0.067 / 4) for n in ns]
        data.append(
            dict(
                type="scatter", mode="lines+markers", x=ns, y=y, name=name, line=dict(color=color, width=2),
                marker=dict(size=[12 if n == 3 else 5 for n in ns], color=color, line=dict(width=1, color="#ffffff")),
                hovertext=[
                    f"有 {n} 次可考时，通过的机会 <b>{p:.2f}</b><br>"
                    + (f"要准时抓到 {n} 次里的 {k} 次" if k is not None and k <= n else "怎么都过不了")
                    for n, p, k in zip(ns, y, need)
                ],
                hoverinfo="text",
            )
        )  # fmt: skip
    line, note = refline(0.10, "试验前的线 0.10")
    note.update(yanchor="bottom")
    here = dict(type="line", x0=3, x1=3, yref="paper", y0=0, y1=1, line=dict(color=INK2, width=1, dash="2px,3px"), layer="below")  # fmt: skip
    tag = dict(x=3, y=1, yref="paper", text="2022 到 2025 只有 3 次", showarrow=False, xanchor="left", xshift=5, yanchor="top", font=dict(size=11, color=INK2))  # fmt: skip
    return {
        "data": data,
        "layout": layout(
            330,
            showlegend=True,
            margin=dict(l=58, r=18, t=34, b=44),
            xaxis=axis("最后一次考试里有几次抢现金", showgrid=False, dtick=3, range=[0.4, 24.6]),
            yaxis=axis("通过的机会", range=[0, 1]),
            shapes=[line, here],
            annotations=[note, tag],
        ),
    }  # fmt: skip


def fig_worlds(t: pd.DataFrame) -> dict:
    """One dot per made-up world: AUC out of fold and in sample."""
    names = {
        "noise": "纯随机的输入",
        "moved": "把抢现金挪到<br>随机日期",
        "planted": "埋进一条规律",
    }
    rng = np.random.default_rng(0)
    g = t[t["model"] == "trees"]
    data = []
    for col, name, color, off in (
        ("auc_in", "样本内", MUTED, 0.17),
        ("auc_out", "样本外", BLUE, -0.17),
    ):
        xs, ys, text = [], [], []
        for i, k in enumerate(("planted", "moved", "noise")):
            v = g[g["kind"] == k]
            xs += [round(float(a), 3) for a in v[col]]
            ys += [round(float(i + off + u), 3) for u in rng.uniform(-0.1, 0.1, len(v))]
            text += [
                f"{name} <b>{a:.2f}</b><br>{names[k].replace('<br>', '')}"
                for a in v[col]
            ]
        data.append(
            dict(
                type="scatter", mode="markers", name=name, x=xs, y=ys, hovertext=text, hoverinfo="text",
                marker=dict(size=7, color=color, opacity=0.55),
            )
        )  # fmt: skip
        data.append(
            dict(
                type="scatter", mode="markers", showlegend=False, hoverinfo="text",
                x=[round(float(g.loc[g["kind"] == k, col].mean()), 3) for k in ("planted", "moved", "noise")],
                y=[i + off for i in range(3)], marker=dict(symbol="line-ns", size=26, line=dict(width=3, color=INK)),
                hovertext=[f"{name}平均 {g.loc[g['kind'] == k, col].mean():.2f}" for k in ("planted", "moved", "noise")],
            )
        )  # fmt: skip
    half = dict(type="line", x0=0.5, x1=0.5, yref="paper", y0=0, y1=1, layer="below", line=dict(color=INK2, width=1.5, dash="6px,4px"))  # fmt: skip
    tag = dict(x=0.5, y=1, yref="paper", text="0.50 等于瞎猜", showarrow=False, xanchor="right", xshift=-5, yanchor="top", font=dict(size=11, color=INK2))  # fmt: skip
    return {
        "data": data,
        "layout": layout(
            380,
            showlegend=True,
            margin=dict(l=10, r=18, t=34, b=44),
            xaxis=axis("AUC，在被打分的两年里", range=[0, 1.02], showgrid=True),
            yaxis=axis(showgrid=False, tickvals=[0, 1, 2], ticktext=[names[k] for k in ("planted", "moved", "noise")], tickfont=dict(color=INK), range=[-0.5, 2.5]),
            shapes=[half],
            annotations=[tag],
        ),
    }  # fmt: skip


def fig_lessons(lessons: dict) -> dict:
    """Worlds of 100 in which each gate beats luck, by the number of planted squeezes it could learn from."""
    names = {
        "told": ("事先知道答案的闸门", GREEN),
        "linear": ("要自己学的线性模型", ORANGE),
        "trees": ("要自己学的树模型", BLUE),
    }
    data = []
    for k, (name, color) in names.items():
        v = lessons["better_than_luck"][k]
        c = lessons["share_caught"][k]
        data.append(
            dict(
                type="scatter", mode="lines+markers", name=name, x=[int(n) for n in v], y=list(v.values()),
                line=dict(color=color, width=2), marker=dict(size=9, color=color, line=dict(width=2, color="#ffffff")),
                hovertext=[f"埋 {n} 次时，{lessons['worlds']} 个假市场里学会 <b>{v[n]}</b> 个<br>准时抓到其中 {100 * c[n]:.0f}%" for n in v],
                hoverinfo="text",
            )
        )  # fmt: skip
    line, note = refline(50, "计划里定的线 50")
    note.update(x=0.01, xanchor="left")
    return {
        "data": data,
        "layout": layout(
            320,
            showlegend=True,
            margin=dict(l=58, r=18, t=52, b=44),
            xaxis=axis("14 年里埋了几次抢现金", showgrid=False, tickvals=[4, 8, 16, 24], range=[2, 26]),
            yaxis=axis("100 个假市场里学会的个数", range=[0, 104]),
            shapes=[line],
            annotations=[note],
        ),
    }  # fmt: skip


# --------------------------------------------------------------------------------- daily series, on calendar days
def on_calendar(s: pd.Series, days: pd.DatetimeIndex, n: int = 2) -> list:
    return [None if pd.isna(v) else round(float(v), n) for v in s.reindex(days)]


def days_out(out: pd.Series, days: pd.DatetimeIndex) -> list[int]:
    """1 on each calendar day the book is in cash: after the close of the alarm, up to the close of the buy-back."""
    flag = pd.Series(0, index=days)
    win = out.index
    for s in sq.spells(out).itertuples():
        back = win[s.off] if s.off >= 0 else win[-1]
        flag[(days > win[s.on]) & (days <= back)] = 1
    return flag.tolist()


def daily(ctx) -> dict:
    """Everything the two day-by-day charts draw, one value per calendar day (a closed day is null): readings, prices,
    what each class added to the mix, and the days each gate was out."""
    win = ctx.win
    days = pd.date_range(win[0], win[-1], freq="D")
    series = {"average": ctx.average, **{k: ctx.five[k] for k in SIGN}}
    series.update({c: ctx.pct[c] for c in sq.INDICATORS})
    level = (1 + ctx.bars.panel["ret"][list(PRICES)].reindex(win)).cumprod()
    level = 100 * level / level.iloc[0]
    each = sc.class_days(ctx)
    part = {k: 100 * each[v].sum(axis=1) for k, v in sq.SLEEVES.items()}
    spells = {}
    for g, o in ctx.gates.items():
        s = sq.spells(o)
        spells[g] = [
            [day(win[a]), day(win[b] if b > 0 else win[-1]), int(k)]
            for a, b, k in zip(s["on"], s["off"], s["sessions"])
        ]
    flags = ctx.lab["d1"]
    return {
        "start": day(days[0]),
        "open": [int(d in win) for d in days],
        "series": {k: on_calendar(v.reindex(win), days) for k, v in series.items()},
        "price": {k: on_calendar(level[k], days) for k in PRICES},
        "part": {k: on_calendar(v, days, 3) for k, v in part.items()},
        "curve": on_calendar(ctx.one["vix_curve"].reindex(win), days, 3),
        "out": {g: days_out(ctx.gates[g].astype(bool), days) for g in GATES},
        "squeeze_days": [day(d) for d in flags[flags].index],
        "names": {"average": "五个信号平均", **SIGN, **WORDS},
        "groups": {
            "all": ["average", *SIGN],
            **{k: [k, *v] for k, v in sq.SIGNS.items()},
        },
        "spells": spells,
        "gates": GATES,
        "classes": {k: [SCOPE[k], CLASS_COLOR[k]] for k in CLASSES},
        "colors": PRICES,
    }


def window_numbers(scopes: dict) -> dict[str, int]:
    """The day-by-day windows are numbered 01, 02, ... through all rules: where each rule's numbers begin."""
    res, n = {}, 1
    for g in GATES:
        res[g], n = n, n + len(scopes["rules"][g]["exits"])
    return {**res, "squeeze": n}


def cases(scopes: dict, looks: dict, squeezes: list) -> dict:
    """The stretches the day-by-day chart can show: every recorded exit of each rule, and the four squeezes. Percentages
    are rounded here as they are printed, so that the viewer and the tables cannot differ in the last digit.
    """
    first = window_numbers(scopes)

    def rounded(v: float, n: int = 1) -> float:
        return float(f"{100 * v:.{n}f}")

    res = {}
    for g in GATES:
        recorded = {a["on"]: a for a in looks["gates"][g]["alarms"]}
        res[g] = [
            {
                "no": f"{first[g] + i:02d}",
                **{k: x[k] for k in ("on", "back", "sessions", "to_low")},
                "kind": KIND[x["kind"]][0],
                "news": NEWS[x["on"]],
                **{k: rounded(x[k]) for k in ("behind", "fell", "rose")},
                "cost": rounded(x["cost"], 2),
                "paid": {k: rounded(v) for k, v in x["paid"].items()},
                "before": {k: rounded(v) for k, v in x["ten_sessions_before"].items()},
                "books": [
                    None if recorded[x["on"]][b] is None else rounded(recorded[x["on"]][b])
                    for b in ("core_after_3x_cost", "trend_after_3x_cost")
                ],
            }
            for i, x in enumerate(scopes["rules"][g]["exits"])
        ]  # fmt: skip
    res["squeeze"] = [
        {
            "no": f"{first['squeeze'] + i:02d}",
            "on": q["first"],
            "back": q["low"],
            "news": SQUEEZE[q["first"]][0],
            "note": SQUEEZE[q["first"]][1],
        }
        for i, q in enumerate(squeezes)
    ]
    return res


# --------------------------------------------------------------------------------- tables: the failure review
def scope_table(scopes: dict) -> str:
    """Seven parts of the mix beside each other, rule by rule."""
    rows = []
    for rule, name in GATES.items():
        m = [scopes["rules"][rule]["mix"][k] for k in SCOPE]
        rows += [
            [f"<b>{name}</b>，真事件以外 {m[0]['exits_outside']} 次", *[""] * len(m)],
            ["<b>平均每次退出</b>", *[f"<b>{pc(c['average_exit_outside'], 2)}</b>" for c in m]],
            ["赚钱的次数", *[str(c["gained_outside"]) for c in m]],
            ["平常年份一年花", *[cost(c["a_year_outside"]) for c in m]],
            ["2008 年秋赔回", *[pc(c["run_2008"]) for c in m]],
            ["2020 年 3 月赔回", *[pc(c["run_2020"]) for c in m]],
            ["隔几年来一次才回本", *[apart(c["pays_with_one_run_every_years"], True) for c in m]],
            ["全部退出加起来", *[pc(c["all_exits"]) for c in m]],
        ]  # fmt: skip
    short = [
        [rows[i][0], *rows[i + 1][1:]]
        for i in range(0, len(rows), len(rows) // len(GATES))
    ]
    return (
        table(["平均每次退出，占整本的百分比，三倍成本", *SCOPE.values()], short, cls="scopes")
        + "\n<details><summary>每条规则的其余各行（点开）</summary>"
        + table(["占整本的百分比，三倍成本", *SCOPE.values()], rows, cls="scopes")
        + "</details>"
    )


def books_table(scopes: dict) -> str:
    """The same cut on the two recorded books, for the pair."""
    rows = []
    for book, name in (("core", "核心底仓，2012 年起"), ("trend", "趋势底仓")):
        m = [scopes["rules"]["pair"][book][k] for k in SCOPE]
        rows += [
            [f"<b>{name}</b>", *[""] * len(m)],
            ["平均每次退出", *[pc(c["average_exit_outside"], 2) for c in m]],
            ["平常年份一年花", *[cost(c["a_year_outside"]) for c in m]],
            ["2020 年 3 月赔回", *[pc(c["run_2020"], 2) for c in m]],
            ["全部退出加起来", *[f"<b>{pc(c['all_exits'], 2)}</b>" for c in m]],
        ]  # fmt: skip
    return table(["VIX 加美元，三倍成本", *SCOPE.values()], rows, cls="scopes")


def loss_shares(scopes: dict) -> dict[str, dict[str, float]]:
    """Share of the mix's loss that each class took in each squeeze."""
    res = {}
    for d, rows in scopes["funds"]["squeezes"].items():
        total = sum(r["lost"] for r in rows.values())
        res[d] = {
            k: sum(rows[t]["lost"] for t in v) / total
            for k, v in sc.SCOPES.items()
            if k != "whole"
        }
    return res


def class_table(scopes: dict) -> str:
    """What each class carries on ordinary days and in a squeeze."""
    s, risk = loss_shares(scopes), scopes["share_of_ordinary_risk"]
    every = scopes["funds"]["everyday"]
    keys = [*CLASSES, "credit_tips"]
    rows = [
        ["平常日子占波动", *[share(risk[k]) for k in keys]],
        ["<b>2008 年秋占亏损</b>", *[f"<b>{share(s['2008-09-02'][k])}</b>" for k in keys]],
        ["<b>2020 年 3 月占亏损</b>", *[f"<b>{share(s['2020-02-26'][k])}</b>" for k in keys]],
        ["2014 年 11 月占亏损（短）", *[share(s["2014-11-26"][k]) for k in keys]],
        ["2018 年 1 月占亏损（短）", *[share(s["2018-01-26"][k]) for k in keys]],
        ["平常一年赚", *[pc(sum(every[t]["earned_a_year"] for t in sc.SCOPES[k])) for k in keys]],
    ]  # fmt: skip
    return table(["替身组合", *[SCOPE[k] for k in keys]], rows, cls="scopes")


def outside(scopes: dict, rule: str) -> list:
    return [x for x in scopes["rules"][rule]["exits"] if not x["known"]]


def timely(scopes: dict, rule: str) -> list:
    return [x for x in scopes["rules"][rule]["exits"] if x["kind"] == "in time"]


def compare_table(scopes: dict) -> str:
    """The pair's timely exits beside the ones outside the known runs."""
    a, b = timely(scopes, "pair"), outside(scopes, "pair")
    med = lambda k: float(np.median([x[k] for x in b]))  # noqa: E731
    mean = lambda k: float(np.mean([x[k] for x in b]))  # noqa: E731
    each = lambda k, f: "、".join(f(x[k]) for x in a)  # noqa: E731
    down = lambda v: f"{-100 * v:.1f}%"  # noqa: E731
    rows = [
        ["报警那天，离近 63 日高点", each("behind", down), f"{down(med('behind'))}（中位数）"],
        ["退出以后又跌", each("fell", down), f"平均 {down(mean('fell'))}，中位数 {down(med('fell'))}"],
        ["过几个交易日见底", each("to_low", str), f"{med('to_low'):.0f}（中位数）"],
        ["闸门在外面几个交易日", each("sessions", str), f"{med('sessions'):.0f}（中位数）"],
        ["从最低点到买回反弹", each("rose", lambda v: f"{100 * v:.1f}%"), f"平均 {100 * mean('rose'):.1f}%"],
        ["<b>这次退出赚或亏</b>", "、".join(f"<b>{pc(x['paid']['whole'])}</b>" for x in a), f"<b>平均 {pc(float(np.mean([x['paid']['whole'] for x in b])), 2)}</b>"],
    ]  # fmt: skip
    return table(["VIX 加美元，整本", f"准时的 {len(a)} 次", f"真事件以外的 {len(b)} 次"], rows, left=3, cls="plain")  # fmt: skip


def cases_table(scopes: dict, looks: dict, rule: str) -> str:
    """Every exit of one rule, with what it did to the mix, to the four funds and to the two recorded books. The first
    column is the number of its day-by-day chart and opens it."""
    recorded = {a["on"]: a for a in looks["gates"][rule]["alarms"]}
    rows, first = [], window_numbers(scopes)[rule]
    for i, x in enumerate(scopes["rules"][rule]["exits"]):
        r = recorded[x["on"]]
        kind = KIND[x["kind"]][0]
        rows.append(
            [
                f'<a href="#n-day_by_day" data-case="{rule}:{i}">[[#day_by_day]]-{first + i:02d}</a>',
                x["on"], NEWS[x["on"]], f"<b>{kind}</b>" if x["kind"] == "in time" else kind, str(x["sessions"]),
                f"{abs(100 * x['behind']):.1f}%", f"{abs(100 * x['fell']):.1f}%", str(x["to_low"]), f"{100 * x['rose']:.1f}%",
                f"<b>{pc(x['paid']['whole'])}</b>", pc(x["paid"]["credit_tips"]),
                "" if r["core_after_3x_cost"] is None else pc(r["core_after_3x_cost"]), pc(r["trend_after_3x_cost"]),
            ]
        )  # fmt: skip
    head = [
        "图", "收盘报警", "当时的新闻", "报警", "在外几天", "离高点", "又跌", "几天见底", "反弹", "整本", "四只基金", "核心底仓", "趋势底仓",
    ]  # fmt: skip
    return table(head, rows, left=4, cls="alarms")


# --------------------------------------------------------------------------------- tables: the rest of the study
def squeeze_tables(squeezes: list, lost: list) -> tuple[str, str]:
    """What happened in each squeeze, and the same loss of the mix split by sleeve."""
    what, split = [], []
    for q, b in zip(squeezes, lost):
        what.append(
            [
                q["first"], SQUEEZE[q["first"]][0], str(q["squeeze_days"]), q["low"], pc(q["fall_pct"] / -100),
                pc(q["dollar_pct"] / 100), f"{q['spread_points']:+.2f}",
                "还没有" if b["core_pct"] is None else pc(b["core_pct"] / 100), pc(b["trend_pct"] / 100),
            ]
        )  # fmt: skip
        split.append(
            [q["first"], *[pc(q["by_sleeve_pct"][s] / 100) for s in CLASSES], pc(q["fall_pct"] / -100)]
        )  # fmt: skip
    return (
        table(["第一天", "发生了什么", "符合定义的天数", "最低收盘", "替身组合", "美元", "Baa 利差（点）", "核心底仓", "趋势底仓"], what, left=2, cls="controls"),
        table(["替身组合的亏损，按资产拆开", *[SCOPE[k] for k in CLASSES], "合计"], split, cls="years"),
    )  # fmt: skip


def gates_table(looks: dict) -> str:
    """The three rules side by side: alarms, squeezes caught, and stepping out of the mix as an insurance."""
    g = [looks["gates"][k] for k in GATES]

    def row(name, f, bold=False):
        return [name, *[f"<b>{f(v)}</b>" if bold else f(v) for v in g]]

    lab = lambda v: v["label"]  # noqa: E731
    mix = lambda v: v["books"]["mix"]  # noqa: E731
    rows = [
        row("报警次数，2008-06 到 2021", lambda v: str(len(v["alarms"]))),
        row("准时 / 迟到 / 误报", lambda v: " / ".join(str(x) for x in lab(v)["alarms"].values()), True),
        row("一年误报几次", lambda v: num(lab(v)["false_a_year"], 1 if lab(v)["false_a_year"] > 1 else 2)),
        row("四次抢现金，准时抓到", lambda v: str(lab(v)["all"]["caught"])),
        row("其中事先不知道的两次，准时抓到", lambda v: str(lab(v)["outside"]["caught"]), True),
        row("从报警到最低收盘，交易日", lambda v: "、".join(str(n) for n in lab(v)["sessions_from_alarm_to_low"])),
        row("一次真事件平均赔回", lambda v: pc(mix(v)["payout"])),
        row("平常年份一年花", lambda v: cost(mix(v)["premium_a_year"]), True),
        row("隔几年来一次才回本", lambda v: apart(mix(v)["break_even_years"]), True),
    ]  # fmt: skip
    return table(["护整本替身组合，三倍成本", *GATES.values()], rows, cls="looks")


def kept_table(split: dict) -> str:
    """The pair's exit of 27 February 2020: the fall it avoided, the rise it missed."""
    names = {"mix": "替身组合", "core": "核心底仓", "trend": "趋势底仓"}
    rows = [
        [names[r["book"]], pc(r["fell"]), pc(r["rose"]), f"<b>{pc(r['kept'])}</b>"]
        for r in split["pair"]
        if r["on"] == "2020-02-27"
    ]
    return table(["2020-02-27 到 04-08，成本以前", "跌到最低点", "买回前反弹", "退出保住"], rows)  # fmt: skip


def year_table(panels: dict) -> str:
    p = panels["P1_by_year"]
    years = sorted(next(iter(p.values()))["alarms"])
    rows = []
    for g in ("vix", "pair", "five"):
        rows.append([f"{GATES[g]}：报警", *[str(p[g]["alarms"][y]) for y in years]])
        out = [f"<span class=q>{100 * p[g]['share_out'][y]:.0f}</span>" for y in years]
        rows.append(["<span class=q>在外面的日子，%</span>", *out])
    return table(["", *years], rows, cls="years")


def dollar_table(panels: dict) -> str:
    p = panels["post_hoc"]["what_the_dollar_removes"]
    k = list(p)
    rows = [
        [
            name,
            f"{p[a]['alarms']:.0f}",
            f"{p[b]['alarms']:.0f}",
            pc(p[b]["alarms"] / p[a]["alarms"] - 1, 0),
            f"{100 * p[a]['share_out']:.1f}% → {100 * p[b]['share_out']:.1f}%",
        ]
        for name, a, b in (
            ("一天倒挂就报警", k[1], k[2]),
            ("连续两天倒挂才报警", k[3], k[4]),
        )
    ]
    return table(["买回规则相同", "只看 VIX 倒挂", "再加美元走强", "变化", "在外面的日子"], rows)  # fmt: skip


def control_table(c: dict) -> str:
    s, v = c["summary"], c["verdicts"]

    def mark(ok: bool) -> str:
        return "通过" if ok else "<b>没过</b>"

    def row(name, line, key, ok):
        t, n = s[f"trees_{key}"], s[f"linear_{key}"]
        return [
            name, line, f"{t['auc_out_mean']:.2f}", f"{t['auc_in_mean']:.2f}", f"{t['better_than_luck']} / {t['worlds']}", mark(ok),
            f"{n['auc_out_mean']:.2f}，{n['better_than_luck']} / {n['worlds']}",
        ]  # fmt: skip

    lk = c["leaks"]
    rows = [
        [
            "有没有偷看", "必须为零", "", "",
            f"最大差 {lk['largest_difference']:.0f}，{lk['labels_into_a_scored_block']} 个标签越界", mark(v["leaks"]), "",
        ],
        row("纯随机的输入", "AUC 0.45 到 0.55", "noise", v["noise"]),
        row("抢现金挪到随机日期", "AUC 0.45 到 0.55，最多 15 个", "moved", v["moved_auc"] and v["moved_hits"]),
        row("埋进一条规律", "至少 50 个", "planted", v["planted"]),
    ]  # fmt: skip
    head = ["假市场", "计划里的线", "样本外 AUC", "样本内 AUC", "赢过运气的个数", "树模型", "线性模型：AUC，个数"]  # fmt: skip
    return table(head, rows, left=2, cls="controls")


def recorded_table(r: dict) -> str:
    rows = [
        [
            BOOK[k], num(s["sharpe"]), pc(s["cagr"]), num(100 * s["vol"], 1) + "%",
            f"{pc(s['max_drawdown'])}（{pd.Timestamp(s['max_drawdown_on']):%Y-%m}）", num(s["calmar"]), num(s["spy_beta"]),
            num(s["skew_monthly"]),
        ]
        for k, s in r["recorded"].items()
    ]  # fmt: skip
    head = ["按记录的原样", "夏普", "年化增长", "波动", "最大回撤", "卡玛", "对 SPY 的 beta", "月度偏度"]  # fmt: skip
    return table(head, rows)


def scale_table(res: dict, scale: str) -> str:
    rows = [
        [
            BOOK[k], f"×{s['k']:.2f}", pc(s["excess_a_year"]), num(100 * s["vol"], 1) + "%", pc(s["max_drawdown"]), num(s["calmar"]),
            pc(s["worst_day"]),
        ]
        for k, s in res[scale].items()
    ]  # fmt: skip
    return table(["", "放大倍数", "一年超过现金", "波动", "最大回撤", "卡玛", "最差一天"], rows)  # fmt: skip


def legs_table(r: dict) -> str:
    names = [k for k in r["recorded"] if k != "SPY"]
    rows = [
        [f"{g['peak']} 到 {g['trough']}", pc(g["SPY"]), *[pc(g[k]) for k in names]]
        for g in r["crash_legs"]
    ]
    return table(["SPY 跌 10% 以上的几段，按原样", "SPY", *[BOOK[k] for k in names]], rows)  # fmt: skip


def redundancy_table(panels: dict) -> str:
    other = {
        "VIX curve alone (IDEA-089)": "只看 VIX（IDEA-089）",
        "VIX above 30": "VIX 高于 30",
        "vol_spike": "波动突升",
        "real-yield gate (IDEA-092)": "实际利率闸门（IDEA-092）",
        "more than half of the trend gates shut": "一半以上的趋势闸门关着",
        "five signs": "五个信号",
    }
    rows = [
        [
            GATES[r["gate"]], other[r["other"]], share(r["other_on"]), share(r["other_on_while_gate_is_out"]),
            share(r["gate_out_while_other_is_on"]), num(r["correlation"]),
        ]
        for r in panels["P8_redundancy"]
    ]  # fmt: skip
    head = ["闸门", "另一个状态", "它平时亮着", "闸门在外面时它也亮", "它亮着时闸门在外面", "相关系数"]  # fmt: skip
    return table(head, rows, left=2, cls="controls")


# --------------------------------------------------------------------------------- the numbers in the text
def extra(panels: dict) -> dict:
    """The five signs' chance to pass if the gate fires as seldom as it did (post hoc, plan §6 does not limit alarms)."""
    from math import exp

    five = panels["P1_by_year"]["five"]["alarms"]
    rate = sum(five.values()) / 13.57
    unseen = rate * 3.75

    def two_hits(part: float) -> float:
        m = unseen * part
        return 1 - exp(-m) * (1 + m)

    return {
        "alarms_expected_in_the_unseen_years": round(unseen, 2),
        "all_alarms_right": round(two_hits(1.0), 2),
        "half_of_them_right": round(two_hits(0.5), 2),
    }


def quiet_years(panels: dict, gate: str) -> tuple[int, int]:
    """Alarms in calendar years that had no squeeze, and all alarms. Yearly counts only; nothing is matched by day."""
    had = {q["first"][:4] for q in panels["P4_squeezes"]}
    a = panels["P1_by_year"][gate]["alarms"]
    return sum(v for y, v in a.items() if y not in had), sum(a.values())


def quiet_funds(panels: dict) -> dict[str, str]:
    """How much of the loss in the two real runs came from the sleeves that are calm on ordinary days."""
    mix = {q["first"][:4]: q for q in panels["P4_squeezes"]}
    book = {q["first"][:4]: q for q in panels["post_hoc"]["trend_book_by_sleeve"]}
    both = ("inflation", "credit")
    run = book["2020"]
    gates = panels["post_hoc"]["trend_gates_march_2020"]
    return {
        "credit_2008": f"{-100 * mix['2008']['by_sleeve_pct']['credit'] / mix['2008']['fall_pct']:.0f}%",
        "credit_2020": f"{-100 * mix['2020']['by_sleeve_pct']['credit'] / mix['2020']['fall_pct']:.0f}%",
        "quiet_held": f"{sum(run['held_pct'][s] for s in both):.0f}%",
        "quiet_lost": f"{100 * sum(run['lost_pct'][s] for s in both) / run['book_pct']:.0f}%",
        "tip_gate": f"{gates['TIP']['gate_at_decision']:.2f}",
        "lqd_gate": f"{gates['LQD']['gate_at_decision']:.2f}",
        "tip_late": f"{-gates['TIP']['fallen_by_then_pct']:.0f}%",
        "lqd_late": f"{-gates['LQD']['fallen_by_then_pct']:.0f}%",
    }


def review(scopes: dict) -> dict[str, str]:
    """The numbers of the failure review: the scopes, the four funds, and the exits one by one."""
    cells = [scopes["rules"][g]["mix"][k] for g in GATES for k in SCOPE]
    once = [scopes["rules"][g]["mix_after_plain_cost"][k] for g in GATES for k in SCOPE]
    res = {
        "cells": str(len(cells)),
        "cells_lose": str(sum(c["average_exit_outside"] < 0 for c in cells)),
        "cells_lose_1x": str(sum(c["average_exit_outside"] < 0 for c in once)),
    }
    risk, s = scopes["share_of_ordinary_risk"], loss_shares(scopes)
    run08, run20 = scopes["funds"]["squeezes"]["2008-09-02"], scopes["funds"]["squeezes"]["2020-02-26"]  # fmt: skip
    times = {t: [-r[t]["fell"] / r[t]["volatility"] for r in (run08, run20)] for t in run08}  # fmt: skip
    span = lambda names: [v for t in names for v in times[t]]  # noqa: E731
    credit, stocks = span(sq.SLEEVES["credit"]), span(sq.SLEEVES["stocks"])
    res |= {
        "credit_risk": share(risk["credit"]),
        "tip_risk": share(risk["inflation"]),
        "four_risk": share(risk["credit_tips"]),
        "tip_2008": share(s["2008-09-02"]["inflation"]),
        "tip_2020": share(s["2020-02-26"]["inflation"]),
        "four_2014": share(s["2014-11-26"]["credit_tips"]),
        "four_2018": share(s["2018-01-26"]["credit_tips"]),
        "credit_times": f"{num(min(credit), 1)} 到 {num(max(credit), 1)}",
        "stock_times": f"{num(min(stocks), 1)} 到 {num(max(stocks), 1)}",
        "tip_times": " 和 ".join(num(v, 1) for v in times["TIP"]),
        "emb_vol": f"{100 * run08['EMB']['volatility']:.1f}%",
        "spy_vol": f"{100 * run08['SPY']['volatility']:.0f}%",
        "emb_fell": f"{-100 * run08['EMB']['fell']:.0f}%",
        "spy_fell": f"{-100 * run08['SPY']['fell']:.0f}%",
        "emb_money": f"{run08['EMB']['weight'] / run08['SPY']['weight']:.0f}",
    }
    for g in GATES:
        m = scopes["rules"][g]["mix"]
        for k, c in (("whole", m["whole"]), ("four", m["credit_tips"])):
            res |= {
                f"{g}_{k}_exit": pc(c["average_exit_outside"], 2),
                f"{g}_{k}_gained": str(c["gained_outside"]),
                f"{g}_{k}_year": cost(c["a_year_outside"]),
                f"{g}_{k}_even": apart(c["pays_with_one_run_every_years"]),
                f"{g}_{k}_all": pc(c["all_exits"]),
            }
        res[f"{g}_treasuries_all"] = pc(m["treasuries"]["all_exits"])
    every = scopes["funds"]["everyday"]
    earns = {k: sum(every[t]["earned_a_year"] for t in sq.SLEEVES[k]) for k in CLASSES}
    rest = earns["stocks"] + earns["treasuries"] + earns["commodities"]
    assert rest < earns["credit"] + earns["inflation"]  # the text says so
    pair = scopes["rules"]["pair"]["mix"]
    res |= {
        "credit_earns": pc(earns["credit"]).lstrip("+"),
        "tip_earns": pc(earns["inflation"]).lstrip("+"),
        "rest_earns": pc(rest).lstrip("+"),
        "com_earns": pc(earns["commodities"]).lstrip("+"),
        "com_gained": str(pair["commodities"]["gained_outside"]),
        "pair_four_lost": cost(pair["credit_tips"]["average_exit_outside"]),
        "four_paid_2008": share(
            pair["credit_tips"]["run_2008"] / pair["whole"]["run_2008"]
        ),
        "four_paid_2020": share(
            pair["credit_tips"]["run_2020"] / pair["whole"]["run_2020"]
        ),
    }
    # what Treasuries earned the mix while the pair was out: the payoff turned round, its cost taken out again
    once_, thrice = (
        scopes["rules"]["pair"][b]["treasuries"]
        for b in ("mix_after_plain_cost", "mix")
    )
    free = lambda k: -(1.5 * once_[k] - 0.5 * thrice[k])  # noqa: E731
    res |= {
        "bonds_outside": pc(free("average_exit_outside")).lstrip("+"),
        "bonds_2008": pc(free("run_2008")).lstrip("+"),
        "bonds_2020": pc(free("run_2020")).lstrip("+"),
    }
    for b in ("core", "trend"):
        c = scopes["rules"]["pair"][b]["credit_tips"]
        res[f"{b}_four_all"] = pc(c["all_exits"], 2)
    out, hit = outside(scopes, "pair"), timely(scopes, "pair")
    med = lambda k: float(np.median([x[k] for x in out]))  # noqa: E731
    mean = lambda k: float(np.mean([x[k] for x in out]))  # noqa: E731
    best = [-x["fell"] - x["cost"] for x in out]  # bought back at the very low
    res |= {
        "false_low": f"{med('to_low'):.0f}",
        "false_out": f"{med('sessions'):.0f}",
        "false_behind": f"{-100 * med('behind'):.1f}%",
        "false_fell": f"{-100 * mean('fell'):.1f}%",
        "false_rose": f"{100 * mean('rose'):.1f}%",
        "false_cost": f"{100 * mean('cost'):.2f}%",
        "false_quick": str(sum(x["to_low"] <= 2 for x in out)),
        "false_never": str(sum(x["to_low"] == 0 for x in out)),
        "best_mean": pc(float(np.mean(best)), 2).lstrip("+"),
        "best_gained": str(sum(v > 0 for v in best)),
        "hit_fell": f"{-100 * max(x['fell'] for x in hit):.0f}% 到 {-100 * min(x['fell'] for x in hit):.0f}%",
        "hit_low": f"{min(x['to_low'] for x in hit)} 到 {max(x['to_low'] for x in hit)}",
        "hit_credit": "、".join(f"{x['readings']['credit']:.2f}" for x in hit),
        "euro_down": str(sum(x["ten_sessions_before"]["euro"] < 0 for x in out)),
        "havens_down": str(sum(x["ten_sessions_before"]["gold"] < 0 and x["ten_sessions_before"]["yen"] < 0 for x in out)),
        "hit_havens_down": str(sum(x["ten_sessions_before"]["gold"] < 0 and x["ten_sessions_before"]["yen"] < 0 for x in hit)),
    }  # fmt: skip
    vix = {x["on"]: x["readings"]["credit"] for x in scopes["rules"]["vix"]["exits"]}
    res["vix_credit"] = "、".join(f"{vix[d]:.2f}" for d in ("2008-07-07", "2010-05-10", "2015-08-24"))  # fmt: skip
    assert sorted(d for v in ORIGIN.values() for d in v) == [x["on"] for x in out]
    res |= {f"from_{k}": str(len(v)) for k, v in ORIGIN.items()}
    return res


def march_2020(ctx) -> dict[str, str]:
    """The mix after the pair's exit of 27 February 2020: up in the first week, then down."""
    r = sc.class_days(ctx).sum(axis=1)
    r = r[r.index > "2020-02-27"].iloc[:29]
    path = (1 + r).cumprod() - 1
    low = int(np.argmin(path.to_numpy()))
    return {
        "week_one": f"{100 * path.iloc[4]:.0f}%",
        "low_20": f"{-100 * path.iloc[low]:.0f}%",
        "low_20_on": str(low + 1),
    }


def paid(looks: dict, split: dict) -> dict[str, str]:
    """What the two looks found, as the text quotes it."""
    g = looks["gates"]
    res = {}
    for k in GATES:
        a, m, d = g[k]["label"]["alarms"], g[k]["books"]["mix"], g[k]["day_by_day"]
        res |= {
            f"{k}_in_time": str(a["in time"]),
            f"{k}_late": str(a["late"]),
            f"{k}_false": str(a["false"]),
            f"{k}_all_alarms": str(len(g[k]["alarms"])),
            f"{k}_false_year": num(g[k]["label"]["false_a_year"], 1),
            f"{k}_outside": str(m["alarms_outside"]),
            f"{k}_run": pc(m["payout"]).lstrip("+"),
            f"{k}_out_bp": num(d["bp_a_day_out"], 1),
            f"{k}_in_bp": num(d["bp_a_day_in"], 1),
        }  # fmt: skip
        if "recorded" in g[k]:
            r = g[k]["recorded"]
            res |= {f"{k}_t": num(r["t"]), f"{k}_p": num(r["p_value"]), f"{k}_row": str(r["ledger_id"]), f"{k}_slope": num(1e4 * r["slope"], 1)}  # fmt: skip
    plain = g["pair"]["books_after_plain_cost"]["mix"]
    res["pair_year_1x"] = cost(plain["premium_a_year"], 1)
    res["pair_even_1x"] = apart(plain["break_even_years"])
    res["five_luck"] = f"{1 / g['five']['label']['all']['p']:.0f}"
    core = next(r for r in split["pair"] if r["on"] == "2020-02-27" and r["book"] == "core")  # fmt: skip
    res |= {f"core_{k}": pc(abs(core[k])).lstrip("+") for k in ("fell", "rose", "kept")}
    return res


def facts(results: dict, panels: dict, controls: dict, lessons: dict) -> dict:
    """Every other number the page's text uses, as printed."""
    pw = results["power_measured"]["numbers"]
    post = panels["post_hoc"]
    drop = post["what_the_dollar_removes"]
    k = list(drop)
    acc = post["how_long_accidents_last"]
    x = extra(panels)
    inv = panels["dollar_when_inverted"]
    c = controls["summary"]
    learned = lessons["better_than_luck"]["trees"]
    fair = read("data/controls_fairness.json")
    quiet = {g: quiet_years(panels, g) for g in ("vix", "pair", "five")}
    return {
        **quiet_funds(panels),
        "pair_quiet": str(quiet["pair"][0]),
        "vix_quiet": str(quiet["vix"][0]),
        "told_control": str(fair["told_gate_beats_luck_on_the_control_worlds"]),
        "trees_4": str(learned["4"]),
        "trees_8": str(learned["8"]),
        "trees_16": str(learned["16"]),
        "n_seen": str(results["episode_counts"]["numbers"]["D1_2008_2021"]),
        "n_unseen": str(results["episode_counts"]["numbers"]["D1_2022_2025"]),
        "n_older": str(results["episode_counts"]["numbers"]["D1_1993_2007_older_label"]),
        "d2_seen": str(results["episode_counts"]["numbers"]["D2_2008_2021"]),
        "p_seen": share(results["more_than_bad_luck"]["numbers"]["chance_of_at_least_the_seen_count"]),
        "pass_pair": share(pw["pass_2022_2025_pair"]),
        "pass_five": share(pw["pass_2022_2025_five"]),
        "five_all": share(x["all_alarms_right"]),
        "five_half": share(x["half_of_them_right"]),
        "five_expected": num(x["alarms_expected_in_the_unseen_years"], 1),
        "luck_pair": share(pw["luck_rate_pair"]),
        "alone_1": f"{drop[k[1]]['alarms']:.0f}",
        "pair_1": f"{drop[k[2]]['alarms']:.0f}",
        "strong_inverted": share(inv["dollar_top_fifth_when_inverted"]),
        "strong_else": share(inv["dollar_top_fifth_otherwise"]),
        "acc_short": share(acc["share_with_1_or_2_days"]),
        "acc_long": share(acc["share_of_14_year_histories_with_one_of_9_or_more"]),
        "noise_in": num(c["trees_noise"]["auc_in_mean"]),
        "noise_out": num(c["trees_noise"]["auc_out_mean"]),
        "planted_hits": str(c["trees_planted"]["better_than_luck"]),
        "moved_hits": str(c["trees_moved"]["better_than_luck"]),
    }  # fmt: skip


def read(name: str):
    return json.loads((HERE / name).read_text())


def numbered(
    page: str, fixed: dict[str, int] | None = None
) -> tuple[str, dict[str, int]]:
    """Number the sections, the charts and the tables in the order of the page, write the contents box, and turn the
    marks of the template into links. [[图 key|name]] and [[表 key|name]] stand above a chart or a table, [[key]] points
    to it from the text, [[#key]] is its bare number. ``fixed`` gives a chart a number of its own; the next one counts on
    from there.
    """
    count, numbers, rows = {"图": 0, "表": 0}, {}, [["开头", "top", []]]

    def mark(m: re.Match) -> str:
        if m["title"]:
            rows.append([f"{len(rows)}. {m['title']}", f"s{len(rows)}", []])
            return f'<h2 id="{rows[-1][1]}">{rows[-1][0]}</h2>'
        key, kind = m["key"], m["kind"]
        assert key not in numbers, key
        count[kind] = (fixed or {}).get(key, count[kind] + 1)
        numbers[key] = (kind, count[kind])
        rows[-1][2].append(key)
        return f'<p class="num" id="n-{key}"><b>{kind} {count[kind]}</b>{m["name"]}</p>'

    page = re.sub(
        r"<h2>(?P<title>.*?)</h2>|\[\[(?P<kind>[图表]) (?P<key>\w+)\|(?P<name>.*?)\]\]",
        mark,
        page,
    )
    link = (
        lambda k: f'<a href="#n-{k}">{numbers[k][0]} {numbers[k][1]}</a>'
    )  # noqa: E731
    toc = "".join(
        f'<div><a href="#{i}">{name}</a>{"　" if keys else ""}<span>{"、".join(link(k) for k in keys)}</span></div>'
        for name, i, keys in rows
    )
    page = page.replace("{{TOC}}", f'<nav class="toc"><b>目录，图和表都有编号</b>{toc}</nav>')
    page = re.sub(r"\[\[#(\w+)\]\]", lambda m: str(numbers[m[1]][1]), page)
    page = re.sub(r"\[\[(\w+)\]\]", lambda m: link(m[1]), page)
    assert "[[" not in page
    return page, {k: n for k, (_, n) in numbers.items()}


def build() -> None:
    from plotly.offline import get_plotlyjs

    ctx = ck.build_context()
    panels, controls = read("data/panels.json"), read("data/controls.json")
    results = {r["check"]: r for r in read("eda_results.json")}
    worlds = pd.read_csv(HERE / "data" / "controls_worlds.csv")
    lessons = read("data/controls_lessons.json")
    looks, split, scopes = read("data/looks.json"), read("data/looks_split.json"), read("data/scopes.json")  # fmt: skip
    squeezes = panels["P4_squeezes"]
    res, curves = baseline(ctx)
    (HERE / "data" / "baseline.json").write_text(json.dumps(res, indent=1) + "\n")
    figs = {
        "why": fig_why(scopes["funds"]["squeezes"]),
        "strip": fig_strip(scopes),
        "counts": fig_counts(results),
        "power": fig_power(results["power_measured"]["numbers"]),
        "worlds": fig_worlds(worlds),
        "lessons": fig_lessons(lessons),
    }
    choices = {
        "alarms": {k: fig_alarms(scopes, k) for k in SCOPE},
        "paths": {g: fig_paths(scopes, g) for g in GATES},
    }
    sets = {}
    for w in res:
        for scale in ("vol10", "dd10"):
            sets[f"{scale}|{w}"] = {
                "figure": fig_curves(curves[w][scale], res[w], scale),
                "table": scale_table(res[w], scale),
            }
    r05, r12 = res["since 2005"], res["since 2012"]
    what, sleeves = squeeze_tables(squeezes, panels["post_hoc"]["what_the_books_lost"])
    fill = {
        **facts(results, panels, controls, lessons),
        **paid(looks, split),
        **review(scopes),
        **march_2020(ctx),
        "SCOPE_TABLE": scope_table(scopes),
        "BOOKS_TABLE": books_table(scopes),
        "CLASS_TABLE": class_table(scopes),
        "COMPARE_TABLE": compare_table(scopes),
        "CASES_PAIR": cases_table(scopes, looks, "pair"),
        "CASES_FIVE": cases_table(scopes, looks, "five"),
        "CASES_VIX": cases_table(scopes, looks, "vix"),
        "GATES_TABLE": gates_table(looks),
        "KEPT_TABLE": kept_table(split),
        "SQUEEZE_TABLE": what,
        "SLEEVE_TABLE": sleeves,
        "YEAR_TABLE": year_table(panels),
        "DOLLAR_TABLE": dollar_table(panels),
        "CONTROL_TABLE": control_table(controls),
        "REDUNDANCY_TABLE": redundancy_table(panels),
        "RECORDED_05": recorded_table(r05),
        "RECORDED_12": recorded_table(r12),
        "LEGS_TABLE": legs_table(r05),
        "window_05": f"{r05['window'][0]} 到 {r05['window'][1]}",
        "window_12": f"{r12['window'][0]} 到 {r12['window'][1]}",
        "CSS": (OUT / "page.css").read_text(),
        "JS": (OUT / "page.js").read_text(),
        "FIGS": dump(figs),
        "CHOICES": dump(choices),
        "CURVES": dump(sets),
        "DAYS": dump(daily(ctx)),
        "CASES": dump(cases(scopes, looks, squeezes)),
        "PLOTLY": base64.b64encode(gzip.compress(get_plotlyjs().encode(), 9, mtime=0)).decode(),
    }  # fmt: skip
    template = (OUT / "template.html").read_text()
    used = set(re.findall(r"{{(\w+)}}", template)) - {
        "TOC",
        "VIEW",
        "CHART_12",
        "CHART_05",
    }
    assert used <= set(fill), used - set(fill)
    print("not used by the template:", sorted(set(fill) - used))
    body, script = template.split("<script>")
    body = re.sub(r"{{(\w+)}}", lambda m: fill.get(m[1], m[0]), body)
    body, numbers = numbered(body)
    # every chart and table has its number; the small table under the day-by-day chart belongs to that chart, the
    # folded rows of the scope table to the table above them; the books at 10% volatility are book_chart's, filled in below
    assert (
        len(re.findall(r'class="plot"|<table|id="\w+-table"', body)) == len(numbers) + 1
    )
    fill["VIEW"] = str(numbers["day_by_day"])
    for w, key, since in (
        ("since 2012", "CHART_12", "2012 年 3 月起"),
        ("since 2005", "CHART_05", "2005 年 9 月起"),
    ):
        label = f"图 {numbers['vol10']}（{since}）"
        chart = book_curves(curves[w]["vol10"], ctx.bars.cash, key.lower(), label)
        body = body.replace("{{" + key + "}}", chart)
    page = body + "<script>" + re.sub(r"{{(\w+)}}", lambda m: fill[m[1]], script)
    (OUT / "2026-12-14_IDEA-093_抢美元信号转现金_数据探索.html").write_text(page)
    print(
        "report/2026-12-14_IDEA-093_抢美元信号转现金_数据探索.html",
        f"{(OUT / '2026-12-14_IDEA-093_抢美元信号转现金_数据探索.html').stat().st_size / 1024:,.0f} KB",
    )
    print(json.dumps({k: v for k, v in fill.items() if k.islower()}, indent=1, ensure_ascii=False))  # fmt: skip


if __name__ == "__main__":
    build()

# 2026-12-13: builds the owner's Chinese page of this sandbox. It reads what sandbox.py saved and runs no variant.
"""The page of the VIX hedge sandbox: template.html + numbers from results.json, drawn with Plotly.

    PYTHONPATH=. python knowledge/studies/2026-12-13_vix_hedge_sandbox/page.py      # after ``sandbox.py run``

The page goes to the git-ignored LOCAL folder (index.html, about 3 MB). Every number in the text comes from results.json
or the local file through a ``{{name}}`` in page/template.html; a name without a value, or a value without a name, stops
the build. Charts and tables are numbered in page order. Episode charts use the repo's fixed format (event_study).
"""

from __future__ import annotations

import base64
import gzip
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from alpha_research.backtests.reporting.event_study.book import Book, Window
from alpha_research.backtests.reporting.event_study.panels import (
    Line,
    Mark,
    Panel,
    Phase,
    Study,
)
from alpha_research.backtests.reporting.event_study.render import figure

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("vix_hedge_sandbox", HERE / "sandbox.py")
sandbox = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = sandbox
spec.loader.exec_module(sandbox)
LOCAL, EVENT, VIX_FROM = sandbox.LOCAL, sandbox.EVENT, sandbox.VIX_FROM

INK, GREY, PALE = "#191919", "#666666", "#e7e7e7"
BLUE, ORANGE, AQUA, VIOLET, STONE = (
    "#257de0",
    "#f47230",
    "#00b894",
    "#6a4ce2",
    "#8c8c8c",
)
FONT = 'system-ui,-apple-system,"PingFang SC","Microsoft YaHei",sans-serif'

# id in results.json -> (Chinese name, what it does: sells, buys VIX, or both)
WAYS = {
    "A1 full": ("全部卖出", "sell"),
    "A2 half": ("减一半", "sell"),
    "A3 two steps, 5 sessions": ("分两步减：5 天后还在报警，再减一半", "sell"),
    "A4 two steps, ratio 1.10": ("分两步减：倒挂到 1.10，再减一半", "sell"),
    "B2 half, VIXY 2%, all clear": ("减一半，再拿 2% 买 VIXY", "both"),
    "C keep all, VIXY 1%, all clear": ("不减仓，1% 买 VIXY", "buy"),
    "C keep all, VIXY 2%, all clear": ("不减仓，2% 买 VIXY", "buy"),
    "C keep all, VIXY 5%, all clear": ("不减仓，5% 买 VIXY", "buy"),
    "C keep all, VIXY 2%, 5 sessions": ("不减仓，2% 买 VIXY，只拿 5 天", "buy"),
    "C keep all, VIXY 2%, 10 sessions": ("不减仓，2% 买 VIXY，只拿 10 天", "buy"),
    "I keep all, VIXM 2%, all clear": ("不减仓，2% 买 VIXM", "buy"),
    "I keep all, futures 2%, all clear": ("不减仓，2% 直接用 VIX 期货", "buy"),
    "B3 half, all freed into VIXY": ("减一半，腾出的钱全买 VIXY", "both"),
    "B3 full, all freed into VIXY": ("全部卖出，钱全买 VIXY", "both"),
    "L8 sell half once the ratio reaches 1.10": ("倒挂到 1.10 才减一半 *", "sell"),
    "L3 VIXY once the ratio reaches 1.10": ("倒挂到 1.10 才买 2% VIXY *", "buy"),
}
A1, A2, A3, A4, B2, C1, C2, C5, C2_5, C2_10, VIXM, FUT, B3H, B3F, L8, L3 = WAYS
HUE = {"sell": BLUE, "buy": ORANGE, "both": AQUA}
# what each alarm was about: IDEA-089's own list (panels.json, P4), put into Chinese
STORY = {
    "2008-01-08": "衰退担心、次贷亏损",
    "2008-01-18": "1 月股灾，美联储紧急降息",
    "2008-03-04": "贝尔斯登",
    "2008-07-07": "房利美、房地美",
    "2008-09-15": "雷曼",
    "2009-02-03": "担心银行国有化，股市见底前",
    "2009-11-03": "说不清",
    "2010-01-26": "说不清（沃尔克规则、希腊苗头）",
    "2010-02-08": "希腊债务",
    "2010-05-10": "闪崩、希腊救助",
    "2011-03-17": "福岛",
    "2011-07-29": "美国债务上限和降级、欧债",
    "2011-09-23": "欧债",
    "2011-10-21": "欧债",
    "2013-10-09": "美国政府停摆、债务上限",
    "2014-01-28": "新兴市场货币下跌",
    "2014-08-04": "说不清",
    "2014-10-13": "增长担心、美债闪涨",
    "2015-01-16": "瑞郎脱钩",
    "2015-07-10": "希腊公投、A 股下跌",
    "2015-08-24": "人民币贬值、8 月 24 日大跌",
    "2015-09-30": "中国和商品需求担心",
    "2016-01-11": "中国、油价下跌",
    "2016-06-28": "英国脱欧公投",
    "2016-11-04": "2016 年美国大选",
    "2017-04-17": "法国大选",
    "2018-02-06": "做空波动率的基金爆仓",
    "2018-03-26": "美国对华关税",
    "2018-10-12": "2018 年四季度下跌",
    "2018-12-10": "2018 年 12 月下跌",
    "2019-05-09": "美国对华关税",
    "2019-08-07": "关税、人民币破 7",
    "2020-02-26": "新冠，抢现金",
    "2020-10-28": "第二波疫情、美国大选",
}
KIND = {"timely": "及时", "late": "晚", "false": "误报"}
WEEK = "一二三四五六日"


# ------------------------------------------------------------------------------------------------ words for numbers
def minus(text: str) -> str:
    return text.replace("-", "−")


def pc(x: Optional[float], n: int = 2, sign: bool = True) -> str:
    """0.0123 -> +1.23%"""
    if x is None or pd.isna(x):
        return "–"
    sign = sign and round(x * 100, n) != 0
    return (
        minus(f"{x * 100 + 0.0:{'+' if sign else ''}.{n}f}%")
        .replace("−0.00%", "0.00%")
        .replace("−0.0%", "0.0%")
    )


def num(x: Optional[float], n: int = 2, sign: bool = False) -> str:
    if x is None or pd.isna(x):
        return "–"
    return minus(f"{x:{'+' if sign else ''},.{n}f}")


def table(
    head: Sequence[str], rows: Sequence[Sequence[str]], words: int = 1, cls: str = ""
) -> str:
    """The first ``words`` columns are text, the rest numbers."""

    def row(cells: Sequence[str], tag: str) -> str:
        out = []
        for i, c in enumerate(cells):
            kind = ' class="n"' if i >= words else ""
            out.append(f"<{tag}{kind}>{c}</{tag}>")
        return f"<tr>{''.join(out)}</tr>"

    body = "".join(row(r, "td") for r in rows)
    return f'<div class="scroll"><table class="{cls}"><thead>{row(head, "th")}</thead><tbody>{body}</tbody></table></div>'


# ------------------------------------------------------------------------------------------------ charts
def layout(height: int, x: str = "", y: str = "", **more) -> Dict:
    axis = {
        "gridcolor": PALE,
        "zeroline": False,
        "automargin": True,
        "fixedrange": True,
        "tickfont": {"color": GREY, "size": 12},
    }
    title = {"font": {"size": 12, "color": GREY}}
    out = {
        "height": height,
        "margin": {"l": 10, "r": 14, "t": 34, "b": 54 if x else 30},
        "font": {"family": FONT, "size": 13, "color": INK},
        "paper_bgcolor": "#fff",
        "plot_bgcolor": "#fff",
        "hoverlabel": {"bgcolor": "#fff", "bordercolor": PALE, "font": {"color": INK}},
        "legend": {"orientation": "h", "x": 0, "y": 1.02, "yanchor": "bottom"},
        "xaxis": {**axis, "title": {**title, "text": x}},
        "yaxis": {**axis, "title": {**title, "text": y}},
    }
    for k, v in more.items():
        out[k] = {**out[k], **v} if isinstance(v, dict) and k in out else v
    return out


def wrap(text: str, n: int = 12) -> str:
    """Break a long row name after a comma or colon so that it fits a phone."""
    if len(text) <= n:
        return text
    at = [m.end() for m in re.finditer("[，：]", text)]
    if not at:
        return text
    cut = min(at, key=lambda k: abs(k - len(text) / 2))
    return text[:cut] + "<br>" + text[cut:]


def rows_chart(names: List[str], traces: List[Dict], right: List[str], x: str) -> Dict:
    """Horizontal bars, first row on top, with the numbers in a column on the right."""
    labels = [wrap(n) for n in names]
    notes = [
        {
            "x": 1,
            "xref": "paper",
            "xanchor": "left",
            "y": label,
            "yref": "y",
            "text": text,
            "showarrow": False,
            "font": {"size": 12, "color": INK},
            "xshift": 6,
        }
        for label, text in zip(labels, right)
    ]
    zero = {
        "type": "line",
        "x0": 0,
        "x1": 0,
        "yref": "paper",
        "y0": 0,
        "y1": 1,
        "line": {"color": INK, "width": 1},
    }
    for t in traces:
        t["y"] = [labels[i] for i in t["y"]]
    return {
        "data": traces,
        "layout": layout(
            90 + 40 * len(names),
            x,
            annotations=notes,
            shapes=[zero],
            bargap=0.35,
            margin={"r": 14 + 7.4 * max(map(len, right))},
            yaxis={
                "autorange": "reversed",
                "categoryorder": "array",
                "categoryarray": labels,
                "showgrid": False,
                "ticklabelstandoff": 8,
                "tickfont": {"size": 12, "color": INK},
            },
        ),
    }


def by_way(ids: Sequence[str]) -> Dict[str, List[int]]:
    """Positions of the rows that sell, buy, or do both, for one legend entry each."""
    out: Dict[str, List[int]] = {}
    for i, k in enumerate(ids):
        out.setdefault(WAYS[k][1], []).append(i)
    return out


WAY_NAME = {"sell": "减仓", "buy": "买 VIX", "both": "两样都做"}
SHORT = [A1, A2, A4, B2, C2, C5, VIXM, L8, L3]


def chart_cost(R: Dict) -> Dict:
    v = [R["variants"][k] for k in SHORT]
    traces = [
        {
            "type": "bar",
            "orientation": "h",
            "name": WAY_NAME[way],
            "y": at,
            "x": [100 * v[i]["mean_without_event"] for i in at],
            "error_x": {
                "type": "data",
                "array": [100 * v[i]["se_without_event"] for i in at],
                "color": GREY,
                "thickness": 1.2,
                "width": 4,
            },
            "marker": {"color": HUE[way]},
            "hovertemplate": "%{y}<br>平均 %{x:+.2f}%，误差 ±%{error_x.array:.2f}<extra></extra>",
        }
        for way, at in by_way(SHORT).items()
    ]
    right = [pc(x["mean_without_event"]) for x in v]
    return rows_chart(
        [WAYS[k][0] for k in SHORT],
        traces,
        right,
        "平常一次报警的平均盈亏，四只基金市值的 %",
    )


def chart_event(R: Dict) -> Dict:
    v = [R["variants"][k] for k in SHORT]
    traces = [
        {
            "type": "bar",
            "orientation": "h",
            "name": WAY_NAME[way],
            "y": at,
            "x": [100 * v[i]["event"] for i in at],
            "marker": {"color": HUE[way]},
            "hovertemplate": "%{y}<br>到解除 %{x:+.2f}%<extra></extra>",
        }
        for way, at in by_way(SHORT).items()
    ]
    traces.append(
        {
            "type": "scatter",
            "mode": "markers",
            "name": "最低点那天",
            "y": list(range(len(v))),
            "x": [100 * x["event_at_the_low"] for x in v],
            "marker": {
                "color": "#fff",
                "size": 10,
                "line": {"color": INK, "width": 2},
            },
            "hovertemplate": "%{y}<br>最低点那天 %{x:+.2f}%<extra></extra>",
        }
    )
    return rows_chart(
        [WAYS[k][0] for k in SHORT],
        traces,
        [pc(x["event"]) for x in v],
        "2020 年 2 月那次的盈亏，四只基金市值的 %",
    )


def chart_each(L: Dict) -> Dict:
    """One pair of bars per ordinary alarm, grouped by kind."""
    half = {x["on"]: x for x in L["variants"][A2] if not x["event"]}
    hedge = {x["on"]: x for x in L["variants"][C2] if not x["event"]}
    order = sorted(
        hedge, key=lambda d: (["timely", "late", "false"].index(hedge[d]["kind"]), d)
    )
    n = list(range(len(order)))
    kinds = [hedge[d]["kind"] for d in order]
    edges = [i for i in n[1:] if kinds[i] != kinds[i - 1]]
    starts = [0, *edges]
    lines = [
        {
            "type": "line",
            "x0": e - 0.5,
            "x1": e - 0.5,
            "yref": "paper",
            "y0": 0,
            "y1": 1,
            "line": {"color": "#999", "width": 1, "dash": "dot"},
        }
        for e in edges
    ]
    lines.append(
        {
            "type": "line",
            "xref": "paper",
            "x0": 0,
            "x1": 1,
            "y0": 0,
            "y1": 0,
            "line": {"color": INK, "width": 1},
        }
    )
    notes = [
        {
            "x": s - 0.45,
            "y": 1,
            "yref": "paper",
            "yanchor": "bottom",
            "xanchor": "left",
            "text": KIND[kinds[s]],
            "showarrow": False,
            "font": {"size": 12, "color": GREY},
        }
        for s in starts
    ]
    traces = [
        {
            "type": "bar",
            "name": name,
            "x": n,
            "y": [round(100 * got[d]["net"], 3) for d in order],
            "customdata": [f"{d} {STORY[d]}" for d in order],
            "marker": {"color": color},
            "hovertemplate": "%{customdata}<br>" + name + " %{y:+.2f}%<extra></extra>",
        }
        for name, got, color in (
            ("减一半", half, BLUE),
            ("2% 买 VIXY", hedge, ORANGE),
        )
    ]
    return {
        "data": traces,
        "layout": layout(
            380,
            "",
            "四只基金市值的 %",
            barmode="group",
            bargap=0.25,
            bargroupgap=0,
            shapes=lines,
            annotations=notes,
            margin={"t": 62, "b": 66},
            legend={"y": 1.08},
            xaxis={
                "tickvals": n,
                "ticktext": [d[:7] for d in order],
                "tickangle": -90,
                "tickfont": {"size": 10, "color": GREY},
                "showgrid": False,
            },
        ),
    }


def chart_around(R: Dict, L: Dict) -> Dict:
    rows = {a["on"]: a for a in R["diagnosis"]["alarms"]}
    groups = {
        "有日期的倒挂（6 次）": (
            [d for d, a in rows.items() if a["dated"]],
            ORANGE,
        ),
        "其他浅倒挂（11 次）": (
            [d for d, a in rows.items() if not a["dated"] and a["ratio_top"] < 1.10],
            STONE,
        ),
        "深倒挂（5 次，不含 2011-07 和 2020-02）": (
            [
                d
                for d, a in rows.items()
                if a["ratio_top"] >= 1.10 and d not in ("2011-07-29", str(EVENT.date()))
            ],
            BLUE,
        ),
    }
    traces = []
    for name, (days, color) in groups.items():
        assert f"（{len(days)} 次" in name, (name, len(days))
        path = 100 * (1 + np.array([L["around_the_purchase"][d] for d in days], float))
        traces.append(
            {
                "type": "scatter",
                "mode": "lines+markers",
                "name": name,
                "x": list(range(-5, 21)),
                "y": [round(float(v), 2) for v in path.mean(axis=0)],
                "line": {"color": color, "width": 2},
                "marker": {"size": 5},
                "hovertemplate": "%{y:.1f}",
            }
        )
    line = {"type": "line", "yref": "paper", "y0": 0, "y1": 1}
    note = {"yref": "paper", "y": 0, "yanchor": "bottom", "showarrow": False}
    font = {"size": 12, "color": GREY}
    return {
        "data": traces,
        "layout": layout(
            400,
            "离买进那天隔几个交易日",
            "VIXY，买进那天收盘 = 100",
            hovermode="x unified",
            margin={"t": 70},
            shapes=[
                {**line, "x0": 0, "x1": 0, "line": {"color": INK, "width": 1}},
                {
                    **line,
                    "x0": -2,
                    "x1": -2,
                    "line": {"color": GREY, "width": 1, "dash": "dot"},
                },
            ],
            annotations=[
                {**note, "x": 0, "xanchor": "left", "text": " 买进", "font": font},
                {
                    **note,
                    "x": -2,
                    "xanchor": "right",
                    "text": "第一次倒挂 ",
                    "font": font,
                },
            ],
            xaxis={"showgrid": False, "dtick": 5},
        ),
    }


def chart_roll(R: Dict) -> Dict:
    names = {
        "alarm_on_without_event": "报警时<br>（不含 2020 年 2 月）",
        "alarm_off": "平时",
    }
    parts = {
        "roll_bp_a_day": ("展期", BLUE),
        "price_move_bp_a_day": ("期货价格变动", ORANGE),
        "return_bp_a_day": ("合计", STONE),
    }
    return {
        "data": [
            {
                "type": "bar",
                "name": name,
                "x": list(names.values()),
                "y": [R["roll"][k][part] for k in names],
                "text": [num(R["roll"][k][part], 0, True) for k in names],
                "textposition": "outside",
                "cliponaxis": False,
                "marker": {"color": color},
                "hovertemplate": name + " %{y:+.1f} bp<extra></extra>",
            }
            for part, (name, color) in parts.items()
        ],
        "layout": layout(
            340,
            "",
            "每天多少 bp（1 bp = 0.01%）",
            barmode="group",
            bargap=0.35,
            xaxis={"showgrid": False, "tickfont": {"size": 13, "color": INK}},
            yaxis={"range": [-130, 30]},
            shapes=[
                {
                    "type": "line",
                    "xref": "paper",
                    "x0": 0,
                    "x1": 1,
                    "y0": 0,
                    "y1": 0,
                    "line": {"color": INK, "width": 1},
                }
            ],
        ),
    }


def chart_slide(R: Dict, L: Dict, name: str) -> Dict:
    """Where the real placement stands among all the others."""
    moved = 100 * np.array(L[f"slide, {name}"], float)
    real = 100 * R["slide"][name]["mean_H"]
    lo, hi = np.floor(min(moved.min(), real)), np.ceil(max(moved.max(), real))
    edges = np.linspace(lo, hi, 46)
    count, _ = np.histogram(moved, edges)
    mid = (edges[1:] + edges[:-1]) / 2
    return {
        "data": [
            {
                "type": "bar",
                "x": [round(float(m), 2) for m in mid],
                "y": [round(100 * float(c) / len(moved), 2) for c in count],
                "width": float(edges[1] - edges[0]) * 0.92,
                "marker": {
                    "color": [ORANGE if m >= real else "#c9ced6" for m in mid],
                },
                "hovertemplate": "平均 %{x:+.1f}%<br>占全部位置的 %{y:.1f}%<extra></extra>",
            }
        ],
        "layout": layout(
            300,
            "整段持有期平均，VIXY 的涨跌（%）",
            "占全部位置的 %",
            showlegend=False,
            margin={"t": 40},
            xaxis={"showgrid": False},
            shapes=[
                {
                    "type": "line",
                    "x0": real,
                    "x1": real,
                    "yref": "paper",
                    "y0": 0,
                    "y1": 1,
                    "line": {"color": INK, "width": 2},
                }
            ],
            annotations=[
                {
                    "x": real,
                    "y": 1,
                    "yref": "paper",
                    "yanchor": "bottom",
                    "text": f"真的报警日 {num(real, 1, True)}%",
                    "showarrow": False,
                    "font": {"size": 12, "color": INK},
                }
            ],
        ),
    }


HOLDING = {
    "basket": "四只基金",
    "book": "底仓里的四只基金",
    "whole book": "整个底仓",
    "60/40": "60/40",
    "SPY": "SPY",
}


def chart_scope(R: Dict) -> Dict:
    got = [R["what_is_protected"][k]["VIXY"] for k in HOLDING]
    names = list(HOLDING.values())
    pairs = (
        ("减一半", "half_ordinary", BLUE),
        ("买 VIXY", "hedge_ordinary", ORANGE),
    )
    traces = [
        {
            "type": "bar",
            "orientation": "h",
            "name": name,
            "y": list(range(len(names))),
            "x": [100 * g[key] for g in got],
            "marker": {"color": color},
            "hovertemplate": "%{y}<br>" + name + " %{x:+.2f}%<extra></extra>",
        }
        for name, key, color in pairs
    ]
    right = [
        f"{num(100 * g['half_ordinary'], 2, True)} / {num(100 * g['hedge_ordinary'], 2, True)}"
        for g in got
    ]
    fig = rows_chart(names, traces, right, "平常一次报警的平均盈亏，手里那样东西的 %")
    fig["layout"].update(barmode="group", height=360)
    return fig


# ------------------------------------------------------------------------------------------------ return curves
class Curves:
    """Growth and drawdown of saved daily returns over cash, at a multiple k of the excess."""

    def __init__(self, ctx, L: Dict):
        self.cash = ctx.cash.loc[VIX_FROM:]
        self.saved = {"curves": L["curves"], "book_curves": L["book_curves"]}
        self.days = [str(d.date()) for d in self.cash.index]

    def excess(self, where: str, name: str) -> pd.Series:
        s = pd.Series(self.saved[where][name])
        s.index = pd.to_datetime(s.index)
        assert s.index.equals(self.cash.index), name
        return s

    def level(self, where: str, name: str, k: float) -> pd.Series:
        return (1 + self.cash + k * self.excess(where, name)).cumprod()

    def worst_5(self, where: str, name: str, k: float) -> float:
        five = (1 + k * self.excess(where, name)).rolling(5).apply(np.prod, raw=True)
        return float(five.min() - 1)

    def vol(self, where: str, name: str, k: float) -> float:
        return float(k * self.excess(where, name).std() * np.sqrt(252))


BASKET_LINES = {
    "basket": ("什么都不做（四只基金）", INK, "solid"),
    A2: ("减一半", BLUE, "solid"),
    C2: ("2% 买 VIXY", ORANGE, "solid"),
    L3: ("倒挂到 1.10 才买 2% VIXY *", AQUA, "solid"),
    "SPY": ("SPY", STONE, "solid"),
    "60/40": ("60/40", STONE, "dash"),
}
BOOK_LINES = {
    "book": ("底仓", INK, "solid"),
    A2: ("四只基金减一半", BLUE, "solid"),
    "whole book, half sold": ("整个底仓减一半", BLUE, "dot"),
    C2: ("2% 买 VIXY", ORANGE, "solid"),
    L3: ("倒挂到 1.10 才买 2% VIXY *", AQUA, "solid"),
    "SPY": ("SPY", STONE, "solid"),
    "60/40": ("60/40", STONE, "dash"),
}


def where_is(name: str, lines: Dict) -> str:
    return (
        "book_curves" if "book" in lines and name not in ("SPY", "60/40") else "curves"
    )


def stats_of(R: Dict, name: str, lines: Dict) -> Dict:
    return R["book_paths" if where_is(name, lines) == "book_curves" else "paths"][name]


def curve_charts(R: Dict, C: Curves, lines: Dict, scale: str) -> Tuple[Dict, Dict]:
    """Growth of 1 (log axis) and, below it, the drawdown, both with every line at the same scale."""
    grow, fall = [], []
    for name, (label, color, dash) in lines.items():
        k = stats_of(R, name, lines)[scale]["k"]
        level = C.level(where_is(name, lines), name, k)
        down = 100 * (level / level.cummax().clip(lower=1) - 1)
        common = {
            "type": "scatter",
            "mode": "lines",
            "name": label,
            "x": "@days",
            "line": {"color": color, "width": 1.7, "dash": dash},
        }
        grow.append(
            {
                **common,
                "y": [float(f"{v:.4g}") for v in level],
                "hovertemplate": "%{y:.2f}",
            }
        )
        fall.append(
            {
                **common,
                "y": [round(float(v), 1) for v in down],
                "hovertemplate": "%{y:.1f}%",
            }
        )
    more = {
        "hovermode": "x unified",
        "xaxis": {"type": "date", "hoverformat": "%Y-%m-%d", "showgrid": False},
        "margin": {"t": 78},
    }
    ticks = (
        [0.5, 0.7, 1, 1.5, 2, 3, 4, 5, 7, 10]
        if scale == "at_10_vol"
        else [0.8, 0.9, 1, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.8, 2]
    )
    up = layout(
        430,
        "",
        "1 块钱变成多少（对数坐标）",
        yaxis={"type": "log", "tickvals": ticks, "ticktext": [f"{t:g}" for t in ticks]},
        **more,
    )
    below = layout(340, "", "回撤（%，线性坐标）", **more)
    return {"data": grow, "layout": up}, {"data": fall, "layout": below}


def paths_table(R: Dict, C: Curves, lines: Dict, scale: str) -> str:
    rows = []
    for name, (label, *_) in lines.items():
        s, where = stats_of(R, name, lines), where_is(name, lines)
        k = s[scale]["k"]
        row = [label, f"{num(k)} 倍"]
        if scale == "at_10_vol":
            row += [
                num(s["sharpe"]),
                pc(s[scale]["excess"], 1),
                pc(s[scale]["fall"], 1),
                num(s[scale]["calmar"]),
                pc(C.worst_5(where, name, k), 1),
            ]
        else:
            row += [
                pc(s[scale]["excess"], 1),
                pc(C.vol(where, name, k), 1, False),
                pc(C.worst_5(where, name, k), 1),
            ]
        rows.append(row)
    head = (
        [
            "",
            "放大到",
            "Sharpe",
            "每年比现金多赚",
            "最大回撤",
            "Calmar",
            "最差 5 天",
        ]
        if scale == "at_10_vol"
        else ["", "放大到", "每年比现金多赚", "年波动", "最差 5 天"]
    )
    return table(head, rows)


# ------------------------------------------------------------------------------------------------ one alarm, day by day
def episodes(ctx, R: Dict, L: Dict) -> List[Dict]:
    """Four panels per alarm in the repo's event-chart format; the page's list box picks the alarm."""
    total = (1 + ctx.basket) * (1 + ctx.cash) - 1
    vixy = ctx.hedge["VIXY"].reindex(ctx.days)
    ratio = (ctx.curve["VIXCLS"] / ctx.curve["VXVCLS"]).shift(-1)
    half = sandbox.payoffs(ctx, sandbox.Variant("A2", keep=0.5)).set_index("on")
    two = sandbox.Variant("C", hedge="VIXY", size=0.02)
    two = sandbox.payoffs(ctx, two).set_index("on")
    book = Book(name="四只基金", net=total)
    facts = {a["on"]: a for a in R["diagnosis"]["alarms"]}
    out = []
    for n, a in enumerate(ctx.alarms.itertuples(), 1):
        if a.on < VIX_FROM:
            continue
        first = max(a.i - 8, int(ctx.days.searchsorted(VIX_FROM)))
        span = ctx.days[first : a.j + 6]
        window = Window.of(book, str(span[0].date()), str(span[-1].date()))

        def to_100(r: pd.Series) -> pd.Series:
            level = (1 + r.reindex(window.sessions)).cumprod()
            return window.joined(100 * level / level[a.on])

        def gained(p: pd.DataFrame) -> pd.Series:
            g = pd.Series(p.loc[a.on, "gain"], ctx.days[a.i : a.j + 1])
            return window.joined(100 * g)

        study = Study(
            book=book,
            window=window,
            sections=(),
            phases=[Phase(a.on, a.off, "grey")],
            marks=[Mark(a.on, "动手"), Mark(a.off, "恢复")],
        )
        panels = [
            Panel(
                "",
                "动手那天收盘 = 100",
                [
                    Line("四只基金", to_100(ctx.basket), INK),
                    Line("SPY", to_100(ctx.spy), STONE),
                ],
            ),
            Panel("", "动手那天收盘 = 100", [Line("VIXY", to_100(vixy), ORANGE)], 0),
            Panel(
                "",
                "VIX ÷ VIX3M",
                [Line("深度", window.joined(ratio.reindex(window.sessions)), VIOLET)],
                2,
            ),
            Panel(
                "",
                "四只基金市值的 %",
                [
                    Line("减一半", gained(half), BLUE),
                    Line("2% 买 VIXY", gained(two), ORANGE),
                ],
                2,
                "%",
            ),
        ]
        figs = []
        for k, panel in enumerate(panels):
            fig = figure(panel, study, 300)
            texts = [t.text[0] for t in fig.data if t.meta == "label"]
            wide = max(sum(11.5 if ord(c) > 0x2E80 else 6.5 for c in x) for x in texts)
            fig.update_layout(xaxis_hoverformat="%Y-%m-%d", margin_r=int(wide) + 10)
            if k == 2:
                for y, text in ((1.0, "1.00 倒挂"), (1.1, "1.10 深")):
                    fig.add_hline(
                        y=y,
                        line=dict(color=GREY, width=1, dash="dash"),
                        annotation=dict(
                            text=text,
                            font=dict(size=10, color=GREY),
                            xanchor="left",
                            x=0,
                            xshift=8,
                            bgcolor="rgba(255,255,255,0.75)",
                        ),
                    )
            if k == 3:
                fig.add_hline(y=0, line=dict(color=INK, width=1))
            figs.append(json.loads(fig.to_json()))
        day = str(a.on.date())
        x = facts[day]
        closed = set(window.closed)
        dated = "，日子早就定好" if x["dated"] else ""
        out.append(
            {
                "name": f"第 {n} 次　{day}　{STORY[day]}　减一半 {pc(half.loc[a.on, 'net'])}，2% VIXY {pc(two.loc[a.on, 'net'])}",
                "first": day == str(EVENT.date()),
                "note": f"{STORY[day]}{dated}。{'真出事' if a.real else KIND[a.kind]}，报警 {a.sessions} 个交易日，深度最高 "
                f"{num(x['ratio_top'])}。四只基金最多跌 {pc(abs(a.low), 1, False)}，到恢复时 {pc(a.R, 1)}；SPY 最多跌 "
                f"{pc(abs(a.spy_low), 1, False)}。VIXY 在买进前两天 {pc(x['waiting'], 1)}，买进后最高 {pc(x['best'], 1)}，到恢复时 "
                f"{pc(x['H'], 1)}。扣成本后，减一半 {pc(half.loc[a.on, 'net'])}，2% VIXY {pc(two.loc[a.on, 'net'])}。",
                "days": [
                    [
                        f"{d:%Y-%m-%d}",
                        f"{d.month}月{d.day}日 {WEEK[d.weekday()]}",
                        int(d in closed),
                        d.weekday(),
                    ]
                    for d in window.calendar
                ],
                "figs": figs,
            }
        )
    return out


# ------------------------------------------------------------------------------------------------ tables
def table_main(R: Dict) -> str:
    rows = []
    for k, (name, _) in WAYS.items():
        v = R["variants"][k]
        hidden = k == FUT
        years = v["years_to_break_even"]
        rows.append(
            [
                name,
                pc(v["mean_without_event"]),
                f"{v['wins_without_event']} / {v['losses_without_event']}",
                pc(v["mean_without_event_3x"]),
                "不单列" if hidden else pc(v["event"]),
                "不单列" if hidden else pc(v["event_at_the_low"]),
                pc(v["ordinary_year"]),
                "平常不亏" if v["ordinary_year"] > 0 else num(years, 1),
                "不单列" if hidden else f"{pc(v['worst'])}（{v['worst_on'][:7]}）",
            ]
        )
    head = [
        "做法",
        "平常一次",
        "赚 / 亏（次）",
        "成本放大到 3 倍",
        "2020-02，到解除",
        "2020-03 最低点",
        "平常一年",
        "几年来一次才回本",
        "最坏一次",
    ]
    return table(head, rows, cls="wide")


def table_ways() -> str:
    rows = [
        ["减一半", "动手那天四只基金各卖一半，恢复那天买回", "押注的方向不变，只是押得小"],
        [
            "分两步减",
            "先卖一半；5 天后还在报警，或者倒挂到 1.10，再卖另一半",
            "先少付一点，等情况真的变坏再加",
        ],
        [
            "减仓，腾出的钱买 VIX",
            "卖一半或全卖；拿净值的 1%、2%、5%，或者腾出的全部，买 VIXY",
            "一边少亏，一边赚恐慌",
        ],
        [
            "不减仓，只买 VIX",
            "基金不动，借 1%、2%、5% 买 VIXY，恢复那天卖；也试了只拿 5 天和 10 天",
            "报警说的是 VIX，就直接买 VIX，基金的利息照收",
        ],
        [
            "换成 VIXM 或期货",
            "同样 2%，换成中期 VIX，或者自己用期货拼",
            "看结果是不是只对 VIXY 这一只成立",
        ],
        [
            "倒挂到 1.10 才动手 *",
            "报警以后，等 VIX ÷ VIX3M 第一次到 1.10 再卖或再买",
            "浅的倒挂多半是选举这类日子，深的才是真有人在抢保险",
        ],
    ]
    return table(["做法", "怎么做", "为什么可能有用"], rows, 3, "words")


def table_sources(R: Dict) -> str:
    made = R["made"][:16].replace("T", " ")
    rows = [
        [
            "34 次报警的日期、四只基金的涨跌",
            "照 IDEA-089 的规则重算，和它存下的逐次核对，差别小于十亿分之一",
            "2026-12-13",
            "2021-12-31",
        ],
        [
            "各种做法的盈亏和曲线",
            "今晚新跑的沙盒，不算试验，不算查看",
            f"{made}（最后一遍）",
            "2021-12-31",
        ],
        [
            "底仓 rp_trend_book_v1，运行 d8cba4eb",
            "只重读它存下的每日收益和仓位，没有重新回测",
            "2026-11-04 跑的",
            "这里只读到 2021-12-31",
        ],
        ["SPY、60/40", "用数据湖里的复权收盘价算", "2026-12-13", "2021-12-31"],
        [
            "2008–2010 年的 VIX 期货",
            "pysystemtrade 的公开数据，只用周五收盘，只有一个来源",
            "2026-12-13",
            "2010-06",
        ],
    ]
    return table(["数字", "怎么来的", "什么时候做的", "数据到"], rows, 4, "words")


def table_kinds(L: Dict) -> str:
    use = [A1, A2, B2, C2, VIXM, L3]
    what = {
        "timely": "及时：报警后又跌 2% 以上",
        "late": "晚：报警前已经跌了 2% 以上",
        "false": "误报：两样都不是",
    }
    rows = []
    for kind, label in what.items():
        row = [label, ""]
        for k in use:
            g = [
                x["net"]
                for x in L["variants"][k]
                if x["kind"] == kind and not x["event"]
            ]
            row[1] = str(len(g))
            row.append(f"{pc(float(np.mean(g)))}（{sum(x > 0 for x in g)}）")
        rows.append(row)
    event = [next(x["net"] for x in L["variants"][k] if x["event"]) for k in use]
    rows.append(["2020 年 2 月，单列", "1", *[pc(x) for x in event]])
    head = ["报警的类型", "次数", *[WAYS[k][0] for k in use]]
    return table(head, rows, cls="wide")


def table_roll(R: Dict) -> str:
    names = {
        "alarm_on_without_event": "报警时，不含 2020 年 2 月",
        "alarm_on": "报警时，全部",
        "alarm_off": "平时",
    }
    rows = [
        [
            label,
            num(x["days"], 0),
            num(x["roll_bp_a_day"], 1, True),
            num(x["price_move_bp_a_day"], 1, True) if len(x) > 4 else "不单列",
            num(x["return_bp_a_day"], 1, True) if len(x) > 4 else "不单列",
            pc(x["front_over_second"], 0, False),
            pc(x["front_under_vix"], 0, False),
        ]
        for label, x in ((n, R["roll"][k]) for k, n in names.items())
    ]
    head = [
        "",
        "天数",
        "展期，bp/天",
        "价格变动，bp/天",
        "合计，bp/天",
        "近月比次月贵的天数",
        "近月低于 VIX 的天数",
    ]
    return table(head, rows)


def table_weekly(R: Dict) -> str:
    rows = [
        [
            f"{r['on']}　{STORY[r['on']]}",
            r["bought"],
            r["sold"],
            pc(r["H"], 1),
            pc(r["H_best"], 1),
            pc(r["basket_low_same_weeks"], 1),
            r["deep_on"] or "没到",
        ]
        for r in R["weekly_2008_2010"]
    ]
    head = [
        "报警",
        "周五买进",
        "周五卖出",
        "期货，到解除",
        "期货，中途最高",
        "同期四只基金最低",
        "倒挂到 1.10 的日子",
    ]
    return table(head, rows)


def table_book(R: Dict) -> str:
    rows = []
    both = {**BOOK_LINES, L8: ("倒挂到 1.10，四只基金才减一半 *", "", "")}
    both = {k: both[k] for k in (*list(BOOK_LINES)[:5], L8, "SPY", "60/40")}
    for name, (label, *_) in both.items():
        s = stats_of(R, name, BOOK_LINES)
        if name in R["book"]:
            one = R["book"][name]
            per = [pc(one["mean_without_event"]), pc(one["event"])]
        elif name in R["other_holdings"]:
            one = R["other_holdings"][name]
            per = [pc(one["mean_without_event"]), pc(one["event"])]
        else:
            per = ["–", "–"]
        rows.append(
            [
                label,
                *per,
                num(s["sharpe"]),
                pc(s["excess_a_year"]),
                pc(s["deepest_fall"], 1),
                num(s["calmar"]),
                f"{num(s['at_10_fall']['k'])} 倍",
                pc(s["at_10_fall"]["excess"], 1),
            ]
        )
    head = [
        "",
        "平常一次报警",
        "2020 年 2 月",
        "Sharpe",
        "原样：每年比现金多赚",
        "原样：最大回撤",
        "Calmar",
        "调到 10% 回撤要放大到",
        "调完每年比现金多赚",
    ]
    return table(head, rows, cls="wide")


def table_chain(R: Dict) -> str:
    g, v = R["diagnosis"]["groups"]["ordinary"], R["what_is_protected"]
    s, roll = R["slide"]["without_event"], R["roll"]
    gap = R["against_selling_half"]
    low = gap["VIXY, same payoff at the low"]["all 23"]
    rows = [
        [
            "1　报警来得早",
            "在大跌之前响",
            "2020 年 2 月 26 日动手，四只基金 3 月 4 日才到顶",
            "过（只有这一次）",
        ],
        [
            "2　买进以后 VIX 还会涨",
            "平常买进后平均是涨的；挪到别的日子，比真的更好的不到 5%",
            f"平均 {pc(g['H'], 1)}，{g['n']} 次里涨 {g['wins']} 次；{pc(s['share_at_least_as_good'], 0, False)} 的位置不比真的差",
            "<b>没过，断在这里</b>",
        ],
        [
            "3　倒挂时不亏展期",
            "展期每天不小于 0",
            f"{num(roll['alarm_on_without_event']['roll_bp_a_day'], 1, True)} bp，平时 {num(roll['alarm_off']['roll_bp_a_day'], 1, True)} bp",
            "过",
        ],
        [
            "4　比减一半划算",
            "差距的 t 到 2",
            f"2% 时 t = {num(gap['VIXY, 2%']['all 23']['t'])}；保护拉平后 t = {num(low['t'])}",
            "没过",
        ],
        [
            "5　对底仓有用",
            "保护拉平后，花得比减一半少",
            f"{pc(v['book']['VIXY']['hedge_ordinary'])} 对 {pc(v['book']['VIXY']['half_ordinary'])}，t = {num(v['book']['VIXY']['cheaper_by']['t'])}",
            "没过",
        ],
    ]
    return table(["环节", "要看到什么", "看到了什么", "结果"], rows, 4, "words")


def table_lines(R: Dict) -> Tuple[str, Dict[str, int]]:
    """The plan's three lines, read off the saved numbers."""
    base = R["variants"][A2]["mean_without_event"]
    small = R["paths"]["held smaller, as half-selling"]
    use = [A1, A2, A3, A4, B2, C1, C2, C5, VIXM, FUT, B3H, L8, L3]
    rows, passed = [], {}

    def mark(ok: bool) -> str:
        return "过" if ok else "没过"

    for k in use:
        v, p = R["variants"][k], R["paths"][k]
        one = v["mean_without_event"] >= base
        years = v["years_to_break_even"]
        two = v["ordinary_year"] >= 0 or (years is not None and years >= 5)
        # the futures start in December 2012, so their path has no twin that starts in 2011
        three = (
            None
            if k == FUT
            else p["deepest_fall"] >= small["deepest_fall"]
            and p["calmar"] >= small["calmar"]
        )
        passed[k] = int(one) + int(two) + int(bool(three))
        rows.append(
            [
                WAYS[k][0],
                f"{mark(one)}（{pc(v['mean_without_event'])}）",
                f"{mark(two)}（{'平常不亏' if v['ordinary_year'] >= 0 else num(years, 1) + ' 年'}）",
                "起点不同，不比"
                if three is None
                else f"{mark(three)}（{pc(p['deepest_fall'], 1)}，{num(p['calmar'])}）",
            ]
        )
    head = [
        "做法",
        f"一、平常一次不比减一半差（{pc(base)}）",
        "二、5 年以上来一次也能回本",
        f"三、回撤和 Calmar 不比“一直少拿一点”差（{pc(small['deepest_fall'], 1)}，{num(small['calmar'])}）",
    ]
    return table(head, rows, 4, "words"), passed


def table_cases(R: Dict) -> str:
    groups = R["diagnosis"]["groups"]
    one = {a["on"]: a for a in R["diagnosis"]["alarms"]}

    def group(name: str, key: str) -> List[str]:
        g = groups[key]
        return [
            name,
            str(g["n"]),
            str(g["wins"]),
            pc(g["first_day"], 1),
            pc(g["waiting"], 1),
            pc(g["H"], 1),
            pc(g["best"], 1),
        ]

    def single(name: str, day: str) -> List[str]:
        a = one[day]
        return [
            name,
            "1",
            str(int(a["H"] > 0)),
            *[pc(a[k], 1) for k in ("first_day", "waiting", "H", "best")],
        ]

    rows = [
        group("有日期的倒挂", "dated"),
        group("其他浅倒挂，没到 1.10", "never 1.10, not dated"),
        group("深倒挂，不含下面两次", "ratio reached 1.10, without 2011-07-29"),
        single("2011 年 7 月，深", "2011-07-29"),
        single("2020 年 2 月，深", str(EVENT.date())),
    ]
    head = [
        "",
        "次数",
        "VIXY 赚的次数",
        "第一次倒挂那天",
        "等的两天",
        "买进后到解除",
        "买进后最高",
    ]
    return table(head, rows)


def table_all(ctx, L: Dict) -> str:
    half = sandbox.payoffs(ctx, sandbox.Variant("A2", keep=0.5)).set_index("on")["net"]
    hedge = {x["on"]: x for x in L["variants"][C2]}
    ratio = (ctx.curve["VIXCLS"] / ctx.curve["VXVCLS"]).to_numpy()
    rows = []
    for n, a in enumerate(ctx.alarms.itertuples(), 1):
        day = str(a.on.date())
        x = hedge.get(day)
        rows.append(
            [
                f"{n}",
                day,
                str(a.off.date()),
                STORY[day] + ("（有日期）" if day in sandbox.DATED else ""),
                "真出事" if a.real else KIND[a.kind],
                str(a.sessions),
                num(ratio[a.i : a.j].max()),
                pc(a.R, 1),
                pc(a.low, 1),
                pc(a.spy_low, 1),
                pc(x["H"], 1) if x else "没有日线",
                pc(half[a.on]),
                pc(x["net"]) if x else "–",
            ]
        )
    head = [
        "",
        "动手",
        "恢复",
        "发生了什么",
        "类型",
        "天数",
        "最深",
        "四只基金，到恢复",
        "四只基金，最低",
        "SPY，最低",
        "VIXY，到恢复",
        "减一半，净",
        "2% VIXY，净",
    ]
    return table(head, rows, 5, "wide alarms")


def table_scope(R: Dict) -> str:
    rows = []
    for k, name in HOLDING.items():
        x = R["what_is_protected"][k]
        y = x["VIXY"]
        gap = y["cheaper_by"]
        rows.append(
            [
                name,
                pc(y["size"], 1, False),
                pc(y["half_ordinary"]),
                pc(y["hedge_ordinary"]),
                pc(gap["mean"]),
                num(gap["t"]),
                num(y["without_2011_07"]["t"]),
                num(x["futures"]["cheaper_by"]["t"]),
                f"{pc(y['worst_half'])} / {pc(y['worst_hedge'])}",
                f"{pc(x['half_all_34_a_year'])} / {pc(x['hedge_all_34_a_year'])}",
            ]
        )
    head = [
        "手里拿的",
        "VIXY 比例",
        "减一半，平常一次",
        "VIXY，平常一次",
        "VIXY 便宜多少",
        "t",
        "t，不含 2011-07",
        "t，换成期货（19 次）",
        "最坏一次：减一半 / VIXY",
        "34 次全算，每年：减一半 / VIX",
    ]
    return table(head, rows, cls="wide")


def table_falls(R: Dict) -> Tuple[str, List[float]]:
    rows, shares = [], []
    for k in ("SPY", "60/40"):
        for r in R["what_is_protected"][k]["in_each_fall_of_5_percent"]:
            part = r["hedge_at_the_low"] / r["half_at_the_low"]
            if r["on"] != str(EVENT.date()):
                shares.append(part)
            rows.append(
                [
                    HOLDING[k],
                    f"{r['on']}　{STORY[r['on']]}",
                    pc(r["fall"], 1),
                    pc(r["half_at_the_low"], 1),
                    pc(r["hedge_at_the_low"], 1),
                    pc(part, 0, False),
                ]
            )
    head = [
        "手里拿的",
        "报警",
        "报警后最多跌",
        "最低点：减一半挡住",
        "最低点：VIXY 挡住",
        "VIXY ÷ 减一半",
    ]
    return table(head, rows, 2), shares


def table_next(R: Dict) -> str:
    w, v, later = (
        R["what_is_protected"],
        R["variants"],
        R["later_test_of_the_gap_60_40"],
    )
    quick = v["L7 out after 2 calm closes"]
    rows = [
        [
            "<b>1　VIX 留给股票，债券照旧</b>",
            "VIX 保的就是股票。报警以后股票平均反弹，这时卖出等于把反弹让给别人；花小钱买保险，仓位不动，反弹照拿",
            "报警时不卖股票，改买 VIXY，比例按 2020 年 3 月最低点的保护来定",
            f"SPY 平常一次 {pc(w['SPY']['VIXY']['hedge_ordinary'])}，减一半 {pc(w['SPY']['VIXY']['half_ordinary'])}；"
            f"60/40 是 {pc(w['60/40']['VIXY']['hedge_ordinary'])} 和 {pc(w['60/40']['VIXY']['half_ordinary'])}",
            f"五成是真的；用 2022 年以后能证明的机会 {pc(later['half as large'], 0, False)}–{pc(later['as seen'], 0, False)}（按 60/40 算）",
            "2004–2012 年的每日 VIX 期货；再往前，1996 年起的标普期权",
        ],
        [
            "<b>2　倒挂到 1.10 才动手</b>",
            "浅倒挂多半是日历和小惊吓；深倒挂说明股票已经在跌，有人不计价格抢保险",
            "报警以后等 VIX ÷ VIX3M 到 1.10，再减仓或再买 VIX",
            f"2% VIXY 平常一次从 {pc(v[C2]['mean_without_event'])} 变 {pc(v[L3]['mean_without_event'])}；减一半从 {pc(v[A2]['mean_without_event'])} 变 {pc(v[L8]['mean_without_event'])}；2020 年 2 月都不变",
            f"三成半；6 次里一次（2011 年 7 月）占了大头，能证明的机会 {pc(R['holdout_power']['from 1.10, 2%']['chance_of_a_significant_gain'], 0, False)}",
            "同上。1.10 来自看过 2025 年 3 月的研究，2022 年以后对它也不算全新",
        ],
        [
            "<b>3　保险比基金先撤</b>",
            "VIX 从高处掉得最快，等满五个平静收盘，涨的部分已经还回去了",
            "2 个平静收盘就卖掉 VIXY，基金那边不动",
            f"平常一次从 {pc(v[C2]['mean_without_event'])} 到 {pc(quick['mean_without_event'], 3)}，2020 年 2 月从 {pc(v[C2]['event'])} 到 {pc(quick['event'])}",
            "四成；好处太小，单独不值得试",
            "不另外要，跟着第 1 或第 2 条走",
        ],
    ]
    head = ["假设", "为什么", "改什么", "这里看到的", "粗略的把握", "缺什么数据"]
    return table(head, rows, 6, "words six")


def table_depth(R: Dict) -> str:
    v = R["variants"]
    rows = []
    for line in (None, 1.05, 1.10, 1.15, 1.20):
        hedge = C2 if line is None else f"L3 VIXY once the ratio reaches {line:.2f}"
        half = A2 if line is None else f"L8 sell half once the ratio reaches {line:.2f}"
        h, s = v[hedge], v[half]
        rows.append(
            [
                "不等，报警就动手" if line is None else f"到 {line:.2f} 才动手",
                str(h["hedge"]["bought"] - 1),
                f"{pc(h['mean_without_event'])}（±{num(100 * h['se_without_event'])}）",
                pc(h["event"]),
                f"{pc(s['mean_without_event'])}（±{num(100 * s['se_without_event'])}）",
                pc(s["event"]),
            ]
        )
    head = [
        "VIX ÷ VIX3M",
        "平常动手几次（共 23 次报警）",
        "2% VIXY，平常一次",
        "2% VIXY，2020-02",
        "减一半，平常一次",
        "减一半，2020-02",
    ]
    return table(head, rows)


# ------------------------------------------------------------------------------------------------ the page
# where the template wants a chart or a table; the viewer is written out there
MARK = r'<!--(fig|table):(\w+)-->|id="(fig)-(viewer)"'
TITLES = {
    "cost": (
        "平常一次报警，每种做法平均赚亏多少",
        "2011 年以来 23 次报警的平均，不含 2020 年 2 月，已扣成本。细线是正负一个误差：次数少，平均数本身就会这样晃。带 * 的是看过第一批结果以后才加的。把腾出的钱全买 VIXY 亏得太多，画不进来，见下面的表。",
    ),
    "event": (
        "2020 年 2 月那次，每种做法赔回多少",
        "条形是到 2020-05-01 解除时，已扣成本；圆圈是四只基金跌到最低的 2020-03-19 那天（它们跌了 17.1%）。横轴和上一张图不一样，这里大十倍。",
    ),
    "each": (
        "每次报警的盈亏：减一半，对 2% 买 VIXY",
        "已扣成本，按报警的类型分三段。2020 年 2 月不在图里（两边是 +2.49% 和 +2.34%），放进来别的就看不见了。",
    ),
    "around": (
        "VIXY 在买进前后的平均走势",
        "三组各自的平均。看买进之前已经涨了多少，再看买进以后往哪走。2011 年 7 月和 2020 年 2 月涨得太多，在逐次图里单独看。",
    ),
    "roll": (
        "拿着 VIX 期货，每天的钱赚亏在哪",
        "2012-12-19 到 2021-12-31，最近两个月的期货组合，没有跨合约算涨跌。合计 = 展期 + 价格变动。",
    ),
    "growth_vol": (
        "净值，都调到年波动 10%",
        "起点是 1 块钱，2011-01-04 到 2021-12-31，全部在训练期内。做法扣成本，SPY 和 60/40 不扣。看得见前一天收盘，当天收盘动手。",
    ),
    "fall_vol": ("回撤，都调到年波动 10%", "和上一张图同一批线，越往下越疼。"),
    "growth_fall": (
        "净值，都调到最大回撤 10%",
        "每条线各自放大或缩小，让历史最大回撤正好是 10%。这是事后的尺子，不是定仓位的规则。",
    ),
    "fall_fall": ("回撤，都调到最大回撤 10%", "每条线的最低点都碰到 −10%。"),
    "book_growth": (
        "底仓的净值，都调到最大回撤 10%",
        "底仓用存下来的扣费后收益；加上去的做法各自扣成本。底仓的几条线要放大到 1.4 到 2.8 倍，需要借钱。",
    ),
    "book_fall": ("底仓的回撤，都调到最大回撤 10%", "和上一张图同一批线。"),
    "slide": (
        "把买进的日子随便挪，会怎样：报警就买",
        "不含 2020 年 2 月。橙色是不比真的差的位置。橙色占得多，说明报警没有帮上忙。",
    ),
    "slide_deep": (
        "把买进的日子随便挪，会怎样：倒挂到 1.10 才买 *",
        "不含 2020 年 2 月。橙色只有一点点，看着像有用；但只有 6 次，其中 2011 年 7 月一次就涨了一倍。",
    ),
    "scope": (
        "换成别的东西，平常一次报警各花多少",
        "右边两个数是减一半 / 买 VIXY，已扣成本。VIXY 的比例调到和减一半保护一样多。各行的单位是各自市值的 %，底仓两行是净值的 %。",
    ),
}
TABLES = {
    "main": (
        "每种做法的总账",
        "盈亏是四只基金市值的 %，都和“什么都不做”比。“平常一年”是 2011–2021 年里去掉 2020 年的平均。“几年来一次才回本”= 2020 全年（2 月赔的，加上 10 月那次亏的）÷ 平常一年的花费。期货的单次数值来自 Cboe，不单列。",
    ),
    "sources": ("每个数字的来历", ""),
    "ways": ("试过的做法", "带 * 的是看过第一批结果以后才加的。"),
    "kinds": (
        "按报警类型分开算",
        "平均盈亏，括号里是赚钱的次数；四只基金市值的 %，扣成本后。类型只看四只基金，不看 VIX。",
    ),
    "roll": (
        "展期和价格变动的账",
        "按一次报警算（19 次，不含 2020 年 2 月）：展期平均 {roll_alarm}，价格变动平均 {move_alarm}；19 次里 8 次展期是正的。",
    ),
    "weekly": (
        "2008–2010 年的 10 次报警，旁证",
        "pysystemtrade 的 VIX 期货，每周五收盘，没有第二个来源核对。报警后第一个周五买进，所以比日线规则晚几天。",
    ),
    "paths_vol": (
        "都调到年波动 10%",
        "Sharpe 是每承担一份波动换来多少收益；Calmar 是每年多赚的除以最大回撤。两个都是越大越好。",
    ),
    "paths_fall": ("都调到最大回撤 10%", ""),
    "book": (
        "放进底仓以后",
        "前两列是净值的 %，扣成本后。带 * 的两行是看过结果以后加的，好处主要来自 2011 年 7 月和 2020 年 2 月两次。",
    ),
    "chain": ("这条链断在哪", ""),
    "lines": ("事先写下的三条线", "三条都过才叫更好。带 * 的两行是看过结果以后加的，过了也不算数。"),
    "cases": ("赚钱的和亏钱的，差在哪", "VIXY 的涨跌，各组平均。"),
    "all": (
        "全部 34 次报警",
        "VIXY 从 2011 年才有。四只基金、SPY、VIXY 的涨跌都扣掉了现金利息。",
    ),
    "scope": (
        "同样的保护，减一半和买 VIXY 各花多少",
        "t 是“便宜多少”除以它的误差。最后一列把 2008–2010 年的周线也算进来，包括 2008 年 9 月。",
    ),
    "falls": ("股票真跌的时候，挡住多少", "VIXY 的比例是按 2020 年 3 月定的，所以那两行是 100%。"),
    "next": ("三条改法", "把握是我的粗略估计，不是算出来的。“能证明的机会”是把训练期的报警重新抽样算的。"),
    "depth": (
        "换一条深度线，结果差多少",
        "括号里是一个误差。四条线的方向一样，说明不是碰巧挑中 1.10；但它们大多是同样那几次报警。",
    ),
}


def values(ctx, R: Dict, L: Dict, shares: List[float]) -> Dict[str, str]:
    """Every number the text names."""
    v, g, roll = R["variants"], R["diagnosis"]["groups"], R["roll"]
    paths, p19, w = R["paths"], R["paths_to_2019"], R["what_is_protected"]
    against = R["against_selling_half"]
    event = next(a for a in R["alarms"] if a["event"])
    H = next(a for a in R["diagnosis"]["alarms"] if a["on"] == str(EVENT.date()))["H"]
    on, off = roll["alarm_on_without_event"], roll["alarm_off"]
    ordinary = [a for a in R["diagnosis"]["alarms"] if a["on"] != str(EVENT.date())]
    log = [
        json.loads(x)
        for x in (HERE / "sandbox_log.jsonl").read_text().splitlines()
        if x.strip()
    ]
    runs = [x for x in log if not x["run"].startswith("note")]
    before = {x["run"] for x in runs if not x["after_results"]}
    after = {x["run"] for x in runs if x["after_results"]} - before
    ordinary_alarms = ctx.alarms[(ctx.alarms["on"] >= VIX_FROM) & ~ctx.alarms["event"]]
    out = ctx.on.shift(1, fill_value=False).loc[VIX_FROM:]
    e = ctx.alarms[ctx.alarms["event"]].iloc[0]
    inside = (out.index > e["on"]) & (out.index <= e["off"])
    spy, basket = ctx.spy.loc[VIX_FROM:], ctx.basket.loc[VIX_FROM:]
    always = R["always_on_by_year"]
    calm = np.mean([x for y, x in always.items() if y != "2020"])
    e1 = R["published_rule"]["decided a day before"]
    later = R["later_test_of_the_gap_60_40"]
    low = against["VIXM, same payoff at the low"]
    names = {
        "a1_ord": pc(v[A1]["mean_without_event"]),
        "a2_ord": pc(v[A2]["mean_without_event"]),
        "a1_event": pc(v[A1]["event"]),
        "a2_event": pc(v[A2]["event"]),
        "b3_ord": pc(v[B3H]["mean_without_event"]),
        "b3_fall": pc(paths[B3H]["deepest_fall"], 1),
        "plain_fall": pc(paths["basket"]["deepest_fall"], 1),
        "c2_ord": pc(v[C2]["mean_without_event"]),
        "c2_event": pc(v[C2]["event"]),
        "gap2": num(100 * against["VIXY, 2%"]["all 23"]["gap"]),
        "gap2_t": num(against["VIXY, 2%"]["all 23"]["t"]),
        "gap_low_t": num(against["VIXY, same payoff at the low"]["all 23"]["t"]),
        "roll_on": num(on["roll_bp_a_day"], 0, True),
        "roll_off": num(off["roll_bp_a_day"], 0, True),
        "roll_on_abs": num(on["roll_bp_a_day"], 0),
        "roll_off_abs": num(-off["roll_bp_a_day"], 0),
        "move_on": num(-on["price_move_bp_a_day"], 0),
        "move_ratio": num(-on["price_move_bp_a_day"] / on["roll_bp_a_day"], 0),
        "inverted_on": pc(on["front_over_second"], 0, False),
        "spy_hedge": pc(w["SPY"]["VIXY"]["hedge_ordinary"]),
        "spy_half": pc(w["SPY"]["VIXY"]["half_ordinary"]),
        "spy_t": num(w["SPY"]["VIXY"]["cheaper_by"]["t"]),
        "spy_fut_t": num(w["SPY"]["futures"]["cheaper_by"]["t"]),
        "mix_fut_t": num(w["60/40"]["futures"]["cheaper_by"]["t"]),
        "a2_years": num(v[A2]["years_to_break_even"], 1),
        "c2_years": num(v[C2]["years_to_break_even"], 1),
        "fut_years": num(v[FUT]["years_to_break_even"], 1),
        "event_R": pc(event["R"]),
        "event_R_abs": pc(-event["R"], 2, False),
        "event_H": pc(H, 1),
        "event_H_abs": pc(H, 1, False),
        "book_w_ord": pc(ctx.book.weight.iloc[ordinary_alarms["i"]].mean(), 0, False),
        "book_w_event": pc(ctx.book.weight[EVENT], 0, False),
        "n_ord": str(len(ordinary)),
        "a2_wins": str(v[A2]["wins_without_event"]),
        "c2_wins": str(v[C2]["wins_without_event"]),
        "a2_false": pc(-v[A2]["by_kind"]["false"]["mean"], 2, False),
        "c2_false": pc(-v[C2]["by_kind"]["false"]["mean"], 2, False),
        "first_day": pc(g["ordinary"]["first_day"], 1, False),
        "waiting": pc(g["ordinary"]["waiting"], 1, False),
        "H_ord": pc(-g["ordinary"]["H"], 1, False),
        "H_median": pc(-float(np.median([a["H"] for a in ordinary])), 1, False),
        "lost10": str(sum(a["H"] <= -0.10 for a in R["diagnosis"]["alarms"])),
        "plain_s19": num(p19["basket"]["sharpe"]),
        "a2_s19": num(p19[A2]["sharpe"]),
        "c2_s19": num(p19[C2]["sharpe"]),
        "slide_n": num(R["slide"]["without_event"]["placements"], 0),
        "slide_real": pc(R["slide"]["without_event"]["mean_H"], 1),
        "slide_other": pc(R["slide"]["without_event"]["mean_of_other_placements"], 1),
        "slide_share": pc(
            R["slide"]["without_event"]["share_at_least_as_good"], 0, False
        ),
        "slide_event_share": pc(
            R["slide"]["with_event"]["share_at_least_as_good"], 0, False
        ),
        "years14_hedge": pc(R["fourteen_years"]["2% VIX"], 2, False),
        "years14_half": pc(-R["fourteen_years"]["sell half"], 2, False),
        "years_needed": num(R["years_needed"]["C 2%"]["years_needed"], 0),
        "top_before": str(R["diagnosis"]["vix_top_was_before_the_purchase"]),
        "l6_ord": pc(
            -v["L6 in at the first inverted close"]["mean_without_event"], 2, False
        ),
        "dated_H": pc(g["dated"]["H"], 1),
        "shallow_n": str(g["ratio never reached 1.10"]["n"]),
        "shallow_wins": str(g["ratio never reached 1.10"]["wins"]),
        "shallow_H": pc(g["ratio never reached 1.10"]["H"], 1),
        "shallow_rest": pc(-g["never 1.10, not dated"]["H"], 1, False),
        "deep_n": str(g["ratio reached 1.10"]["n"]),
        "deep_wins": str(g["ratio reached 1.10"]["wins"]),
        "deep_H": pc(g["ratio reached 1.10"]["H"], 1),
        "spy_fell_H": pc(g["SPY fell 5% or more after"]["H"], 0, False),
        "spy_not_H": pc(-g["SPY fell less"]["H"], 1, False),
        "whole_half": pc(-w["whole book"]["VIXY"]["half_ordinary"], 2, False),
        "book_half": pc(-w["book"]["VIXY"]["half_ordinary"], 2, False),
        "whole_event": pc(w["whole book"]["event"]["half"], 2, False),
        "spy_on_bp": num(1e4 * spy[out & ~inside].mean(), 1),
        "spy_off_bp": num(1e4 * spy[~out].mean(), 1),
        "basket_on_bp": num(1e4 * basket[out & ~inside].mean(), 1),
        "basket_off_bp": num(1e4 * basket[~out].mean(), 1),
        "scope_tries": str(2 * len(w)),
        "share_low": pc(min(shares), 0, False),
        "share_high": pc(max(shares), 0, False),
        "vixm_ord": pc(-v[VIXM]["mean_without_event"], 2, False),
        "vixm_cover": pc(v[VIXM]["share_of_event_loss_covered_at_the_low"], 0, False),
        "vixm_size": pc(low["size"], 1, False),
        "vixm_t": num(low["all 23"]["t"]),
        "l1_ord": pc(
            v["L1 out when the futures curve is back to normal"]["mean_without_event"]
        ),
        "l2_ord": pc(v["L2 out after a 10% loss"]["mean_without_event"]),
        "l8_ord": pc(v[L8]["mean_without_event"]),
        "e1_n": str(e1["trades_without_2020"]),
        "e1_usd": num(-e1["mean_dollars_without_2020"], 0),
        "e1_wins": str(e1["wins_without_2020"]),
        "power_full": pc(later["as seen"], 0, False),
        "power_half": pc(later["half as large"], 0, False),
        "power_c2": pc(
            R["holdout_power"]["C 2%"]["chance_of_a_significant_gain"], 1, False
        ),
        "always_ord": pc(-calm, 2, False),
        "always_2020": pc(always["2020"], 2, False),
        "always_saved": pc(1 - v[C2]["ordinary_year"] / calm, 0, False),
        "share_on": pc(R["share_of_days_with_the_alarm_on"], 0, False),
        "vixy_years": pc(
            1 - (1 + ctx.hedge["VIXY"].loc["2013-01-01":]).prod(), 1, False
        ),
        "log_lines": str(len(log)),
        "log_names": str(len(before | after)),
        "log_before": str(len(before)),
        "log_after": str(len(after)),
    }
    return names


def build() -> Path:
    R = json.loads((HERE / "results.json").read_text())
    L = json.loads((LOCAL / "local.json").read_text())
    ctx = sandbox.build()
    C = Curves(ctx, L)
    figs: Dict[str, Dict] = {
        "cost": chart_cost(R),
        "event": chart_event(R),
        "each": chart_each(L),
        "around": chart_around(R, L),
        "roll": chart_roll(R),
        "slide": chart_slide(R, L, "without_event"),
        "slide_deep": chart_slide(R, L, "from 1.10, without_event"),
        "scope": chart_scope(R),
    }
    for tag, scale in (("vol", "at_10_vol"), ("fall", "at_10_fall")):
        figs[f"growth_{tag}"], figs[f"fall_{tag}"] = curve_charts(
            R, C, BASKET_LINES, scale
        )
    figs["book_growth"], figs["book_fall"] = curve_charts(
        R, C, BOOK_LINES, "at_10_fall"
    )
    falls, shares = table_falls(R)
    lines, passed = table_lines(R)
    assert passed[C2] == 3 and passed[A2] == 2, passed  # what section 6 says
    roll = R["roll"]
    said = {
        "roll_alarm": pc(roll["mean_roll_without_event"]),
        "move_alarm": pc(roll["mean_price_move_without_event"]),
    }
    assert roll["alarms_with_positive_roll_without_event"] == 8 and roll["alarms"] == 20
    tables = {
        "main": table_main(R),
        "sources": table_sources(R),
        "ways": table_ways(),
        "kinds": table_kinds(L),
        "roll": table_roll(R),
        "weekly": table_weekly(R),
        "paths_vol": paths_table(R, C, BASKET_LINES, "at_10_vol"),
        "paths_fall": paths_table(R, C, BASKET_LINES, "at_10_fall"),
        "book": table_book(R),
        "chain": table_chain(R),
        "lines": lines,
        "cases": table_cases(R),
        "all": table_all(ctx, L),
        "scope": table_scope(R),
        "falls": falls,
        "next": table_next(R),
        "depth": table_depth(R),
    }
    page = (HERE / "page" / "template.html").read_text(encoding="utf-8")

    # numbers in page order
    order: Dict[str, List[str]] = {"fig": [], "table": []}
    for k1, n1, k2, n2 in re.findall(MARK, page):
        order[k1 or k2].append(n1 or n2)
    assert sorted(order["fig"]) == sorted([*figs, "viewer"]), order["fig"]
    assert sorted(order["table"]) == sorted(tables), order["table"]
    number = {("图", n): i for i, n in enumerate(order["fig"], 1)}
    number.update({("表", n): i for i, n in enumerate(order["table"], 1)})

    # sections and the contents box
    parts = re.split(r"<h2>(.*?)</h2>", page)
    out, contents = [parts[0]], []
    for i, (title, body) in enumerate(zip(parts[1::2], parts[2::2]), 1):
        inside = []
        for k1, n1, k2, n2 in re.findall(MARK, body):
            kind, name = k1 or k2, n1 or n2
            word = "图" if kind == "fig" else "表"
            inside.append(f'<a href="#{kind}-{name}">{word} {number[(word, name)]}</a>')
        contents.append(
            f'<li><a href="#s{i}">{title}</a>'
            + (f"<span>{'、'.join(inside)}</span>" if inside else "")
            + "</li>"
        )
        out.append(f'<h2 id="s{i}">{i}. {title}</h2>{body}')
    page = "".join(out)
    page = page.replace(
        "{{contents}}",
        f'<nav class="contents"><p><b>目录</b></p><ol>{"".join(contents)}</ol></nav>',
    )

    for name in figs:
        title, note = TITLES[name]
        page = page.replace(
            f"<!--fig:{name}-->",
            f'<figure id="fig-{name}"><p class="cap"><b>图 {number[("图", name)]}</b>　{title}</p>'
            f'<div class="plot" id="{name}"></div><figcaption>{note}</figcaption></figure>',
        )
    for name, body in tables.items():
        title, note = TABLES[name]
        note = note.format(**said) if "{" in note else note
        page = page.replace(
            f"<!--table:{name}-->",
            f'<div class="tab" id="table-{name}"><p class="cap"><b>表 {number[("表", name)]}</b>　{title}</p>{body}'
            + (f'<p class="note">{note}</p>' if note else "")
            + "</div>",
        )
    page = re.sub(
        r"\[\[(图|表) (\w+)\]\]", lambda m: f"{m[1]} {number[(m[1], m[2])]}", page
    )

    from plotly.offline import get_plotlyjs

    def data(x) -> str:
        return json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace(
            "</", "<\\/"
        )

    fill = values(ctx, R, L, shares)
    fill.update(
        n_figs=str(len(order["fig"])),
        n_tables=str(len(order["table"])),
        css=(HERE / "page" / "page.css").read_text(encoding="utf-8"),
        js=(HERE / "page" / "page.js").read_text(encoding="utf-8"),
        figs=data(figs),
        shared=data({"days": C.days}),
        episodes=data(episodes(ctx, R, L)),
        plotly=base64.b64encode(
            gzip.compress(get_plotlyjs().encode(), 9, mtime=0)
        ).decode(),
    )
    asked = set(re.findall(r"\{\{(\w+)\}\}", page))
    assert not asked - set(fill), f"no value for {asked - set(fill)}"
    assert not set(fill) - asked, f"never used: {set(fill) - asked}"
    page = re.sub(r"\{\{(\w+)\}\}", lambda m: fill[m[1]], page)
    LOCAL.mkdir(parents=True, exist_ok=True)
    done = LOCAL / "index.html"
    done.write_text(page, encoding="utf-8")
    print(
        f"{len(order['fig'])} charts, {len(order['table'])} tables, {done.stat().st_size / 1e6:.1f} MB"
    )
    return done


if __name__ == "__main__":
    build()

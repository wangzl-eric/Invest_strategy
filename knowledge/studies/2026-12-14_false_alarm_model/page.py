# 2026-12-14: written by researcher etf-pairs-rv (goal G131/G134, IDEA-094). The owner's page, in Chinese.
# 2026-12-24 (G280): the growth chart is the shared book chart, every line at the same 10% volatility, from the same curves.csv.
"""The page of the false-alarm model: every chart and table numbered, the model on its own label first, the trade second.

    python page.py                 # report/2026-12-14_IDEA-094_VIX警报换国债_数据探索.html from data/model.json and data/curves.csv; nothing is recomputed"""

from __future__ import annotations

import base64
import gzip
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "2026-12-13_eda_liquidity_gate")]
import liq_page as lp  # noqa: E402

from knowledge.shared.book_chart import (  # noqa: E402
    EXCESS_WORDS,
    BookSpec,
    at_volatility,
    book_chart,
    to_growth,
)

INK, GREY, RED, BLUE, ORANGE, GREEN = (
    "#191919",
    "#8d8d8d",
    "#ec4647",
    "#257de0",
    "#f47230",
    "#008a17",
)
FONT = {"family": 'system-ui,"PingFang SC",sans-serif', "size": 12, "color": "#666"}
STEP = 5  # sessions between two points of the lower chart
VERSIONS = [
    ("every alarm", "每次报警都动", "—"),
    ("at 1.10", "10 天内到 1.10 倍才动", "—"),
    ("stage 1, in sample", "第一关", "拟合时"),
    ("stage 1, out of sample", "第一关", "没见过的年份"),
    ("stage 2, in sample", "第二关", "拟合时"),
    ("stage 2, out of sample", "第二关", "没见过的年份"),
    ("both, in sample", "两关都用", "拟合时"),
    ("both, out of sample", "两关都用", "没见过的年份"),
]
LINES = [
    ("every alarm", "每次报警都动", "#b08a5b"),
    ("at 1.10", "到 1.10 倍才动", BLUE),
    ("stage 1, out of sample", "模型第一关", ORANGE),
    ("both, out of sample", "模型两关都用", RED),
]
# The books of the growth chart, by their ids in the lineage registry. Every return is above cash already.
BOOKS = {
    "mix": BookSpec("M-240 替身组合，不动", "17 只 ETF、五类资产等风险，按一年 10% 波动定仓", INK, main=True, excess=True),
    "every alarm": BookSpec("M-241 每次报警都动", "一报警就把信用债换成国债，20 个交易日", "#b08a5b", excess=True),
    "at 1.10": BookSpec("M-242 到 1.10 倍才动", "报警后 10 天内到 1.10 倍才换", BLUE, excess=True),
    "stage 1, out of sample": BookSpec("M-243 模型第一关", "模型说像真的才换，打分来自没见过那一年的模型", ORANGE, excess=True),
    "both, out of sample": BookSpec("M-244 模型两关都用", "第一关同上，第 5 天模型说安全就提前换回来", RED, excess=True),
    "b6040": BookSpec("M-001 60/40 股债", "SPY 60%、IEF 40%", GREY, dash="dash", excess=True),
    "spy": BookSpec("M-002 SPY 买入持有", "标普 500", "#bdbdbd", dash="dash", excess=True),
}  # fmt: skip


def pct(x: float, n: int = 1) -> str:
    return lp.pc(x, n)


def share(a: int, b: int) -> str:
    return f"{100 * a / b:.0f}%"


# --------------------------------------------------------------------------------- charts
def axis(title: str, **kw) -> dict:
    return {
        "title": {"text": title, "standoff": 8},
        "gridcolor": "#e7e7e7",
        "zeroline": False,
        "automargin": True,
        "fixedrange": True,
        **kw,
    }


def layout(height: int, x: dict, y: dict, **kw) -> dict:
    return {
        "template": "none", "height": height, "font": FONT, "margin": {"l": 52, "r": 14, "t": 34, "b": 46},
        "paper_bgcolor": "#fff", "plot_bgcolor": "#fff", "xaxis": x, "yaxis": y, "hovermode": "closest", "dragmode": False,
        "hoverlabel": {"bgcolor": "#fff", "bordercolor": "#e7e7e7", "font": {"color": INK, "size": 12}, "align": "left"},
        "legend": {"orientation": "h", "x": 0, "y": 1.0, "yanchor": "bottom", "font": {"size": 12, "color": INK}}, **kw,
    }  # fmt: skip


def line(**kw) -> dict:
    return {
        "type": "line",
        "layer": "below",
        "line": {"color": "#666", "width": 1.2, "dash": "dash"},
        **kw,
    }


def words(x, y, text, **kw) -> dict:
    return {
        "x": x,
        "y": y,
        "text": text,
        "showarrow": False,
        "font": {"size": 11.5, "color": INK},
        "bgcolor": "rgba(255,255,255,.85)",
        **kw,
    }


def dots(d: pd.DataFrame, label: str, x, y, hover) -> list[dict]:
    """False alarms as grey circles, real ones as red triangles."""
    res = []
    for real, name, color, symbol, size in (
        (False, "误报", GREY, "circle", 8),
        (True, "真的", RED, "triangle-down", 12),
    ):
        t = d[d[label] == real]
        res.append({
            "type": "scatter", "mode": "markers", "name": f"{name} {len(t)} 次", "x": x(t), "y": y(t), "text": [hover(q) for q in t.itertuples()],
            "hovertemplate": "%{text}<extra></extra>", "marker": {"color": color, "size": size, "symbol": symbol, "line": {"color": "#fff", "width": 1}},
        })  # fmt: skip
    return res


def hover(q) -> str:
    return (
        f"<b>{q.on}</b><br>报警那天 VIX 是 VIX3M 的 {1 + q.depth:.3f} 倍<br>之后 21 天最多跌 {abs(min(100 * q.fall, 0)):.1f}%"
        f"<br>第 5 天比值变了 {q.ratio_change:+.3f}，再往后 16 天最多跌 {abs(min(100 * q.later, 0)):.1f}%"
    )


def figures(
    r: dict, d: pd.DataFrame, e: pd.DataFrame, curves: pd.DataFrame
) -> dict[str, dict]:
    down = lambda c: lambda t: [round(100 * min(v, 0), 2) for v in t[c]]  # noqa: E731
    first, later = -r["line_pct"], -r["later_line_pct"]
    lehman, covid = (d[d["on"] == x].iloc[0] for x in ("2008-09-10", "2020-02-27"))
    figs = {}
    figs["labels"] = {
        "data": dots(d, "real", lambda t: list(t["on"]), down("fall"), hover),
        "layout": layout(380, axis("", type="date", tickformat="%Y"), axis("报警后 21 天里最多跌（%）", ticksuffix="%"),
                         shapes=[line(xref="paper", x0=0, x1=1, y0=first, y1=first)]),
    }  # fmt: skip
    figs["depth"] = {
        "data": dots(d, "real", lambda t: [round(100 * v, 2) for v in t["depth"]], down("fall"), hover),
        "layout": layout(400, axis("报警那天 VIX 比 VIX3M 高多少（%）", ticksuffix="%"), axis("报警后 21 天里最多跌（%）", ticksuffix="%"),
                         shapes=[line(xref="paper", x0=0, x1=1, y0=first, y1=first), line(yref="paper", y0=0, y1=1, x0=10, x1=10)],
                         annotations=[words(100 * lehman["depth"] + 0.7, 100 * lehman["fall"], "2008-09-10，只高 1.3%", xanchor="left"),
                                      words(100 * covid["depth"] + 0.7, 100 * covid["fall"], "2020-02-27", xanchor="left"),
                                      words(10, 1, "1.10 倍", yref="paper", xanchor="left", yanchor="top")]),
    }  # fmt: skip
    figs["cool"] = {
        "data": dots(d, "still", lambda t: [round(v, 3) for v in t["ratio_change"]], down("later"), hover),
        "layout": layout(400, axis("第 5 天的比值减去报警那天的比值"), axis("第 5 天之后 16 天里最多跌（%）", ticksuffix="%"),
                         shapes=[line(xref="paper", x0=0, x1=1, y0=later, y1=later), line(yref="paper", y0=0, y1=1, x0=-0.05, x1=-0.05)],
                         annotations=[words(0, 1, "← 冷下来了", xref="paper", yref="paper", xanchor="left", yanchor="top"),
                                      words(1, 1, "更热了 →", xref="paper", yref="paper", xanchor="right", yanchor="top")]),
    }  # fmt: skip
    names = {
        "in_sample": "模型，拟合时",
        "out_of_sample": "模型，没见过的年份",
        "depth_alone": ("只看倒挂深度", "只看 5 天里的最高比值"),
        "at_1.10": "1.10 倍一条线",
    }
    ys, data = [], []
    for i, (st, name) in enumerate((("stage_1", "第一关"), ("stage_2", "第二关"))):
        v = r["main"][st]
        for k, what in names.items():
            what = what[i] if isinstance(what, tuple) else what
            y, a, (lo, hi) = f"{name}：{what}", v["auc"][k], v["interval"][k]
            ys.append(y)
            color = {"in_sample": GREY, "out_of_sample": RED}.get(k, BLUE)
            data.append({
                "type": "scatter", "mode": "markers+text", "x": [round(a, 3)], "y": [y], "text": [f"{a:.2f}"], "textposition": "top center", "textfont": {"size": 12, "color": INK},
                "error_x": {"type": "data", "symmetric": False, "array": [round(hi - a, 3)], "arrayminus": [round(a - lo, 3)], "color": color, "thickness": 2, "width": 0},
                "marker": {"color": color, "size": 11}, "showlegend": False, "hovertemplate": f"{y}<br>AUC {a:.2f}，90% 区间 {lo:.2f} 到 {hi:.2f}<extra></extra>",
            })  # fmt: skip
    luck = r["main"]["stage_1"]["shuffled"]["line_95"]
    figs["auc"] = {
        "data": data,
        "layout": layout(430, axis("真报警的打分高过误报的机会（AUC）", range=[0.05, 0.95], tickvals=[0.1, 0.3, 0.5, 0.7, 0.9]), axis("", autorange="reversed", type="category", categoryarray=ys),
                         shapes=[line(yref="paper", y0=0, y1=1, x0=0.5, x1=0.5, line={"color": "#666", "width": 1.2}), line(yref="paper", y0=0, y1=1, x0=luck, x1=luck),
                                 line(xref="paper", x0=0, x1=1, y0=3.5, y1=3.5, line={"color": "#e7e7e7", "width": 1})],
                         annotations=[words(0.5, 1, "抛硬币 0.50", yref="paper", yanchor="bottom", xanchor="right"), words(luck, 1, f"运气线 {luck:.2f}", yref="paper", yanchor="bottom", xanchor="left")]),
    }  # fmt: skip
    kinds = {
        "in time": ("准时", BLUE, "circle", 11),
        "late": ("迟到", ORANGE, "diamond", 11),
        "false": ("误报", GREY, "circle", 8),
    }
    rows = [f"{x.on}" for x in e.itertuples()]
    figs["exits"] = {
        "data": [
            {
                "type": "scatter", "mode": "markers", "name": f"{name} {(e['kind'] == k).sum()} 次", "x": [round(100 * v, 1) for v in e[e["kind"] == k]["p1"]], "y": list(e[e["kind"] == k]["on"]),
                "text": [f"<b>{q.on}，{name}</b><br>模型说：{100 * q.p1:.0f}% 的机会是真的（平均 {100 * q.average1:.0f}%）<br>报警那天 VIX 是 VIX3M 的 {1 + q.depth:.3f} 倍<br>之后 21 天最多跌 {abs(min(100 * q.fall, 0)):.1f}%" for q in e[e["kind"] == k].itertuples()],
                "hovertemplate": "%{text}<extra></extra>", "marker": {"color": color, "size": size, "symbol": symbol},
            }
            for k, (name, color, symbol, size) in kinds.items()
        ],
        "layout": layout(620, axis("模型给的机会：这次报警是真的", ticksuffix="%", range=[0, 85], side="top"), axis("", type="category", categoryorder="array", categoryarray=rows[::-1], tickfont={"size": 11}),
                         shapes=[line(yref="paper", y0=0, y1=1, x0=24, x1=24)], annotations=[words(24, 0, "平均 24%：右边动，左边不动", yref="paper", xanchor="left", yanchor="bottom")],
                         margin={"l": 80, "r": 14, "t": 62, "b": 34}, legend={"orientation": "h", "x": 0, "y": -0.01, "yanchor": "top", "font": {"size": 12, "color": INK}}),
    }  # fmt: skip
    even, _ = at_volatility(to_growth(curves), excess=curves.columns)
    even = even.iloc[1:]
    at = np.r_[np.arange(0, len(even) - 1, STEP), len(even) - 1]
    x = [str(t.date()) for t in even.index[at]]
    more = lambda k: 100 * (even[k] / even["mix"] - 1).to_numpy()[at]  # noqa: E731
    figs["gain"] = {
        "data": [
            {"type": "scatter", "mode": "lines", "name": name, "x": x, "y": [round(float(q), 2) for q in more(k)], "line": {"color": color, "width": 1.8}, "hovertemplate": "%{y:.1f}%"}
            for k, name, color in LINES
        ],
        "layout": layout(300, axis("", type="date", tickformat="%Y", hoverformat="%Y-%m-%d"), axis("比不动多赚或少赚（%）", ticksuffix="%"), hovermode="x unified",
                         shapes=[line(xref="paper", x0=0, x1=1, y0=0, y1=0, line={"color": "#666", "width": 1})]),
    }  # fmt: skip
    return figs


def growth_chart(curves: pd.DataFrame) -> str:
    """The books on the shared chart, opened at the same 10% volatility. Its script waits until the page has unpacked Plotly."""
    part = book_chart(
        curves[list(BOOKS)],
        BOOKS,
        same_vol="open",
        presets=[("全程", "2008-06-05"), ("从 2010 年起", "2010-01-01"), ("从 2015 年起", "2015-01-01"), ("从 2020 年起", "2020-01-01")],
        element_id="bc1",
        fig_label="上图",
        table_label="附表",
        caption="七本账都调到一年 10% 波动，都是超过现金的部分",
    )  # fmt: skip
    for a, b in (
        ("上图 里", "上图里"),
        (EXCESS_WORDS, "存下来的就是扣掉现金利率以后的收益，不再扣"),
        (
            "l:NARROW?(K?38:46):62",
            "l:NARROW?58:62",
        ),  # room for the axis name on a phone
    ):
        part = part.replace(a, b)
    assert part.count("<script>") == 1 and part.endswith("</script></div>")
    part = part.replace(
        "<script>", "<script>addEventListener('plotly-ready',function(){"
    )
    return part[: -len("</script></div>")] + "});</script></div>"


# --------------------------------------------------------------------------------- tables
def sample_table(r: dict) -> str:
    rows = []
    for key, name in (("main", "到 1.00 倍（用这个）"), ("wide", "放宽到 0.95 倍（只作核对）")):
        v = r[key]
        a, b = v["stage_1"], v["stage_2"]
        rows.append(
            [
                name,
                a["n"],
                v["episodes"],
                f"{a['real']}（{share(a['real'], a['n'])}）",
                f"{b['real']}（{share(b['real'], b['n'])}）",
                f"{a['real'] / 3:.1f}",
            ]
        )
    return lp.table(
        ["报警的门槛", "报警次数", "互相独立的风暴", "真的，第一关", "还危险，第二关", "每个特征分到几次真的"], rows
    )


def group_table(groups: list[dict], names: dict[str, str], head: str, real: str) -> str:
    by = {g["group"]: g for g in groups}
    return lp.table(
        [head, "报警次数", real, "占比"],
        [
            [
                name,
                by[k]["alarms"],
                by[k]["real"],
                share(by[k]["real"], by[k]["alarms"]),
            ]
            for k, name in names.items()
        ],
    )


def slope_table(r: dict) -> str:
    what = {
        "depth": ("第一关", "倒挂深度", "越深，越多人当天就要买保护"), "trend": ("第一关", "比值十天涨了多少", "急跳是没人料到的消息"), "breadth": ("第一关", "信用和美元的平均读数", "别的市场也在紧张"),
        "ratio_change": ("第二关", "五天里比值的变化", "没冷下来，卖的人还在"), "breadth_change": ("第二关", "五天里信用和美元读数的变化", "别的市场没冷下来"), "new_low": ("第二关", "五天里组合创了 21 天新低", "被迫卖出会留在价格里"),
    }  # fmt: skip
    rows = []
    for st in ("stage_1", "stage_2"):
        for k, v in r["main"][st]["slopes"].items():
            a, lo, hi = (np.exp(v[q]) for q in ("in_sample", "lowest", "highest"))
            rows.append(
                [
                    *what[k],
                    "变大",
                    f"× {a:.2f}",
                    f"× {lo:.2f} 到 × {hi:.2f}",
                    "不稳，会反过来" if lo < 1 < hi else ("方向一致" if a > 1 else "和预期相反"),
                ]
            )
    return lp.table(
        ["关", "特征", "为什么", "事先预期", "每高一个标准差，真的赔率", "轮流拿掉一年", "方向"],
        rows,
        left=4,
        cls="plain",
    )


def auc_table(r: dict) -> str:
    rows = []
    for key, name in (("main", "53 次"), ("wide", "放宽，81 次")):
        for st, n in (("stage_1", "第一关"), ("stage_2", "第二关")):
            v = r[key][st]
            a, s = v["auc"], v["shuffled"]
            lo, hi = v["interval"]["out_of_sample"]
            rows.append(
                [
                    f"{n}，{name}",
                    f"{a['in_sample']:.2f}",
                    f"<b>{a['out_of_sample']:.2f}</b>",
                    f"{lo:.2f} 到 {hi:.2f}",
                    f"{s['in_sample_mean']:.2f}",
                    f"{s['mean']:.2f}",
                    f"{s['line_95']:.2f}",
                    f"{a['depth_alone']:.2f}",
                    f"{a['at_1.10']:.2f}",
                ]
            )
    return lp.table(
        [
            "",
            "模型，拟合时",
            "模型，没见过的年份",
            "它的 90% 区间",
            "打乱标签，拟合时平均",
            "打乱标签，没见过的年份平均",
            "运气线（打乱后最高的 5%）",
            "只看深度或最高比值",
            "1.10 倍一条线",
        ],
        rows,
        cls="looks",
    )


def catch_table(r: dict) -> str:
    rows = []
    for st, n in (("stage_1", "第一关：该不该动"), ("stage_2", "第二关：该不该继续留在外面")):
        v = r["main"][st]
        for k, name in (
            ("in_sample", "模型，拟合时"),
            ("out_of_sample", "模型，没见过的年份"),
            ("at_1.10", "1.10 倍一条线"),
        ):
            rows.append(
                [
                    n,
                    name,
                    f"{v['caught'][k]} / {v['real']}",
                    f"{v['false_acts'][k]} / {v['n'] - v['real']}",
                ]
            )
    return lp.table(["", "谁来判断", "真的里面，认出几次", "误报里面，当成真的几次"], rows, left=2)


def trade_table(r: dict) -> str:
    rows = []
    for k, name, how in VERSIONS:
        v = r["trade"][k]
        rows.append(
            [
                name,
                how,
                v["exits"],
                f"{lp.pc(v['mean_outside'] / 100, 2)}",
                f"{v['gained_outside']} / {v['outside']}",
                lp.pc(v["run_2008"] / 100),
                lp.pc(v["run_2020"] / 100),
                lp.pc(v["all"] / 100),
                f"<b>{v['F']:.2f}</b>",
                v["left"],
            ]
        )
    return lp.table(
        [
            "用法",
            "打分来自",
            "动了几次",
            "大事件外，平均一次",
            "其中赚的次数",
            "2008 年秋",
            "2020 年 3 月",
            "合计",
            "F",
            "F 用到几次",
        ],
        rows,
        left=2,
        cls="looks",
    )


def book_table(curves: pd.DataFrame) -> str:
    names = [
        ("mix", "替身组合，不动"),
        ("every alarm", "加：每次报警都动"),
        ("at 1.10", "加：到 1.10 倍才动"),
        ("stage 1, out of sample", "加：模型第一关"),
        ("both, out of sample", "加：模型两关都用"),
        ("b6040", "60/40，调到同样波动"),
        ("spy", "SPY，调到同样波动"),
    ]
    rows = []
    for k, name in names:
        v = curves[k]
        g = (1 + v).cumprod()
        year, vol = g.iloc[-1] ** (252 / len(v)) - 1, v.std() * np.sqrt(252)
        deep = (g / np.maximum(g.cummax(), 1) - 1).min()
        month = (1 + v).groupby(v.index.to_period("M")).prod().min() - 1
        beta = v.cov(curves["spy"]) / curves["spy"].var()
        rows.append(
            [
                name,
                pct(year),
                f"{100 * vol:.1f}%",
                f"{v.mean() * 252 / vol:.2f}",
                pct(deep),
                f"{year / -deep:.2f}",
                pct(month),
                f"{v.skew():.1f}",
                f"{beta:.2f}",
            ]
        )
    return lp.table(
        ["", "一年超过现金", "波动", "夏普", "最深回撤", "卡玛", "最差一个月", "偏度", "对 SPY 的贝塔"],
        rows,
        cls="looks",
    )


def exits_table(e: pd.DataFrame) -> str:
    rows = []
    for i, x in enumerate(e.itertuples()):
        act = x.s1 >= 0
        stay = "继续留在外面" if x.s2 >= 0 else "换回来"
        right = act == (x.kind == "in time")
        rows.append(
            [
                f"{i + 1:02d}",
                x.on,
                lp.KIND[x.kind][0],
                f"{1 + x.depth:.3f}",
                f"{100 * x.p1:.0f}%",
                f"{'动' if act else '不动'}{'' if right else ' ✗'}",
                stay if act else "—",
                lp.pc(min(x.fall, 0)),
                lp.pc(x.paid),
            ]
        )
    return lp.table(
        [
            "号",
            "报警",
            "实际",
            "VIX ÷ VIX3M",
            "模型给的机会",
            "第一关",
            "第 5 天",
            "21 天里最多跌",
            "当时全部换现金的赚亏",
        ],
        rows,
        left=3,
        cls="alarms",
    )


def source_table() -> str:
    rows = [
        ["[[labels]]、[[sample]]、[[depth]]、[[cool]]、[[slopes]]、[[auc]]、[[scores]]、[[catch]]", "沙盒新算，按事先写好的计划", "2026-12-14 01:21", "data/model.json"],
        ["[[by_depth]]、[[by_cooling]]，还有第 6、7 节里 1.10 倍的运气和标签全知道的上限", "看完结果以后补的核对，不改判定", "2026-12-14 01:22 到 01:42", "data/model.json，afterwards"],
        ["[[exits]]、[[exits_all]]", "模型是沙盒新算的；28 次退出是信号账本第 57 行记下的", "2026-12-14；退出是 2026-12-13 16:47", "IDEA-093 的 data/scopes.json"],
        ["[[trade]]、[[curve]]、[[book]]", "沙盒新算，不是正式回测。[[curve]] 12 月 24 日用同一份存下的每日收益重画，没有重算", "2026-12-14 01:21", "data/curves.csv"],
        ["2022 年以后", "没有读", "—", "—"],
    ]  # fmt: skip
    return lp.table(["哪里", "是什么", "什么时候", "在哪个文件"], rows, left=4, cls="source")


# --------------------------------------------------------------------------------- page
def build() -> None:
    from plotly.offline import get_plotlyjs

    r = json.loads((HERE / "data" / "model.json").read_text())
    curves = pd.read_csv(
        HERE / "data" / "curves.csv", index_col="date", parse_dates=True
    )
    d, e = pd.DataFrame(r["alarms"]), pd.DataFrame(r["exits"])
    one, two, after, pick = (
        r["main"]["stage_1"],
        r["main"]["stage_2"],
        r["afterwards"],
        r["pick"],
    )
    false, timely = e[e["kind"] == "false"], e[e["kind"] == "in time"]
    known = after["knowing_the_label"]
    fill = {
        "in1": f"{one['auc']['in_sample']:.2f}", "out1": f"{one['auc']['out_of_sample']:.2f}", "mix1": f"{one['shuffled']['in_sample_mean']:.2f}",
        "in2": f"{two['auc']['in_sample']:.2f}", "out2": f"{two['auc']['out_of_sample']:.2f}", "line1": f"{one['shuffled']['line_95']:.2f}",
        "depth1": f"{one['auc']['depth_alone']:.2f}", "depth1_luck": f"{100 * after['depth_alone']['as_high_when_shuffled']:.0f}%",
        "F_model": f"{pick['F']:.2f}", "F_deep": f"{pick['F_at_1.10']:.2f}", "luck": f"{100 * pick['luck']['as_high']:.0f}%", "deep_luck": f"{100 * after['at_1.10_luck']['as_high']:.0f}%",
        "r2_in": f"{one['companion']['r2_in_sample']:.2f}", "r2_out": lp.pc(one["companion"]["r2_out_of_sample"] / 100, 2).rstrip("%"),
        "ignored": str(int((false["s1"] < 0).sum())), "false_n": str(len(false)), "acted": str(int((false["s1"] >= 0).sum())), "kept": str(int((timely["s1"] >= 0).sum())),
        "saved": f"{-100 * false[false['s1'] < 0]['paid'].sum():.1f}", "missed": f"{100 * timely[timely['s1'] < 0]['paid'].sum():.1f}",
        "net": f"{-100 * e[e['s1'] < 0]['paid'].sum():.1f}", "skipped": str(int((e["s1"] < 0).sum())), "at_random": f"{-100 * e['paid'].mean() * (e['s1'] < 0).sum():.1f}",
        "lehman_p": f"{100 * float(e[e['on'] == '2008-09-10']['p1'].iloc[0]):.0f}%", "lehman_avg": f"{100 * float(e[e['on'] == '2008-09-10']['average1'].iloc[0]):.0f}%",
        "lehman_now": lp.pc(float(d[d["on"] == "2008-09-10"]["paid"].iloc[0])), "lehman_wait": lp.pc(next(x for x in after["at_1.10_exits"] if x["on"] == "2008-09-16")["paid_pct"] / 100),
        "known_all": f"{known['sum_pct']:.1f}%", "known_two": f"{known['two_best_pct']:.1f}%", "known_rest": f"{abs(known['sum_pct'] - known['two_best_pct']):.1f}%",
        "runs": str(len((HERE / "sandbox_log.jsonl").read_text().splitlines())), "SAMPLE": sample_table(r), **{f"{a}_{c}": lp.pc(after["fall_by_class_pct"][k][c] / 100) for a, k in (("two", "two biggest"), ("rest", "other real ones")) for c in after["fall_by_class_pct"][k]},
        "DEPTH": group_table(after["by_depth"], {"under 0.03": "高不到 3%（轻轻碰一下）", "0.03 to 0.10": "高 3% 到 10%", "0.10 or more": "高 10% 以上"}, "报警那天 VIX 比 VIX3M", "真的"),
        "COOL": group_table(after["by_cooling"] + after["by_level"] + after["by_new_low"], {"fell by 0.05 or more": "比值降了 0.05 以上（冷下来了）", "did not": "没有降这么多", "under 1 again": "第 5 天比值回到 1 以下", "still at 1 or above": "第 5 天比值还在 1 或以上", "new low": "组合创了 21 天新低", "none": "没有创新低"}, "报警后五天里", "之后还有大跌"),
        "SLOPES": slope_table(r), "AUC": auc_table(r), "CATCH": catch_table(r), "TRADE": trade_table(r), "BOOK": book_table(curves), "times_mix": f"{at_volatility(to_growth(curves), excess=curves.columns)[1]['mix']:.2f}", "EXITS_TABLE": exits_table(e), "SOURCE": source_table(),
        "times_spy": f"{r['times']['spy']:.2f}", "times_6040": f"{r['times']['b6040']:.2f}", "CSS": (HERE.parent / "2026-12-13_eda_liquidity_gate" / "report" / "page.css").read_text(),
        "JS": (HERE / "report" / "page.js").read_text(), "FIGS": json.dumps(figures(r, d, e, curves), ensure_ascii=False, separators=(",", ":")),
        "PLOTLY": base64.b64encode(gzip.compress(get_plotlyjs().encode(), 9, mtime=0)).decode(),
    }  # fmt: skip
    assert (known["exits"], len(d), one["real"]) == (13, 53, 13)
    body, script = (HERE / "report" / "template.html").read_text().split("<script>")
    used = set(re.findall(r"{{(\w+)}}", body + script)) - {"TOC", "GROWTH"}
    assert used <= set(fill), used - set(fill)
    body = re.sub(r"{{(\w+)}}", lambda m: fill.get(m[1], m[0]), body)
    body, numbers = lp.numbered(body)
    # after the numbering: the chart's data holds "[[", which is a mark of the template
    body = body.replace("{{GROWTH}}", growth_chart(curves))
    page = body + "<script>" + re.sub(r"{{(\w+)}}", lambda m: fill[m[1]], script)
    (HERE / "report" / "2026-12-14_IDEA-094_VIX警报换国债_数据探索.html").write_text(page)
    print(
        "report/2026-12-14_IDEA-094_VIX警报换国债_数据探索.html",
        f"{len(page.encode()) / 1024:,.0f} KB",
        numbers,
    )


if __name__ == "__main__":
    build()

# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177).
"""Tables, notation tables and charts of the owner's page. Reads nothing; every number is passed in."""

from __future__ import annotations

import json
import re
from pathlib import Path

BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"
LINE = 10.0
CSS = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1000px;margin:24px auto;padding:0 16px;color:#191919;line-height:1.7;background:#fff}
h1{font-size:23px;line-height:1.4}h2{font-size:19px;margin-top:34px;border-bottom:1px solid #ddd;padding-bottom:4px}h3{font-size:15.5px;margin:20px 0 4px}
table{border-collapse:collapse;margin:6px 0;font-size:13.5px}td,th{border:1px solid #ddd;padding:5px 9px;vertical-align:top;text-align:left}th{background:#f6f6f6}
.wide{overflow-x:auto}.cap{font-weight:600;margin:18px 0 2px}.note{font-size:13px;color:#555}.box{background:#f4f8ff;border-left:4px solid #257de0;padding:8px 16px}
.lead{border:1px dashed #999;padding:8px 16px;color:#666}.toc{background:#fafafa;border:1px solid #eee;padding:8px 16px;font-size:14px}
.notation h3{font-size:14px}.notation table{font-size:13px}.f{background:#fafafa;border:1px solid #eee;padding:8px 12px;margin:8px 0;font-size:15px}.chart{width:100%}"""


def pc(x: float, k: int = 1) -> str:
    return f"{100 * x:.{k}f}%"


def tbl(head: list, rows: list, label: str, note: str = "") -> str:
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    n = f"<p class='note'>{note}</p>" if note else ""
    return f"<p class='cap'>{label}</p><div class='wide'><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>{n}"


def notation(rows: list) -> str:
    h = "".join(f"<th>{x}</th>" for x in ("符号", "读法", "意思（白话）", "单位", "例子（真实数字）"))
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<section class='notation'><h3>符号说明</h3><div class='wide'><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div></section>"


def plot(
    ident: str, data: list, layout: dict, height: int, title: str, note: str = ""
) -> str:
    base = {
        "height": height,
        "margin": {"l": 10, "r": 20, "t": 10, "b": 46},
        "paper_bgcolor": "#fff",
        "plot_bgcolor": "#fff",
        "font": {
            "family": "-apple-system, PingFang SC, sans-serif",
            "size": 13,
            "color": INK,
        },
        "hoverlabel": {"bgcolor": "#fff", "font": {"color": INK}},
        "legend": {"orientation": "h", "y": 1.08, "x": 0},
        "barmode": "overlay",
    }
    merged = {**base, **layout}
    for axis in ("xaxis", "yaxis"):
        merged[axis] = {
            "gridcolor": GRID,
            "zeroline": False,
            "automargin": True,
            **merged.get(axis, {}),
        }
    js = json.dumps([data, merged], ensure_ascii=False)
    n = f"<p class='note'>{note}</p>" if note else ""
    return (
        f"<p class='cap'>{title}</p><div id='{ident}' class='chart'></div>"
        f"<script>(function(){{var p={js};Plotly.newPlot('{ident}',p[0],p[1],{{displayModeBar:false,responsive:true}})}})()</script>{n}"
    )


def vline(x: float, text: str) -> tuple:
    shape = {
        "type": "line",
        "x0": x,
        "x1": x,
        "yref": "paper",
        "y0": 0,
        "y1": 1,
        "line": {"color": INK, "width": 1, "dash": "dash"},
    }
    label = {
        "x": x,
        "y": 1,
        "yref": "paper",
        "text": text,
        "showarrow": False,
        "xanchor": "left",
        "xshift": 4,
        "font": {"color": MUTED, "size": 12},
    }
    return shape, label


def ranges(ident: str, rows: list, title: str, note: str) -> str:
    """``rows``: name, worst, p10, recorded, p90, best, all as fractions."""
    names = [r[0] for r in rows][::-1]
    rows = rows[::-1]
    hover = [
        f"{n}<br>全往坏处 {pc(w)} · 全往好处 {pc(b)}<br>随机组合的八成 {pc(lo)} 到 {pc(hi)}<br>原来写的 {pc(r)}"
        for n, w, lo, r, hi, b in rows
    ]
    thin = {
        "type": "bar",
        "orientation": "h",
        "y": names,
        "base": [100 * r[1] for r in rows],
        "x": [100 * (r[5] - r[1]) for r in rows],
        "width": 0.12,
        "marker": {"color": "#c9d9ee"},
        "name": "全往坏处到全往好处",
        "text": None,
        "customdata": hover,
        "hovertemplate": "%{customdata}<extra></extra>",
    }
    thick = {
        "type": "bar",
        "orientation": "h",
        "y": names,
        "base": [100 * r[2] for r in rows],
        "x": [100 * (r[4] - r[2]) for r in rows],
        "width": 0.42,
        "marker": {"color": BLUE},
        "name": "300 种随机组合的中间八成",
        "customdata": hover,
        "hovertemplate": "%{customdata}<extra></extra>",
    }
    dot = {
        "type": "scatter",
        "mode": "markers",
        "y": names,
        "x": [100 * r[3] for r in rows],
        "marker": {"size": 12, "color": ORANGE, "line": {"color": "#fff", "width": 2}},
        "name": "原来写的一个数",
        "customdata": hover,
        "hovertemplate": "%{customdata}<extra></extra>",
    }
    shape, label = vline(LINE, "开跑线 10%")
    return plot(
        ident,
        [thin, thick, dot],
        {
            "shapes": [shape],
            "annotations": [label],
            "xaxis": {"title": {"text": "达标机会（%）"}, "range": [0, 92]},
        },
        90 + 80 * len(rows),
        title,
        note,
    )


def tornado(
    ident: str, base: float, rows: list, title: str, note: str, top: float
) -> str:
    """``rows``: label, low-end text, low-end chance, high-end text, high-end chance; widest first. None = no such end."""
    rows = rows[::-1]
    names, data = [r[0] for r in rows], []
    for which, colour, name in ((1, ORANGE, "范围的低端"), (3, BLUE, "范围的高端")):
        keep = [r for r in rows if r[which + 1] is not None]
        data.append(
            {
                "type": "bar",
                "orientation": "h",
                "y": [r[0] for r in keep],
                "base": [100 * base] * len(keep),
                "x": [100 * (r[which + 1] - base) for r in keep],
                "width": 0.6,
                "marker": {"color": colour},
                "name": name,
                "customdata": [[r[which], pc(r[which + 1])] for r in keep],
                "hovertemplate": "%{y}<br>改成 %{customdata[0]}：机会 %{customdata[1]}<extra></extra>",
            }
        )
    shape, label = vline(LINE, "开跑线 10%")
    middle = {
        **shape,
        "x0": 100 * base,
        "x1": 100 * base,
        "line": {"color": MUTED, "width": 1},
    }
    layout = {
        "shapes": [middle, shape],
        "annotations": [label],
        "xaxis": {"title": {"text": "达标机会（%）"}, "range": [0, 100 * top]},
        "yaxis": {"categoryorder": "array", "categoryarray": names},
    }
    return plot(ident, data, layout, 110 + 27 * len(rows), title, note)


def histogram(ident: str, groups: list, title: str, note: str) -> str:
    """``groups``: name, colour, chances. One panel, steps of 5 points, share of worlds."""
    data = []
    for name, colour, values in groups:
        edges = list(range(0, 80, 5))
        share = [
            100
            * sum(e <= 100 * v < e + 5 or (e == 75 and 100 * v >= 80) for v in values)
            / len(values)
            for e in edges
        ]
        data.append(
            {
                "type": "bar",
                "x": [e + 2.5 for e in edges],
                "y": share,
                "name": name,
                "marker": {"color": colour},
                "customdata": [[e, e + 5] for e in edges],
                "hovertemplate": "机会在 %{customdata[0]}%–%{customdata[1]}%：占 %{y:.0f}% 的假世界<extra>"
                + name
                + "</extra>",
            }
        )
    shape, label = vline(LINE, "开跑线 10%")
    return plot(
        ident,
        data,
        {
            "barmode": "group",
            "bargap": 0.15,
            "shapes": [shape],
            "annotations": [label],
            "xaxis": {"title": {"text": "一个假世界里的达标机会（%）"}},
            "yaxis": {"title": {"text": "占多少假世界（%）"}},
        },
        360,
        title,
        note,
    )


def reliability(ident: str, series: list, title: str, note: str) -> str:
    """``series``: name, colour, symbol, list of (said, passed, windows, low, high)."""
    data = [
        {
            "type": "scatter",
            "mode": "lines",
            "x": [0, 50],
            "y": [0, 50],
            "line": {"color": MUTED, "width": 1, "dash": "dash"},
            "name": "说多少就过多少",
            "hoverinfo": "skip",
        }
    ]
    for name, colour, symbol, pts in series:
        data.append(
            {
                "type": "scatter",
                "mode": "markers",
                "x": [100 * p[0] for p in pts],
                "y": [100 * p[1] for p in pts],
                "error_y": {
                    "type": "data",
                    "symmetric": False,
                    "array": [100 * (p[4] - p[1]) for p in pts],
                    "arrayminus": [100 * (p[1] - p[3]) for p in pts],
                    "color": colour,
                    "thickness": 1.5,
                    "width": 4,
                },
                "marker": {
                    "size": 12,
                    "color": colour,
                    "symbol": symbol,
                    "line": {"color": "#fff", "width": 2},
                },
                "name": name,
                "customdata": [p[2] for p in pts],
                "hovertemplate": "我们说 %{x:.0f}%，真过了 %{y:.0f}%（%{customdata} 段）<extra>"
                + name
                + "</extra>",
            }
        )
    return plot(
        ident,
        data,
        {
            "xaxis": {"title": {"text": "我们的方法说的机会（%）"}, "range": [0, 50]},
            "yaxis": {"title": {"text": "真过了的比例（%）"}, "range": [0, 80]},
        },
        420,
        title,
        note,
    )


def intervals(ident: str, rows: list, title: str, note: str) -> str:
    """``rows``: name, value, low, high, windows."""
    rows = rows[::-1]
    data = [
        {
            "type": "scatter",
            "mode": "markers",
            "y": [f"{r[0]}（{r[4]} 段）" for r in rows],
            "x": [r[1] for r in rows],
            "error_x": {
                "type": "data",
                "symmetric": False,
                "array": [r[3] - r[1] for r in rows],
                "arrayminus": [r[1] - r[2] for r in rows],
                "color": BLUE,
                "thickness": 2,
                "width": 5,
            },
            "marker": {
                "size": 11,
                "color": BLUE,
                "line": {"color": "#fff", "width": 2},
            },
            "customdata": [[r[2], r[3]] for r in rows],
            "hovertemplate": "%{y}<br>打折系数 %{x:.2f}，九成区间 %{customdata[0]:.2f} 到 %{customdata[1]:.2f}<extra></extra>",
            "showlegend": False,
        }
    ]
    one, a = vline(1.0, "不打折")
    half, b = vline(0.5, "对折")
    return plot(
        ident,
        data,
        {
            "shapes": [one, half],
            "annotations": [a, b],
            "xaxis": {"title": {"text": "打折系数：后来的夏普 ÷ 事前的夏普"}},
        },
        110 + 46 * len(rows),
        title,
        note,
    )


def lead_box(page: Path) -> str:
    """The research lead's box as it stands in the saved page, so a rebuild keeps it. Empty until the lead writes one."""
    if not page.exists():
        return ""
    found = re.search(
        r'<section id="lead-note".*?</section>', page.read_text(), flags=re.S
    )
    return found.group(0) if found else ""

# 2026-12-13: created by researcher event-flows (lead goal G119, theme rate-shock).
"""Draws the episode review from the saved numbers in ``data/``: README tables, interactive page, pictures.

    PYTHONPATH=. python knowledge/studies/2026-12-13_rate_shock_episodes/report.py [--pictures]

``README.md`` is the one text. This script fills its tables (between ``<!-- table:x -->`` and ``<!-- /table -->``),
then renders it as ``report/2026-12-13_IDEA-092_实际利率跳升时底仓的亏损_事件研究.html`` with each picture replaced by the same chart in interactive form and each
``<!-- charts:x -->`` by that episode's daily charts. ``--pictures`` photographs the page's charts (Playwright) for
GitHub and email. The daily charts are drawn by goal G116's event-study module, so a re-run needs it on the branch.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import html
import json
import re
from pathlib import Path
from typing import Callable, Dict, List, Tuple
from urllib.parse import urljoin

import mistune
import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs
from plotly.subplots import make_subplots

from alpha_research.backtests.reporting.event_study.book import Window
from alpha_research.backtests.reporting.event_study.panels import (
    Line,
    Mark,
    Panel,
    Phase,
    Study,
)
from alpha_research.backtests.reporting.event_study.render import figure
from alpha_research.backtests.reporting.ml_deliverable.page import render_math
from knowledge.shared.notation import notation_table

HERE = Path(__file__).resolve().parent
DATA, OUT, README = HERE / "data", HERE / "report", HERE / "README.md"
RESULTS = json.loads((DATA / "results.json").read_text())

BLACK, GREEN, ORANGE, BLUE = "#000000", "#009E73", "#D55E00", "#0072B2"
AMBER, PINK, SKY, GREY, INK = "#E69F00", "#CC79A7", "#56B4E9", "#777777", "#374151"
BOOKS = (
    ("core", "plain book", BLACK),
    ("gated", "recorded book", GREEN),
    ("60/40", "60/40", ORANGE),
    ("SPY", "SPY", BLUE),
)
CLASSES = (
    ("equity", "stocks", BLUE),
    ("rates", "Treasuries", ORANGE),
    ("inflation", "TIPS", GREEN),
    ("credit", "credit", AMBER),
    ("commodity", "commodities", PINK),
)
NAMES = {key: label for key, label, _ in CLASSES}
SHOCKS = ("2013", "2018", "2021", "2022", "2023")
SIGNALS = {
    "real yield up 25 bp in 21 sessions": "real yield up 0.25 points in a month",
    "real yield higher than 63 sessions ago": "real yield higher than three months ago",
    "breakeven inflation higher than 63 sessions ago": "breakeven inflation higher than three months ago",
    "SPY and IEF move together (60-session correlation above 0)": "stocks and Treasuries moving together",
}
#: dotted lines on the daily charts; days from the calendar of official releases in the lake
MARKS = {
    "2013": [("2013-05-22", "Fed chair's hint"), ("2013-06-19", "Fed meeting")],
    "2018": [("2018-02-02", "jobs report")],
    "2021": [("2021-02-25", "real yield +0.19"), ("2021-03-17", "Fed meeting")],
    "2022": [
        ("2022-03-16", "first rate rise"),
        ("2022-06-10", "inflation report"),
        ("2022-09-21", "Fed meeting"),
    ],
    "2023": [("2023-09-20", "Fed meeting")],
    "2014_16": [],
}
#: the page is sent on its own, so its links name the repository; README.md is written with relative ones
BLOB = (
    "https://github.com/wangzl-eric/Invest_strategy/blob/main/knowledge/studies/"
    + HERE.name
    + "/"
)
FONT = dict(
    family='system-ui,-apple-system,"PingFang SC",sans-serif', size=12, color=INK
)


def num(value: float, digits: int = 1, sign: bool = False) -> str:
    """A number with a true minus sign; blank stays blank."""
    if value is None or pd.isna(value):
        return ""
    return f"{value:{'+' if sign else ''},.{digits}f}".replace("-", "−")


def day(text: str) -> str:
    at = pd.Timestamp(text)
    return f"{at.day} {at:%b %Y}"


# ---------------------------------------------------------------------------
# Tables of the README
# ---------------------------------------------------------------------------


def grid(head: List[str], rows: List[List[str]]) -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return "\n".join(lines + ["| " + " | ".join(r) + " |" for r in rows])


def table_episodes() -> str:
    rows = []
    for key in (*SHOCKS, "2014_16"):
        e = RESULTS["episodes"][key]
        m, core, gated = e["moves"], e["books"]["core"], e["books"]["gated"]
        loss = sorted(core["by_sleeve"].items(), key=lambda x: x[1])
        parts = ", ".join(
            f"{NAMES[s]} {num(v, 2, True)}" for s, v in loss if s in NAMES
        )
        rows.append(
            [
                f"{day(e['window'][0])} to {day(e['window'][1])} ({e['trading_days'] - 1} sessions)",
                f"{num(m['DGS10'] / 100, 2, True)} / {num(m['DFII10'] / 100, 2, True)} / {num(m['T10YIE'] / 100, 2, True)}",
                f"{num(core['return'], 1, True)}%",
                f"{num(gated['return'], 1, True)}%",
                f"{num(e['sixty_forty'], 1, True)}%",
                f"{num(e['spy'], 1, True)}%",
                parts,
            ]
        )
    head = [
        "stretch",
        "10-year yield / real / breakeven, points",
        "plain book",
        "recorded book",
        "60/40",
        "SPY",
        "plain book by sleeve, points",
    ]
    return grid(head, rows)


def table_scale(scale: str) -> str:
    perf = RESULTS["performance"]
    part = [perf[scale][key] for key, *_ in BOOKS]
    rows = [
        ["return over cash times", *(num(p["k"], 2) for p in part)],
        ["volatility", *(num(p["vol"]) + "%" for p in part)],
        ["return over cash, a year", *(num(p["excess"], 2) + "%" for p in part)],
        ["deepest fall", *(num(p["max_drawdown"]) + "%" for p in part)],
        [
            "return over cash / deepest fall",
            *(num(p["calmar_excess"], 2) for p in part),
        ],
        ["2022", *(num(p["return_2022"], 1, True) + "%" for p in part)],
        ["skew, monthly", *(num(p["skew_monthly"], 2, True) for p in part)],
    ]
    if scale == "vol_10":
        rows.insert(2, ["Sharpe", *(num(p["sharpe"], 2) for p in part)])
    return grid(["", *(label for _, label, _ in BOOKS)], rows)


def table_worst() -> str:
    rows = [
        [
            f"{day(s['peak'])} to {day(s['trough'])}",
            f"{num(s['depth'])}%",
            *(
                num(s[k] / 100, 2, True)
                for k in ("real_bp", "nominal_bp", "breakeven_bp")
            ),
            s["regained"] if s["regained"] == "not yet" else day(s["regained"]),
        ]
        for s in RESULTS["worst_core"]["stretches"]
    ]
    return grid(
        [
            "high to low",
            "plain book",
            "real yield, points",
            "10-year yield",
            "breakeven",
            "new high",
        ],
        rows,
    )


def table_signals() -> str:
    seen = pd.read_csv(DATA / "signals_seen.csv").set_index("signal")
    rows = []
    for name, label in SIGNALS.items():
        s = seen.loc[name]
        rows.append(
            [
                label,
                f"{s.share_of_days_on:.0%}",
                f"{int(s.on_at_low)} of {int(s.shocks)}",
                f"{int(s.on_later)}",
                num(s.median_sessions_late, 0),
                f"{s.median_share_gone:.0%}",
                f"{int(s.never)}",
            ]
        )
    head = [
        "sign",
        "share of all days on",
        "already on at the low",
        "came on later",
        "sessions late, median",
        "share of the rise gone by then, median",
        "never came on",
    ]
    return grid(head, rows)


def table_signs_in_episodes() -> str:
    rows = []
    for name, label in SIGNALS.items():
        row = [label]
        for key in SHOCKS:
            s = RESULTS["episodes"][key]["signals"][name]
            if s["at_start"]:
                row.append("on from the start")
            elif s["first_on"]:
                at = pd.Timestamp(s["first_on"])
                row.append(f"{at.day} {at:%b}, {min(s['gone'], 1):.0%} gone")
            else:
                row.append("never")
        rows.append(row)
    return grid(["sign", *(RESULTS["episodes"][k]["title"] for k in SHOCKS)], rows)


TABLES: Dict[str, Callable[[], str]] = {
    "episodes": table_episodes,
    "vol_10": lambda: table_scale("vol_10"),
    "maxdd_10": lambda: table_scale("maxdd_10"),
    "worst": table_worst,
    "signals": table_signals,
    "signs_in_episodes": table_signs_in_episodes,
}


def fill(text: str) -> str:
    for key, make in TABLES.items():
        spot = re.compile(rf"(<!-- table:{key} -->\n).*?(<!-- /table -->)", re.S)
        if not spot.search(text):
            raise ValueError(f"README.md has no place for table {key}")
        text = spot.sub(lambda m: f"{m[1]}\n{make()}\n\n{m[2]}", text)
    return text


# ---------------------------------------------------------------------------
# Summary charts
# ---------------------------------------------------------------------------


def base_layout(height: int, **more) -> dict:
    return {
        "template": "none",
        "height": height,
        "font": FONT,
        "hoverlabel": {"namelength": -1},
        "legend": {
            "orientation": "h",
            "x": 0,
            "y": 1.0,
            "yanchor": "bottom",
            "font": {"size": 12},
        },
        "margin": {"l": 62, "r": 16, "t": 44, "b": 48},
        **more,
    }


def chart_shocks() -> go.Figure:
    """One row per jump of the real yield: what the two books and the 60/40 returned inside it."""
    t = pd.read_csv(DATA / "shocks.csv", parse_dates=["low", "high"]).dropna(
        subset=["core"]
    )
    rows = [
        (f"{a:%b %Y}" if f"{a:%b %Y}" == f"{b:%b %Y}" else f"{a:%b %Y} to {b:%b %Y}")
        + f", +{p / 100:.1f}"
        for a, b, p in zip(t.low, t.high, t.real_bp)
    ]
    fig = go.Figure()
    edge = t[["core", "gated", "sixty_forty"]]
    for name, lo, hi in zip(rows, edge.min(axis=1), edge.max(axis=1)):
        fig.add_shape(
            type="line",
            x0=lo,
            x1=hi,
            y0=name,
            y1=name,
            line=dict(color="#d1d5db", width=2),
            layer="below",
        )
    for column, label, color in (
        ("sixty_forty", "60/40", ORANGE),
        ("gated", "recorded book (trend gate)", GREEN),
        ("core", "plain book (no gate)", BLACK),
    ):
        fig.add_trace(
            go.Scatter(
                x=t[column].round(2),
                y=rows,
                mode="markers",
                name=label,
                marker=dict(color=color, size=11, line=dict(color="#fff", width=1.5)),
                hovertemplate="%{y} points<br>" + label + ": %{x:.1f}%<extra></extra>",
            )
        )
    fig.update_layout(
        base_layout(
            40 + 27 * len(rows) + 60,
            margin={"l": 182, "r": 16, "t": 44, "b": 48},
            xaxis=dict(
                title="return during the jump, %",
                gridcolor="#e7e7e7",
                zeroline=True,
                zerolinecolor="#6b7280",
                ticksuffix="%",
            ),
            yaxis=dict(autorange="reversed", tickfont=dict(size=11), showgrid=False),
        )
    )
    return fig


def chart_growth(scale: str) -> go.Figure:
    """Growth of 1 (log scale) with the fall from the last high under it."""
    curve = pd.read_csv(DATA / f"curves_{scale}.csv", index_col=0, parse_dates=True)
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.62, 0.38],
        vertical_spacing=0.05,
    )
    for key, label, color in BOOKS:
        value = curve[key]
        under = (value / value.cummax().clip(lower=1.0) - 1) * 100
        days = [f"{d:%Y-%m-%d}" for d in curve.index]
        kind = dict(
            mode="lines", line=dict(color=color, width=1.6), legendgroup=key, name=label
        )
        fig.add_trace(
            go.Scatter(x=days, y=value.round(3), hovertemplate="%{y:.2f}", **kind),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=days,
                y=under.round(2),
                showlegend=False,
                hovertemplate="%{y:.1f}%",
                **kind,
            ),
            row=2,
            col=1,
        )
    fig.update_layout(base_layout(520, hovermode="x unified"))
    fig.update_yaxes(gridcolor="#e7e7e7", zeroline=False)
    fig.update_xaxes(showgrid=False, linecolor="#9ca3af", hoverformat="%-d %b %Y")
    low = curve.min().min()
    ticks = [v for v in (0.7, 0.8, 1, 1.25, 1.5, 2, 2.5, 3, 4) if v > low * 0.9]
    fig.update_yaxes(
        title="growth of 1, log scale",
        type="log",
        tickvals=ticks,
        ticktext=[f"{v:g}" for v in ticks],
        row=1,
    )
    fig.update_yaxes(title="below the last high, %", ticksuffix="%", row=2, col=1)
    for row in (1, 2):
        fig.add_vline(
            x="2021-12-31",
            line=dict(color="#6b7280", dash="dot", width=1),
            row=row,
            col=1,
        )
    fig.add_annotation(
        x="2021-12-31", y=1, yref="y domain", text="IDEA-092's training data end", showarrow=False, xanchor="right", yanchor="top",
        font=dict(size=10, color="#6b7280"),
    )  # fmt: skip
    return fig


def chart_exposure() -> go.Figure:
    """The plain book's real-yield exposure by sleeve, and the yield itself under it."""
    t = pd.read_csv(
        DATA / "core_duration_weekly.csv", index_col=0, parse_dates=True
    ).loc["2012-03-01":"2025-03-31"]
    fig = go.Figure()
    for key, label, color in sorted(CLASSES, key=lambda c: -t[c[0]].mean()):
        fig.add_trace(
            go.Bar(
                x=[f"{d:%Y-%m-%d}" for d in t.index], y=t[key].round(2), name=label,
                marker=dict(color=color, line=dict(width=0)), hovertemplate="%{y:.2f}",
            )
        )  # fmt: skip
    fig.update_layout(
        base_layout(
            360,
            barmode="relative",
            bargap=0,
            hovermode="x unified",
            yaxis=dict(
                title="% lost per +1 point of the real yield",
                gridcolor="#e7e7e7",
                zerolinecolor="#6b7280",
            ),
            xaxis=dict(showgrid=False, hoverformat="week to %-d %b %Y"),
        )
    )
    return fig


def chart_signals() -> go.Figure:
    """One dot per jump and sign: how much of the rise was gone when the sign came on."""
    t = pd.read_csv(DATA / "signals_by_shock.csv", parse_dates=["low", "high"])
    fig = go.Figure()
    for row, (name, label) in enumerate(SIGNALS.items()):
        part = t[t.signal == name].reset_index(drop=True)
        x = (
            part.gone.clip(0, 1)
            .mul(100)
            .where(part.after > 0, 0)
            .where(part.after.notna(), 118)
        )
        order = x.groupby(x.round(-1)).cumcount()
        shift = [((k + 1) // 2) * (0.11 if k % 2 else -0.11) for k in order]
        text = [
            f"{a:%b %Y} to {b:%b %Y}: "
            + (
                "never came on"
                if pd.isna(n)
                else "already on at the low"
                if n == 0
                else f"on after {n:.0f} sessions, {g:.0%} gone"
            )
            for a, b, n, g in zip(part.low, part.high, part.after, part.gone)
        ]
        fig.add_trace(
            go.Scatter(
                x=x, y=[row + max(min(s, 0.44), -0.44) for s in shift], mode="markers", text=text, showlegend=False,
                marker=dict(size=8, color=BLUE, opacity=0.75, line=dict(color="#fff", width=1)),
                hovertemplate=f"<b>{label}</b><br>%{{text}}<extra></extra>",
            )
        )  # fmt: skip
    fig.update_layout(
        base_layout(
            420,
            margin={"l": 190, "r": 16, "t": 20, "b": 52},
            xaxis=dict(
                title="share of the jump already gone when the sign came on",
                range=[-6, 126],
                showgrid=True,
                gridcolor="#e7e7e7",
                zeroline=False,
                tickvals=[0, 25, 50, 75, 100, 118],
                ticktext=["on at<br>the low", "25%", "50%", "75%", "100%", "never"],
            ),
            yaxis=dict(
                autorange="reversed",
                tickvals=list(range(len(SIGNALS))),
                showgrid=False,
                zeroline=False,
                ticktext=["<br>".join(_wrap(v, 26)) for v in SIGNALS.values()],
            ),
        )
    )
    return fig


def _wrap(text: str, width: int) -> List[str]:
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + len(word) + 1 > width:
            lines, line = [*lines, line], word
        else:
            line = f"{line} {word}".strip()
    return [*lines, line]


SUMMARY: Dict[str, Callable[[], go.Figure]] = {
    "shocks": chart_shocks,
    "growth_vol10": lambda: chart_growth("vol_10"),
    "growth_maxdd10": lambda: chart_growth("maxdd_10"),
    "exposure": chart_exposure,
    "signals": chart_signals,
}


# ---------------------------------------------------------------------------
# Daily charts of one episode
# ---------------------------------------------------------------------------


def episode_panels(key: str) -> Tuple[Window, List[Panel]]:
    frame = pd.read_csv(DATA / f"daily_{key}.csv.gz", index_col=0, parse_dates=True)
    first = day(frame.index[0])
    window = Window(
        pd.date_range(frame.index[0], frame.index[-1], freq="D"), frame.index
    )

    def panel(title: str, unit: str, lines, digits: int = 1, suffix: str = "") -> Panel:
        drawn = [
            Line(label, window.joined(frame[c]), color)
            for c, label, color in lines
            if frame[c].notna().any()
        ]
        return Panel(
            title,
            unit,
            drawn,
            digits,
            suffix,
            "" if drawn else "No value in the lake for this window.",
        )

    indexed = f"level, {first} = 100, linear scale"
    change = f"change since {first}, hundredths of a point"
    panels = [
        panel(
            "The two books, the 60/40 and SPY, all net of costs",
            indexed,
            (("level.core", "plain book", BLACK), ("level.gated", "recorded book", GREEN),
             ("level.mix", "60/40", ORANGE), ("level.spy", "SPY", BLUE)),
        ),
        panel(
            "Treasury yields by maturity",
            change,
            (("yield.DGS2", "2-year", SKY), ("yield.DGS5", "5-year", GREEN), ("yield.DGS10", "10-year", BLUE),
             ("yield.DGS30", "30-year", ORANGE)),
            0,
        ),
        panel(
            "The 10-year yield split in two: real yield and breakeven inflation",
            change,
            (("yield.DFII10", "real yield", ORANGE), ("yield.T10YIE", "breakeven", GREEN)),
            0,
        ),
        panel(
            "Bond prices, dividends reinvested",
            indexed,
            (("price.TIP", "TIP", GREEN), ("price.IEF", "IEF", BLUE), ("price.TLT", "TLT", ORANGE),
             ("price.LQD", "LQD", AMBER), ("price.HYG", "HYG", PINK), ("price.EMB", "EMB", SKY)),
        ),
        panel(
            "Stock and commodity prices, dividends reinvested",
            indexed,
            (("price.SPY", "SPY", BLUE), ("price.EFA", "EFA", SKY), ("price.EEM", "EEM", GREEN),
             ("price.GLD", "GLD", AMBER), ("price.GSG", "GSG", PINK), ("price.USO", "USO", ORANGE)),
        ),
    ]  # fmt: skip
    for book, label in (("core", "Plain book"), ("gated", "Recorded book")):
        held = [(f"weight_{book}.{c}", n, color) for c, n, color in CLASSES] + [
            (f"weight_{book}.cash", "cash", BLACK)
        ]
        panels.append(
            panel(f"{label}: what it held", "weight, % of the book", held, 0, "%")
        )
    for book, label in (("core", "Plain book"), ("gated", "Recorded book")):
        cost = [(f"profit_{book}.{c}", n, color) for c, n, color in CLASSES]
        cost += [
            (f"profit_{book}.cash", "cash less costs", GREY),
            (f"profit_{book}.book", "the book", BLACK),
        ]
        panels.append(
            panel(
                f"{label}: running profit by sleeve; the lines add up to the book",
                f"% of the book on {first}",
                cost,
                2,
                "%",
            )
        )
    panels += [
        panel("The dollar against a broad basket", indexed, (("dollar", "dollar", GREY),)),
        panel("Do stocks and Treasuries move together? SPY and IEF, 60 sessions", "correlation; above 0 = together",
              (("corr", "correlation", BLACK),), 2),
    ]  # fmt: skip
    return window, panels


def episode_figures(key: str) -> Tuple[List[list], List[Tuple[str, dict]]]:
    """(days for the axis, [(title, figure)]) of one episode."""
    window, panels = episode_panels(key)
    start, end = (pd.Timestamp(d) for d in RESULTS["episodes"][key]["window"])
    long = len(window.calendar) > 400
    if long:
        table = pd.read_csv(DATA / "shocks.csv", parse_dates=["low", "high"])
        inside = table[
            (table.low >= window.calendar[0]) & (table.high <= window.calendar[-1])
        ]
        phases = [Phase(a, b, "red") for a, b in zip(inside.low, inside.high)]
    else:
        phases = [Phase(start, end, "red")]
    marks = [Mark(pd.Timestamp(d), label) for d, label in MARKS[key]]
    study = Study(None, window, (), phases, marks)
    closed = set(window.closed)
    out = []
    for p in panels:
        drawn = json.loads(figure(p, study).to_json())
        if (
            long
        ):  # three years: a day is under a pixel, so lines without dots, joined over closed days
            keep = [i for i, d in enumerate(window.calendar) if d not in closed]
            for trace in drawn["data"]:
                if trace.get("meta") != "label":
                    trace.update(
                        x=[trace["x"][i] for i in keep],
                        y=[trace["y"][i] for i in keep],
                        mode="lines",
                    )
                    trace["line"]["width"] = 1.5
            drawn["layout"]["shapes"] = [
                s for s in drawn["layout"]["shapes"] if s.get("fillcolor") != "#ffffff"
            ]
        elif len(window.calendar) > 120:
            for trace in drawn["data"]:
                if trace.get("meta") != "label":
                    trace["marker"]["size"] = 3
                    trace["line"]["width"] = 1.5
        drawn["layout"].pop("template", None)
        values = [v for line in p.lines for v in line.values.dropna()]
        if marks and values:  # room above the lines for the names of the marks
            low, high = min(values), max(values)
            pad = (high - low or 1.0) * 0.05
            drawn["layout"]["yaxis"]["range"] = [low - pad, high + 3 * pad]
        out.append((p.title, drawn))
    days = [
        [f"{d:%Y-%m-%d}", label, int(d in closed), d.weekday()]
        for d, label in zip(window.calendar, window.labels())
    ]
    if long:
        days = [
            [
                iso,
                f"{pd.Timestamp(iso):%b %Y}" if iso[8:] == "01" else "",
                0,
                0 if iso[8:] == "01" else 1,
            ]
            for iso, *_ in days
        ]
    return days, out


def loss_rows(key: str) -> str:
    """The page's table of loss by holding, both books."""
    t = pd.read_csv(DATA / "loss_by_holding.csv", dtype={"episode": str})
    t = t[t.episode == key]
    out = []
    for r in t.to_dict("records"):
        both = [r["core profit, % of the book"], r["gated profit, % of the book"]]
        if all(pd.isna(v) for v in both):
            continue
        sleeve = (
            {**NAMES, "cash": "cash"}.get(r["sleeve"], "")
            if isinstance(r["sleeve"], str)
            else ""
        )
        cells = [r["holding"], sleeve, num(r["price change %"], 1, True)]
        for book in ("core", "gated"):
            first, last = (
                r[f"{book} weight, first day %"],
                r[f"{book} weight, last day %"],
            )
            cells += [
                f"{num(first)} → {num(last)}" if pd.notna(first) else "",
                num(r[f"{book} profit, % of the book"], 2, True),
            ]
        out.append(
            "<tr>"
            + "".join(
                f"<td{' class=n' if i > 1 else ''}>{html.escape(str(c))}</td>"
                for i, c in enumerate(cells)
            )
            + "</tr>"
        )
    head = [
        "holding",
        "sleeve",
        "price, %",
        "plain book: weight, %",
        "profit, points",
        "recorded book: weight, %",
        "profit, points",
    ]
    return (
        '<div class="scroll"><table><tr>'
        + "".join(f"<th>{h}</th>" for h in head)
        + "</tr>"
        + "".join(out)
        + "</table></div>"
    )


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------


def packed(text: str) -> str:
    return base64.b64encode(gzip.compress(text.encode(), 9, mtime=0)).decode()


# (symbol, how to read it, plain meaning, unit, an example from this study)
NOTATION = [
    (r"w_i", "w i", "第 i 只基金的资金权重，同一组里波动越小权重越大", "占比", "单只上限 25%"),
    (r"\sigma_i", "sigma i", "第 i 只基金最近 63 天收益的波动", "%", "—"),
    (r"w_s(\Sigma w)_s", "w s 乘 Sigma w 的第 s 项", "第 s 组基金带来的风险份额；五组相等", "方差", "—"),
    (r"\Sigma", "大 Sigma", "最近 252 天各基金收益的协方差矩阵", "方差", "—"),
    (
        r"\mathrm{clip}(z_i, 0, 2)/2",
        "clip z i 除以 2",
        "把趋势分数截到 0 和 2 之间再除以 2，得到 0 到 1 的乘数",
        "0 到 1",
        "趋势向下时为 0",
    ),
    (r"z_i", "z i", "第 i 只基金 8 到 320 天趋势信号的平均", "无单位", "—"),
    (r"\beta_i", "beta i", "实际利率变化一个点时，这只基金当天收益的变化（最近 252 天）", "% / 点", "—"),
    (r"D", "D", "实际利率上升一个点时整个组合亏掉的百分比", "%", "不择时底仓平均 3.4"),
]


def notation() -> str:
    table = notation_table(NOTATION, delim=("$", "$"))
    return re.sub(r"\$([^$<>]+)\$", lambda m: _formula(m[1]), table)


def build(text: str) -> str:
    """The README as one self-contained page: no network, charts drawn when they come into view."""
    charts: Dict[str, dict] = {
        name: json.loads(make().to_json()) for name, make in SUMMARY.items()
    }
    for chart in charts.values():
        chart["layout"].pop("template", None)
    groups: Dict[str, dict] = {}

    def summary(match: re.Match) -> str:
        name = match["name"]
        return f'<figure><figcaption>{match["alt"]}</figcaption><div class="plot" data-chart="{name}"></div></figure>'

    def episode(match: re.Match) -> str:
        key = match[1]
        days, figures = episode_figures(key)
        groups[key] = {"days": days, "figures": [f for _, f in figures]}
        boxes = "".join(
            f'<figure><figcaption>{html.escape(title)}</figcaption><div class="plot" data-group="{key}" data-n="{n}"></div></figure>'
            for n, (title, _) in enumerate(figures)
        )
        window = [f"{d:%Y-%m-%d}" for d in episode_panels(key)[0].sessions]
        note = (
            f"Daily closes, {day(window[0])} to {day(window[-1])}, {len(window)} trading days; at this length a day is "
            "narrower than a dot, so the lines are joined over closed days. Red bands: the jumps of the real yield."
            if len(days) > 400
            else f"Daily on a calendar axis, {day(window[0])} to {day(window[-1])}: {len(days)} calendar days, {len(window)} "
            "trading days, one dot each. Closed days are blank and break the line. Red band: the stretch measured."
        )
        return (
            f'<details class="daily"><summary>{len(figures)} daily charts and the loss by holding</summary>'
            f'<p class="note">{note} A blank on a trading day is a missing value. Drag to zoom all charts of this stretch, '
            f'double-click to go back; click a name to hide its line.</p><div class="grid">{boxes}</div>{loss_rows(key)}</details>'
        )

    here, there = (
        re.search(r"The same text with hover.*?browser\)\.", text)[0],
        "Drag on a chart to zoom, double-click to go back.",
    )
    body = mistune.create_markdown(
        escape=False, plugins=["table", "math", "strikethrough"]
    )(text.replace(here, there))
    body = re.sub(
        r'href="(?!https?:|#)([^"]+)"', lambda m: f'href="{urljoin(BLOB, m[1])}"', body
    )
    body = re.sub(
        r'<p><img src="report/(?P<name>\w+)\.png" alt="(?P<alt>[^"]*)"\s*/?></p>',
        summary,
        body,
    )
    body = re.sub(r"<!-- charts:(\w+) -->", episode, body)
    body = re.sub(
        r'<span class="math">\\\((.+?)\\\)</span>',
        lambda m: _formula(m[1]),
        body,
        flags=re.S,
    )
    body = re.sub(
        r'<div class="math">\$\$\n?(.+?)\n?\$\$</div>',
        lambda m: f"<p>{_formula(m[1])}</p>",
        body,
        flags=re.S,
    )
    body = re.sub(
        r"(<table>.*?</table>)", r'<div class="scroll">\1</div>', body, flags=re.S
    )
    if "<img" in body or 'class="math"' in body or "$" in re.sub(r"<[^>]+>", "", body):
        raise ValueError(
            "a picture or a formula of README.md was not turned into its interactive form"
        )
    missing = set(SUMMARY) - set(re.findall(r'data-chart="(\w+)"', body))
    if missing:
        raise ValueError(f"README.md does not show {', '.join(sorted(missing))}")
    title = re.search(r"^# (.+)$", text, re.M)[1]
    figures = packed(
        json.dumps({"charts": charts, "groups": groups}, separators=(",", ":"))
    )
    at = "<h2>The same volatility"  # the symbols stand under the formulas of the two books
    assert body.count(at) == 1
    body = body.replace(at, notation() + at)
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{html.escape(title)}</title><style>{(HERE / 'page.css').read_text()}</style></head><body><main>{body}</main>"
        f'<script>const FIGURES="{figures}";const PLOTLY="{packed(get_plotlyjs())}";{(HERE / "page.js").read_text()}</script>'
        "</body></html>\n"
    )


def _formula(latex: str) -> str:
    svg = render_math(html.unescape(latex).strip())
    size = {
        k: float(re.search(rf'{k}="([\d.]+)pt"', svg)[1]) for k in ("width", "height")
    }
    svg = re.sub(
        r'(width|height)="[\d.]+pt"',
        lambda m: f'{m[1]}="{size[m[1]] * 0.86:.1f}"',
        svg,
        count=2,
    )
    return f'<span class="formula" role="img" aria-label="{html.escape(latex, quote=True)}">{svg}</span>'


def take_pictures(page: Path) -> None:
    """The summary charts as PNG, photographed from the page itself."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome"
        )  # the installed Chrome, with an empty profile
        tab = browser.new_page(
            viewport={"width": 980, "height": 900}, device_scale_factor=2
        )
        tab.goto(page.as_uri())
        for name in SUMMARY:
            spot = tab.locator(f'.plot[data-chart="{name}"]')
            spot.scroll_into_view_if_needed()
            tab.wait_for_selector(f'.plot[data-chart="{name}"][data-drawn="1"]')
            tab.wait_for_timeout(300)
            spot.screenshot(path=str(OUT / f"{name}.png"))
        browser.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--pictures",
        action="store_true",
        help="also photograph the summary charts (needs Playwright)",
    )
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    text = fill(README.read_text(encoding="utf-8"))
    README.write_text(text, encoding="utf-8")
    page = OUT / "2026-12-13_IDEA-092_实际利率跳升时底仓的亏损_事件研究.html"
    # the drawn formulas leave spaces at line ends, which the repo's whitespace hook would strip later
    page.write_text(re.sub(r"[ \t]+\n", "\n", build(text)), encoding="utf-8")
    if args.pictures:
        take_pictures(page)
    print(f"{page.relative_to(HERE)}: {page.stat().st_size / 1024:,.0f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

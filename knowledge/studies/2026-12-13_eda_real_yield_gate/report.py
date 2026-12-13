# 2026-12-13: created by researcher event-flows (lead goal G119, card IDEA-092).
"""Draws the EDA from its saved numbers: the tables of ``eda.md``, the interactive page and its pictures.

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_real_yield_gate/report.py [--pictures]

``eda.md`` is the one text. This script fills its tables (between ``<!-- table:x -->`` and ``<!-- /table -->``; the
implication table is ``eda fill``'s), then renders it as ``report/index.html`` with each picture replaced by the same
chart in interactive form. ``--pictures`` photographs those charts (Playwright) for GitHub and email. Nothing is
computed from market data here. The page's style and script are those of the rate-shock review beside this folder. The
round trips day by day are drawn by goal G116's event-study module, so a re-run needs it on the branch (PR 281).
"""

from __future__ import annotations

import argparse
import base64
import gzip
import html
import json
import re
from pathlib import Path
from typing import Callable, Dict, List, Sequence
from urllib.parse import urljoin

import mistune
import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs
from plotly.subplots import make_subplots

from alpha_research.backtests.reporting.ml_deliverable.page import render_math

HERE = Path(__file__).resolve().parent
DATA, OUT, TEXT = HERE / "data", HERE / "report", HERE / "eda.md"
REVIEW = HERE.parent / "2026-12-13_rate_shock_episodes"
#: the page is sent on its own, so its links name the repository; eda.md is written with relative ones
BLOB = (
    "https://github.com/wangzl-eric/Invest_strategy/blob/main/knowledge/studies/"
    + HERE.name
    + "/"
)

BLACK, GREEN, ORANGE, BLUE = "#000000", "#009E73", "#D55E00", "#0072B2"
AMBER, PINK, SKY = "#E69F00", "#CC79A7", "#56B4E9"
GREY, INK, GRID = "#777777", "#374151", "#e7e7e7"
FONT = dict(
    family='system-ui,-apple-system,"PingFang SC",sans-serif', size=12, color=INK
)
BOOKS = (
    ("core", "plain book", BLACK),
    ("gated", "recorded book", GREEN),
    ("60/40", "60/40", ORANGE),
    ("SPY", "SPY", BLUE),
)
LOOKS = (
    ("p7_1", "10-year Treasury, 1963 to 2002"),
    ("p7_2", "plain book's bond funds, 2012 to 2021"),
)
PROXIES = {
    "rates_falling": "yields falling (10-year down more than 0.50 in 63 sessions)",
    "vol_spike": "volatility spike (VIX above 1.5 times its 21-session low)",
    "qe_expanding": "Fed buying (balance sheet up more than 2% in 13 weeks)",
    "hiking_cycle": "Fed hiking (funds rate up more than 0.75 in 126 sessions)",
    "rates_rising": "yields rising (10-year up more than 0.50 in 63 sessions)",
}


FUNDS = (
    ("TIP", GREEN),
    ("EMB", SKY),
    ("LQD", AMBER),
    ("TLT", ORANGE),
    ("HYG", PINK),
    ("IEF", BLUE),
    ("SHY", GREY),
)
#: round trips drawn day by day: picture name -> (the key in the saved files, dotted lines); Fed dates from the official
#: calendar in the lake
TRIPS = {
    "trip_2020": (
        "2020",
        (("2020-03-15", "Fed cuts"), ("2020-03-23", "Fed: unlimited buying")),
    ),
    "trip_2017": ("2017", (("2017-03-15", "Fed raises rates"),)),
    "trip_2018": (
        "2018",
        (("2018-09-26", "Fed raises rates"), ("2018-11-08", "Fed meeting")),
    ),
}


def load(name: str) -> dict:
    return json.loads((DATA / name).read_text())


def num(value, digits: int = 1, sign: bool = False) -> str:
    """A number with a true minus sign; blank stays blank."""
    if value is None or pd.isna(value):
        return ""
    return f"{value:{'+' if sign else ''},.{digits}f}".replace("-", "−")


def grid(head: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return "\n".join(
        lines + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    )


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------


def small(p: float) -> str:
    return "under 0.001" if p < 0.001 else num(p, 3)


def table_looks() -> str:
    """The three readings of each look, side by side."""
    looks = [load(f"look_{key}.json") for key, _ in LOOKS]
    of = ("the position", "the book")
    rows = [
        ["return a day while held, minus return a day while out", *(f"{num(r['recorded']['slope'] * 1e4, 1, True)} bp of {w}" for r, w in zip(looks, of))],
        ["**1.** recorded test: t, one-sided p", *(f"{num(r['recorded']['t'], 2)}, {small(r['recorded']['p_value'])}" for r in looks)],
        ["**2.** of 2,000 copies of the rule moved to random dates, how many did as well", *(f"{r['placebo']['p'] * 2000:,.0f}" for r in looks)],
        ["**3.** round trips: t, one-sided p of their payoffs", *(f"{num(r['round_trips']['t'], 2)}, {small(r['round_trips']['p'])}" for r in looks)],
        ["mean payoff of a round trip", *(f"{num(r['round_trips']['mean'] * 100, 2, True)}% of {w}" for r, w in zip(looks, of))],
        ["round trips that paid", *(f"{r['round_trips']['share_positive'] * r['round_trips']['n']:.0f} of {r['round_trips']['n']}" for r in looks)],
        ["Sharpe of these bonds held all the time / with the rule", *(f"{num(r['information_ratio']['sharpe_held'], 2)} / {num(r['information_ratio']['sharpe_gated'], 2)}" for r in looks)],
        ["information ratio of the rule over holding", *(num(r["information_ratio"]["ratio"], 2) for r in looks)],
        ["verdict in the plan's words", *(f"**{r['word']}**" for r in looks)],
    ]  # fmt: skip
    return grid(["", *(label for _, label in LOOKS)], rows)


def table_split() -> str:
    """Mean payoff of a round trip, cut four ways. Shown without a claim."""
    looks = [load(f"look_{key}.json") for key, _ in LOOKS]

    def cells(pick: Callable[[dict], dict]) -> List[str]:
        got = []
        for r in looks:
            part = pick(r) or {}
            got.append(
                f"{num(part['mean'] * 100, 2, True)}% ({part['n']})"
                if part.get("n")
                else ""
            )
        return got

    rows = []
    for decade in sorted({d for r in looks for d in r["by_decade"]}):
        rows.append(
            [f"alarm in the {decade}s", *cells(lambda r: r["by_decade"].get(decade))]
        )
    for who in ("2-year", "10-year"):
        rows.append(
            [f"rise led by the {who} yield", *cells(lambda r: r["by_leader"].get(who))]
        )
    for name, label in PROXIES.items():
        for state, word in (("1.0", ""), ("0.0", "not: ")):
            row = cells(lambda r: r["by_proxy"].get(name, {}).get(state))
            if any(row):
                rows.append([word + label, *row])
    return grid(["", *(label for _, label in LOOKS)], rows)


def table_path() -> str:
    """The bonds' return after an alarm beside their return after any day of the same years."""
    usual = load("panels.json")["P1"]["return_over_cash_from_any_day"]
    looks = [
        (load(f"look_{key}.json")["excess_after_alarm"], usual[key]) for key, _ in LOOKS
    ]

    def cell(part: dict) -> str:
        return f"{num(part['mean'] * 100, 2, True)}% ({part['share_negative']:.0%})"

    rows = []
    for k in next(iter(usual.values())):
        rows.append([f"{k} sessions"])
        for after, always in looks:
            rows[-1] += [cell(after[k]), cell(always[k])]
    head = ["sessions later"]
    for _, label in LOOKS:
        head += [f"{label}: after an alarm", "after any day"]
    return grid(head, rows)


def table_decades() -> str:
    rows = [
        [
            era if i == 0 else "",
            decade,
            num(p["years"]),
            p["alarms"],
            num(p["a_year"], 1),
            f"{p['share_out']:.0%}",
        ]
        for era, part in load("panels.json")["P4"]["by_decade"].items()
        for i, (decade, p) in enumerate(part.items())
    ]
    return grid(
        [
            "rule on",
            "decade",
            "years",
            "alarms",
            "alarms a year",
            "share of sessions out",
        ],
        rows,
    )


def table_proxies() -> str:
    rows = []
    for name, part in load("panels.json")["P4"]["inside_proxies"].items():
        on, off = part["on"], part["off"]
        rows.append(
            [
                PROXIES[name],
                num(on["years"]),
                f"{num(on['a_year'], 1)} / {num(off['a_year'], 1)}",
                f"{on['share_out']:.0%} / {off['share_out']:.0%}",
                f"{on['new_alarm_within_10']} of {on['alarms']} / {off['new_alarm_within_10']} of {off['alarms']}",
            ]
        )
    head = [
        "state",
        "years in it",
        "alarms a year, in / outside",
        "sessions out, in / outside",
        "quick new alarms, in / outside",
    ]
    return grid(head, rows)


def table_overlap() -> str:
    p8 = load("panels.json")["P8"]["states"]
    rows = [
        [
            name,
            f"{s['on_while_out']:.0%}",
            f"{s['on_while_in']:.0%}",
            f"{s['out_while_on']:.0%}",
            num(s["correlation"], 2),
        ]
        for name, s in p8.items()
    ]
    head = [
        "other sign",
        "on while the gate is out",
        "on while it is in",
        "gate out while the sign is on",
        "correlation",
    ]
    return grid(head, rows)


def day(text: str) -> str:
    at = pd.Timestamp(text)
    return f"{at.day} {at:%b %Y}"


def table_trips() -> str:
    """What the rule sold in the three trips, what the price did while it was out, and what that made or cost."""
    split = load("panels.json")["P4"]["trips_by_holding"]
    trips = [split[key] for key, _ in TRIPS.values()]
    rows = []
    for fund, _ in FUNDS:
        row = [fund]
        for t in trips:
            h = t["by_holding"][fund]
            row += [
                f"{h['weight']:.0%}",
                f"{num(h['price_change'] * 100, 1, True)}%",
                num(-h["left_on_the_table"] * 100, 2, True),
            ]
        rows.append(row)
    last = ["all seven"]
    for t in trips:
        held = t["by_holding"].values()
        last += [
            f"{sum(h['weight'] for h in held):.0%}",
            "",
            f"**{num(-sum(h['left_on_the_table'] for h in held) * 100, 2, True)}**",
        ]
    head = ["fund"]
    for t in trips:
        head += [
            f"{day(t['alarm'])} to {day(t['back'])}: weight sold",
            "price while out",
            "stepping out, points",
        ]
    return grid(head, [*rows, last])


def table_scale(scale: str) -> str:
    perf = json.loads((REVIEW / "data/results.json").read_text())["performance"][scale]
    part = [perf[key] for key, *_ in BOOKS]
    rows = [
        ["return over cash times", *(num(p["k"], 2) for p in part)],
        ["volatility", *(num(p["vol"]) + "%" for p in part)],
        ["return over cash, a year", *(num(p["excess"], 2) + "%" for p in part)],
        ["deepest fall", *(num(p["max_drawdown"]) + "%" for p in part)],
        [
            "return over cash / deepest fall",
            *(num(p["calmar_excess"], 2) for p in part),
        ],
    ]
    if scale == "vol_10":
        rows.insert(2, ["Sharpe", *(num(p["sharpe"], 2) for p in part)])
    return grid(["", *(label for _, label, _ in BOOKS)], rows)


TABLES: Dict[str, Callable[[], str]] = {
    "looks": table_looks,
    "split": table_split,
    "path": table_path,
    "decades": table_decades,
    "proxies": table_proxies,
    "overlap": table_overlap,
    "trips": table_trips,
    "vol_10": lambda: table_scale("vol_10"),
    "maxdd_10": lambda: table_scale("maxdd_10"),
}


def fill(text: str) -> str:
    for key, make in TABLES.items():
        spot = re.compile(rf"(<!-- table:{key} -->\n).*?(<!-- /table -->)", re.S)
        if not spot.search(text):
            raise ValueError(f"eda.md has no place for table {key}")
        table = make()
        text = spot.sub(lambda m: f"{m[1]}\n{table}\n\n{m[2]}", text)
    return text


# ---------------------------------------------------------------------------
# Charts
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


def spells(out: pd.Series) -> List[tuple]:
    """(alarm, first day back in) of each out spell; the last day drawn if it is still open."""
    on = out.eq(1)
    start = out.index[on & ~on.shift(1, fill_value=False)]
    back = out.index[~on & on.shift(1, fill_value=False)]
    return [
        (a, back[back > a][0] if (back > a).any() else out.index[-1]) for a in start
    ]


def chart_alarms(name: str, label: str, windows: Dict[str, tuple]) -> go.Figure:
    """The yield with the out spells shaded, and under it the rise that sets them off against the normal move.

    One slot per calendar day. Over all years a day is narrower than a dot, so the lines are joined over closed days;
    the page's buttons (``layout.meta.stops``) jump to dated stretches, one dot per trading day, closed days blank.
    """
    t = pd.read_csv(DATA / f"daily_{name}.csv.gz", index_col=0, parse_dates=True)
    full = t.reindex(pd.date_range(t.index[0], t.index[-1], freq="D"))
    days = [f"{d:%Y-%m-%d}" for d in full.index]
    lines = (
        (1, "yield", label, dict(color=BLACK, width=1.4), "%{y:.2f}"),
        (2, "rise", "rise over 21 sessions", dict(color=BLUE, width=1.3), "%{y:+.2f}"),
        (
            2,
            "normal_move",
            "normal month's move",
            dict(color=ORANGE, width=1.6, dash="dot"),
            "%{y:.2f}",
        ),
    )
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.58, 0.42],
        vertical_spacing=0.06,
    )
    for row, column, title, line, hover in lines:
        values = [None if pd.isna(v) else round(float(v), 3) for v in full[column]]
        fig.add_trace(
            go.Scatter(
                x=days, y=values, name=title, mode="lines", connectgaps=True, line=line, marker=dict(size=4, color=line["color"]), hovertemplate=hover,
            ),
            row=row, col=1,
        )  # fmt: skip
    for a, b in spells(t.out):
        fig.add_vrect(
            x0=f"{a:%Y-%m-%d}",
            x1=f"{b:%Y-%m-%d}",
            fillcolor=ORANGE,
            opacity=0.16,
            line_width=0,
            layer="below",
        )

    def view(a, b) -> dict:
        part = t.loc[a:b]
        edges = (
            (part["yield"].min(), part["yield"].max()),
            (min(part.rise.min(), 0), max(part.rise.max(), part.normal_move.max())),
        )
        pads = [
            [low - 0.06 * (high - low), high + 0.06 * (high - low)]
            for low, high in edges
        ]
        span = [f"{part.index[0]:%Y-%m-%d}", f"{part.index[-1]:%Y-%m-%d}"]
        return {
            "xaxis.range": span,
            "xaxis2.range": span,
            "yaxis.range": pads[0],
            "yaxis2.range": pads[1],
        }

    far = {"connectgaps": True, "mode": "lines"}
    near = {"connectgaps": False, "mode": ["lines+markers", "lines+markers", "lines"]}
    everything = view(t.index[0], t.index[-1])
    years, months = (
        {"xaxis2.dtick": d, "xaxis2.tickformat": f}
        for d, f in ((None, ""), ("M1", "%-d %b"))
    )
    stops = [["all years", far, {**everything, **years}]]
    stops += [[k, near, {**view(a, b), **months}] for k, (a, b) in windows.items()]
    fig.update_layout(base_layout(500, hovermode="x unified"), meta={"stops": stops})
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    fig.update_yaxes(title="%", range=everything["yaxis.range"], row=1)
    fig.update_yaxes(
        title="points",
        zeroline=True,
        zerolinecolor="#6b7280",
        range=everything["yaxis2.range"],
        row=2,
    )
    fig.update_xaxes(showgrid=False, linecolor="#9ca3af", hoverformat="%a %-d %b %Y")
    return fig


def chart_trips() -> go.Figure:
    """One bar per round trip: what stepping out gained or lost."""
    old, new = (
        pd.read_csv(
            DATA / f"round_trips_{key}.csv", parse_dates=["alarm", "back"]
        ).dropna(subset=["payoff"])
        for key, _ in LOOKS
    )
    paid = [f"{int((t.payoff > 0).sum())} of {len(t)} paid" for t in (old, new)]
    fig = make_subplots(
        rows=2, cols=1, vertical_spacing=0.2,
        subplot_titles=(f"10-year Treasury at 10% volatility<br>% of the position, {paid[0]}", f"The plain book's bond funds<br>% of the book, {paid[1]}"),
    )  # fmt: skip
    for row, (t, width) in enumerate(((old, 70), (new, 20)), 1):
        text = [
            f"out {a:%-d %b %Y} to {'the end' if pd.isna(b) else format(b, '%-d %b %Y')}, {n} sessions"
            for a, b, n in zip(t.alarm, t.back, t.sessions)
        ]
        fig.add_trace(
            go.Bar(
                x=[f"{d:%Y-%m-%d}" for d in t.alarm], y=(t.payoff * 100).round(2), text=text, textposition="none", width=width * 864e5,
                marker=dict(color=[BLUE if v > 0 else ORANGE for v in t.payoff]), showlegend=False,
                hovertemplate="%{text}<br>stepping out paid %{y:+.2f}%<extra></extra>",
            ),
            row=row, col=1,
        )  # fmt: skip
    fig.update_layout(base_layout(560, margin={"l": 62, "r": 16, "t": 52, "b": 40}))
    fig.update_yaxes(gridcolor=GRID, zerolinecolor="#6b7280", ticksuffix="%")
    fig.update_xaxes(showgrid=False)
    for note in fig.layout.annotations:
        note.update(font=dict(size=12, color=INK), x=0, xanchor="left", align="left")
    return fig


def chart_positions() -> go.Figure:
    """Net futures positions from eight weeks before an alarm to thirteen weeks after, beside any other week."""
    path = load("panels.json")["P4"]["futures_positions_around_an_alarm"]
    fig = go.Figure()
    for name, color in (
        ("asset managers", BLUE),
        ("leveraged funds", ORANGE),
        ("both", BLACK),
    ):
        weeks = [int(k) for k in path[name]]
        for what, dash, width in (
            ("after an alarm", "solid", 2.2),
            ("any week", "dot", 1.2),
        ):
            label = name if what == "after an alarm" else f"{name}, any week"
            fig.add_trace(
                go.Scatter(
                    x=weeks, y=[path[name][str(k)][what] for k in weeks], name=label, mode="lines+markers" if dash == "solid" else "lines",
                    line=dict(color=color, width=width, dash=dash), marker=dict(size=6), hovertemplate="%{y:+.2f}",
                )
            )  # fmt: skip
    fig.add_vline(x=0, line=dict(color="#6b7280", dash="dot", width=1))
    fig.update_layout(
        base_layout(
            400,
            hovermode="x unified",
            xaxis=dict(
                title="weeks from the last report before the alarm",
                showgrid=False,
                zeroline=False,
                dtick=2,
            ),
            yaxis=dict(
                title="net long, standard deviations",
                gridcolor=GRID,
                zerolinecolor="#6b7280",
            ),
            margin={"l": 62, "r": 16, "t": 70, "b": 48},
        )
    )
    return fig


def chart_growth(scale: str) -> go.Figure:
    """Growth of 1 (log scale) with the fall from the last high under it: the review's saved curves."""
    curve = pd.read_csv(
        REVIEW / f"data/curves_{scale}.csv", index_col=0, parse_dates=True
    )
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.62, 0.38],
        vertical_spacing=0.05,
    )
    days = [f"{d:%Y-%m-%d}" for d in curve.index]
    for key, label, color in BOOKS:
        value = curve[key]
        under = (value / value.cummax().clip(lower=1.0) - 1) * 100
        kind = dict(
            x=days,
            mode="lines",
            line=dict(color=color, width=1.6),
            legendgroup=key,
            name=label,
        )
        fig.add_trace(
            go.Scatter(y=value.round(3), hovertemplate="%{y:.2f}", **kind), row=1, col=1
        )
        fig.add_trace(
            go.Scatter(
                y=under.round(2), showlegend=False, hovertemplate="%{y:.1f}%", **kind
            ),
            row=2,
            col=1,
        )
    fig.update_layout(base_layout(520, hovermode="x unified"))
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    fig.update_xaxes(showgrid=False, linecolor="#9ca3af", hoverformat="%-d %b %Y")
    ticks = [
        v for v in (0.7, 0.8, 1, 1.25, 1.5, 2, 2.5, 3, 4) if v > curve.min().min() * 0.9
    ]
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
        x="2021-12-31", y=1, yref="y domain", text="the second look ends", showarrow=False, xanchor="right", yanchor="top",
        font=dict(size=10, color="#6b7280"),
    )  # fmt: skip
    return fig


def trip_groups() -> Dict[str, dict]:
    """The trips of ``TRIPS`` day by day in the owner's episode format: one slot per calendar day, one dot per trading
    day, closed days blank and the line broken there. ``page.js`` zooms the charts of one trip together.
    """
    from alpha_research.backtests.reporting.event_study.book import Window
    from alpha_research.backtests.reporting.event_study.panels import (
        Line,
        Mark,
        Panel,
        Phase,
        Study,
    )
    from alpha_research.backtests.reporting.event_study.render import figure

    split = load("panels.json")["P4"]["trips_by_holding"]
    groups = {}
    for name, (key, marks) in TRIPS.items():
        t = pd.read_csv(DATA / f"trip_{key}.csv.gz", index_col=0, parse_dates=True)
        alarm, back = (pd.Timestamp(split[key][k]) for k in ("alarm", "back"))
        window = Window(pd.date_range(t.index[0], t.index[-1], freq="D"), t.index)
        study = Study(
            None,
            window,
            (),
            [Phase(alarm, back, "red")],
            [Mark(pd.Timestamp(d), label) for d, label in marks],
        )
        panels = [
            Panel(
                "10-year real yield",
                "%, linear scale",
                [Line("real yield", window.joined(t["real_yield"]), BLACK)],
                2,
            ),
            Panel(
                "What the rule sold: fund prices, dividends reinvested",
                f"level, {day(alarm)} = 100, linear scale",
                [
                    Line(fund, window.joined(t[f"price.{fund}"]), color)
                    for fund, color in FUNDS
                ],
            ),
        ]
        drawn = []
        for panel in panels:
            chart = json.loads(figure(panel, study).to_json())
            chart["layout"].pop("template", None)
            values = [v for line in panel.lines for v in line.values.dropna()]
            low, high = min(values), max(values)  # room above the lines for the marks
            pad = (high - low) * 0.05
            chart["layout"]["yaxis"]["range"] = [low - pad, high + 3 * pad]
            drawn.append(chart)
        closed = set(window.closed)
        groups[name] = {
            "titles": [panel.title for panel in panels],
            "note": f"{len(window.calendar)} calendar days, {len(window.sessions)} trading days, one dot each; closed "
            "days are blank and break the line. Shaded: the rule is out of bonds, from the close of "
            f"{day(alarm)} to the close of {day(back)}.",
            "days": [
                [f"{d:%Y-%m-%d}", label, int(d in closed), d.weekday()]
                for d, label in zip(window.calendar, window.labels())
            ],
            "figures": drawn,
        }
    return groups


CHARTS: Dict[str, Callable[[], go.Figure]] = {
    "trips": chart_trips,
    "positions": chart_positions,
    "alarms_real": lambda: chart_alarms(
        "real",
        "10-year real yield",
        {
            "2013": ("2013-03-01", "2013-12-31"),
            "2016": ("2016-07-01", "2017-03-31"),
            "2018": ("2017-11-01", "2018-06-30"),
            "2021": ("2020-12-01", "2021-07-31"),
            "2022": ("2021-12-01", "2022-12-30"),
            "2023": ("2023-06-01", "2023-12-29"),
        },
    ),
    "alarms_old": lambda: chart_alarms(
        "old",
        "10-year yield",
        {
            "1969-70": ("1969-01-01", "1970-12-31"),
            "1973-75": ("1973-01-01", "1975-12-31"),
            "1979-82": ("1979-06-01", "1982-12-31"),
            "1987": ("1987-01-01", "1987-12-31"),
            "1994": ("1993-09-01", "1995-03-31"),
        },
    ),
    "growth_vol10": lambda: chart_growth("vol_10"),
    "growth_maxdd10": lambda: chart_growth("maxdd_10"),
}


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------


#: the year buttons under a chart that has ``layout.meta.stops``: [label, what the lines look like, what is in view]
BUTTONS = """
for (const b of document.querySelectorAll('.stops button')) b.addEventListener('click', async () => {
  const el = b.closest('figure').querySelector('.plot');
  if (!el.dataset.drawn) return;
  const [, lines, view] = structuredClone(el.layout.meta.stops[b.dataset.n]);
  await Plotly.update(el, lines, view);
  for (const other of b.parentNode.children) other.setAttribute('aria-pressed', other === b);
});
"""
STYLE = """
.stops{display:flex;flex-wrap:wrap;gap:6px;padding:2px 4px 6px}
.stops button{font:inherit;font-size:12px;padding:6px 11px;border:1px solid #d1d5db;border-radius:6px;background:#fff;color:#111827;cursor:pointer}
.stops button[aria-pressed=true]{background:#e5effa;border-color:#0b61a4}
.trip h4{font-size:14px;margin:16px 0 2px}.trip .note{font-size:13px;color:#4b5563;margin:2px 0 8px}
.trip figure{margin:0;padding:6px}
"""


def packed(text: str) -> str:
    return base64.b64encode(gzip.compress(text.encode(), 9, mtime=0)).decode()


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


def build(text: str) -> str:
    """``eda.md`` as one self-contained page: no network, charts drawn when they come into view."""
    charts: Dict[str, dict] = {
        name: json.loads(make().to_json()) for name, make in CHARTS.items()
    }
    for chart in charts.values():
        chart["layout"].pop("template", None)
    groups = trip_groups()

    def interactive(match: re.Match) -> str:
        name = match["name"]
        if name in groups:
            boxes = "".join(
                f'<figure><figcaption>{html.escape(title)}</figcaption><div class="plot" data-group="{name}" data-n="{n}"></div></figure>'
                for n, title in enumerate(groups[name]["titles"])
            )
            return (
                f'<div class="trip" data-trip="{name}"><h4>{match["alt"]}</h4><p class="note">{groups[name]["note"]}</p>'
                f'<div class="grid">{boxes}</div></div>'
            )
        stops = charts[name]["layout"].get("meta", {}).get("stops", [])
        buttons = "".join(
            f'<button data-n="{n}" aria-pressed="{str(n == 0).lower()}">{stop[0]}</button>'
            for n, stop in enumerate(stops)
        )
        row = f'<div class="stops">{buttons}</div>' if buttons else ""
        return f'<figure><figcaption>{match["alt"]}</figcaption><div class="plot" data-chart="{name}"></div>{row}</figure>'

    here = re.search(r"The same text with hover.*?browser\)\.", text, re.S)[0]
    text = text.replace(here, "Drag on a chart to zoom, double-click to go back.")
    body = mistune.create_markdown(
        escape=False, plugins=["table", "math", "strikethrough"]
    )(text)
    body = re.sub(
        r'href="(?!https?:|#)([^"]+)"', lambda m: f'href="{urljoin(BLOB, m[1])}"', body
    )
    body = re.sub(
        r'<p><img src="report/(?P<name>\w+)\.png" alt="(?P<alt>[^"]*)"\s*/?></p>',
        interactive,
        body,
    )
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
            "a picture or a formula of eda.md was not turned into its interactive form"
        )
    missing = {*CHARTS, *TRIPS} - set(re.findall(r'data-(?:chart|trip)="(\w+)"', body))
    if missing:
        raise ValueError(f"eda.md does not show {', '.join(sorted(missing))}")
    title = re.search(r"^# (.+)$", text, re.M)[1]
    figures = packed(
        json.dumps({"charts": charts, "groups": groups}, separators=(",", ":"))
    )
    style, script = ((REVIEW / f"page.{kind}").read_text() for kind in ("css", "js"))
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{html.escape(title)}</title><style>{style}{STYLE}</style></head><body><main>{body}</main>"
        f'<script>const FIGURES="{figures}";const PLOTLY="{packed(get_plotlyjs())}";{script}{BUTTONS}</script></body></html>\n'
    )


def take_pictures(page: Path) -> None:
    """The charts as PNG, photographed from the page itself."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome"
        )  # the installed Chrome, with an empty profile
        tab = browser.new_page(
            viewport={"width": 980, "height": 900}, device_scale_factor=2
        )
        tab.goto(page.as_uri())
        for name in CHARTS:
            spot = tab.locator(f'.plot[data-chart="{name}"]')
            spot.scroll_into_view_if_needed()
            tab.wait_for_selector(f'.plot[data-chart="{name}"][data-drawn="1"]')
            tab.wait_for_timeout(300)
            spot.screenshot(path=str(OUT / f"{name}.png"))
        for name in TRIPS:
            spot = tab.locator(f'.trip[data-trip="{name}"]')
            spot.scroll_into_view_if_needed()
            for n in range(spot.locator(".plot").count()):
                tab.wait_for_selector(
                    f'.plot[data-group="{name}"][data-n="{n}"][data-drawn="1"]'
                )
            tab.wait_for_timeout(300)
            spot.locator(".grid").screenshot(path=str(OUT / f"{name}.png"))
        browser.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--pictures",
        action="store_true",
        help="also photograph the charts (needs Playwright)",
    )
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    text = fill(TEXT.read_text(encoding="utf-8"))
    TEXT.write_text(text, encoding="utf-8")
    page = OUT / "index.html"
    # the drawn formulas leave spaces at line ends, which the repo's whitespace hook would strip later
    page.write_text(re.sub(r"[ \t]+\n", "\n", build(text)), encoding="utf-8")
    if args.pictures:
        take_pictures(page)
    print(f"{page.relative_to(HERE)}: {page.stat().st_size / 1024:,.0f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

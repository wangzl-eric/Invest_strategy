# 2026-12-13: written by researcher etf-pairs-rv (goal G131), after steps 1 to 3 of eda_plan.md and before any look.
"""The interactive page of the IDEA-093 EDA, and the baseline numbers its tables quote.

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_liquidity_gate/liq_page.py            # report/index.html
    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_liquidity_gate/liq_page.py pictures   # PNGs for eda.md

Every number in the page's text comes from `facts`; a name the template uses and `facts` lacks stops the build. Runs no
look and no backtest: what the alarms paid is read from data/looks.json. Nothing after 2021-12-31 is read except three
counts saved in eda_results.json. Alarms and squeezes share a chart only since the looks were run on the lead's word
(plan §3, P4), and no chart shows the return curve of a gated book (plan §8).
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

_spec = importlib.util.spec_from_file_location(
    "stress_gate_figures", HERE.parent / "2026-12-13_eda_stress_gate" / "figures.py"
)
old = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(old)

axis, layout, refline, table = old.axis, old.layout, old.refline, old.table
pc, num, day, dump = old.pc, old.num, old.day, old.dump
BLUE, ORANGE, AQUA, YELLOW = old.BLUE, old.ORANGE, old.AQUA, old.YELLOW
MAGENTA, GREEN, VIOLET, RED = old.MAGENTA, old.GREEN, old.VIOLET, old.RED
INK, INK2, GRID, MUTED = old.INK, old.INK2, old.GRID, old.MUTED

SIGN = {
    "protection": "protection",
    "dollars": "dollars and cash",
    "credit": "credit",
    "fund_liquidity": "the funds' own liquidity",
    "safe_assets": "safe assets fail too",
}
WORDS = {
    "vix_curve": "VIX curve",
    "dollar": "broad dollar",
    "bills": "bills against fed funds",
    "baa": "Baa spread",
    "credit_funds": "credit funds",
    "impact": "price impact",
    "range_spread": "range-based spread",
    "volume": "volume",
    "breadth": "share of ETFs falling",
    "failed_hedges": "failed hedges",
    "tips": "TIPS against breakeven",
}
COLORS = [BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED]
EPISODE = {
    "SPY": INK,
    "IEF": VIOLET,
    "GLD": YELLOW,
    "LQD": BLUE,
    "HYG": ORANGE,
    "EMB": AQUA,
    "TIP": MAGENTA,
}
MIXED = "60/40"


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
    dates = [f"{d:%Y-%m-%d}" for d in next(iter(curves.values())).index]
    for k, r in curves.items():
        eq, dd = (1 + r).cumprod(), old.drawdown(r)
        name = f"{k} (×{res[scale][k]['k']:.2f})"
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
                hovertemplate="%{y:.1f}% drawdown",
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
            xaxis=axis(type="date", showgrid=False, anchor="y2", hoverformat="%a %-d %b %Y"),
            yaxis=axis("growth of 1, log scale", type="log", domain=[0.40, 1.0], tickvals=[0.8, 1, 1.5, 2, 3, 4, 5], fixedrange=True),
            yaxis2=axis("drawdown", ticksuffix="%", domain=[0.0, 0.34], fixedrange=True),
        ),
    }  # fmt: skip


# --------------------------------------------------------------------------------- charts
def fig_counts(results: dict) -> dict:
    """Counted squeezes against what calm markets give by accident."""
    n = results["more_than_bad_luck"]["numbers"]
    rows = []
    for key, name in (
        ("older", "1993 to 2007<br>(older label)"),
        ("seen", "2008 to 2021"),
        ("unseen", "2022 to 2025<br>(count only)"),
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
            type="scatter", mode="markers", name="by accident in calm markets (dot: average, bar: 8 of 10 histories)",
            x=[r[2] for r in rows], y=y, marker=dict(size=10, color=MUTED),
            error_x=dict(type="data", symmetric=False, array=[r[4] - r[2] for r in rows], arrayminus=[r[2] - r[3] for r in rows], color=MUTED, thickness=8, width=0),
            hovertext=[f"<b>{r[2]:.1f}</b> on average by accident, {r[3]} to {r[4]} in 8 of 10 histories" for r in rows], hoverinfo="text",
        ),
        dict(
            type="scatter", mode="markers+text", name="counted", x=[r[1] for r in rows], y=y,
            marker=dict(size=14, color=BLUE, line=dict(width=2, color="#ffffff")), text=[f"<b>{r[1]}</b>" for r in rows],
            textposition="top center", textfont=dict(color=INK, size=13), hovertext=[f"<b>{r[1]}</b> counted" for r in rows], hoverinfo="text",
        ),
    ]  # fmt: skip
    return {
        "data": data,
        "layout": layout(
            290,
            showlegend=True,
            margin=dict(l=10, r=18, t=58, b=44),
            xaxis=axis("number of squeezes", range=[-0.3, 6.6], dtick=1, zeroline=False),
            yaxis=axis(showgrid=False, tickfont=dict(color=INK), range=[-0.5, 2.6]),
        ),
    }  # fmt: skip


def fig_power(power: dict) -> dict:
    """Pass probability of one final run by the number of squeezes it could read; luck as measured (plan §6)."""
    ns = list(range(1, 25))
    data = []
    for name, key, color in (
        ("the five signs, seldom out", "luck_rate_five", AQUA),
        ("the owner's pair, out 12% of the time", "luck_rate_pair", BLUE),
    ):
        luck = power[key]
        y = [round(sq.pass_probability(n, luck, 0.067 / 4), 3) for n in ns]
        need = [sq.needed(n, luck, 0.067 / 4) for n in ns]
        data.append(
            dict(
                type="scatter", mode="lines+markers", x=ns, y=y, name=name, line=dict(color=color, width=2),
                marker=dict(size=[12 if n == 3 else 5 for n in ns], color=color, line=dict(width=1, color="#ffffff")),
                hovertext=[
                    f"<b>{p:.2f}</b> with {n} squeezes<br>"
                    + (f"needs {k} of {n} caught in time" if k is not None and k <= n else "cannot pass")
                    for n, p, k in zip(ns, y, need)
                ],
                hoverinfo="text",
            )
        )  # fmt: skip
    line, note = refline(0.10, "the line, 0.10")
    note.update(yanchor="bottom")
    here = dict(type="line", x0=3, x1=3, yref="paper", y0=0, y1=1, line=dict(color=INK2, width=1, dash="2px,3px"), layer="below")  # fmt: skip
    tag = dict(x=3, y=1, yref="paper", text="2022 to 2025 holds 3", showarrow=False, xanchor="left", xshift=5, yanchor="top", font=dict(size=11, color=INK2))  # fmt: skip
    return {
        "data": data,
        "layout": layout(
            330,
            showlegend=True,
            margin=dict(l=58, r=18, t=34, b=44),
            xaxis=axis("squeezes in the years of the final run", showgrid=False, dtick=3, range=[0.4, 24.6]),
            yaxis=axis("probability that the run passes", range=[0, 1]),
            shapes=[line, here],
            annotations=[note, tag],
        ),
    }  # fmt: skip


def on_calendar(s: pd.Series, days: pd.DatetimeIndex, n: int = 2) -> list:
    return [None if pd.isna(v) else round(float(v), n) for v in s.reindex(days)]


def signs_data(ctx) -> dict:
    """Readings on calendar days (a closed day is null), and the out spells of each gate. No price, no squeeze."""
    win = ctx.win
    days = pd.date_range(win[0], win[-1], freq="D")
    series = {"average": ctx.average, **{k: ctx.five[k] for k in SIGN}}
    series.update({c: ctx.pct[c] for c in sq.INDICATORS})
    spells = {}
    for g, o in ctx.gates.items():
        s = sq.spells(o)
        spells[g] = [
            [
                f"{win[a]:%Y-%m-%d}",
                f"{win[b] if b > 0 else win[-1]:%Y-%m-%d}",
                int(k),
            ]
            for a, b, k in zip(s["on"], s["off"], s["sessions"])
        ]
    return {
        "start": f"{days[0]:%Y-%m-%d}",
        "series": {k: on_calendar(v.reindex(win), days) for k, v in series.items()},
        "names": {"average": "average of the five signs", **SIGN, **WORDS},
        "groups": {
            "all": ["average", *SIGN],
            **{k: [k, *v] for k, v in sq.SIGNS.items()},
        },
        "spells": spells,
    }


GATES = {
    "pair": "the owner's pair",
    "five": "the five signs",
    "vix": "the VIX curve alone",
}


def days_out(out: pd.Series, days: pd.DatetimeIndex) -> list[int]:
    """1 on each calendar day the book is in cash: after the close of the alarm, up to the close of the buy-back."""
    flag = pd.Series(0, index=days)
    win = out.index
    for s in sq.spells(out).itertuples():
        back = win[s.off] if s.off >= 0 else win[-1]
        flag[(days > win[s.on]) & (days <= back)] = 1
    return flag.tolist()


def episode_data(ctx, squeezes: list) -> dict:
    """Prices, dollar and spread around each squeeze, and the days each gate was out, on calendar days."""
    ret = ctx.bars.panel["ret"]
    usd, baa = ctx.outcome["DTWEXBGS"], ctx.outcome["BAA10Y"]
    flags = ctx.lab["d1"]
    out = []
    for q in squeezes:
        first, low = pd.Timestamp(q["first"]), pd.Timestamp(q["low"])
        days = pd.date_range(
            first - pd.Timedelta(days=21), low + pd.Timedelta(days=28), freq="D"
        )
        sess = ctx.bars.days[(ctx.bars.days >= days[0]) & (ctx.bars.days <= days[-1])]
        g = (1 + ret[list(EPISODE)].reindex(sess)).cumprod()
        g = 100 * g / g.loc[first]
        g[MIXED] = 0.6 * g["SPY"] + 0.4 * g["IEF"]
        series = {k: on_calendar(g[k], days, 1) for k in g}
        d = usd.reindex(sess)
        base = usd.loc[:first].dropna().iloc[-1]
        series["dollar"] = on_calendar(100 * d / base, days, 2)
        series["spread"] = on_calendar(baa.reindex(sess), days, 2)
        hit = flags[flags & (flags.index >= days[0]) & (flags.index <= days[-1])].index
        out.append(
            {
                "start": f"{days[0]:%Y-%m-%d}",
                "open": [int(x in sess) for x in days],
                "first": q["first"],
                "low": q["low"],
                "squeeze_days": [f"{x:%Y-%m-%d}" for x in hit],
                "out": {g: days_out(ctx.gates[g].astype(bool), days) for g in GATES},
                "series": series,
                "name": q["name"],
                "note": q["note"],
            }
        )
    return {"list": out, "colors": {**EPISODE, MIXED: INK2}, "gates": GATES}


KIND = {
    "in time": ("in time", BLUE, "circle", 11),
    "late": ("late", ORANGE, "diamond", 11),
    "false": ("false alarm", "#8d8d8d", "circle", 7),
}
RUNS = [("2008-09-02", "2008-12-31", "autumn 2008"), ("2020-02-20", "2020-05-29", "March 2020")]  # fmt: skip
SHORT = [("2014-11-26", "Nov 2014"), ("2018-01-26", "Jan 2018")]


def fig_alarms(looks: dict) -> dict:
    """What each exit paid on the mix after three times the cost: one panel per gate, one scale for all three."""
    data, notes = [], []
    tops = {"pair": (0.70, 1.0), "five": (0.35, 0.65), "vix": (0.0, 0.30)}
    for i, (gate, name) in enumerate(GATES.items()):
        rows = looks["gates"][gate]["alarms"]
        axis_of = f"y{i + 1}" if i else "y"
        stems_x, stems_y = [], []
        for r in rows:
            stems_x += [r["on"], r["on"], None]
            stems_y += [0, round(100 * r["mix_after_3x_cost"], 2), None]
        data.append(dict(type="scatter", mode="lines", x=stems_x, y=stems_y, yaxis=axis_of, line=dict(color="#c9c9c9", width=1.5), showlegend=False, hoverinfo="skip"))  # fmt: skip
        for kind, (label, color, symbol, size) in KIND.items():
            some = [r for r in rows if r["kind"] == kind]
            text = [
                f"<b>{pc(r['mix_after_3x_cost'])}</b> for stepping out of the mix<br>"
                f"{label}: out {day(r['on'])}, back {day(r['back'])}, {r['sessions']} sessions<br>"
                + (
                    f"plain core {pc(r['core_after_3x_cost'])}, "
                    if r["core_after_3x_cost"] is not None
                    else ""
                )
                + f"trend book {pc(r['trend_after_3x_cost'])}"
                for r in some
            ]
            data.append(
                dict(
                    type="scatter", mode="markers", name=label, legendgroup=kind, showlegend=i == 0, yaxis=axis_of,
                    x=[r["on"] for r in some] or [None], y=[round(100 * r["mix_after_3x_cost"], 2) for r in some] or [None],
                    marker=dict(size=size, color=color, symbol=symbol, line=dict(width=2 if size > 8 else 1, color="#ffffff")),
                    hovertext=text, hoverinfo="text",
                )
            )  # fmt: skip
        n = looks["gates"][gate]["label"]["alarms"]
        notes.append(
            dict(
                xref="paper", yref="paper", x=0, y=tops[gate][1], xanchor="left", yanchor="bottom", showarrow=False,
                text=f"<b>{name}</b>: {n['in time']} in time, {n['late']} late, {n['false']} false", font=dict(size=12, color=INK),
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
    notes += [dict(foot, x=b, text=t, xanchor="left", xshift=3) for _, b, t in RUNS[:1]]
    notes += [
        dict(foot, x=a, text=t, xanchor="right", xshift=-3) for a, _, t in RUNS[1:]
    ]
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


def fig_worlds(t: pd.DataFrame) -> dict:
    """One dot per made-up world: AUC out of fold and in sample."""
    names = {
        "noise": "random inputs",
        "moved": "squeezes moved to<br>random dates",
        "planted": "a pattern planted",
    }
    rng = np.random.default_rng(0)
    g = t[t["model"] == "trees"]
    data = []
    for col, name, color, off in (
        ("auc_in", "in sample", MUTED, 0.17),
        ("auc_out", "out of fold", BLUE, -0.17),
    ):
        xs, ys, text = [], [], []
        for i, k in enumerate(("planted", "moved", "noise")):
            v = g[g["kind"] == k]
            xs += [round(float(a), 3) for a in v[col]]
            ys += [round(float(i + off + u), 3) for u in rng.uniform(-0.1, 0.1, len(v))]
            text += [
                f"<b>{a:.2f}</b> {name}<br>{names[k].replace('<br>', ' ')}"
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
                hovertext=[f"mean {g.loc[g['kind'] == k, col].mean():.2f} {name}" for k in ("planted", "moved", "noise")],
            )
        )  # fmt: skip
    half = dict(type="line", x0=0.5, x1=0.5, yref="paper", y0=0, y1=1, layer="below", line=dict(color=INK2, width=1.5, dash="6px,4px"))  # fmt: skip
    tag = dict(x=0.5, y=1, yref="paper", text="0.50 = guessing", showarrow=False, xanchor="right", xshift=-5, yanchor="top", font=dict(size=11, color=INK2))  # fmt: skip
    return {
        "data": data,
        "layout": layout(
            380,
            showlegend=True,
            margin=dict(l=10, r=18, t=34, b=44),
            xaxis=axis("AUC inside the scored two-year block", range=[0, 1.02], showgrid=True),
            yaxis=axis(showgrid=False, tickvals=[0, 1, 2], ticktext=[names[k] for k in ("planted", "moved", "noise")], tickfont=dict(color=INK), range=[-0.5, 2.5]),
            shapes=[half],
            annotations=[tag],
        ),
    }  # fmt: skip


def fig_lessons(lessons: dict) -> dict:
    """Worlds of 100 in which each gate beats luck, by the number of planted squeezes it could learn from."""
    names = {
        "told": ("a gate that was told the pattern", GREEN),
        "linear": ("the linear partner, which has to learn it", ORANGE),
        "trees": ("the trees, which have to learn it", BLUE),
    }
    data = []
    for k, (name, color) in names.items():
        v = lessons["better_than_luck"][k]
        c = lessons["share_caught"][k]
        data.append(
            dict(
                type="scatter", mode="lines+markers", name=name, x=[int(n) for n in v], y=list(v.values()),
                line=dict(color=color, width=2), marker=dict(size=9, color=color, line=dict(width=2, color="#ffffff")),
                hovertext=[f"<b>{v[n]}</b> of {lessons['worlds']} worlds with {n} squeezes<br>catches {100 * c[n]:.0f}% of them in time" for n in v],
                hoverinfo="text",
            )
        )  # fmt: skip
    line, note = refline(50, "the line of the plan, 50")
    note.update(x=0.01, xanchor="left")
    return {
        "data": data,
        "layout": layout(
            320,
            showlegend=True,
            margin=dict(l=58, r=18, t=52, b=44),
            xaxis=axis("planted squeezes in 14 years", showgrid=False, tickvals=[4, 8, 16, 24], range=[2, 26]),
            yaxis=axis("worlds of 100 that beat luck", range=[0, 104]),
            shapes=[line],
            annotations=[note],
        ),
    }  # fmt: skip


# --------------------------------------------------------------------------------- tables
def squeeze_tables(squeezes: list, lost: list) -> tuple[str, str]:
    """What happened in each squeeze, and the same loss of the mix split by sleeve."""
    sleeves = ["stocks", "treasuries", "inflation", "credit", "commodities"]
    what, split = [], []
    for q, b in zip(squeezes, lost):
        what.append(
            [
                day(q["first"]),
                q["name"],
                str(q["squeeze_days"]),
                day(q["low"]),
                pc(q["fall_pct"] / -100),
                pc(q["dollar_pct"] / 100),
                f"{q['spread_points']:+.2f}",
                "none yet" if b["core_pct"] is None else pc(b["core_pct"] / 100),
                pc(b["trend_pct"] / 100),
            ]
        )
        split.append(
            [
                day(q["first"]),
                *[pc(q["by_sleeve_pct"][s] / 100) for s in sleeves],
                pc(q["fall_pct"] / -100),
            ]
        )
    return (
        table(
            ["first squeeze day", "what happened", "squeeze days", "lowest close", "the mix", "dollar", "Baa spread, points", "plain core", "trend book"],
            what, left=2, cls="years",
        ),
        table(
            ["the mix's loss, by sleeve", "stocks", "Treasuries", "TIPS", "credit", "commodities", "together"],
            split, cls="years",
        ),
    )  # fmt: skip


def years(x: float) -> str:
    return f"{x:.1f} years" if x < 10 else f"{x:.0f} years"


def lead_times(gate: dict) -> str:
    """Sessions from each alarm inside a squeeze to the lowest close, by date (plan §5.8). Short, for a phone."""
    return ", ".join(str(n) for n in gate["label"]["sessions_from_alarm_to_low"])


def gates_table(looks: dict) -> str:
    """The three gates side by side: alarms, squeezes caught, and stepping out of the mix as an insurance."""
    g = [looks["gates"][k] for k in GATES]

    def row(name, f, cls=""):
        return [name, *[f"{cls and '<b>'}{f(v)}{cls and '</b>'}" for v in g]]

    def head(name):
        return [f"<b>{name}</b>", "", "", ""]

    lab = lambda v: v["label"]  # noqa: E731
    mix = lambda v: v["books"]["mix"]  # noqa: E731
    rows = [
        row("alarms, June 2008 to 2021", lambda v: len(v["alarms"])),
        row("in time / late / false", lambda v: " / ".join(str(x) for x in lab(v)["alarms"].values()), "b"),
        row("false alarms a year", lambda v: num(lab(v)["false_a_year"], 1 if lab(v)["false_a_year"] > 1 else 2)),
        row("squeezes caught in time, of all 4", lambda v: lab(v)["all"]["caught"]),
        row("squeezes caught in time, of the 2 we did not know", lambda v: lab(v)["outside"]["caught"], "b"),
        row("sessions from each alarm in a squeeze to the lowest close, by date", lead_times),
        head("stepping out of the mix, after 3× cost"),
        row("average exit outside the two known runs", lambda v: pc(mix(v)["mean_payoff_outside"], 2), "b"),
        row("exits outside them that gained", lambda v: f"{round(mix(v)['share_that_paid_outside'] * mix(v)['alarms_outside'])} of {mix(v)['alarms_outside']}"),
        row("cost a year outside them", lambda v: pc(-mix(v)["premium_a_year"], 2).lstrip("+"), "b"),
        row("gained in a known run, average of two", lambda v: pc(mix(v)["payout"])),
        row("pays for itself with one run every", lambda v: years(mix(v)["break_even_years"]), "b"),
        row("all exits added up, both runs included", lambda v: pc(sum(a["mix_after_3x_cost"] for a in v["alarms"]))),
    ]  # fmt: skip
    return table(["", *GATES.values()], rows, cls="looks")


def recorded_gates_table(looks: dict) -> str:
    """The same insurance read on the two recorded books."""
    rows = []
    for k, name, run in (
        ("core", "plain core, from 2012", "gained in March 2020"),
        ("trend", "trend book", "gained in a known run, average of two"),
    ):
        b = [looks["gates"][g]["books"][k] for g in GATES]
        every = [
            sum(a[f"{k}_after_3x_cost"] or 0.0 for a in looks["gates"][g]["alarms"])
            for g in GATES
        ]
        rows += [
            [f"<b>{name}</b>", "", "", ""],
            ["cost a year outside the known runs", *[pc(-v["premium_a_year"], 2).lstrip("+") for v in b]],
            [run, *[pc(v["payout"]) for v in b]],
            ["pays for itself with one run every", *[years(v["break_even_years"]) for v in b]],
            ["all exits added up", *[pc(v) for v in every]],
        ]  # fmt: skip
    return table(["after 3× cost", *GATES.values()], rows, cls="looks")


def exits_table(looks: dict, gate: str) -> str:
    """Every exit of one gate."""
    rows = [
        [
            day(a["on"]), day(a["back"]), {"in time": "<b>in time</b>", "late": "late", "false": "false"}[a["kind"]], str(a["sessions"]),
            pc(a["mix_after_cost"]), pc(a["mix_after_3x_cost"]),
            "" if a["core_after_3x_cost"] is None else pc(a["core_after_3x_cost"]), pc(a["trend_after_3x_cost"]),
        ]
        for a in looks["gates"][gate]["alarms"]
    ]  # fmt: skip
    head = ["out at the close of", "back at the close of", "alarm", "sessions", "the mix, cost once", "the mix, 3× cost", "plain core, 3× cost", "trend book, 3× cost"]  # fmt: skip
    return table(head, rows, left=3, cls="alarms")


def kept_table(split: dict) -> str:
    """The pair's exit of 27 February 2020: the fall it avoided, the rise it missed."""
    names = {
        "mix": "the mix, 10% volatility",
        "core": "plain core",
        "trend": "trend book",
    }
    rows = [
        [names[r["book"]], pc(r["fell"]), pc(r["rose"]), f"<b>{pc(r['kept'])}</b>"]
        for r in split["pair"]
        if r["on"] == "2020-02-27"
    ]
    return table(["27 February to 8 April 2020, before cost", "fell to its low", "rose before the buy-back", "kept by stepping out"], rows)  # fmt: skip


def year_table(panels: dict) -> str:
    names = {"vix": "VIX curve alone", "pair": "the owner's pair", "five": "five signs"}
    p = panels["P1_by_year"]
    years = sorted(next(iter(p.values()))["alarms"])
    rows = []
    for g, name in names.items():
        rows.append([f"{name}: alarms", *[str(p[g]["alarms"][y]) for y in years]])
        rows.append(
            [
                "<span class=q>% of sessions out</span>",
                *[
                    f"<span class=q>{100 * p[g]['share_out'][y]:.0f}</span>"
                    for y in years
                ],
            ]
        )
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
            ("one inverted close is enough", k[1], k[2]),
            ("two inverted closes in a row", k[3], k[4]),
        )
    ]
    return table(
        [
            "both columns use the pair's buy-back",
            "VIX curve alone",
            "and a strong dollar",
            "change",
            "sessions out",
        ],
        rows,
    )


def control_table(c: dict) -> str:
    s, v = c["summary"], c["verdicts"]

    def mark(ok: bool) -> str:
        return "passed" if ok else "<b>failed</b>"

    def row(name, line, key, ok):
        t, n = s[f"trees_{key}"], s[f"linear_{key}"]
        return [
            name,
            line,
            f"{t['auc_out_mean']:.2f}",
            f"{t['auc_in_mean']:.2f}",
            f"{t['better_than_luck']} of {t['worlds']}",
            mark(ok),
            f"{n['auc_out_mean']:.2f}, {n['better_than_luck']} of {n['worlds']}",
        ]

    lk = c["leaks"]
    rows = [
        [
            "leaks",
            "exact",
            "",
            "",
            f"largest difference {lk['largest_difference']:.0f}, {lk['labels_into_a_scored_block']} labels reach in",
            mark(v["leaks"]),
            "",
        ],
        row("random inputs", "AUC 0.45 to 0.55", "noise", v["noise"]),
        row(
            "squeezes moved",
            "AUC 0.45 to 0.55, at most 15",
            "moved",
            v["moved_auc"] and v["moved_hits"],
        ),
        row("a pattern planted", "at least 50", "planted", v["planted"]),
    ]
    head = [
        "made-up world", "line fixed in the plan", "AUC out of fold", "AUC in sample", "worlds that beat luck", "trees",
        "linear partner: AUC, worlds",
    ]  # fmt: skip
    return table(head, rows, left=2, cls="controls")


def recorded_table(r: dict) -> str:
    rows = [
        [
            k, num(s["sharpe"]), pc(s["cagr"]), num(100 * s["vol"], 1) + "%",
            f"{pc(s['max_drawdown'])} ({pd.Timestamp(s['max_drawdown_on']):%b %Y})", num(s["calmar"]), num(s["spy_beta"]),
            num(s["skew_monthly"]),
        ]
        for k, s in r["recorded"].items()
    ]  # fmt: skip
    head = ["as recorded", "Sharpe", "growth a year", "volatility", "max drawdown", "Calmar", "SPY beta", "skew, monthly"]  # fmt: skip
    return table(head, rows)


def legs_table(r: dict) -> str:
    names = [k for k in r["recorded"] if k != "SPY"]
    rows = [
        [
            f"{day(g['peak'])} to {day(g['trough'])}",
            pc(g["SPY"]),
            *[pc(g[k]) for k in names],
        ]
        for g in r["crash_legs"]
    ]
    return table(["SPY falls of 10% or more, as recorded", "SPY", *names], rows)


def redundancy_table(panels: dict) -> str:
    rows = [
        [
            {"pair": "the owner's pair", "five": "five signs"}[r["gate"]],
            r["other"],
            f"{100 * r['other_on']:.0f}%",
            f"{100 * r['other_on_while_gate_is_out']:.0f}%",
            f"{100 * r['gate_out_while_other_is_on']:.0f}%",
            num(r["correlation"]),
        ]
        for r in panels["P8_redundancy"]
    ]
    head = ["gate", "other state", "other is on", "while the gate is out", "gate out while the other is on", "correlation"]  # fmt: skip
    return table(head, rows, left=2, cls="controls")


# --------------------------------------------------------------------------------- page
NAMES = {
    "2008-09-02": ("Lehman and after", "The run everyone remembers. Stocks, inflation-linked bonds, credit and commodities fell together while the dollar rose 12%. Treasuries held: IEF ended 0.9% lower."),
    "2014-11-26": ("OPEC keeps pumping", "One squeeze day, in a quiet market. Oil fell hard, energy credit with it, and the dollar was strong. No forced selling that I know of."),
    "2018-01-26": ("Short-volatility funds collapse", "Two squeeze days, at the top of a very calm market. The mix was at its largest, 5.4 times gross, because the past 63 sessions had been so quiet."),
    "2020-02-26": ("COVID, dash for cash", "The episode behind the owner's idea. Credit funds and TIPS fell with stocks, the Baa spread widened by 12 ordinary moves, and the Fed ended it in the third week of March."),
}  # fmt: skip


def extra(power: dict, panels: dict) -> dict:
    """The five signs' chance to pass if the gate fires as seldom as it did (post hoc, plan §6 does not limit alarms)."""
    from math import exp

    five = panels["P1_by_year"]["five"]["alarms"]
    rate = sum(five.values()) / 13.57
    unseen = rate * 3.75

    def two_hits(share: float) -> float:
        m = unseen * share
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


def paid(looks: dict, split: dict) -> dict[str, str]:
    """What the two looks found, as the text quotes it."""
    g = looks["gates"]
    res = {}
    for k in GATES:
        a, m, d = g[k]["label"]["alarms"], g[k]["books"]["mix"], g[k]["day_by_day"]
        worst = min(g[k]["alarms"], key=lambda r: r["mix_after_3x_cost"])
        res |= {
            f"{k}_in_time": str(a["in time"]),
            f"{k}_late": str(a["late"]),
            f"{k}_false": str(a["false"]),
            f"{k}_false_year": num(g[k]["label"]["false_a_year"], 1),
            f"{k}_exit": pc(-m["mean_payoff_outside"], 2).lstrip("+"),
            f"{k}_gained": str(round(m["share_that_paid_outside"] * m["alarms_outside"])),
            f"{k}_outside": str(m["alarms_outside"]),
            f"{k}_year": pc(-m["premium_a_year"]).lstrip("+"),
            f"{k}_run": pc(m["payout"]).lstrip("+"),
            f"{k}_even": years(m["break_even_years"]),
            f"{k}_out_bp": num(d["bp_a_day_out"], 1),
            f"{k}_in_bp": num(d["bp_a_day_in"], 1),
            f"{k}_worst": pc(worst["mix_after_3x_cost"]),
            f"{k}_worst_on": day(worst["on"]),
        }  # fmt: skip
        if "recorded" in g[k]:
            r = g[k]["recorded"]
            res |= {f"{k}_t": num(r["t"]), f"{k}_p": num(r["p_value"]), f"{k}_row": str(r["ledger_id"]), f"{k}_slope": num(1e4 * r["slope"], 1)}  # fmt: skip
    plain = g["pair"]["books_after_plain_cost"]["mix"]
    res["pair_year_1x"] = pc(-plain["premium_a_year"]).lstrip("+")
    res["pair_even_1x"] = years(plain["break_even_years"])
    res["pair_all_1x"] = pc(sum(a["mix_after_cost"] for a in g["pair"]["alarms"]))
    res["five_luck"] = f"1 of {1 / g['five']['label']['all']['p']:.0f}"
    core = next(r for r in split["pair"] if r["on"] == "2020-02-27" and r["book"] == "core")  # fmt: skip
    res |= {f"core_{k}": pc(abs(core[k])).lstrip("+") for k in ("fell", "rose", "kept")}
    return res


def facts(results: dict, panels: dict, controls: dict, lessons: dict) -> dict:
    """Every number the page's text uses, as printed."""
    pw = results["power_measured"]["numbers"]
    post = panels["post_hoc"]
    drop = post["what_the_dollar_removes"]
    k = list(drop)
    acc = post["how_long_accidents_last"]
    x = extra(pw, panels)
    inv = panels["dollar_when_inverted"]
    c = controls["summary"]
    learned = lessons["better_than_luck"]["trees"]
    fair = read("data/controls_fairness.json")
    quiet = {g: quiet_years(panels, g) for g in ("vix", "pair", "five")}
    return {
        **quiet_funds(panels),
        "pair_quiet": str(quiet["pair"][0]),
        "pair_all": str(quiet["pair"][1]),
        "vix_quiet": str(quiet["vix"][0]),
        "vix_all": str(quiet["vix"][1]),
        "five_quiet": str(quiet["five"][0]),
        "five_all_alarms": str(quiet["five"][1]),
        "told_control": str(fair["told_gate_beats_luck_on_the_control_worlds"]),
        "trees_4": str(learned["4"]),
        "trees_8": str(learned["8"]),
        "trees_16": str(learned["16"]),
        "trees_24": str(learned["24"]),
        "n_seen": str(results["episode_counts"]["numbers"]["D1_2008_2021"]),
        "n_unseen": str(results["episode_counts"]["numbers"]["D1_2022_2025"]),
        "n_older": str(results["episode_counts"]["numbers"]["D1_1993_2007_older_label"]),
        "d2_seen": str(results["episode_counts"]["numbers"]["D2_2008_2021"]),
        "p_seen": f"{100 * results['more_than_bad_luck']['numbers']['chance_of_at_least_the_seen_count']:.0f}%",
        "pass_pair": num(pw["pass_2022_2025_pair"]),
        "pass_five": num(pw["pass_2022_2025_five"]),
        "five_all": num(x["all_alarms_right"]),
        "five_half": num(x["half_of_them_right"]),
        "five_expected": num(x["alarms_expected_in_the_unseen_years"], 1),
        "luck_pair": f"{100 * pw['luck_rate_pair']:.0f}%",
        "luck_five": f"{100 * pw['luck_rate_five']:.0f}%",
        "alone_1": f"{drop[k[1]]['alarms']:.0f}",
        "pair_1": f"{drop[k[2]]['alarms']:.0f}",
        "alone_2": f"{drop[k[3]]['alarms']:.0f}",
        "pair_2": f"{drop[k[4]]['alarms']:.0f}",
        "cut": f"{100 * (1 - drop[k[2]]['alarms'] / drop[k[1]]['alarms']):.0f}%",
        "strong_inverted": f"{100 * inv['dollar_top_fifth_when_inverted']:.0f}%",
        "strong_else": f"{100 * inv['dollar_top_fifth_otherwise']:.0f}%",
        "acc_short": f"{100 * acc['share_with_1_or_2_days']:.0f}%",
        "acc_long": f"{100 * acc['share_of_14_year_histories_with_one_of_9_or_more']:.0f}%",
        "noise_in": num(c["trees_noise"]["auc_in_mean"]),
        "noise_out": num(c["trees_noise"]["auc_out_mean"]),
        "planted_hits": str(c["trees_planted"]["better_than_luck"]),
        "planted_out": num(c["trees_planted"]["auc_out_mean"]),
        "moved_hits": str(c["trees_moved"]["better_than_luck"]),
        "linear_planted_hits": str(c["linear_planted"]["better_than_luck"]),
    }  # fmt: skip


def read(name: str):
    return json.loads((HERE / name).read_text())


def build() -> None:
    from plotly.offline import get_plotlyjs

    ctx = ck.build_context()
    panels, controls = read("data/panels.json"), read("data/controls.json")
    results = {r["check"]: r for r in read("eda_results.json")}
    worlds = pd.read_csv(HERE / "data" / "controls_worlds.csv")
    lessons = read("data/controls_lessons.json")
    looks, split = read("data/looks.json"), read("data/looks_split.json")
    squeezes = [
        {**q, "name": NAMES[q["first"]][0], "note": NAMES[q["first"]][1]}
        for q in panels["P4_squeezes"]
    ]
    res, curves = baseline(ctx)
    (HERE / "data" / "baseline.json").write_text(json.dumps(res, indent=1) + "\n")
    figs = {
        "alarms": fig_alarms(looks),
        "counts": fig_counts(results),
        "power": fig_power(results["power_measured"]["numbers"]),
        "worlds": fig_worlds(worlds),
        "lessons": fig_lessons(lessons),
    }
    sets = {}
    for w in res:
        for scale in ("vol10", "dd10"):
            sets[f"{scale}|{w}"] = {
                "figure": fig_curves(curves[w][scale], res[w], scale),
                "table": old.scale_table(res[w], scale),
            }
    r05, r12 = res["since 2005"], res["since 2012"]
    what, sleeves = squeeze_tables(squeezes, panels["post_hoc"]["what_the_books_lost"])
    fill = {
        **facts(results, panels, controls, lessons),
        **paid(looks, split),
        "GATES_TABLE": gates_table(looks),
        "BOOKS_TABLE": recorded_gates_table(looks),
        "EXITS_PAIR": exits_table(looks, "pair"),
        "EXITS_FIVE": exits_table(looks, "five"),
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
        "window_05": f"{day(r05['window'][0])} to {day(r05['window'][1])}",
        "window_12": f"{day(r12['window'][0])} to {day(r12['window'][1])}",
        "CSS": (OUT / "page.css").read_text(),
        "JS": (OUT / "page.js").read_text(),
        "FIGS": dump(figs),
        "CURVES": dump(sets),
        "SIGNS": dump(signs_data(ctx)),
        "EPISODES": dump(episode_data(ctx, squeezes)),
        "PLOTLY": base64.b64encode(gzip.compress(get_plotlyjs().encode(), 9, mtime=0)).decode(),
    }  # fmt: skip
    template = (OUT / "template.html").read_text()
    used = set(re.findall(r"{{(\w+)}}", template))
    assert used <= set(fill), used - set(fill)
    print("not used by the template:", sorted(set(fill) - used))
    page = re.sub(r"{{(\w+)}}", lambda m: fill[m[1]], template)
    (OUT / "index.html").write_text(page)
    print("report/index.html", f"{(OUT / 'index.html').stat().st_size / 1024:,.0f} KB")
    print(json.dumps({k: v for k, v in fill.items() if k.islower()}, indent=1))


def pictures() -> None:
    """Static pictures of the page's charts for eda.md, taken from the page itself with the installed Chrome."""
    from playwright.sync_api import sync_playwright

    (HERE / "figures").mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page(
            viewport={"width": 1000, "height": 900}, device_scale_factor=2
        )
        page.goto((OUT / "index.html").as_uri())
        page.wait_for_selector("body[data-ready=yes]", timeout=60_000)
        for name in ("alarms", "counts", "power", "worlds", "lessons", "signs", "vol10"):  # fmt: skip
            page.locator(f"#{name}").screenshot(path=HERE / "figures" / f"{name}.png")
        browser.close()


if __name__ == "__main__":
    pictures() if sys.argv[1:] == ["pictures"] else build()

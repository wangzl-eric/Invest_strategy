# 2026-12-13: written by researcher etf-pairs-rv (goal G118), after the three looks of IDEA-089 were recorded.
# 2026-12-13: goal G129, `pictures` also saves three charts the page already had, for the theme's share report.
"""The interactive page of the IDEA-089 EDA, and the baseline numbers its tables quote.

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_stress_gate/figures.py

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_stress_gate/figures.py pictures   # PNGs of the page's charts

Writes data/baseline.json and report/2026-12-14_IDEA-089_VIX倒挂撤信用基金_数据探索.html (self-contained, no network) from report/{template.html,page.css,page.js}.
Every number in the page's text comes from `facts`; a name the template uses and `facts` lacks stops the build.
Runs no look and no backtest: it reads the saved looks, the saved display numbers, the recorded base-book run and lake
prices. Prices after 2021-12-31 appear in one place only, the recorded base book beside 60/40 and SPY; nothing after
that date is grouped by an alarm. The idea's own return curve is not drawn: it comes with a recorded test (DX113).
"""

from __future__ import annotations

import base64
import gzip
import html
import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "report"
_spec = importlib.util.spec_from_file_location("stress_gate_checks", HERE / "checks.py")
ck = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ck)

# dataviz reference palette, light mode, slots in fixed order
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
MAGENTA, GREEN, VIOLET, RED = "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"
INK, INK2, GRID, MUTED, WASH = "#191919", "#666666", "#e7e7e7", "#b4b4b4", "#eaf2fc"
FONT = 'system-ui,-apple-system,"PingFang SC",sans-serif'
TD = 252
NAMES = {
    "Equal weight of the four": "Four funds, equal weight",
    "LQD": "LQD, investment grade",
    "HYG": "HYG, high yield",
    "EMB": "EMB, emerging-market debt",
    "TIP": "TIP, inflation-linked",
    "TLT": "TLT, long Treasuries",
    "GLD": "GLD, gold",
}


# --------------------------------------------------------------------------------- baseline: recorded book, 60/40, SPY
def recorded_book() -> pd.Series:
    """The run's headline series: daily net returns of the integer-share replay (Sharpe 0.52, max drawdown −7.0%)."""
    f = ck.runs_dir() / ck.BOOK_RUN / "daily_returns.parquet"
    return pd.read_parquet(f)["returns"].dropna()


def sixty_forty(spy: pd.Series, ief: pd.Series) -> pd.Series:
    """60% SPY, 40% IEF, reset at each month-end close; 5 bp on what each reset trades."""
    out, prev = [], None
    r = pd.concat([spy, ief], axis=1).dropna()
    for _, g in r.groupby(r.index.to_period("M")):
        a = 0.6 * (1 + g.iloc[:, 0]).cumprod()
        b = 0.4 * (1 + g.iloc[:, 1]).cumprod()
        v = a + b
        m = v / v.shift(1).fillna(1.0) - 1
        if prev is not None:
            m.iloc[0] -= prev
        drift = abs(a.iloc[-1] / v.iloc[-1] - 0.6) + abs(b.iloc[-1] / v.iloc[-1] - 0.4)
        prev = 5e-4 * drift
        out.append(m)
    return pd.concat(out)


def drawdown(r: pd.Series) -> pd.Series:
    eq = (1 + r).cumprod()
    return eq / eq.cummax().clip(lower=1.0) - 1


def k_for_drawdown(ex: pd.Series, rf: pd.Series, target: float) -> float:
    lo, hi = 0.0, 40.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if -drawdown(rf + mid * ex).min() > target:
            hi = mid
        else:
            lo = mid
    return lo


def stats_of(r: pd.Series, rf: pd.Series, spy: pd.Series) -> dict:
    ex, sx = r - rf, spy - rf
    dd = drawdown(r)
    cagr = float((1 + r).prod() ** (TD / len(r)) - 1)
    return {
        "sharpe": round(float(ex.mean() / ex.std() * np.sqrt(TD)), 2),
        "excess_a_year": round(float(ex.mean() * TD), 4),
        "cagr": round(cagr, 4),
        "vol": round(float(r.std() * np.sqrt(TD)), 4),
        "max_drawdown": round(float(dd.min()), 4),
        "max_drawdown_on": str(dd.idxmin().date()),
        "calmar": round(cagr / abs(float(dd.min())), 2),
        "spy_beta": round(float(np.cov(ex, sx)[0, 1] / np.var(sx, ddof=1)), 2),
        "worst_day": round(float(r.min()), 4),
        "skew_monthly": round(
            float(((1 + r).groupby(r.index.to_period("M")).prod() - 1).skew()), 2
        ),
    }


def crash_legs(spy: pd.Series, depth: float = -0.10) -> list:
    """SPY's falls of 10% or more, peak to trough."""
    level = (1 + spy).cumprod()
    rows, peak, trough = [], level.index[0], None
    for d, v in level.items():
        if v >= level[peak]:
            if trough is not None:
                rows.append((peak, trough))
            peak, trough = d, None
        elif trough is None or v < level[trough]:
            trough = d
    if trough is not None:
        rows.append((peak, trough))
    return [(a, b) for a, b in rows if level[b] / level[a] - 1 <= depth]


def baseline(ctx) -> tuple[dict, dict]:
    book = recorded_book()
    ret = ctx.panel["ret"]
    mix = sixty_forty(ret["SPY"], ret["IEF"])
    idx = book.index.intersection(mix.index)
    rf = ctx.book.rf.reindex(idx).fillna(0.0)
    raw = {
        "Base book": book.loc[idx],
        "60/40": mix.loc[idx],
        "SPY": ret["SPY"].loc[idx],
    }
    spy = raw["SPY"]
    res: dict = {"window": [str(idx[0].date()), str(idx[-1].date())], "days": len(idx)}
    curves: dict = {}
    res["recorded"] = {k: stats_of(r, rf, spy) for k, r in raw.items()}
    for name in ("vol10", "dd10"):
        res[name], curves[name] = {}, {}
        for k, r in raw.items():
            ex = r - rf
            mult = (
                0.10 / float(ex.std() * np.sqrt(TD))
                if name == "vol10"
                else k_for_drawdown(ex, rf, 0.10)
            )
            s = rf + mult * ex
            res[name][k] = {"k": round(mult, 2), **stats_of(s, rf, spy)}
            curves[name][k] = s
    res["by_period"] = {
        p: {
            k: stats_of(r.loc[m], rf.loc[m], spy.loc[m])["sharpe"]
            for k, r in raw.items()
        }
        for p, m in (
            ("to 2021-12-31", idx <= ck.TRAIN),
            ("from 2022-01-01", idx > ck.TRAIN),
        )
    }
    res["crash_legs"] = [
        {
            "peak": str(a.date()),
            "trough": str(b.date()),
            **{
                k: round(float((1 + r.loc[(idx > a) & (idx <= b)]).prod() - 1), 4)
                for k, r in raw.items()
            },
        }
        for a, b in crash_legs(spy)
    ]
    return res, curves


SLEEVES = {
    "equities": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "Treasuries": ["SHY", "IEF", "TLT"],
    "commodities": ["GLD", "SLV", "USO", "CPER", "DBA", "GSG"],
}


def worst_stretches(ctx, deeper_than: float = 0.02) -> list:
    """The recorded base book's falls from a high, what the holdings added to each, and the alarms inside (post hoc).

    Dates and weights of the recorded run only; no return is grouped by the alarm."""
    st = ck.runs_dir() / ck.BOOK_RUN / "stages"
    w = ctx.book.weights
    px = pd.read_parquet(st / "01_data" / "prices.parquet")
    op = pd.read_parquet(st / "01_data" / "opens.parquet")
    night = (op / px.shift(1) - 1).reindex(w.index).fillna(0.0)
    day_ = (px / op - 1).reindex(w.index).fillna(0.0)
    add = w.shift(1) * night + w * day_
    dd = drawdown(recorded_book())
    rows = []
    for _, g in dd.groupby((dd == 0).cumsum()):
        if g.min() > -deeper_than:
            continue
        a, b = g.index[0], g.idxmin()
        seg = add.loc[(add.index > a) & (add.index <= b)]
        other = {k: float(seg[v].sum().sum()) for k, v in SLEEVES.items()}
        worst = min(other, key=other.get)
        out = ctx.out.reindex(seg.index).dropna()
        rows.append(
            {
                "peak": str(a.date()),
                "trough": str(b.date()),
                "fall": round(float(g.min()), 4),
                "four_funds": round(float(seg[ck.GATED].sum().sum()), 4),
                "worst_other": worst,
                "worst_other_part": round(other[worst], 4),
                "sessions": len(seg),
                "gate_out": int(out.sum()) if len(out) else None,
                "alarms": [str(d.date()) for d in ctx.sp["on"] if a < d <= b],
            }
        )
    return sorted(rows, key=lambda r: r["fall"])


# --------------------------------------------------------------------------------- figures
def layout(height: int, **kw) -> dict:
    base = dict(
        template="none",
        height=height,
        font=dict(family=FONT, size=12, color=INK2),
        margin=dict(l=58, r=18, t=18, b=44),
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        hoverlabel=dict(
            bgcolor="#ffffff",
            bordercolor=GRID,
            font=dict(color=INK, size=12),
            align="left",
        ),
        legend=dict(
            orientation="h", x=0, y=1.0, yanchor="bottom", font=dict(color=INK)
        ),
        showlegend=False,
    )
    base.update(kw)
    return base


def axis(title: str = "", **kw) -> dict:
    return dict(
        dict(
            title=dict(text=title, font=dict(size=11, color=INK2)),
            gridcolor=GRID,
            zeroline=False,
            linecolor=MUTED,
            automargin=True,
        ),
        **kw,
    )


def refline(y: float, text: str, xref: str = "paper") -> tuple[dict, dict]:
    line = dict(
        type="line", xref=xref, x0=0, x1=1, y0=y, y1=y, layer="below",
        line=dict(color=INK2, width=1.5, dash="6px,4px"),
    )  # fmt: skip
    note = dict(
        xref=xref, x=1, y=y, text=text, showarrow=False, xanchor="right", yanchor="bottom",
        font=dict(size=11, color=INK2), bgcolor="rgba(255,255,255,.85)",
    )  # fmt: skip
    return line, note


def pc(x: float, n: int = 1) -> str:
    v = round(100 * float(x), n) + 0.0  # + 0.0 turns -0.0 into 0.0
    return f"{v:{'+' if v else ''}.{n}f}%".replace("-", "−")


def bp(x: float) -> str:
    v = round(1e4 * float(x)) + 0
    return f"{v:{'+' if v else ''}d}".replace("-", "−")


def num(x, n: int = 2) -> str:
    if x is None or pd.isna(x):
        return ""
    return f"{round(float(x), n) + 0.0:,.{n}f}".replace(
        "-", "−"
    )  # + 0.0 turns -0.0 into 0.0


def day(d) -> str:
    d = pd.Timestamp(d)
    return f"{d.day} {d:%b %Y}"


def fig_payoff(trips: pd.DataFrame) -> dict:
    x = [f"{d:%Y-%m-%d}" for d in trips["on"]]
    disc = trips["discovery"].to_numpy()

    def series(col: str) -> tuple[list, list, list]:
        y = [round(100 * v, 2) for v in trips[col]]
        color = [MUTED if m else (BLUE if v > 0 else RED) for v, m in zip(y, disc)]
        text = [
            f"<b>{pc(v / 100, 2)}</b> for stepping out<br>{html.escape(t.event)}<br>{day(t.on)} to {day(t.off)}, "
            f"{t.sessions} sessions out<br>highest VIX {t.vix_max:.0f}; lowest point while out {pc(t.low)}<br>"
            f"net of a 12 bp round trip {pc(v / 100 - 0.0012, 2)}<br>on the base book {bp(t.book)} bp of NAV"
            for v, t in zip(y, trips.itertuples())
        ]
        return y, color, text

    sets = {k: series(k) for k in ("gross", "gross_a", "gross_b")}
    y, color, text = sets["gross"]
    data = [
        dict(
            type="bar", x=x, y=y, marker=dict(color=color, cornerradius=3), hovertext=text,
            hoverinfo="text", width=0.72,
        )
    ]  # fmt: skip
    i = int(np.flatnonzero(disc)[0])
    lay = layout(
        380,
        margin=dict(l=58, r=18, t=18, b=78),
        bargap=0.2,
        xaxis=axis(
            type="category", tickangle=-60, showgrid=False, tickfont=dict(size=10),
            tickvals=x, ticktext=[f"{pd.Timestamp(d):%b %Y}" for d in x],
        ),
        yaxis=axis("gain from stepping out, % of the four funds", ticksuffix="%", zeroline=True, zerolinecolor=INK2),
        annotations=[
            dict(
                x=x[i], y=y[i], text="March 2020, the episode<br>that gave the idea (not counted)", showarrow=False,
                xanchor="right", xshift=-12, yanchor="top", align="right", font=dict(size=11, color=INK2),
            )
        ],
    )  # fmt: skip
    rest = trips[~trips["discovery"]]
    notes = {
        k: f"Gain from stepping out, % of the four funds over cash, before cost. {len(rest)} alarms without March 2020: "
        f"mean {pc(rest[k].mean(), 2)}, {int((rest[k] <= 0).sum())} lost money, sum {pc(rest[k].sum())}."
        for k in sets
    }
    return {
        "data": data,
        "layout": lay,
        "discovery": i,
        "variants": {
            k: {"y": v[0], "color": v[1], "text": v[2], "note": notes[k]}
            for k, v in sets.items()
        },
    }


def fig_after(after: dict) -> dict:
    order = list(NAMES)[::-1]
    variants = {}
    for h in ("5", "10", "21"):
        a = [after[k][h] for k in order]
        variants[h] = {
            "after": [round(100 * r["after"], 3) for r in a],
            "se": [round(100 * r["se_after"], 3) for r in a],
            "other": [round(100 * r["other_days"], 3) for r in a],
            "text": [
                f"<b>{pc(r['after'], 2)}</b> after an alarm (33 alarms, standard error {100 * r['se_after']:.2f}%)<br>"
                f"{pc(r['other_days'], 2)} on all other days<br>negative after {100 * r['share_negative']:.0f}% of alarms<br>"
                f"with March 2020 counted: {pc(r['after_with_2020_03'], 2)}"
                for r in a
            ],
        }
    v, names = variants["10"], [NAMES[k] for k in order]
    data = [
        dict(
            type="scatter", mode="markers", name="all other days", x=v["other"], y=names,
            marker=dict(symbol="line-ns", size=18, line=dict(width=3, color=MUTED)), hoverinfo="skip",
        ),
        dict(
            type="scatter", mode="markers", name="after an alarm (bar: one standard error each way)", x=v["after"],
            y=names, marker=dict(size=11, color=BLUE, line=dict(width=2, color="#ffffff")),
            error_x=dict(type="data", array=v["se"], color=BLUE, thickness=2, width=0),
            hovertext=v["text"], hoverinfo="text",
        ),
    ]  # fmt: skip
    lay = layout(
        360,
        showlegend=True,
        margin=dict(l=10, r=18, t=34, b=44),
        xaxis=axis(
            "mean return over cash", ticksuffix="%", zeroline=True, zerolinecolor=INK2,
            range=[-1.4, 2.7],
        ),
        yaxis=axis(showgrid=False, tickfont=dict(color=INK)),
    )  # fmt: skip
    return {"data": data, "layout": lay, "variants": variants}


def fig_timeline(ctx) -> dict:
    v = ctx.macro[["VIXCLS", "VXVCLS"]].loc[ctx.win]
    ratio = (v["VIXCLS"] / v["VXVCLS"]).round(3)
    shapes = [
        dict(
            type="rect", yref="paper", y0=0, y1=1, x0=str(e.on.date()),
            x1=str((e.off if pd.notna(e.off) else ctx.win[-1]).date()), fillcolor="#cce3fd", line=dict(width=0),
            layer="below",
        )
        for e in ctx.sp.itertuples()
    ]  # fmt: skip
    line, note = refline(1.0, "VIX = VIX3M")
    marks = {
        "2008-10-10": "Lehman",
        "2011-08-08": "US downgrade",
        "2015-08-24": "yuan",
        "2018-02-05": "short-vol funds",
        "2020-03-12": "COVID",
        "2024-08-05": "yen carry",
        "2025-04-08": "tariffs",
    }
    notes = [
        dict(
            x=d, y=1, yref="paper", text=text, showarrow=False, yanchor="bottom", font=dict(size=10, color=INK2),
            xanchor="right" if text == "yen carry" else "center",
        )
        for d, text in marks.items()
    ]  # fmt: skip
    data = [
        dict(
            type="scatter", mode="lines", x=[f"{d:%Y-%m-%d}" for d in ctx.win], y=ratio.tolist(),
            line=dict(color=BLUE, width=1.3), customdata=v.round(1).to_numpy().tolist(),
            hovertemplate="%{x|%a %-d %b %Y}<br><b>%{y:.2f}</b> VIX / VIX3M<br>VIX %{customdata[0]}, VIX3M %{customdata[1]}"
            "<extra></extra>",
        )
    ]  # fmt: skip
    lay = layout(
        320,
        margin=dict(l=58, r=18, t=30, b=36),
        xaxis=axis(type="date", showgrid=False),
        yaxis=axis("VIX divided by VIX3M, closes", fixedrange=True),
        shapes=shapes + [line],
        annotations=notes + [note],
    )
    return {"data": data, "layout": lay}


def fig_paths(ctx, trips: pd.DataFrame) -> dict:
    """The four funds' equal weight over cash, from 21 sessions before to 42 after each alarm (training period)."""
    c = ck.cut(ctx.comp, ck.TRAIN)
    lv = (1 + c).cumprod()
    steps = np.arange(-21, 43)
    rows, data = {}, []
    for t in trips.itertuples():
        i = ctx.pos[t.on]
        at = [
            lv.iloc[i + s] / lv.iloc[i] - 1 if 0 <= i + s < len(lv) else np.nan
            for s in steps
        ]
        rows[t.on] = at
    frame = pd.DataFrame(rows, index=steps)
    disc = trips.loc[trips["discovery"], "on"].iloc[0]
    gfc = pd.Timestamp("2008-09-15")
    for t in trips.itertuples():
        if t.on in (disc, gfc):
            continue
        data.append(_path(frame[t.on], MUTED, 1, f"{t.event}, {day(t.on)}", 0.55))
    med = frame.drop(columns=[disc]).median(axis=1)
    data.append(_path(frame[gfc], AQUA, 2, "Lehman, September 2008"))
    data.append(_path(frame[disc], ORANGE, 2, "March 2020"))
    data.append(_path(med, BLUE, 3, "median of the 33 other alarms"))
    notes = [
        dict(
            x=42, y=tr["y"][-1], text=label, showarrow=False, xanchor="right", yanchor=anchor,
            font=dict(size=11, color=INK),
        )
        for tr, label, anchor in (
            (data[-3], "September 2008", "top"), (data[-2], "March 2020", "top"), (data[-1], "median", "bottom"),
        )
    ]  # fmt: skip
    return {
        "data": data,
        "layout": layout(
            400,
            hovermode="closest",
            xaxis=axis(
                "sessions from the alarm (0 = the close of the alarm day)",
                showgrid=False,
                dtick=7,
            ),
            yaxis=axis(
                "return over cash since the alarm",
                ticksuffix="%",
                zeroline=True,
                zerolinecolor=INK2,
            ),
            annotations=notes,
        ),
    }


def _path(
    s: pd.Series, color: str, width: float, name: str, opacity: float = 1.0
) -> dict:
    return dict(
        type="scatter", mode="lines", x=s.index.tolist(), y=[None if pd.isna(v) else round(100 * v, 2) for v in s],
        line=dict(color=color, width=width), opacity=opacity, name=name,
        hovertemplate=f"<b>%{{y:.1f}}%</b> after %{{x}} sessions<br>{html.escape(name)}<extra></extra>",
    )  # fmt: skip


def fig_weight(trips: pd.DataFrame) -> dict:
    rest, disc = trips[~trips["discovery"]], trips[trips["discovery"]]

    def dots(d: pd.DataFrame, color: str) -> dict:
        return dict(
            type="scatter", mode="markers", x=[round(100 * v, 1) for v in d["book_weight"]],
            y=[round(1e4 * v, 1) for v in d["book_low"]],
            marker=dict(size=11, color=color, line=dict(width=2, color="#ffffff")),
            hovertext=[
                f"<b>{1e4 * t.book_low:.0f} bp</b> of NAV at the worst close while out<br>{html.escape(t.event)}, {day(t.on)}"
                f"<br>the book held {100 * t.book_weight:.0f}% in the four funds"
                for t in d.itertuples()
            ],
            hoverinfo="text",
        )  # fmt: skip

    t = disc.iloc[0]
    g = trips[trips["on"] == pd.Timestamp("2008-09-15")].iloc[0]
    return {
        "data": [dots(rest, BLUE), dots(disc, ORANGE)],
        "layout": layout(
            340,
            hovermode="closest",
            xaxis=axis("weight of the four funds in the base book at the alarm", ticksuffix="%", showgrid=False, range=[-2, 50]),
            yaxis=axis("most these funds cost the book while out, bp of NAV", zeroline=True, zerolinecolor=INK2),
            annotations=[
                dict(x=100 * r["book_weight"], y=1e4 * r["book_low"], text=s, showarrow=False, xanchor=a, xshift=x,
                     font=dict(size=11, color=INK))
                for r, s, a, x in ((t, "March 2020", "right", -10), (g, "September 2008", "left", 10))
            ],
        ),
    }  # fmt: skip


def fig_curves(curves: dict, res: dict, scale: str) -> dict:
    """Growth of 1 on a log axis, and the drawdown under it; one scale per chart."""
    color = {"Base book": BLUE, "60/40": ORANGE, "SPY": INK2}
    data = []
    for k, r in curves.items():
        eq, dd = (1 + r).cumprod(), drawdown(r)
        x = "@book"  # one date list for all curves (SHARED in the page)
        label = f"{k} (×{res[scale][k]['k']:.2f})"
        data.append(
            dict(
                type="scatter", mode="lines", x=x, y=[round(float(v), 4) for v in eq], name=label, legendgroup=k,
                line=dict(color=color[k], width=2), hovertemplate="%{y:.2f}",
            )
        )  # fmt: skip
        data.append(
            dict(
                type="scatter", mode="lines", x=x, y=[round(100 * float(v), 2) for v in dd], name=label, legendgroup=k,
                showlegend=False, yaxis="y2", line=dict(color=color[k], width=1.5), hovertemplate="%{y:.1f}% drawdown",
            )
        )  # fmt: skip
    cut_at = str(ck.TRAIN.date())
    return {
        "data": data,
        "layout": layout(
            470,
            showlegend=True,
            hovermode="x unified",
            hoversubplots="axis",
            margin=dict(l=58, r=18, t=34, b=36),
            xaxis=axis(type="date", showgrid=False, anchor="y2", hoverformat="%a %-d %b %Y"),
            yaxis=axis("growth of 1, log scale", type="log", domain=[0.40, 1.0], tickvals=[0.8, 1, 1.5, 2, 3, 4, 5, 7], fixedrange=True),
            yaxis2=axis("drawdown", ticksuffix="%", domain=[0.0, 0.34], fixedrange=True),
            shapes=[dict(type="line", x0=cut_at, x1=cut_at, yref="paper", y0=0, y1=1, line=dict(color=INK2, width=1.5, dash="6px,4px"))],
            annotations=[dict(x=cut_at, y=1, yref="paper", text="the looks stop here", showarrow=False, xanchor="right", xshift=-4, yanchor="top", font=dict(size=11, color=INK2))],
        ),
    }  # fmt: skip


def fig_power(n_now: int) -> dict:
    ns = list(range(6, 91, 2))
    data = []
    for d, c in ((0.3, AQUA), (0.2, BLUE), (0.1, ORANGE)):
        data.append(
            dict(
                type="scatter", mode="lines", x=ns, y=[round(ck.pass_prob(n, d, 4), 4) for n in ns],
                line=dict(color=c, width=2), name=f"effect {d:g}", hovertemplate=f"<b>%{{y:.2f}}</b> with %{{x}} months, effect {d:g}<extra></extra>",
            )
        )  # fmt: skip
    now = ck.pass_prob(n_now, ck.PRIOR_D, 4)
    data.append(
        dict(
            type="scatter", mode="markers", x=[n_now], y=[round(now, 3)], marker=dict(size=12, color=BLUE, line=dict(width=2, color="#ffffff")),
            hovertemplate=f"<b>{now:.2f}</b>: today, {n_now} crisis months at the written prior 0.2<extra></extra>",
        )
    )  # fmt: skip
    line, note = refline(0.20, "0.20, when planned")
    line10, note10 = refline(0.10, "0.10, since 13 Dec")
    ends = [
        dict(x=90, y=tr["y"][-1], text=tr["name"], showarrow=False, xanchor="right", yanchor="bottom", font=dict(size=11, color=INK))
        for tr in data[:3]
    ]  # fmt: skip
    note.update(xref="x", x=28, xanchor="left")
    note10.update(yanchor="top")
    here = dict(x=n_now, y=now, text=f"today: {now:.2f}", showarrow=False, xanchor="left", xshift=9, yanchor="top", font=dict(size=11, color=INK))  # fmt: skip
    return {
        "data": data,
        "layout": layout(
            320,
            xaxis=axis("crisis months in the sample (the worst 10% of 60/40 months)", showgrid=False),
            yaxis=axis("probability that a test passes", range=[0, 0.8]),
            shapes=[line, line10],
            annotations=ends + [note, note10, here],
        ),
    }  # fmt: skip


def episode_data(ctx, trips: pd.DataFrame, mix: pd.Series) -> dict:
    """Daily closes on a calendar axis, training period only; a closed day is null, so the line breaks there."""
    days = pd.date_range(ctx.win[0], ck.TRAIN, freq="D")
    obs = ctx.fred[["VIXCLS", "VXVCLS"]].copy()
    obs.index = obs.index - pd.Timedelta(days=1)  # back to the day of the close
    sess = ctx.win[ctx.win <= ck.TRAIN]
    cols = {"VIX": obs["VIXCLS"], "VIX3M": obs["VXVCLS"]}
    ret = ctx.panel["ret"].loc[sess]
    for t in ck.SHOWN + ["SPY"]:
        cols[t] = 100 * (1 + ret[t].fillna(0.0)).cumprod()
    cols["60/40"] = 100 * (1 + mix.reindex(sess).fillna(0.0)).cumprod()
    out = {}
    for k, s in cols.items():
        s = s.reindex(sess).reindex(days)
        out[k] = [None if pd.isna(v) else round(float(v), 2) for v in s]
    return {
        "start": f"{days[0]:%Y-%m-%d}",
        "series": out,
        "trips": [
            {
                "on": f"{t.on:%Y-%m-%d}",
                "off": f"{t.off:%Y-%m-%d}",
                "event": t.event,
                "gross": round(100 * t.gross, 2),
                "low": round(100 * t.low, 2),
                "low_on": f"{t.low_on:%Y-%m-%d}",
                "low_to_off": int(t.low_to_off),
                "sessions": int(t.sessions),
                "book": round(1e4 * t.book),
                "book_low": round(1e4 * t.book_low),
                "weight": round(100 * t.book_weight),
            }
            for t in trips.itertuples()
        ],
    }


# --------------------------------------------------------------------------------- tables and page
def table(head: list[str], rows: list[list], left: int = 1, cls: str = "") -> str:
    th = "".join(
        f"<th{'' if i < left else ' class=n'}>{h}</th>" for i, h in enumerate(head)
    )
    body = "".join(
        "<tr>"
        + "".join(
            f"<td{'' if i < left else ' class=n'}>{c}</td>" for i, c in enumerate(r)
        )
        + "</tr>"
        for r in rows
    )
    return f'<div class="scroll"><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def scale_table(res: dict, scale: str) -> str:
    rows = [
        [
            k,
            f"×{s['k']:.2f}",
            pc(s["excess_a_year"]),
            num(100 * s["vol"], 1) + "%",
            pc(s["max_drawdown"]),
            num(s["calmar"]),
            pc(s["worst_day"]),
        ]
        for k, s in res[scale].items()
    ]
    return table(
        [
            "",
            "multiple",
            "over cash, a year",
            "volatility",
            "max drawdown",
            "Calmar",
            "worst day",
        ],
        rows,
    )


def alarm_table(panels: dict, trips: pd.DataFrame) -> str:
    by = {f"{t.on:%Y-%m-%d}": t for t in trips.itertuples()}
    rows = []
    for r in panels["P4"]:
        t = by.get(r["on"])
        seen = (
            [
                pc(t.low),
                pc(t.gross, 2),
                pc(t.net_3x, 2),
                bp(t.book),
            ]
            if t is not None
            else ["not read"] * 4
        )
        rows.append(
            [
                r["on"],
                r["off"],
                html.escape(r["event"]),
                r["sessions"],
                num(r["vix_max"], 0),
                *seen,
                "" if r["book_weight"] is None else f"{100 * r['book_weight']:.0f}%",
                num(r["trend_level"]),
                pc(r["comp_before"]),
            ]
        )
    head = [
        "out from", "back in", "event (my attribution)", "sessions out", "highest VIX", "lowest point while out",
        "gain from stepping out", "net of 12 bp", "base book, bp of NAV", "book weight", "trend gate",
        "against the month's high",
    ]  # fmt: skip
    return table(head, rows, left=3, cls="alarms")


QUESTIONS = {
    "P7-1": ("Do the four funds return less in the 10 sessions after an alarm?", 1, "bp over 10 sessions"),
    "P7-2": ("Do they return less while the gate is out?", 2, "bp a day"),
    "P7-3": ("Does the base book's own holding of them earn less while the gate is out?", 2, "bp of NAV a day"),
}  # fmt: skip


def looks_table(shown: dict, results: dict) -> str:
    word = {
        "P7-1": results["p7_after_gate_on"],
        "P7-2": results["p7_in_minus_out"],
        "P7-3": results["p7_book_contribution"],
    }
    rows = []
    for k, (q, n, unit) in QUESTIONS.items():
        b = shown["bundles"][k]
        r, w = b["recorded"], b["variants"]["with 2020-03"]
        rows.append(
            [
                q,
                f"<b>{word[k]['status']}</b>",
                f"{num(1e4 * r['slope'], n)} {unit}",
                num(r["t"]),
                num(r["p_value"]),
                num(b["placebo"]["p"]),
                num(b["episodes"]["p"]),
                num(r["bh_adjusted_p"]),
                f"{num(1e4 * w['slope'], n)} (t {num(w['t'])})",
            ]
        )
    head = [
        "question", "answer", "how much less", "t", "p, daily data", "p, shifted dates", "p, one per alarm",
        "p, family corrected", "with March 2020",
    ]  # fmt: skip
    return table(head, rows, left=2, cls="looks")


def stretch_table(rows: list) -> str:
    body = []
    for r in rows:
        if r["gate_out"] is None:
            seen = "no VIX3M history yet"
        else:
            seen = f"{r['gate_out']} of {r['sessions']} sessions"
        body.append(
            [
                f"{day(r['peak'])} to {day(r['trough'])}",
                pc(r["fall"]),
                pc(r["four_funds"]),
                f"{r['worst_other']} {pc(r['worst_other_part'])}",
                seen,
            ]
        )
    return table(
        [
            "peak to trough",
            "fall",
            "from the four funds",
            "worst other group",
            "alarm on",
        ],
        body,
    )


def facts(
    ctx, shown: dict, trips: pd.DataFrame, res: dict, power: dict, stretches: list
) -> dict:
    """Every number the page's text uses, as printed."""
    s = shown["round_trip_summary"]
    ex, wi = s["without 2020-03"], s["with 2020-03"]
    ex08 = s["without 2020-03 and 2008-09"]
    crash = next(r for r in stretches if r["peak"] == "2020-03-06")
    by = {f"{t.on:%Y-%m-%d}": t for t in trips.itertuples()}
    m20, g08, a19 = by["2020-02-26"], by["2008-09-15"], by["2019-08-07"]
    days = shown["day_means"]["P7-2"]
    ep = shown["bundles"]["P7-2"]["episodes"]
    b = shown["bundles"]["P7-1"]["variants"]["without 2020-03 and 2008-09"]
    ratio = (ctx.macro["VIXCLS"] / ctx.macro["VXVCLS"]).loc[ctx.win]
    gross = ctx.book.weights.drop(columns=["SGOV", "BIL"]).abs().sum(axis=1)
    gross = gross.loc[res["window"][0] :]
    k = res["vol10"]["Base book"]["k"]
    sh = res["by_period"]
    years = (ctx.win[-1] - ctx.win[0]).days / 365.25
    return {
        "n": str(ex["round_trips"]),
        "losses": str(ex["losses"]),
        "wins": str(ex["wins"]),
        "mean": pc(ex["mean_gross"], 2),
        "mean_abs": f"{100 * abs(ex['mean_gross']):.2f}%",
        "mean_se": f"{100 * abs(ep['mean'] / ep['t']):.2f}%",
        "sum_abs": f"{100 * abs(ex['sum_gross']):.1f}%",
        "mean_win": f"{100 * ex['mean_win']:.1f}%",
        "mean_loss": f"{100 * abs(ex['mean_loss']):.1f}%",
        "in_bp": num(days["in_bp"]),
        "out_bp": num(days["out_bp"]),
        "m20": pc(m20.gross),
        "m20_abs": f"{100 * m20.gross:.1f}%",
        "m20_book": pc(m20.book),
        "m20_low": f"{100 * abs(m20.low):.1f}%",
        "low_med": f"{100 * abs(trips.loc[~trips['discovery'], 'low'].median()):.1f}%",
        "g08": f"{100 * g08.gross:.1f}%",
        "g08_a": f"{100 * g08.gross_a:.1f}%",
        "g08_b": f"{100 * g08.gross_b:.1f}%",
        "g08_low": f"{100 * abs(g08.low):.1f}%",
        "book_sum": pc(ex["book_sum_gross"]),
        "book_sum_abs": f"{100 * abs(ex['book_sum_gross']):.1f}%",
        "book_cost": f"{100 * ex['book_sum_cost_1x']:.1f}%",
        "book_net_abs": f"{100 * abs(ex['book_sum_gross'] - ex['book_sum_cost_1x']):.1f}%",
        "m20_book_abs": f"{100 * m20.book:.1f}%",
        "m20_fall": f"{100 * abs(crash['fall']):.1f}%",
        "m20_part": f"{100 * abs(crash['four_funds']):.1f}",
        "g08_book": f"{100 * g08.book:.1f}%",
        "n_ex08": str(ex08["round_trips"]),
        "book_ex08": f"{100 * abs(ex08['book_sum_gross']):.1f}%",
        "book_sum_with": pc(wi["book_sum_gross"]),
        "w20": f"{100 * m20.book_weight:.0f}%",
        "w19": f"{100 * a19.book_weight:.0f}%",
        "look1_ex08": num(1e4 * b["slope"], 1),
        "power": num(power["pass_at_prior_k4"]),
        "power5": num(power["pass_at_prior_k5"]),
        "crisis": str(power["crisis_months"]),
        "ratio": num(ratio.median()),
        "per_year": num(len(ctx.sp) / years, 1),
        "median_out": f"{ctx.sp['sessions'].median():.0f}",
        "window": f"{day(res['window'][0])} to {day(res['window'][1])}, {res['days']:,} sessions",
        "sh_book_21": num(sh["to 2021-12-31"]["Base book"]),
        "sh_mix_21": num(sh["to 2021-12-31"]["60/40"]),
        "sh_book_22": num(sh["from 2022-01-01"]["Base book"]),
        "sh_mix_22": num(sh["from 2022-01-01"]["60/40"]),
        "k_book": f"{k:.1f}",
        "gross_mean": f"{100 * k * gross.mean():.0f}%",
        "gross_max": f"{100 * k * gross.max():.0f}%",
        "stretches": str(len(stretches)),
    }


def read(name: str):
    return json.loads((HERE / name).read_text())


def dump(x) -> str:
    """JSON that is safe inside a script element."""
    return json.dumps(x, separators=(",", ":")).replace("</", "<\\/")


def build() -> None:
    from plotly.offline import get_plotlyjs

    ctx = ck.build_context()
    panels, shown = read("data/panels.json"), read("data/looks_display.json")
    results = {r["check"]: r for r in read("eda_results.json")}
    power = results["power_measured"]["numbers"]
    trips = pd.DataFrame(shown["round_trips"])
    for c in ("on", "off", "low_on"):
        trips[c] = pd.to_datetime(trips[c])
    trips["event"] = [ck.EVENTS[f"{d:%Y-%m-%d}"][0] for d in trips["on"]]
    res, curves = baseline(ctx)
    res["worst_stretches"] = worst_stretches(ctx)
    (HERE / "data" / "baseline.json").write_text(json.dumps(res, indent=1) + "\n")
    mix = sixty_forty(ctx.panel["ret"]["SPY"], ctx.panel["ret"]["IEF"])
    figs = {
        "payoff": fig_payoff(trips),
        "after": fig_after(shown["after_gate_on"]),
        "timeline": fig_timeline(ctx),
        "paths": fig_paths(ctx, trips),
        "weight": fig_weight(trips),
        "vol10": fig_curves(curves["vol10"], res, "vol10"),
        "dd10": fig_curves(curves["dd10"], res, "dd10"),
        "power": fig_power(power["crisis_months"]),
    }
    after = shown["after_gate_on"]
    after_rows = [
        [NAMES[k]]
        + [
            f"{pc(after[k][h]['after'], 2)} <span class=q>± {100 * after[k][h]['se_after']:.2f}</span> / "
            f"{pc(after[k][h]['other_days'], 2)}"
            for h in ("5", "10", "21")
        ]
        for k in NAMES
    ]
    legs = [
        [
            f"{day(g['peak'])} to {day(g['trough'])}",
            pc(g["SPY"]),
            pc(g["60/40"]),
            pc(g["Base book"]),
        ]
        for g in res["crash_legs"]
    ]
    rec = [
        [
            k, num(s["sharpe"]), pc(s["cagr"]), num(100 * s["vol"], 1) + "%",
            f"{pc(s['max_drawdown'])} ({pd.Timestamp(s['max_drawdown_on']):%b %Y})", num(s["calmar"]), num(s["spy_beta"]),
            num(s["skew_monthly"]),
        ]
        for k, s in res["recorded"].items()
    ]  # fmt: skip
    dates = [f"{d:%Y-%m-%d}" for d in curves["vol10"]["SPY"].index]
    fill = {
        **facts(ctx, shown, trips, res, power, res["worst_stretches"]),
        "payoff_note": figs["payoff"]["variants"]["gross"]["note"],
        "AFTER_TABLE": table(["after an alarm ± standard error / on other days", "5 sessions", "10 sessions", "21 sessions"], after_rows),
        "LOOKS_TABLE": looks_table(shown, results),
        "STRETCH_TABLE": stretch_table(res["worst_stretches"]),
        "RECORDED_TABLE": table(["as recorded", "Sharpe", "growth a year", "volatility", "max drawdown", "Calmar", "SPY beta", "skew, monthly"], rec),
        "VOL_TABLE": scale_table(res, "vol10"),
        "DD_TABLE": scale_table(res, "dd10"),
        "LEGS_TABLE": table(["SPY falls of 10% or more, as recorded", "SPY", "60/40", "base book"], legs),
        "ALARM_TABLE": alarm_table(panels, trips),
        "CSS": (OUT / "page.css").read_text(),
        "JS": (OUT / "page.js").read_text(),
        "SHARED": dump({"book": dates}),
        "FIGS": dump(figs),
        "EPISODES": dump(episode_data(ctx, trips, mix)),
        "PLOTLY": base64.b64encode(gzip.compress(get_plotlyjs().encode(), 9, mtime=0)).decode(),
    }  # fmt: skip
    template = (OUT / "template.html").read_text()
    used = set(re.findall(r"{{(\w+)}}", template))
    assert used == set(fill), (used - set(fill), set(fill) - used)
    page = re.sub(r"{{(\w+)}}", lambda m: fill[m[1]], template)
    (OUT / "2026-12-14_IDEA-089_VIX倒挂撤信用基金_数据探索.html").write_text(page)
    print(
        "report/2026-12-14_IDEA-089_VIX倒挂撤信用基金_数据探索.html",
        f"{(OUT / '2026-12-14_IDEA-089_VIX倒挂撤信用基金_数据探索.html').stat().st_size / 1024:,.0f} KB",
    )
    print(
        json.dumps(
            {k: v for k, v in fill.items() if k.islower()}, indent=1, ensure_ascii=False
        )
    )


def pictures() -> None:
    """Static pictures of the page's charts for eda.md and the theme's share report (GitHub shows no script), taken from
    the page itself with the installed Chrome. The March 2020 picture keeps the page's title, caption and source line.
    """
    from playwright.sync_api import sync_playwright

    (HERE / "figures").mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page(
            viewport={"width": 1000, "height": 900}, device_scale_factor=2
        )
        page.goto((OUT / "2026-12-14_IDEA-089_VIX倒挂撤信用基金_数据探索.html").as_uri())
        page.wait_for_selector("body[data-ready=yes]", timeout=60_000)
        for name in ("payoff", "vol10", "paths", "weight"):
            page.locator(f"#{name}").screenshot(path=HERE / "figures" / f"{name}.png")
        clip = page.evaluate(
            """() => {
                const title = document.getElementById('episode-title').getBoundingClientRect();
                const figure = document.getElementById('episode').closest('figure');
                const note = figure.nextElementSibling.getBoundingClientRect();
                return {x: title.left - 8, y: title.top + scrollY - 8, width: title.width + 16, height: note.bottom - title.top + 16};
            }"""
        )
        page.screenshot(
            path=HERE / "figures" / "episode_2020_03.png", clip=clip, full_page=True
        )
        browser.close()


if __name__ == "__main__":
    pictures() if sys.argv[1:] == ["pictures"] else build()

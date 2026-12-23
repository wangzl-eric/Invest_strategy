"""Interactive (plotly) charts for the research pack: notebook and research browser.

The owner asked for interactive charts (2026-11-07): zoom, hover values, toggle series. Every
chart here mirrors one in ``plots`` (same name, same data preparation), so the notebook and
the browser show interactive versions of exactly what ``report.md`` shows as a static PNG
(GitHub cannot run plotly). ``*_figures`` return ``{stem: Figure}`` keyed like the report's
``report_assets/<stem>.png``, so the browser can swap each picture for its live chart.
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional, Tuple

import numpy as np
import pandas as pd
import plotly.graph_objects as go

TRADING_DAYS = 252
SAME_BOOKS = "Growth of $1 above cash, every book at 10% volatility a year"
SAME_DRAWDOWN = "Drawdown above cash, every book at 10% volatility a year"
RAW_TITLE = "Cumulative {column} excess return as run (sum of daily returns)"
CUMULATIVE_TITLE = "Cumulative {column} excess return, every book at 10% volatility a year (sum of daily returns)"
COLORS = (
    "#2F5D8A",
    "#C8553D",
    "#5B8E3E",
    "#8E6C8A",
    "#D4A017",
    "#4A4A4A",
    "#3E8E8E",
    "#B05F8A",
)


def _layout(
    fig: go.Figure, title: str, height: int = 340, ytitle: str = ""
) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, x=0.01, font=dict(size=14)),
        height=height,
        margin=dict(l=50, r=20, t=44, b=36),
        template="plotly_white",
        hovermode="x unified",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.0,
            xanchor="right",
            x=1,
            font=dict(size=11),
        ),
        yaxis_title=ytitle,
    )
    fig.update_xaxes(showgrid=True, gridcolor="rgba(0,0,0,0.06)")
    fig.update_yaxes(
        showgrid=True,
        gridcolor="rgba(0,0,0,0.06)",
        zeroline=True,
        zerolinecolor="rgba(0,0,0,0.3)",
    )
    return fig


def _scatter(x, y, name: str, i: int, **kw) -> go.Scatter:
    cls = go.Scattergl if len(x) > 3000 else go.Scatter
    return cls(
        x=x,
        y=y,
        name=str(name),
        mode="lines",
        line=dict(width=1.3, color=COLORS[i % len(COLORS)]),
        **kw,
    )


def lines(
    frame: pd.DataFrame | pd.Series, title: str, ylabel: str = "", max_lines: int = 12
) -> go.Figure:
    """One line per column (scores, weights, a traced intermediate); click legend to toggle."""
    frame = frame.to_frame() if isinstance(frame, pd.Series) else frame
    fig = go.Figure()
    for i, col in enumerate(list(frame.columns)[:max_lines]):
        s = frame[col].dropna()
        fig.add_trace(_scatter(s.index, s.values, col, i))
    return _layout(fig, title, ytitle=ylabel)


def ic(ic_daily: pd.DataFrame, gate_col: str, horizon: int) -> go.Figure:
    s = ic_daily[gate_col].dropna()
    fig = go.Figure()
    fig.add_trace(
        go.Scattergl(
            x=s.index,
            y=s.values,
            name="daily",
            mode="lines",
            line=dict(width=0.6, color="rgba(120,120,120,0.35)"),
        )
    )
    fig.add_trace(
        _scatter(
            s.index,
            s.rolling(TRADING_DAYS, min_periods=60).mean(),
            "1-year rolling mean",
            0,
        )
    )
    fig.add_trace(
        _scatter(
            s.index, s.expanding(min_periods=60).mean(), "running mean (to date)", 1
        )
    )
    note = " (pooled time-series IC, not bounded by ±1)" if gate_col == "ic" else ""
    return _layout(
        fig, f"Daily {gate_col} vs the {horizon}-day forward excess return{note}"
    )


def folds(fold_ic: Mapping[str, Any]) -> go.Figure:
    fig = go.Figure()
    if not fold_ic.get("available"):
        fig.add_annotation(
            text=fold_ic.get("reason", "folds not available"), showarrow=False
        )
        return _layout(fig, "IC by test fold", 280)
    f = fold_ic["folds"]
    labels = [f"{x['start'][:7]}–{x['end'][:7]}" for x in f]
    vals = [x["mean_ic"] for x in f]
    fig.add_trace(
        go.Bar(
            x=labels,
            y=vals,
            marker_color=[COLORS[2] if v > 0 else COLORS[1] for v in vals],
            name="mean IC",
        )
    )
    return _layout(
        fig,
        f"IC by test fold ({fold_ic['n_positive']}/{fold_ic['n_folds']} positive)",
        280,
    )


def decay(d: Mapping[str, Any]) -> go.Figure:
    by_lag = {int(k): v for k, v in d["ic_by_lag"].items()}
    fig = go.Figure(
        go.Scatter(
            x=list(by_lag),
            y=list(by_lag.values()),
            mode="lines+markers",
            line=dict(color=COLORS[0]),
            name="IC",
        )
    )
    hl = d.get("half_life_days")
    fig = _layout(
        fig,
        f"IC decay (half-life {'n/a' if hl is None else 'not defined: IC not positive' if hl == 0 else f'{hl:.1f} days'})",
        280,
    )
    fig.update_xaxes(title="lag (sessions)")
    return fig


def baselines(battery: Mapping[str, Any]) -> go.Figure:
    names = ["signal"] + list(battery["baselines"])
    vals = [battery["primary"]["mean"]] + [
        b.get("ic_mean") for b in battery["baselines"].values()
    ]
    fig = go.Figure(
        go.Bar(
            x=names, y=vals, marker_color=[COLORS[0]] + [COLORS[5]] * (len(names) - 1)
        )
    )
    return _layout(fig, f"Mean {battery['gate_statistic']}: signal vs baselines", 280)


def at_same_volatility(
    portfolios: Mapping[str, pd.DataFrame], column: str = "net"
) -> Dict[str, pd.Series]:
    """Each book's daily excess return at 10% volatility a year, under its name and multiple (DX162, G275)."""
    from knowledge.shared.book_chart import to_volatility

    drawn, k = to_volatility(
        pd.DataFrame({n: pf[column] for n, pf in portfolios.items() if column in pf})
    )
    return {f"{n} (x{k[n]:.2f})": drawn[n].dropna() for n in drawn}


def funded_at_same_volatility(
    returns: Mapping[str, pd.Series], dtb3: pd.Series
) -> Tuple[Dict[str, pd.Series], Dict[str, float]]:
    """Books whose returns include cash, less the bill rate, at 10% volatility a year; and the multiple of each (G276)."""
    from alpha_research.backtests.reporting.raw_sharpe import cash_per_session
    from knowledge.shared.book_chart import to_volatility

    r = pd.DataFrame({n: s for n, s in returns.items()})
    drawn, k = to_volatility(r.sub(cash_per_session(dtb3, r.index), axis=0))
    return {n: drawn[n].dropna() for n in drawn}, {n: float(k[n]) for n in drawn}


def cumulative(
    portfolios: Mapping[str, pd.DataFrame], column: str = "net"
) -> go.Figure:
    fig = go.Figure()
    for i, (name, r) in enumerate(at_same_volatility(portfolios, column).items()):
        s = r.cumsum()
        fig.add_trace(_scatter(s.index, s.values, name, i))
    return _layout(fig, CUMULATIVE_TITLE.format(column=column))


def cumulative_raw(
    portfolios: Mapping[str, pd.DataFrame], column: str = "net"
) -> go.Figure:
    """The same books as they were run, each at its own volatility: behind the report's 原样 fold."""
    fig = go.Figure()
    for i, (name, pf) in enumerate(portfolios.items()):
        if column in pf:
            s = pf[column].dropna().cumsum()
            fig.add_trace(_scatter(s.index, s.values, name, i))
    return _layout(fig, RAW_TITLE.format(column=column))


def books(returns: Mapping[str, pd.Series], title: str = "Growth of $1") -> go.Figure:
    fig = go.Figure()
    for i, (name, r) in enumerate(returns.items()):
        r = r.dropna()
        eq = (1 + r).cumprod()
        fig.add_trace(_scatter(eq.index, eq.values, name, i))
    fig = _layout(fig, title)
    fig.update_yaxes(type="log")
    return fig


def drawdowns(returns: Mapping[str, pd.Series], title: str = "Drawdown") -> go.Figure:
    fig = go.Figure()
    for i, (name, r) in enumerate(returns.items()):
        eq = (1 + r.dropna()).cumprod()
        dd = eq / eq.cummax() - 1
        fig.add_trace(
            _scatter(dd.index, dd.values, name, i, fill="tozeroy" if i == 0 else None)
        )
    fig = _layout(fig, title, 280)
    fig.update_yaxes(tickformat=".0%")
    return fig


def crisis(worst: Mapping[str, Mapping[str, float]]) -> go.Figure:
    months = [m[:7] for m in worst]
    fig = go.Figure()
    for i, (key, label) in enumerate(
        (
            ("benchmark", "benchmark"),
            ("ungated_vm", "ungated (vol-matched)"),
            ("gated_vm", "gated (vol-matched)"),
        )
    ):
        fig.add_trace(
            go.Bar(
                x=months,
                y=[v[key] for v in worst.values()],
                name=label,
                marker_color=(COLORS[5], COLORS[0], COLORS[2])[i],
            )
        )
    fig = _layout(fig, "The five worst benchmark months", 300)
    fig.update_layout(barmode="group", hovermode="closest")
    fig.update_yaxes(tickformat=".1%")
    return fig


# ---------------------------------------------------------------------------
# One set per test type, keyed like the report's PNG stems
# ---------------------------------------------------------------------------


def screen_figures(
    *, battery, scores, eval_frames, traced: Optional[Dict[str, Any]] = None
) -> Dict[str, go.Figure]:
    gate = battery["gate_statistic"]
    figs = {"scores": lines(scores, "Signal scores (as of each date)")}
    for name, value in (traced or {}).items():
        frame = value.to_frame() if isinstance(value, pd.Series) else value
        if isinstance(frame, pd.DataFrame) and isinstance(
            frame.index, pd.DatetimeIndex
        ):
            figs[f"feature_{name}"] = lines(frame, f"Signal intermediate: {name}")
    figs["ic"] = ic(eval_frames["ic_daily_primary"], gate, battery["primary_horizon"])
    figs["folds"] = folds(battery["fold_ic"])
    figs["decay"] = decay(battery["decay"])
    figs["baselines"] = baselines(battery)
    portfolios = {
        k.replace("portfolio_", ""): v
        for k, v in eval_frames.items()
        if k.startswith("portfolio_")
    }
    figs["cumulative"] = cumulative(portfolios)
    figs["cumulative_raw"] = cumulative_raw(portfolios)
    return figs


def screen_figures_from(store) -> Dict[str, go.Figure]:
    rec = store.manifest()
    eval_frames = {
        e["name"]: store.get(e["stage"], e["name"])
        for e in rec["entries"]
        if e["stage"] in ("04_eval", "05_portfolio") and e["kind"] != "json"
    }
    traced = {
        e["name"]: store.get("02_features", e["name"])
        for e in store.entries("02_features")
    }
    figs = screen_figures(
        battery=store.get("04_eval", "battery"),
        scores=store.get("03_scores", "scores"),
        eval_frames=eval_frames,
        traced=traced,
    )
    if store.entries("05b_native"):
        nat = store.get("05b_native", "native")
        figs["native"] = books(
            {k: store.get("05b_native", f"native_returns_{k}") for k in nat},
            "Native replay (growth of $1)",
        )
    return figs


def condition_figures_from(store) -> Dict[str, go.Figure]:
    gate = store.get("02_features", "gate")
    w = store.get("03_scores", "weights_gated")
    start = w.dropna(how="all").index.min()
    rets = {b: store.get("05_portfolio", f"returns_{b}") for b in ("ungated", "gated")}
    figs: Dict[str, go.Figure] = {}
    for e in store.entries("02_features"):
        if e["name"] == "gate" or e["kind"] == "json":
            continue
        v = store.get("02_features", e["name"])
        frame = v.to_frame() if isinstance(v, pd.Series) else v
        if isinstance(frame.index, pd.DatetimeIndex):
            figs[f"feature_{e['name']}"] = lines(
                frame.loc[start:], f"Conditioner: {e['name']}"
            )
    figs["gate"] = lines(gate.loc[start:], "Gate by instrument (1 = fully invested)")
    same, _ = funded_at_same_volatility(
        rets, store.get("01_data", "fred.value")["DTB3"]
    )
    figs["books"] = books(same, SAME_BOOKS)
    figs["books_raw"] = books(rets)
    figs["drawdown"] = drawdowns(same, SAME_DRAWDOWN)
    figs["drawdown_raw"] = drawdowns(rets)
    figs["crisis"] = crisis(store.get("04_eval", "battery")["crisis_months"]["worst_5"])
    nat = store.get("05b_native", "native")
    figs["native"] = books(
        {
            **{f"{b} (review engine)": rets[b] for b in rets},
            **{
                f"{b} (native ${nat[b]['capital']:,.0f})": store.get(
                    "05b_native", f"native_returns_{b}"
                )
                for b in rets
            },
        },
        "Review engine vs native replay (growth of $1)",
    )
    return figs


def review_figures_from(store) -> Dict[str, go.Figure]:
    rep = store.get("05b_native", "replay")
    vec = store.get("05_portfolio", "vectorized_returns")
    nat = store.get("05b_native", "native_returns_design")
    return {
        "books": books(
            {"vectorized": vec, f"native ${rep['design_capital']:,.0f}": nat},
            "Vectorized vs native replay (growth of $1)",
        ),
        "drawdown": drawdowns({"native (primary)": nat}),
        "weights": lines(
            store.get("03_scores", "target_weights").dropna(how="all"), "Target weights"
        ),
    }


def figures_from(kind: str, store) -> Dict[str, go.Figure]:
    return {
        "quick_screen": screen_figures_from,
        "conditional_screen": condition_figures_from,
        "formal_review": review_figures_from,
    }[kind](store)


def preview(value: Any, title: str) -> Optional[go.Figure]:
    """An interactive preview of one stage, if it is a dated numeric frame or series."""
    frame = value.to_frame() if isinstance(value, pd.Series) else value
    if not isinstance(frame, pd.DataFrame) or not isinstance(
        frame.index, pd.DatetimeIndex
    ):
        return None
    num = frame.select_dtypes("number")
    if num.empty or num.dropna(how="all").empty:
        return None
    return lines(num.replace([np.inf, -np.inf], np.nan), title)


__all__ = [
    "baselines",
    "books",
    "condition_figures_from",
    "crisis",
    "cumulative",
    "cumulative_raw",
    "decay",
    "drawdowns",
    "figures_from",
    "folds",
    "funded_at_same_volatility",
    "ic",
    "lines",
    "preview",
    "review_figures_from",
    "screen_figures",
    "screen_figures_from",
]

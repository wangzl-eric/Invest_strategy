# 2026-12-13: written by researcher ml-lit-basis (IDEA-091 EDA, theme base-book).
"""The charts of the IDEA-091 EDA, from saved files only: Plotly for page.py, matplotlib for eda.md.

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_won_back_falls/charts.py   # eda_assets/*.png

Draws the files of data/clean/ (untraded closes carried forward, see clean_prices.py); the size chart also shows the size
on the prices as recorded while the false copper price was in the window. Nothing is computed from prices here, and the core
with the rule appears as a size only: its return belongs to a recorded test.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go

plt.switch_backend("Agg")
HERE = Path(__file__).resolve().parent
INK, MUTED, GRID = "#1f2937", "#6b7280", "#e7e7e7"
USUAL, WITHOUT = "#1f2937", "#0d9488"
WON, OTHER, SMALL = "#7c3aed", "#d97706", "#cbd5e1"
STREAMS = {
    "core": ("主体（没有这条规则）", "core, without the rule", "#000000", 2.2),
    "sixty_forty": ("60/40", "60/40", "#D55E00", 1.6),
    "spy": ("SPY 买入持有", "SPY, bought and held", "#0072B2", 1.4),
}
KNOWN = ("2020-03", "2008-09", "2008-10")
NORMAL = 100 * 0.021 / np.sqrt(12)
HORIZON = {
    "quarter": ("之后一个季度", "next quarter"),
    "rest": ("再往后三个季度", "the three quarters after that"),
}
TOP = 120  # a month that ends above its old high has won back more than 100%: drawn at the top, the value on hover


def load(folder: Path = HERE) -> Dict[str, Any]:
    data, clean = folder / "data", folder / "data" / "clean"
    size = pd.read_csv(clean / "size.csv", index_col=0, parse_dates=True)
    size["kind"] = size["kind"].fillna("")
    first = pd.read_csv(data / "size.csv", index_col=0, parse_dates=True)
    size["recorded"] = first["invested_usual"]

    def by_name(path: Path) -> Dict[str, Any]:
        return {c["check"]: c for c in json.loads(path.read_text())}

    return {
        "size": size,
        "forecasts": pd.read_csv(clean / "forecasts.csv", parse_dates=["month"]),
        "baseline": pd.read_csv(clean / "baseline.csv", index_col=0, parse_dates=True),
        "baseline_stats": json.loads((data / "baseline.json").read_text()),
        "panels": json.loads((clean / "panels.json").read_text()),
        "months": pd.read_csv(clean / "months.csv", index_col=0),
        "estimator": json.loads((clean / "estimator.json").read_text()),
        "checks": by_name(clean / "results.json"),
        "planned": by_name(folder / "eda_results.json"),
    }


def false_stretch(s: pd.DataFrame) -> pd.Series:
    """The size on recorded prices from the rebalance before it left the true one to the rebalance after it came back."""
    off = np.flatnonzero((s["recorded"] / s["invested_usual"] - 1).abs() > 0.05)
    return s["recorded"].iloc[off[0] - 1 : off[-1] + 2]


def month(t: pd.Timestamp) -> str:
    return f"{t:%Y-%m}"


def is_known(t: pd.Timestamp) -> bool:
    return month(t) in KNOWN


def won_back(x: pd.Series) -> pd.Series:
    """Percent won back, at most TOP on the chart."""
    return (100 * x).clip(upper=TOP)


# ---------------------------------------------------------------------------------------------------------------------
# Plotly, in Chinese
# ---------------------------------------------------------------------------------------------------------------------


def base_layout(height: int, **kw: Any) -> Dict[str, Any]:
    return {
        "height": height,
        "font": {
            "family": 'system-ui,-apple-system,"PingFang SC",sans-serif',
            "size": 12,
            "color": INK,
        },
        "paper_bgcolor": "#fff",
        "plot_bgcolor": "#fff",
        "margin": {"l": 58, "r": 14, "t": 48, "b": 46},
        "legend": {"orientation": "h", "x": 0, "y": 1, "yanchor": "bottom"},
        "hoverlabel": {"align": "left"},
    } | kw


def axis(title: str, **kw: Any) -> Dict[str, Any]:
    return {
        "title": {"text": title, "font": {"size": 11}},
        "gridcolor": GRID,
        "zeroline": False,
    } | kw


def falls(d: Dict[str, Any]) -> go.Figure:
    """Every month: how deep the core fell inside it, and how much was won back at the rebalance."""
    s = d["size"].dropna(subset=["fall"])
    s = s[s["fall"] > 0]
    fig = go.Figure()
    for kind, name, color, symbol, size in (
        ("", "跌得不到一个平常月", SMALL, "circle", 6),
        ("not won back", "跌够了，没赚回一半", OTHER, "diamond", 9),
        ("won back", "跌够了，赚回一半以上（规则管的月份）", WON, "circle", 9),
    ):
        x = s[s["kind"] == kind]
        fig.add_trace(
            go.Scatter(
                x=100 * x["fall"],
                y=won_back(x["won_back"]),
                mode="markers",
                name=name,
                marker={
                    "color": color,
                    "symbol": symbol,
                    "size": size,
                    "line": {"color": "#fff", "width": 1},
                },
                customdata=[
                    [month(t), round(100 * v)] for t, v in x["won_back"].items()
                ],
                hovertemplate="%{customdata[0]}<br>月内跌了 %{x:.2f}%<br>赚回 %{customdata[1]}%<extra></extra>",
            )
        )
    where = {  # clear of the other months, on a phone too
        "2008-09": {"ax": 14, "ay": 0, "xanchor": "left"},
        "2008-10": {"ax": 12, "ay": -20},
        "2020-03": {"ax": -14, "ay": -24},
    }
    for t in s.index[[is_known(t) for t in s.index]]:
        fig.add_annotation(
            x=float(np.log10(100 * s.at[t, "fall"])),
            y=min(TOP, 100 * s.at[t, "won_back"]),
            text=f"{t.year} 年 {t.month} 月",
            showarrow=True,
            arrowhead=0,
            arrowcolor=MUTED,
            font={"size": 11},
            **where[month(t)],
        )
    line = {"color": INK, "width": 1.2, "dash": "dash"}
    fig.add_vline(x=NORMAL, line=line)
    fig.add_hline(y=50, line=line)
    fig.update_layout(**base_layout(430, margin={"l": 58, "r": 14, "t": 74, "b": 46}))
    fig.update_xaxes(
        **axis("这个月里最深跌了多少，占底仓的 %（对数刻度）", type="log", tickvals=[0.1, 0.2, 0.5, 1, 2, 5])
    )
    fig.update_yaxes(
        **axis(
            "到调仓日赚回了多少，%（普通刻度）",
            range=[-5, TOP + 5],
            tickvals=[0, 25, 50, 75, 100, TOP],
            ticktext=["0", "25", "50", "75", "100", f"{TOP}+"],
        )
    )
    return fig


def size(d: Dict[str, Any]) -> go.Figure:
    """The core's invested share at each rebalance, with the usual window and with the rule."""
    s = d["size"]
    fig = go.Figure()
    for col, name, color, width in (
        ("invested_with_rule", "把那些月份去掉", WITHOUT, 2.4),
        ("invested_usual", "平时的窗口", USUAL, 1.7),
    ):
        fig.add_trace(
            go.Scatter(
                x=s.index.strftime("%Y-%m-%d"),
                y=100 * s[col],
                mode="lines",
                line={"color": color, "width": width, "shape": "hv"},
                name=name,
                hovertemplate=name + " %{y:.0f}%<extra></extra>",
            )
        )
    wrong = false_stretch(s)
    fig.add_trace(
        go.Scatter(
            x=wrong.index.strftime("%Y-%m-%d"),
            y=100 * wrong,
            mode="lines",
            line={"color": OTHER, "width": 2, "shape": "hv", "dash": "dot"},
            name="混进那个错误铜价时",
            hovertemplate="混进错误铜价时 %{y:.0f}%<extra></extra>",
        )
    )
    won = s[s["kind"] == "won back"]
    fig.add_trace(
        go.Scatter(
            x=won.index.strftime("%Y-%m-%d"),
            y=100 * won["invested_usual"],
            mode="markers",
            name="赚回一半以上的月份",
            marker={"color": WON, "size": 8, "line": {"color": "#fff", "width": 1}},
            hovertemplate="跌了又赚回一半以上<extra></extra>",
        )
    )
    fig.update_layout(
        **base_layout(
            390, hovermode="x unified", margin={"l": 58, "r": 14, "t": 62, "b": 36}
        )
    )
    ends = [f"{t:%Y-%m-%d}" for t in (s.index[0], s.index[-1] + pd.Timedelta(days=60))]
    fig.update_xaxes(
        type="date", gridcolor="#f1f5f9", hoverformat="%Y-%m-%d", range=ends
    )
    fig.update_yaxes(**axis("买了多少，占底仓的 %（普通刻度）", rangemode="tozero"))
    return fig


def forecast(d: Dict[str, Any], horizon: str) -> go.Figure:
    """Forecast over what came, one row a month: with the month in the window and without it."""
    f = d["forecasts"]
    f = (
        f[f["kind"] == "won back"]
        .dropna(subset=[f"real_{horizon}"])
        .sort_values("month")
    )
    names = [month(t) + (" *" if is_known(t) else "") for t in f["month"]]
    usual = (f["usual"] / f[f"real_{horizon}"]).to_numpy()
    without = (f["without"] / f[f"real_{horizon}"]).to_numpy()
    better = np.abs(np.log(without)) < np.abs(np.log(usual))
    fig = go.Figure()
    for good, color in ((True, WITHOUT), (False, "#cbd5e1")):
        xs: List[Any] = []
        ys: List[Any] = []
        for n, a, b, ok in zip(names, usual, without, better):
            if bool(ok) == good:
                xs += [a, b, None]
                ys += [n, n, None]
        fig.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="lines",
                line={"color": color, "width": 3},
                hoverinfo="skip",
                showlegend=False,
            )
        )
    for v, name, color, symbol in (
        (usual, "平时的窗口", USUAL, "circle"),
        (without, "去掉那个月", WITHOUT, "diamond"),
    ):
        fig.add_trace(
            go.Scatter(
                x=v,
                y=names,
                mode="markers",
                name=name,
                marker={
                    "color": color,
                    "size": 9,
                    "symbol": symbol,
                    "line": {"color": "#fff", "width": 1},
                },
                hovertemplate="%{y}<br>" + name + "：预测是实际的 %{x:.2f} 倍<extra></extra>",
            )
        )
    fig.add_vline(x=1, line={"color": INK, "width": 1.4})
    fig.update_layout(
        **base_layout(
            120 + 19 * len(names), margin={"l": 78, "r": 14, "t": 44, "b": 46}
        )
    )
    fig.update_xaxes(
        **axis(
            f"预测 ÷ {HORIZON[horizon][0]}实际（对数刻度，1 = 正好）",
            type="log",
            tickvals=[0.3, 0.4, 0.5, 0.7, 1, 1.4, 2, 3, 4],
        )
    )
    fig.update_yaxes(
        type="category",
        categoryorder="array",
        categoryarray=names,
        autorange="reversed",
        gridcolor="#f1f5f9",
        tickfont={"size": 11},
    )
    return fig


# ---------------------------------------------------------------------------------------------------------------------
# the same charts for eda.md
# ---------------------------------------------------------------------------------------------------------------------


def tidy(ax: Any) -> None:
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(color=GRID, lw=0.7)
    ax.set_axisbelow(True)


def save(fig: Any, name: str, note: str, folder: Path) -> None:
    fig.text(0.01, 0.006, note, fontsize=7.8, color=MUTED)
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    (folder / "eda_assets").mkdir(exist_ok=True)
    fig.savefig(folder / "eda_assets" / name, dpi=130)
    plt.close(fig)


def png_falls(d: Dict[str, Any], folder: Path) -> None:
    s = d["size"].dropna(subset=["fall"])
    s = s[s["fall"] > 0]
    fig, ax = plt.subplots(figsize=(8.4, 4.8))
    for kind, name, color, marker, ms in (
        ("", "fall under a normal month", SMALL, "o", 18),
        ("not won back", "fell enough, less than half won back", OTHER, "D", 30),
        (
            "won back",
            "fell enough, half or more won back (the rule's months)",
            WON,
            "o",
            38,
        ),
    ):
        x = s[s["kind"] == kind]
        ax.scatter(
            100 * x["fall"],
            won_back(x["won_back"]),
            s=ms,
            color=color,
            marker=marker,
            label=name,
            lw=0,
        )
    for t in s.index[[is_known(t) for t in s.index]]:
        ax.annotate(
            f"{t:%b %Y}",
            (100 * s.at[t, "fall"], min(TOP, 100 * s.at[t, "won_back"])),
            xytext=(-12, 10),
            textcoords="offset points",
            ha="right",
            fontsize=8.5,
            arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 0.8},
        )
    ax.axvline(NORMAL, color=INK, lw=1, ls="--")
    ax.axhline(50, color=INK, lw=1, ls="--")
    ax.set_xscale("log")
    ax.set_xticks([0.1, 0.2, 0.5, 1, 2, 5], ["0.1", "0.2", "0.5", "1", "2", "5"])
    ax.minorticks_off()
    ax.set_ylim(-5, TOP + 5)
    ax.set_yticks([0, 25, 50, 75, 100, TOP], ["0", "25", "50", "75", "100", f"{TOP}+"])
    ax.set_xlabel("deepest fall inside the month, % of the book (log scale)")
    ax.set_ylabel("share won back at the rebalance, %")
    ax.legend(frameon=False, fontsize=8.5, loc="upper left", bbox_to_anchor=(0, 1.2))
    tidy(ax)
    save(
        fig,
        "falls.png",
        "Core of the draft base book at a 2.1% volatility target, before costs, one point a month. Dashed: 0.61% and one half.",
        folder,
    )


def png_size(d: Dict[str, Any], folder: Path) -> None:
    s = d["size"]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    ax.step(
        s.index,
        100 * s["invested_with_rule"],
        where="post",
        color=WITHOUT,
        lw=2.2,
        label="those months left out",
    )
    ax.step(
        s.index,
        100 * s["invested_usual"],
        where="post",
        color=USUAL,
        lw=1.4,
        label="usual window",
    )
    wrong = false_stretch(s)
    ax.step(
        wrong.index,
        100 * wrong,
        where="post",
        color=OTHER,
        lw=1.8,
        ls=":",
        label="usual window with the false copper price",
    )
    won = s[s["kind"] == "won back"]
    ax.scatter(
        won.index,
        100 * won["invested_usual"],
        s=26,
        color=WON,
        zorder=4,
        lw=0,
        label="half or more won back",
    )
    ax.set_ylim(0)
    ax.set_xlim(s.index[0], s.index[-1])
    ax.set_ylabel("invested, % of the book (linear scale)")
    ax.legend(
        frameon=False, fontsize=8.5, ncols=4, loc="upper left", bbox_to_anchor=(0, 1.13)
    )
    tidy(ax)
    save(
        fig,
        "size.png",
        "Size of the core at each month's last close. Sizes only: the return of the core with the rule comes with a recorded test.",
        folder,
    )


def png_forecast(d: Dict[str, Any], folder: Path) -> None:
    n = int((d["forecasts"]["kind"] == "won back").sum())
    fig, axes = plt.subplots(1, 2, figsize=(11.4, 1.9 + 0.2 * n), sharey=False)
    for ax, horizon in zip(axes, HORIZON):
        f = d["forecasts"]
        f = (
            f[f["kind"] == "won back"]
            .dropna(subset=[f"real_{horizon}"])
            .sort_values("month")
        )
        a = (f["usual"] / f[f"real_{horizon}"]).to_numpy()
        b = (f["without"] / f[f"real_{horizon}"]).to_numpy()
        y = np.arange(len(f))
        ok = np.abs(np.log(b)) < np.abs(np.log(a))
        for i in y:
            ax.plot(
                [a[i], b[i]],
                [i, i],
                color=WITHOUT if ok[i] else SMALL,
                lw=2.6,
                zorder=2,
            )
        ax.scatter(a, y, s=30, color=USUAL, zorder=3, label="usual window")
        ax.scatter(
            b, y, s=30, color=WITHOUT, marker="D", zorder=3, label="that month left out"
        )
        ax.axvline(1, color=INK, lw=1.2)
        ax.set_yticks(
            y,
            [month(t) + (" *" if is_known(t) else "") for t in f["month"]],
            fontsize=8,
        )
        ax.set_ylim(len(f) - 0.5, -0.5)
        ax.set_xscale("log")
        ax.set_xticks([0.5, 0.7, 1, 1.4, 2, 3], ["0.5", "0.7", "1", "1.4", "2", "3"])
        ax.minorticks_off()
        ax.set_xlabel(
            f"forecast / actual volatility, {HORIZON[horizon][1]} (log scale)",
            fontsize=9,
        )
        tidy(ax)
    axes[0].legend(
        frameon=False, fontsize=8.5, ncols=2, loc="upper left", bbox_to_anchor=(0, 1.07)
    )
    save(
        fig,
        "forecast.png",
        "Weights held before the fall, kept fixed. Green bar: leaving the month out was closer to 1. Grey bar: it was further away.",
        folder,
    )


def scaled(x: np.ndarray, cash: np.ndarray, k: float) -> Tuple[np.ndarray, np.ndarray]:
    v = np.cumprod(1 + cash + k * x)
    return v, v / np.maximum.accumulate(np.r_[1.0, v])[1:] - 1


def png_baseline(d: Dict[str, Any], folder: Path) -> None:
    f, st = d["baseline"], d["baseline_stats"]["stats"]["all"]
    cash = f["cash"].to_numpy()
    fig, ax = plt.subplots(
        2, 2, figsize=(11.4, 6), sharex=True, gridspec_kw={"height_ratios": [2, 1]}
    )
    for j, (scale, title) in enumerate(
        (
            ("at_10_drawdown", "Deepest fall set to 10%"),
            ("at_10_vol", "Volatility set to 10% a year"),
        )
    ):
        for key, (_, name, color, width) in STREAMS.items():
            x = f[key].to_numpy() - cash
            v, under = scaled(x, cash, st[key][scale]["multiple"])
            ax[0, j].plot(f.index, v, color=color, lw=width * 0.75, label=name)
            ax[1, j].plot(f.index, 100 * under, color=color, lw=width * 0.55)
        ax[0, j].set_yscale("log")
        ticks = [0.8, 1, 1.5, 2, 3, 4, 6]
        ax[0, j].set_yticks(ticks, [f"{t:g}" for t in ticks])
        ax[0, j].minorticks_off()
        ax[0, j].set_title(title, fontsize=10.5, loc="left")
        for a in ax[:, j]:
            a.axvline(pd.Timestamp("2022-01-01"), color=MUTED, lw=1, ls="--")
            tidy(a)
    ax[0, 0].set_ylabel("growth of 1 (log scale)")
    ax[1, 0].set_ylabel("below the last high, %")
    ax[0, 0].legend(frameon=False, fontsize=8.5, loc="upper left")
    save(
        fig,
        "baseline.png",
        "Baselines only, net of 5 bp a side on what they trade. A constant multiple of the return over cash, after the fact. Dashed: end of the training years.",
        folder,
    )


def pictures(d: Dict[str, Any], folder: Path = HERE) -> Sequence[str]:
    for fn in (png_falls, png_size, png_forecast, png_baseline):
        fn(d, folder)
    return sorted(p.name for p in (folder / "eda_assets").glob("*.png"))


if __name__ == "__main__":
    print(pictures(load()))

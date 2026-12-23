"""The charts the notebook and the report share (one function, same picture in both)."""

from __future__ import annotations

import sys
from typing import Any, Dict, Mapping, Optional

import matplotlib

if (
    "ipykernel" not in sys.modules
):  # headless report builds; a notebook keeps its inline backend
    matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

TRADING_DAYS = 252
COLORS = ("#2F5D8A", "#C8553D", "#5B8E3E", "#8E6C8A", "#D4A017", "#4A4A4A")


def _fig(height: float = 3.2):
    fig, ax = plt.subplots(figsize=(9, height), dpi=100)
    ax.grid(alpha=0.25)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    return fig, ax


def fig_lines(frame: pd.DataFrame, title: str, ylabel: str = "", max_lines: int = 8):
    """One line per column (scores or a traced intermediate).

    Long daily frames are drawn at weekly points (last value of each week) to keep the
    committed PNGs small; the saved stage keeps every day.
    """
    if isinstance(frame.index, pd.DatetimeIndex) and len(frame) > 1500:
        frame = frame.resample("W-FRI").last()
    fig, ax = _fig()
    for i, col in enumerate(list(frame.columns)[:max_lines]):
        ax.plot(
            frame.index,
            frame[col],
            lw=1.0,
            color=COLORS[i % len(COLORS)],
            label=str(col),
        )
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    if frame.shape[1] > 1:
        ax.legend(fontsize=8, ncol=min(frame.shape[1], 6), frameon=False)
    fig.tight_layout()
    return fig


def fig_ic(ic_daily: pd.DataFrame, gate_col: str, horizon: int):
    """Daily IC at the primary horizon: its 1-year rolling mean and its running mean."""
    s = ic_daily[gate_col].dropna()
    fig, ax = _fig()
    ax.plot(
        s.index,
        s.rolling(TRADING_DAYS, min_periods=60).mean(),
        color=COLORS[0],
        lw=1.2,
        label="1-year rolling mean",
    )
    ax.plot(
        s.index,
        s.expanding(min_periods=60).mean(),
        color=COLORS[1],
        lw=1.2,
        label="running mean (to date)",
    )
    ax.axhline(0, color="black", lw=0.8)
    note = " (pooled time-series IC, not bounded by ±1)" if gate_col == "ic" else ""
    ax.set_title(f"Daily {gate_col} vs the {horizon}-day forward excess return{note}")
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    return fig


def fig_folds(fold_ic: Mapping[str, Any]):
    """Mean IC in each purged K-fold test block."""
    fig, ax = _fig(2.8)
    if not fold_ic.get("available"):
        ax.text(
            0.5,
            0.5,
            fold_ic.get("reason", "folds not available"),
            ha="center",
            va="center",
        )
        ax.set_axis_off()
        return fig
    folds = fold_ic["folds"]
    labels = [f"{f['start'][:7]}\n{f['end'][:7]}" for f in folds]
    vals = [f["mean_ic"] for f in folds]
    ax.bar(labels, vals, color=[COLORS[2] if v > 0 else COLORS[1] for v in vals])
    ax.axhline(0, color="black", lw=0.8)
    ax.set_title(
        f"IC by test fold ({fold_ic['n_positive']}/{fold_ic['n_folds']} positive)"
    )
    fig.tight_layout()
    return fig


def fig_decay(decay: Mapping[str, Any]):
    """IC of the score lagged k sessions: how fast the information fades."""
    by_lag = {int(k): v for k, v in decay["ic_by_lag"].items()}
    fig, ax = _fig(2.8)
    ax.plot(list(by_lag), list(by_lag.values()), marker="o", color=COLORS[0])
    ax.axhline(0, color="black", lw=0.8)
    hl = decay.get("half_life_days")
    ax.set_title(
        f"IC decay (half-life {'n/a' if hl is None else 'not defined: IC not positive' if hl == 0 else f'{hl:.1f} days'})"
    )
    ax.set_xlabel("lag (sessions)")
    fig.tight_layout()
    return fig


def fig_baselines(battery: Mapping[str, Any]):
    """Primary-horizon IC of the signal against each naive baseline."""
    gate = battery["gate_statistic"]
    names = ["signal"] + list(battery["baselines"])
    vals = [battery["primary"]["mean"]] + [
        (b.get("ic_mean") if b.get("ic_mean") is not None else float("nan"))
        for b in battery["baselines"].values()
    ]
    fig, ax = _fig(2.8)
    ax.bar(names, vals, color=[COLORS[0]] + [COLORS[5]] * (len(names) - 1))
    ax.axhline(0, color="black", lw=0.8)
    ax.set_title(f"Mean {gate}: signal vs baselines")
    fig.tight_layout()
    return fig


def fig_cumulative(portfolios: Mapping[str, pd.DataFrame], column: str = "net"):
    """Cumulative excess return of each book at 10% volatility a year (simple sum of daily returns; DX162, G275)."""
    from alpha_research.research_pack.iplots import CUMULATIVE_TITLE, at_same_volatility

    fig, ax = _fig()
    for i, (name, r) in enumerate(at_same_volatility(portfolios, column).items()):
        ax.plot(r.index, r.cumsum(), lw=1.1, color=COLORS[i % len(COLORS)], label=name)
    ax.axhline(0, color="black", lw=0.8)
    ax.set_title(CUMULATIVE_TITLE.format(column=column))
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    return fig


def fig_cumulative_raw(portfolios: Mapping[str, pd.DataFrame], column: str = "net"):
    """The same books as they were run, each at its own volatility: behind the report's 原样 fold."""
    from alpha_research.research_pack.iplots import RAW_TITLE

    fig, ax = _fig()
    for i, (name, pf) in enumerate(portfolios.items()):
        if column in pf:
            r = pf[column].dropna()
            ax.plot(
                r.index, r.cumsum(), lw=1.1, color=COLORS[i % len(COLORS)], label=name
            )
    ax.axhline(0, color="black", lw=0.8)
    ax.set_title(RAW_TITLE.format(column=column))
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    return fig


def multiples(portfolios: Mapping[str, pd.DataFrame], column: str = "net"):
    """The number each book's returns are multiplied by to reach 10% volatility a year."""
    from knowledge.shared.book_chart import to_volatility

    _, k = to_volatility(
        pd.DataFrame({n: pf[column] for n, pf in portfolios.items() if column in pf})
    )
    return {n: float(v) for n, v in k.items()}


def same_volatility_block(charts: Mapping[str, str], k: Mapping[str, float]):
    """Report lines (G276): the charts at the same volatility, what each line was multiplied by, and the originals folded.

    ``charts``: file stem -> alt text; the original of ``<stem>.png`` is ``<stem>_raw.png``.
    """
    from knowledge.shared.book_chart import multiples_line

    out = []
    for stem, alt in charts.items():
        out += [f"![{alt}](report_assets/{stem}.png)", ""]
    out += [multiples_line(k), ""]
    out += ["<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>", ""]
    for stem, alt in charts.items():
        out += [f"![{alt}, as run](report_assets/{stem}_raw.png)", ""]
    return out + ["</details>", ""]


def fig_books(returns: Mapping[str, pd.Series], title: str = "Growth of $1"):
    """Compounded growth of each book's daily returns (log scale)."""
    fig, ax = _fig()
    for i, (name, r) in enumerate(returns.items()):
        r = r.dropna()
        ax.plot(
            r.index,
            (1 + r).cumprod(),
            lw=1.1,
            color=COLORS[i % len(COLORS)],
            label=name,
        )
    ax.set_yscale("log")
    from matplotlib.ticker import FuncFormatter

    plain = FuncFormatter(lambda v, _: f"{v:g}")
    ax.yaxis.set_major_formatter(plain)
    ax.yaxis.set_minor_formatter(plain)
    ax.tick_params(axis="y", which="minor", labelsize=7)
    ax.set_title(title)
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    return fig


def fig_drawdowns(returns: Mapping[str, pd.Series], title: str = "Drawdown"):
    """Drawdown from the running peak of each book."""
    fig, ax = _fig(2.8)
    for i, (name, r) in enumerate(returns.items()):
        eq = (1 + r.dropna()).cumprod()
        ax.plot(
            eq.index,
            eq / eq.cummax() - 1,
            lw=1.0,
            color=COLORS[i % len(COLORS)],
            label=name,
        )
    ax.axhline(0, color="black", lw=0.8)
    ax.set_title(title)
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    return fig


def fig_crisis(worst: Mapping[str, Mapping[str, float]]):
    """The worst benchmark months: benchmark, ungated and gated book (vol-matched)."""
    import numpy as np

    months = list(worst)
    x = np.arange(len(months))
    fig, ax = _fig(2.8)
    for i, (key, label) in enumerate(
        (
            ("benchmark", "benchmark"),
            ("ungated_vm", "ungated (vol-matched)"),
            ("gated_vm", "gated (vol-matched)"),
        )
    ):
        ax.bar(
            x + (i - 1) * 0.27,
            [worst[m][key] for m in months],
            0.27,
            color=(COLORS[5], COLORS[0], COLORS[2])[i],
            label=label,
        )
    ax.set_xticks(x, [m[:7] for m in months])
    ax.axhline(0, color="black", lw=0.8)
    ax.set_title("The five worst benchmark months")
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    return fig


def screen_figures(
    *,
    battery: Mapping[str, Any],
    scores: pd.DataFrame,
    eval_frames: Mapping[str, Any],
    traced: Optional[Dict[str, Any]] = None,
):
    """Every figure of a quick screen, keyed by file stem, in report order."""
    gate = battery["gate_statistic"]
    figs = {"scores": fig_lines(scores, "Signal scores (as of each date)")}
    for name, value in (traced or {}).items():
        frame = value.to_frame() if isinstance(value, pd.Series) else value
        if isinstance(frame, pd.DataFrame) and isinstance(
            frame.index, pd.DatetimeIndex
        ):
            figs[f"feature_{name}"] = fig_lines(frame, f"Signal intermediate: {name}")
    figs["ic"] = fig_ic(
        eval_frames["ic_daily_primary"], gate, battery["primary_horizon"]
    )
    figs["folds"] = fig_folds(battery["fold_ic"])
    figs["decay"] = fig_decay(battery["decay"])
    figs["baselines"] = fig_baselines(battery)
    books = {
        name.replace("portfolio_", ""): frame
        for name, frame in eval_frames.items()
        if name.startswith("portfolio_")
    }
    figs["cumulative"] = fig_cumulative(books)
    figs["cumulative_raw"] = fig_cumulative_raw(books)
    return figs


__all__ = [
    "fig_books",
    "fig_crisis",
    "fig_drawdowns",
    "fig_baselines",
    "fig_cumulative",
    "fig_cumulative_raw",
    "multiples",
    "same_volatility_block",
    "fig_decay",
    "fig_folds",
    "fig_ic",
    "fig_lines",
    "screen_figures",
]

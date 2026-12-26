# 2026-12-03: created by researcher ml-signal-demo, plan G41 (RF-TEAM, owner request DX62).
"""G41 outputs from the saved run only (daily_returns.csv, look.json, ../data/power_runs.csv).

    python knowledge/studies/2026-12-03_eda_etf_daily_timing/real_curve/make_outputs.py

Writes tearsheet_tiered.html (quantstats, book against B1 at the same Tiered costs), curves.png
(growth of $1) and null_vs_real.png (the real t among the strength-0 and strength-0.01 synthetic worlds).
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
S = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"]
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
plt.rcParams.update(
    {
        "figure.facecolor": SURF,
        "axes.facecolor": SURF,
        "axes.edgecolor": INK2,
        "axes.labelcolor": INK,
        "xtick.color": INK2,
        "ytick.color": INK2,
        "text.color": INK,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.axisbelow": True,
        "font.size": 10,
        "font.sans-serif": ["Hiragino Sans GB", "Arial Unicode MS", "DejaVu Sans"],
        "axes.unicode_minus": False,
    }
)
OOS = "样本外（逐年滚动训练）"
# 2026-12-24: the saved pictures of 2026-12-03 say "Not evidence ... 0/20"; made-up worlds no longer count (DX155)
NOTE = (
    "Out-of-sample only (first fit 2008-2011, then yearly expanding refits; dotted lines = refit dates).\n"
    "Real data, one counted look (P7-3), data to 2021-12-31. The timing book earned less than holding the same ETFs."
)


def refits(idx: pd.DatetimeIndex) -> list:
    """First session of each test year 2012-2021: the ten yearly refits."""
    return [idx[idx.year == y][0] for y in range(2012, 2022) if (idx.year == y).any()]


def main():
    R = pd.read_csv(HERE / "daily_returns.csv", index_col=0, parse_dates=True)
    look = json.loads((HERE / "look.json").read_text())

    # growth of $1 (charts first: quantstats resets the matplotlib fonts)
    lines = [
        ("book_gross", "book, gross"),
        ("book_flat5", "book, flat 5 bp"),
        ("book_ibkr_tiered", "book, IBKR Tiered"),
        ("book_ibkr_fixed", "book, IBKR Fixed"),
        ("b1_gross", "B1, gross"),
    ]
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    ends = []
    for (col, lab), c in zip(lines, S):
        g = (1 + R[col]).cumprod()
        ax.plot(g.index, g.values, color=c, lw=2, label=lab)
        ends.append((g.iloc[-1], lab, c))
    ends.sort()
    last_y = -1.0
    for y, lab, c in ends:  # direct labels at the right end, nudged apart
        y_txt = max(y, last_y + 0.045)
        ax.text(
            R.index[-1] + pd.Timedelta(days=40),
            y_txt,
            f"{y:.2f}",
            fontsize=8,
            color=INK2,
            va="center",
        )
        last_y = y_txt
    ax.set_ylabel("growth of $1 (log scale)")
    ax.set_yscale("log")
    ax.yaxis.set_major_locator(
        matplotlib.ticker.FixedLocator([0.5, 0.6, 0.8, 1.0, 1.25, 1.5, 2.0])
    )
    ax.yaxis.set_major_formatter(matplotlib.ticker.FormatStrFormatter("%.2f"))
    ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    for d in refits(R.index):
        ax.axvline(d, color=INK2, lw=0.7, ls=":")
    ax.set_title(OOS + " IDEA-071 book in backtrader, $100k, 2012-2021", fontsize=11)
    ax.legend(fontsize=8, frameon=False, loc="upper left")
    fig.text(0.01, 0.01, NOTE, fontsize=7, color=INK2)
    fig.tight_layout(rect=(0, 0.06, 0.97, 1))
    fig.savefig(HERE / "curves.png", dpi=140)
    plt.close(fig)

    # the real t among the noise worlds
    pw = pd.read_csv(HERE.parent / "data" / "power_runs.csv")
    real = {
        "alpha_t": look["vectorized_alpha_vs_b1"]["t"],
        "p7_3_t": look["p7_3_pooled_within"]["t"],
    }
    fig, axs = plt.subplots(2, 1, figsize=(7.5, 4.9), sharex=False)
    fig.suptitle(
        OOS
        + " real 2012-2021 t among synthetic worlds (no time axis: refits are yearly, 2012-2021)",
        fontsize=9,
    )
    rng = np.random.default_rng(1)
    for ax, (col, lab, bar) in zip(
        axs,
        (
            (
                "alpha_t",
                "book alpha t against B1 (flat 5 bp, the pipeline's own reading)",
                None,
            ),
            ("p7_3_t", "P7-3 t (pooled within-ETF, combined weight)", 1.78),
        ),
    ):
        for k, (s, c, nm) in enumerate(
            ((0.0, S[0], "strength 0 (no edge)"), (0.01, S[1], "strength 0.01"))
        ):
            v = pw.loc[pw.strength == s, col].to_numpy()
            ax.scatter(
                v,
                k + rng.uniform(-0.12, 0.12, len(v)),
                s=36,
                color=c,
                edgecolor=SURF,
                lw=1,
                label=nm,
            )
        ax.axvline(real[col], color=INK, lw=2)
        ax.text(real[col], 1.55, f" real {real[col]:.2f}", fontsize=9, va="center")
        if bar is not None:
            ax.axvline(bar, color=INK2, lw=1, ls="--")
            ax.text(bar, -0.6, f" null c3 {bar}", fontsize=8, color=INK2, va="center")
        ax.set_yticks([0, 1], ["strength 0", "strength 0.01"])
        ax.set_ylim(-0.9, 1.9)
        ax.set_title(lab, fontsize=9, loc="left")
    axs[1].set_xlabel(
        "t statistic (20 synthetic worlds per row; the black line is the real data)"
    )
    fig.text(0.01, 0.01, NOTE, fontsize=7, color=INK2)
    fig.tight_layout(rect=(0, 0.06, 1, 0.95))
    fig.savefig(HERE / "null_vs_real.png", dpi=140)
    plt.close(fig)
    import quantstats as qs

    qs.reports.html(
        R["book_ibkr_tiered"],
        benchmark=R["b1_ibkr_tiered"],
        output=str(HERE / "tearsheet_tiered.html"),
        title="样本外（逐年滚动训练）IDEA-071 daily ML timing, 2012-2021 out-of-sample only, IBKR Tiered, $100k, vs B1 (one counted look on real data)",
        benchmark_title="B1: same ETFs at the book's average weight",
        download_filename="tearsheet_tiered.html",
    )
    print("ok", real)


if __name__ == "__main__":
    main()

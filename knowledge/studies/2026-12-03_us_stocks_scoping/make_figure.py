# 2026-12-03: created by researcher us-stocks-scoping, plan G44. Figures from power_table.csv and books_table.csv.
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
FIG = HERE / "figures"
NAMES = {
    "mom": "12-1 momentum",
    "high52": "52-week high",
    "lowvol": "low volatility",
    "indmom": "industry momentum",
    "resmom": "residual momentum",
}


def rows(tab, **kw):
    for k, v in kw.items():
        tab = tab[tab[k] == v]
    return tab


def variants(tab):
    out = []
    for lens in NAMES:
        for ranking in ("raw", "within_industry"):
            if len(rows(tab, lens=lens, ranking=ranking)):
                tag = "" if ranking == "raw" else ", within ind."
                out.append((lens, ranking, NAMES[lens] + tag))
    return out


def breadth(tab):
    base = rows(tab, read="plausible", window="264m")
    v = variants(base)
    y = np.arange(len(v))
    fig, ax = plt.subplots(figsize=(7, 5.5))
    for off, n, color in ((-0.18, 500, "#4C78A8"), (0.18, 1000, "#F58518")):
        got = [rows(base, lens=a, ranking=b, names=n).iloc[0] for a, b, _ in v]
        ax.barh(
            y + off,
            [g.breadth_B for g in got],
            0.34,
            color=color,
            label=f"{n} stocks (with style risk)",
        )
        ax.plot(
            [g.breadth_B_clean for g in got],
            y + off,
            "k|",
            ms=9,
            label="no style risk (upper bound)" if n == 500 else None,
        )
    for x, lab in ((14, "ETFs across classes: 14"), (48, "ETFs within class: 48")):
        ax.axvline(x, ls="--", lw=1, color="grey")
        ax.text(x, -0.9, lab, fontsize=7, rotation=0, color="grey", ha="left")
    ax.set_yticks(y, [t for *_, t in v], fontsize=8)
    ax.invert_yaxis()
    ax.set_ylim(len(v) - 0.4, -1.3)
    ax.set_xscale("log")
    ax.set_xlabel("effective independent bets per month, 1 / var(IC)  (log scale)")
    ax.set_title("Breadth in synthetic stock worlds", fontsize=10)
    ax.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.4, -0.13), ncol=3)
    fig.tight_layout()
    fig.savefig(FIG / "breadth.png", dpi=150)


def power(tab):
    base = rows(tab, read="plausible")
    v = variants(base)
    y = np.arange(len(v))
    fig, axes = plt.subplots(1, 2, figsize=(9, 5), sharey=True, sharex=True)
    for ax, n in zip(axes, (500, 1000)):
        for off, w, color in (
            (-0.3, "44m", "#BAB0AC"),
            (-0.1, "120m", "#E45756"),
            (0.1, "168m", "#72B7B2"),
            (0.3, "264m", "#4C78A8"),
        ):
            got = [
                rows(base, lens=a, ranking=b, names=n, window=w).iloc[0]
                for a, b, _ in v
            ]
            p = np.array([g.power30 for g in got])
            err = [p - [g.power30_lo for g in got], [g.power30_hi for g in got] - p]
            ax.barh(
                y + off,
                p,
                0.19,
                color=color,
                label=w,
                xerr=np.clip(err, 0, None),
                error_kw=dict(lw=0.7),
            )
        ax.axvline(0.20, ls="--", color="red", lw=1)
        ax.set_title(f"{n} stocks, top-30 book", fontsize=10)
        ax.set_xlabel("power at the plausible IC")
        ax.set_xlim(0, 1)
    axes[0].set_yticks(y, [t for *_, t in v], fontsize=8)
    axes[0].invert_yaxis()
    axes[1].legend(title="months of history", fontsize=7, loc="lower right")
    fig.tight_layout()
    fig.savefig(FIG / "power.png", dpi=150)


def costs(books):
    b = (
        books[books.planted & (books.n == 500)]
        .groupby(["m", "rule"])
        .mean(numeric_only=True)
    )
    rules = ["rebalance_all", "swap_only", "buffer", "buffer_band"]
    x = np.arange(len(rules))
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.6))
    for off, m, color in (
        (-0.27, 20, "#BAB0AC"),
        (0.0, 30, "#4C78A8"),
        (0.27, 50, "#F58518"),
    ):
        got = b.loc[m].reindex(rules)
        axes[0].bar(x + off, got.orders_month, 0.25, color=color, label=f"top {m}")
        axes[1].bar(x + off, got.fee_ibkr_fixed_year * 1e4, 0.25, color=color)
        axes[2].bar(x + off, got.transfer_coef, 0.25, color=color)
    for ax, t in zip(
        axes,
        ("orders a month", "IBKR Fixed commission, bp a year", "transfer coefficient"),
    ):
        ax.set_xticks(x, rules, rotation=30, ha="right", fontsize=7)
        ax.set_title(t, fontsize=9)
    axes[0].legend(fontsize=7)
    fig.suptitle("Books at $100k, 500 stocks, average over the lenses", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / "orders_costs.png", dpi=150)


if __name__ == "__main__":
    FIG.mkdir(exist_ok=True)
    t = pd.read_csv(HERE / "power_table.csv")
    breadth(t)
    power(t)
    costs(pd.read_csv(HERE / "books_table.csv"))
    print("figures written")

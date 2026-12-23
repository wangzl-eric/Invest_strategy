"""2026-12-02: figures for the etf-theme-xs share report (plan G23).

Every number is copied from a record already in the repo (signal ledger rows 28-31 as written in the
IDEA-064 and IDEA-066 EDAs; the cards' `lead power` lines; the G21 triage in STRATEGY_TRACKER.md).
No data is read here. Run: python alpha_research/research/themes/etf-theme-xs/figures/make_figures.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path(__file__).resolve().parent
MOM_IC = 0.024  # 12-1 momentum mean rank IC on the 77 equity ETFs, from ledger rows 30/31 (by month count)


def looks():
    labels = [
        "IDEA-064 P7-1\nnearness to 52w high",
        "IDEA-064 P7-2\nbeyond 12-1 momentum",
        "IDEA-066 P7-1\n12-1 momentum, bear months",
        "IDEA-066 P7-2\n12-1 momentum, other months",
    ]
    ic = [0.0228, 0.0041, -0.0529, 0.0430]
    t = [
        1.23,
        0.24,
        -1.12,
        1.78,
    ]  # IDEA-066 corrected 2026-12-22 (G238); the ledger rows hold -2.15 and 2.26
    fig, ax = plt.subplots(figsize=(8, 4.2))
    colors = ["#4C78A8" if v >= 0 else "#E45756" for v in ic]
    ax.barh(labels[::-1], ic[::-1], color=colors[::-1])
    for i, (v, tt) in enumerate(zip(ic[::-1], t[::-1])):
        ax.text(
            v + (0.002 if v >= 0 else -0.002),
            i,
            f"{v:+.4f} (t {tt:+.2f})",
            va="center",
            ha="left" if v >= 0 else "right",
            fontsize=9,
        )
    ax.axvline(MOM_IC, color="#555", ls="--", lw=1)
    ax.text(
        MOM_IC - 0.001,
        -0.62,
        "12-1 momentum baseline ≈ 0.024",
        ha="right",
        fontsize=8,
        color="#555",
    )
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlim(-0.11, 0.085)
    ax.set_ylim(-0.8, 3.5)
    ax.set_xlabel("mean monthly rank IC, training period to 2021-12-31")
    ax.set_title("The four counted looks (signal ledger rows 28-31)")
    fig.tight_layout()
    fig.savefig(OUT / "recorded_looks.png", dpi=130)


def pass_probability():
    rows = [  # (chain, low, high, note)
        ("residual 12-1 momentum (no card)", 0.21, 0.29, "upper bound; judged < 0.20"),
        ("IDEA-064 beyond momentum", 0.05, 0.05, "closed after EDA"),
        ("IDEA-066 bear gate", 0.20, 0.45, "table; two bear spells only, closed"),
        ("IDEA-068 linked baskets", 0.08, 0.08, "raw 0.189; parked"),
        ("IDEA-069 seasonality", 0.04, 0.04, "raw 0.151; closed"),
        ("IDEA-070 factor-momentum gate", 0.07, 0.07, "closed"),
        ("VIX / dispersion / mom-vol gates", 0.10, 0.10, "rare-state gates"),
        ("value, BAB, dividend carry", 0.0, 0.05, "FAIL or prior <= 0"),
    ]
    fig, ax = plt.subplots(figsize=(8, 4.4))
    for i, (name, lo, hi, note) in enumerate(rows[::-1]):
        if hi > lo:
            ax.plot([lo, hi], [i, i], color="#F58518", lw=6, solid_capstyle="butt")
        else:
            ax.plot([lo], [i], "o", color="#4C78A8", ms=8)
        ax.text(max(hi, lo) + 0.012, i, note, va="center", fontsize=8, color="#444")
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows[::-1]], fontsize=9)
    ax.axvline(0.20, color="#E45756", ls="--", lw=1)
    ax.text(0.205, -0.75, "0.20 line", color="#E45756", fontsize=8)
    ax.set_xlim(0, 0.75)
    ax.set_ylim(-0.9, len(rows) - 0.5)
    ax.set_xlabel(
        "pass probability under the rule in force (by hand where lead power cannot)"
    )
    ax.set_title("G21 triage: no chain clears 0.20 under its rule")
    fig.tight_layout()
    fig.savefig(OUT / "triage_pass_probability.png", dpi=130)


if __name__ == "__main__":
    looks()
    pass_probability()

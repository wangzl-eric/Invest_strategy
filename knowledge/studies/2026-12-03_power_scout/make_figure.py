# 2026-12-03: created by researcher ml-signal-demo, plan G42 (RF-TEAM power scout).
"""One figure: power by lens at the plausible IC, both reads, with 95% Wilson intervals."""

from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
S = ["#2a78d6", "#eb6834"]
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
plt.rcParams.update(
    {
        "figure.facecolor": SURF,
        "axes.facecolor": SURF,
        "axes.edgecolor": INK2,
        "text.color": INK,
        "xtick.color": INK2,
        "ytick.color": INK2,
        "axes.grid": True,
        "grid.color": GRID,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.size": 10,
        "font.sans-serif": ["Hiragino Sans GB", "Arial Unicode MS", "DejaVu Sans"],
        "axes.unicode_minus": False,
    }
)
LABEL = {
    "L1": "L1 XS momentum, 114 ETFs",
    "L2": "L2 XS 5-day reversal, 114 ETFs",
    "L3": "L3 neg. skew within class, 104",
    "L4": "L4 futures carry XS, 12 roots",
    "L5": "L5 futures TS momentum, 12 roots",
    "L6": "L6 near 52-week high, 114 ETFs",
}

tab = pd.read_csv(HERE / "power_table.csv")
cal = tab[tab.strength == "calibrated"].set_index("lens")
pla = tab[tab.strength == "plausible"].set_index("lens")
order = cal.sort_values("power").index
fig, ax = plt.subplots(figsize=(7.5, 5.0))
for j, (frame, lab, dy) in enumerate(
    (
        (cal, "realised IC gain = plausible IC (200 worlds)", 0.14),
        (pla, "planted k = plausible IC (20 worlds, the plan's read)", -0.14),
    )
):
    for i, lid in enumerate(order):
        r = frame.loc[lid]
        ax.plot([r.power_lo95, r.power_hi95], [i + dy] * 2, color=S[j], lw=2, alpha=0.6)
        ax.scatter(
            r.power,
            i + dy,
            s=60,
            color=S[j],
            edgecolor=SURF,
            lw=1.5,
            zorder=3,
            label=lab if i == 0 else None,
        )
        ax.text(
            r.power_hi95 + 0.01,
            i + dy,
            f"{r.power:.2f}",
            fontsize=8,
            color=INK2,
            va="center",
        )
ax.axvline(0.20, color=INK, lw=1, ls="--")
ax.text(0.205, -0.55, "0.20 = powered", fontsize=8, color=INK)
ax.set_yticks(range(len(order)), [LABEL[i] for i in order])
ax.set_xlim(0, 0.75)
ax.set_ylim(-0.7, len(order) - 0.4)
ax.set_xlabel("power = share of worlds passing both null-centred bars")
ax.set_title("功效侦察 power at each lens's plausible IC", fontsize=11, loc="left")
fig.legend(
    fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.55, 0.93), ncol=1
)
fig.text(
    0.01,
    0.01,
    "Simulated worlds shaped on data to 2021-12-31; no real forward return used.\nBars: 95th percentile of each lens's own 200 strength-0 worlds (IC t and book alpha t). Lines: 95% Wilson intervals.",
    fontsize=7,
    color=INK2,
)
fig.tight_layout(rect=(0, 0.06, 1, 0.86))
(HERE / "figures").mkdir(exist_ok=True)
fig.savefig(HERE / "figures" / "power_by_lens.png", dpi=140)

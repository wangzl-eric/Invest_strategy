# 2026-12-03: created by researcher ml-signal-demo, plan G38 (lead request after the block-2 look). Reads saved outputs only.
"""Real cross-section IC of the three models and two no-model baselines against the pure-noise and drift-only nulls."""
import json
import os

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(f"{HERE}/data/drift_summary.json"))
dr = pd.read_csv(f"{HERE}/data/drift_null_runs.csv")
syn = pd.read_csv(f"{HERE}/data/synthetic_runs.csv")
WHO = ["logistic", "lightgbm", "xgboost", "b_mom", "b_static"]
LAB = [
    "logistic",
    "LightGBM",
    "XGBoost",
    "12-1 momentum\nrank (no model)",
    "static tilt\n(no model)",
]
COL = ["#3b7dd8", "#2ecc71", "#9b59b6", "#555555", "#555555"]
fig, ax = plt.subplots(figsize=(10, 4))
for i, w in enumerate(WHO):
    if w.startswith("b_"):
        nz = dr[(dr.world == "noise") & (dr.who == w)]["ic_mean"]
    else:
        nz = syn[(syn.world == "noise") & (syn.target == "xs") & (syn.model == w)][
            "oos_ic_mean"
        ]
    dz = dr[(dr.world == "drift") & (dr.who == w)]["ic_mean"]
    ax.scatter(
        i - 0.18 + np.linspace(-0.07, 0.07, len(nz)),
        np.sort(nz),
        s=9,
        color="#9aa5ad",
        label="pure-noise null" if i == 0 else None,
    )
    ax.scatter(
        i + 0.02 + np.linspace(-0.07, 0.07, len(dz)),
        np.sort(dz),
        s=9,
        color="#d9a441",
        label="drift-only null" if i == 0 else None,
    )
    v = d["real"][w]["ic_mean"]
    ax.scatter(
        [i + 0.22],
        [v],
        s=70,
        marker="D",
        color=COL[i],
        zorder=3,
        label="real" if i == 0 else None,
    )
    ax.annotate(
        f"{v:.3f}\nnoise {d['vs_noise'][w]['ic_mean']['pct_below']:.0f}%\ndrift {d['vs_drift'][w]['ic_mean']['pct_below']:.0f}%",
        (i + 0.3, v),
        fontsize=7,
        va="center",
    )
ax.axhline(0, color="grey", lw=0.6)
ax.set_xticks(range(len(WHO)))
ax.set_xticklabels(LAB, fontsize=8)
ax.set_xlim(-0.5, len(WHO) - 0.1)
ax.set_ylabel("out-of-sample mean monthly rank IC")
ax.set_title(
    "Cross-section: real IC against two nulls (20 seeds each); % = share of null seeds below the real value",
    fontsize=9,
)
ax.legend(fontsize=7, loc="lower left")
fig.tight_layout()
fig.savefig(f"{HERE}/figures/real_vs_drift_null.png", dpi=120)
print("written")

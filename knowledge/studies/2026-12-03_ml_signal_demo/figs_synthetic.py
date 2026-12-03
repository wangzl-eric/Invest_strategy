# 2026-12-03: created by researcher ml-signal-demo, plan G38 block 1. Figures from data/synthetic_runs.csv only.
"""Block-1 figures: the noise distribution, planted strengths against it, and in-sample vs out-of-sample on noise."""
import json
import os

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
df = pd.read_csv(f"{HERE}/data/synthetic_runs.csv")
summ = json.load(open(f"{HERE}/data/synthetic_summary.json"))
os.makedirs(f"{HERE}/figures", exist_ok=True)
MODELS = ["logistic", "lightgbm", "xgboost"]
COL = {
    "noise": "#7f8c8d",
    0.03: "#e0892b",
    0.06: "#c0392b",
    0.04: "#e0892b",
    0.08: "#c0392b",
}

for tg, metric, label, worlds in [
    (
        "xs",
        "oos_ic_mean",
        "out-of-sample mean monthly rank IC",
        [("noise", 0.0), ("xs", 0.03), ("xs", 0.06)],
    ),
    (
        "meta",
        "oos_uplift",
        "out-of-sample uplift (precision - base rate)",
        [("noise", 0.0), ("meta", 0.04), ("meta", 0.08)],
    ),
]:
    fig, axs = plt.subplots(1, 3, figsize=(12, 3.6), sharey=True)
    for ax, m in zip(axs, MODELS):
        for w, k in worlds:
            g = df[
                (df.world == w)
                & (df.strength == k)
                & (df.target == tg)
                & (df.model == m)
            ][metric]
            lab = "noise" if w == "noise" else f"planted {k:g}"
            ax.hist(
                g,
                bins=12,
                alpha=0.55,
                color=COL["noise" if w == "noise" else k],
                label=f"{lab} (n {len(g)})",
            )
        bar = summ["null"][f"{tg}/{m}"][metric]["95"]
        ax.axvline(bar, color="k", ls="--", lw=0.9)
        ax.set_title(f"{m}: noise p95 {bar:.3f}", fontsize=9)
        ax.set_xlabel(label, fontsize=8)
    axs[0].set_ylabel("seeds")
    axs[0].legend(fontsize=7)
    fig.suptitle(
        f"{'Cross-section' if tg == 'xs' else 'Meta-label'}: what the pipeline gives on noise and on planted signals",
        fontsize=10,
    )
    fig.tight_layout()
    fig.savefig(f"{HERE}/figures/syn_{tg}_null_vs_planted.png", dpi=120)

# detection rate
rows = [(k, v["rate"]) for k, v in summ["detection"].items()]
fig, ax = plt.subplots(figsize=(8, 3.6))
keys = [k for k, _ in rows]
ax.bar(
    range(len(rows)),
    [r for _, r in rows],
    color=["#3b7dd8", "#2ecc71", "#9b59b6"] * (len(rows) // 3),
)
ax.set_xticks(range(len(rows)))
ax.set_xticklabels([k.replace("/", "\n") for k in keys], fontsize=7)
ax.axhline(0.5, color="k", ls=":", lw=0.8)
ax.set_ylabel("share of seeds above noise p95")
ax.set_ylim(0, 1)
ax.set_title("Detection rate at each planted strength (20 seeds)")
fig.tight_layout()
fig.savefig(f"{HERE}/figures/syn_detection_rate.png", dpi=120)

# in-sample vs out-of-sample on pure noise
fig, axs = plt.subplots(1, 2, figsize=(10, 3.6))
for ax, tg in zip(axs, ["xs", "meta"]):
    g = df[(df.world == "noise") & (df.target == tg)]
    for i, m in enumerate(MODELS):
        gm = g[g.model == m]
        ax.scatter(
            np.full(len(gm), i - 0.12),
            gm["ins_ic_mean"],
            s=12,
            color="#c0392b",
            label="in-sample" if i == 0 else None,
        )
        ax.scatter(
            np.full(len(gm), i + 0.12),
            gm["oos_ic_mean"],
            s=12,
            color="#3b7dd8",
            label="out-of-sample" if i == 0 else None,
        )
    ax.axhline(0, color="grey", lw=0.7)
    ax.set_xticks(range(3))
    ax.set_xticklabels(MODELS)
    ax.set_ylabel("mean monthly rank IC")
    ax.set_title(
        f"{'Cross-section' if tg == 'xs' else 'Meta-label'} on pure noise", fontsize=9
    )
    ax.legend(fontsize=7)
fig.tight_layout()
fig.savefig(f"{HERE}/figures/syn_in_vs_out_on_noise.png", dpi=120)
print("figures written")

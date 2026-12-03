# 2026-12-03: created by researcher ml-signal-demo, plan G38 block 2. Reads only the saved block-2 outputs.
"""Block-2 figures and the post-hoc leverage check. No model is fitted here.

Post hoc (not in plan.md, labelled as such in data/real_posthoc.json and the report): the plan's sized P&L
weights each trend-on cell by 2p. When the mean p is above 0.5, that adds leverage, so the sized book beats
the unsized one whenever trend-on cells drift up, without any timing skill. The leverage-neutral version
divides by the month's sum of weights (weights p / mean p).
"""
import json
import os
import sys

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mlsig  # noqa: E402

summ = json.load(open(f"{HERE}/data/real_summary.json"))
mdan = json.load(open(f"{HERE}/data/mda_noise.json"))
syn = pd.read_csv(f"{HERE}/data/synthetic_runs.csv")
sc = pd.read_csv(f"{HERE}/data/real_oos_scores.csv.gz", parse_dates=["date"])
os.makedirs(f"{HERE}/figures", exist_ok=True)
MODELS = mlsig.MODELS
MC = {"logistic": "#3b7dd8", "lightgbm": "#2ecc71", "xgboost": "#9b59b6"}
NAME = {"xs": "Cross-section", "meta": "Meta-label"}

# ---- post-hoc leverage check (meta)
post = {
    "note": "post hoc, not in plan.md: leverage-neutral sized P&L (weights p / month mean p)",
    "meta": {},
}
pnl = {}
for m in MODELS:
    g = sc[(sc.target == "meta") & (sc.model == m)]
    w = 2 * g.score
    un = g.groupby("date").fwd_ex.mean()
    sized = (g.fwd_ex * w).groupby(g.date).mean()
    neu = (g.fwd_ex * w).groupby(g.date).sum() / w.groupby(g.date).sum()
    pnl[m] = (un, sized, neu)
    post["meta"][m] = {
        "mean_weight_2p": float(w.groupby(g.date).mean().mean()),
        "sized_minus_unsized_mean": float((sized - un).mean()),
        "sized_minus_unsized_t": mlsig.tstat(sized - un),
        "neutral_minus_unsized_mean": float((neu - un).mean()),
        "neutral_minus_unsized_t": mlsig.tstat(neu - un),
        "n_months": int(len(un)),
    }
json.dump(post, open(f"{HERE}/data/real_posthoc.json", "w"), indent=1)

# ---- 1. headline vs the noise seeds
fig, axs = plt.subplots(1, 2, figsize=(11, 3.6))
for ax, (tg, col, lab) in zip(
    axs,
    [
        ("xs", "ic_mean", "mean monthly rank IC"),
        ("meta", "uplift", "uplift (precision - base rate)"),
    ],
):
    for i, m in enumerate(MODELS):
        g = syn[(syn.world == "noise") & (syn.target == tg) & (syn.model == m)][
            f"oos_{col}"
        ]
        ax.scatter(
            i + np.linspace(-0.15, 0.15, len(g)), np.sort(g), s=10, color="#9aa5ad"
        )
        v = summ["runs"][f"{tg}/{m}"]["vs_noise"][col]
        ax.scatter([i], [v["value"]], s=70, marker="D", color=MC[m], zorder=3)
        ax.annotate(
            f"{v['value']:.3f}\n({v['pct_of_noise_seeds_below']:.0f}% of noise below)",
            (i + 0.2, v["value"]),
            fontsize=7,
            va="center",
        )
    ax.axhline(0, color="grey", lw=0.6)
    ax.set_xticks(range(3))
    ax.set_xticklabels(MODELS)
    ax.set_xlim(-0.5, 3.0)
    ax.set_ylabel(lab)
    ax.set_title(f"{NAME[tg]}: real (diamond) vs 20 noise seeds (grey)", fontsize=9)
fig.tight_layout()
fig.savefig(f"{HERE}/figures/real_vs_noise.png", dpi=120)

# ---- 2. IC by year with the yearly noise band
fig, axs = plt.subplots(2, 1, figsize=(11, 6.4), sharex=True)
years = list(range(2006, 2022))
for ax, tg in zip(axs, ["xs", "meta"]):
    for j, m in enumerate(MODELS):
        by = summ["runs"][f"{tg}/{m}"]["oos"]["ic_by_year"]
        ax.bar(
            np.array(years) + (j - 1) * 0.27,
            [by.get(str(y), np.nan) for y in years],
            width=0.27,
            color=MC[m],
            label=m,
        )
    g = syn[(syn.world == "noise") & (syn.target == tg)]["oos_ic_by_year"].map(
        json.loads
    )
    yb = pd.DataFrame(list(g))
    yb.columns = yb.columns.astype(int)
    lo, hi = yb.quantile(0.05), yb.quantile(0.95)
    ax.fill_between(
        years,
        [lo.get(y) for y in years],
        [hi.get(y) for y in years],
        color="grey",
        alpha=0.2,
        step="mid",
        label="noise 5-95% (all models)",
    )
    ax.axhline(0, color="k", lw=0.6)
    ax.set_ylabel("mean monthly rank IC")
    ax.set_title(f"{NAME[tg]}: out-of-sample IC by test year", fontsize=9)
    ax.legend(fontsize=7, ncol=4)
fig.tight_layout()
fig.savefig(f"{HERE}/figures/real_ic_by_year.png", dpi=120)

# ---- 3. MDA importance against the noise band
for tg in ("xs", "meta"):
    fig, axs = plt.subplots(1, 3, figsize=(13, 6), sharey=True)
    order = sorted(
        mlsig.FEATURES,
        key=lambda f: -np.mean(
            [summ["runs"][f"{tg}/{m}"]["mda"][f]["mean"] for m in MODELS]
        ),
    )
    for ax, m in zip(axs, MODELS):
        r = summ["runs"][f"{tg}/{m}"]["mda"]
        nb = mdan["runs"][f"{tg}/{m}"]
        y = np.arange(len(order))[::-1]
        ax.barh(
            y,
            [r[f]["mean"] for f in order],
            xerr=[r[f]["se"] for f in order],
            color=MC[m],
            alpha=0.8,
        )
        ax.scatter(
            [nb[f]["p95"] for f in order],
            y,
            marker="|",
            s=120,
            color="k",
            label="noise p95 (10 seeds)",
        )
        ax.axvline(0, color="grey", lw=0.6)
        ax.set_yticks(y)
        ax.set_yticklabels(order, fontsize=7)
        ax.set_title(m, fontsize=9)
        ax.set_xlabel("drop in mean monthly IC when shuffled", fontsize=8)
    axs[0].legend(fontsize=7, loc="lower right")
    fig.suptitle(
        f"{NAME[tg]}: out-of-sample MDA feature importance (bar ± se over 16 test years)",
        fontsize=10,
    )
    fig.tight_layout()
    fig.savefig(f"{HERE}/figures/real_mda_{tg}.png", dpi=120)

# ---- 4. score heatmaps (within-month score rank, ETF x month)
for tg in ("xs", "meta"):
    fig, axs = plt.subplots(1, 3, figsize=(15, 9), sharey=True)
    g0 = sc[sc.target == tg]
    tick = g0.groupby("ticker").date.min().sort_values().index
    for ax, m in zip(axs, MODELS):
        g = g0[g0.model == m].copy()
        g["r"] = g.groupby("date").score.rank(pct=True)
        hm = g.pivot(index="ticker", columns="date", values="r").reindex(tick)
        ax.imshow(
            hm.to_numpy(),
            aspect="auto",
            cmap="RdBu_r",
            vmin=0,
            vmax=1,
            interpolation="nearest",
        )
        xt = [i for i, d in enumerate(hm.columns) if d.month == 1 and d.year % 3 == 0]
        ax.set_xticks(xt)
        ax.set_xticklabels([hm.columns[i].year for i in xt], fontsize=7)
        ax.set_title(m, fontsize=9)
    axs[0].set_yticks(range(len(tick)))
    axs[0].set_yticklabels(tick, fontsize=4)
    fig.suptitle(
        f"{NAME[tg]}: out-of-sample score rank within each month (red = high), ETFs by first date"
        + ("" if tg == "xs" else "; trend-on cells only, blank = trend off"),
        fontsize=10,
    )
    fig.tight_layout()
    fig.savefig(f"{HERE}/figures/real_heatmap_{tg}.png", dpi=110)

# ---- 5. meta trend P&L: unsized, sized by 2p, leverage-neutral
fig, axs = plt.subplots(1, 3, figsize=(13, 3.6), sharey=True)
for ax, m in zip(axs, MODELS):
    un, sized, neu = pnl[m]
    for s, lab, c in [
        (un, "unsized rule", "k"),
        (sized, "sized by 2p (plan)", MC[m]),
        (neu, "leverage-neutral (post hoc)", "#e0892b"),
    ]:
        ax.plot(s.index, s.cumsum(), lw=1.1, color=c, label=lab)
    ax.set_title(f"{m}: mean 2p = {post['meta'][m]['mean_weight_2p']:.2f}", fontsize=9)
    ax.set_ylabel("cumulative mean monthly excess return")
axs[0].legend(fontsize=7)
fig.suptitle("Meta-label: trend-on cells, out of sample 2006-2021", fontsize=10)
fig.tight_layout()
fig.savefig(f"{HERE}/figures/real_meta_pnl.png", dpi=120)
print(json.dumps(post["meta"], indent=1))

# ---- 6. post hoc (cross-section): fixed tilt vs month-to-month timing
# static = the ETF's mean within-month score rank over its earlier test months (t-1 and before);
# timing = score rank minus static; baseline = the ETF's mean realised next-month rank over earlier months
# (the rank of month t-1 is known at t). All use data available at t only.
x = sc[sc.target == "xs"].sort_values(["model", "ticker", "date"]).copy()
x["r"] = x.groupby(["model", "date"]).score.rank(pct=True)
x["static"] = x.groupby(["model", "ticker"]).r.transform(
    lambda s: s.shift(1).expanding().mean()
)
x["timing"] = x.r - x.static
x["baseline"] = x.groupby(["model", "ticker"]).fwd_rank.transform(
    lambda s: s.shift(1).expanding().mean()
)
post["xs"] = {
    "note": "post hoc, not in plan.md: static tilt vs timing split; the zero-drift noise null cannot produce a "
    "static tilt, so the percentiles against it overstate timing skill"
}
fig, ax = plt.subplots(figsize=(8, 3.6))
for j, m in enumerate(MODELS):
    g = x[x.model == m].dropna(subset=["static", "baseline"])
    row = {}
    for c in ["r", "static", "timing", "baseline"]:
        ic = mlsig.monthly_ic(g.assign(score=g[c]), "fwd", 10)
        row[c] = {
            "ic_mean": float(ic.mean()),
            "ic_t": mlsig.tstat(ic),
            "n_months": int(len(ic)),
        }
    row["static_share_of_score_variance"] = float(g.static.var() / g.r.var())
    post["xs"][m] = row
    vals = [row[c]["ic_mean"] for c in ["r", "static", "timing", "baseline"]]
    ax.bar(np.arange(4) + (j - 1) * 0.27, vals, width=0.27, color=MC[m], label=m)
ax.set_xticks(range(4))
ax.set_xticklabels(
    [
        "model score",
        "its fixed part\n(ETF's past mean)",
        "its timing part\n(score - fixed)",
        "no-model baseline\n(ETF's past mean rank)",
    ],
    fontsize=8,
)
ax.axhline(0, color="k", lw=0.6)
ax.set_ylabel("mean monthly rank IC")
ax.set_title(
    "Cross-section (post hoc): most of the IC is a fixed tilt, not timing", fontsize=9
)
ax.legend(fontsize=7)
fig.tight_layout()
fig.savefig(f"{HERE}/figures/real_xs_static_vs_timing.png", dpi=120)
lo = x[x.model == "xgboost"].groupby("ticker").r.mean().sort_values()
post["xs"]["xgboost_lowest_mean_rank"] = {
    k: round(float(v), 3) for k, v in lo.head(10).items()
}
post["xs"]["xgboost_highest_mean_rank"] = {
    k: round(float(v), 3) for k, v in lo.tail(10).items()
}
json.dump(post, open(f"{HERE}/data/real_posthoc.json", "w"), indent=1)

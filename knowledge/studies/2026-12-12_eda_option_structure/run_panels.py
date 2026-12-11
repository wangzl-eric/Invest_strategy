"""IDEA-088 EDA: the standard panels P1, P4 and P8 (eda_plan.md §3) and the figures.

2026-12-12: written by Claude (researcher afml-etf-meta, theme option-structure, goal G102).
Reads data/measures.csv through checks.build_context; descriptive only, to 2025-09-30.
Figures use the reference categorical palette, checked with the dataviz validator (light surface:
all checks pass; the contrast warning is relieved by the legends and the tables in eda.md).

Usage (repo root): python knowledge/studies/2026-12-12_eda_option_structure/run_panels.py
writes data/panels.json and eda_assets/{event_study,leads,z_paths}.png
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from knowledge.shared.eda import panels as P  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "eda_assets"
_spec = importlib.util.spec_from_file_location("idea088_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)

SERIES = [
    "#257de0",
    "#f47230",
    "#00b894",
    "#f2a600",
    "#ee7fac",
    "#008a17",
    "#6a4ce2",
    "#ec4647",
]
INK, INK2, GRID, MID = "#191919", "#666666", "#e6e6e6", "#efefef"
LABEL = {
    "es_skew": "ES 25-delta skew",
    "es_term": "ES 30/90-day vol ratio",
    "es_pc_oi": "ES put/call open interest",
    "es_pc_vol": "ES put/call volume (5d)",
    "es_otm_put": "ES OTM put volume share (5d)",
    "ozb_pc_oi": "OZB put/call open interest",
    "ozb_pc_vol": "OZB put/call volume (5d)",
    "ozb_skew": "OZB put skew",
    "vix": "VIX",
    "vix_alarm": "VIX alarm (yardstick)",
    "bond_alarm": "bond vol alarm (yardstick)",
}
PERIODS = {
    "2010-2016": ("2010-01-01", "2016-12-31"),
    "2017-2021": ("2017-01-01", "2021-12-31"),
    "2022-2025-09": ("2022-01-01", "2025-09-30"),
}


def _json(x):
    if isinstance(x, pd.DataFrame):
        return {str(k): _json(v) for k, v in x.to_dict(orient="index").items()}
    if isinstance(x, pd.Series):
        return {str(k): _json(v) for k, v in x.items()}
    if isinstance(x, dict):
        return {str(k): _json(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_json(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 4)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (pd.Timestamp,)):
        return str(x.date())
    if hasattr(x, "isoformat"):
        return x.isoformat()
    return x


def _style(ax):
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(INK2)
    ax.tick_params(colors=INK2, labelsize=8)


def panels(ctx) -> dict:
    m, z = ctx.m, ctx.z
    raw = m[C.MEASURES]
    p1 = P.audit({"measures": raw}, score=z[C.MEASURES])
    p1_small = {
        "coverage": p1["inputs"]["measures"]["coverage"],
        "missing": p1["inputs"]["measures"]["missing"],
        "distribution": p1["inputs"]["measures"]["distribution"],
        "z_acf_level": p1["score"]["acf_level"],
        "alarm_share": (z[C.MEASURES] >= C.Z_LINE).mean(),
    }
    es = pd.read_csv(C.DATA / "chain_es.csv")
    p1_small["near_rows_without_forward"] = {
        "dropped": int(es["near_no_forward"].fillna(0).sum()),
        "of": int(es["near_rows"].sum()),
    }
    reg = ctx.regimes
    p4 = {k: P.by_regime(z[k], reg) for k in C.MEASURES + ["vix"]}
    p4_period = pd.DataFrame(
        {p: z.loc[a:b, C.MEASURES + ["vix"]].mean() for p, (a, b) in PERIODS.items()}
    )
    cols = C.MEASURES + [
        "vix",
        "es_atm30",
        "spy_rv21",
        "vix_vix3m",
        "ozb_iv",
        "ief_rv21",
    ]
    corr = z.loc["2011-01-01":, cols].corr()
    return {
        "P1": p1_small,
        "P4_by_regime": p4,
        "P4_by_period": p4_period,
        "P8_corr": corr,
    }


def event_paths(ctx, keys, falls, c, span=63):
    rows = {k: [] for k in keys}
    dd = []
    for _, f in falls.iterrows():
        lo, hi = f["p"] - span, f["p"] + span
        if lo < 0 or hi >= len(c):
            continue
        for k in keys:
            rows[k].append(ctx.z[k].iloc[lo : hi + 1].values)
        dd.append(c.iloc[lo : hi + 1].values / c.iloc[f["p"]] - 1)
    x = np.arange(-span, span + 1)
    return (
        x,
        {k: np.nanmean(np.vstack(v), axis=0) for k, v in rows.items()},
        np.mean(np.vstack(dd), axis=0),
    )


def fig_event_study(ctx):
    falls = C._with_data(ctx.spy_falls)
    x, paths, dd = event_paths(ctx, C.ES + ["vix"], falls, ctx.m["spy_tr"])
    fig, (a1, a2) = plt.subplots(
        2, 1, figsize=(9, 6.4), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]}
    )
    for i, k in enumerate(C.ES):
        a1.plot(x, paths[k], color=SERIES[i], lw=2, label=LABEL[k])
    a1.plot(x, paths["vix"], color=INK2, lw=2, ls="--", label="VIX (yardstick)")
    a1.axhline(C.Z_LINE, color=INK2, lw=1, ls=":")
    a1.text(
        x[-1],
        C.Z_LINE - 0.06,
        "alarm line z = 1.5",
        color=INK2,
        fontsize=8,
        va="top",
        ha="right",
    )
    a1.axvline(0, color=INK2, lw=1)
    a1.set_ylabel("mean z (trailing year)", color=INK2, fontsize=9)
    a1.set_title(
        f"The chain does not move before VIX: mean z around the {len(falls)} SPY falls of 10%+ (2010-2025)",
        color=INK,
        fontsize=10,
        loc="left",
    )
    a1.legend(fontsize=8, frameon=False, ncol=2, loc="upper left")
    _style(a1)
    a2.plot(x, dd * 100, color=SERIES[0], lw=2)
    a2.axvline(0, color=INK2, lw=1)
    a2.set_ylabel("SPY vs peak, %", color=INK2, fontsize=9)
    a2.set_xlabel("sessions from the peak", color=INK2, fontsize=9)
    _style(a2)
    fig.tight_layout()
    fig.savefig(ASSETS / "event_study.png", dpi=150)
    plt.close(fig)


def fig_leads(ctx):
    cmap = LinearSegmentedColormap.from_list("div", ["#ec4647", MID, "#257de0"])
    fig, axes = plt.subplots(
        2, 1, figsize=(10, 6.6), gridspec_kw={"height_ratios": [5, 3]}
    )
    for ax, keys, falls, yard in (
        (axes[0], C.ES, C._with_data(ctx.spy_falls), "VIX alarm"),
        (axes[1], C.OZB, C._with_data(ctx.ief_falls), "bond vol alarm"),
    ):
        vals = np.full((len(keys), len(falls)), np.nan)
        text = [["" for _ in range(len(falls))] for _ in keys]
        for i, k in enumerate(keys):
            L = ctx.leads[k]
            for j, r in L.iterrows():
                if r["missed"]:
                    text[i][j] = "missed"
                elif np.isinf(r["lead_ref"]):
                    vals[i, j] = 60
                    text[i][j] = "only it"
                else:
                    vals[i, j] = float(np.clip(r["lead_ref"], -60, 60))
                    text[i][j] = f"{int(r['lead_ref']):+d}"
        ax.imshow(
            np.ma.masked_invalid(vals), cmap=cmap, vmin=-60, vmax=60, aspect="auto"
        )
        ax.set_facecolor("#ffffff")
        for i in range(len(keys)):
            for j in range(len(falls)):
                ax.text(
                    j, i, text[i][j], ha="center", va="center", fontsize=7.5, color=INK
                )
        ax.set_yticks(range(len(keys)), [LABEL[k] for k in keys], fontsize=8, color=INK)
        ax.set_xticks(
            range(len(falls)),
            [p.strftime("%Y-%m") for p in falls["peak"]],
            fontsize=7.5,
            color=INK2,
        )
        ax.set_xticks(np.arange(-0.5, len(falls)), minor=True)
        ax.set_yticks(np.arange(-0.5, len(keys)), minor=True)
        ax.grid(which="minor", color="#ffffff", linewidth=2)
        ax.tick_params(which="both", length=0)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.set_title(
            f"Sessions the measure's alarm came before the {yard} (blue: measure first; red: {yard} first)",
            color=INK,
            fontsize=9,
            loc="left",
        )
    axes[0].set_xlabel("SPY falls of 10%+ (peak month)", color=INK2, fontsize=8)
    axes[1].set_xlabel("IEF falls of 5%+ (peak month)", color=INK2, fontsize=8)
    fig.tight_layout()
    fig.savefig(ASSETS / "leads.png", dpi=150)
    plt.close(fig)


def fig_z_paths(ctx):
    keys = C.MEASURES + ["vix"]
    fig, axes = plt.subplots(len(keys), 1, figsize=(10, 12), sharex=True)
    for ax, k in zip(axes, keys):
        zz = ctx.z[k]
        falls = ctx.spy_falls if (k in C.ES or k == "vix") else ctx.ief_falls
        for _, f in falls.iterrows():
            ax.axvspan(f["peak"], f["trough"], color=GRID, lw=0)
        ax.plot(zz.index, zz.values, color=SERIES[0] if k != "vix" else INK2, lw=1)
        ax.axhline(C.Z_LINE, color=INK2, lw=0.8, ls=":")
        ax.set_ylabel(
            LABEL[k], rotation=0, ha="right", va="center", fontsize=8, color=INK
        )
        ax.set_ylim(-4, 6)
        _style(ax)
    axes[0].set_title(
        "Each measure's z against its trailing year; grey bands are the falls (SPY for ES and VIX, IEF for OZB)",
        color=INK,
        fontsize=9,
        loc="left",
    )
    fig.tight_layout()
    fig.savefig(ASSETS / "z_paths.png", dpi=120)
    plt.close(fig)


def main() -> int:
    ctx = C.build_context()
    ASSETS.mkdir(exist_ok=True)
    out = panels(ctx)
    (C.DATA / "panels.json").write_text(json.dumps(_json(out), indent=1) + "\n")
    fig_event_study(ctx)
    fig_leads(ctx)
    fig_z_paths(ctx)
    print("wrote data/panels.json and eda_assets/{event_study,leads,z_paths}.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

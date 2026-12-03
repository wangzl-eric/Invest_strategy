# 2026-12-03: created by researcher ml-signal-demo, plan G45 (RF-TEAM). Reads data/runs.csv only.
"""G45 read-out: pass rates per drift scale, world, spec, variant and bar (plan.md sections 4 and 5).

    python knowledge/studies/2026-12-03_screen_baseline_drift/analyse.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "2026-12-03_power_scout"))
import scout  # noqa: E402

NOM = 1.50
SET2_JOINT = 1.645
XS_BASES = ("inverse_vol", "momentum_12_1")
TS_BASES = ("equal_weight", "inverse_vol", "momentum_12_1")

# variant -> (own-IC label, baseline tag, comparison) for cross-sectional specs
XS_VARIANTS = {
    "V0": ("", "u", "ic"),
    "VA": ("", "c", "ic"),
    "VB": ("_net", "u", "ic"),
    "VB'": ("_lag", "u", "ic"),
    "VC": ("", "u", "inc"),
    "VD": ("_grp", "u", "ic"),
}
TS_VARIANTS = {
    "V0 set 1": ("", "", "ic"),
    "V0 set 2": ("", "", "joint"),
    "VB": ("_net", "_net", "ic"),
    "VB'": (
        "_lag",
        "_net",
        "ic",
    ),  # spans for _lag were not stored; the _net book spans stand in
    "VC": ("", "", "inc"),
}


def _bars(runs: pd.DataFrame) -> pd.DataFrame:
    """Null-centred bar = 95th percentile of the spec's own null worlds at the same d, for each statistic."""
    null = runs[runs.world == "null"]
    cols = [
        c for c in runs.columns if c.endswith("_t") and c.startswith(("ic", "ic_inc"))
    ]
    return null.groupby(["d", "spec"])[cols].quantile(0.95)


def passes(runs: pd.DataFrame) -> pd.DataFrame:
    bars = _bars(runs)
    out = []
    for (d, spec), g in runs.groupby(["d", "spec"]):
        variants = TS_VARIANTS if spec == "T1" else XS_VARIANTS
        for var, (lab, tag, cmp_) in variants.items():
            for bar in ("nominal", "null-centred"):

                def b(stat):
                    return NOM if bar == "nominal" else bars.loc[(d, spec), stat]

                own = g[f"ic{lab}_t"] > b(f"ic{lab}_t")
                if spec == "T1":
                    sl = tag  # span label
                    if cmp_ == "joint":
                        base = g["span_joint"] > SET2_JOINT
                    else:
                        span = np.all(
                            [g[f"span{sl}_ts_{bn}"] > 0 for bn in TS_BASES], axis=0
                        )
                        if cmp_ == "inc":
                            base = (g["ic_inc_t"] > b("ic_inc_t")) & span
                        else:
                            beat = np.all(
                                [
                                    g[f"ic{lab}_mean"] > g[f"bic{lab}_ts_{bn}"]
                                    for bn in TS_BASES
                                ],
                                axis=0,
                            )
                            base = beat & span
                else:
                    span_lab = lab if cmp_ == "ic" else ""
                    span = np.all(
                        [g[f"span{span_lab}_{tag}_{bn}"] > 0 for bn in XS_BASES], axis=0
                    )
                    if cmp_ == "inc":
                        base = (g["ic_inc_t"] > b("ic_inc_t")) & span
                    else:
                        beat = np.all(
                            [
                                g[f"ic{lab}_mean"] > g[f"bic{lab}_{tag}_{bn}"]
                                for bn in XS_BASES
                            ],
                            axis=0,
                        )
                        base = beat & span
                ok = own & base
                for world, gw in g.groupby("world"):
                    m = ok.loc[gw.index]
                    n, p = len(m), float(m.mean())
                    lo, hi = scout.wilson(p, n)
                    out.append(
                        {
                            "d": d,
                            "world": world,
                            "spec": spec,
                            "variant": var,
                            "bar": bar,
                            "n": n,
                            "pass": p,
                            "lo": lo,
                            "hi": hi,
                            "own_only": float(own.loc[gw.index].mean()),
                            "base_only": float(
                                pd.Series(base, index=g.index).loc[gw.index].mean()
                            ),
                        }
                    )
    return pd.DataFrame(out)


def drift_table(runs: pd.DataFrame) -> pd.DataFrame:
    """Each baseline's mean IC (and its spread over worlds) in null worlds; how often a planted spec loses to it."""
    rows = []
    for d in sorted(runs.d.unique(), reverse=True):
        for spec, cols in (
            (
                "W1",
                [f"bic_u_{bn}" for bn in XS_BASES] + [f"bic_c_{bn}" for bn in XS_BASES],
            ),
            ("T1", [f"bic_ts_{bn}" for bn in TS_BASES]),
        ):
            null = runs[(runs.world == "null") & (runs.d == d) & (runs.spec == spec)]
            planted = runs[(runs.world == spec) & (runs.d == d) & (runs.spec == spec)]
            for c in ["ic"] + cols:
                col = "ic_mean" if c == "ic" else c
                rows.append(
                    {
                        "d": d,
                        "spec": spec,
                        "series": "spec" if c == "ic" else c.replace("bic_", ""),
                        "null_mean_ic": null[col].mean(),
                        "null_sd_ic": null[col].std(),
                        "planted_mean_ic": planted[col].mean(),
                        "planted_spec_loses": np.nan
                        if c == "ic"
                        else float((planted.ic_mean <= planted[col]).mean()),
                    }
                )
    return pd.DataFrame(rows)


def acceptability(pt: pd.DataFrame) -> pd.DataFrame:
    """plan.md section 5, read at d = 1; the W1 power comparison and the ranking at d = 0.5."""

    def get(d, world, spec, var, bar):
        r = pt[
            (pt.d == d)
            & (pt.world == world)
            & (pt.spec == spec)
            & (pt.variant == var)
            & (pt.bar == bar)
        ]
        return float(r["pass"].iloc[0]) if len(r) else np.nan

    rows = []
    for var in XS_VARIANTS:
        ts_var = {"V0": "V0 set 1"}.get(var, var)
        fp = {
            "W1": get(1.0, "null", "W1", var, "null-centred"),
            "D": get(1.0, "null", "D", var, "null-centred"),
            "T1": get(1.0, "null", "T1", ts_var, "null-centred"),
        }
        dis = max(
            get(1.0, w, "D", var, b)
            for w in ("null", "W1")
            for b in ("nominal", "null-centred")
        )
        w1 = get(1.0, "W1", "W1", var, "null-centred")
        w1_v0 = get(1.0, "W1", "W1", "V0", "null-centred")
        ok1 = all((v <= 0.05) or np.isnan(v) for v in fp.values())
        ok2 = dis <= 0.05
        ok3 = w1 >= w1_v0
        rows.append(
            {
                "variant": var,
                "fp_W1": fp["W1"],
                "fp_T1": fp["T1"],
                "fp_D": fp["D"],
                "D_max_both_bars": dis,
                "W1_power_d1": w1,
                "W1_power_d05": get(0.5, "W1", "W1", var, "null-centred"),
                "T1_power_d1": get(1.0, "T1", "T1", ts_var, "null-centred")
                if var not in ("VA", "VD")
                else np.nan,
                "T1_power_d05": get(0.5, "T1", "T1", ts_var, "null-centred")
                if var not in ("VA", "VD")
                else np.nan,
                "cond1_false_pass": ok1,
                "cond2_disguise": ok2,
                "cond3_w1_not_below_v0": ok3,
                "acceptable": ok1 and ok2 and ok3,
            }
        )
    return pd.DataFrame(rows)


def figure(pt: pd.DataFrame, path: Path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    vars_ = list(XS_VARIANTS)
    sub = pt[(pt.bar == "null-centred")]
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.8), sharey=True)
    colors = {1.0: "#2a6fdb", 0.5: "#7aa6ea", 0.0: "#c3d5f3"}
    panels = (
        ("W1 power (planted, written IC)", "W1", "W1"),
        ("D, momentum in disguise (W1 worlds)", "W1", "D"),
        ("W1 false pass (null worlds)", "null", "W1"),
    )
    for ax, (title, world, spec) in zip(axes, panels):
        x = np.arange(len(vars_))
        for k, d in enumerate((1.0, 0.5, 0.0)):
            s = (
                sub[(sub.world == world) & (sub.spec == spec) & (sub.d == d)]
                .set_index("variant")
                .reindex(vars_)
            )
            err = np.vstack([s["pass"] - s["lo"], s["hi"] - s["pass"]])
            ax.bar(
                x + (k - 1) * 0.26,
                s["pass"],
                0.24,
                color=colors[d],
                label=f"d = {d:g}",
                yerr=err,
                capsize=2,
            )
        ax.axhline(0.05, color="#999", lw=1, ls="--")
        ax.axhline(0.20, color="#555", lw=1, ls=":")
        ax.set_xticks(x, vars_)
        ax.set_title(title, fontsize=10)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("pass rate (null-centred bar), 95% CI")
    axes[0].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=140)


def main():
    # the world label "null" must not be read as a missing value
    runs = pd.read_csv(
        HERE / "data" / "runs.csv", keep_default_na=False, na_values=[""]
    )
    pt = passes(runs)
    pt.to_csv(HERE / "pass_table.csv", index=False, float_format="%.4f")
    dt = drift_table(runs)
    dt.to_csv(HERE / "drift_table.csv", index=False, float_format="%.4f")
    ac = acceptability(pt)
    ac.to_csv(HERE / "acceptability.csv", index=False, float_format="%.4f")
    (HERE / "figures").mkdir(exist_ok=True)
    figure(pt, HERE / "figures" / "pass_by_variant.png")
    pd.set_option("display.width", 220)
    pd.set_option("display.max_rows", 400)
    print(dt.round(4).to_string(index=False))
    print(ac.round(3).to_string(index=False))
    print(pt.round(3).to_string(index=False))


if __name__ == "__main__":
    main()

"""UP-26: two tables of the calibration report that the calibration tool does not print.

SIMULATED DATA (UP-8 planted-signal harness): never a trial, never a research result.

Usage (repo root, ``PYTHONPATH=.``)::

    python docs/calibration/UP-26_tables/make_extra_tables.py family <study> [<study> ...]
    python docs/calibration/UP-26_tables/make_extra_tables.py stops-noise <study> [<study> ...]

``family``      the candidate family of the selection criterion written before the long-biased
                studies were read (report, appendix A), judged exactly as written, plus the
                proposed joint rule and rule set 1 for comparison.
``stops-noise`` which single baseline keeps a no-skill long-biased score out under the
                "each baseline" rule, and what that rule would pass without the inverse-vol
                baseline (report, section 1.3).
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from alpha_research.planted import gate_calibration as gc
from alpha_research.planted.harness import planted_runs_root
from alpha_research.planted.marker import BANNER

P_MAX = 0.067
EACH = dict(lag="andrews", p_max=P_MAX, baseline="each", span_t=1.0, nonoverlap=None)
JOINT = dict(
    lag="andrews", p_max=P_MAX, baseline="joint", span_t=1.645, nonoverlap=1.282
)
SET1 = dict(lag="lag_h", p_max=P_MAX, baseline="set1", span_t=0.0, nonoverlap=None)
BASELINES = ("equal_weight", "inverse_vol", "momentum_12_1")


def time_series_runs(names) -> pd.DataFrame:
    df = gc.load_studies([planted_runs_root() / n for n in names])
    return df[df.scope == "time_series"].copy()


def family(ts: pd.DataFrame) -> str:
    members = [
        dict(lag="andrews", p_max=p, baseline="each", span_t=x, nonoverlap=no)
        for x in (0.0, 1.0, 1.282, 1.645, 1.96)
        for p in (0.067, 0.05)
        for no in (None, 1.282)
    ]
    rows = []
    for cand in members + [JOINT, SET1]:
        r = gc.candidate_row(ts, cand)
        pooled = {
            k: v for k, v in r.items() if k.startswith("fp_") and k.endswith("pooled")
        }
        cells = {
            k: v
            for k, v in r.items()
            if k.startswith("fp_")
            and not k.endswith("pooled")
            and k not in ("fp_max", "fp_mean")
        }
        rows.append(
            {
                "candidate": gc.describe(cand),
                **pooled,
                "worst_cell": max(cells.values()),
                "accepted": bool(
                    all(v <= 0.05 for v in pooled.values())
                    and all(v <= 0.075 for v in cells.values())
                ),
                "power_mean": r["power_mean"],
                **{k: v for k, v in r.items() if k.startswith("pw_")},
            }
        )
    out = pd.DataFrame(rows)
    fam = out.iloc[: len(members)]
    acc = fam[fam["accepted"]]
    best = acc["power_mean"].max()
    tied = acc[acc["power_mean"] >= best - 0.02]
    lines = [
        "`accepted` = pooled false pass <= 5% under each null and <= 7.5% in every "
        "universe-by-null cell. The last two rows (the proposed joint rule, rule set 1) "
        "are outside the family.",
        "",
        out.to_markdown(index=False, floatfmt=".3f"),
        "",
        f"Accepted in the family: {len(acc)} of {len(members)}. Best mean power: "
        f"{best:.4f}. Within 2 points of the best:",
        "",
        tied[["candidate", "power_mean", "worst_cell"]].to_markdown(
            index=False, floatfmt=".4f"
        ),
    ]
    return "\n".join(lines)


def baseline_sharpes(null: pd.DataFrame) -> pd.DataFrame:
    """Annualised Sharpe of the equal-weight and inverse-vol baseline books (net, as the
    screen built them) on each simulated path of the first study named: the baseline books
    do not depend on the score, so one study covers every path."""
    first = null[null["study"] == null["study"].iloc[0]]
    rows = []
    for r in first.itertuples():
        z = np.load(planted_runs_root() / r.study / "series" / r.series)
        row = {"universe": r.universe}
        for name in ("equal_weight", "inverse_vol"):
            a = z[f"base_{name}"].astype(float)
            a = a[np.isfinite(a)]
            row[name] = (
                float(a.mean() / a.std() * np.sqrt(252)) if a.std() > 0 else np.nan
            )
        rows.append(row)
    d = pd.DataFrame(rows)
    d["inverse_vol_higher"] = d["inverse_vol"] > d["equal_weight"]
    out = d.groupby("universe").agg(
        paths=("equal_weight", "size"),
        median_sharpe_equal_weight=("equal_weight", "median"),
        median_sharpe_inverse_vol=("inverse_vol", "median"),
        share_inverse_vol_higher=("inverse_vol_higher", "mean"),
    )
    return out


def stops_noise(ts: pd.DataFrame) -> str:
    span = pd.DataFrame(list(ts["baseline_span_t"]), index=ts.index).astype(float)
    ts = ts.join(span.add_prefix("t_"))
    ts["each"] = gc.judge(ts, **EACH)
    ts["joint"] = gc.judge(ts, **JOINT)
    ic_and_half_life = (ts["p_andrews"] <= P_MAX) & ts["half_life_pass"].astype(bool)
    ts["each_without_inverse_vol"] = (
        ic_and_half_life & (ts["t_equal_weight"] > 1.0) & (ts["t_momentum_12_1"] > 1.0)
    )
    for b in BASELINES:
        ts[f"alpha_t>1 vs {b}"] = ts[f"t_{b}"] > 1.0
    ts["joint_alpha_t>1.645"] = ts["joint_span_t"] > 1.645
    single = [f"alpha_t>1 vs {b}" for b in BASELINES] + ["joint_alpha_t>1.645"]
    rules = ["each", "each_without_inverse_vol", "joint"]
    null = ts[ts.target_ic == 0]
    plants = ts[ts.target_ic > 0]
    medians = null.groupby("score_bias")[
        [f"t_{b}" for b in BASELINES] + ["joint_span_t"]
    ].median()
    lines = [
        "`each` = each baseline's spanning alpha t > 1.0 (Andrews lag, p <= 0.067, no "
        "non-overlap gate); `each_without_inverse_vol` = the same rule read on the "
        "equal-weight and momentum baselines only; `joint` = the proposed rule.",
        "",
        "### No-edge runs: share with the alpha t above the bar, by score bias",
        "",
        null.groupby("score_bias")[single].mean().to_markdown(floatfmt=".3f"),
        "",
        "### No-edge runs: median alpha t, by score bias",
        "",
        medians.to_markdown(floatfmt=".2f"),
        "",
        "### No-edge runs: share that pass the screen (false pass)",
        "",
        null.groupby(["score_bias", "universe"])[rules]
        .mean()
        .to_markdown(floatfmt=".3f"),
        "",
        "### Planted runs: share that pass the screen (power)",
        "",
        plants.groupby(["score_bias", "target_ic"])[rules]
        .mean()
        .to_markdown(floatfmt=".3f"),
        "",
        "### The baseline books themselves: annualised Sharpe on each simulated path",
        "",
        baseline_sharpes(null).to_markdown(floatfmt=".3f"),
    ]
    return "\n".join(lines)


def main(argv) -> int:
    if len(argv) < 2 or argv[0] not in ("family", "stops-noise"):
        print(__doc__)
        return 2
    names = argv[1:]
    ts = time_series_runs(names)
    title = {
        "family": "The pre-stated candidate family",
        "stops-noise": "What keeps long-biased noise out: each baseline or the joint alpha",
    }[argv[0]]
    studies = ", ".join(f"`{n}`" for n in names)
    print(f"# {title} on {studies} (SIMULATED)\n")
    print(f"{BANNER}\n")
    print(f"Time-series screens read: {len(ts)}.\n")
    print(family(ts) if argv[0] == "family" else stops_noise(ts))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""IDEA-102 failure review (G161, skill failure-review): where the hedge rule broke, why in the data, scope comparison.

Descriptive and uncounted: no forecast is paired with later returns here (no P7 look). Every run is logged in
sandbox_log.jsonl. Writes results/failure_review.json. Nothing after 2021-12-31.
PYTHONPATH=. python knowledge/studies/2026-12-16_eda_managed-futures/failure_review.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cta  # noqa: E402

spec = importlib.util.spec_from_file_location("idea102_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
spec = importlib.util.spec_from_file_location("idea102_rest", HERE / "run_rest.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)

SCOPES = {
    "plan: six classes": tuple(cta.CLASSES),
    "without bonds": ("equity", "fx", "energy", "metals", "agriculture"),
    "without bonds and equity": ("fx", "energy", "metals", "agriculture"),
    "commodities only": cta.COMMODITY,
}


def monthly_by_class(contrib: pd.DataFrame) -> pd.DataFrame:
    cls = pd.Series(cta.CLASS_OF)[contrib.columns]
    c = contrib.T.groupby(cls).sum().T
    m = c.groupby(c.index.to_period("M")).sum()
    m.index = m.index.to_timestamp("M")
    return m


def main() -> None:
    ctx = C.build_context()
    b, k, first = ctx.books["book"], ctx.k["book"], ctx.first
    r1w = ctx.r1.reindex(
        ctx.mon["book"].index
    )  # the hedge-rule window, 2011-08..2021-12
    dn = r1w[r1w < 0].index
    contrib = b.contrib.mul(k, axis=0).loc[first:]
    # average position vs timing: held weight = its mean over the window + the deviation from that mean
    held = b.weights.shift(1).mul(k, axis=0).loc[first:]
    ret = ctx.d.ret[held.columns].reindex(held.index).fillna(0.0)
    avg_part = held.mean() * ret
    timing_part = (held - held.mean()) * ret
    cost = b.cost.mul(k).loc[first:]
    split = {}
    for name, part in (("average_position", avg_part), ("timing", timing_part)):
        m = monthly_by_class(part)
        split[name] = {
            "all_months_pct_a_month": (100 * m.mean()).round(3).to_dict(),
            "r1_down_months_pct_a_month": (100 * m.reindex(dn).mean())
            .round(3)
            .to_dict(),
            "total_r1_down_pct": round(100 * float(m.reindex(dn).sum().sum()), 2),
        }
    mean_w = held.mean()
    cls_mean_w = (
        mean_w.groupby(pd.Series(cta.CLASS_OF)[mean_w.index]).sum().round(3).to_dict()
    )
    # case by case: R1's ten worst months, CTA and its classes
    mc = monthly_by_class(contrib)
    worst = ctx.r1.loc[ctx.mon["book"].index].nsmallest(10)
    cases = {
        str(d.date())[:7]: {
            "R1_pct": round(100 * float(v), 2),
            "CTA_pct": round(100 * float(ctx.mon["book"][d]), 2),
            **{c: round(100 * float(x), 2) for c, x in mc.loc[d].items()},
        }
        for d, v in worst.items()
    }
    pos_dn = int((ctx.mon["book"].reindex(dn) > 0).sum())
    # scope comparison: same R1 down months, same costs and scaling
    scopes = {}
    for name, cls in SCOPES.items():
        bk = cta.run_book(ctx.d, ctx.F, ctx.sig, classes=cls, start=ctx.start)
        s = (
            C.scale_ex_ante(bk.net.loc[ctx.start :]) * bk.net.loc[ctx.start :]
        ).dropna()
        m = C.month(s).loc[ctx.mon["book"].index[0] :]
        hr = R.hedge_rule(m, ctx.r1)
        scopes[name] = {
            **R.stats_m(m),
            "mean_r1_down_pct": hr["mean_down_pct"],
            "mean_r1_up_pct": hr["mean_up_pct"],
            "p": hr["p_one_sided"],
            "corr_r1": round(float(m.corr(ctx.r1.reindex(m.index))), 3),
        }
        R.log(
            "failure_review_scope",
            trial=False,
            counted_look=False,
            scope=name,
            **scopes[name],
        )
    out = {
        "r1_down_months": len(dn),
        "cta_positive_in_r1_down": pos_dn,
        "class_sum_r1_down_pct": (100 * mc.reindex(dn).sum()).round(2).to_dict(),
        "cost_r1_down_pct": round(
            100
            * float(
                cost.groupby(cost.index.to_period("M"))
                .sum()
                .reindex(dn.to_period("M"))
                .sum()
            ),
            2,
        ),
        "mean_weight_by_class": cls_mean_w,
        "split": split,
        "worst_r1_months": cases,
        "scopes": scopes,
    }
    (HERE / "results/failure_review.json").write_text(
        json.dumps(out, indent=1, default=str) + "\n"
    )
    R.log(
        "failure_review",
        trial=False,
        counted_look=False,
        note="class split, average vs timing, scope comparison",
    )
    print(
        json.dumps(
            {
                x: out[x]
                for x in (
                    "r1_down_months",
                    "cta_positive_in_r1_down",
                    "class_sum_r1_down_pct",
                    "cost_r1_down_pct",
                    "mean_weight_by_class",
                    "split",
                )
            },
            indent=1,
        )
    )
    for d, v in cases.items():
        print(d, v)
    for n, v in scopes.items():
        print(n, v)


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()

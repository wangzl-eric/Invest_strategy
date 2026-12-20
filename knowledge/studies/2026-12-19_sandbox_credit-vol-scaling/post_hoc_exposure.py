# 2026-12-19: G169, post hoc (not in plan.md): V1's long credit notional relative to V0 before and after each crash window.
"""Description only, no setting changes. Reads results/variants_weights.csv.gz (saved by run.py); logged."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("g169_run", HERE / "run.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)


def main():
    W = pd.read_csv(
        HERE / "results" / "variants_weights.csv.gz",
        index_col=[0, 1],
        parse_dates=["date"],
    )
    lng = {k: W.loc[k][["LQD", "HYG"]].sum(axis=1) for k in ("V0", "V1")}
    rel = lng["V1"] / lng["V0"]
    out = {}
    for k, (s0, s1) in R.C.WINDOWS.items():
        before = rel.loc[: pd.Timestamp(s0)].iloc[-1]
        after = rel.loc[pd.Timestamp(s1) :].iloc[:6]
        out[k] = {
            "V1_over_V0_at_start": round(float(before), 2),
            "V1_over_V0_6_month_ends_after_mean": round(float(after.mean()), 2),
        }
    out["V1_over_V0_median_2008_05_2021"] = round(
        float(rel.loc["2008-05":"2021-12"].median()), 2
    )
    (HERE / "results" / "post_hoc_exposure.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False)
    )
    R.log(
        "post hoc: V1/V0 long notional before and after crash windows (not in plan; description)",
        result=out,
    )
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()

# 2026-12-13: created by researcher etf-pairs-rv (lead goal G123). Counts the cells of one input that were missing on
# Fridays in the recorded runs. No label, no return, no model fit, no look; features_b.py stays as run.
"""On which days did the models see the futures carry of the commodity ETFs?

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/reread_g123.py

``features_b.carry`` puts the CME curve on the ETF calendar with ``reindex(cal)``. The curve is dated by availability,
and a Friday settlement becomes available on Sunday, so Friday has no row of its own. The last known value (Thursday's)
was not carried, and the cell was left empty. Writes data/reread_g123.json.
"""

from __future__ import annotations

import json

import base  # first: it puts the G49 and G52 study folders on the path
import features_b
import loader
import numpy as np
import pandas as pd

# PPLT and PALL had no contract spec on 2026-12-04, so the recorded runs had no curve for them
ETFS = [t for t in features_b.ROOTS if t not in ("PPLT", "PALL")]
WINDOWS = {
    "2010-06 to 2021-12 (looks 23-30)": (features_b.EIA_BEFORE, base.CLOCK_TRAIN),
    "2022-01 to 2025-09 (looks 31-33)": ("2022-01-01", "2025-09-30"),
}


def cells(start: str, clock: str) -> pd.DataFrame:
    """One row per ETF, field and session on which a curve value was known: was the cell empty?"""
    tr = loader.bars(clock, ETFS)
    cal = tr.index
    week = cal.to_period("W")
    week_last = np.append(week[1:] != week[:-1], True)
    rows = []
    for etf in ETFS:
        root = features_b.ROOTS[etf]
        curve = loader.wide(
            clock, "futures_curve", [root], "2010-01-01", ("carry", "slope")
        )
        for field in ("carry", "slope"):
            if field == "slope" and etf not in features_b.SPREAD12:
                continue
            x = curve[field][root]
            known = x.reindex(cal.union(x.index)).ffill(limit=10).reindex(cal).notna()
            live = (cal >= pd.Timestamp(start)) & (known & tr[etf].notna()).to_numpy()
            rows.append(
                pd.DataFrame(
                    {
                        "field": field,
                        "day": cal[live].day_name(),
                        "week_last": week_last[live],
                        "empty": x.reindex(cal).isna().to_numpy()[live],
                    }
                )
            )
    return pd.concat(rows)


def main() -> None:
    out = {
        "what": "count of missing input cells; no label, return or model is read",
        "etfs": ETFS,
        "of_etfs_in_the_study": 104,
    }
    for label, (start, clock) in WINDOWS.items():
        out[label] = {}
        for field, x in cells(start, clock).groupby("field"):
            out[label][field] = {
                "cells": int(len(x)),
                "empty_share": round(float(x["empty"].mean()), 4),
                "empty_share_by_day": x.groupby("day")["empty"]
                .mean()
                .round(4)
                .to_dict(),
                "empty_share_at_the_week_s_last_close": round(
                    float(x.loc[x["week_last"], "empty"].mean()), 4
                ),
            }
    (base.HERE / "data" / "reread_g123.json").write_text(
        json.dumps(out, indent=1) + "\n"
    )
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()

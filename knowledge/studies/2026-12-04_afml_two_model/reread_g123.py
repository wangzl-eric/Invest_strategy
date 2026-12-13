# 2026-12-13: created by researcher etf-pairs-rv (lead goal G123). Counts the cells of one input that were missing on
# Fridays in the recorded runs. No label, no return, no model fit, no look; features_b.py stays as run.
"""How many of the study's daily predictions were made without the futures carry of the commodity ETFs?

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
import pandas as pd

# PPLT and PALL had no contract spec on 2026-12-04, so the recorded runs had no curve for them
ETFS = [t for t in features_b.ROOTS if t not in ("PPLT", "PALL")]
WINDOWS = {
    "2010-06 to 2021-12 (looks 23-30)": (features_b.EIA_BEFORE, base.CLOCK_TRAIN),
    "2022-01 to 2025-09 (looks 31-33)": ("2022-01-01", "2025-09-30"),
}


def sampled(start: str, clock: str) -> pd.DataFrame:
    """The plan's counting rule (presence only): a price that day and 252 earlier ones."""
    have = loader.bars(clock, list(base.feats.peer_classes())).notna()
    on = have & (have.cumsum().shift(1, fill_value=0) >= base.HISTORY)
    return on.loc[start:]


def cells(on: pd.DataFrame, field: str, clock: str) -> pd.DataFrame:
    """One row per ETF and sampled session on which a curve value was known: was the cell empty?"""
    cal, rows = on.index, []
    for etf in ETFS if field == "carry" else features_b.SPREAD12:
        root = features_b.ROOTS[etf]
        x = loader.wide(clock, "futures_curve", [root], "2010-01-01", (field,))[field][
            root
        ]
        known = x.reindex(cal.union(x.index)).ffill(limit=10).reindex(cal).notna()
        live = (known & on[etf]).to_numpy()
        empty = x.reindex(cal).isna().to_numpy()[live]
        rows.append(pd.DataFrame({"day": cal[live].day_name(), "empty": empty}))
    return pd.concat(rows)


def main() -> None:
    out = {"what": "count of missing input cells; no label, return or model is read"}
    for label, (start, clock) in WINDOWS.items():
        on = sampled(start, clock)
        total = int(on.to_numpy().sum())
        out[label] = {"etfs": on.shape[1], "predictions": total, "with_a_curve": ETFS}
        for field in ("carry", "slope"):
            x = cells(on, field, clock)
            out[label][field] = {
                "known": int(len(x)),
                "empty": int(x["empty"].sum()),
                "empty_share": round(float(x["empty"].mean()), 4),
                "empty_share_by_day": x.groupby("day")["empty"]
                .mean()
                .round(4)
                .to_dict(),
                "empty_share_of_all_predictions": round(
                    float(x["empty"].sum() / total), 4
                ),
            }
    (base.HERE / "data" / "reread_g123.json").write_text(
        json.dumps(out, indent=1) + "\n"
    )
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()

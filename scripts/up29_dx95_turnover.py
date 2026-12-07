"""UP-29 (DX95): the turnover of five recorded screens with and without screen rule set 3's band.

Reads only each run's saved scores and the availability mask of its open-to-open returns (which
instruments had a valid return each day); no return value is read and nothing is written. The
books start flat, as under rule set 3.

    PYTHONPATH=. python scripts/up29_dx95_turnover.py [<data/signal_runs>]
"""
import glob
import json
import os
import sys

import pandas as pd

from alpha_research.signals.evaluate import (
    band_width,
    banded_held,
    held,
    long_only_book,
    positions,
)
from core.paths import shared_path

M = sys.argv[1] if len(sys.argv) > 1 else str(shared_path("data", "signal_runs"))
rows = []
for s in [
    "tsmom_12_1_track_a",
    "dollar_trend_idea051",
    "seasonality_xs_idea056",
    "vol_spike_idea052",
    "rebalance_flow_6040_idea006",
]:
    runs = [
        d for d in glob.glob(f"{M}/{s}/*") if not os.path.basename(d).startswith("_")
    ]
    assert len(runs) == 1, (s, runs)
    r = runs[0]
    m = json.load(open(f"{r}/spec.json"))["manifest"]
    sc = pd.read_parquet(f"{r}/scores.parquet")
    oo = pd.read_parquet(f"{r}/stages/04_eval/open_to_open.parquet")
    valid = oo.notna()  # availability only: no return value is read
    uni = list(oo.columns)
    sc = sc.reindex(index=oo.index, columns=uni)
    scope = m["scope"]
    kind = m.get("kind", "continuous")
    rb = int(m["rebalance_days"])
    b = band_width(valid.where(valid), 0.25)

    def ann(w):
        return float(w.diff().abs().sum(axis=1).mean() * 252)

    w = positions(sc, scope, kind)
    t0 = ann(held(w, rb))
    t1 = ann(banded_held(w, rb, b))
    lo_name, lo = long_only_book(sc, scope, len(uni))
    gross = float(
        banded_held(w, rb, b).abs().sum(axis=1)[w.abs().sum(axis=1) > 0].mean()
    )
    rows.append(
        {
            "spec": s,
            "scope": scope,
            "n": len(uni),
            "rebalance (days)": rb,
            "signal book, at target": round(t0, 1),
            "signal book, band 25%": round(t1, 1),
            "cut": f"{1 - t1 / t0:.0%}",
            "mean gross, banded": round(gross, 2),
            "long-only book, at target": round(ann(held(lo, rb)), 1),
            "long-only, band 25%": round(ann(banded_held(lo, rb, b)), 1),
        }
    )
print(pd.DataFrame(rows).to_markdown(index=False))

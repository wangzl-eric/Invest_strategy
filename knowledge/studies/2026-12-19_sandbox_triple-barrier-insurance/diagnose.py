"""G165 failure review: in each window, how much of M-110's shortfall against plain 60/40 comes from days the primary was
flat (a meta-label filter can only remove holds, never add one) and how much from days it held.

Reads results/positions_daily.csv.gz and G164's market frame; writes results/diagnose.json; one sandbox_log line.
Run: ``PYTHONPATH=. python knowledge/studies/2026-12-19_sandbox_triple-barrier-insurance/diagnose.py``.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
s = importlib.util.spec_from_file_location("g165_run_ml", HERE / "run_ml.py")
M = importlib.util.module_from_spec(s)
s.loader.exec_module(M)

WINDOWS = {
    "1968-74": M.DD_6874,
    "2000-09": M.DD_0009,
    "2008": ("2008-01-01", "2008-12-31"),
}


def main():
    ctx = M.C.build_context()
    j = M.D.market_frame(ctx)
    pos = pd.read_csv(M.OUT / "positions_daily.csv.gz", index_col=0, parse_dates=True)
    out = {}
    for w, (a, b) in WINDOWS.items():
        q = j["bd"].loc[a:b]
        x = pos["M110"].reindex(q.index)
        flat, held = x == 0, x > 0
        row = {
            "sessions": int(len(q)),
            "share_flat": round(float(flat.mean()), 3),
            "bond_sum_on_flat_days": round(float(q[flat].sum()), 4),
            "bond_sum_on_held_days": round(float(q[held].sum()), 4),
        }
        for k in ("logistic_filter", "hgb_filter"):
            y = pos[k].reindex(q.index)
            cut = (x > 0) & (y == 0)
            row[f"{k}_cut_days"] = int(cut.sum())
            row[f"{k}_bond_sum_on_cut_days"] = round(float(q[cut].sum()), 4)
        out[w] = row
    (M.OUT / "diagnose.json").write_text(json.dumps(out, indent=1) + "\n")
    M.log(
        "diagnose",
        what="window split of the bond's excess return into M-110 flat / held days and filter cuts (descriptive)",
    )
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()

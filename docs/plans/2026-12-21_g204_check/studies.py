# 2026-12-21: G204 check of PR 366 (researcher session rf-team-g160-bond-state). My own arithmetic, not the page's functions.
"""Section 4: the deepest loss of every saved study curve that could have carried the tiers.

    python docs/plans/2026-12-21_g204_check/studies.py knowledge/studies
"""
import gzip
import sys

import numpy as np
import pandas as pd

ST = sys.argv[1]


def deep(r):
    v = (1 + r.dropna()).cumprod()
    return round(100 * float(-(v / np.maximum(v.cummax(), 1.0) - 1).min()), 2)


# only files whose rows start in 1993 or later (checked by the first date column as text before parsing)
files = [
    "2026-12-12_base_book_components/results/daily.csv.gz",
    "2026-12-13_train_bench/results/daily.csv.gz",
    "2026-12-14_flat_2014_2018/results/daily.csv.gz",
    "2026-12-15_flow_features_exploration/results/daily.csv.gz",
    "2026-12-15_eda_best-book/results/candidate.csv.gz",
    "2026-12-16_eda_modular-book/results/r0_daily.csv.gz",
    "2026-12-16_ladder-r1-r2-r4/results/ladder_daily.csv.gz",
    "2026-12-16_eda_credit-spread-hedged/results/swap_daily.csv.gz",
    "2026-12-19_sandbox_credit-v0-book/results/book_daily.csv.gz",
    "2026-12-16_eda_duration-direction/results/book_daily.csv.gz",
    "2026-12-16_eda_duration-direction/results/book_early_daily.csv.gz",
    "2026-12-16_eda_signal-decomposition/results/daily.csv.gz",
    "2026-12-16_module-profiles/results/streams.csv.gz",
]
for f in files:
    raw = gzip.decompress(open(f"{ST}/{f}", "rb").read()).decode().splitlines()
    first, last = raw[1][:10], raw[-1][:10]
    if first < "1993-01-01" or last > "2025-09-30":
        print("SKIP (window)", f, first, last)
        continue
    d = pd.read_csv(f"{ST}/{f}", index_col=0)
    print(f, first, last, {c: deep(d[c]) for c in d.columns if d[c].dtype.kind == "f"})

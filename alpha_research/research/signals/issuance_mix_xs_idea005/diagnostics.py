# 2026-11-04: created by Claude (SCREEN-005) — pre-registered non-gating diagnostics D1-D3 (signal.yaml header).
# Usage: python <this file> data/signal_runs/issuance_mix_xs_idea005/<spec_hash>
"""Pre-registered non-gating diagnostics for issuance_mix_xs_idea005 (IDEA-005).

D1  the gating rank IC (h = 63) on forward excess returns divided by each ETF's modified
    duration: the card's sector claim, with the level move taken out
D2  QE vs QT split: the sign of the 63-session change in the Fed's total Treasuries (TREAST)
D3  first vs second half of the scored sample
"""
import sys

import pandas as pd

from alpha_research.quant_data import research
from alpha_research.signals.bundle import bundle_for
from alpha_research.signals.evaluate import (
    adjusted_open,
    daily_ic,
    forward_excess_returns,
    hac_mean_test,
    risk_free_daily,
)
from alpha_research.signals.spec import load_signal_manifest

CLOCK = "2025-03-25"
H = 63
#: modified duration, years: iShares long-run fact-sheet values (as in IDEA-049's spec)
DURATION = {"SHY": 1.9, "IEF": 7.3, "TLT": 16.8}

run_dir = sys.argv[1]
m = load_signal_manifest(
    "alpha_research/research/signals/issuance_mix_xs_idea005/signal.yaml"
)
b = bundle_for(m, research_clock=CLOCK)
scores = pd.read_parquet(f"{run_dir}/scores.parquet")
scores.index = pd.DatetimeIndex(scores.index)
uni = list(m.target_universe)
scores = scores.reindex(columns=uni)
adj = adjusted_open(b, uni).reindex(scores.index)
rf = risk_free_daily(b, scores.index)
fwd = forward_excess_returns(adj, rf, H)
per_dur = fwd.div(pd.Series(DURATION), axis=1)

treast = research.wide(
    research.load("fred", ["TREAST"], "2002-01-01", research_clock=CLOCK), "value"
)["TREAST"]
fed = treast.reindex(scores.index.union(treast.index)).ffill().reindex(scores.index)
qe = (fed - fed.shift(H)) > 0


def show(label, ic):
    out = {}
    for col in ("rank_ic", "ic"):
        t = hac_mean_test(ic[col], H)
        out[col] = f"{t['mean']:+.3f} (NW t {t['tstat']:+.2f}, n {t['n_obs']})"
    print(f"{label:<34} rank IC {out['rank_ic']}   IC {out['ic']}")


raw = daily_ic(scores, fwd, "cross_sectional")
dur = daily_ic(scores, per_dur, "cross_sectional")
show("gating: raw excess returns", raw)
show("D1: per unit of duration", dur)
for name, mask in (
    ("QE (Fed holdings rising)", qe),
    ("QT (Fed holdings falling)", ~qe),
):
    days = mask[mask].index
    show(f"D2 {name}, raw", raw.reindex(days).dropna(how="all"))
    show(f"D2 {name}, per duration", dur.reindex(days).dropna(how="all"))
half = dur.index[len(dur) // 2]
show(f"D3 first half (< {half.date()}), per dur", dur[dur.index < half])
show("D3 second half, per duration", dur[dur.index >= half])
print("QE share of scored days:", round(float(qe.reindex(dur.index).mean()), 2))
print("mean score by ETF:", scores.mean().round(2).to_dict())

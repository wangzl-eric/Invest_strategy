# 2026-11-03: created by Claude (SCREEN-008) — pre-registered non-gating diagnostics D1/D2 (preregistration.md).
# Usage: python <this file> data/signal_runs/bab_equity_xs_idea008/<spec_hash>
"""Pre-registered non-gating diagnostics D1/D2 for bab_equity_xs_idea008 (IDEA-008)."""
import sys

import numpy as np
import pandas as pd
import statsmodels.api as sm

from alpha_research.signals.bundle import bundle_for
from alpha_research.signals.evaluate import (
    adjusted_open,
    open_to_open_returns,
    portfolio_returns,
    positions,
    risk_free_daily,
)
from alpha_research.signals.spec import load_signal_manifest

run_dir = sys.argv[1]
m = load_signal_manifest(
    "alpha_research/research/signals/bab_equity_xs_idea008/signal.yaml"
)
b = bundle_for(m, research_clock="2025-03-25")
scores = pd.read_parquet(f"{run_dir}/scores.parquet")
scores.index = pd.DatetimeIndex(scores.index)
uni = list(m.target_universe)
scores = scores.reindex(columns=uni)
adj = adjusted_open(b, uni).reindex(scores.index)
rf = risk_free_daily(b, scores.index)
r_oo = open_to_open_returns(adj)
mkt = (r_oo["SPY"] - rf).rename("mkt")


def capm(r, label):
    df = pd.concat([r.rename("r"), mkt], axis=1).dropna()
    fit = sm.OLS(df["r"], sm.add_constant(df["mkt"])).fit(
        cov_type="HAC", cov_kwds={"maxlags": 21}
    )
    ann, vol = df["r"].mean() * 252, df["r"].std() * np.sqrt(252)
    nw = sm.OLS(df["r"], np.ones(len(df))).fit(cov_type="HAC", cov_kwds={"maxlags": 21})
    print(
        f"{label}: {df.index[0].date()}..{df.index[-1].date()} ann {ann:.2%} vol {vol:.2%} "
        f"Sharpe {ann / vol:.2f} mean NW t {nw.tvalues.iloc[0]:.2f} | CAPM alpha {fit.params['const'] * 252:.2%}/yr "
        f"t {fit.tvalues['const']:.2f} beta {fit.params['mkt']:.2f}"
    )
    return df


# D1: the screen's dollar-neutral signal book, net
sig = portfolio_returns(
    positions(scores, "cross_sectional"),
    r_oo,
    rf,
    rebalance_days=21,
    cost_bps=5.0,
    self_financing=True,
)
sig = sig[sig.index >= sig.index[(sig["gross"] != 0).to_numpy().argmax()]]
capm(sig["net"], "D1 signal book (net)")

# D2: FP beta-neutral BAB on the same betas
beta = -scores
z = beta.rank(axis=1)
dz = z.sub(z.mean(axis=1), axis=0)
w_h = dz.clip(lower=0)
w_l = (-dz).clip(lower=0)
w_h = w_h.div(w_h.sum(axis=1), axis=0)
w_l = w_l.div(w_l.sum(axis=1), axis=0)
beta_h = (w_h * beta).sum(axis=1)
beta_l = (w_l * beta).sum(axis=1)
w = w_l.div(beta_l, axis=0) - w_h.div(beta_h, axis=0)
w = w[beta.notna().sum(axis=1) >= 3]  # at least 3 names, as the screen
w = w.reindex(scores.index)
bab = portfolio_returns(
    w.fillna(0.0), r_oo, rf, rebalance_days=21, cost_bps=5.0, self_financing=False
)
bab = bab[bab["gross"] != 0]
capm(bab["gross"], "D2 FP BAB (gross)")
df = capm(bab["net"], "D2 FP BAB (net)")
half = len(df) // 2
capm(bab["net"].iloc[:half], "D2 net first half")
capm(bab["net"].iloc[half:], "D2 net second half")
print(
    "avg beta_L",
    round(beta_l.mean(), 2),
    "avg beta_H",
    round(beta_h.mean(), 2),
    "avg gross long",
    round(w.clip(lower=0).sum(axis=1).mean(), 2),
    "short",
    round(-w.clip(upper=0).sum(axis=1).mean(), 2),
)
print("mean beta by ETF:", (beta.mean()).round(2).sort_values().to_dict())

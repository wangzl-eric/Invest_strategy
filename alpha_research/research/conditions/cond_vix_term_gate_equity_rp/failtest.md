<!-- research-pack fingerprint: 56495691f08b8f45 -->
<!-- thesis: d8c249d7be30 -->
# Fail test — cond_vix_term_gate_equity_rp

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-04-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: gated minus ungated net return (what the gate adds) (Newey-West lag 5).

| when it should fail | proxy | days in regime | ann. mean in | ann. mean out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| A V-shaped rebound right after the deepest inversion | `bear_rebound` | 191 (4.4%) | -1.5% | 0.7% | -2.2% (-0.67) | **fails there** |
| A policy backstop cuts the stress short | `qe_expanding` | 1,631 (37.4%) | 2.7% | -0.6% | 3.2% (1.01) | **holds up there** |
| Short, sharp spikes that reverse before the gate re-enters | `vol_spike` | 345 (7.9%) | 10.3% | -0.2% | 10.5% (0.72) | **holds up there** |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | gated book (net) in | gated book (net) out | ungated book (net) in | ungated book (net) out |
|---|---|---|---|---|
| `bear_rebound` | 28.8% / 3.93 | 2.9% / 0.29 | 30.2% / 3.77 | 2.2% / 0.19 |
| `qe_expanding` | 4.0% / 0.41 | 4.1% / 0.40 | 1.3% / 0.10 | 4.7% / 0.45 |
| `vol_spike` | 19.2% / 1.03 | 2.8% / 0.31 | 8.8% / 0.33 | 2.9% / 0.32 |

## Proxies

- `bear_rebound`: SPY down over 12 months but up more than 5% over the last month: the momentum-crash setting
- `qe_expanding`: Fed balance sheet up more than 2% over 13 weeks: asset purchases under way
- `vol_spike`: VIX at least 1.5x its 21-day low: a volatility shock under way

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

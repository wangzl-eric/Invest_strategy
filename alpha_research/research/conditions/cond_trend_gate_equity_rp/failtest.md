<!-- research-pack fingerprint: b79089dc67b51f18 -->
<!-- thesis: a5c39c980c49 -->
# Fail test — cond_trend_gate_equity_rp

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-04-24). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: gated minus ungated net return (what the gate adds) (Newey-West lag 5).

| when it should fail | proxy | days in regime | ann. mean in | ann. mean out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| A sharp rebound after a bear market (a momentum crash) | `bear_rebound` | 191 (3.6%) | -28.1% | -0.9% | -27.2% (-3.30) | **fails there (significant)** |
| A crash shorter than the lookback | `vol_spike` | 384 (7.3%) | -4.1% | -1.8% | -2.3% (-0.15) | **fails there** |
| Choppy, trendless markets | — | — | — | — | — | not measured: no trend-strength proxy that does not reuse the signal itself |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | gated book (net) in | gated book (net) out | ungated book (net) in | ungated book (net) out |
|---|---|---|---|---|
| `bear_rebound` | 2.1% / 1.99 | 2.9% / 0.62 | 30.2% / 3.77 | 3.9% / 0.34 |
| `vol_spike` | 8.8% / 1.14 | 2.4% / 0.57 | 12.9% / 0.51 | 4.2% / 0.45 |

## Proxies

- `bear_rebound`: SPY down over 12 months but up more than 5% over the last month: the momentum-crash setting
- `vol_spike`: VIX at least 1.5x its 21-day low: a volatility shock under way

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

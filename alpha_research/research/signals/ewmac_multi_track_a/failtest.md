<!-- research-pack fingerprint: 41cf5d1722067b3e -->
<!-- thesis: 200f54ad478f -->
# Fail test — ewmac_multi_track_a

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-04-24). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: daily IC at 21d (Newey-West lag 21).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| A sharp rebound after a bear market (a momentum crash) | `bear_rebound` | 191 (3.8%) | -0.086 | 0.059 | -0.145 (-1.41) | **fails there** |
| A crash shorter than the lookback | `vol_spike` | 370 (7.3%) | 0.217 | 0.041 | 0.177 (1.63) | **holds up there** |
| Choppy, trendless markets | — | — | — | — | — | not measured: no trend-strength proxy that does not reuse the signal itself |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out | long/flat book (net) in | long/flat book (net) out |
|---|---|---|---|---|
| `bear_rebound` | -26.3% / -2.02 | 3.2% / 0.32 | -1.9% / -0.11 | 3.8% / 0.38 |
| `vol_spike` | 1.8% / 0.09 | 2.1% / 0.24 | -36.4% / -2.32 | 6.9% / 0.71 |

## Proxies

- `bear_rebound`: SPY down over 12 months but up more than 5% over the last month: the momentum-crash setting
- `vol_spike`: VIX at least 1.5x its 21-day low: a volatility shock under way

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

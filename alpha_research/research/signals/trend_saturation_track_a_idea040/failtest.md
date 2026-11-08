<!-- research-pack fingerprint: 7822988085743eb8 -->
<!-- thesis: d0e3463b0109 -->
# Fail test — trend_saturation_track_a_idea040

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-05-06). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: daily IC at 21d (Newey-West lag 21).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| A volatility shock de-levers the whole cohort at once | `vol_spike` | 369 (7.7%) | -0.184 | -0.032 | -0.152 (-1.15) | **fails there** |
| A persistent trend keeps the cohort saturated for months | — | — | — | — | — | not measured: no trend-persistence proxy independent of the signal |
| The replicated position drifts from what trend followers actually hold | — | — | — | — | — | not measured: no trend-follower holdings in the lake |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out | long/flat book (net) in | long/flat book (net) out |
|---|---|---|---|---|
| `vol_spike` | -12.8% / -0.64 | -1.5% / -0.17 | -54.1% / -1.97 | 9.4% / 0.71 |

## Proxies

- `vol_spike`: VIX at least 1.5x its 21-day low: a volatility shock under way

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

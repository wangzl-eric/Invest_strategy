<!-- research-pack fingerprint: 7cb57f21b7d2ab1a -->
<!-- thesis: 11d1591a3626 -->
# Fail test — cond_vol_blend_track_a_rp

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-03-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: gated minus ungated net return (what the gate adds) (Newey-West lag 5).

| when it should fail | proxy | days in regime | ann. mean in | ann. mean out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| A structural break moves the regime faster than the slow component | `post_2021` | 1,061 (34.7%) | 0.4% | -0.8% | 1.3% (0.92) | **holds up there** |
| Repeated short spikes in a calm regime that the fast leg chases | `vol_spike` | 243 (8.0%) | 0.5% | -0.5% | 1.0% (0.19) | **holds up there** |
| Long calm spells in which both components agree | `low_vol` | 1,367 (44.7%) | -0.1% | -0.6% | 0.6% (0.48) | **holds up there** |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | gated book (net) in | gated book (net) out | ungated book (net) in | ungated book (net) out |
|---|---|---|---|---|
| `post_2021` | 1.8% / 0.63 | 1.5% / 0.97 | 1.4% / 0.26 | 2.3% / 0.69 |
| `vol_spike` | 1.6% / 0.53 | 1.6% / 0.80 | 1.1% / 0.15 | 2.1% / 0.55 |
| `low_vol` | 1.3% / 0.88 | 1.8% / 0.73 | 1.4% / 0.46 | 2.4% / 0.51 |

## Proxies

- `post_2021`: From 2021 on: the inflation era in which stock-bond correlation turned positive
- `vol_spike`: VIX at least 1.5x its 21-day low: a volatility shock under way
- `low_vol`: VIX close below 15: calm, crowded carry

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

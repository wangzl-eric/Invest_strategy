<!-- research-pack fingerprint: 8f84ed076764e4d1 -->
<!-- thesis: 4f93b764bac0 -->
# Fail test — cond_thresh_disp_gate_track_a_rp

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-03-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: gated minus ungated net return (what the gate adds) (Newey-West lag 5).

| when it should fail | proxy | days in regime | ann. mean in | ann. mean out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| Calm markets with abundant dealer capacity absorb aligned triggers | `low_vol` | 1,410 (42.9%) | -0.2% | 0.0% | -0.2% (-0.33) | **fails there** |
| A shock big enough to move every market whatever its distance to trigger | `vol_spike` | 247 (7.5%) | -1.3% | 0.0% | -1.4% (-2.11) | **fails there (significant)** |
| Trend-follower assets are too small to move prices | — | — | — | — | — | not measured: no trend-follower AUM series in the lake |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | gated book (net) in | gated book (net) out | ungated book (net) in | ungated book (net) out |
|---|---|---|---|---|
| `low_vol` | 1.0% / 0.37 | 2.6% / 0.65 | 1.2% / 0.39 | 2.6% / 0.57 |
| `vol_spike` | -0.2% / -0.03 | 2.1% / 0.67 | 1.1% / 0.17 | 2.0% / 0.56 |

## Proxies

- `low_vol`: VIX close below 15: calm, crowded carry
- `vol_spike`: VIX at least 1.5x its 21-day low: a volatility shock under way

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

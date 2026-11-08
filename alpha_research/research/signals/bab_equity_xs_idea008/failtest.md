<!-- research-pack fingerprint: f2dd76946b9c2d4b -->
<!-- thesis: 2f908695ecd5 -->
# Fail test — bab_equity_xs_idea008

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-03-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium and mispricing**. Primary stream: daily rank IC at 21d (Newey-West lag 21).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| Funding tightens and levered holders are forced to de-lever | `hiking_cycle` | 721 (13.2%) | 0.038 | -0.026 | 0.064 (0.82) | **holds up there** |
| A calm, high-beta melt-up, when the reach for beta is strongest | `low_vol` | 2,068 (37.8%) | 0.015 | -0.038 | 0.052 (1.25) | **holds up there** |
| High-beta assets rebound sharply after a bear market | `bear_rebound` | 203 (3.7%) | 0.008 | -0.019 | 0.027 (0.31) | **holds up there** |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out |
|---|---|---|
| `hiking_cycle` | 0.5% / 0.09 | -1.8% / -0.25 |
| `low_vol` | -3.3% / -0.72 | -0.7% / -0.09 |
| `bear_rebound` | -19.3% / -2.05 | -0.6% / -0.09 |

## Proxies

- `hiking_cycle`: Fed funds rate up more than 75bp over 126 trading days
- `low_vol`: VIX close below 15: calm, crowded carry
- `bear_rebound`: SPY down over 12 months but up more than 5% over the last month: the momentum-crash setting

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

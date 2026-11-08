<!-- research-pack fingerprint: a7a1794d5ba8ea60 -->
<!-- thesis: dce8aa7204b7 -->
# Fail test — reserve_drain_idea016

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-03-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Mispricing**. Primary stream: daily IC at 63d (Newey-West lag 63).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| The Fed grows its balance sheet again | `qe_expanding` | 1,726 (36.2%) | 0.252 | 0.089 | 0.163 (1.45) | **holds up there** |
| Policy-rate moves dominate liquidity effects | `hiking_cycle` | 413 (8.7%) | -0.036 | 0.166 | -0.202 (-0.97) | **fails there** |
| Treasury cash-balance swings add or drain reserves faster than the identity's trend | — | — | — | — | — | not measured: no Treasury-cash-balance regime proxy; its effect is inside the identity |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out | long/flat book (net) in | long/flat book (net) out |
|---|---|---|---|---|
| `qe_expanding` | 3.1% / 0.20 | -0.1% / -0.01 | 4.5% / 0.32 | 2.7% / 0.38 |
| `hiking_cycle` | -4.0% / -0.37 | 1.8% / 0.13 | -2.2% / -0.58 | 4.2% / 0.39 |

## Proxies

- `qe_expanding`: Fed balance sheet up more than 2% over 13 weeks: asset purchases under way
- `hiking_cycle`: Fed funds rate up more than 75bp over 126 trading days

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

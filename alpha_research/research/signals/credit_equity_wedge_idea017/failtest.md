<!-- research-pack fingerprint: a8280503e100e6b9 -->
<!-- thesis: 5e9b51ebae14 -->
# Fail test — credit_equity_wedge_idea017

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-03-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Mispricing**. Primary stream: daily rank IC at 63d (Newey-West lag 63).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| A recession hits equity harder than credit | `equity_bear` | 293 (6.6%) | 0.204 | -0.126 | 0.330 (1.50) | **holds up there** |
| Central-bank credit buying holds spreads tight for longer | `qe_expanding` | 1,679 (37.7%) | -0.300 | 0.014 | -0.314 (-2.76) | **fails there (significant)** |
| Equity multiples are themselves stretched, so neither claim is cheap | — | — | — | — | — | not measured: no regimes.py proxy for equity valuation; the signal's own input would be circular |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out |
|---|---|---|
| `equity_bear` | 7.0% / 0.55 | -0.7% / -0.13 |
| `qe_expanding` | -1.7% / -0.19 | 0.6% / 0.09 |

## Proxies

- `equity_bear`: SPY more than 20% below its 252-day high
- `qe_expanding`: Fed balance sheet up more than 2% over 13 weeks: asset purchases under way

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

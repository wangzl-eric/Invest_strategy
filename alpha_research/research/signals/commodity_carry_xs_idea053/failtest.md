<!-- research-pack fingerprint: a94cb0ac7c65f9f5 -->
<!-- thesis: 962a7f65026e -->
# Fail test — commodity_carry_xs_idea053

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-03-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: daily rank IC at 21d (Newey-West lag 21).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| A demand collapse floods every market and backwardated curves flip to contango (2008, 2020) | `equity_bear` | 56 (1.5%) | 0.364 | -0.003 | 0.367 (2.49) | **too few days** |
| A dollar rally pushes every dollar-priced commodity down together, swamping the cross-section | `dollar_rally` | 511 (13.9%) | 0.151 | -0.021 | 0.172 (2.11) | **holds up there (significant)** |
| The backwardation is a one-off front-month delivery squeeze rather than scarcity | — | — | — | — | — | not measured: no inventory or delivery data in the lake |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out |
|---|---|---|
| `equity_bear` | 88.5% / 2.98 | 3.6% / 0.15 |
| `dollar_rally` | 41.4% / 1.61 | -1.0% / -0.05 |

## Proxies

- `equity_bear`: SPY more than 20% below its 252-day high
- `dollar_rally`: Broad trade-weighted dollar up more than 5% over 126 trading days

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

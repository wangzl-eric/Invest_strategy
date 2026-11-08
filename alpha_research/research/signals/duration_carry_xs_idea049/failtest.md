<!-- research-pack fingerprint: bb3558463ed26b34 -->
<!-- thesis: 9e7ebc95f555 -->
# Fail test — duration_carry_xs_idea049

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-04-28). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: daily rank IC at 21d (Newey-West lag 21).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| Bonds stop hedging equities and duration loses its insurance value | `stock_bond_corr_positive` | 1,260 (22.5%) | -0.033 | -0.073 | 0.040 (0.47) | **holds up there** |
| An inflation shock moves rates faster than carry can absorb | `rates_rising` | 704 (12.6%) | -0.096 | -0.060 | -0.036 (-0.37) | **fails there** |
| Central-bank buying pins the premium near zero | `qe_expanding` | 1,961 (35.4%) | -0.069 | -0.057 | -0.012 (-0.18) | **fails there** |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out |
|---|---|---|
| `stock_bond_corr_positive` | -1.6% / -0.26 | -1.9% / -0.30 |
| `rates_rising` | 0.7% / 0.10 | -2.2% / -0.35 |
| `qe_expanding` | -1.7% / -0.26 | -1.9% / -0.30 |

## Proxies

- `stock_bond_corr_positive`: 63-day correlation of SPY and IEF daily total returns above zero: bonds stop hedging equities
- `rates_rising`: 10-year Treasury yield up more than 50bp over 63 trading days
- `qe_expanding`: Fed balance sheet up more than 2% over 13 weeks: asset purchases under way

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

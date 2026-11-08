<!-- research-pack fingerprint: 53bb2411947da812 -->
<!-- thesis: c1e5cd770d92 -->
# Fail test — duration_carry_ts_idea049

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-04-28). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: daily IC at 63d (Newey-West lag 63).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| Bonds stop hedging equities and duration loses its insurance value | `stock_bond_corr_positive` | 1,221 (22.0%) | 0.142 | 0.246 | -0.105 (-0.70) | **weaker there** |
| An inflation shock moves rates faster than carry can absorb | `rates_rising` | 704 (12.7%) | 0.363 | 0.203 | 0.161 (0.88) | **holds up there** |
| Central-bank buying pins the premium near zero | `qe_expanding` | 1,961 (35.7%) | 0.402 | 0.113 | 0.289 (1.61) | **holds up there** |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out | long/flat book (net) in | long/flat book (net) out |
|---|---|---|---|---|
| `stock_bond_corr_positive` | 0.4% / 0.10 | 2.3% / 0.38 | 2.4% / 0.34 | 3.4% / 0.37 |
| `rates_rising` | -2.9% / -0.57 | 2.5% / 0.44 | -8.1% / -0.89 | 4.8% / 0.56 |
| `qe_expanding` | 1.9% / 0.29 | 1.9% / 0.36 | 2.7% / 0.29 | 3.4% / 0.42 |

## Proxies

- `stock_bond_corr_positive`: 63-day correlation of SPY and IEF daily total returns above zero: bonds stop hedging equities
- `rates_rising`: 10-year Treasury yield up more than 50bp over 63 trading days
- `qe_expanding`: Fed balance sheet up more than 2% over 13 weeks: asset purchases under way

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

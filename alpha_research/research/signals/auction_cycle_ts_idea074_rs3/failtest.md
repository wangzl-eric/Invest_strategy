<!-- research-pack fingerprint: d6fc1a4cedf92563 -->
<!-- thesis: 12a06aee7835 -->
# Fail test — auction_cycle_ts_idea074_rs3

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-09-30). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: daily IC at 1d (Newey-West lag 1).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| Investment funds and other non-dealers buy more of each auction directly, so dealers carry less and need a smaller concession | — | — | — | — | — | not measured: no regime proxy marks it; the EDA read the primary-dealer share from the lake's auction results (median 46% in 2008-2014, 21% in 2015-2025), a slow trend rather than a regime |
| The Federal Reserve buys Treasuries in the secondary market and absorbs the new supply | `qe_expanding` | 1,374 (34.5%) | 0.036 | 0.007 | 0.029 (1.61) | **holds up there** |
| Rate news swamps a concession of one or two basis points in daily open-to-open returns | `high_vol` | 721 (17.6%) | 0.069 | 0.005 | 0.064 (2.17) | **holds up there (significant)** |
| At the zero lower bound the five- and seven-year yields move little, so IEI's concession in price terms shrinks | `zero_rates` | 1,597 (38.9%) | 0.025 | 0.011 | 0.014 (0.84) | **holds up there** |
| The concession sits in the on-the-run issue while each ETF holds its whole maturity bucket, so the trace in the ETF is diluted | — | — | — | — | — | not measured: daily ETF prices cannot separate the on-the-run issue from the rest of the bucket; the EDA bounds it by each ETF's R-squared on its maturity's yield (0.53 to 0.92) |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out | long/flat book (net) in | long/flat book (net) out |
|---|---|---|---|---|
| `qe_expanding` | 2.6% / 0.48 | 0.1% / 0.02 | 3.7% / 0.56 | 0.3% / 0.05 |
| `high_vol` | 7.6% / 0.94 | -0.4% / -0.10 | 7.0% / 0.75 | 0.3% / 0.06 |
| `zero_rates` | 1.3% / 0.24 | 0.8% / 0.15 | 5.7% / 0.84 | -1.2% / -0.20 |

## Proxies

- `qe_expanding`: Fed balance sheet up more than 2% over 13 weeks: asset purchases under way
- `high_vol`: VIX close above 25
- `zero_rates`: Fed funds rate below 0.25%: the zero lower bound

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

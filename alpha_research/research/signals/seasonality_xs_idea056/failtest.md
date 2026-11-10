<!-- research-pack fingerprint: a8951dc201ec9a8c -->
<!-- thesis: ae71270704aa -->
# Fail test — seasonality_xs_idea056

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-03-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: daily rank IC at 21d (Newey-West lag 21).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| A market-wide crash, when the common factor swamps any seasonal difference across markets | `equity_bear` | 293 (5.9%) | -0.034 | 0.019 | -0.052 (-0.73) | **fails there** |
| High volatility, when a month's noise dwarfs a seasonal spread of a fraction of a percent | `high_vol` | 846 (17.0%) | -0.064 | 0.032 | -0.096 (-2.27) | **fails there (significant)** |
| The effect was published and is now traded away (post-publication decay) | `post_2021` | 1,039 (20.9%) | 0.015 | 0.016 | -0.000 (-0.00) | **weaker there** |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out |
|---|---|---|
| `equity_bear` | -10.2% / -0.85 | -0.5% / -0.10 |
| `high_vol` | -2.9% / -0.32 | -0.8% / -0.17 |
| `post_2021` | -2.7% / -0.55 | -1.0% / -0.16 |

## Proxies

- `equity_bear`: SPY more than 20% below its 252-day high
- `high_vol`: VIX close above 25
- `post_2021`: From 2021 on: the inflation era in which stock-bond correlation turned positive

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

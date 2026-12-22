<!-- research-pack fingerprint: 1f723cbe9ad1f1ea -->
<!-- thesis: fa5a52280961 -->
# Fail test — momentum_after_gain_xs_idea070

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-09-30). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Mispricing**. Primary stream: daily rank IC at 21d (Newey-West lag 21).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| In choppy markets the spread's sign flips at random and the gate only adds turnover and idle weeks | `high_vol` | 632 (18.2%) | -0.037 | 0.066 | -0.102 (-2.56) | **fails there (significant)** |
| After a bear market the rank holds defensive funds into the rebound, and one good month for them switches the book on just before the next turn | `equity_bear` | 284 (8.2%) | -0.098 | 0.060 | -0.158 (-3.20) | **fails there (significant)** |
| Factor momentum has been public since 2019 and is traded by factor-timing funds | `post_2021` | 629 (18.1%) | 0.017 | 0.054 | -0.037 (-0.96) | **weaker there** |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out |
|---|---|---|
| `high_vol` | -1.6% / -0.26 | 1.5% / 0.38 |
| `equity_bear` | 1.2% / 0.19 | 0.9% / 0.20 |
| `post_2021` | 0.4% / 0.11 | 1.0% / 0.22 |

## Proxies

- `high_vol`: VIX close above 25
- `equity_bear`: SPY more than 20% below its 252-day high
- `post_2021`: From 2021 on: the inflation era in which stock-bond correlation turned positive

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

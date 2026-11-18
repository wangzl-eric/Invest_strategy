<!-- research-pack fingerprint: 76edcba05ea63027 -->
<!-- thesis: 0befe01461c9 -->
# Fail test — lt_reversal_country_idea062

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-03-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium and mispricing**. Primary stream: daily rank IC at 21d (Newey-West lag 21).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| A global equity bear market hits every market and the distressed losers fall furthest | `equity_bear` | 572 (9.5%) | -0.150 | -0.037 | -0.114 (-2.54) | **fails there (significant)** |
| A dollar rally pushes emerging-market losers lower through their currencies and dollar debt | `dollar_rally` | 668 (14.2%) | -0.040 | -0.035 | -0.005 (-0.11) | **fails there** |
| The loser is in lasting decline (banking collapse, capital controls), so its low price is right | — | — | — | — | — | not measured: no regime proxy separates a structural break from an overshoot ex ante |
| The effect is published and allocators now buy long-run losers at once (post-publication decay) | `post_2021` | 1,039 (17.3%) | -0.018 | -0.054 | 0.036 (0.89) | **holds up there** |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out |
|---|---|---|
| `equity_bear` | -6.1% / -0.46 | -1.6% / -0.29 |
| `dollar_rally` | -4.1% / -0.37 | -1.5% / -0.24 |
| `post_2021` | 2.4% / 0.47 | -2.7% / -0.40 |

## Proxies

- `equity_bear`: SPY more than 20% below its 252-day high
- `dollar_rally`: Broad trade-weighted dollar up more than 5% over 126 trading days
- `post_2021`: From 2021 on: the inflation era in which stock-bond correlation turned positive

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

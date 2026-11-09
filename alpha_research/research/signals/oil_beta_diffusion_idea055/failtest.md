<!-- research-pack fingerprint: d0e693989cd879e0 -->
<!-- thesis: 41ca84bb6380 -->
# Fail test — oil_beta_diffusion_idea055

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-03-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Mispricing**. Primary stream: daily rank IC at 21d (Newey-West lag 21).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| Oil moves on global demand news that lifts every market together, so the relative exposure is small against the shared move | — | — | — | — | — | not measured: no demand-versus-supply decomposition of oil shocks in the lake |
| A market-wide crash makes every market's moves dominated by the common factor | `equity_bear` | 293 (6.5%) | -0.061 | -0.009 | -0.052 (-0.73) | **fails there** |
| The effect was published and is now priced at once (post-publication decay) | `post_2021` | 1,039 (23.1%) | 0.001 | -0.017 | 0.017 (0.44) | **holds up there** |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out |
|---|---|---|
| `equity_bear` | -3.0% / -0.26 | -1.3% / -0.27 |
| `post_2021` | 1.8% / 0.39 | -2.3% / -0.40 |

## Proxies

- `equity_bear`: SPY more than 20% below its 252-day high
- `post_2021`: From 2021 on: the inflation era in which stock-bond correlation turned positive

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

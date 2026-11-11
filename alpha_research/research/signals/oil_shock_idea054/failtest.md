<!-- research-pack fingerprint: a5c26a93ae7aef4b -->
<!-- thesis: ff875e5fb91e -->
# Fail test — oil_shock_idea054

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-03-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Mispricing**. Primary stream: daily IC at 21d (Newey-West lag 21).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| Oil rises because global demand is strong, so earnings rise with it and the tax is outweighed | — | — | — | — | — | not measured: no demand-versus-supply decomposition of oil shocks in the lake |
| A market-wide crash dominates every macro input | `equity_bear` | 293 (6.2%) | 0.365 | 0.029 | 0.336 (0.43) | **holds up there** |
| The market has learned the effect since publication and prices oil news at once | `post_2021` | 1,039 (22.1%) | 0.105 | 0.034 | 0.071 (0.75) | **holds up there** |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out | long/flat book (net) in | long/flat book (net) out |
|---|---|---|---|---|
| `equity_bear` | -14.7% / -0.37 | -0.4% / -0.03 | -20.5% / -0.54 | 4.0% / 0.36 |
| `post_2021` | 3.2% / 0.22 | -2.6% / -0.14 | 4.1% / 0.47 | 2.0% / 0.13 |

## Proxies

- `equity_bear`: SPY more than 20% below its 252-day high
- `post_2021`: From 2021 on: the inflation era in which stock-bond correlation turned positive

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

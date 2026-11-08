<!-- research-pack fingerprint: 487d91c5a8fbc029 -->
<!-- thesis: 757d16f79732 -->
# Fail test — rebalance_flow_6040_idea006

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-03-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: daily IC at 1d (Newey-West lag 1).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| Momentum and vol-targeting flows outweigh rebalancing in a persistent sell-off | `equity_drawdown` | 241 (18.8%) | 0.273 | 0.001 | 0.271 (1.58) | **holds up there** |
| A volatility shock delays rebalancing or makes owners widen their bands | `vol_spike` | 80 (6.2%) | 0.545 | 0.020 | 0.526 (1.25) | **holds up there** |
| The flow is front-run, so prices move before the rebalancing window | — | — | — | — | — | not measured: front-running and band changes are not observable in our data |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out | long/flat book (net) in | long/flat book (net) out |
|---|---|---|---|---|
| `equity_drawdown` | -3.1% / -0.35 | -0.2% / -0.03 | 0.0% / 0.00 | 3.3% / 0.50 |
| `vol_spike` | -6.7% / -0.65 | -0.3% / -0.06 | -11.3% / -0.71 | 3.7% / 0.51 |

## Proxies

- `equity_drawdown`: SPY more than 10% below its 252-day high
- `vol_spike`: VIX at least 1.5x its 21-day low: a volatility shock under way

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

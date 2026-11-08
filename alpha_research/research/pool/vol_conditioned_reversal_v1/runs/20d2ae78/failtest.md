<!-- research-pack fingerprint: 0e67a69b8e27dd7a -->
<!-- thesis: 46391cffe68e -->
# Fail test — vol_conditioned_reversal_v1@20d2ae78

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-03-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: native replay at design capital (net daily return) (Newey-West lag 5).

| when it should fail | proxy | days in regime | ann. mean in | ann. mean out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| A bear market in which sector losers keep losing (trends, not liquidity shocks) | `equity_bear` | 575 (8.8%) | 3.9% | 0.2% | 3.8% (0.64) | **holds up there** |
| A rates shock re-prices sectors on fundamentals, not order flow | `rates_rising` | 819 (12.6%) | -0.8% | 0.7% | -1.5% (-0.61) | **fails there** |
| Competition among liquidity providers compresses the reversal below trading costs | — | — | — | — | — | not measured: no market-maker capacity series in the lake |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | native replay (net) in | native replay (net) out | vectorized book (net) in | vectorized book (net) out |
|---|---|---|---|---|
| `equity_bear` | 3.9% / 0.44 | 0.2% / 0.04 | 3.4% / 0.39 | 0.2% / 0.05 |
| `rates_rising` | -0.8% / -0.20 | 0.7% / 0.14 | -0.6% / -0.15 | 0.6% / 0.13 |

## Proxies

- `equity_bear`: SPY more than 20% below its 252-day high
- `rates_rising`: 10-year Treasury yield up more than 50bp over 63 trading days

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

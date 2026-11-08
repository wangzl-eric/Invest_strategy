<!-- research-pack fingerprint: 41aa5743ab1c5b77 -->
<!-- thesis: b8dd4f6eb085 -->
# Fail test — rp_trend_book_v1@cc1feaca

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-03-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: native replay at design capital (net daily return) (Newey-West lag 5).

| when it should fail | proxy | days in regime | ann. mean in | ann. mean out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| Stocks and bonds fall together, so the diversification between sleeves collapses (2022) | `stock_bond_corr_positive` | 1,025 (20.8%) | 3.1% | 2.3% | 0.8% (0.91) | **holds up there** |
| An inflation shock in which rates rise across the curve | `rates_rising` | 620 (12.6%) | 2.0% | 2.5% | -0.5% (-0.52) | **weaker there** |
| A sharp rebound after a bear market whipsaws the trend gate | `bear_rebound` | 191 (3.9%) | 0.3% | 2.5% | -2.2% (-1.31) | **weaker there** |
| A fast crash shorter than the gate's lookback | `vol_spike` | 369 (7.5%) | 0.6% | 2.6% | -1.9% (-0.61) | **weaker there** |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | native replay (net) in | native replay (net) out | vectorized book (net) in | vectorized book (net) out |
|---|---|---|---|---|
| `stock_bond_corr_positive` | 3.1% / 1.92 | 2.3% / 1.24 | 3.1% / 1.83 | 2.3% / 1.18 |
| `rates_rising` | 2.0% / 1.30 | 2.5% / 1.37 | 1.9% / 1.16 | 2.5% / 1.32 |
| `bear_rebound` | 0.3% / 0.22 | 2.5% / 1.40 | 0.2% / 0.15 | 2.5% / 1.33 |
| `vol_spike` | 0.6% / 0.19 | 2.6% / 1.61 | 0.9% / 0.25 | 2.6% / 1.53 |

## Proxies

- `stock_bond_corr_positive`: 63-day correlation of SPY and IEF daily total returns above zero: bonds stop hedging equities
- `rates_rising`: 10-year Treasury yield up more than 50bp over 63 trading days
- `bear_rebound`: SPY down over 12 months but up more than 5% over the last month: the momentum-crash setting
- `vol_spike`: VIX at least 1.5x its 21-day low: a volatility shock under way

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

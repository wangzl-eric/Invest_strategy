<!-- research-pack fingerprint: fa23a760b2fc3fbd -->
<!-- thesis: 00ecf8c76303 -->
# Fail test — sector_rotation_v1@dbc75d7c

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-03-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Mispricing**. Primary stream: native replay at design capital (net daily return) (Newey-West lag 5).

| when it should fail | proxy | days in regime | ann. mean in | ann. mean out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| A sharp rebound after a bear market, when last year's losers lead (a momentum crash) | `bear_rebound` | 98 (3.1%) | 62.1% | 11.8% | 50.4% (2.12) | **holds up there (significant)** |
| A rates shock re-ranks sectors faster than six-month momentum adapts | `rates_rising` | 428 (13.5%) | 14.2% | 13.2% | 1.0% (0.08) | **holds up there** |
| A volatility shock in which sector correlations jump and dispersion collapses | `vol_spike` | 244 (7.7%) | 27.8% | 12.1% | 15.6% (0.53) | **holds up there** |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | native replay (net) in | native replay (net) out | vectorized book (net) in | vectorized book (net) out |
|---|---|---|---|---|
| `bear_rebound` | 62.1% / 3.54 | 11.8% / 0.75 | 61.9% / 3.54 | 11.8% / 0.75 |
| `rates_rising` | 14.2% / 0.86 | 13.2% / 0.84 | 14.3% / 0.86 | 13.2% / 0.84 |
| `vol_spike` | 27.8% / 0.79 | 12.1% / 0.93 | 27.8% / 0.79 | 12.1% / 0.93 |

## Proxies

- `bear_rebound`: SPY down over 12 months but up more than 5% over the last month: the momentum-crash setting
- `rates_rising`: 10-year Treasury yield up more than 50bp over 63 trading days
- `vol_spike`: VIX at least 1.5x its 21-day low: a volatility shock under way

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

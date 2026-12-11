<!-- research-pack fingerprint: 17b0db639d72d11f -->
<!-- thesis: 70a766a62bf3 -->
# Fail test — cond_trend_gate_6040_equity_leg

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-09-30). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: gated minus ungated net return (what the gate adds) (Newey-West lag 5).

| when it should fail | proxy | days in regime | ann. mean in | ann. mean out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| A crash shorter than the gate's lookbacks, starting from calm, finds the gate still on at the trough | `vol_spike` | 384 (6.8%) | -4.9% | -3.8% | -1.1% (-0.08) | **fails there** |
| A sharp rebound after a bear market whipsaws the gate back in late | `bear_rebound` | 215 (3.8%) | -47.7% | -2.1% | -45.6% (-3.94) | **fails there (significant)** |
| Bond-led crisis months, when stocks and bonds fall together, which the equity gate cannot reach | `stock_bond_corr_positive` | 1,298 (23.0%) | -1.6% | -4.5% | 3.0% (0.91) | **holds up there** |
| Choppy, trendless equity markets switch the gate in and out | — | — | — | — | — | not measured: no trend-strength proxy that does not reuse the signal itself; the IDEA-086 EDA counted a median of four gate switches a year |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | gated book (net) in | gated book (net) out | ungated book (net) in | ungated book (net) out |
|---|---|---|---|---|
| `vol_spike` | 8.6% / 1.18 | 4.8% / 1.02 | 13.5% / 0.57 | 8.5% / 0.93 |
| `bear_rebound` | 7.6% / 1.69 | 4.9% / 1.00 | 55.3% / 4.03 | 7.0% / 0.66 |
| `stock_bond_corr_positive` | 5.6% / 1.06 | 4.8% / 1.01 | 7.2% / 0.77 | 9.4% / 0.84 |

## Proxies

- `vol_spike`: VIX at least 1.5x its 21-day low: a volatility shock under way
- `bear_rebound`: SPY down over 12 months but up more than 5% over the last month: the momentum-crash setting
- `stock_bond_corr_positive`: 63-day correlation of SPY and IEF daily total returns above zero: bonds stop hedging equities

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

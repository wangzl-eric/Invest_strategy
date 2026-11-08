<!-- research-pack fingerprint: 02ddcf19cf00028d -->
<!-- thesis: f2cb2ee88c8a -->
# Fail test — cond_rv_stress_gate_equity_rp

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-04-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: gated minus ungated net return (what the gate adds) (Newey-West lag 5).

| when it should fail | proxy | days in regime | ann. mean in | ann. mean out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| A V-shaped rebound right after the volatility peak | `bear_rebound` | 191 (4.4%) | -1.9% | 0.2% | -2.1% (-0.56) | **fails there** |
| A policy backstop ends the stress early | `qe_expanding` | 1,622 (37.6%) | 0.6% | -0.2% | 0.8% (0.49) | **holds up there** |
| An inflation-driven sell-off in which volatility never reaches the trigger | `rates_rising` | 575 (13.3%) | 0.0% | 0.1% | -0.1% (-0.16) | **fails there** |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | gated book (net) in | gated book (net) out | ungated book (net) in | ungated book (net) out |
|---|---|---|---|---|
| `bear_rebound` | 28.3% / 3.86 | 2.6% / 0.24 | 30.2% / 3.77 | 2.5% / 0.21 |
| `qe_expanding` | 1.9% / 0.16 | 4.9% / 0.48 | 1.3% / 0.10 | 5.1% / 0.50 |
| `rates_rising` | 4.9% / 0.49 | 3.6% / 0.32 | 4.9% / 0.49 | 3.5% / 0.30 |

## Proxies

- `bear_rebound`: SPY down over 12 months but up more than 5% over the last month: the momentum-crash setting
- `qe_expanding`: Fed balance sheet up more than 2% over 13 weeks: asset purchases under way
- `rates_rising`: 10-year Treasury yield up more than 50bp over 63 trading days

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

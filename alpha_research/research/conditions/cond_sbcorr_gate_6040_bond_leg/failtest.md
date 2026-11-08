<!-- research-pack fingerprint: 51f6f51358917a58 -->
<!-- thesis: 48e59cf8dd9b -->
# Fail test — cond_sbcorr_gate_6040_bond_leg

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-04-27). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: gated minus ungated net return (what the gate adds) (Newey-West lag 5).

| when it should fail | proxy | days in regime | ann. mean in | ann. mean out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| Bonds rally while the correlation is still positive | `rates_falling` | 610 (11.2%) | 1.4% | -0.4% | 1.8% (2.16) | **holds up there (significant)** |
| A crash flips the correlation negative faster than the 126-day window sees | `equity_bear` | 293 (5.4%) | 1.9% | -0.4% | 2.3% (1.88) | **holds up there** |
| Central-bank buying lifts both legs together | `qe_expanding` | 1,927 (35.2%) | -0.1% | -0.3% | 0.1% (0.36) | **holds up there** |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | gated book (net) in | gated book (net) out | ungated book (net) in | ungated book (net) out |
|---|---|---|---|---|
| `rates_falling` | 17.9% / 1.07 | 6.9% / 0.71 | 16.5% / 0.98 | 7.3% / 0.75 |
| `equity_bear` | -13.5% / -0.49 | 9.3% / 1.05 | -15.4% / -0.56 | 9.7% / 1.08 |
| `qe_expanding` | 8.3% / 0.64 | 8.0% / 0.86 | 8.4% / 0.65 | 8.3% / 0.87 |

## Proxies

- `rates_falling`: 10-year Treasury yield down more than 50bp over 63 trading days
- `equity_bear`: SPY more than 20% below its 252-day high
- `qe_expanding`: Fed balance sheet up more than 2% over 13 weeks: asset purchases under way

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

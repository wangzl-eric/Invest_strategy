<!-- research-pack fingerprint: aa4c26696b6e794b -->
<!-- thesis: 420c5adb3afe -->
# Fail test — stock_bond_hmm_regime_idea001

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-04-26). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: daily IC at 21d (Newey-West lag 21).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| An inflation shock flips the correlation faster than a 63–126 day window can see | `rates_rising` | 620 (13.0%) | -0.057 | 0.008 | -0.065 (-1.11) | **fails there** |
| Central-bank buying lifts stocks and bonds together, so leaving bonds gives up their rally | `qe_expanding` | 1,716 (36.0%) | 0.025 | -0.015 | 0.040 (0.65) | **holds up there** |
| A deep equity crash turns the correlation negative again within weeks | `equity_bear` | 293 (6.1%) | 0.264 | -0.018 | 0.282 (1.43) | **holds up there** |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out | long/flat book (net) in | long/flat book (net) out |
|---|---|---|---|---|
| `rates_rising` | -6.4% / -0.89 | -0.9% / -0.12 | -12.9% / -1.18 | 3.4% / 0.35 |
| `qe_expanding` | -2.1% / -0.25 | -1.3% / -0.20 | 1.6% / 0.15 | 1.2% / 0.13 |
| `equity_bear` | 3.5% / 0.26 | -1.9% / -0.29 | -5.4% / -0.35 | 1.8% / 0.19 |

## Proxies

- `rates_rising`: 10-year Treasury yield up more than 50bp over 63 trading days
- `qe_expanding`: Fed balance sheet up more than 2% over 13 weeks: asset purchases under way
- `equity_bear`: SPY more than 20% below its 252-day high

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

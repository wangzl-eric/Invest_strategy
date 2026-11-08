<!-- research-pack fingerprint: 03f605db10c8b613 -->
<!-- thesis: 1c3cdde7e9a6 -->
# Fail test — vol_spike_idea052

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-03-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium**. Primary stream: daily IC at 21d (Newey-West lag 21).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| The spike opens a long bear market rather than a forced-flow overshoot (2008) | `equity_bear` | 293 (5.8%) | 0.123 | 0.073 | 0.050 (0.06) | **holds up there** |
| Policy backstops and dip-buying close the overshoot before the signal can earn it | `qe_expanding` | 1,788 (35.3%) | 0.057 | 0.087 | -0.030 (-0.19) | **weaker there** |
| The spike reprices genuine credit stress rather than forced selling | — | — | — | — | — | not measured: the lake's credit-spread history starts in 2023 |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out | long/flat book (net) in | long/flat book (net) out |
|---|---|---|---|---|
| `equity_bear` | -62.6% / -1.30 | 5.5% / 0.33 | -48.9% / -1.06 | 8.0% / 0.59 |
| `qe_expanding` | 0.8% / 0.03 | 2.3% / 0.13 | 5.0% / 0.23 | 4.8% / 0.34 |

## Proxies

- `equity_bear`: SPY more than 20% below its 252-day high
- `qe_expanding`: Fed balance sheet up more than 2% over 13 weeks: asset purchases under way

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

<!-- research-pack fingerprint: 52979ab01f905f0b -->
<!-- thesis: a5c84d9f220c -->
# Fail test — dollar_trend_idea051

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-03-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Risk premium and mispricing**. Primary stream: daily IC at 21d (Newey-West lag 21).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| The dollar falls on US-specific bad news while global risk assets fall with it | `equity_bear` | 293 (6.2%) | -0.187 | -0.028 | -0.159 (-0.22) | **fails there** |
| The dollar's move reflects Fed hikes rather than global funding | `hiking_cycle` | 360 (7.6%) | -0.212 | -0.024 | -0.188 (-0.88) | **fails there** |
| Borrowers shift to local-currency debt and the funding channel weakens | — | — | — | — | — | not measured: no currency composition of non-US debt in the lake |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out | long/flat book (net) in | long/flat book (net) out |
|---|---|---|---|---|
| `equity_bear` | 35.7% / 1.00 | 2.2% / 0.16 | 7.2% / 0.91 | 4.3% / 0.51 |
| `hiking_cycle` | 0.3% / 0.02 | 4.6% / 0.29 | 0.5% / 0.05 | 4.9% / 0.58 |

## Proxies

- `equity_bear`: SPY more than 20% below its 252-day high
- `hiking_cycle`: Fed funds rate up more than 75bp over 126 trading days

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

<!-- research-pack fingerprint: 864fd67db94664f4 -->
<!-- thesis: b4be10be7a2b -->
# Fail test — policy_path_zq_idea050

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-04-29). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Mispricing**. Primary stream: daily IC at 63d (Newey-West lag 63).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| A hiking cycle, when part of a priced hike is risk premium rather than expectation | `hiking_cycle` | 269 (7.3%) | 0.213 | 0.057 | 0.155 (0.18) | **holds up there** |
| The zero bound, when the strip cannot price cuts | `zero_rates` | 1,899 (51.5%) | 0.057 | 0.081 | -0.024 (-0.11) | **weaker there** |
| An inflation regime in which the Fed moves faster than its smoothed history | `high_inflation` | 544 (14.8%) | 0.833 | -0.064 | 0.897 (1.44) | **holds up there** |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out | long/flat book (net) in | long/flat book (net) out |
|---|---|---|---|---|
| `hiking_cycle` | -13.8% / -1.12 | -0.2% / -0.02 | -10.4% / -1.85 | 1.2% / 0.20 |
| `zero_rates` | -3.2% / -0.35 | 0.9% / 0.09 | 0.4% / 0.10 | 0.3% / 0.04 |
| `high_inflation` | 1.6% / 0.15 | -1.6% / -0.18 | -3.3% / -0.86 | 1.0% / 0.16 |

## Proxies

- `hiking_cycle`: Fed funds rate up more than 75bp over 126 trading days
- `zero_rates`: Fed funds rate below 0.25%: the zero lower bound
- `high_inflation`: CPI inflation above 4% year on year (as published)

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

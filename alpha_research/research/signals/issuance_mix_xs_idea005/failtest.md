<!-- research-pack fingerprint: cb74a01f0ee8e8b4 -->
<!-- thesis: 59a738a3fb47 -->
# Fail test — issuance_mix_xs_idea005

Does the signal fail where its thesis says it should? Each condition below is split by its regime proxy, built only from data available on each day, over the recorded run (research clock 2025-03-25). A diagnostic for the adversarial review (DX16): it re-runs nothing, adds no trial and changes no verdict.

What it earns: **Mispricing**. Primary stream: daily rank IC at 63d (Newey-West lag 63).

| when it should fail | proxy | days in regime | mean IC in | mean IC out | in − out (NW t) | reading |
|---|---|---|---|---|---|---|
| The central bank resumes purchases and absorbs the supply | `qe_expanding` | 1,883 (36.1%) | -0.103 | -0.056 | -0.047 (-0.52) | **fails there** |
| A large level move in rates swamps relative-supply effects | `rates_rising` | 638 (12.2%) | -0.175 | -0.059 | -0.116 (-1.26) | **fails there** |
| Mandated buyers change how much duration they absorb (a liability or regulatory change) | — | — | — | — | — | not measured: no insurer or pension demand series in the lake |

## Books in and out of each regime

Annualized net return / Sharpe.

| proxy | signal book (net) in | signal book (net) out |
|---|---|---|
| `qe_expanding` | -2.2% / -0.51 | 0.1% / 0.03 |
| `rates_rising` | 3.0% / 0.67 | -1.2% / -0.29 |

## Proxies

- `qe_expanding`: Fed balance sheet up more than 2% over 13 weeks: asset purchases under way
- `rates_rising`: 10-year Treasury yield up more than 50bp over 63 trading days

Readings: *fails there* — the primary stream is no better than zero in the regime and below the rest of the sample; *weaker there* — lower but still positive; *holds up there* — the predicted failure does not show; *too few days* — under 60 regime days. *(significant)*: |NW t| ≥ 1.96 on the in − out difference. Thresholds are fixed in `alpha_research/signals/regimes.py`.

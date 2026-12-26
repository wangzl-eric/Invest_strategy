# 2026-10-25: created by Claude — results of the pre-registered IDEA-047 gate tests (specs committed in dfc4e84).

# IDEA-047 — VIX/VIX3M inversion as a gate on equity risk parity: FAIL (with its comparator)

Both pre-registered conditional tests **FAIL** the primary metric. Y = risk parity over
SPY/EFA/EEM/EWJ/IWM (as in `cond_trend_gate_equity_rp`); the gate is read at the
month-end rebalance only and sends the whole book to cash for the next month (5 of 209 month-ends for the VIX gate). IBKR Tiered + 5 bps; vol-matched comparison; family `equity_risk_parity` (3 specs).

| | Gate rule | Window | Off days | Δ crisis-month mean (vol-matched) | t | BH p | Verdict |
|---|---|---|---|---|---|---|---|
| X = VIX/VIX3M | ratio > 1.10 → cash | 2008-01 → 2025-04 | ~2% | +0.27% | 0.48 | 0.475 | **FAIL** |
| comparator (VERDICT-002) | SPY RV21 > expanding 97.5th pct → cash | 2008-03 → 2025-04 | ~2% | +0.11% | 0.40 | 0.348 | **FAIL** |

| (vol-matched) | Sharpe | Max DD | crisis-month mean |
|---|---|---|---|
| ungated, VIX window | 0.19 | −24.5% | −3.83% |
| **VIX/VIX3M gated** | **0.28** | **−18.5%** | −3.56% |
| ungated, RV window | 0.22 | −26.6% | −4.21% |
| RV-stress gated | 0.24 | −27.6% | −4.10% |

## Reading

- **The pre-registered test fails**: 21 crisis months in 14 episodes is a small sample, and a gate
  that is off at 5 of 209 month-ends moves few of them.
- **Correction, 2026-12-23 (G280).** The next point is withdrawn. The gate's average gain over the 21 crisis months comes from two of
  them, October 2008 (+5.2%) and March 2020 (+9.8%). In the other 19 the gate was open and both books
  held the same funds. The −0.50% a month there is only the comparison: the plain book is scaled down to 0.877 to match
  volatility, so it loses less in a falling month. The gate was also read only at month-end, so this test says nothing for or against a daily gate.
- **(Withdrawn) Directionally, the term structure beats trailing realised vol on every number** (drawdown −18.5%
  vs −27.6%, Sharpe 0.28 vs 0.24, crisis months −3.56% vs −4.10%) — the opposite of VERDICT-002's
  finding. But the Sharpe and drawdown gaps were not the primary metric and are not tested, and the
  1.10 threshold was taken from the VIX study, whose sample overlaps this window (in-sample bias in
  X's favour, stated in the spec before running).
- Status of IDEA-047: kept as a `conditioner` card with this evidence; not a validated gate. A
  meaningful retest needs an out-of-sample threshold (e.g. a level fixed on 2008–2015 and tested on
  2016–2025) or a continuous version (scale exposure by the ratio) — each a new trial in the family.

Reports: `data/signal_runs/cond_vix_term_gate_equity_rp/75f68e9a2edb…/verdict.md`,
`data/signal_runs/cond_rv_stress_gate_equity_rp/c761ce2f5f43…/verdict.md`.

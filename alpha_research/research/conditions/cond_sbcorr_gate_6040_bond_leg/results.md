<!-- 2026-10-27: created by Claude (TRACK-C) — result of the pre-registered IDEA-001 hedging test (spec committed in a925d0b). -->
# IDEA-001 — stock-bond correlation as a gate on the 60/40 bond leg: FAIL

Y = static 60/40 SPY/IEF, monthly; the IEF leg goes to cash (SGOV/BIL) when the trailing 126-day
SPY–TLT correlation $\rho > 0$. IBKR Tiered + 5 bps; vol-matched; family `balanced_6040`,
n_trials 12. Spec `a03fd002a0e9`, window 2003-08 → 2025-04 (research clock 2025-04-27).

| Check | Value | Threshold | Result |
|---|---|---|---|
| Δ crisis-month mean (vol-matched) | +0.15% (−4.28% vs −4.42%) | > 0 | pass |
| paired t / raw one-sided p | 1.55 / 0.067 | — | — |
| BH-adjusted p (family padded to 12) | 0.80 | ≤ 0.067 | **fail** |

| (vol-matched) | Sharpe | CAGR | Max DD |
|---|---|---|---|
| ungated 60/40 | 0.62 | 8.0% | −31.3% |
| gated | 0.61 | 7.8% | −31.5% |

## Reading

- **Right sign, no evidence.** The gate helps in crisis months on average, but the effect is about
  one episode: September 2022, −5.8% gated vs −7.4% ungated. April 2022 came before the 126-day
  $\rho$ turned positive, so the gate missed the first leg of the 2022 selloff. 2008–09 had $\rho < 0$
  and the gate rightly kept the bonds.
- 27 crisis months in 19 episodes; the bond leg was out about 9% of the time (mean gate 0.91).
  Sharpe and max drawdown are unchanged; the Sharpe-difference test is t −0.73.
- The raw p (0.067) would have sat at the threshold for a single trial. The 12 declared variants
  are what make it a FAIL — as they should: the 2022 effect was known before the run (VIX study),
  and the estimator choice used the HMM diagnostic.

## Status

IDEA-001 is re-roled `conditioner`: it fails as alpha (both quick screens, 2026-10-26) and as a
standalone gate here, but the hedge-failure mechanism shows up with the expected sign in the one
positive-correlation crisis. Kept as a research input for the Phase 5 allocator (WP-5.1), where it
can be judged with the other crisis-insurance streams. A faster regime read is a new trial, not a
re-run of this spec.

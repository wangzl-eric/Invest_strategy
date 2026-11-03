# 2026-10-28: created by Claude (Track C session) — pre-registration of the Track C quick screens, committed before any run.

# Track C — Treasury duration: quick-screen pre-registration

**Written and committed before any screen was run.** Track C is the second ETF track of
EXECUTION_PLAN v2 §4: trades SHY/IEI/IEF/TLT/ZROZ/TIP/BIL (core pool, signed off in #53/#61),
inputs FRED curve (PIT), ZQ/SR3-implied path, ZN trend, carry + roll-down; benchmark IEF.

## What is screened, and what is not

| # | Spec | Card | Scope | Horizon / rebalance | Run? |
|---|---|---|---|---|---|
| 1 | `duration_carry_ts_idea049` — carry + roll-down per unit duration | [IDEA-049](../../../../knowledge/reports/IDEAS.md#idea-049) | time series | 63 / 21 | yes |
| 2 | `duration_carry_xs_idea049` — same score, ranked across the buckets | IDEA-049 | cross-section | 21 / 21 | yes |
| 3 | T10Y2Y 252-day z-score (the March 2026 `yield_curve` proposal) | IDEA-049 | time series | — | no: the slope is the 10y bucket's carry with less information; counted |
| 4 | `policy_path_zq_idea050` — minus the ZQ 12-month priced change | [IDEA-050](../../../../knowledge/reports/IDEAS.md#idea-050) | time series | 63 / 21 | yes |
| 5 | DGS2 − DFF as the priced path (live-feasible proxy) | IDEA-050 | time series | — | no: run only as the live proxy if spec 4 passes; counted |

- **`n_trials = 5` on every spec**: the whole rates_curve plan, including the two specs not run.
  The ledger pads the family to that floor, so BH is never computed over fewer than five trials.
  With five trials a lone pass needs a raw one-sided p of about 0.067/5 ≈ 0.013 (t ≈ 2.2).
- **Family `rates_curve`** for both cards (predicted co-movement: other curve/duration streams,
  not commodity carry). The ledger has no earlier rates_curve rows.
- **ZN trend is not screened.** Treasury trend is the duration slice of Track A's trend family
  (IDEA-037, `tsmom_12_1_track_a`, `ewmac_multi_track_a`, `breakout_multi_track_a`, all FAIL vs
  drift, with SHY/IEF/TLT/TIP in the universe). A ZN-only re-run would be a near-duplicate trial
  of a failed ts_momentum family, not a Track C mechanism.
- **TIP and BIL are not in the target universe.** TIP needs a real curve (DFII5/10 are not in the
  lake); BIL is the cash leg (carry per unit duration is undefined at zero duration).

## Fixed choices (from the mechanism or the source, not from data)

- Curve: FRED DTB3 (0.25y), DGS2, DGS5, DGS10, DGS30, by availability date, forward-filled at most
  5 sessions; a row with any knot missing is NaN. Linear interpolation in maturity, flat beyond
  the end knots. DTB3 is a discount-basis yield; the few-bp basis to bond-equivalent is ignored.
- ETF `[maturity, duration]` (long-run iShares fact-sheet values, held constant): SHY [1.9, 1.9],
  IEI [4.6, 4.3], IEF [8.3, 7.3], TLT [25.5, 16.8], ZROZ [27.0, 26.5]. A constant duration is wrong
  by a few years for TLT across yield regimes; this blurs the cross-section, not the sign.
- Carry + roll-down `= (y(M) − y(3m)) + D·(y(M) − y(M−1))`, divided by D (Koijen et al. 2018,
  price-return form). Funding at the 3m bill, as the screen's excess returns use DTB3.
- Policy path: the ZQ `slope` feature (WP-1.3b, signed off WARN) — annualised log change of the
  IMM price from the front to the furthest active month within 365 days; the score is `−slope`
  (priced cuts positive). Sign from Cieslak (2018).
- Windows: carry specs from 2003-01-01 (IEI, ZROZ enter at inception); policy path from
  2010-06-01 (ZQ chain start). Research clock = today − 18 months (2025-04-28); the embargo
  window is never loaded.

## Decision rule (the screen's, unchanged)

PASS = BH-adjusted one-sided p at the primary horizon ≤ 0.067 **and** beats equal-weight,
inverse-vol and 12-1 momentum (higher primary IC and positive spanning α) **and** IC half-life ≥
21 days. Anything else is FAIL, recorded on the card and in the ledger, and that line stops — no
re-run of a tweaked spec. A PASS goes to `/adversarial-review`; nothing here is a backtest or a
promotion.

## What will be read, whatever the verdict

1. Timing or drift: primary IC against the equal-weight baseline's IC and against the rank IC
   (drift removed). Treasuries had positive excess returns for most of 2003–2020, so an
   always-long score earns IC from drift alone.
2. The 2021 break (VIX study; IDEA-001): IC before and after 2021-01-01, from the daily IC series.
   Descriptive only — it cannot change the verdict.
3. Spanning α vs the baselines, and fold stability.

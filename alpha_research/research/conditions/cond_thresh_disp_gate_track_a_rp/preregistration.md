<!-- 2026-11-05: created by Claude (SCREEN-036) — pre-registration, committed BEFORE the first run. -->

# cond_thresh_disp_gate_track_a_rp — pre-registration

**Idea:** [IDEA-036](../../../../knowledge/reports/IDEAS.md#idea-036) *threshold-proximity-dispersion*
· card family `flow_positioning` · tier `novel` · Notion work item SCREEN-036.

## Why a conditional screen

The card claims a **second-moment** effect: when a panel's trend triggers sit at similar distances
(low cross-sectional dispersion of distance-to-trigger), a common shock fires same-direction trend
flow everywhere at once and is amplified. Its own *To test later* names forward realised vol and
absolute range as the outcomes. The mechanism gives no sign for returns, so the alpha quick screen
(return IC) cannot test it. The owner chose (2026-11-05) to test the tradable form instead: does
de-risking a diversified long-only book in the synchronised state improve its risk-adjusted
return at matched vol?

## Design (fixed)

- **Y (base book):** the Track A risk-parity core, exactly as in
  `strategies/track_a_trend_overlay_2026-10-24/` — 18 ETFs in five classes, per-asset inverse-vol
  (63d), equal risk per class, 10% vol target on the 252d covariance, gross ≤ 1, per-asset cap
  0.25, long-only, monthly rebalance, idle budget to SGOV/BIL; IBKR tiered costs + 5 bp slippage.
  Ledger family **`multi_asset_risk_parity`** (new; this is its first row).
- **X (conditioner):** `threshold_dispersion` (`alpha_research/signals/library/positioning.py`) on
  the same 18 ETFs.
  - Trigger for speed N = the midpoint of the trailing N-day high-low range: the level where
    Carver's breakout forecast flips sign. Speeds N = 20/40/80/160/320, the published speeds of
    `breakout_multi`, so nothing is chosen on this data.
  - Distance = |p − mid_N| / (σ_d · p · √N): the move that flips the N-day trigger, in N-day vol
    units, so speeds share one scale. σ_d = EWMA std of daily total returns, span 36 (Carver's
    default vol span). Per ETF, the equal-weight mean over the five speeds.
  - State = cross-sectional std of the distances (at least 12 ETFs live), then its **expanding**
    percentile rank, 252-session minimum. No future data enters.
- **Rule:** percentile < 0.20 → gate 0.5 on every risky weight (broadcast); otherwise 1. Applied on
  the book's monthly rebalance rows; the removed weight goes to SGOV/BIL. Gross can only fall.
  - 0.20 (bottom quintile): the card's state is an extreme ("everything near its threshold at
    once"); a quintile is the conventional tail cut. Not tuned.
  - 0.5, not 0: the mechanism predicts amplified moves, not a negative mean, so the response is
    de-risking. Halving exposure holds risk roughly constant if the state doubles realised vol.
    A convention, not fitted.
- **Primary metric:** `sharpe`. The Newey-West t of the daily difference of vol-matched excess
  returns (gated minus ungated; the riskier book is de-levered into cash). One-sided.
- **PASS:** BH-adjusted p ≤ 0.067 (`quick_screen.bh_adjusted_p_max`, D10) **and** a positive delta.
  Max drawdown and worst 10% of 60/40 months are reported raw and vol-matched. They do not gate.
- **Window:** the first monthly rebalance where the book holds all 18 ETFs and the gate is defined
  (CPER trades from late 2011, so about 2012-12), up to `--clock 2025-03-25` (the DX2 exploratory
  cutoff, earlier than the CLI default of today minus 18 months).
- **Run once**, with `--writeback`: a PROVISIONAL `*screen:*` line on IDEA-036. Card status stays.

## Known caveats (written before the run)

- About 12 years, monthly gating, ~20% of months gated. Low power: a true but small effect will
  likely FAIL.
- The bottom-quintile threshold is an expanding percentile. Early in the sample it rests on short
  history.
- Dispersion of *unsigned* distance is low both when every market is near its trigger and when every
  market is equally far. The card asserts the first reading. This spec does not separate the two
  (see trial 2).

## n_trials = 10 (every variant considered, run or not)

| # | Variant | Run? |
|---|---|---|
| 1 | This spec (unsigned distance, N-day vol units, 5 speeds, bottom quintile, gate 0.5) | **RUN** |
| 2 | Signed-distance dispersion (aligned trend *direction* and proximity together) | no |
| 3 | Distance in daily-vol units (ATR-style, as the card wrote it), speeds averaged | no |
| 4 | Single 100-day speed (the card's 20/50/100 example) | no |
| 5 | Gate 0 (flat) instead of 0.5 in the synchronised state | no |
| 6 | Continuous gate = the percentile itself (scale rule) | no |
| 7 | Bottom decile instead of quintile | no |
| 8 | Primary metric `crisis_month_mean` instead of `sharpe` (owner fixed Sharpe) | no |
| 9 | Base = the WP-5.1 trend-gated RP book instead of the plain core | no |
| 10 | Alpha reading: fade synchronised trigger-crossing flow over 5 days (needs a new card) | no |

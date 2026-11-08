<!-- 2026-11-07: created by Claude (research autopilot, SCREEN-048) — pre-registration, committed BEFORE the first run (DX13: runs after the 24-hour veto window). -->

# cond_vol_blend_track_a_rp — pre-registration

**Idea:** [IDEA-048](../../../../knowledge/reports/IDEAS.md#idea-048) *vol-memory-has-two-speeds*
· card family `process` (role `risk`) · tier `novel` · Notion work item SCREEN-048.
Ledger family of the row: **`multi_asset_risk_parity`** (Y's family), next to SCREEN-036.

## Why a conditional screen

The card predicts a risk quantity: volatility decays at two speeds, so a book sized on one window
is mis-sized after spikes and in long calm or stressed regimes. It makes no claim about return
direction, so the return-IC quick screen cannot test it (autopilot rule: a card that predicts vol
uses `signals condition`). Its own *To test later* names the test: replace the single-span vol
scaler with a two-component one in a vol-sized sleeve, and require the gain to survive the screen,
"since a better vol estimate often only changes turnover".

## Design (fixed)

- **Y (base book):** the Track A risk-parity core, identical to SCREEN-036
  (`cond_thresh_disp_gate_track_a_rp`): 18 ETFs in five classes, per-asset inverse 63-day vol,
  equal risk per class, 10% vol target on the 252-day covariance, gross ≤ 1, per-asset cap 0.25,
  long-only, monthly rebalance, idle budget to SGOV/BIL, IBKR tiered costs + 5 bp slippage.
- **X (conditioner):** `vol_blend_ratio` (`alpha_research/signals/library/vol_memory.py`), per ETF:
  $$x_{i,t} = \frac{\sigma^{63}_{i,t}}{\sigma^{\text{blend}}_{i,t}}, \qquad
  \sigma^{\text{blend}} = 0.7\,\sigma^{\text{EWMA}(35)} + 0.3\,\overline{\sigma^{\text{EWMA}(35)}}_{2520}$$
  $\sigma^{63}$ is the book's own sizing vol (63-day realised, log returns, annualised). The blend
  is Carver's published "mixed vol": 70% an EWMA estimate with span 35 plus 30% that estimate's
  trailing 10-year mean (expanding until 10 years exist, 252-session minimum). All causal.
- **Rule:** `scale`, floor 0, cap 2 → gate $g = \min(x, 2)/2$ on each risky weight, applied on the
  monthly rebalance rows. Since inverse-vol weights scale as $1/\sigma^{63}$, multiplying by
  $\sigma^{63}/\sigma^{\text{blend}}$ re-sizes each position as if it had used the blended vol.
  The constant $1/2$ (needed because the gate is capped at 1) is removed by the vol match.
  Ratios above 2 are capped (rare: the gate reaches 1 on some days for 10 of 18 ETFs).
  - This is an approximation: the book's covariance-based vol target and class budgets are left
    as they are; only the per-asset vol input changes. Stated before the run.
- **Primary metric:** `sharpe` — Newey-West t of the daily difference of vol-matched excess returns
  (re-sized minus plain; the riskier book is de-levered into cash). One-sided.
- **PASS:** BH-adjusted p ≤ 0.067 (`quick_screen.bh_adjusted_p_max`, D10) **and** a positive delta.
  Max drawdown and the worst 10% of 60/40 months are reported (and turnover, where the evaluator reports it). They do not gate.
- **Window:** the gate is live from 2013-01-08 (CPER history + 252 sessions), so the sample is
  about 2013-01 → `--clock 2025-03-25` (DX2 exploratory cutoff, passed explicitly).
- **Run once**, with `--writeback` (a PROVISIONAL `*screen:*` line on IDEA-048; status untouched).

## Why these parameters (no fitting)

- 70/30, span 35 and a 10-year slow window are Carver's defaults (*Advanced Futures Trading
  Strategies*, 2023; pysystemtrade `mixed_vol_calc`), chosen by a practitioner on other data.
- The card's own two-component fit (weights 0.27/0.73, half-lives 17 and 270 sessions) was **not**
  used: it was fitted on log VIX 1990–2025, which runs past the 2025-03-25 cutoff, and on implied
  rather than realised vol. Using it would be both in-sample and post-cutoff.
- 63 days is the book's existing window, so the comparison changes one thing only.

## n_trials = 4 (every variant considered)

1. **This spec** — Carver blend on the Track A risk-parity core (run).
2. The same blend on the five-ETF equity risk-parity book (considered, not run: the multi-asset
   book is where vol regimes differ most across sleeves).
3. The study's fitted two-component weights (rejected above; not run).
4. The blend as the vol scaler inside the Track A TSMOM signal (the card's other *To test later*
   item; not run — TSMOM is a conditioner after SCREEN-037, not a sized book).

## Known caveats (written before the run)

- About 12 years and monthly rebalancing; the effect, if any, is a sizing refinement on a book that
  is already diversified. Low power: a true but small gain will likely FAIL.
- The blend reacts faster than a 63-day window to spikes, so most of any difference may sit in a
  handful of stress episodes (2015, 2018, 2020, 2022). The verdict will count episodes.
- If the main effect is lower turnover rather than better risk-adjusted return, the Sharpe test
  will show little; that would be recorded as a FAIL with a turnover note, not re-run.

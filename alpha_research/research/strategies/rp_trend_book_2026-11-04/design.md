# 2026-12-13: G126 — "an ETF without history does not dilute its class" (section 2) was not what the code did: a new ETF stopped the whole book's rebalance until it had 126 returns. Dates and repair in results.md.
# 2026-11-04: created by Claude (WP-5.1, session wp-5-1-allocator) — design note written BEFORE any code or run.

# WP-5.1 — portfolio allocator and the first paper-candidate book: design

**Why now.** The owner pulled WP-5.1 forward on 2026-11-04 (DX9). About 15 single-signal screens have
failed as standalone alpha. The only things that passed are crisis-protection conditioners: the trend
overlay on a risk-parity core (IDEA-037, [results](../track_a_trend_overlay_2026-10-24/results.md)) and
the trend gate on equity risk parity ([results](../../conditions/cond_trend_gate_equity_rp/results.md)).
IDEA-001 (stock–bond correlation) failed both as alpha and as a bond-leg gate (BH p 0.80).

## 1. Allocator — `alpha_research/portfolio/allocator.py`

A generic allocator over **sleeves**. A sleeve is a frame of unshifted per-unit instrument targets
(today: an asset-class book; later: a pool strategy's weights). On each rebalance date *t*, using
data ≤ *t* only:

1. **Sleeve returns**: each sleeve's unit return from its own held weights (close-to-close, weights
   lagged one bar).
2. **Ledoit-Wolf covariance** of the sleeve returns over a trailing window (`risk.ledoit_wolf_cov`).
3. **ERC budgets** across live sleeves with a **cap on each sleeve's risk contribution**
   (`risk_limits.max_risk_contribution` = 0.40). The cap is enforced by iterating: clip, then
   re-spread the excess over the uncapped sleeves.
4. **Netting**: instrument weights = Σ budget × sleeve weights (sleeves sharing an ETF net out).
5. **Vol target** (`objective.target_portfolio_vol` = 0.10) on the Ledoit-Wolf instrument covariance,
   capped at **gross ≤ `risk_limits.max_gross_leverage`** (1.5).
6. **Conditioner** (optional, per instrument): multiplies the netted weights. The gated-out weight
   goes to cash (see Q2).
7. **Drawdown tiers** (`risk_limits.drawdown_tiers`: −10% halve gross, −20% flatten and review). The
   tiers are measured on the book's own simulated NAV up to *t* (see Q4).
8. Idle budget goes to SGOV/BIL (`costs.cash_instruments`). Leverage is financed at rf + 1.5%
   (`costs.financing_spread`).

**Integer sizing.** No new sizing code. The review's native replay already turns target weights into
whole shares with `sizing.ShareSizer` and the no-trade band. The band width is still missing from
`factory_config` (`execution.no_trade_band_weight`), so the provisional 0.01 in `review/replay.py`
applies and is reported as `band_source = provisional_default`. **That is the only limit not set by
the owner.**

**Artifacts** written into the review's run folder:

- `allocator.json`: sleeve budgets, risk contributions, the gross multiplier and drawdown-tier events
  over time.
- `correlation_matrix.json`: sleeve × sleeve correlations, plus each sleeve vs the 60/40, full sample
  and in the worst decile of 60/40 months.
- `benchmark_6040.json`: SPY/IEF 60/40, rebalanced monthly and de-levered into cash to the book's
  realised vol, run through the same native replay at design and first-live capital. It reports
  Sharpe, CAGR, vol, max drawdown, worst-decile-month means and a paired test.

The ex-post vol match (*k*) is the one the two pre-registered tests used. Next to it, an ex-ante
version (trailing 252-day vol target, gross ≤ 1) is reported, because that one could actually be
traded.

## 2. The book — `rp_trend_book_v1` (recommended defaults, to be confirmed)

| Item | Recommended | Why |
|---|---|---|
| Sleeves | 5 asset classes: equity SPY IWM EFA EEM EWJ · rates SHY IEF TLT · inflation TIP · credit LQD HYG EMB · commodity GLD SLV USO CPER DBA GSG | The 18 ETFs both trend tests ran on. Changing the universe would change what was tested. |
| Within a sleeve | inverse 63d vol, equal risk per live ETF, per-ETF cap 0.25 | Same as the overlay study. An ETF without history does not dilute its class. |
| Across sleeves | ERC on a 252d Ledoit-Wolf sleeve covariance, risk contribution ≤ 0.40 | The WP-5.1 spec. It replaces the overlay study's equal class budget and plain sample covariance. |
| Trend gate | `clip(ew_z(ewmac_multi, breakout_multi), 0, 2)/2` per ETF on **every** sleeve, applied **after** leverage, gated-out weight to cash | IDEA-037 exactly as tested. Re-levering after the gate would undo it (Q2). |
| Leverage | primary gross ≤ 1.5; gross ≤ 1.0 is a declared variant | The plan's limit. The Notion note asks for a gross-1.5 core variant up front. |
| Rebalance | monthly targets, drawdown tiers checked daily | As tested. `execution.rebalance_check: daily`. |
| Window | first date every sleeve is live (~2007) → **2025-03-25** | Embargo. The manifest sets `backtest_end` so the review's 18-month embargo lands on that date. |
| Costs / fills | IBKR Tiered + 5 bps, t+1 open (MOO), cash at DTB3 | factory_config. |
| IDEA-001 | not in v1 | It failed its pre-registered gate test. A rates-sleeve gate would be a new trial. |

**Expected shape (from the two tests, not a promise).** The ungated core ran 4.1% vol at gross 1.0,
so it would run about 6% at gross 1.5. The trend gate holds about 40% of that risk on average, so the
book's realised vol will likely be **~2.5–4%, well below the 10% target**. A bond-heavy ETF risk
parity cannot reach 10% at gross ≤ 1.5 without futures (Phase 6). Expected Sharpe is about 0.3–0.37.
Both tests read the trend gate as **insurance, not return**. *Note, 2026-12-24:* on the equity book the crisis gain
is about zero at equal beta, so read the gate as less stock exposure in downtrends.

## 3. Formal review

- Runner `alpha_research/backtests/runners/allocator_book.py:build_weights` (weights contract,
  unshifted) and manifest `alpha_research/research/pool/rp_trend_book_v1/manifest.yaml`, track
  `etf_rotation`, evidence `novel`, `idea_ids: [IDEA-037]`.
- **Honest `n_trials` = 10**:
  - book specs: primary and the gross-1.0 variant (2);
  - ts_momentum family in the signal ledger: tsmom_12_1, ewmac_multi, breakout_multi (3);
  - equity_risk_parity conditional family: trend, VIX-term and RV-stress gates (3);
  - the Track A overlay study (1);
  - the ERC / Ledoit-Wolf re-specification of the core (1).
- **The standard candidate→paper gates will most likely fail** (DSR ≥ 0.95 novel, PSR ≥ 0.90). The
  standalone-Sharpe kill at 0.3 is borderline. Those gates test for alpha, and this book is
  insurance. Gates are owner-only, so nothing is changed. A short `preregistration.md` would fix the
  **portfolio criteria** before the run. They are reported, not gating:
  - (P1) the worst-decile 60/40 month mean is above the vol-matched 60/40's;
  - (P2) Sharpe ≥ vol-matched 60/40 − 0.10;
  - (P3) max drawdown ≤ vol-matched 60/40's.
- The review registers the book in the pool as `candidate`. Promotion to paper stays with the owner.

## 4. Open questions for the owner (batched)

1. **Sleeves / universe**: the 18 tested ETFs in 5 asset classes (rec.) · all 28 core ETFs · two
   strategy sleeves (the tested multi-asset core and the gated equity book).
2. **Gate scope and placement**: gate on every sleeve, after leverage (rec.) · equity sleeve only ·
   gate, then re-lever to the target (untested; it turns into a trend-tilted RP at constant gross).
3. **Leverage**: primary 1.5 with a 1.0 variant (rec.) · primary 1.0 with a 1.5 variant · 1.5 only.
4. **Drawdown tiers in the backtest**:
   - (rec.) −10% halves gross until the drawdown is back above −5%; −20% goes flat for 21 trading
     days, then re-enters at half gross with the high-water mark reset;
   - model the −10% tier only, and treat −20% as a stop that is reported;
   - ops only: report the hypothetical triggers.
5. **Review route**: pool strategy with the standard gates plus the pre-registered portfolio criteria
   P1–P3, reported (rec.) · an allocator study only, with no pool entry.
6. **n_trials = 10** as broken down above (rec.), or another count.
7. **Rebalance**: monthly with daily tier checks (rec.) · weekly · monthly only.
8. **IDEA-001**: left out of v1 (rec.) · a declared variant on the rates sleeve (+1 trial).

## 5. Owner answers (2026-11-04, in session)

The owner accepted every recommended option:

1. 18 tested ETFs in 5 asset classes.
2. Trend gate on every sleeve, applied after leverage.
3. Gross 1.5 as the primary, gross 1.0 as a declared variant.
4. Both drawdown tiers, with the re-entry rules above. Full gross returns after 21 trading days at
   half unless the −10% tier is hit again from the reset mark.
5. Pool strategy with the standard gates, plus P1–P3 reported.
6. n_trials = 10.
7. Monthly targets with daily drawdown checks.
8. IDEA-001 left out of v1.

The criteria are pre-registered in [`preregistration.md`](preregistration.md).

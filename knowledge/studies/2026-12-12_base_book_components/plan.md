<!-- 2026-12-12: created by researcher base-book-components (lead goal G120). Committed BEFORE any variant was run. -->
# Plan: base-book components, on and off (G120)

**State when this was written.** Read so far: the lead's notes on March 2020 and on VIX inversions, the recorded
run `d8cba4eb` (2026-11-04), and one reproduction of that run (daily net returns equal to 1e-16). No other variant
had been computed. Nothing below changes after the results are read; a later addition is marked post hoc.

**Kind.** Exploration. No review run, no pool entry, no ledger row, no gate. All data to 2025-09-30, March 2020 and
2022 included, count as discovery data. Only data after 2025-09-30 and live paper results can confirm a choice.

## 1. The book that stays fixed

Both books in the repo share one core, and it is the core here:

- Five asset-class sleeves: equity SPY IWM EFA EEM EWJ · rates SHY IEF TLT · inflation-linked TIP · credit LQD HYG EMB ·
  commodity GLD SLV USO CPER DBA GSG. Inside a sleeve $w_i \propto 1/\sigma_i$ (63 sessions).
- Equal risk contribution across the five on a Ledoit-Wolf covariance (252 sessions), each sleeve at most 40% of risk,
  each ETF at most 25%, gross at most 1.5. Idle money in SGOV (BIL before).
- Monthly decision at the last close, filled at the next open. IBKR Tiered commissions at USD 100,000 plus 5 bps
  slippage. Cash earns DTB3 / 252. Vectorized review engine (`review.engine.run_weights_backtest`).

`base_book_v1` (PR 272) also adds a trend sleeve and a duration-carry sleeve. They are **not** switches in the goal and
are **left out**: with them, one of the 16 would be `base_book_v1` itself, which DX126 holds back until its written
prior reaches 0.20. This study says nothing about those two sleeves.

## 2. The four switches

| switch | ON | OFF | from |
|---|---|---|---|
| **T** trend gate | each ETF's target times $\operatorname{clip}(z,0,2)/2$, $z$ = the recorded blend of `ewmac_multi` and `breakout_multi`; the cut weight goes to cash | no gate | `allocator_book.py`, as recorded |
| **V** target-volatility sizing | book scaled to 2.1% ex-ante volatility (gross still at most 1.5) | recorded sizing: 10% target, gross 1.5 (gross usually binds) | `base_book.py`, manifest `vol_target: 0.021` |
| **D** drawdown tiers | halve at -10%, flat at -20%, the owner's re-entry rules, checked daily | none | factory tiers, read only |
| **S** stress gate | LQD, HYG, EMB, TIP to cash while the VIX curve is inverted (rule below) | no gate | new |

Code of a variant: the letters that are on, `none` for the plain book. `TD` is the recorded `rp_trend_book_v1`.
2^4 = 16 variants; no pair is impossible. Two variants may turn out to be the same curve (tiers that never fire);
they stay in the table and in the count, and are marked.

**The stress-gate rule, fixed now.**
- Inputs: FRED VIXCLS and VXVCLS, point-in-time table of the repo (a close is usable one calendar day later).
- ON when VIX closed above VIX3M on each of the last two usable sessions. OFF after five usable sessions in a row with
  VIX below VIX3M. A tie breaks both streaks. A session missing either index is skipped, never filled.
- Decision at the close of session *t*, fill at the open of *t+1*. With the one-day lag the last VIX close used is
  that of *t-1*. This is the repo's point-in-time rule; a direct Cboe feed could act one session earlier. Not tested.
- While ON the four ETFs are 0 and the money sits in SGOV / BIL; nothing is scaled up. On OFF they return to the last
  monthly target. A month-end decision taken while ON keeps them at 0.
- VXVCLS starts 2007-12-04: before that the gate is off by construction.
- Order: monthly target (trend gate inside) -> stress gate -> drawdown-tier multiplier. The tiers read the variant's own
  simulated value, stress gate included.

## 3. Window, benchmarks, costs

- One window for all: from the first session every variant holds a position (the trend gate needs the longest
  history) to 2025-09-30. The recorded run stopped at 2025-03-25.
- 60/40 (SPY 60, IEF 40, monthly) and SPY buy and hold run through the same engine with the same cost model.
- **Stressed cost**: the day's whole cost times 3 on every day the stress gate trades. Same variants, second cost
  line; not a new look.

## 4. What is reported

One row per variant: Sharpe over cash, excess return a year, volatility, max drawdown with dates, Calmar (excess return /
max drawdown), mean of the worst 5% of days, skew (daily, monthly), SPY beta, return inside SPY's drawdowns over 10%,
turnover, cost drag, the excess return scaled to a 10% max drawdown (and to 10% volatility) with the multiple
and gross that needs, and the pass probability.

**Pass probability.** The lead's method: 4,000 paths, 21-day blocks of the variant's own daily excess returns,
re-centred to a stated true Sharpe; pass = PSR >= 0.90 and DSR >= 0.95 and the minimum backtest length, all with the
repo's formulas. First reproduce the lead's numbers on run `d8cba4eb` at 13 trials. Then each variant at
**n_trials = 29** (the manifest's 13 plus these 16), at two true Sharpes: the observed one (optimistic: the best of 16
is partly luck) and 0.50 (the proposal's prior, the same for all). An upper bound: cost, correlation and spanning
gates are not simulated.

**What each switch earns.** For each switch, the 8 pairs that differ only in it: mean and range of the change in
Sharpe, max drawdown and excess return at a 10% drawdown, and a paired block-bootstrap standard error of the mean
Sharpe change.

**Reading rules, fixed now.**
- "Best" variant = highest excess return at the 10%-drawdown scale at 1x cost, ties to fewer switches. "Plain" = `none`.
- A switch is called helpful only if its mean Sharpe change is above two standard errors. Otherwise: not
  distinguishable from noise, whatever the curve looks like.
- The stress gate came from March 2020. It is credited only on the rest: the sum of its gains and losses over every ON
  episode except February-March 2020. If that sum is negative at 1x cost, the report says the gate is paid for by one
  episode.

**Episodes** (daily, calendar axis, closed days blank): 2020-02-19 to 03-31, 2008-09-01 to 10-31, 2013-05-01 to 06-30,
2015-08, 2018-02, 2022. For best and plain: level, weights, loss by holding, prices, VIX against VIX3M.

## 5. What I expect before seeing it

- **T** cuts volatility and drawdown more than return: higher Sharpe in 2008, little in 2013 and calm years.
- **V** evens out risk: small Sharpe gain at most; the drawdown falls with the size, so little changes at a common scale.
- **D** never fires in the gated or 2.1% books; in the plain book at gross 1.5 it sells after the fall and costs return.
- **S** removes part of March 2020 and some of 2008; elsewhere it pays costs and misses rebounds. Nothing for 2013, 2022.

## 6. Count

16 variants, each run once. The book's formal n_trials rises by 16 (13 -> 29), whether or not a variant is later used.
`TD` was already counted in the 13 as a recorded spec; it is counted again here to stay on the safe side.

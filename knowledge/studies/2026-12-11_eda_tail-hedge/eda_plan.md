# EDA plan — IDEA-085 the crash speed picks the hedge (tail-hedge)

*Written 2026-12-11 by researcher ml-lit-basis (lead goal G92, theme tail-hedge, DX104/DX105). Commit this file
**before** running any data (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md`
marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7 predictive look
reads the training period only, to 2021-12-31 (DX52).*
*What was read before this plan: the theme file, cards IDEA-009, 034, 037, 047 and 001, the recorded conditional
tests on crisis months (`cond_trend_gate_equity_rp`, `cond_vix_term_gate_equity_rp`,
`cond_sbcorr_gate_6040_bond_leg`: their results files), the data tracker's status rows, the lake's partition
folders for `cme_es` and `cme_ew` (years present, no values), `alpha_research/signals/regimes.py`,
`alpha_research/signals/condition.py` and `alpha_research/lead/prior.py`. No price, settle or return was loaded.*

The card is role `risk`, which the EDA gate does not require to have an EDA. This plan holds itself to the same
rules anyway: committed and pushed before any data, one row per chain link and per failure condition, and the P7
rules.

## 1. Economic chain

From the card's thesis, in four links:

- **Who:** institutions with drawdown limits buy index puts whatever their price; option sellers (dealers,
  overwriters, volatility funds) take the crash risk and charge for it. On the trend side, investors who react late
  in persistent declines pay the trend follower; whipsaws pay the investors on the other side.
- **Pressure:** steady demand for crash cover keeps index puts dear: implied volatility above the volatility that
  follows, so a rolled put loses in most months. A trend rule's position is a moving function of the past, so it
  turns short only after the decline has run for part of its lookback.
- **Trace:** (a) the market delivers both fast and slow crashes, each a material share; (b) the put leg loses in
  normal months, and its cost rises with the VIX level when it is bought; (c) the trend state turns negative before
  the trough in slow crashes and after it (or not at all) in fast ones.
- **Returns:** in fast crashes the put leg pays several times its monthly cost and the trend state is late; in slow
  crashes the trend state is in time and a rolled monthly put pays less per unit of premium; the static legs
  (Treasuries, gold, the dollar) pay by crash type, not by speed alone.

## 2. Implications

Every row is descriptive: the put, Treasury, gold and dollar legs are fixed positions (no signal), and the trend
rows read only when the trend state turns, never a return grouped by it (§4 says why no P7 look is planned).

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `who_put_premium` | who | Put buyers pay sellers a premium for crash cover | For each monthly roll from 2010-06 to 2025-09: the bought put's settle at the roll over the ES futures settle (premium, % of notional), and its payoff at expiry (intrinsic against the expiry settle); mean payoff over mean premium | payoff / premium well under 1 (sellers are paid) | ≥ 1 over the sample | descriptive |
| `pressure_put_cost_normal` | pressure | The put leg loses in normal months, and costs more when VIX is high at the roll | Rolls outside every crash window of §5: mean net return of the put leg (payoff − premium, % of hedged notional) and its share of losing rolls; premium against VIXCLS (PIT) at the roll, rank correlation | net < 0, losing share > 60%, premium rises with VIX (rank corr > 0.5) | net ≥ 0, or no link to VIX (rank corr < 0.2) | descriptive |
| `trace_crash_mix` | trace | Both fast and slow crashes occur, each a material share | The catalogue of §5: episodes, their depth and their peak-to-trough length in sessions; count in each speed bucket, and the share of the 60/40's crisis months (worst 10%) that fall in each | at least 3 episodes in each bucket and each bucket ≥ 25% of the crisis months | one bucket under 2 episodes or under 15% of the crisis months: the mix question is moot | descriptive |
| `trace_trend_latency` | trace | The trend state is in time for slow crashes and late for fast ones | For each episode and each lookback $L \in \{63,126,252\}$ sessions: the first session after the peak at which SPY's trailing $L$-session total return is below cash's (DTB3, PIT) over the same span; lag in sessions from the peak, and whether it comes before the trough. No return after that session is read | slow episodes: the 126-session state turns before the trough in most; fast: after the trough in most | the 126-session state is in time for fast and slow alike, or for neither | descriptive |
| `returns_put_by_speed` | returns | The put leg pays most, per unit of premium, in fast crashes | The rolled put leg's net return (% of hedged notional) summed over each episode's peak-to-trough window, against the premiums paid over the same window, by speed bucket (episodes from 2010-06) | payoff / premium higher in fast than in slow episodes | no higher in fast | descriptive |
| `returns_static_by_crash` | returns | Treasuries, gold and the dollar pay by crash type | TLT and GLD total return over each episode's peak-to-trough window, minus cash; DTWEXBGS change (PIT) over the same window; by episode and by speed bucket | TLT positive in most episodes before 2022; mixed by type | — (reported, no single expectation) | descriptive |
| `fail_middle_speed` | failure:`equity_drawdown` | A decline of middling speed falls between the legs | Episodes of 64 to 126 sessions peak-to-trough: put payoff / premium and the 126-session state's lag, against the fast and slow buckets; the share of month-ends in `equity_drawdown` without `vol_spike` | worse cover than both other buckets | no worse | descriptive |
| `fail_bear_rebound` | failure:`bear_rebound` | A sharp rebound turns the trend half back too late | Share of month-ends in `bear_rebound`; for each episode, the first session after the trough at which the 126-session state turns back positive, in sessions after the trough | months after the trough | — (reported; the cost is a return grouped by the state, not read here) | descriptive |
| `fail_vol_spike` | failure:`vol_spike` | Puts bought after a spike cost the most | Premium at rolls inside `vol_spike` against the other rolls, % of notional; share of rolls inside it | higher inside | no higher | descriptive |
| `fail_stock_bond_corr` | failure:`stock_bond_corr_positive` | When stocks and bonds fall together the 60/40's crash leg comes from bonds | The 60/40's crisis months (worst 10% of months): the share of the month's loss from the IEF leg, inside `stock_bond_corr_positive` against outside | larger bond share inside | no difference | descriptive |
| `fail_low_vol_bleed` | failure:`low_vol` | Long calm spells bleed the put premium | The longest runs of consecutive rolls inside `low_vol`: cumulative net put-leg return over each run, % of hedged notional | the largest cumulative losses sit in `low_vol` runs | the largest losses sit elsewhere | descriptive |

**Points the card and theme must settle** (descriptive):

| check | question | method | what decides |
|---|---|---|---|
| `catalogue` | The crash catalogue | §5's rule, applied once; table of episodes (peak, trough, recovery, depth, sessions, bucket, fastest 21-session fall inside) | fixed by rule; nothing chosen after seeing it |
| `coverage` | Do the inputs cover the window? | First and last date of SPY, IEF, TLT, GLD, VIXCLS, DTWEXBGS, DTB3; ES futures settles and option settles per month from 2010-06; rolls with no put at the target strike | a missing roll is reported and the leg holds no put that month (never filled from another series) |
| `put_pricing` | Are the option settles usable? | At each expiry, the put's last settle against its intrinsic value; settles below intrinsic (VA-005-style) counted; the share of rolls whose chosen strike is within 1% of 95% | under 2% of rolls with a settle below intrinsic or a strike off by more than 1% |
| `book_yardstick` | The static-hedge book on the owner's yardstick | 60/40 with the put leg on half its equity notional (no trend half: a signal), 2010-06 to 2025-09: Sharpe, max drawdown, Calmar, skew, SPY beta, mean of the worst 10% of 60/40 months, normal-month drag; against the 60/40 de-levered to its volatility and to its SPY beta | reported (the owner's measure, PP-117/118); not a test |
| `power_measured` | Pass probability at the measured count of crisis months | §6 | §6 |

## 3. Standard panels

- **P1 signal and input audit** — required. Coverage of every input (as `coverage`), the option chain's strikes
  near 95% at each roll, settle-below-intrinsic counts, the 60/40's monthly return series.
- **P4 events, regimes and change over time** — required. The catalogue on a timeline with the five failure
  proxies' shares of month-ends by year; the put premium (% of notional) over time beside VIXCLS.
- **P8 redundancy** — required. Correlation of the put leg's monthly net return with: the 60/40's own return, SPY,
  minus the VIX change, the 126-session trend state (as a level, no forward return), TLT and GLD. A put leg that
  is only short SPY beta is redundant with de-levering, which is why the yardstick de-levers.
- **P2 linear relation (beta ± NW SE)** — used: each hedge leg's beta to SPY's daily return, inside and outside the
  crash windows (a beta is co-movement, not a forward return).
- **P3 tails (exceedance correlation, tail beta)** — used: the hedges' payoff is a tail property; downside beta of
  each leg to SPY on SPY's worst 5% of days, and the exceedance correlation below SPY's 5th percentile.
- **P5 multi-asset rotation** — not used: no cross-section is ranked.
- **P6 futures curve** — not used: the ES futures enter only as the options' underlying settle; no curve is read.

## 4. P7 predictive looks (counted; at most 3)

- none

Why none: the trend leg is the only signal here, and its return grouped by its state is already recorded (IDEA-037's
three screens of 2026-10-24 and the crisis-month PASS of `cond_trend_gate_equity_rp`). A look would spend a counted
trial to re-read it. The put, Treasury, gold and dollar legs are fixed positions, so their returns in crash windows
are descriptive. The blend's own return holds the trend half and is left to a recorded test, if the lead decides one.

## 5. Fixed definitions (before any data)

- **Book:** 60% SPY, 40% IEF, daily total returns (`ret_total`), rebalanced to target at each month-end; cash at
  DTB3 (PIT). The crisis months are the worst 10% of this book's calendar months, as in
  `alpha_research/signals/condition.py` (`crisis_quantile` 0.10).
- **Crash catalogue (the speed rule):** SPY's total-return index from its first session (1993-01-29) to 2025-09-30.
  An episode starts at a running all-time high (the peak) and ends on the first session the index closes at or above
  that high again (or at 2025-09-30, then open). Its trough is its lowest close; depth = trough / peak − 1. An episode
  enters the catalogue when depth ≤ −10%. **Speed:** sessions from peak to trough. **Fast:** ≤ 63 sessions (one
  quarter, the shortest trend lookback here, so the fastest trend state cannot be in time). **Middle:** 64 to 126.
  **Slow:** > 126 (longer than the 126-session lookback). Reported beside it: depth ≤ −15% (the theme's "about 6"),
  and the fastest 21-session fall inside each episode. Fixed now; not changed after the catalogue is seen.
- **Put leg:** at each monthly roll (the expiry session of the end-of-month ES options, `cme_ew`; in a month with no
  end-of-month option, the quarterly `cme_es` option expiring that month), buy the next month's put on the front
  ES future with the listed strike nearest 95% of that future's settle on the roll session, at its settle; hold to
  expiry; value at expiry = intrinsic against the future's settle on the expiry session. Notional = half of the
  book's equity notional (0.30 of the book). Net return per roll = (payoff − premium) / underlying settle at the roll.
  From the first roll the chain allows after 2010-06; no model price, no filled gap.
- **Trend state:** SPY's trailing total return over $L$ sessions minus cash's (DTB3 compounded daily, PIT) over the
  same sessions; negative = the trend half would cut. $L \in \{63, 126, 252\}$; 126 is the card's blend.
- **Static legs:** TLT and GLD total returns minus cash; DTWEXBGS (PIT) level change as a reference only.
- **Data:** `yfinance/bars/etf_us/1d` (SPY, IEF, TLT, GLD) and the FRED series (VIXCLS, DTWEXBGS, DTB3) through
  `alpha_research.quant_data.research.check_verified` and the PIT layer; `databento/futures_chain/cme/1d` (ES
  settles) and `databento/options_chain/cme_ew/1d`, `cme_es/1d` (option settles); regime proxies from
  `alpha_research/signals/regimes.py`.

## 6. Power at the measured count of crisis months

`lead power` does not cover a book-based conditional test judged on crisis months (`alpha_research/lead/prior.py`),
so the card's read is manual and this EDA re-reads it at the measured count. Fixed rule: with $n$ the number of
60/40 crisis months from 2003-08 (the first month all of SPY, IEF and DTB3 exist) to 2021-12-31, $d$ = 0.25 (the
card's prior), the conditional test's one-sided paired $t$ and its pass line BH $p \le 0.067$ with `n_trials` 3
($p \le 0.0223$),
$$P_{\text{measured}} = \Pr\left[\,t_{n-1}(\delta = d\sqrt{n}) \ge t_{n-1,\,1-0.0223}\,\right].$$
The number of episodes those months fall in (runs of crisis months at most one month apart, as `condition.py`
counts them) is reported beside it; months in one episode are not independent, so $P_{\text{measured}}$ is an upper
reading. Only the 60/40's own monthly returns are read for $n$; no hedge return enters the power read.

**Stop rule (theme):** under 0.20 the EDA says so and §8 weighs it with the theme's two-attempt rule.

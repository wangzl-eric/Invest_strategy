# EDA plan — IDEA-079 implied-vol carry on E-mini S&P options

*Written 2026-12-08 (researcher event-flows, plan goal G76, on the owner's ask "看看有没有 IV carry
trade"). Committed and pushed **before** any data run (DX42, design §3a step 3). Anything added after
the first data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7
predictive look reads the training period only, to 2021-12-31 (DX52). The option P&L is the target:
it appears only in the P7 looks and in the power check (with its link to the score broken), never in
a descriptive row.*

*Inputs.* (1) The E-mini S&P 500 option chain, lake `databento/options_chain/cme_*` (owner sign-off
WARN 2026-10-02), parent EW (end-of-month, European) for the straddles, read point in time through
`alpha_research/quant_data/options/surface.py` (`prepare_options`, `attach_forwards`,
`attach_rates`) and `black76.py`, following the sign-off's notes: contracts identified by
(underlying, expiration, strike, type), never by instrument id; the expiry-day settle (a 15:00 CT
fixing) is never used. Open interest per strike and parent for the `who` row. (2) The ES futures
chain (the forward and the hedge), lake `databento/futures_chain` root ES, through the same code.
(3) The WP-1.2 IV features, lake `features/options/iv_cm/cme_es/1d` (`atm_iv_30`, `rv_21`, `vrp`,
`rr25_30`, `skew_30`, `term_slope`), keyed by availability date. (4) FRED `VIXCLS`, `VXVCLS` (VIX3M)
and `T10Y2Y`, PIT, for P8 and failure rows. (5) Regime states from `alpha_research/signals/regimes.py`.
(6) The owner's event list (`knowledge/shared/eda/events.yaml`).

*What was already seen before this plan:* the row counts of the two built IV feature tables (4,097
and 107,981 rows), the parents table, the IDEAS cards named on the card, and the `carry` rows of the
signal ledger (1). No option price, implied vol, feature value or futures settle has been read for
this card. Earlier work in this repo on the same chain: WP-1.2 built the features; the 2026-06
volatility workstation study (a learning study) read VIX and SPX-level data.

**Fixed definitions (used by every row below).**

- *Month $m$.* A calendar month from 2010-07. $S_m$ = the last session of month $m-1$ (the scoring
  session); $E_m$ = the first session of month $m$ (entry); $X_m$ = the second-to-last session of
  month $m$ (exit). The EW option of month $m$ expires on the last session of month $m$, so the
  straddle is never held on its expiry day (the fixing).
- *Straddle $m$.* At $E_m$: the EW call and put of month $m$'s expiry at the listed strike $K_m$
  nearest the forward $F_{E_m}$ (the settle of the ES future the option settles into, else the
  put-call-parity forward, as in `surface.attach_forwards`); ties go to the lower strike. Short one
  call and one put. If either leg has no settle at $E_m$, month $m$ has no trade (counted in P1).
- *Daily hedge.* At each session $t$ from $E_m$ to the session before $X_m$: the hedge holds
  $h_t = \Delta^c_t + \Delta^p_t$ futures (long, to offset the short straddle's delta), Black-76
  forward deltas from each leg's own implied vol at $t$'s settle (`black76.implied_vol`, European).
  A leg with no settle on a session keeps its last settle and its last delta (counted in P1).
- *Hedged P&L of month $m$, per unit of notional.* $\Pi_m = \frac{1}{F_{E_m}} \sum_t \left[
  -(V_{t+1} - V_t) + h_t (F_{t+1} - F_t) \right]$ over the sessions $t = E_m, \dots, X_m - 1$, with
  $V = C + P$ at the settles. No financing of the premium (a few bp a month at most; stated, not
  modelled). In bp of notional.
- *Costs.* Options: 1 tick (0.25 index points) per option per trade, so entering and leaving one
  straddle costs 4 ticks (1.0 point). Futures hedge: half a tick (0.125 points) per future traded,
  on $|h_t - h_{t-1}|$ each session, plus the opening and closing hedge. **1x** is that; **2x** doubles
  both (the line the owner asked for). Gross, 1x and 2x are shown side by side.
- *Score $s_m$.* `vrp` = `atm_iv_30` − `rv_21` of the IV features row whose session is $S_m$ (known
  by $E_m$'s settle; the score never uses $E_m$'s own prices). In vol points.
- *Always-on book.* Short straddle $m$ every month. *Timed book.* Short straddle $m$ only when $s_m$
  is above the median of $s_1, \dots, s_{m-1}$ (an expanding median known at $S_m$; the first 12
  months only seed it, so the timed book starts 2011-07).
- *Samples.* Training 2010-07 to 2021-12 (138 months; P7 reads only these). Within it, **in-sample**
  2010-07 to 2016-12 and **out-of-sample** 2017-01 to 2021-12: no rule here fits a parameter, so the
  two halves are the same rule read on two periods, shown side by side for every P7 number. 2022-01
  to 2025-09 is not read by any P7 look.
- *Tail measures (owner: not Sharpe only).* For every book: mean, sd and annualised Sharpe of the
  monthly series; max drawdown and Calmar on its cumulative sum; skew; the worst month; the crash
  legs, month 2018-02 (2018-02-05) and month 2020-03 (2020-03-09 to 2020-03-23), each in bp of
  notional and in months of average carry lost; correlation of $\Pi_m$ with the ES future's return
  over the same hold.
- *Prior, for the power row.* Always-on: a mean of 15% of the entry straddle premium a month (about
  the card's 3 to 4 vol points of premium on a 16-20 vol level, cut for costs). Timing: a correlation
  of 0.10 between $s_m$ and $\Pi_m$ (range 0 to 0.25).

## 1. Economic chain

- **Who:** natural buyers of index protection (pension plans, insurers, structured-product desks,
  funds with drawdown limits) who hold more puts than calls; dealers who sell it hold the inventory.
- **Pressure:** the buyers pay up for downside protection whatever its price: out-of-the-money puts
  trade at higher implied vols than calls (a negative risk reversal), and implied vol sits above the
  volatility the index has just realised.
- **Trace:** implied vol above trailing realised vol on most sessions, more so in calm markets; the
  implied-vol curve upward-sloping in calm markets and inverted in stress.
- **Returns:** a short, delta-hedged at-the-money straddle earns on average after costs (P7-1); it
  earns more when implied vol is rich against realised vol at entry (P7-2); and the timed book beats
  the always-on book at the same average exposure (P7-3). The tail is reported with each.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `put_call_open_interest` | who | Protection buyers hold more puts than calls | Open interest of all E-mini S&P option parents on the session $S_m$: puts over calls, all strikes, and the out-of-the-money puts below 0.95 $F$ over the out-of-the-money calls above 1.05 $F$; per year and over the sample | ratio above 1.2 in most years | ratio below 1.0 in most years | descriptive |
| `put_skew_bid` | pressure | Downside protection costs more than upside: the 30-day 25-delta risk reversal is negative | `rr25_30` and `skew_30` of the IV features: share of sessions with `rr25_30` < 0; mean by year | share above 95% | share below 70% | descriptive |
| `implied_above_trailing` | trace | Implied vol stands above the vol the index has just realised | `vrp` of the IV features (trailing, so contemporaneous): share of sessions above 0, mean and median by year and by regime | share above 70%, mean 2 to 5 vol points | share below 50% | descriptive |
| `curve_shape` | trace | The implied-vol curve slopes up in calm markets and inverts in stress | `term_slope` (90-day minus 30-day ATM vol): share of sessions below 0; share inside and outside `vol_spike` and `high_vol` | below 0 on 5% to 20% of sessions, mostly inside the stress regimes | — (descriptive) | descriptive |
| `p7_1_always_on` | returns | Selling the straddle every month earns after costs | P7-1 (§4) | mean $\Pi_m$ net of 1x costs above 0 | mean ≤ 0 | predictive |
| `p7_2_timing_slope` | returns | The richer implied vol is against realised vol at entry, the more the month earns | P7-2 (§4) | slope > 0, correlation about 0.10 | slope ≤ 0 | predictive |
| `p7_3_timed_vs_always` | returns | The timed book beats the always-on book at the same average exposure | P7-3 (§4) | difference > 0 | difference ≤ 0 | predictive |
| `score_shape_and_costs` | returns | The score is usable and the costs are small next to the premium | $s_m$: distribution, ACF at lags 1 to 12 months, share of months the timed book sells; the entry premium $C+P$ in points and in bp of notional by year; the 1x and 2x costs (option ticks and the measured hedge turnover of the always-on book, which uses only prices, not P&L) as a share of the premium | costs at 1x under 3% of the premium | costs at 1x above 10% of the premium | descriptive |
| `power_at_prior` | returns | The looks can detect the prior | Synthetic, from the real series of the training period. (a) P7-1: months drawn with replacement from $\Pi_m$ net of 1x cost demeaned, plus the planted mean (0, the prior 15% of premium, 30%); detection rate of one-sided $t \ge 1.645$. (b) P7-2: $\Pi_m$ shuffled across months (link to $s_m$ broken), plus $\beta z(s_m)$ planted to give a correlation of 0, 0.10 and 0.25; detection rate of the look's one-sided $p \le 0.05$. (c) P7-3: the same planted series through the timed-minus-scaled-always-on difference. 500 draws each, seed 20261208+79 | (a) and (b) at 0.05 or less with nothing planted | (b) detection below 0.20 at 0.25 (the looks cannot see even the high end) | descriptive |
| `vol_spike_and_crash_legs` | failure:vol_spike | A vol shock pushes realised far above the implied sold | `vol_spike` share of sessions; the score $s_m$, `atm_iv_30` and `rv_21` (contemporaneous) around 2018-02-05 and 2020-03, from 30 sessions before to 30 after; the crash legs' P&L is reported with the P7 looks | the score high just before neither crash (a trailing-vol score cannot see a jump coming) | — (descriptive) | descriptive |
| `high_vol_premium` | failure:high_vol | The premium does not widen with risk (Cheng 2019) | `vrp` inside and outside `high_vol`, by period; share of months whose $S_m$ is inside `high_vol` | `vrp` not larger inside | — (descriptive) | descriptive |
| `bear_share` | failure:equity_bear | In bear markets realised vol stays high | Share of months whose $S_m$ is inside `equity_bear`; `vrp` inside and outside | share 5% to 20% | — (descriptive) | descriptive |
| `crowding_era` | failure:post_2021 | Short-vol crowding compresses the premium | `vrp` mean by period (2010-2016, 2017-2021, 2022-2025-09) and inside `post_2021`; the entry premium in vol points by period | `vrp` smaller after 2016 | — (descriptive) | descriptive |
| `iv_curve_inversion` | failure:curve | An inverted implied-vol curve marks stress priced at the front | Months whose $S_m$ has `term_slope` < 0: count and their $s_m$; descriptive only (their P&L is reported with P7-1 as a split, not as a separate look) | few months (5% to 15%) | — (descriptive) | descriptive |

How the EDA's verdict on the card is read (fixed here): the **carry exists** if P7-1's net mean is
above 0 with one-sided $p \le 0.05$; the **timing** is **supported** if P7-2's slope is above 0 with
one-sided $p \le 0.05$ and P7-3's difference is above 0, **not supported** if both are ≤ 0, otherwise
**inconclusive at this power**. Each look runs only if its own planted detection at the prior (row
`power_at_prior`, (a) for P7-1, (b) for P7-2 and P7-3) is at least 0.20 (the theme's stop line);
otherwise it stays unspent. The recommendation (spec, conditioner, narrow, close, or build first: an
options P&L model in the native engine) follows in `eda.md` §8; the lead decides. This EDA writes
and runs no spec.

## 3. Standard panels

- **P1 signal and input audit** — required: months with a straddle (and why a month has none); legs
  with a missing settle per month; the forward source (future or parity) at entry; implied-vol
  inversion failures; the strike's distance from the forward at entry; the IV features' coverage,
  duplicates and gaps; the score's distribution and ACF.
- **P4 events, regimes and change over time** — required: the owner's event list (anchors verified
  first) with the months inside each event window; $s_m$, `atm_iv_30`, `rv_21` and the entry premium
  by year; the share of months in `vol_spike`, `high_vol`, `equity_bear`, `post_2021`.
- **P8 redundancy** — required: `redundancy_ts` of $s_m$ (monthly, at $S_m$) against the VIX level
  (VIXCLS), IDEA-047's inversion (VIXCLS / VXVCLS), IDEA-052's spike score (log VIX over its
  trailing 252-session median), IDEA-045's conditioner (T10Y2Y), `rr25_30` and `term_slope`; the
  share of each hold that falls in IDEA-076's expiration weeks and in IDEA-077's turn window (a
  straddle held for a month overlaps both by construction; reported so a later spec knows).
- **P2 linear relation** — not used: no driver series; the score is the input itself.
- **P3 tails** — used inside the P7 looks (skew, worst month, crash legs), not as a separate panel:
  the tail of a short-vol book is the result, not an input property.
- **P5 multi-asset rotation** — not used: one instrument.
- **P6 futures curve** — not used: the hedge's future is read only as the forward.

## 4. P7 predictive looks (counted; at most 3)

Each look is one signal-ledger row in family `carry` (evidence `novel`), run through
`knowledge.shared.eda.predictive.run_look` on the training period only (to 2021-12-31), with
`scope="time_series"`, `pooling="single"`, horizon 1 (one month). The monthly series are indexed on
$S_m$: the score $s_m$ at $S_m$, and $\Pi_m$ placed at $S_{m+1}$ (the session after the hold ends), so
`forward_returns` pairs $s_m$ with $\Pi_m$ and the clock cut at 2021-12-31 keeps exactly the months
that ended by then. P7-1's and P7-3's statistics are means, not slopes: each goes through the same
`run_look` (declared, committed, counted once, cut at the clock, recorded) with the statistic
replaced, for that call only, by the mean of its monthly series and its Newey-West $t$ (lag 1). P7-1's
series is $\Pi_m$ net of 1x costs; P7-3's is the timed book's month minus $\bar p$ times the
always-on book's month, $\bar p$ the share of months the timed book sells (from 2011-07). P7-2 is the
tool's own slope of $\Pi_m$ on $s_m$ with its Newey-West $t$. Each is run once, and
only under the power rule of §2. Every look reports gross, 1x and 2x costs, the in-sample and
out-of-sample halves, and the tail measures; the recorded statistic is the 1x-cost one on the whole
training period.

- P7-1: does a short delta-hedged one-month at-the-money E-mini straddle, sold every month, earn a positive mean hedged P&L per unit of notional net of 1x costs over the training months, horizon 1 months, time_series
- P7-2: does the entry score (30-day ATM implied vol minus trailing 21-session realised vol, at the session before entry) predict the month's hedged short-straddle P&L per unit of notional net of 1x costs, horizon 1 months, time_series
- P7-3: does the timed book (sell only when the score is above its expanding median) earn more than the always-on book scaled to the same average exposure, month by month, net of 1x costs, horizon 1 months, time_series

## 5. Output

`eda.md` (sections 1-8 and the close memo if the recommendation is close), `eda_results.json`,
`data/` (the monthly straddle table with entry, legs, premium, hedge turnover and $\Pi_m$ for the
training months; descriptive tables), `eda_assets/*.png`, `p7_looks.json` if a look runs.

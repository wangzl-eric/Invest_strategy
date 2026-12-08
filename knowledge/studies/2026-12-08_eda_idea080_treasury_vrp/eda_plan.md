# EDA plan — IDEA-080 Treasury variance risk premium on OZB options

*Written 2026-12-08 (researcher afml-etf-meta for the event-flows theme, plan goal G78, on the owner's
ask "还可以开一开期权的卡，看看有没有 IV carry trade"; the equity side is IDEA-079, goal G76).
Committed and pushed **before** any data run (DX42, design §3a step 3). Anything added after the
first data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7
predictive look reads the training period only, to 2021-12-31 (DX52). The option P&L is the target:
it appears only in the P7 looks, in the power check (with its link to the score broken) and in the
P8 row that reads it after P7-1 has run, never in a descriptive row. So the 2022 sell-off and
2023-03's P&L stay unread here; those episodes are shown through implied and realised vol only.*

**Gate on the data.** The OZB chain (`databento/options_chain/cme_ozb/1d`) is verified but **not
signed off** (DATA-4, PR #245). No OZB value is read, and nothing below runs, before the owner's
sign-off. The EDA follows the sign-off's exceptions: the 9 settle conflicts as resolved there; OZBU5
C0110 on 2015-06-29 treated as missing; 2014-03-11, 2014-03-12, 2014-06-12 and 2014-09-23 to 09-25
as missing sessions, never filled; 2015-07-03 as a non-session. If the sign-off changes any of these,
the EDA follows the signed version and says so in `eda.md`.

*Inputs.*
1. The OZB chain, parent OZB.OPT (quarterly and serial monthly expiries, American, premium in points,
   a 1/64 tick). Read through `alpha_research/quant_data/options/surface.py` (`prepare_options`,
   `parity_forwards`, `attach_forwards`, `attach_rates`) and `black76.py` (`implied_vol(...,
   american=True)`, Barone-Adesi-Whaley).
   - The verification notes apply: a contract is identified by (underlying, expiration, strike,
     type), never by instrument id. A settle below intrinsic is missing (VA-010). Rows with only a
     theoretical settle are not in the chain.
   - OZB is not yet in `alpha_research/quant_data/options/parents.yaml`. The first build step adds
     it (exercise American) with a unit test, after the sign-off.
2. The ZB futures chain, `databento/futures_chain/cme_ext/1d` root ZB, ranks 0-1 (signed off
   2026-12-07): the forward, the hedge and the realised vol.
3. The macro announcement calendar, `official/events/us_macro/native` (FOMC, CPI, payrolls; the
   same input as IDEA-075).
4. From FRED, read PIT: `DTB3` (the fallback rate), `VIXCLS`, `DGS10`, `DFF`, `T10Y2Y`, `T10YIE`.
5. The E-mini IV features, `features/options/iv_cm/cme_es/1d` (`vrp`), for P8 against the equity
   side.
6. Regime states from `alpha_research/signals/regimes.py`, and the owner's event list
   (`knowledge/shared/eda/events.yaml`).

*What was already seen before this plan.* None of it holds a value from the OZB chain:
- the DATA-4 verification notes on PR #245's branch (row counts, check results, the listed
  exceptions);
- the signal ledger's `carry` rows (1, IDEA-053);
- the IDEAS cards named on the card, and IDEA-079's card and EDA plan on branch
  `claude/rf-event-flows-G76-20261208`;
- the options code.

No OZB settle, implied vol, open interest or ZB price has been read for this card.

**Fixed definitions (used by every row below).**

- *Cycle $m$.* The standard OZB expiries $e_1 < e_2 < \dots$, read from the chain's definitions
  (their `expiration`) and checked against CME's rule (the last Friday that precedes, by at least two
  business days, the last business day of the month before the contract month).
  - $S_m$ = the session of $e_{m-1}$ (the scoring session); $E_m$ = the next session (entry); $X_m$
    = the session before $e_m$ (exit).
  - The straddle is never held on its expiry day. Cycles start with the first expiry after
    2010-07-01.
- *Straddle $m$.*
  - At $E_m$: the OZB call and put of expiry $e_m$ at the listed strike $K_m$ nearest $F_{E_m}$, the
    settle of the ZB contract the option settles into (its `underlying`); ties go to the lower
    strike. Short one call and one put.
  - If that ZB contract is not among the chain's ranks 0-1 at $E_m$, or either leg has no settle at
    $E_m$, cycle $m$ has no trade (counted in P1).
- *Daily hedge.* At each session $t$ from $E_m$ to the session before $X_m$, the hedge holds $h_t =
  \Delta^c_t + \Delta^p_t$ ZB futures (long, to offset the short straddle's delta).
  - Each leg's delta is the Black-76 forward delta at that leg's own American implied vol (BAW) at
    $t$'s settle. For a one-month near-the-money option on a future, the early-exercise premium is
    small; P1 counts the legs that end deep in the money, where the European delta is least exact.
  - A leg with no settle on a session keeps its last settle and its last delta (counted in P1).
  - A missing session is not a hedge date: the hold steps over it.
- *Rate.* The discount factor from that session's put-call parity regression on the expiry
  (`surface.parity_forwards`), as the verification notes advise for OZB. `DTB3` is the fallback
  when the regression has fewer than 5 strike pairs. For a one-month at-the-money straddle the rate
  moves the price by about $rT \approx 0.4\%$; P1 reports both rates.
- *Hedged P&L of cycle $m$, per unit of notional.*
  $$\Pi_m = \frac{1}{F_{E_m}} \sum_t \left[ -(V_{t+1} - V_t) + h_t (F_{t+1} - F_t) \right]$$
  over the sessions $t = E_m, \dots, X_m - 1$, with $V = C + P$ at the settles, in bp of notional.
  The premium is not financed (a few bp a cycle at most; stated, not modelled).
- *Costs.*
  - Options: 1 tick (1/64 point) per option per trade, so entering and leaving one straddle costs 4
    ticks (0.0625 points).
  - Futures hedge: half a ZB tick (1/64 point) per future traded, on $|h_t - h_{t-1}|$ each session,
    plus the opening and closing hedge.
  - **1x** is that; **2x** doubles both (the line the owner asked for). Gross, 1x and 2x are shown
    side by side.
- *Score $s_m$.* At $S_m$'s settle, the American implied vol (BAW) of expiry $e_m$ at the strike
  nearest $F_{S_m}$ (the mean of the call's and the put's), minus the realised vol of that ZB
  contract.
  - Realised vol: $\sqrt{252}$ times the standard deviation of its last 21 daily log settle changes
    up to $S_m$. Using the same contract avoids roll jumps. The vol is missing with fewer than 15
    valid changes.
  - Both terms are lognormal price vols, in vol points. $s_m$ is known at $S_m$ and never uses
    $E_m$'s prices.
- *Always-on book.* Short straddle $m$ every cycle.
- *Timed book.* Short straddle $m$ only when $s_m$ is above the median of $s_1, \dots, s_{m-1}$, an
  expanding median known at $S_m$. The first 12 cycles only seed it, so the timed book starts about
  2011-07.
- *Samples.*
  - Training: cycles with $X_m \le$ 2021-12-31, about 138; P7 reads only these.
  - Within training, **in-sample** is the cycles ending 2010-07 to 2016-12 and **out-of-sample**
    2017-01 to 2021-12. No rule here fits a parameter, so the two halves are the same rule read on
    two periods, shown side by side for every P7 number.
  - Cycles ending 2022-01 to 2025-09 are read by no P7 look.
- *Tail measures (owner: not Sharpe only).* For every book:
  - mean, sd and annualised Sharpe of the cycle series ($\times\sqrt{12}$); max drawdown and Calmar
    on its cumulative sum; skew; the worst cycle;
  - the crash legs inside training, each in bp of notional and in cycles of average carry lost: the
    cycle holding 2011-08-08 (US downgrade, a flight-to-quality rally), the cycles holding
    2013-05-22 to 2013-06-30 (the taper tantrum) and the cycles holding 2020-02-19 to 2020-03-23
    (COVID);
  - the correlation of $\Pi_m$ with the ZB future's return over the same hold.
- *Prior, for the power row.* Always-on: a mean of 10% of the entry straddle premium a cycle, net of
  1x costs (the card's written prior). Timing: a correlation of 0.10 between $s_m$ and $\Pi_m$ (range
  0 to 0.25).

## 1. Economic chain

- **Who:** holders of duration who must limit losses (banks and insurers with rate limits, asset
  managers, mortgage investors short convexity) buy Treasury options. Dealers who sell them hold the
  inventory.
- **Pressure:** the buyers pay for protection whatever its price, so implied vol sits above the
  volatility the bond has just realised. The side they pay up for follows what they fear:
  - calls when bonds hedge equities (a flight to quality lifts bond prices);
  - puts when bonds and equities fall together (an inflation shock).
- **Trace:**
  - implied above trailing realised vol on most scoring sessions (row `implied_above_trailing`);
  - a standing open interest in options next to the futures;
  - a large share of realised variance on scheduled announcement days, which implied vol must price
    and normal days do not show.
- **Returns:**
  - a short, delta-hedged at-the-money straddle earns on average after costs (P7-1);
  - it earns more when implied vol is rich against realised at entry (P7-2);
  - the timed book beats the always-on book at the same average exposure (P7-3).
  - The tail is reported with each, and the P&L's correlation with the equity side (IDEA-079) answers
    whether it diversifies (P8, after P7-1).

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `options_open_interest` | who | Duration hedgers keep a standing book of Treasury options | OZB open interest at $S_m$ (all strikes, the two nearest expiries) by year, and as a share of ZB futures open interest when the futures chain carries it; the share of options OI within ±3% of $F$ | options OI a stable share of futures OI, above 5% in most years | options OI near zero in most years (no standing buyer to pay a premium) | descriptive |
| `skew_by_correlation_regime` | pressure | Buyers pay up for the side they fear: calls when bonds hedge equities, puts when the two fall together | The 25-delta risk reversal of expiry $e_m$ at $S_m$ (call IV minus put IV, BAW, deltas from the BAW vols), its share above 0 inside and outside `stock_bond_corr_positive`, by year | risk reversal above 0 on most sessions outside the regime, closer to 0 or below inside it | — (descriptive) | descriptive |
| `implied_above_trailing` | trace | Implied vol stands above the vol the bond has just realised | $s_m$ at every $S_m$ (contemporaneous, trailing realised): share above 0, mean and median by year and by regime | share above 65%, mean 0.5 to 2 vol points | share below 50% | descriptive |
| `announcement_variance_share` | failure:announcement | Scheduled announcement days carry a large share of the bond's variance, which implied vol prices | ZB daily log changes (rank 0, same contract): realised variance on FOMC, CPI and payroll days as a share of all variance, by year and per hold; the ratio of announcement-day to other-day variance | announcement days about 10% of sessions and 20% to 40% of variance | share no larger than their share of sessions | descriptive |
| `p7_1_always_on` | returns | Selling the straddle every cycle earns after costs | P7-1 (§4) | mean $\Pi_m$ net of 1x costs above 0 | mean ≤ 0 | predictive |
| `p7_2_timing_slope` | returns | The richer implied vol is against realised vol at entry, the more the cycle earns | P7-2 (§4) | slope > 0, correlation about 0.10 | slope ≤ 0 | predictive |
| `p7_3_timed_vs_always` | returns | The timed book beats the always-on book at the same average exposure | P7-3 (§4) | difference > 0 | difference ≤ 0 | predictive |
| `score_shape_and_costs` | returns | The score is usable and the costs are small next to the premium | $s_m$: distribution, ACF at lags 1 to 12 cycles, share of cycles the timed book sells. The entry premium $C+P$ in points and in bp of notional, by year. The 1x and 2x costs as a share of the premium: option ticks plus the measured hedge turnover of the always-on book, which uses only deltas, not P&L | costs at 1x under 4% of the premium | costs at 1x above 10% of the premium | descriptive |
| `power_at_prior` | returns | The looks can detect the prior | Synthetic, from the real series of the training period. (a) P7-1: cycles drawn with replacement from $\Pi_m$ net of 1x cost, demeaned, plus a planted mean of 0, the prior (10% of premium) or 20%; detection rate of one-sided $t \ge 1.645$. (b) P7-2: $\Pi_m$ shuffled across cycles (the link to $s_m$ broken), plus $\beta z(s_m)$ planted to give a correlation of 0, 0.10 or 0.25; detection rate of the look's one-sided $p \le 0.05$. (c) P7-3: the same planted series through the timed-minus-scaled-always-on difference. 500 draws each, seed 20261208+80 | (a) and (b) at 0.05 or less with nothing planted | (b) detection below 0.20 at 0.25 (the looks cannot see even the high end) | descriptive |
| `flight_to_quality_vol` | failure:rates_falling | A flight to quality makes realised bond vol jump above the implied sold | Share of scoring sessions in `rates_falling`; $s_m$, implied and realised vol (contemporaneous) from 30 sessions before to 30 after 2011-08-08, 2020-03-09 and 2023-03-10 (the last outside training: vol only, no P&L) | the score not high just before these dates (a trailing-vol score cannot see a jump coming) | — (descriptive) | descriptive |
| `selloff_vol` | failure:rates_rising | In a sell-off or inflation shock realised vol stays above implied for months | $s_m$ inside and outside `rates_rising`, by period; the path of implied and realised vol through 2022 (outside training: vol only, no P&L); the share of scoring sessions in the regime | $s_m$ smaller inside, near or below 0 through 2022 | — (descriptive) | descriptive |
| `hiking_cycle_vol` | failure:hiking_cycle | Policy uncertainty in a hiking cycle is priced and realised at each meeting | Share of scoring sessions in `hiking_cycle`; $s_m$ inside and outside; the FOMC-day share of variance inside and outside | $s_m$ not larger inside | — (descriptive) | descriptive |
| `equity_stress_co_move` | failure:vol_spike | In an equity crash both premia lose together, so the diversification fails | $s_m$ against the E-mini `vrp` at the same session: correlation over all scoring sessions and inside `vol_spike`; the share of scoring sessions in `vol_spike`. The P&L side of this failure is the P8 row read after P7-1 | the two scores more correlated inside `vol_spike` than outside | — (descriptive) | descriptive |
| `correlation_regime_premium` | failure:stock_bond_corr_positive | When bonds stop hedging equities, holders hedge more of their bond risk with options, and realised vol rises | $s_m$ and the entry implied vol inside and outside `stock_bond_corr_positive`; the share of scoring sessions inside | implied higher inside; $s_m$ not clearly different | — (descriptive) | descriptive |
| `refinancing_wave_vol` | failure:refinancing | Refinancing waves make convexity hedgers trade duration in size and lift realised vol | Not measurable directly: no MBS duration or refinancing index is held. A rough stand-in from `DGS10`: sessions where the 10-year yield sits more than 100 bp below its trailing 504-session high (a refinancing incentive); realised ZB vol and $s_m$ inside and outside, and the share of scoring sessions inside. Labelled a stand-in in `eda.md` | realised vol higher inside, $s_m$ smaller | — (descriptive) | descriptive |

How the EDA's verdict on the card is read (fixed here):
- The **carry exists** if P7-1's net mean is above 0 with one-sided $p \le 0.05$.
- The **timing** is **supported** if P7-2's slope is above 0 with one-sided $p \le 0.05$ and P7-3's
  difference is above 0. It is **not supported** if both are ≤ 0, and otherwise **inconclusive at
  this power**.
- The **diversification** answer is the P8 correlation with IDEA-079's hedged P&L and the crash legs
  side by side. It is a description, not a test.
- Each look runs only if its own planted detection at the prior is at least 0.20 (the theme's stop
  line): row `power_at_prior` part (a) for P7-1, part (b) for P7-2 and P7-3. Otherwise the look stays
  unspent.

The recommendation (spec, conditioner, narrow, close, or build first: an options P&L model in the
native engine and TLT option data for the tradable form) follows in `eda.md` §8; the lead decides.
This EDA writes and runs no spec.

## 3. Standard panels

- **P1 signal and input audit** — required:
  - cycles with a straddle, and why a cycle has none (no ZB contract among ranks 0-1, a missing
    leg);
  - legs with a missing settle per cycle; settles below intrinsic (VA-010); the missing sessions
    stepped over;
  - the strike's distance from $F$ at entry; implied-vol failures (BAW not converging);
  - legs ending deep in the money (|K/F − 1| > 3%, where the European delta is least exact);
  - the parity discount against `DTB3`;
  - near-the-money rows with only a theoretical settle in the selection window;
  - the score's distribution and ACF.
- **P4 events, regimes and change over time** — required:
  - the owner's event list (anchors verified first) with the cycles inside each event window;
  - $s_m$, implied vol, realised vol and the entry premium by year;
  - the share of cycles in `rates_falling`, `rates_rising`, `hiking_cycle`, `vol_spike`,
    `stock_bond_corr_positive` and `zero_rates`.
- **P8 redundancy** — required:
  - `redundancy_ts` of $s_m$ (at $S_m$) against: the E-mini `vrp` (IDEA-079's score); `VIXCLS`;
    `T10Y2Y` (IDEA-045's gate); the 63-session change of `T10YIE` (IDEA-063's input); and the
    63-session change of `DGS10`.
  - **After P7-1 has run, and only on the training cycles:** the correlation of $\Pi_m$ (net of 1x
    costs) with IDEA-079's hedged P&L, once IDEA-079's EDA has written its monthly series.
    - Each OZB cycle is paired with the calendar month that holds most of its sessions.
    - The two books' crash legs are shown side by side (2011-08, 2013-06, 2020-03).
    - This answers the owner's question whether the Treasury premium diversifies the equity one.
      It decides nothing else, and it is not a look: it reads two series P7-1 and IDEA-079's P7-1
      have already read, and reports a correlation, not a mean.
    - If IDEA-079's series does not exist when this EDA concludes, the row says so and waits.
  - The share of each hold that falls in an auction week (IDEA-074), so a later spec knows the
    overlap.
- **P2 linear relation** — not used: no driver series; the score is the input itself.
- **P3 tails** — used inside the P7 looks (skew, worst cycle, crash legs), not as a separate panel:
  the tail of a short-volatility book is the result, not an input property.
- **P5 multi-asset rotation** — not used: one instrument.
- **P6 futures curve** — not used: the ZB future is read only as the forward, the hedge and the
  realised vol.

## 4. P7 predictive looks (counted; at most 3)

Each look is one signal-ledger row in family `carry` (evidence `novel`). It runs through
`knowledge.shared.eda.predictive.run_look` on the training period only (to 2021-12-31), with
`scope="time_series"`, `pooling="single"` and horizon 1 (one cycle).

- The cycle series are indexed on $S_m$: the score $s_m$ at $S_m$, and $\Pi_m$ placed at $S_{m+1}$
  (the session of $e_m$, after the hold ends). So `forward_returns` pairs $s_m$ with $\Pi_m$, and the
  clock cut at 2021-12-31 keeps exactly the cycles that ended by then.
- P7-1's and P7-3's statistics are means, not slopes. Each goes through the same `run_look`
  (declared, committed, counted once, cut at the clock, recorded), with the statistic replaced, for
  that call only, by the mean of its cycle series and its Newey-West $t$ (lag 1).
  - P7-1's series is $\Pi_m$ net of 1x costs.
  - P7-3's series is the timed book's cycle minus $\bar p$ times the always-on book's cycle, where
    $\bar p$ is the share of cycles the timed book sells (from about 2011-07).
- P7-2 is the tool's own slope of $\Pi_m$ on $s_m$, with its Newey-West $t$.
- Each look is run once, and only under the power rule of §2.
- Every look reports gross, 1x and 2x costs, the in-sample and out-of-sample halves, and the tail
  measures. The recorded statistic is the 1x-cost one on the whole training period.

- P7-1: does a short delta-hedged one-month at-the-money OZB straddle, sold every monthly expiry cycle and hedged with the ZB future, earn a positive mean hedged P&L per unit of notional net of 1x costs over the training cycles, horizon 1 cycles, time_series
- P7-2: does the entry score (the at-the-money American implied vol of the next expiry minus the trailing 21-session realised vol of its ZB future, at the expiry session before entry) predict the cycle's hedged short-straddle P&L per unit of notional net of 1x costs, horizon 1 cycles, time_series
- P7-3: does the timed book (sell only when the score is above its expanding median) earn more than the always-on book scaled to the same average exposure, cycle by cycle, net of 1x costs, horizon 1 cycles, time_series

## 5. Output

- `eda.md`: sections 1-8, and the close memo if the recommendation is close.
- `eda_results.json`.
- `data/`: the cycle straddle table for the training cycles (entry, legs, premium, hedge turnover and
  $\Pi_m$), and the descriptive tables.
- `eda_assets/*.png`.
- `p7_looks.json`, if a look runs.
- The `parents.yaml` entry for OZB, with its test.

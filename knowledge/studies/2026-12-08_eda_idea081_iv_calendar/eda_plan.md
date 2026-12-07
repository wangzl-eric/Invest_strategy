# EDA plan — IDEA-081 front-against-back implied-vol calendar on E-mini S&P options

*Written 2026-12-08 (researcher event-flows, plan goal G79, on the owner's ask "看看有没有 IV carry
trade" and IDEA-079's close). Committed and pushed **before** any data run (DX42, design §3a step 3).
Anything added after the first data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. The P7
predictive look reads the training period only, to 2021-12-31 (DX52). The calendar's P&L is the
target: it appears only in the P7 look and in the power check (with its own mean removed before a
planted one is added), never in a descriptive row.*

*Inputs.* (1) The E-mini S&P 500 option chain, lake `databento/options_chain/cme_*` (owner sign-off
WARN 2026-10-02), parent EW (end-of-month, European) for both legs, read point in time through
`alpha_research/quant_data/options/surface.py` (`prepare_options`, `attach_forwards`,
`attach_rates`) and `black76.py`, following the sign-off's notes: contracts identified by
(underlying, expiration, strike, type), never by instrument id; the expiry-day settle (a 15:00 CT
fixing) is never used. Open interest by expiry for the `who` row (EW and the quarterly ES parent).
(2) The ES futures chain (forwards and hedges), lake `databento/futures_chain` root ES. (3) The
WP-1.2 IV features, lake `features/options/iv_cm/cme_es/1d` (`atm_iv_30`, `rv_21`, `term_slope`),
keyed by availability date. (4) FRED `VIXCLS`, `VXVCLS` (VIX3M) and `T10Y2Y`, PIT, for P8. (5) Regime
states from `alpha_research/signals/regimes.py`. (6) The owner's event list
(`knowledge/shared/eda/events.yaml`).

*What was already seen before this plan:* all of IDEA-079's EDA on the same chain (the front
straddle's monthly P&L, its beta 0.145 to the ES return and alpha −0.4 bp, the IV features' trace
rows, the crash legs; `knowledge/studies/2026-12-08_eda_idea079_iv_carry/eda.md`), and, for this
card, the counts of listed EW expiry months with a settle on six dates. No back-month option price,
implied vol or calendar P&L has been read.

**Fixed definitions (used by every row below).**

- *Month $m$.* A calendar month from 2010-07, the same clock as IDEA-079: $E_m$ = the first session
  of month $m$ (entry); $X_m$ = the second-to-last session of month $m$ (exit). The front EW option
  expires on the last session of month $m$, so no leg is held on an expiry day.
- *Calendar $m$.* At $E_m$: the strike $K_m$ = the listed strike nearest the front forward
  $F^1_{E_m}$ among strikes where both the front (month $m$) and the back (month $m+1$) EW call and
  put have a settle (ties go to the lower strike). Short one front call and one front put; long $k_m$
  back calls and $k_m$ back puts at $K_m$, with $k_m = \mathcal{V}^1 / \mathcal{V}^2$, the front
  straddle's Black-76 vega over the back straddle's at $E_m$ (each from its own legs' implied vols,
  `black76.black76_vega`), fixed for the month. If any of the four legs has no settle at $E_m$, month
  $m$ has no trade (counted in P1).
- *Forwards and hedges.* Each leg's forward is the settle of the ES future it settles into (else the
  put-call-parity forward, as in `surface.attach_forwards`); the two legs share a future in most
  months and use two futures when the back expiry settles into the next quarterly. At each session
  $t$ from $E_m$ to the session before $X_m$, each future $u$ holds $h^u_t$ = minus the calendar's
  Black-76 forward delta in $u$ (front: $+(\Delta^c + \Delta^p)$; back: $-k_m(\Delta^c + \Delta^p)$),
  from each leg's own implied vol at $t$'s settle. A leg with no settle on a session keeps its last
  settle and delta (counted in P1).
- *Hedged P&L of month $m$, per unit of notional.* $\Pi_m = \frac{1}{F^1_{E_m}} \sum_t \left[
  -(V^1_{t+1} - V^1_t) + k_m (V^2_{t+1} - V^2_t) + \sum_u h^u_t (F^u_{t+1} - F^u_t) \right]$ over
  $t = E_m, \dots, X_m - 1$, with $V^i = C^i + P^i$ at the settles. No financing (stated, not
  modelled). In bp of notional.
- *Costs.* Options: 1 tick (0.25 index points) per option per trade, so a calendar costs
  $4(1 + k_m)$ ticks to open and close. Futures: half a tick (0.125 points) per future traded, on
  $|h^u_t - h^u_{t-1}|$ for each future, plus the opening and closing hedge. **1x** is that; **2x**
  doubles both. Gross, 1x and 2x are shown side by side. The same convention as IDEA-079.
- *ES return of month $m$.* $r_m = F^1_{X_m} / F^1_{E_m} - 1$, the front leg's future over the same
  hold, in bp.
- *Alpha after the ES return.* The intercept $\alpha$ of $\Pi_m = \alpha + \beta r_m + e_m$ by OLS
  over the months read, with a Newey-West $t$ (lag 1). In bp a month.
- *Entry quantities (descriptive, entry prices only).* $\sigma^1$, $\sigma^2$ = the front and back
  straddles' implied vols at $E_m$ (mean of call and put); $T^1, T^2$ in years; the implied forward
  vol of the back month $\sigma^f = \sqrt{(\sigma_2^2 T^2 - \sigma_1^2 T^1)/(T^2 - T^1)}$; the
  calendar's entry cost $k_m V^2 - V^1$ in bp of notional; `rv_21` of the IV features at the session
  before $E_m$.
- *Samples.* Training 2010-07 to 2021-12 (138 months; P7 reads only these). Within it,
  **in-sample** 2010-07 to 2016-12 and **out-of-sample** 2017-01 to 2021-12: no rule here fits a
  parameter, so the two halves are the same rule read on two periods, shown side by side for every P7
  number. 2022-01 to 2025-09 is not read by the look.
- *Tail measures (owner: not Sharpe only).* For the book: mean, sd and annualised Sharpe of the
  monthly series; max drawdown and Calmar on its cumulative sum; skew; the worst month; the crash
  legs, month 2018-02 (2018-02-05) and month 2020-03 (2020-03-09 to 2020-03-23), in bp of notional
  and in months of average carry lost; beta and correlation with $r_m$; correlation with IDEA-079's
  front straddle month by month.
- *Prior, for the power row (the card's written prior).* Alpha after the ES return, net of 1x
  costs: **−3 bp a month** (range −8 to +2); gross about +5 (range 0 to +10).

## 1. Economic chain

- **Who:** protection buyers who roll short-dated index puts (pension plans, insurers,
  structured-product desks, funds with drawdown limits); dealers short that front gamma.
- **Pressure:** dealers charge for the front gamma and jump risk they cannot hedge: the front
  at-the-money implied vol stands above the vol the index has just realised.
- **Trace:** the implied curve slopes up in calm markets (back above front) and inverts in stress;
  the calendar's vega ratio and entry cost are stable enough to trade every month, and its costs are
  small next to the premium it sells.
- **Returns:** the vega-neutral calendar, held every month, earns a positive alpha after the ES
  return, net of 1x costs (P7-1), with its raw mean, beta and tail beside it.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `front_put_open_interest` | who | Protection buyers hold their puts mostly at the front | Open interest of the E-mini S&P option parents (EW and ES) on the session before $E_m$: put open interest in expiries up to 35 days out against 36 to 70 days out, by year and over the sample | front bucket larger in most years | front bucket smaller in most years | descriptive |
| `front_gap` | pressure | The front implied vol stands above the vol just realised | $\sigma^1 - $ `rv_21` at entry: share of months above 0, mean and median, by year and by regime | share above 70%, mean 2 to 5 vol points | share below 50% | descriptive |
| `curve_up_in_calm` | trace | The implied curve slopes up in calm markets and inverts in stress | $\sigma^2 - \sigma^1$ and $\sigma^f - \sigma^1$ at entry: share of months above 0; the share inside and outside `vol_spike` and `high_vol` | above 0 in 75% to 95% of months, the inversions mostly inside stress | — (descriptive) | descriptive |
| `vega_ratio_and_costs` | trace | The calendar is a stable monthly trade with costs small next to the premium | $k_m$ distribution; entry cost $k_m V^2 - V^1$ in bp; the 1x and 2x costs (option ticks and the measured hedge turnover, which uses deltas, not P&L) in bp of notional by year; costs over the front premium | $k_m$ 0.6 to 0.8; 1x costs 6 to 10 bp a month | 1x costs above 15 bp a month (the prior's high-end gross alpha cannot cover them) | descriptive |
| `p7_1_calendar_alpha` | returns | The calendar earns after the ES return and after costs | P7-1 (§4) | alpha net of 1x costs above 0 | alpha ≤ 0 | predictive |
| `power_at_prior` | returns | The look can detect the prior | Synthetic, from the real training series: months drawn with replacement as pairs $(\Pi_m$ net of 1x, $r_m)$, with the fitted intercept removed (never printed or stored) and a planted alpha added: 0, the prior −3 bp, the high end +2 bp, and +8 bp as a reference; detection rate of one-sided Newey-West $t \ge 1.645$ on the intercept. 500 draws, seed 20261208+81 | at 0.05 or less with nothing planted | — (the rule below reads it) | descriptive |
| `vol_spike_and_crash_legs` | failure:vol_spike | A vol shock pushes this month's realised vol far above the front implied | `vol_spike` share of sessions; `atm_iv_30`, `rv_21` and `term_slope` around 2018-02-05 and 2020-03, from 30 sessions before to 30 after; $\sigma^1, \sigma^2$ at the entries of 2018-02 and 2020-03; the crash legs' P&L is reported with the P7 look | the curve upward-sloping at both entries (the calendar cannot see a jump coming) | — (descriptive) | descriptive |
| `high_vol_curve` | failure:high_vol | In high vol the front rises above the back | $\sigma^2 - \sigma^1$ at entry inside and outside `high_vol`; share of entries inside `high_vol` | smaller (or negative) inside | — (descriptive) | descriptive |
| `bear_share` | failure:equity_bear | In bear markets realised vol stays high | Share of entries inside `equity_bear`; $\sigma^1 - $ `rv_21` inside and outside | share 5% to 20% | — (descriptive) | descriptive |
| `crowding_front` | failure:post_2021 | Short-dated option selling compresses the front premium against the back | $\sigma^1 - $ `rv_21` and $\sigma^2 - \sigma^1$ at entry by period (2010-2016, 2017-2021, 2022-2025-09) | front gap smaller after 2021 | — (descriptive) | descriptive |
| `entry_curve_inversion` | failure:curve | An inverted curve at entry marks stress priced at the front | Entries with $\sigma^2 < \sigma^1$: count, years, and their regime states | few entries (5% to 15%) | — (descriptive) | descriptive |

How the EDA's verdict on the card is read (fixed here): the **calendar earns after the market** if
P7-1's alpha net of 1x costs is above 0 with one-sided $p \le 0.05$; **not supported** if it is ≤ 0;
otherwise **inconclusive at this power**. The look runs only if `power_at_prior` detects the prior
(−3 bp) at least 0.20 of the time (the theme's stop line); otherwise it stays unspent and the
recommendation is close. The recommendation (spec, conditioner, narrow, close, or build first: an
options P&L model in the native engine) follows in `eda.md` §8; the lead decides. This EDA writes
and runs no spec.

## 3. Standard panels

- **P1 signal and input audit** — required: months with a calendar (and why a month has none); legs
  with a missing settle per month; the forward source of each leg at entry; months whose legs settle
  into two futures; implied-vol inversion failures; the strike's distance from each forward at entry;
  $k_m$'s distribution.
- **P4 events, regimes and change over time** — required: the owner's event list (anchors verified
  first) with the months inside each event window; $\sigma^1$, $\sigma^2$, `rv_21` and the entry cost
  by year; the share of entries in `vol_spike`, `high_vol`, `equity_bear`, `post_2021`.
- **P8 redundancy** — required: `redundancy_ts` of the entry slope $\sigma^2 - \sigma^1$ (monthly, at
  $E_m$) against the WP-1.2 `term_slope`, IDEA-047's inversion (VIXCLS / VXVCLS), the VIX level and
  T10Y2Y; the holds are IDEA-079's (same months), so their overlap with IDEA-076's expiration weeks
  and IDEA-077's turn window is IDEA-079's (24% and 29%), cited, not recomputed.
- **P2 linear relation** — not used: no driver series and no score.
- **P3 tails** — inside the P7 look (skew, worst month, crash legs), not a separate panel.
- **P5 multi-asset rotation** — not used: one instrument.
- **P6 futures curve** — not used: the futures are read only as forwards and hedges.

## 4. P7 predictive looks (counted; at most 3, one declared)

One look, one signal-ledger row in family `carry` (evidence `novel`), through
`knowledge.shared.eda.predictive.run_look` on the training period only (to 2021-12-31), with
`scope="time_series"`, `pooling="single"`, horizon 1 (one month). The monthly series are indexed on
the session before $E_m$, with $\Pi_m$ and $r_m$ placed at the next month's same session, so
`forward_returns` pairs each month with its own hold and the clock cut at 2021-12-31 keeps exactly
the months that ended by then. The statistic is not the tool's slope: it is replaced, for that call
only, by the alpha after the ES return (intercept of $\Pi_m$ net of 1x on $r_m$, Newey-West $t$, lag
1). Run once, only under the power rule of §2. The look reports, beside the recorded statistic: the
raw mean gross, 1x and 2x; $\beta$; the in-sample and out-of-sample halves; the tail measures; the
correlation with IDEA-079's front straddle. The recorded statistic is the 1x alpha on the whole
training period.

- P7-1: does the vega-neutral E-mini calendar (short this month's ATM straddle, long next month's at the same strike, both delta-hedged), held every month, earn a positive alpha after the ES future's return over the same hold, net of 1x costs, over the training months, horizon 1 months, time_series

## 5. Output

`eda.md` (sections 1-8 and the close memo if the recommendation is close), `eda_results.json`,
`data/` (the monthly calendar table with entry, legs, $k_m$, implied vols, hedge turnover, costs and
$\Pi_m$; descriptive tables), `eda_assets/*.png`, `p7_looks.json` if the look runs.

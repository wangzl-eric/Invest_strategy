# EDA plan — IDEA-082 the ES straddle that expires on a scheduled release day

*Written 2026-12-08 (researcher event-flows, plan goal G80, on the owner's ask "vix 或者SPY options做event
driven IV carry 可以吗" and "开吧"). Committed and pushed **before** any data run (DX42, design §3a step
3). Anything added after the first data run goes into `eda.md` marked post hoc, never back into this
plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7
predictive look reads the training period only, to 2021-12-31 (DX52). The straddle's P&L (and the
realised move that drives it) is the target: it appears only in the P7 looks and in the power check
(with the fitted mean or intercept removed before a planted one is added, never printed), never in a
descriptive row.*

*Inputs.* (1) The E-mini S&P 500 option chain, lake `databento/options_chain/cme_*` (owner sign-off
WARN 2026-10-02): the weekly parents (EW1-EW4, E1A-E5A, E1B-E5B, E1C-E5C, E1D-E5D) and the
end-of-month parent EW, all European and PM-settled into the quarterly future, read point in time
through `alpha_research/quant_data/options/surface.py` and `black76.py`, contracts identified by
(underlying, expiration, strike, type); the expiry-day option settle is never used. Cleared volume
per strike for the `who` row. (2) The ES futures chain, lake `databento/futures_chain` root ES (the
forward, the hedge and the expiry value). (3) The lake's macro calendar,
`official/events/us_macro/native`, scheduled releases only (FOMC decisions, CPI, payrolls). (4) The
WP-1.2 IV features, lake `features/options/iv_cm/cme_es/1d` (`atm_iv_30`). (5) Regime states from
`alpha_research/signals/regimes.py`. (6) The owner's event list (`knowledge/shared/eda/events.yaml`).
(7) FRED `VIXCLS`, PIT, for P8.

*What was already seen before this plan:* the release dates of the macro calendar and the expiry
dates listed per option parent (to count events: 218 event days in training, NFP 134, CPI 43, FOMC
41; 117 after); IDEA-079's and IDEA-081's EDAs on the same chain (monthly holds); IDEA-075's EDA on
the same release days (ETF returns). No option price, implied vol or P&L of a one-session straddle
has been read.

**Fixed definitions (used by every row below).**

- *Event day $t$.* A session that holds a scheduled payrolls (NFP), CPI or FOMC decision release in
  the lake's calendar (scheduled rows only) and on which at least one ES-family weekly or
  end-of-month option expires. If two parents expire on $t$, the one with more strikes settled at
  $t-1$ (ties: the first in the parents table). An NFP and a CPI on the same day count once (type
  "both").
- *Ordinary expiry day.* A session $t$ in the same span on which an ES-family weekly or end-of-month
  option expires and no scheduled NFP, CPI or FOMC release falls. Built exactly like an event day.
- *Straddle of day $t$.* At the settle of $t-1$ (the last session before $t$ with a futures settle):
  the call and put of that expiry at the listed strike $K$ nearest the forward $F_{t-1}$ (the settle
  of the future the option settles into), among strikes where both settle at $t-1$; ties go to the
  lower strike. Short one call and one put. If either leg has no settle at $t-1$, day $t$ has no
  trade (counted in P1).
- *Hedge.* At $t-1$, $h = \Delta^c + \Delta^p$ futures (Black-76 forward deltas from each leg's own
  implied vol at the $t-1$ settle), held to the settle of $t$.
- *Expiry value.* $|F_t - K|$, with $F_t$ the settle on $t$ of the future the option settles into: the
  PM fixing that settles these options is taken in the same 15:00 CT window as the futures settle,
  and the fixing itself is not in the lake.
- *Hedged P&L of day $t$, per unit of notional.* $\Pi_t = \frac{1}{F_{t-1}}\left[V_{t-1} - |F_t - K|
  + h (F_t - F_{t-1})\right]$, $V = C + P$ at the $t-1$ settles. In bp of notional.
- *Costs.* 1 tick (0.25 index points) on each option at entry (0.5 points); half a tick (0.125) to
  close the future an in-the-money leg is exercised into; half a tick per future on $|h|$ to open and
  again to close the hedge. **1x** is that; **2x** doubles it. Gross, 1x and 2x side by side.
- *ES return of day $t$.* $r_t = F_t / F_{t-1} - 1$, in bp.
- *Alpha after the ES return.* The intercept of $\Pi_t = \alpha + \beta r_t + e_t$ by OLS over the
  days read, Newey-West $t$ (lag 1). In bp per event.
- *Entry quantities (descriptive, entry prices only).* The implied move $V_{t-1} / F_{t-1}$ in bp;
  the straddle's implied vol $\sigma_{t-1}$ (mean of the two legs, annualised); the local baseline,
  the median $\sigma$ of the ordinary expiry days in the 20 sessions before $t-1$; cleared volume
  of the expiring expiry at $t-1$ (all strikes).
- *Samples.* Training 2010-07 to 2021-12 (P7 reads only these). Within it, **in-sample** 2010-07 to
  2016-12 and **out-of-sample** 2017-01 to 2021-12: no rule fits a parameter, so the halves are the
  same rule on two periods, shown side by side for every P7 number. Most CPI and FOMC events fall in
  the second half (Wednesday weeklies), so each look also reports by release type.
- *Tail measures (owner: not Sharpe only).* Mean, sd, $t$; the per-event Sharpe and an annualised
  figure at the events' own rate (about 19 a year in training); max drawdown and Calmar on the
  cumulative sum; skew; the five worst events with their dates and types; the events inside the
  crash months 2018-02 and 2020-03; beta and correlation with $r_t$.
- *Prior, for the power row (the card's written prior).* P7-1: a mean of **8% of each event
  straddle's premium, gross** (range 0 to 16%), so about +3 bp per event net of 1x, the alpha about
  the same. P7-2: the event day earns **4% of its premium more** than an ordinary expiry day (range 0
  to 10%).

## 1. Economic chain

- **Who:** hedgers who must be protected over a known release buy the option that expires on the
  release day; dealers short that option cannot hedge the release-day gap.
- **Pressure:** the expiring option on a release day is priced at a higher implied vol than the
  same kind of option on an ordinary expiry day nearby, and trades more.
- **Trace:** implied vol falls once the release resolves (Beber & Brandt 2006): the 30-day ATM vol
  drops on release days more than on ordinary days.
- **Returns:** the short, hedged straddle held through the release earns a positive alpha after the
  ES return, net of 1x costs (P7-1), and earns more than the same straddle on ordinary expiry days
  (P7-2). The tail is reported with each.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `event_volume` | who | Hedgers trade the expiring option more on release days | Cleared volume of the expiring expiry at $t-1$ (all strikes): event days over the median of the ordinary expiry days in the 20 sessions before; median by release type and by year | ratio above 1.2 in most years | ratio below 1.0 in most years | descriptive |
| `event_iv_premium` | pressure | The release day's expiring option is priced richer than an ordinary day's | $\sigma_{t-1}$ minus the local baseline (vol points), and the implied move in bp, event days against ordinary days; by release type, year and regime | event minus baseline above 0 on more than 70% of events | above 0 on fewer than 50% | descriptive |
| `vol_crush` | trace | Implied vol falls once the release resolves | Change in `atm_iv_30` from $t-1$ to $t$ (vol points): event days against ordinary expiry days, mean and share below 0; by release type | event days fall more (mean difference below 0) | event days fall less | descriptive |
| `costs_vs_premium` | trace | The costs are small next to the premium sold | The 1x and 2x costs in bp of notional (ticks and the measured hedge size, which uses deltas, not P&L) against the implied move, by year | 1x costs under 6% of the implied move | 1x costs above 12% of the implied move (above the prior's high end of premium kept, 16%, less a margin) | descriptive |
| `p7_1_event_alpha` | returns | The event straddle earns after the ES return and after costs | P7-1 (§4) | alpha net of 1x above 0 | alpha ≤ 0 | predictive |
| `p7_2_event_vs_ordinary` | returns | The release session pays more than an ordinary expiry session | P7-2 (§4) | difference above 0 | difference ≤ 0 | predictive |
| `power_at_prior` | returns | The looks can detect the prior | Synthetic, from the real training series, 500 draws each, seed 20261208+82. (a) P7-1: events drawn with replacement as pairs ($\Pi_t$ net 1x, $r_t$), fitted intercept removed (never printed or stored), planted alpha = 0, 8% and 16% of each event's premium; detection of one-sided NW $t \ge 1.645$ on the intercept. (b) P7-2: events and ordinary days each drawn with replacement within their group, each group's mean removed, planted difference = 0, 4% and 10% of each event's premium on the event rows; detection of one-sided NW $t \ge 1.645$ on the slope on the event indicator | (a) and (b) at 0.05 or less with nothing planted | — (the rule below reads it) | descriptive |
| `surprise_and_crash_legs` | failure:vol_spike | Surprise releases move the index far beyond the priced move | Share of event days whose $t-1$ sits in `vol_spike`; the implied move inside and outside; the event days inside 2018-02 and 2020-03 listed with their implied moves (their P&L is reported with the looks); the owner's anchors that fall on a release day | the implied move larger inside (the market prices the stress) | — (descriptive) | descriptive |
| `high_vol_events` | failure:high_vol | In high vol every release moves the index more | Share of event days in `high_vol`; event minus baseline vol inside and outside | event premium not larger inside | — (descriptive) | descriptive |
| `bear_events` | failure:equity_bear | In bear markets releases are read for recession | Share of event days in `equity_bear`; event minus baseline vol inside and outside | share 2% to 15% | — (descriptive) | descriptive |
| `crowding_events` | failure:post_2021 | Short-dated selling after 2021 compresses the event premium | Event minus baseline vol and the implied move by period (2010-2016, 2017-2021, 2022-2025-09) | event premium smaller after 2021 | — (descriptive) | descriptive |
| `moved_releases` | failure:moved | A release moved or cancelled after the trade is set | Scheduled releases with no option expiring that day, by type and year; the releases of 2013-10 and 2020-03 in the calendar, and whether each was held on its scheduled day | few, concentrated in 2013-10 and 2020-03 | — (descriptive) | descriptive |

How the EDA's verdict on the card is read (fixed here): the **event premium exists** if P7-1's alpha
net of 1x is above 0 with one-sided $p \le 0.05$; it is **specific to the release** if P7-2's
difference is also above 0 with one-sided $p \le 0.05$; **not supported** if P7-1 ≤ 0; otherwise
**inconclusive at this power**. Each look runs only if its own planted detection at the prior (row
`power_at_prior`, (a) for P7-1, (b) for P7-2) is at least 0.20 (the theme's stop line); otherwise it
stays unspent. If neither clears, the recommendation is close. The recommendation (spec,
conditioner, narrow, close, or build first: an options P&L model in the native engine and an owner
decision on the IC half-life gate for one-session premia) follows in `eda.md` §8; the lead decides.
This EDA writes and runs no spec.

## 3. Standard panels

- **P1 signal and input audit** — required: event days per type and year (with and without an
  expiring option, and why a day has no trade); the parent chosen; the forward source; implied-vol
  inversion failures at $t-1$; the strike's distance from the forward; time to expiry at entry; the
  ordinary expiry days per year and weekday; NFP-CPI same-day collisions.
- **P4 events, regimes and change over time** — required: the owner's event list (anchors verified
  first) and which anchors fall on or the session after a release day; the implied move and the event
  minus baseline vol by year and type; the share of event days in `vol_spike`, `high_vol`,
  `equity_bear`, `post_2021`.
- **P8 redundancy** — required: `redundancy_ts` of the event minus baseline vol (per event) against
  the VIX level (VIXCLS), `atm_iv_30` and the release type dummies; the overlap of event days with
  IDEA-075's announcement sessions (identical by construction: same calendar), IDEA-076's
  expiration weeks and IDEA-077's turn window.
- **P2 linear relation** — not used: no driver series.
- **P3 tails** — inside the P7 looks, not a separate panel.
- **P5 multi-asset rotation** — not used: one instrument.
- **P6 futures curve** — not used: the future is read only as forward, hedge and expiry value.

## 4. P7 predictive looks (counted; at most 3, two declared)

Each look is one signal-ledger row in family `carry` (evidence `novel`), through
`knowledge.shared.eda.predictive.run_look` on the training period only (to 2021-12-31), with
`scope="time_series"`, `pooling="single"`, horizon 1 (one session). The series are indexed on the
entry session $t-1$, with $\Pi_t$ (and $r_t$) placed at $t$, so `forward_returns` pairs each entry
with its own session and the clock cut at 2021-12-31 keeps exactly the days that ended by then.
P7-1's statistic is replaced, for that call only, by the alpha after the ES return (intercept of
$\Pi_t$ net 1x on $r_t$, Newey-West $t$ lag 1). P7-2 is the tool's own slope of $\Pi_t$ net 1x on an
indicator (1 on event days, 0 on ordinary expiry days) over both sets of days, which is the
difference of their means, with its Newey-West $t$. Each runs once, only under the power rule of §2.
Each reports, beside the recorded statistic: the raw mean gross, 1x and 2x; $\beta$; the in-sample and
out-of-sample halves; by release type; the tail measures. The recorded statistic is the 1x one on
the whole training period.

- P7-1: does selling the ES straddle that expires on a scheduled NFP, CPI or FOMC day, at the prior session's settle, delta-hedged and held to expiry, earn a positive alpha after the ES return over that session, net of 1x costs, over the training events, horizon 1 sessions, time_series
- P7-2: does the hedged straddle held through a scheduled release session earn more than the same straddle held through an ordinary expiry session, net of 1x costs, over the training sessions, horizon 1 sessions, time_series

## 5. Output

`eda.md` (sections 1-8 and the close memo if the recommendation is close), `eda_results.json`,
`data/` (the per-day straddle table for event and ordinary expiry days with entry, legs, implied
move, hedge, costs and $\Pi_t$; descriptive tables), `eda_assets/*.png`, `p7_looks.json` if a look
runs.

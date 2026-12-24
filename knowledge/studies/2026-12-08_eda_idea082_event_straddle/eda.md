# EDA — IDEA-082 the ES straddle that expires on a scheduled release day

*2026-12-08, researcher event-flows, plan goal G80. Source: the owner's ask "vix 或者SPY options做event
driven IV carry 可以吗" and "开吧". Plan: `eda_plan.md`, committed and pushed before any data run
(062d5b6).*

> **Note 2026-12-24:** the pass chance and power numbers here were abolished on 2026-12-21 (DX165) and are history, not a reason. IDEA-082, reason in force: the release-day form shows no gain that can be told from zero, and from 2012 on it keeps nothing.

> Which day: `high_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. By the own day the implied move and the premium inside are a little larger; the reading is the same. (Line added 2026-12-24.)

*Files:*
- straddles: `event_straddles.py` → `data/event_straddles.csv` (1,997 expiry days, 2010-07 to
  2025-09: 329 release days, 1,668 ordinary);
- checks: `checks.py` → `eda_results.json`;
- panels: `run_panels.py` → `data/panels.json` and `eda_assets/event_iv_premium.png`;
- looks: `run_looks.py` → `p7_looks.json` (ledger rows 44 and 45); the figures each look reports
  beside its statistic: `look_details.py` → `data/look_details.json` and
  `eda_assets/p7_cumulative.png`.

*Descriptive rows read to 2025-09-30. The straddle's P&L was read only by the power check (mean or
intercept removed, never printed) and then by the two counted looks, on training data to
2021-12-31.*

**The answer in one paragraph.** The release day is priced as the thesis says:
- The ES option that expires on a payrolls, CPI or FOMC day is priced at **+5.8 vol points** over
  the ordinary expiry days of the month before (median +3.9), on 82% of release days. Its implied
  move is 86 bp against 74 bp.
- Implied vol falls after the release: the 30-day ATM vol drops 0.25 points on release days and
  rises 0.04 on ordinary days.
- Costs are small next to the premium: 1x is 3.5% of the implied move.

But the premium is mostly paid back by the move:
- Over the 213 training release days, selling the straddle kept **+6.4 bp gross per event**: 8.5%
  of the premium, the card's prior. Net of 1x costs it kept **+3.5 bp**. The alpha after the ES
  return is **+3.6 bp, $t$ = 0.96, one-sided $p$ = 0.17** (P7-1).
- It earns **6.6 bp more** than the same straddle on an ordinary expiry day ($t$ = 1.45,
  $p$ = 0.074; P7-2). Ordinary one-session straddles lose 3.1 bp net.
- The halves split: **+9.4 bp net in 2010-2016 ($t$ 1.5) and −0.6 bp in 2017-2021 ($t$ −0.1)**.
  The whole gain is the first 21 events, 2010-2011; from 2012 on it is −0.8 bp (post hoc).
  At 2x costs the whole training period keeps +0.6 bp.

Both looks are inconclusive at this power (P7-1 was powered 0.46 at the prior, P7-2 0.20). The
out-of-sample half earns nothing, so the EDA recommends **close**.

## 1. Economic logic

A hedger who must be protected over a known release buys the option that expires on the release
day: it is the cheapest claim that covers exactly that gap. The dealer short that option cannot
hedge the gap by trading futures before it, so it charges for it. Andersen, Fusari & Todorov (2017)
measure that charge in the weekly S&P options; Beber & Brandt (2006) show implied vol falls once the
release resolves.

Selling that straddle at the prior settle, delta-hedged and held to expiry, collects the charge
minus the realised gap. Its beta to the index is near zero, so the alpha after the ES return should
be close to the raw P&L. The card tests this on ES options because SPY options (OPRA) and VIX
futures are not in the lake.

It would fail:
- when a release surprises far beyond the priced move (`vol_spike`);
- in high vol, when every release moves the index more (`high_vol`);
- in bear markets, when releases are read for recession (`equity_bear`);
- under crowding, when short-dated selling after 2021 compresses the premium (`post_2021`);
- when a release is moved or cancelled after the trade is set (not measurable by a proxy).

## 2. Implications: results

| check | link | result | key numbers |
|---|---|---|---|
| `event_volume` | who | not measurable | The lake's weekly parents carry cleared volume on only 24% of days; the ratio cannot be formed (post hoc note 1). |
| `event_iv_premium` | pressure | **holds** | Release-day implied vol over the local baseline: +5.8 vol points mean, +3.9 median, above 0 on 82% of 327 events. CPI +7.6, FOMC +6.8, NFP +4.7. Implied move 85.9 bp on release days, 74.2 on ordinary days. |
| `vol_crush` | trace | **holds** | 30-day ATM vol from $t-1$ to $t$: −0.25 vol points on release days (65% fall), +0.04 on ordinary days (54% fall); difference −0.28. NFP −0.33, FOMC −0.15, CPI −0.12. |
| `costs_vs_premium` | trace | **holds** | 1x costs 2.35 bp (2x 4.70) against an 85.9 bp implied move: 3.5%. Falling from 5.4% (2010) to 1.2% (2025) as the index rose. Mean hedge 0.04 futures per straddle. |
| `p7_1_event_alpha` | returns | undecided | Alpha after the ES return, net 1x: +3.56 bp per event, $t$ 0.96, $p$ 0.168, 213 events; BH-adjusted 0.67 (ledger 44). |
| `p7_2_event_vs_ordinary` | returns | undecided | Release minus ordinary, net 1x: +6.57 bp, $t$ 1.45, $p$ 0.074, 1,086 days; BH-adjusted 0.50 (ledger 45). |
| `power_at_prior` | returns | **holds** | P7-1: detection 0.066 at 0, **0.456** at 8% of premium (prior), 0.896 at 16%. P7-2: 0.054 at 0, **0.202** at 4% (prior), 0.472 at 10%. |
| `surprise_and_crash_legs` | failure:vol_spike | **holds** | 6.4% of release days sit in `vol_spike`; the implied move there is 143 bp against 82 outside: the market prices the stress. |
| `high_vol_events` | failure:high_vol | undecided | 13.7% of release days in `high_vol`; premium +11.6 vol points inside, +4.9 outside (the plan expected no larger inside). |
| `bear_events` | failure:equity_bear | undecided | 1.8% of release days (6) in `equity_bear`, below the plan's 2% to 15%; premium +12.3 inside. |
| `crowding_events` | failure:post_2021 | undecided | Premium +3.5 vol points (2010-2016), +4.3 (2017-2021), **+9.2 (2022-2025-09)**: larger after 2021, not smaller. |
| `moved_releases` | failure:moved | listed | 487 scheduled releases, 7 unscheduled rows (the 2020-03 emergency FOMCs). 152 scheduled releases have no expiring option, mostly CPI and FOMC before 2017 (the chain's Wednesday weeklies start then). The 2013 shutdown moved NFP to 10-22. |

*Intuition, row by row.*
- **pressure:** At the training mean forward of 2,525, a release-day straddle expiring the next
  session is priced at about 75 bp, 19 index points. An ordinary day's is priced at about 15 vol
  points; the release day's at about 18 (training means). That 3 to 4 point gap is what the card
  sells.
- **trace:** On a release day the market's 30-day vol falls a quarter of a point once the number is
  out. On an ordinary day it does not move. The release premium is resolved, as Beber & Brandt find.
- **costs:** Two option ticks (0.5 points) plus a little for the exercised future is about 0.75
  index points, 2.9 bp at a 2,525 index, under 4% of the premium. Costs are not what eats the trade.
- **power:** Draw the 213 training events with replacement, the intercept removed, and plant 8% of
  each event's premium. The look's $t$ clears 1.645 in 46% of draws: a coin flip. With nothing
  planted it clears 7%, so the test is fair. It would need 16% of the premium to clear 90% of the
  time.

## 3. Standard panels

**P1 signal and input audit.**
- 1,997 expiry days from 2010-07 to 2025-09; 1,993 trade. Four have no chain at $t-1$: three
  ordinary days and 2023-04-07, the NFP released on Good Friday.
- Release days by type: NFP 178, CPI 79, FOMC 65, CPI and FOMC the same day 6. By year 7 (2010) to
  31 (2023-2024); 12 to 15 a year before 2017, 21 to 31 after, when the chain's Monday and Wednesday weeklies start.
- Ordinary days by year: 17 (2010) to 221 (2024). By weekday: Friday 480, Monday 410, Wednesday 363,
  Tuesday 214, Thursday 198.
- Parent chosen: the Friday weeklies EW1-EW4 and EW month-end most often (797), then the Wednesday
  E1C-E5C (450), Monday E1A-E5A (408), Tuesday (172) and Thursday (166).
- Every forward comes from the future the option settles into; no implied-vol inversion failed.
- The strike sits a median 3.4 bp from the forward (at most 22.7 bp).
- Time to expiry at entry: 1 day on 1,498 days, 3 days (Friday to Monday) on 379, 2 to 4 days on
  the rest (holidays).
- One release day (2010-07-02) lacks a local baseline (no ordinary expiry in the 28 days before).

**P4 events, regimes and change over time.**
- 12 of the owner's 17 anchors from 2010 on verify on ES returns. Five fall on or the session after
  a release day: the US downgrade (2011-08-08, the Monday after NFP), volmageddon (2018-02-05, the
  Monday after NFP), the first hike of 2022 (FOMC 2022-03-16), SVB (2023-03-10, NFP) and the yen
  carry unwind (2024-08-05, the Monday after NFP).
- Implied move on release days, mean by year: 111 bp (2010), 36 (2017, the low), 119 (2020), 148
  (2022, the high), 97 (2025). By type: CPI 92, FOMC 87, NFP 83.
- Premium over the local baseline by year: +0.5 vol points (2010), +1.2 (2017), +7.9 (2020), +12.8
  (2022), +7.6 (2025).
- Release days in `vol_spike` 6.4%, `high_vol` 13.7%, `equity_bear` 1.8%, `post_2021` 43%.
- Figure: `eda_assets/event_iv_premium.png` (implied vol of each one-session straddle, release days
  by type over ordinary days; and the premium over the local baseline per release).

**P8 redundancy.** The release premium (per event) against what other series already read:
- the VIX level: correlation 0.40 in levels and 0.39 in changes;
- WP-1.2's `atm_iv_30`: 0.46 and 0.51;
- NFP and FOMC dummies: −0.15 and +0.06.

Together they explain 26% of its variance: the premium is mostly its own series, larger when vol
is high.

Overlap with other cards of the theme:
- IDEA-075's announcement sessions: 100% (the same calendar, by construction);
- IDEA-076's expiration weeks: 16%;
- IDEA-077's turn window: 27%.

## 4. Failure conditions

- **vol_spike.** The market prices the stress: the implied move inside `vol_spike` is 143 bp against
  82 outside. The worst release days of training are not crash days. They are surprise days in calm
  markets: 2019-01-04 (NFP and Powell's remarks, ES +341 bp against a 152 bp implied move, −193 bp
  net) and 2018-02-02 (NFP, −233 bp against 63 bp, −185 bp net). On 2020-03-06 the straddle earned
  +40 bp; on 2020-03-11 (CPI) it lost 136 bp.
- **high_vol.** The premium is larger inside (+11.6 against +4.9 vol points). Whether the P&L is
  larger too was not looked at: the plan declared no look by regime.
- **equity_bear.** Too rare to read: 6 release days.
- **post_2021.** The priced premium more than doubles after 2021 (+9.2 vol points against +4.3 in
  2017-2021). That is the opposite of crowding. Its P&L lies past the training period and was not
  read.
- **moved or cancelled releases (not measurable by a proxy).** In 2020-03 the Fed met unscheduled
  four times. The card trades only scheduled rows, so those days are ordinary expiry days in this
  table. The 2013 shutdown moved NFP from 10-04 to 10-22.

## 5. Spec choices

None. The straddle is one construction fixed in the card and plan: the ATM strike at the prior
settle, delta-hedged with the future, held to the expiry settle, on every scheduled release day with
an expiring ES option. It has no score, threshold or parameter to choose. The costs follow IDEA-079's
convention (1 tick per option, half a tick per future) with a 2x line.

## 6. Prior and power

**The card's written prior.**
- P7-1: the short straddle keeps 8% of the release-day premium gross (range 0 to 16%), about +3 bp
  per event net of 1x; the alpha about the same.
- P7-2: the release day keeps 4% of its premium more than an ordinary expiry day (range 0 to 10%).
- The lead's table gives 0.41 at IC 0.04; not used, since the look's statistic is a mean per event.

**The EDA's planted check.** The real training series (213 release days, 873 ordinary days), 500
draws each, seed 20261208+82:

| look | planted | detection (one-sided $t \ge 1.645$) |
|---|---|---|
| P7-1 | 0 | 0.066 |
| P7-1 | 8% of premium (prior) | **0.456** |
| P7-1 | 16% of premium (high end) | 0.896 |
| P7-2 | 0 | 0.054 |
| P7-2 | 4% of premium (prior) | **0.202** |
| P7-2 | 10% of premium (high end) | 0.472 |

Both looks clear the plan's 0.20 line, P7-2 by 0.002. Under the plan's rule each was run once.

*Intuition.* One release day's hedged P&L has a standard deviation of about 57 bp, against a prior
mean of about 3 bp. Over 213 events the standard error of the mean is about 4 bp. So the prior is
about one standard error from zero: the look finds it half the time. P7-2's difference sits on top of
the ordinary days' larger noise (sd 69 bp), so it is found one time in five.

## 7. Predictive looks

Predictive looks: 2

Both run on training data only (to 2021-12-31), family `carry`, evidence `novel`, horizon one
session. The `carry` family now holds 9 rows: IDEA-053's, IDEA-079's three, IDEA-080's three and
these two.

| look | ledger | statistic (net 1x) | $t$ | one-sided $p$ | BH-adjusted | n |
|---|---|---|---|---|---|---|
| P7-1 alpha after the ES return | 44 | +3.56 bp per event | 0.96 | 0.168 | 0.673 | 213 |
| P7-2 release minus ordinary | 45 | +6.57 bp per session | 1.45 | 0.074 | 0.505 | 1,086 |

**P7-1, the release-day straddle.** Beside the recorded alpha:

| sample | n | gross | net 1x | net 2x | alpha net 1x ($t$) | $\beta$ ($t$) | Sharpe, annualised at 18.6 events a year, net 1x | max DD net 1x | Calmar | skew | hit rate |
|---|---|---|---|---|---|---|---|---|---|---|---|
| training 2010-07 to 2021-12 | 213 | +6.39 | +3.48 | +0.57 | +3.56 (0.96) | −0.01 (−0.17) | 0.26 | −623 bp | 0.10 | −0.70 | 61% |
| in-sample 2010-07 to 2016-12 | 87 | +13.43 | +9.39 | +5.35 | +9.39 (1.60) | +0.05 (0.47) | 0.70 | −481 bp | 0.36 | −0.08 | 62% |
| out-of-sample 2017 to 2021 | 126 | +1.52 | −0.61 | −2.73 | −0.12 (−0.03) | −0.05 (−0.43) | −0.05 | −623 bp | −0.02 | −1.17 | 60% |

All P&L in bp of the forward per event. The raw P&L and the alpha after the ES return are nearly the
same (correlation with the ES return −0.02): the hedge leaves no beta.

By release type (net 1x, training): NFP +1.3 bp (134 events, alpha +2.4, $t$ 0.42), CPI +6.3 (38,
alpha +9.3, $t$ 1.26, with $\beta$ +0.29, $t$ 3.95), FOMC +6.3 (36, alpha +6.2, $t$ 0.80); CPI and
FOMC the same day 5 events, too few to fit.

Tails (net 1x, training). The five worst events:
- 2019-01-04 NFP −193 bp (ES +341);
- 2021-01-27 FOMC −193 (ES −256);
- 2018-02-02 NFP −185 (ES −233);
- 2012-06-01 NFP −164 (ES −270);
- 2020-06-05 NFP −155 (ES +245).

Crash months:
- 2018-02: 02-02 −185 bp, 02-14 CPI −11;
- 2020-03: 03-06 NFP +40, 03-11 CPI −136.

**P7-2, against ordinary expiry days.** The ordinary one-session straddle, net 1x over 873 training
days:
- mean −3.09 bp, $t$ −1.32;
- alpha −3.79 ($t$ −1.52), with $\beta$ +0.11 ($t$ 2.0);
- skew −2.23, max drawdown −3,458 bp.

The worst ordinary days are the crash days: 2020-03-16 −552 bp, 2018-02-05 −489, 2020-03-09 −455.

The difference (release minus ordinary, net 1x) is +6.57 bp over training: +10.67 in-sample,
+3.15 out-of-sample.

Figure: `eda_assets/p7_cumulative.png` (cumulative net P&L of both, with the out-of-sample line).

*Intuition.* Sell a one-session ES straddle on any expiry day and you lose about 3 bp after costs,
with a fat left tail: the ordinary day carries no premium worth selling. On a release day you keep
about 3.5 bp, 6.6 bp better. That is all in the 2010-2016 half, and within it in 2010-2011
(post hoc note 6): from 2012 to 2021, 192 events, the release straddle earns −0.8 bp net. The move
ate the premium.

*Post hoc notes (after the first data run, 2026-12-08; none changes a plan definition).*
1. `event_volume` cannot be formed: the lake's weekly parents carry a cleared volume on only 24% of
   days and no open interest. The plan assumed per-strike volume. The `who` link stays unmeasured.
2. The local baseline uses the ordinary expiry days in the 28 calendar days before $t-1$, which the
   plan wrote as "20 sessions"; the two are the same span. One release day (2010-07-02, the first in the
   sample) has no ordinary day in it and drops out of the premium rows only.
3. The plan counted 218 training release days (NFP 134, CPI 43, FOMC 41); the table has 213 because
   the five days with both CPI and FOMC count once. After training it has 116 (the plan said 117):
   2023-04-07 has no chain (Good Friday).
4. P7-1's recorded `mean` is in bp (the replaced statistic); P7-2's recorded `slope` is a decimal
   (0.000657 = 6.57 bp), the tool's own unit.
5. The CPI events carry a positive beta (+0.29, $t$ 3.95) where the others carry none. A CPI release
   that lifts the index pays the short call less than the hedge pays; not tested further.
6. Read off the cumulative figure after the looks, not a new look: the training gain sits in the
   first 21 events. 2010-2011 kept +43.0 bp net per event ($t$ 2.85, +902 bp in all); 2012-2021,
   192 events, kept −0.8 bp ($t$ −0.21). The in-sample half's +9.4 bp is those two years.

## 8. Conclusion

Recommendation: close
Reason: The release day is priced richer (+5.8 vol points over ordinary expiry days, 82% of events, and implied vol falls after the release) but the short straddle keeps only +3.6 bp per event of alpha after the ES return net of 1x ($t$ 0.96, P7-1) and +6.6 bp over an ordinary day ($t$ 1.45, P7-2); all of it is in 2010-2016 (+9.4 bp net; in fact 2010-2011), while 2017-2021 earns −0.6 bp and 2012-2021 −0.8 bp, and at 2x costs the training period keeps +0.6 bp.
Concluded: 2026-12-08
Lead decision: close (lead, 2026-12-08)

The researcher writes the first three lines: exactly one recommendation (a spec as carded; the
card kept as a conditioner of a book; a narrower scope or universe; or close the card), one or
two sentences of reason, and the date. The research lead writes the decision at the next shift
(owner decision DX54), as `Lead decision: <one of the four> (lead, YYYY-MM-DD)`; a `close` or
`conditioner` decision goes in the daily digest, and the owner can overrule it.

**Close memo.** IDEA-082 closes on its result, not its design. The pricing side of the thesis holds
on every check: hedgers pay up for the option that expires on a release day, and the premium
resolves once the number is out. What fails is the part that matters for a trade. The index moves
about as much as it was priced to move, so a seller keeps 8% of the premium before costs and 4.6%
after. That is about 3.5 bp per event, with a per-event sd of 57 bp. From 2012 to 2021, 192 of the 213
events, it keeps nothing.

Even a pass would have hit two blockers the lead named before the EDA:
- the native engine has no options P&L model;
- the IC half-life gate rejects a premium that lives one session.

Neither was worth building on +3.5 bp.

Together with IDEA-079 and IDEA-081, the E-mini options chain from 2010 gives no carry form that
clears costs after the equity beta:
- the monthly outright straddle: alpha −0.4 bp gross;
- the monthly calendar: prior −3 bp net, not powered;
- the release-day straddle: +3.6 bp net, $t$ 0.96, zero out-of-sample.

The one counted slot left (a third look) stays unspent.

What would reopen it:
- **The post-2021 premium.** The release-day premium more than doubled after 2021 (+9.2 vol points
  against +4.3). If the move did not grow with it, the trade would earn there. That is holdout data
  (2022 on): it can be read only in a final run, which needs the options P&L model first and a
  reason, written in advance, why the premium grew.
- **SPX or XSP options.** Cash-settled, priced by a different crowd, and the venue where
  the event premium literature works. Not in the lake; it needs the owner's word to buy OPRA or CBOE
  data.
- **VIX futures (the owner's other suggestion).** The front VIX future also carries the release
  premium, and CBOE's daily settlement files are free. It needs the owner's word to download them
  and a verification under the data SOP. A short VIX future is short the vol level, IDEA-079's beta,
  so it would be tested against the ES return as this card was.

Narrowing to CPI and FOMC (+6.3 bp each) is not a reopening: it is chosen after the result, on 38 and
36 events.

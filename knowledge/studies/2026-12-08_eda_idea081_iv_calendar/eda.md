# EDA — IDEA-081 front-against-back implied-vol calendar on E-mini S&P options

*2026-12-08, researcher event-flows, plan goal G79. Source: the owner's ask "看看有没有 IV carry trade"
and IDEA-079's close. Plan: `eda_plan.md`, committed and pushed before any data run (06daa55).*

> Which day: `high_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. By the own day the curve is still flatter inside `high_vol` than outside, but in `vol_spike` sessions it is no longer inverted on average. (Line added 2026-12-24.)

*Files:*
- calendars: `calendars.py` → `data/calendars.csv` (183 months, 2010-07 to 2025-09);
- checks: `checks.py` → `eda_results.json`;
- panels: `run_panels.py` → `data/panels.json` and `eda_assets/entry_curve_history.png`.

*Descriptive rows read to 2025-09-30. The calendar's P&L was read only by the power check, with its
fitted intercept removed and never printed. No look was run.*

> **Note, 2026-12-23 (G280).** The recorded trailing-volatility column this study reads is wrong on many dates (known data
> issue IV-KI-1). The gap between front implied and trailing realised volatility is therefore smaller than stated below, which weakens the idea further. The calendar trade itself was never tested: its profit and loss was not read, and the one declared look is unspent. The detection chance quoted in section 8 is an abolished line (DX165): history.

**The answer in one paragraph.** On paper the calendar is a good trade:
- Index puts sit at the front of the curve: puts expiring within 35 days carry 2.2 times the open
  interest of the next month's, in every year from 2010 to 2025.
- The trade is stable. The vega ratio $k$ is 0.65 to 0.73 in every month, and all 183 months build
  from the signed-off chain.

But the front premium it sells is thin, and costs eat the card's own expected alpha:
- The front implied vol stands only **+0.9 vol points** above the vol just realised (65% of months).
  The gap shrinks from +1.8 in 2010–2016 to +0.7 in 2017–2021, and is −0.3 since 2022.
- One calendar costs **10.2 bp of notional a month at 1x** over training: seven option ticks and two
  hedges.
- At the card's written prior the look's statistic would be −3 bp a month: alpha after the ES return,
  net of 1x costs. The planted check on this series' own shape detects that **0 times in 500**. It
  detects the prior's high end (+2 bp) **0.12** of the time, below the plan's 0.20 line.

So the one declared look stays unspent and the EDA recommends **close**. No monthly P&L, mean or
alpha of the calendar has been read. What the test could see: an alpha of +8 bp a month net is
detected 0.70 of the time. That is far above anything the literature or IDEA-079's data support
after costs.

## 1. Economic logic

The payer is the protection buyer who rolls short-dated index puts. The cheapest way to cap a
month's drawdown is a one-month put, so demand sits at the front of the curve.

The dealer short that gamma must rebalance into every move and cannot hedge a jump. Dealers price
that risk at the front. The vol of the next months moves slowly, can be offset with longer options,
and is priced near fair. Dew-Becker, Giglio, Le & Rodriguez (2017) find S&P variance claims pay for
realised variance over the next weeks and about nothing for news about variance further out.

Selling this month's straddle and buying $k \approx 0.7$ of next month's at the same strike keeps
the front premium. It also hedges the vol level and halves the gamma. IDEA-079's outright short
straddle carried that vol level, which turned out to be the equity beta: alpha after the ES return
−0.4 bp a month.

The calendar would fail in three ways:
- in a jump month, the front's gamma loss exceeds the back's vega gain;
- in high vol, the curve inverts and the trade buys back vol that later falls;
- under crowding, short-dated selling after 2021 compresses the front premium.

## 2. Implications: results

| check | link | result | key numbers |
|---|---|---|---|
| `front_put_open_interest` | who | **holds** | Puts within 35 days hold 2.2 times the open interest of 36-70 days (median over 183 months). Front larger in all 16 years: 1.6 (2025) to 2.9 (2020). |
| `front_gap` | pressure | undecided | Front implied minus trailing 21-session realised: above 0 in 65% of months, mean +0.9, median +1.5 vol points. Negative in 2018 (−2.1), 2020 (−0.3), 2022 (−1.3) and 2025 (−1.1). Inside `equity_bear` −12.2. |
| `curve_up_in_calm` | trace | undecided | Back above front in 76% of entries (mean +0.6 vol points); the implied forward vol of month 2 above front in 76% (+1.1). Only 41% of the inversions fall in `vol_spike` or `high_vol`; 58% of stress entries are inverted. |
| `vega_ratio_and_costs` | trace | **holds** | $k$ median 0.697 (0.65 to 0.73); entry debit median 17.7 bp. 1x costs 8.7 bp a month over 2010-2025 and 10.2 over training; 2x 17.4. Falling from 17.4 (2010) to 3.4 (2025). Costs are 2.8% of the front premium. 61 of 183 months hedge in two futures. |
| `p7_1_calendar_alpha` | returns | not run | the look stays unspent (§7) |
| `power_at_prior` | returns | **refuted** | Detection of one-sided $t \ge 1.645$ on the intercept, 500 draws, 138 training months. Planted 0: 0.068. Prior −3 bp: **0.000**. High end +2 bp: **0.116**. Reference +8 bp: 0.696. |
| `vol_spike_and_crash_legs` | failure:vol_spike | undecided | 2018-02 entry: curve up (front 11.3, back 11.8, realised 9.3); nothing at entry warned. 2020-03 entry: curve inverted (front 28.8, back 26.6, realised 26.5). `vol_spike` 7% of sessions. |
| `high_vol_curve` | failure:high_vol | **holds** | Back minus front −0.34 vol points inside `high_vol`, +0.73 outside; 14% of entries inside. |
| `bear_share` | failure:equity_bear | undecided | 1.6% of entries (3 months) in `equity_bear`, under the plan's 5% to 20%; front gap −12.2 inside. |
| `crowding_front` | failure:post_2021 | **holds** | Front gap +1.8 (2010-2016), +0.7 (2017-2021), −0.3 (2022-2025-09); back minus front +0.6, +0.7, +0.4. |
| `entry_curve_inversion` | failure:curve | undecided | 44 of 183 entries inverted (24%, above the plan's 5% to 15%): 18% in `vol_spike`, 36% in `high_vol`, 39% after 2021. |

*Intuition, row by row.*
- **who:** On a typical month-end, for every two puts expiring this month that hedgers hold, they
  hold about one expiring next month. The protection demand the card relies on is real, and it sits
  at the front.
- **pressure:** In a calm month the front straddle is priced at about 15 vol points against 13 to
  14 just realised. That gap of under 2 points is all the premium there is to sell. Since 2022 it is
  gone on average: the front priced 16.3, the index realised 16.5.
- **costs:** One calendar makes $4(1 + 0.7) = 6.8$ option trades at 0.25 points each, 1.7 index points.
  At the training mean forward of 2,287 that is 7.4 bp. The two hedges add about 3 bp more.
  Against a front gap of 0.9 vol points, the costs take most of what the front sells.
- **power:** Bootstrap the 138 training months with the market's beta kept and the alpha set to a
  chosen value, then ask how often the look's $t$ clears 1.645. With nothing planted it clears 7% of
  the time, about the 5% a fair test should. At the card's own −3 bp it never clears. It needs about
  +8 bp a month net to clear most of the time.

## 3. Standard panels

**P1 signal and input audit.**
- All 183 months from 2010-07 to 2025-09 build a calendar, and every leg's forward comes from the
  ES future it settles into.
- 61 months, those whose back expiry settles into the next quarterly, hedge in two futures.
- 13 months have a leg missing a settle on some session (16 leg-days, carried forward). 45 leg-days
  fail the implied-vol inversion (carried forward).
- The strike sits a median 6.4 bp from the front forward (at most 20 bp).
- The front has a median 29 days to expiry at entry and the back 59. A hold lasts 17 to 22 sessions.

**P4 events and regimes.**
- Twelve of the owner's 17 anchors from 2010 on verify on the ES future's returns. These are the
  same five as in IDEA-079 that do not: taper tantrum, CNY devaluation, UK LDI, SVB, Israel-Iran.
- Every event falls inside one month's hold, the same months as IDEA-079.
- Entries sit in `vol_spike` in 7% of months, `high_vol` 14%, `equity_bear` 2% and `post_2021` 31%.
- Front implied vol at entry, mean by year: 20.3 (2010), 8.1 (2017, the low), 25.6 (2020), 22.5
  (2022), 16.2 (2025). The back is 0.1 to 1.2 points higher in every year's mean.
- The entry debit ($k V^2 - V^1$) ranges from 2.7 bp a month (2011) to 26.2 (2017).
- Figure: `eda_assets/entry_curve_history.png`.

**P8 redundancy.** The entry slope (back minus front) is the curve that other series already read:
- WP-1.2's `term_slope` (90-day minus 30-day): correlation 0.83 in levels and 0.77 in changes;
- IDEA-047's VIX / VIX3M: −0.72;
- the VIX level: −0.53;
- T10Y2Y: 0.06.

The four explain 70% of its variance.

The holds are IDEA-079's months, so their overlap with IDEA-076's expiration weeks (24%) and
IDEA-077's turn window (29%) is IDEA-079's, cited, not recomputed.

## 4. Failure conditions

- **vol_spike.** In 2018-02 the curve sloped up at entry, so nothing at entry warned of
  volmageddon. In 2020-03 it was already inverted (front 28.8 over back 26.6), so the calendar sold
  the dearer front.
- **high_vol.** The curve is flatter inside (−0.34 against +0.73 vol points), as the thesis expects.
- **equity_bear.** Too rare in this sample to read: 3 entries.
- **post_2021.** The front gap falls from +1.8 to −0.3 vol points across the three periods. This is
  the crowding the thesis names, and it is the period after training.
- **curve inversion (not measurable by a regime proxy).** 24% of entries start inverted, many of
  them in calm markets. A month that holds a scheduled event (FOMC, CPI) can price the front above
  the back; not tested.

## 5. Spec choices

None. The calendar is one construction fixed in the card and plan: every month, vega-neutral at
entry, same strike, settles only, the second-to-last session out. It has no score, threshold or
parameter to choose. The costs follow IDEA-079's convention: 1 tick per option, half a tick per
future, a 2x line.

## 6. Prior and power

**The card's written prior.**
- Gross alpha after the ES return: +5 bp a month (range 0 to +10).
- Costs: about 8 bp at 1x.
- Net: −3 bp (range −8 to +2).
- The lead's table gives 0.41 at IC 0.04, not usable here: it is a daily IC on 12 ETFs.

**The EDA's planted check.** This series' own training months (138), with the ES beta kept, the
fitted intercept removed (never printed) and an alpha planted; 500 draws, seed 20261208+81:

| planted alpha, net of 1x (bp a month) | detection (one-sided $t \ge 1.645$) |
|---|---|
| 0 | 0.068 |
| −3 (the prior) | **0.000** |
| +2 (the prior's high end) | 0.116 |
| +8 (reference) | 0.696 |

*Intuition.*
- The test is fair: with nothing planted it fires 7% of the time.
- It can see a large effect: +8 bp a month net, about 1% a year of notional, is caught 70 times in
  100.
- But the card's own arithmetic puts the net alpha below zero. Our own middle guess for the
  calendar, the front premium kept and the vol level hedged, is about +5 bp gross (range 0 to +10).
  This is our own assumption, not a published figure (corrected 2026-12-24). The
  costs of 6.8 option trades and two hedges a month are about 10 bp over training.
- So the prior fails on its sign, not on the sample size.

## 7. Predictive looks

Predictive looks: 0

The one declared look (P7-1, the alpha after the ES return net of 1x costs) was not run. The plan
fixed the rule before any data: the look runs only if `power_at_prior` detects the prior at least
0.20 of the time. It detects it 0.000 of the time, and the prior's high end 0.116.

A look at this power would add a row to the `carry` family, which now holds IDEA-053's row and
IDEA-079's three. The look stays declared in the plan, unspent. The lead asked for the alpha after
the ES return beside the raw carry; since no look ran, neither was read.

*Post hoc notes (after the first data run, 2026-12-08; none changes a plan definition).*
1. The plumbing run of `calendars.py one` printed entry quantities for two months (2015-05,
   2020-03), as intended. It also printed each month's worst single day of hedged P&L: −11.7 and
   −68.7 bp. No monthly P&L, mean or alpha was printed, and the power read removes the fitted
   intercept without printing it.
2. Costs in bp fall over time because the tick is fixed in index points while the index tripled:
   17.4 bp a month in 2010, 4.7 in 2021, 3.4 in 2025. Training averaged 10.2, above the card's 8.
   - At the post-2021 level (4.3 bp) the prior's net would be about +1 bp, and the detection at
     +2 bp is 0.12. Even at today's costs the look would not be powered.
   - Today's costs would also meet the smaller front gap of 2022–2025 (−0.3 vol points).
3. Entry inversions are more frequent (24%) and less tied to the stress regimes (41% of them) than
   the plan expected. The plan's 5% to 15% came from IDEA-079's `term_slope`, which is the 90-day
   minus 30-day slope. The one-month gap here is noisier and catches event months.

## 8. Conclusion

Recommendation: close
Reason: The who link holds (front puts carry 2.2 times next month's open interest) but the premium the calendar sells is thin: the front implied vol stands +0.9 vol points above the vol just realised, falling to −0.3 since 2022, and one calendar costs 10.2 bp a month at 1x over training, above our own assumed gross alpha (about +5 bp, range 0 to +10). At the card's prior (−3 bp net) the look detects 0 times in 500 and at its high end 0.12, below the plan's 0.20 line (history since 2026-12-21, DX165), so no look was spent.
Concluded: 2026-12-08
Lead decision: close (lead, 2026-12-23). Stays closed, and its one look is not spent. Hedgers do crowd into the front month, but it is priced less than one vol point above the volatility just realised, and below it since 2022, so there is too little to sell. The calendar's own return was never read. It reopens if the gap returns to about two points with a reason.

Earlier decision: close (lead, 2026-12-08)

**Close memo.** IDEA-081 closes on its prior, not on its design. The calendar builds cleanly every
month, and the protection demand at the front is there. But on E-mini options since 2010 the front
premium is under a vol point above realised vol on average. Seven options and two hedges a month
cost more than we assumed, before any data, that the vega-neutral form keeps.

Together with IDEA-079, the E-mini options chain from 2010 gives no carry form that clears costs
after the equity beta:
- the outright straddle: alpha −0.4 bp gross;
- the calendar: prior −3 bp net.

What would reopen it (as written on 2026-12-08; the detection shares are history since DX165, the condition in force is in
the decision above):
- **A cheaper fill.** An alpha of +8 bp a month net is detected 0.70 of the time. Costs near today's
  4 bp with a front gap back above 2 vol points (as in 2010–2016) would put the prior there. That
  needs a reason the gap returns, not just cheaper ticks.
- **(b2) the VIX futures curve.** It measures the forward premium directly. It needs CBOE's free
  daily settlement files, downloaded on the owner's word and verified under the data SOP. A short
  front VIX future is short the vol level, IDEA-079's beta, so it must be tested against the ES
  return as this card was.
- **(w) the put wing.** It was not tested. It is the crash leg itself, so the alpha after the ES
  return is its hardest test.
- **SPX or XSP options.** Cash-settled, with a different spread. Not in the lake.

The reversed timing rule from IDEA-079's close memo is not a reopening (designed after its result).

# EDA — IDEA-076 option-expiration weeks across the core ETFs

*2026-12-07, researcher event-flows, plan goal G72. Plan: `eda_plan.md` (committed and pushed before
any data run, 8679591). Checks: `checks.py` → `eda_results.json`; panels: `run_panels.py` →
`data/panels.json`, `eda_assets/`. Descriptive data to 2025-09-30; no P7 look was run in this EDA (§7); one was run on 2026-12-22 (ledger row 97).*

> **Note 2026-12-24:** the pass chance and power numbers here were abolished on 2026-12-21 (DX165) and are history, not a reason. IDEA-076, reason in force: on the corrected calendar the look reads t -0.49, and the illustration book earns less than its baseline.

> Which day: `high_vol` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

## 1. Economic logic

End users buy index and equity puts; option market makers sell them and hedge by holding short
positions in the underlying. As the month's options run out of the money into the third-Friday
expiration, their deltas fall to zero and the market makers must buy back those hedges whatever the
price; after expiration the next month's positions are hedged again with sales. A rule-bound flow on
a contract calendar: buying in the expiration week, selling in the week after. Stivers & Sun (2013)
find it in S&P 100 stocks with heavy option activity, with implied volatility falling over the week.
The card asks whether it reaches the 77 core equity ETFs at the screen's next-open fill.

What we could and could not see: option open interest by holder type is not free, so the "who" link
is read through ETF share volume on expiration days, a proxy; the hedges themselves trade in stocks,
futures and the options, not only in the ETF.

## 2. Implications: results

| check | link | result | key numbers |
|---|---|---|---|
| `expiry_day_volume` | who | undecided | median equity ETF: expiration-day volume / other Fridays 1.02 (monthly only 0.98, quarterly 1.09); 65% of ETFs above 1; by year 0.79 to 1.16 |
| `expiry_week_volume` | pressure | **holds** | expiration week / week after 1.06 (77% of ETFs above 1); 1.07, 1.05, 1.07 in 2000-11, 2012-21, 2022-25.09 |
| `vix_falls_in_expiry_week` | trace | undecided | VIX log change over W −0.52%, over A +0.23%; difference −0.75%, $t$ −0.66 (309 months); 2012-21 −2.1% ($t$ −1.03); 2022-25.09 +3.0% ($t$ 1.17) |
| `vol_damped_in_expiry_week` | trace | undecided | sd in W / sd in A 1.02 (90% band 0.97 to 1.08); 2000-11 1.09, 2012-21 0.96, 2022-25.09 1.07 |
| `p7_1_cycle_open_to_open` | returns | not run (§7) | — |
| `p7_2_cycle_close_to_close` | returns | not run (§7) | — |
| `p7_3_weekly_options_era` | failure:post_2021 | not run (§7) | — |
| `score_shape_and_costs` | returns | **refuted** | +1 / 0 / −1 shares 23% / 53% / 24%; 24 position changes a year; prior gap 25.7 bp a year at the 8% target; trading cost 37.6 bp a year at the flat 5 bp, 26.1 bp at the measured cost (median equity ETF 3.47 bp, 2000-2025) |
| `power_at_prior` | returns | holds (as a check of the test; it shows the test is weak) | P7-1 detection 0.055 at $\delta = 0$, **0.13** at the prior 0.017, 0.35 at 0.05; cost-aware book detection 0.04 (5 bp) / 0.05 (measured) at the prior, 0.085 / 0.13 at 0.05 |
| `noise_to_gap` | failure:high_vol | holds | daily sd 2.2 times higher inside `high_vol` (270 against 121 bp); the source's 2 bp a day is 0.7% of a daily sd inside, 1.7% outside |
| `bear_share_of_weeks` | failure:equity_bear | holds | 10% of W sessions in `equity_bear` (base 9.7%); VIX rises over W relative to A inside (+6.3%), falls outside (−1.4%), 25 bear months |
| `post_2021_share` | failure:post_2021 | undecided | 45 expirations after 2021; expiration-day volume ratio 1.01 (2012-21) against 1.03 (2022-25.09): no dilution seen in ETF volume |
| `dealer_sign_unobserved` | failure:dealer_sign | not measurable | expiration-day volume ratio by dollar-volume tercile: low 1.00, mid 1.00, high 1.06 |
| `non_equity_classes` | failure:non_equity | undecided | expiration-day volume ratio: equity 1.02, rates 0.92, credit 0.97, commodity 1.00; sd ratio W/A 1.02, 1.06, 1.10, 1.04 |
| `power_quarterly_post_hoc` | returns (post hoc) | refuted | quarterly expirations only: P7-1 detection 0.075 at 0, 0.12 at the prior, **0.17** at 0.05, 0.43 at 0.10 |

**Intuition, one line each (DX85).** *Volume ratio:* if dealers and index funds crowd into the
expiration close, the ETF should trade more that day than on an ordinary Friday; 1.02 means 2% more,
which is nothing next to the 9% more on quarterly expirations, when index funds rebalance. *VIX over
the week:* if the expiring risk is released, implied volatility should fall over the week; it fell
0.75% more than in the following week, inside its noise ($t$ −0.66). *Realised volatility ratio:* if
market makers are long gamma near expiry, they sell rallies and buy dips and the week is calmer; at
1.02 it is not calmer. *Power at the prior:* with the effect we expect, a test that would flag it at
5% flags it only 13 times in 100 runs; flipping a coin weighted 5% flags it 5 times.

## 3. Standard panels

- **P1.** 309 expirations from 2000-01 to 2025-09, 9 to 12 a year (2000 starts in January, 2025 stops
  in September), 302 on a Friday and 7 moved to Thursday by Good Friday (2000-04-20, 2003-04-17,
  2008-03-20, 2011-04-21, 2014-04-17, 2019-04-18, 2025-04-17). W has 5 sessions in 271 months and 4
  in 38 (a Monday holiday); A always has 5. The expiration day falls on the 16th to the 22nd. No
  duplicate return rows; the audit's zero-return days (for example 21 for SPY, 483 for SHY) are
  ordinary flat sessions, not sentinels. The score's ACF is the calendar's: lag 1 0.70, lag 5
  −0.49, lag 21 0.35. VIXCLS covers every session.
- **P4.** The W and A shares are the same inside and outside every regime (`high_vol` 19% of +1 and
  of −1 sessions against a base of 19%; `equity_bear` 9% / 8% / 9%; `zero_rates` 35%; `post_2021`
  18%), so the score carries no regime tilt. Every owner event but one has an expiration within 14
  days, as any monthly calendar would. The expiration-day volume ratio by year is in
  `eda_assets/expiry_day_volume.png`: it moves between 0.8 and 1.2 with no trend; the quarterly ratio
  sits above it in most years.
- **P8 overlap (the lead's question).** Against the equity score's common value: month-end window
  (last 3 and first 2 sessions) correlation −0.21: no W session is in it, 26% of A sessions are (the
  week after a late expiration reaches the month's last days); IDEA-075's announcement sessions
  correlation +0.13: 16% of W sessions are announcement sessions against 15% of other sessions, all
  from CPI (12.5% of W sessions are CPI days, 0.6% of A sessions), FOMC 4% of W, 3% of A;
  IDEA-074's auction windows: any of the five Treasury buckets has a window open on 90% of every kind
  of session, so the market-wide flag is uninformative (correlation 0.03); the overlap that matters
  is bucket by bucket on the rates ETFs, outside this card's equity read. $R^2$ of the score on all
  of these 0.07: the expiration cycle is its own calendar, with a CPI cluster in W and a month-end
  tail in A. Figure: `eda_assets/p8_overlap.png`.
- **Hold counts (DX38, counts only).** Equity 20 free, 57 with the 30-day hold; rates 9 / 0; credit
  5 / 3; commodity 10 / 0. A week-long book could hold only the 20 free equity ETFs.

## 4. Failure conditions

- `high_vol`: noise doubles (2.2 times), so a fixed 2 bp gap is half as visible inside; 19% of
  sessions.
- `equity_bear`: VIX rises over the expiration week in bear months (+6.3% relative to the week
  after), the opposite of the thesis, as puts expire in the money and are not unwound; 10% of W
  sessions. Consistent with the thesis's failure condition, on 25 months.
- `post_2021`: no sign in ETF volume that daily options thinned the monthly expiration (ratio 1.01 →
  1.03); the VIX difference turned positive after 2021 (+3.0%, $t$ 1.17), in line with the
  practitioner tallies the card cites. Not read on returns (no look).
- `dealer_sign`: not measurable from free data; volume concentration on expiration days is only in
  the most traded tercile (1.06), where option activity is largest.
- `non_equity`: rates and credit ETFs trade less on expiration days than on other Fridays (0.92,
  0.97); commodity 1.00.

## 5. Spec choices

None proposed. If the card were reopened with a powered design, the choices would be: the equity
ETFs only, 20 free of the hold; the open-to-open label (the screen's fill); a CPI control (12.5% of
W sessions are CPI days, which IDEA-075 reads as its own effect); the month-end window as a control
for the week after.

## 6. Prior and power

The card's written prior: a gap of 0.017 daily sd between W and A (about 10 bp a week at index
level), IC about 0.006; lead power 0.172 at n_trials 14 (the table overstates past 7 trials).

The EDA's own read, at this score's shape, on the 45 equity ETFs live through 2006-2021 (3,994
dates), shuffled whole dates with a planted gap (200 draws each):

| planted gap $\delta$ (daily sd) | P7-1 detection | cost-aware book, flat 5 bp: detection / median net gap a year | measured costs: detection / median net gap a year |
|---|---|---|---|
| 0 | 0.055 | 0.00 / −35.0 bp | 0.00 / −23.1 bp |
| 0.017 (prior) | **0.13** | 0.04 / −23.1 bp | 0.05 / −11.2 bp |
| 0.05 (high end) | 0.35 | 0.085 / +39.1 bp | 0.13 / +50.9 bp |

Post hoc, the narrower design (quarterly expirations only, 88 in training): detection 0.12 at the
prior, 0.17 at 0.05, 0.43 at 0.10.

*Intuition.* The book holds equity ETFs one week in four and must beat the same average exposure held
every day. It changes position 24 times a year; at the 8% vol target that trades about 0.32 of a unit
of notional each time, so the flat 5 bp costs about 35 bp a year and the measured costs (median 2.8
bp over 2006-2021 for these ETFs) about 23 bp a year (the $\delta = 0$ row), while the prior gap earns
about 26 bp a year by arithmetic (the simulated medians move by about 10 bp with draw noise).
The measured cost turns the net gap from −23 to −11 bp a year at the prior, but it does not make the
test see anything: detection stays at 0.05 for the book and 0.13 for P7-1. The cost rule (rule set
3, the owner's decision) is not what limits this card; the size of the effect is.

## 7. Predictive looks

Predictive looks: 1 (P7-1, run 2026-12-22, see the addendum below)

As of 2026-12-07 none of the three declared looks was run. The decision was taken after `power_at_prior` was read
(post hoc, 2026-12-07): at the prior effect P7-1 detects 0.13, the quarterly design 0.12, and even
the high end of the prior range reaches only 0.35 and 0.17, below the theme's 0.20 line for the
quarterly design and far below it at the prior for both. A look that cannot tell the prior from noise
spends one of the card's three looks and adds a row to the `flow_positioning` family, which IDEA-074
and IDEA-075 specs are corrected against, for no information. The trace rows the looks would rest on
did not hold either (VIX $t$ −0.66, no damping of volatility). The three looks stay declared in the
plan, unspent; if the lead wants them run, `run_looks.py P7-1` (and P7-2, P7-3) records them.

*Post hoc notes (after the first data run, 2026-12-07; none changes a plan definition).* (1)
`power_quarterly_post_hoc` was added after the first run (marked `post_hoc=True` in `checks.py`): the
stop rule speaks of two attempts, and the quarterly expirations (with the S&P rebalance) are the only
narrower design on these ETFs. (2) The question whether the trace survives the next-open fill (P7-1
against P7-2) was not answered with data, since no look ran; by construction the expiration week is
on a published calendar, so a position can be open at the week's first open, and the open-to-open
label loses at most the overnight part of one session in five. (3) The measured cost in
`score_shape_and_costs` is the median over 2000-2025 (3.47 bp), wider than G70's 2025 equity median
(2.19 bp) because early years carry wider modelled spreads. (4) IDEA-074's overlap was read as a
market-wide flag (any bucket's window open), as the plan wrote it; it is open on 90% of sessions and
says nothing; a bucket-by-bucket read belongs to the rates ETFs, outside this card's equity scope.

*Addendum 2026-12-22 (G242, owner "按建议"; written after the paragraph above, which stands as it was).* **Its P7-1 line and its book numbers are corrected in the Correction below (a wrong calendar and a cost charged twice); the ledger row and the look count stand.** The pass-chance line that kept the looks unrun is abolished (DX165), so P7-1 was run once, on the training period, as `eda_plan.md` §4 wrote it (plan addendum of the same date, committed before any return was read): slope -8.32e-05, $t$ = -1.00 (Newey-West lag 1 rows), one-sided $p$ = 0.841, BH-adjusted 0.918, 5539 dates, 77 ETFs; signal-ledger row 97, a counted look (not a trial). P7-2 and P7-3 stay unrun, so the card has used one of its three looks. The same plan's cost-aware book (`power_at_prior` (b)) is drawn on the card's page as 探索里的示意组合，不是回测报告 (an illustration inside the exploration, not the card's backtest report): net of G70 measured cost it earns -108.6 bp a year against the same ETFs held at the same average exposure (NW $t$ -1.87; gross -28.3 bp, $t$ -0.49). The recorded verdict is not changed by this note; the lead kept the close on the corrected numbers (2026-12-22).

## 7a. Correction of 2026-12-22 (G242, found in the lead's review of PR #424)

The December text above and the addendum stand as written; this section records two coding errors and what they change. It is dated, it overwrites nothing, and the saved December files (`eda_results.json`, `data/panels.json`, `eda_assets/`, `p7_looks.json`) are kept as the record of what was run. The re-run is in `correction_2026-12-22/` (`correction.json` with every old and new number, the new panels and figures), made by `scripts/g242_correct.py`.

**Error 1, the calendar (this card's code, from December).** `expirations` in `checks.py` found the first Friday of a month with `Week(weekday=4)`, which skips a week when the month starts on a Friday; the "third Friday" was then the fourth (2000-09-22 instead of 2000-09-15). It hit 45 of 309 months to 2025-09, 38 of 264 in the training period. The code now takes the first Friday on or after day 1, and a unit test checks every month of 2000 to 2025 against `pd.date_range(freq="WOM-3FRI")`. **Error 2, the cost (the G242 illustration book).** A window was charged four one-way trades instead of two (the entry and exit were counted once from the row before and again from the row after); the cost is half of what the addendum said.

**P7-1, the same declared look.** Ledger row 97 stays as recorded. The look was run again on the right calendar with `record=False`: not a second look, a coding correction of the same declared one, so the card's look count stays 1. P7-2 and P7-3 were not run, not even dry.

| P7-1, training period | slope | $t$ (Newey-West, lag 1 row) | one-sided $p$ | note |
|---|---|---|---|---|
| recorded, ledger row 97 (wrong calendar) | -8.32e-05 | -1.00 | 0.841 | the counted look, kept |
| same look, right calendar, not recorded | -4.08e-05 | -0.49 | 0.688 | coding correction; the sign is the same, the effect is half as large |

**The illustration book (探索里的示意组合，不是回测报告), before and after both fixes.**

| | addendum (both errors) | corrected |
|---|---|---|
| cost a year | 80.3 bp | 40.1 bp |
| net gap to the same-exposure baseline a year | -108.6 bp ($t$ -1.87) | -57.5 bp ($t$ -0.98) |
| gross gap a year | -28.3 bp ($t$ -0.49) | -17.4 bp ($t$ -0.3) |
| years with a positive gap (of 23) | 7 | 10 |

By half (a description after the fact, not a look): 2000 to 2010 -21.1 bp a year ($t$ -0.26), 2011 to 2021 -93.0 bp ($t$ -1.1). Still nothing to earn from holding the expiration week; the statement of the addendum (no gap that pays for the trades) holds, with smaller numbers. *Added 2026-12-24:* the two books run at unequal volatility (3.20% a year against 1.49%). With each scaled to 10% volatility, from the same saved daily returns (`curve/daily_returns.csv.gz`), the window book earns 4.8% a year less than the baseline ($t$ -2.21): 3.8% less in 2000 to 2010 ($t$ -1.28), 5.8% less in 2011 to 2021 ($t$ -1.82).

**Every descriptive row that uses the weeks, old against new.** Statuses do not change. The three `p7_*` rows read the recorded look, not the calendar: `p7_1_cycle_open_to_open` shows "refuted" (slope at or below 0) since the look was recorded on 2026-12-22, and stays refuted on the right calendar; it was "undecided" only because `eda_results.json` is from before the look. No trace row changed status, so nothing for the card's reading is reopened by the calendar.

| row (link) | status old / new | key numbers, old → new |
|---|---|---|
| `expiry_day_volume` (who) | undecided / undecided | median ratio 1.016 → 1.028; monthly only 0.977 → 0.986; quarterly 1.088 → 1.120; share of ETFs above 1: 0.649 → 0.610 |
| `expiry_week_volume` (pressure) | holds / holds | median ratio 1.060 → 1.052; share above 1: 0.766 → 0.779; 2022-2025: 1.065 → 1.088 |
| `vix_falls_in_expiry_week` (trace) | undecided / undecided | mean change in W -0.0052 → -0.0096; in A 0.0023 → -0.0019; difference $t$ -0.66 → -0.67 |
| `vol_damped_in_expiry_week` (trace) | undecided / undecided | pooled ratio 1.023 → 1.009; median ETF ratio 1.022 → 1.004; share of ETFs below 1: 0.286 → 0.442; 90% band [0.972, 1.077] → [0.959, 1.064] |
| `p7_1`, `p7_2`, `p7_3` (returns) | see above | read the recorded look; no calendar number of their own |
| `score_shape_and_costs` (returns) | refuted / refuted | share of +1 sessions 0.233 → 0.234; share of 0 sessions 0.529 → 0.527 |
| `power_at_prior` (returns) | holds / holds | P7-1 detection at the prior 0.13 → 0.14, at 0.05 0.35 → 0.365; book detection at the prior (measured costs) 0.05 → 0.055; median net gap at the prior -11.2 → -8.7 bp |
| `noise_to_gap` (failure) | holds / holds | no number changes |
| `bear_share_of_weeks` (failure) | holds / holds | months in bear 25 → 26; share of W sessions in bear 0.100 → 0.101 |
| `post_2021_share` (failure) | undecided / undecided | expiration-day ratio 2012-2021 1.009 → 1.034, 2022-2025 1.028 → 1.037; week ratio 2022-2025 1.065 → 1.088 |
| `dealer_sign_unobserved` (failure) | undecided / undecided | expiration-day ratio, top dollar-volume tercile 1.061 → 1.095 |
| `non_equity_classes` (failure) | undecided / undecided | expiration-day ratio: equity 1.016 → 1.028, rates 0.915 → 0.950, commodity 1.004 → 1.023, credit 0.973 → 0.978 |
| `power_quarterly_post_hoc` (returns) | refuted / refuted | detection at the prior 0.12 → 0.095, at 0.05 0.17 → 0.185 |
| panels P1, P4, P8 | — | A-week with 4 sessions 38 → 31 months; expiration on the 16th to 22nd → 14th to 21st; one moved-off-Friday date changes (2011-04-21 gone, 2022-04-14 in); the by-year volume ratios and the figures in `correction_2026-12-22/eda_assets/` change in the second decimal |

Which sentences of the December text move: §3 "A always 5, W 4 in 38 weeks" becomes 31; §8 "the expiration week trades 6% more than the week after" becomes 5% (1.052), "VIX falls only 0.75% more over the expiration week" becomes 0.77% ($t$ -0.67). None changes a conclusion or a status. On 2026-12-24 the reason in §8 was brought in step with these numbers; the recommendation and the lead's decision there are unchanged.

## 8. Conclusion

Recommendation: close
Reason: The pressure link holds (the expiration week trades 5% more than the week after, 1.052 on the corrected calendar) but neither trace link does (on the same calendar VIX falls only 0.77% more over the expiration week, $t$ −0.67, and the week is not calmer, ratio 1.01), and the read could not be powered by the rule of the day: at the card's prior the P7-1 statistic detected the effect 13 times in 100 and the narrower quarterly design 12 (17 at the high end), below the theme's 0.20 stop line after two attempts (history: that line was abolished on 2026-12-21, DX165), while the score's own trading costs more than its prior gap at both the flat 5 bp and the G70 measured costs; no look was spent then (the look was run on 2026-12-22, $t$ -1.00 as recorded and -0.49 on the corrected calendar, section 7a).
Concluded: 2026-12-07
Lead decision: close (lead, 2026-12-07)

The researcher writes the first three lines: exactly one recommendation (a spec as carded; the
card kept as a conditioner of a book; a narrower scope or universe; or close the card), one or
two sentences of reason, and the date. The research lead writes the decision at the next shift
(owner decision DX54), as `Lead decision: <one of the four> (lead, YYYY-MM-DD)`; a `close` or
`conditioner` decision goes in the daily digest, and the owner can overrule it.

**Close memo (the theme's stop rule).** IDEA-076 closes because the option-expiration cycle on
ETFs is too small to measure here: about 10 bp a week at index level in the literature's era, with a
daily noise of 120 bp, on only 264 independent expiration weeks in training. The stock-level effect
Stivers & Sun found needs single stocks with option activity, which the screen does not trade. What
would reopen it: option open interest by holder type (to size the hedge flow each month, turning a
calendar dummy into a measured flow), or a universe of single stocks. Neither is free.

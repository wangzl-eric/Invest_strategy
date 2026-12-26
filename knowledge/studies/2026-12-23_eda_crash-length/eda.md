# EDA — IDEA-009 crash-length

*2026-12-23 · descriptive data to 2025-09-30, no P7 look (lake and saved runs only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

## 1. Economic logic

The card says a hedge pays better the longer the crash lasts. That is a statement about **delay**, and only a trend rule has
one. The rule owns what has gone up, so on the day of a market high it is long shares with everybody else, and it turns
only when the fall fills enough of its lookback. A fast fall is over before that; a long one leaves time to turn.
Nobody pays for this: it is how the rule is built.

Treasuries, gold and the dollar have no delay. If their pay rises with length, it is because a longer fall has more days.

What the data corrected in the card:

- The reason (delay) holds for trend rules and not for "a hedge" in general. The pattern is not theirs alone: the dollar's
  pay also rises with length, more regularly than the slow book's (rank 0.75 against 0.47), but from the first day on.
- It is a threshold, not a slope. At 10% volatility the slow book made -7.9% in the fast falls (63 sessions or fewer),
  -12.8% in the middle ones (65 and 108 sessions) and +12.8% in the slow ones (143 sessions or more).
- Turning was worth 22 points in 2007-09 and 25 in 2022, and nothing in 2015-16 (section 3, second reading). In 2015-16 the
  book was already short oil, copper and farm goods on the day of the high. That gain is a trend that happened to be
  under way, not a reward for the length of the fall.
- The longest and deepest fall since 2006 (2007-09) paid the slow book only +3.0%.

## 2. Implications: results

<!-- eda-checks:start -->
| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `long_shares_at_the_high` | who | Both trend books own shares on the day of the high | net stock weight above zero in 5 of 9 falls or fewer, in either book | holds — slow book 9 of 9, faster book 8 of 9 | falls 9, slow 9, faster 8 |
| `turns_only_in_slow_falls` | pressure | Only long falls outlast the delay: the slow book turns before the low in slow falls, not in fast ones | turned before the low in 2 or more fast falls, or in 1 or fewer slow ones | holds — slow book 3 of 3 slow and 0 of 4 fast falls, after 47 to 103 sessions; faster book 3 of 3 and 2 of 4 | slow_falls 3, fast_falls 0, sessions 2007-10 103, 2015-07 78, 2018-09 55, 2022-01 47, faster_slow_falls 3, faster_fast_falls 2 |
| `stock_part_changes_sign` | trace | The stock part of the slow book loses in fast falls and gains in slow ones | the slow mean at or below the fast mean | holds — +3.0 points of the book in slow falls, -5.0 in fast ones (weights as saved) | slow 2.99, fast -4.96, each 2007-10 5.7, 2010-04 -5.25, 2011-04 -5.33, 2015-07 -0.87, 2018-01 -4.12, 2018-09 -2.92, 2020-02 -7.29, 2022-01 4.13, 2025-02 -3.19 |
| `trend_pays_more_in_long_falls` | returns | The pay of the slow trend book rises with the length of the fall | slow minus fast mean, or the rank correlation with length, at or below zero | holds — slow +12.8%, fast -7.9% at 10% volatility; gap 20.7 (16.8 to 25.7 with one fall left out), rank 0.47 (0.29 to 0.60) | falls 9, slow 12.8, fast -7.9, middle -12.8, slow_median 14.8, fast_median -6.96, gap 20.7, rank 0.467, gap_min 16.8, gap_min_without 2022-01-03, gap_max 25.7, gap_max_without 2007-10-09, rank_min 0.286, rank_min_without 2015-07-20, rank_max 0.595, rank_max_without 2011-04-29 |
| `faster_rule_pays_in_faster_falls` | returns | The faster trend book does better than the slow one in fast falls | faster minus slow at or below zero over the fast falls | holds — +4.2 points, better in 4 of 4; +1.5 without the largest (2020); the faster book itself still made -3.7% | mean 4.2, without_largest 1.46, each 2010-04 1.42, 2018-01 0.61, 2020-02 12.42, 2025-02 2.36, faster_pay -3.7 |
| `length_ranks_every_hedge` | returns | Length also ranks the pay of Treasuries, gold and the dollar | gap and rank both above zero for 1 of the 4 or none | undecided — 2 of 4, GLD and USD (gap / rank): IEF -0.7 / 0.43, TLT -2.7 / 0.35, GLD +5.3 / 0.50, USD +15.0 / 0.75 | IEF_gap_range -11.3 to 13.0, TLT_gap_range -9.6 to 8.4, GLD_gap_range 1.2 to 10.2, USD_gap_range 9.5 to 20.6 |
| `cause_decides_treasuries` | trace | For Treasuries the cause decides: yields fall when inflation is 4% or lower, rise when it is higher | yields down in fewer than 60% of the falls with inflation at 4% or lower | undecided — down in 10 of 13 (77%); inflation above 4% in one fall only (2022), yields up | low_inflation 13, down 10, high_inflation 1, up 1, each_bp 1997-02 70, 1997-10 -3, 1998-07 -46, 1999-07 41, 2000-03 -259, 2007-10 -178, 2010-04 -84, 2011-04 -152, 2015-07 -75, 2018-01 19, 2018-09 -33, 2020-02 -80, 2022-01 228, 2025-02 -27 |
| `inside_a_month_no_help` | failure:vol_spike | A crash that ends within 25 sessions is over before the slow book has turned | pay above zero in each of them | holds — 2018-01 -5.4%, still long shares; 2020-02 -12.3%, still long shares; days with the VIX 1.5 times its 21-day low: fast 40%, slow 10% | weight_low 2018-01 0.44, 2020-02 0.17, vix_share_of_days fast 0.4, middle 0.19, slow 0.1 |
| `rebound_takes_it_back` | failure:bear_rebound | After the low of a slow fall the turned book loses on the way up | pay above zero after 2 or more of the 3 slow falls | holds — slow book 2007 -23.6%, 2015 -3.2%, 2022 -11.7%; -20 bp a day on 191 bear_rebound days against +2 on the others | faster_book 2007-10 -14.02, 2015-07 -5.1, 2022-01 -10.36, bear_rebound_days 2008 20, 2009 73, 2016 11, 2019 11, 2020 14, 2022 42, 2023 20 |
<!-- eda-checks:end -->

Read by the rule fixed in the plan: claim 1 (trend rules) is **supported**, `turns_only_in_slow_falls` and
`trend_pays_more_in_long_falls` both hold. Claim 2 (a hedge of any kind) **does not stand**: `length_ranks_every_hedge` is
undecided at 2 of 4, and it needed 3. That row can be read two ways, because the plan did not say whether the bar must
survive leaving one fall out: with every fall in, gold and the dollar are above zero on both numbers; with one fall left
out in turn, the same two stay above zero. Both readings give 2 of 4.

One line per fall. Pay above cash at 10% volatility, in percent; the falls before 2002 have no fund and no book.

| high | low | sessions | kind | SPY % | cash % | IEF | TLT | SHY | GLD | USD | slow | faster | breakout |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2007-10-09 | 2009-03-09 | 355 | slow | -55.2 | 2.2 | +25.7 | +14.9 | +48.8 | +13.3 | +31.6 | +3.0 | +36.8 | +33.5 |
| 2010-04-23 | 2010-07-02 | 49 | fast | -15.7 | 0.0 | +10.4 | +8.5 | +7.7 | +2.7 | +5.8 | -7.5 | -6.0 | -6.6 |
| 2011-04-29 | 2011-10-03 | 108 | middle | -18.6 | 0.0 | +20.1 | +22.1 | +6.1 | +3.4 | +15.1 | -14.4 | -1.7 | -5.8 |
| 2015-07-20 | 2016-02-11 | 143 | slow | -13.0 | 0.1 | +10.7 | +9.7 | +4.4 | +7.0 | +9.3 | +14.8 | +14.2 | +10.3 |
| 2018-01-26 | 2018-02-08 | 9 | fast | -10.1 | 0.1 | -1.7 | -2.5 | -0.4 | -1.4 | +2.8 | -5.4 | -4.8 | -4.9 |
| 2018-09-20 | 2018-12-24 | 65 | middle | -19.3 | 0.6 | +4.0 | +2.6 | +3.7 | +2.5 | +4.4 | -11.2 | +2.6 | +2.7 |
| 2020-02-19 | 2020-03-23 | 23 | fast | -33.7 | 0.1 | +9.1 | +9.6 | +13.9 | -2.0 | +15.0 | -12.3 | +0.2 | -1.3 |
| 2022-01-03 | 2022-10-12 | 195 | slow | -24.5 | 1.1 | -22.9 | -20.9 | -31.7 | -4.6 | +20.8 | +20.7 | +15.7 | +10.6 |
| 2025-02-19 | 2025-04-08 | 34 | fast | -18.8 | 0.6 | +3.1 | +0.2 | +5.0 | +0.6 | -1.3 | -6.5 | -4.1 | -4.2 |

Falls before 2006, Treasury yields only (10-year, high to low): 1997-02 +70 bp (37 sessions, S&P 500 -10.0%), 1997-10
-3 bp (14, -11.2%), 1998-07 -46 bp (31, -19.0%), 1999-07 +41 bp (64, -11.7%), 2000-03 -259 bp (637, -47.5%).

**How much one fall moves the answer** (slow mean minus fast mean, and its range when each fall is left out in turn):

| protection | slow mean | middle mean | fast mean | gap | gap, one fall left out | rank with length | rank, one fall left out |
|---|---|---|---|---|---|---|---|
| IEF | +4.5 | +12.0 | +5.2 | -0.7 | -11.3 (without 2007-10) to +13.0 (without 2022-01) | 0.43 | 0.19 to 0.86 |
| TLT | +1.2 | +12.4 | +3.9 | -2.7 | -9.6 (without 2007-10) to +8.4 (without 2022-01) | 0.35 | 0.14 to 0.76 |
| SHY | +7.2 | +4.9 | +6.6 | +0.6 | -20.2 (without 2007-10) to +20.1 (without 2022-01) | 0.07 | -0.33 to 0.33 |
| GLD | +5.3 | +3.0 | -0.0 | +5.3 | +1.2 (without 2007-10) to +10.2 (without 2022-01) | 0.50 | 0.29 to 0.95 |
| USD | +20.6 | +9.7 | +5.6 | +15.0 | +9.5 (without 2007-10) to +20.6 (without 2015-07) | 0.75 | 0.64 to 0.93 |
| slow | +12.8 | -12.8 | -7.9 | +20.7 | +16.8 (without 2022-01) to +25.7 (without 2007-10) | 0.47 | 0.29 to 0.60 |
| faster | +22.2 | +0.4 | -3.7 | +25.9 | +18.6 (without 2007-10) to +29.9 (without 2015-07) | 0.80 | 0.71 to 0.90 |
| breakout | +18.1 | -1.5 | -4.2 | +22.4 | +14.7 (without 2007-10) to +26.3 (without 2015-07) | 0.67 | 0.52 to 0.83 |

Treasuries change sign with one fall: without 2022 the gap of IEF is +13.0, without 2007-09 it is -11.3.

## 3. Standard panels

- **P1 signal and input audit:** no missing day inside the life of any of the five ETFs (SPY from 1993-01-29, Treasuries from
  2002-07-30, gold from 2004-11-18), no duplicated series. DTWEXBGS starts on 2006-01-02 and has gaps of up to 7 days; the last
  value stands until the next. It is published at least one business day after the day it describes (the H.10 release is
  weekly), which is a fact for a signal, not for this description. The books' returns rebuilt from saved positions equal
  the saved returns to 1e-17. Their files end on 2025-04-24, so the rebound of 2025 is not measured.
- **P2 beta to SPY** (same day, both at 10% volatility, 2006-01 to 2025-04): SHY -0.24, IEF -0.30, TLT -0.32, dollar -0.29, gold +0.06,
  slow book +0.01, faster -0.14, breakout -0.11.
- **P3 worst tenth of months** (24 of 231; SPY averages -4.0% at 10% volatility): dollar +4.0%, faster +1.8%, breakout +1.3%, SHY
  +0.9%, IEF +0.8%, TLT +0.7%, gold +0.7%, slow book -0.3%. As a protection against bad months the slow book does nothing.
- **P4 events, regimes and change over time:** the falls are the events. At the fixed event dates the slow book (at
  10% volatility) was long shares at 33% of the book on 2007-10-09, 52% on 2018-02-05 and 27% on 2020-02-19, and still +18% at the low of
  2020-03-23. Pay a year by period: the slow book -2.5% (2006-09), +2.9% (2010-19), +3.5% (2020-25); IEF +4.5%, +5.7%,
  -4.3%. The correlation of SPY and IEF inside a fall was between -0.4 and -0.8 in every fall but 2022 (+0.13).
- **P8 redundancy:** the faster and the breakout book are one thing (daily correlation 0.97); slow with faster 0.58. IEF with TLT 0.91.
  Length is not depth, but they travel together: rank correlation 0.54 over 14 falls. Recession falls are 2000, 2007
  and 2020, two of them slow. So length, depth and recession cannot be told apart on this sample.

**Inside and outside the falls.** 981 of the 4,856 days lie inside a fall. A year of such days paid the dollar +25.2%, IEF +13.5%, the
faster book +12.8% and the slow book -5.4%; a year of the other days paid -3.6%, 0.0%, -0.4% and +3.8%. The slow book
earns its money when shares are not falling.

**Post hoc (added after the first run).**

- *Per session* the pay of the dollar does not rise with length (0.26% a session in fast falls, 0.09% in slow ones): a
  longer fall only adds up more days. For the trend books the pay per session itself changes sign (-0.37% and +0.07%).
- *Trend switch on the stock part of 60/40* (saved condition test, gated minus ungated, points of the book): 41.3 in
  2007-09, 15.6 in 2020, 11.3 in 2022. But the switch held 30% in shares on average against 60%. Holding 30% all the time
  would have saved 21.5, 11.4 and 8.0 of these. The timing added 19.8 in 2007-09 and between -2.6 and +4.3 in every other fall.
- *Down and back up to half:* over fall plus rebound the slow book made -21.3% in 2007-09 (+3.0% on the way down, -23.6%
  on the way up), +11.1% in 2015-16 and +6.5% in 2022.
- *Falls dated on the price without dividends* give a fifteenth fall (2023-07 to 2023-10, -10.3%). The gap of the slow book is then 21.7,
  of the faster one 25.9; gold and IEF are above zero on both numbers but lose that when one fall is left out.

**Post hoc, second reading (a second person, saved positions only, same days; `second_look` in crash_length.json).**

The question: what else could make the slow book pay more in the long falls? All in points at 10% volatility, daily returns added up.

| high | sessions | real | positions of the day of the high, untouched | worth of turning | commodities, real | commodities, untouched | shares, real |
|---|---|---|---|---|---|---|---|
| 2007-10-09 | 355 | +4.7 | -17.7 | +22.4 | -3.9 | -2.4 | +6.1 |
| 2010-04-23 | 49 | -7.5 | -6.4 | -1.1 | -1.8 | -1.3 | -5.6 |
| 2011-04-29 | 108 | -14.9 | -11.8 | -3.1 | -3.7 | -3.7 | -5.7 |
| 2015-07-20 | 143 | +14.3 | +15.3 | -1.0 | +16.7 | +17.2 | -0.9 |
| 2018-01-26 | 9 | -5.5 | -5.5 | 0.0 | -0.2 | 0.0 | -4.4 |
| 2018-09-20 | 65 | -11.8 | -15.5 | +3.7 | -7.2 | -6.0 | -3.1 |
| 2020-02-19 | 23 | -12.7 | -14.7 | +2.0 | +0.1 | -1.1 | -7.8 |
| 2022-01-03 | 195 | +19.2 | -5.6 | +24.8 | +10.0 | +5.9 | +4.4 |
| 2025-02-19 | 34 | -6.6 | -7.1 | +0.5 | -2.3 | -3.1 | -3.4 |

- *Two of three.* The mechanism of the card (waiting pays because the rule turns) is seen in 2007-09 and 2022. 2015-16 is not a case of it.
- *Gap by part.* Of the 20.8 points between slow and fast falls (added up, not compounded), shares give 8.5 and commodities 8.7.
- *A constant position does not explain it.* The book's average weights of 2006 to 2025, never changed, would have lost
  8.9 in the slow falls and 3.7 in the fast ones.
- *Volatility inside a fall.* One multiple for the whole window leaves the slow book between 7.4% (2018-09) and 28.2% (2020) a year
  inside the falls. With each fall itself at 10% it made +11.5% in slow and -4.7% in fast falls (gap 16.2, 11.7 or more
  with one fall left out); the dollar +16.2% and +3.6%. The sign stands.
- *Fewer shares.* A short in SPY with the dollar's beta (-0.29) would have made 5.6% in the slow falls against 20.6% for the
  dollar. The interest gap between the currencies and the cost of holding it are not in that number.
- *Base rate for Treasuries.* The 10-year yield fell in 10 of the 13 falls with inflation at 4% or lower. Over any stretch of the same
  length since 1993 it fell 51% to 59% of the time. So 77% is more than usual, and the other side is a single case (2022).

## 4. Failure conditions

- **A crash that runs its course inside a month** (`vol_spike`): confirmed in both cases since 2006 (2018-01 -5.4%, 2020-02 -12.3%).
  The slow book still owned shares at the low. Days with the VIX at 1.5 times its 21-day low: 40% of the days in fast falls, 10% in slow
  ones. The regime series is one session late, so this was counted from the VIX's own dates.
- **A sharp rebound after a bear market** (`bear_rebound`): confirmed. The slow book lost in all three rebounds (-23.6%, -3.2%, -11.7%)
  and made -20 bp a day on the 191 days of that state against +2 bp on the others (same day, not the day after). The daily number is partly true by
  construction: the state asks for shares that rose in the last month, so a book short shares has lost. The three rebounds are the evidence.
- **New: a fall of three to five months** (no proxy: length is unknown while it lasts). 2011 (108 sessions) cost the slow
  book 14.4% and 2018-09 (65 sessions) 11.2%, more than the average fast fall.
- **New, for Treasuries: a fall caused by rates** (`rates_rising`). One case, 2022: 10-year yield +228 bp, IEF -22.9%, TLT -20.9%.

## 5. Spec choices

None: no spec follows. What the design of a book can take from this:

- Scope: trend rules only, and never as cover for a fall shorter than about half a year. The bar rests on few cases: 108 sessions
  still lost, 143 paid, nothing in between, and the pay at 143 did not come from turning.
- Speed: the faster rule was better than the slow one in 4 of 4 fast falls, by 4.2 points on average and 1.5 without 2020, but
  it still lost 3.7% on average. A shorter lookback makes the gap smaller and does not close it.
- Universe: without its commodities the book would have paid nothing in 2015-16 and about half in 2022. That is a warning about
  the claim, not a reason to count on them: which way they stand at the next high is chance.

## 6. Economic case

Who, pressure, trace and returns all hold for the slow trend rule by the rules of the plan, in nine falls; the turn itself paid in two of
the three long ones. This is arithmetic of the rule more than
a discovery about markets, so an informed sceptic would accept the mechanism and ask what it changes. Two things:
the trend part of a book must not be counted as cover for a fall shorter than about half a year, and the own long shares of the
trend rule are the part that hurts there (-5.0 points of the slow book in fast falls). For Treasuries, gold and
the dollar the claim has no delay to work through; the dollar's pay grows with the days, that of Treasuries does not.
The sign the thesis predicts: pay of a trend rule below zero in short falls, above zero in long ones.

What this cannot say: whether nine falls are typical. 1987 lies in a reserved window and before the first day of
SPY, so the fastest fall on record is missing. It is not replaced by anything.

## 7. Predictive looks

Predictive looks: 0

P7-1 and P7-2 stay declared in the plan. Neither was released and neither was run.

## 8. Conclusion

Recommendation: narrow
Reason: the delay is real and belongs to trend rules. They own shares at the high and need 47 to 103 sessions to turn, so at 10% volatility the slow book lost 7.9% in fast falls and 12.8% in middle ones, and made 12.8% in slow ones; the gap of 20.7 stays above 16 whichever fall is left out. It is not a slope and not pure protection: the longest fall paid 3.0%, and the gain of 2015-16 came from commodity positions held before the high. Treasuries show no pattern with length (one fall flips their sign), gold pays little, the dollar pays from the first day. Because nobody knows the length while a fall lasts, this is a rule for what a trend part may be counted on for, not a trade. Next step: compare the base book's trend part with and without its own long shares, against simply holding fewer shares.
Concluded: 2026-12-23
Lead decision: narrow (lead, 2026-12-23). The card keeps one claim: a trend rule starts a fall still owning shares and first turns short after 47 to 103 sessions, so it is not counted as protection in falls shorter than about half a year. In longer falls only the turn belongs to the claim: at 10% volatility it was worth 22 points in 2007-09 and 25 in 2022, and nothing in 2015-16, where the gain came from commodity shorts held before the high. The dollar is a separate question and needs its own card. Paused (lead, 2026-12-27): the card opens again when the trend part of the base book is rebuilt; that part is then tested with and without its own long shares.

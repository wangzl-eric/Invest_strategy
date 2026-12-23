# EDA — IDEA-060 in contango the crude holder pays

*2026-12-23 · descriptive data to 2025-09-30 (EIA futures end 2024-04-05, so the curve is read to 2024-03) · no predictive look released or run · plan: [eda_plan.md](eda_plan.md) · owner page (Chinese): [2026-12-23_IDEA-060_原油基金换月_数据探索.html](2026-12-23_IDEA-060_原油基金换月_数据探索.html) · notebook: [eda.ipynb](eda.ipynb) · code: [oil.py](oil.py), [checks.py](checks.py), [explore_cells.py](explore_cells.py), [build_page.py](build_page.py)*

*Order: plan committed (`0eb750f9`) before any data were read; then the checks and the panels. "Same month" means the
sign of a month's own average slope beside that month's own return: it describes and cannot be traded.*

## 1. Economic logic

- **The statement is true and it is arithmetic.** A fund's return is the front price change plus the roll plus bills
  minus fees. From 2006-05 to 2020-03, while USO held the nearest contract, it made -20.2 log points a year: front
  price -9.0, roll -11.8, bills +1.1, fees and error -0.4. With flat prices the roll of a month is the slope at its
  start, so "in contango the holder pays" needs no test.
- **The economic claim is only the second half:** that the front price does not later move by the same amount in the
  holder's favour. It was not looked at here. The recorded replication (cited, not run again) found it on crude
  1985 to 2024, 2.5% a month, and much weaker in 2010 to 2024 (1.1% a month, t 0.8).
- **Who pays, as far as the data show:** holders do not leave in contango. USO traded a median 319 M$ a day in contango
  months and 258 M$ in backwardated ones; within calendar years the ratio is 1. Share counts are not in the lake.
- **Corrected thesis.** The curve tells an oil-fund holder this month's storage bill. It is large and lumpy: in contango
  months the roll took 1.42 points on average and 0.74 at the median. It is not one episode: 2008-11 to 2009-06 and 2015 to
  2016 (32 of 129 contango months) carry 53% of the cost, and the other 97 still cost 0.89 a month. It is a cost read for a book that already wants
  crude, not a source of return.

## 2. Implications: results

<!-- eda-checks:start -->
| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `holders_stay_in_contango` | who | Trading in USO does not dry up in contango months | median contango-month volume under half the backwardated one | holds — Median dollar volume a day, month by month; the count of fund shares is not in the lake. | contango_musd_day 319, backward_musd_day 258, ratio 1.24, same_year_contango 1, same_year_backward 1.01, months 216 |
| `contango_is_capped` | pressure | The slope has its longer tail on the backwardated side; extreme contango sits in gluts | skew below 0 without 2008-12 to 2009-03 and 2020-03 to 2020-05 | holds — The cap broke when tanks filled: outside two episodes the backwardated tail is the longer one. | skew_all -47.6, skew_without_gluts 1, p01_pct -7.1, p99_pct 5.8, p01_calm_pct -4.4, p99_calm_pct 5.9, deepest_1pct_in_gluts 0.85, days 7572 |
| `interest_is_part_of_contango` | pressure | Bill interest is part of contango, so the slope plus interest is above zero more often | the correction changes the sign on under 5% of days | holds — High bills went with less contango, not more: scarcity moves the curve far more than interest. | share_sign_changed 0.062, contango_share 0.605, contango_share_after_interest 0.543, median_slope_ann_bill_ge4 0.9, median_slope_ann_bill_lt1 -5.8, contango_share_bill_ge4 0.48, contango_share_bill_lt1 0.73 |
| `sign_persists` | trace | The sign lasts for months | month-end sign unchanged under 65% of the time | holds — Few long spells and many short flips around zero. | unchanged 0.86, unchanged_c1c4 0.91, spells 52, median_spell_months 3, longest_contango 38, longest_backward 29, acf1 0.56, acf12 0.08, months 374 |
| `month_end_is_typical` | trace | The month-end read agrees with the rest of the month and with other contract pairs | agreement under 75% | holds — Agreement with the majority sign of the month; pairs are compared at month-end. | month_end 0.91, day_5 0.94, day_10 0.94, day_15 0.91, c1c4 0.91, c2c4 0.89 |
| `lag_is_the_roll` | returns | USO minus the front price change equals the roll plus bill interest minus fees, same month | slope outside 0.8 to 1.2 or R2 under 0.5 | holds — An accounting identity up to roll dates, fees and the clock of the close; not a finding. | beta 1.14, se 0.07, r2 0.86, beta_without_2020_04 1.24, r2_without_2020_04 0.69, lag_pct_year -11.7, roll_plus_bills_pct_year -7.4, months 215 |
| `spot_is_the_noise` | returns | Most monthly movement is front price; the roll adds up over years | roll above 40% of monthly variance | holds — Same-month split of the contract-2 holder's log return, 1993-02 to 2024-03. | roll_share_of_variance 0.032, sd_front_month_pct 10.5, sd_roll_month_pct 3.1, years_roll_sign_is_slope_sign 0.84, corr_front_roll -0.19, front_pct_year 4.5, roll_pct_year -2.5 |
| `holder_paid_after_the_sign` (P7) | returns | Crude held after a backwardated month-end beats crude held after contango | not run: no predictive look is released | undecided — Declared, not released, not run. The recorded replication holds. |  |
| `equity_bear_hits_while_paid` | failure:equity_bear | The curve is still backwardated when a bear market starts; the front falls more than roll pays | front price up on average inside bear markets | undecided — Same months only. | months 29, front_pct_month -4.89, roll_pct_month -0.11, front_median 0.59, contango_share 0.59, entries 4, entries_backwardated 1, first_entries 2001-03-12, 2008-07-14, 2020-03-12, 2022-06-13 |
| `dollar_rally_hits_while_paid` | failure:dollar_rally | The front price falls in dollar rallies whatever the curve says | front price up in dollar rallies | holds — Dollar index from 2006 only. | months 29, front_pct_month -3.37, in_contango -3.3, in_backwardation -3.6, n_contango 22, n_backwardation 7, roll_pct_month -3.23 |
| `supply_shock_in_contango` | failure:supply_shock | Large price jumps also happen in contango months | no month with the front price up 10% or more in contango | holds — Counts jumps, not their cause: no supply series in the lake. | jump_months 48, in_contango 22, share 0.46, base_share 0.59 |
| `contango_as_a_forecast` | failure:contango_forecast | Steep contango comes after large price falls, so the sign alone cannot tell cost from forecast | slope unrelated to the past 12-month price change | holds — Describes; it does not decide between storage cost and forecast: no inventories in the lake. | rank_corr_slope_past12m 0.44, deepest_tenth_past12m_pct -30, rest_past12m_pct 8, front_same_month_contango -0.26, front_same_month_backward 1.3 |
<!-- eda-checks:end -->

*Post hoc (added after the first data run; not primary evidence):* the split of USO by a replica that holds contract 1
and moves out 8 sessions before expiry ($R^2$ 0.995 with USO's months; 8 chosen among 6, 8, 10, 12); USO against USL by
same-month sign; GSG on the crude front and roll; the monthly sign after bill interest. In `equity_bear_hits_while_paid`
the way entries are counted was changed after the first run (entries under 182 days apart are one episode: 28 became 4),
which moved the result from holds to undecided. The plan named UNG; it was not used, because no natural gas return was
needed.

*Second read (2026-12-23, another agent, own script from the raw files; post hoc):* the recession split had used FRED's flag
with its 700-day publication lag, so its "recession" months were the ones two years after each recession (63% against 59%);
dated by the month it happened (NBER dates, `knowledge/shared/eda/nber_cycles.yaml`) it is 71% against 58%. Macro series that describe are now dated by their own month; the P8
regression keeps the published dates. Also added: equal volatility for USO against USL, the bear months by sign, the worst-month
correlation without two months, the cost without the two gluts. The yearly-share chart was dropped (its text left out 1994,
2004 and 2014).

## 3. Standard panels

- **P1 signal and input audit:** EIA crude, ETF trading days 1993-02 to 2024-04-05 with no settle: contract 1 93,
  contract 2 261, contract 3 69, contract 4 303; skipped, not filled. One negative settle (-37.63 on 2020-04-20).
  Sessions without a trade: USL 11, BNO 27. Dollar volume 2025, M$ a day: USO 409, BNO 19.1, GSG 12.9, DBO 5.1,
  USL 0.3. USO changed its contract rule in spring 2020, so the split stops at 2020-03.
- **P2 linear relation (same month):** USO's lag behind the front on roll plus bills: slope 1.14 (se 0.07), $R^2$ 0.86.
  GSG's excess return on the crude front 0.67 and roll 0.75 (163 months, $R^2$ 0.89): the broad fund pays the same bill.
- **P3 tails:** USO daily volatility 2.30%, skew -0.65, excess kurtosis 9.9; worst days 2020-03-09 (-25.3%) and
  2020-04-21 (-25.1%); drawdown -98.2% from 2008-07-14 to 2020-04-28. In SPY's worst tenth of months USO made a mean
  -16% in 15 contango months and -4% in 7 backwardated ones; the gap is mostly 2008-10, 2008-11 and 2020-03.
  USO's correlation with SPY is 0.39 in all 233 months and 0.60 in SPY's 24 worst; without 2008-10 and 2020-03 the 22
  left give 0.20, so the rise is two months.
- **P4 events, regimes and change over time:** 59% of 374 months in contango; 16 spells of six months or more cover 83%
  of the time, the longest 2008-10 to 2013-06. Contango share (macro by the
  month it describes): recession 71% against 58%, but only 28 months in three recessions (6 of 8, 12 of 18, 2 of 2); CPI
  growth up to 1.5% 93%, above 2.5% 39 to 40%; Fed easing 49%, hiking 50%; wide credit spread 74% against 45%. The slope and CPI growth move
  together (rank correlation 0.46 in the same month, 0.47 with CPI one month later, on overlapping twelve-month
  changes). In the three recessions the deepest contango came after the start, never before it. The slope's mean
  shifts (CUSUM 1.56 against 1.358; breaks 2004-11 and 2017-11: +0.69%, -1.08%, +0.18% a month). Roll of the contract-2
  holder: +7.5 points a year 1993 to 2003, -8.6 in 2004 to 2013, -7.3 in 2014 to 2024-03.
- **P6 futures curve:** the first principal component (level) carries 96.9% of curve moves, slope 2.1%. Monthly sign agrees with crude:
  heating oil 68%, natural gas 63%, gasoline 52%; gasoline is seasonal (contango on 100% of February days, 0% of August
  days). Curves only: no return of these products was computed.
- **P8 redundancy:** seven same-day variables (oil's trailing year and volatility, SPY's trailing year, CPI, production,
  credit spread, bills) explain 34% of the monthly slope without 2020-04; the trailing year of oil alone 21%. The sign agrees with the
  sign of oil's trailing year in 66% of months. Not a copy of trend, and not independent of it.
- **P5 rotation:** not used (one asset, one state).

At equal 10% volatility over cash, 2008-01 to 2025-09 (213 months): Sharpe USO -0.16, USL 0.03, DBO -0.05, GSG -0.14,
XLE 0.23, SPY 0.66; worst drawdown USO -55%, USL -42%, SPY -33%; mean of SPY's 22 worst months USO -3.2%, SPY -5.2%.

## 4. Failure conditions

- **Demand collapse** (`equity_bear`): undecided. 29 months, front mean -4.89% and median +0.59%. The card says a
  backwardated curve falls hardest; inside bear markets it was the other way round: -7.7% a month (median -0.6%) in 17
  contango months, -0.9% (median +1.9%) in 12 backwardated ones, same month; the curve was still
  backwardated on the first day in 1 of 4 episodes, but that day comes when stocks have already lost a fifth. The card's
  2014 case is real: from July to October 2014 the curve was backwardated while the front lost 24%.
- **Dollar rally** (`dollar_rally`): holds. The front fell 3.3% a month in contango (22 months) and 3.6% in
  backwardation (7 months), so the curve gives no shelter.
- **Supply shock in contango:** no proxy in `regimes.py`. Of 48 months with the front up 10% or more, 22 were in
  contango. A rule that leaves crude in contango can miss a jump.
- **Contango as a forecast:** no proxy; needs inventories, which are not in the lake. The deepest tenth of contango came
  after a trailing-year price change of about -30% (against +8% otherwise), as both a glut and a forecast of recovery
  would have it.

## 5. Spec choices

None is released. If one is ever written:

- **State:** the slope plus bill interest, not the raw sign. Interest is a cost the fund's own bills pay back; it turns
  21 of the contango months, 7 of them in 2023. In those 21 the roll cost 0.1 point a month, in the other contango months
  1.4: they sit next to zero.
- **Pair and day:** little hangs on them. Month-end agrees with the month's majority sign 91% of the time (day 5, 10 and
  15: 94, 94, 91%), and with contracts 1 to 4 91%.
- **Universe:** a book's crude holding (USO, or the oil part of GSG). Not gasoline or natural gas. Copper was not looked at.
- **Action to compare:** a longer-dated oil fund beside the card's move to short Treasuries. The raw same-month gap
  (USO -2.5%, USL -1.2% in contango) is mostly USL's lower volatility. At equal 10% volatility over cash USL leads by 0.20
  points a month in 131 contango months (median 0.11) and by 0.12 (median 0.12) in 65 backwardated ones, and 83% of the
  contango gap comes from 2009, 2016 and 2020. So the state does not say which fund to hold. USL trades about 0.3 M$ a day.
- **Control to compare with:** a constant smaller crude weight equal to the rule's average weight, not the full holding.
  USO made less than cash from 2008 to 2025-09 (Sharpe -0.16) and contango covers 77% of the months from 2006-05 to
  2020-03, so any rule that holds less oil looks good on this history.
- **Data first:** EIA stopped on 2024-04-05. The lake has a signed-off exchange chain for later months; this study
  did not read it, because no number computed from it may be committed.

## 6. Economic case

Who, pressure and trace held. The returns link held only in its arithmetic half. A sceptic grants that contango costs the
holder and asks whether the price makes it good: this EDA cannot answer, and the one sample that could has been read. The
remaining case is a cost rule: the holder in contango pays whoever owns a tank, and a book that wants crude can choose
how much of that bill to carry. Sign: worse for the near-contract holder in contango. A book without crude has no use for it.

Against the plan's own criteria (section 5 there): the identity also holds for a broad fund (GSG), and "which fund" does not
survive equal volatility, so neither written reason for *narrow* is met as worded. *Conditioner* needs a state that says more
than trend, the dollar and stocks; two thirds of the slope is unexplained, which is not the same as useful. *Close* applies if
the thesis has no content beyond the identity; the recorded replication found some (the price did not take the roll back,
1985 to 2024), at t 0.8 in 2010 to 2024. Narrow is therefore a judgement: keep the arithmetic as a cost line where a book holds
USO or GSG, and drop the claim that a rule on it earns more. If the lead wants no cost line, close is equally supported.

## 7. Predictive looks

Predictive looks: 0

P7-1 and P7-2 are declared in the plan, not released and not run. One slip during the panels: a scratch script printed
the slope's rank correlation with oil's twelve-month change 3 to 12 months later, and with the dollar's. The numbers are
not used here, on the page or in the recommendation. A second scratch count sorted price-jump months by the sign of the
previous month-end; it was removed before any commit. Whoever writes a spec on crude should treat both as seen.

## 8. Conclusion

Recommendation: narrow
Reason: that the holder pays in contango is an identity (roll -11.8 of USO's -20.2 points a year), so it is not a return of its own; what is left is a storage-cost read, net of bill interest, for a book that already holds a crude fund, not for gasoline or natural gas. Whether the price later makes up for the cost was not tested, and the crude sample that could show it has already been read.
Concluded: 2026-12-23
Lead decision: close (lead, 2026-12-23). The arithmetic is accepted, and what is left of the claim is too small for our book: the recorded base book (run d8cba4eb, 2005-09 to 2025-03) held 0.34% of its money in USO and 0.55% in GSG on average, so even if both paid USO's full roll cost of 11.8 points a year the bill is about 0.1 point of the book a year. A test would also need a live crude curve and weekly inventories, which we do not have, and the crude history that could show whether the price makes up for the roll has been read. The narrow recommendation above stands as the record of the EDA.

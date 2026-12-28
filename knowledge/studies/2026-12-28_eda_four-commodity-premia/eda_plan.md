# EDA plan — IDEA-118 four commodity premia in one book

*Written 2026-12-28 (goal G315). Committed and pushed before any signal, position or return of this card is computed. Anything added after the first data run goes into `eda.md` marked post hoc, never back into this plan. What was known before: [known.md](known.md).*

*Changed once, 2026-12-28, after the lead read it and still before any data run of this card (first version: 04f83479). One definition of a joint fall for all years; the row `commercials_follow_producers` and its line; two rows released before the others; section 1a. No line of section 5 or 6 moved.*

*Changed a second time, 2026-12-28 13:31 Beijing time, on the lead's reading, before the rest of stage 1 and before any return is read. (a) The second test is look P7-3; "better than trend plus curve" stays line 6 and is read in the run of P7-1. The count stays nine. (b) What happens if the owner says no is fixed below. (c) One more row, `whole_contracts`, which decides nothing. (d) Positions set beside a joint fall that comes later: that question is dropped, not postponed. No line moved. The two stand-in rows had run by then (8aa1b116): skew is out, hedgers hold by one market. The lead wrote (b) before hearing the result for skew.*

*Added a third time, 2026-12-28 13:57 Beijing time, after stage 1 and before any return is read. One month sits on the edge of the joint-fall definition: **1998-07**. Shares fell 1.35%; the bond made +0.003% with the coupon by days, as section 3 defines it, and -0.006% with a coupon of one twelfth of a year. It is the only month from 1993-02 to 2021-12 that changes with the coupon. The definition stays, so the month is not a joint fall and the count stays 21. In stage 2 every line that reads the joint falls is shown once more with 1998-07 in, as the 22nd month, beside the version that decides. If the two versions differ on a line, the page says so first. No line moved.*

**In one paragraph.** Four things are said to pay in commodity futures: the price trend, the shape of the curve, standing opposite hedgers, and skew. Each is built in its plainest published form, given equal risk and decided once a month. Two questions: which of them still pays when the other three are held, and does the book earn in the months when shares and Treasuries both fall? 1993 to 2010 decides. 2010 to 2021 is a second test that can stop the idea and cannot rescue it. 2022 onward stays closed.

**Nothing below is released by this file.** The lead has released three things without commodity returns: the two stand-in rows (`weekly_skew_stands_in`, `commercials_follow_producers`) and the calendar of joint falls. The rest of stage 1 starts on the lead's word. Stage 2 (returns) needs the lead's written release, and the hedger part also needs the owner's own yes, because it sets positions against later prices.

**If the owner says no** (decided 2026-12-28, before any return is read): the book goes on with trend, curve and skew, provided `weekly_skew_stands_in` holds; line 3 then asks for two of three, and nothing else moves. If that row fails as well, the card stops. *That row has failed. So a no stops the card.*

## 1. Economic chain

- **Who:** producers who must sell futures to keep their loans (hedgers, curve). Investors who react slowly to news about things that take years to dig or grow (trend). Buyers who overpay for a market that might jump (skew).
- **Pressure:** steady selling by producers, a price that moves toward its new level over months, and markets with rare large gains priced too high.
- **Trace:** producers more short than usual, a near contract above the next one, a run of same-sign months, and a lopsided year of weekly returns.
- **Returns:** the 19 markets of IDEA-105, one month ahead. A shock that hurts shares *and* Treasuries is often a supply or inflation shock, and it moves commodities for months. That is why the joint falls are the test.

## 1a. How fresh this is

- **The first test is only partly new.** For trend and curve 1993 to 2010 was read four times. Only skew, the hedgers' side, and the cut to joint falls are new there.
- **A joint fall is part of what is known.** In a joint fall a 60/40 mix loses, so nearly all of these months lie among the 77 down months in which trend plus curve is already known to have beaten the long-only portfolio. A good result in them is weaker evidence than a result on fresh months, and the page must say so beside line 1.
- **For 2011 to 2021 the average of trend plus curve is known to be zero.** The second test starts with half the book known.
- **IDEA-117 can appear only in the second window:** its reports by trader class start in 2006.
- **The only clean years are 2022 onward.** They stay closed, and only the owner opens them.

**If what is new cannot be measured, there is nothing to test.** Before 2010 skew must come from weekly returns, and before 2006 the hedgers must be the old report's commercials. Two rows of section 2 ask whether these stand-ins do their work where both can be seen. A part whose stand-in fails is left out of the book in both windows and is not replaced. If both fail, the card stops here.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `data_suffice` | trace | all four signals are there, and there are enough joint falls to ask the question | Stage 1; share of months with at least 12 markets holding all four; count of joint falls | over 95%; 25 to 45 months | under 80% of months, or fewer than 20 joint falls | descriptive |
| `commercials_are_short` | who | those who must be safe are sellers: the commercials are net short | Stage 1; share of market-months, 1994 to 2010-05, with the 52-week lean above zero | 65% to 85% | under 50%: the hedger part then has no payer and leaves the book | descriptive |
| `four_orders_differ` | failure:one_bet_under_four_names | the four are not one bet under four names | Stage 1; mean monthly rank correlation of each of the six pairs of scores | hedgers and curve, trend and curve 0.2 to 0.5; others near 0 | two or more pairs above 0.7 | descriptive |
| `weekly_skew_stands_in` | trace | a year of weekly returns ranks markets as a year of daily returns does | Released first; CME 2010-06 to 2021-12, mean monthly rank correlation of the skew of 52 weekly returns (at least 46) with the skew of 252 daily ones (at least 230), months with at least 12 markets | 0.6 to 0.8 | below 0.5: skew leaves the book in both windows | descriptive |
| `commercials_follow_producers` | who | the old report's commercials move with the producers, market by market, so before 2006 they can speak for them | Released first; positions 2006-06-13 to 2021-12-31. Per market the weekly correlation of the commercials' lean with the producers' lean; a market *follows* at 0.7 or more. Beside it the mean monthly rank correlation of the two 52-week leans | about half the markets, not oil and gas | fewer than 12 of the 19 markets follow, or the rank correlation is below 0.5: hedgers leave the book in both windows | descriptive |
| `fixed_list` | pressure | the pressure comes and goes, so each part changes its mind | Stage 1; per part, the share of rank variance that is a market's own average rank | hedgers about two thirds, others under one third | over one half: named "a fixed list", and stage 2 shows that part against its own average positions | descriptive |
| `book_in_joint_falls` | returns | the book earns when shares and Treasuries both fall | Stage 2, P7-1 | above zero | section 5, line 1 | predictive |
| `parts_beside_each_other` | returns | at least two of the four pay beside the other three | Stage 2, P7-2 | trend and one more | section 5, line 3 | predictive |
| `better_than_two` | returns | the book is better than IDEA-105's two | Stage 2, read in the run of P7-1 | a little | section 5, line 6 | predictive |
| `without_1998_and_2008` | failure:one_or_two_years | the result does not hang on one or two years | Stage 2, the same numbers without 1998, without 2008, without both | smaller, same sign | section 5, line 2 | descriptive |
| `sudden_stop` | failure:vol_spike | in a sudden stop of demand every commodity turns and the book loses | Stage 2, the book's mean in `vol_spike` months beside the others | below the other months | shown, decides nothing | descriptive |
| `second_test` | failure:post_2021 | the pay did not vanish when index money came in | Stage 3, P7-3, 2010-06 to 2021-12 | weaker than before | section 6 | predictive |
| `whole_contracts` | trace | the book can be held with whole contracts by a small investor | Stage 1; section 3, *Whole contracts*; share of positions that round to zero at 100,000, 300,000 and 1,000,000 dollars | many at 100,000, few at 1,000,000 | shown, decides nothing | descriptive |

`failure:post_2021` can only be approached: this card may not read 2022 onward, so the row reads the ten years before it.

The expected count of joint falls is not blind: a count by a similar definition was known when the row was written. It says how many such months there are, not what any book earned in them.

**Where the lines of the two stand-in rows come from, and what was known.** 0.7 is the line that IDEA-061's plan used for the same comparison before anyone had seen it. 12 is the smallest number of markets a part of this book may hold. 0.5 is the line this plan set for skew in its first version. The hedger row is not blind: IDEA-061 found a median weekly correlation of 0.78 over 20 markets to 2025, -0.26 in crude oil, 0.24 in natural gas, and a rank correlation of 0.59. So the second half of its line was expected to hold; how many markets follow was not known. For skew nothing was known.

Of the other rows of stage 1, two can stop the card: `data_suffice` and `four_orders_differ`.

**If stage 1 takes a part out** (hedgers or skew), the book is the mean of the parts that are left, and line 3 of section 5 still asks for two of them. If only trend and curve are left, the question is IDEA-105's own and the card stops.

## 3. Definitions, fixed now

**Markets.** The 19 roots of IDEA-105's monthly re-read: energy (WTI, Brent, natural gas, heating oil, gasoline), metals (gold, silver, copper, platinum, palladium), and agriculture (corn, soybeans, wheat, soybean meal, soybean oil, rice, live cattle, lean hogs, feeder cattle). A market without a hedger score holds no hedger position and keeps the other three. No sugar, coffee, cocoa or cotton: they are not in that universe, and adding markets now would be a search.

**Month.** Prices are the month's last usable session, as in IDEA-105's [re-read plan](../2026-12-19_eda_commodity-trend-carry/signoff_reread_plan.md), section 3. $r_{i,t}$ is the change of the back-adjusted price over last month-end's price. A position is decided at month-end $t$ and earns $r_{i,t+1}$. $\sigma_{i,t}$ is the exponentially weighted volatility of monthly returns, span 12, at least 12 returns.

| part | score $s_{i,t}$ | form and source |
|---|---|---|
| trend | the sign of the sum of the last 12 monthly returns | Moskowitz, Ooi & Pedersen (2012); every market long or short |
| curve | mean over the last 12 month-ends of $\ln(P^{near}/P^{next})$ a year, at least 10 of them | Koijen, Moskowitz, Pedersen & Vrugt (2018), the 12-month mean, because crops and gas have seasons; ranked |
| hedgers | mean over 52 weeks (at least 46) of (short - long)/(short + long) of the old report's commercials | Basu & Miffre (2013), Kang, Rouwenhorst & Tang (2020); ranked, long where they are shortest |
| skew | minus the skewness of the last 52 weekly returns, at least 46 | Fernandez-Perez, Frijns, Fuertes & Miffre (2018) use a year of daily returns; the data allow only weekly ones before 2010; ranked |

**From score to position.** Trend: $w_{i,t} = s_{i,t}/\sigma_{i,t}$. The three ranked parts: $w_{i,t} = (\mathrm{rank}_{i,t} - \overline{\mathrm{rank}}_t)/\sigma_{i,t}$ over all markets with a score. At least 12 markets, else no position that month. No class limits, no buffer, no cap on a market.

**Equal risk.** Each part is scaled to 10% volatility by its own trailing 12 months (at least 6), using only months already over. The book is the mean of the four, scaled the same way to 10%. Positions of the four parts are added per market before trading, so opposite positions cancel and cost nothing.

**Hedger positions are used late on purpose.** At month-end $t$ only reports whose counting day is at least 28 days earlier are used, in all years. The CFTC published every two weeks from 1992 and weekly from 2000, with a delay of three business days from 1992 ([CFTC](https://www.cftc.gov/MarketReports/CommitmentsofTraders/AboutTheCOTReports/index.htm)). So every report used was public well before the month-end that uses it. For a 52-week mean the delay costs little.

**Market codes change, and the series must not break there.** While this plan was written the names, codes and counting days of the old report were listed; no position was read. The lake holds a report for every week from 1993. Corn, soybeans and wheat changed their code at the start of 1998 (002601, 005601 and 001601 before), hogs during 1996 (054641 before) and gasoline during 2006 (111652 before). The old and the new code are joined, because the lean is a ratio and does not depend on the contract's size. On a day with both, the code with the larger open interest counts. Brent has no code before 2010-06, so it has no hedger part in the first test. Palladium has gaps in 2000 to 2002 and rests until it has 46 weeks again. A test of the stage-1 code checks the five joins.

**Cost.** Per contract and side one tick of slippage as in the contract specification, plus the fee, over price times multiplier: IDEA-105's own function. Trades are the changes of the netted positions, and a changed contract adds a sale and a purchase. Shown at one, two and three times.

**Joint fall, one definition for 1993 and for 2021.** A calendar month in which both lose:
- *shares:* the S&P 500 with dividends, read as SPY's total return from the last session of the month before to the last session of the month. SPY starts on 1993-01-29, so the first month is 1993-02;
- *Treasuries:* a 10-year par bond bought at the 10-year yield $y_0$ of the last yield day of the month before and priced at the yield $y_1$ of the month's last: $1 + r = \left[\frac{y_0}{y_1}(1 - v) + v\right](1 + y_1/2)^{2\Delta}$ with $v = (1 + y_1/2)^{-20}$ and $\Delta$ the days between over 365.25. This is the function of the 1970 to 1992 base book. An unchanged yield earns the yield.

The yields are dated by the day they were observed, because the month is only marked, never traded on. *Reported with it, before any return:* how many months the fund pair SPY and IEF marks in the same way from 2002-08 to 2021-12, and how many of the 77 down months of IDEA-105 are joint falls. Dates only.

**Whole contracts** (row `whole_contracts`; sizes only, no return of any part or of the book is computed). At each month-end from 2010-06 to 2021-12 with positions in every part that is left:
- *risk:* the covariance of the last 52 weekly returns of the markets (at least 46). Each part is scaled to 10% volatility with it, the parts are averaged, and the mean is scaled to 10% again. Stage 2 scales by a part's own past returns instead; that would compute them, so it is not done here;
- *contracts:* capital times weight over (settle of the held contract times its size), rounded to the nearest whole number;
- *sizes:* once with the full contract only, once with the smaller one where one is confirmed: one tenth for WTI, natural gas, gold, copper, corn, soybeans, wheat, soybean meal and soybean oil, one fifth for silver ([energy](https://cmegroup.com/articles/faqs/micro-henry-hub-natural-gas-futures-and-options-frequently-asked-questions.html), [grains](https://www.cmegroup.com/articles/faqs/faq-micro-agriculture-futures.html), the others in the repo's contract list). For Brent, heating oil, gasoline, platinum, palladium, rice and the three livestock markets none was confirmed, so the full one counts;
- *shown:* the share of positions that round to zero, and the volatility of the difference between the rounded and the exact book as a share of 10%. For all months and for 2021 alone.

These are today's contracts at the prices of those years; most of the small ones did not exist then. The sizes of capital are round numbers and say nothing about anyone's account.

**The simple portfolio.** The same markets, all long, $1/\sigma_{i,t}$ each, scaled the same way to 10%, same cost.

**The second yardstick.** IDEA-105's frozen rule, trend plus curve, by the code of its re-read, same months, same 10%. Its settings are not touched and its own reserved last run is not used.

**Beside the other three.** Each part's monthly return at 10% volatility, after its own cost, is regressed on the returns of the other parts. The intercept is what the part earns that they do not. All months of the first test, the same months for every part.

**Errors.** Newey-West with 5 lags, by formula, one-sided in the direction the thesis states. No resampling and no made-up data.

**Known answers, to become tests before any data run.**
1. Three markets, scores 5, 1, 3 and volatility 0.2 each: ranks 3, 1, 2, positions 5, -5, 0.
2. Twelve monthly returns that add up to +4%: trend score +1; to -4%: -1.
3. Near 102, next 100, two months apart: $\ln(1.02)\cdot 6 = 11.9\%$ a year.
4. Commercials short 60, long 40: lean 0.2.
5. Weekly returns that are 0 except one of -10%: skewness below zero, so the score is above zero.
6. Two parts, +3 and -2 contracts in one market: the book trades 1, not 5.
7. Month-end 31 March: the report counted on 3 March may be used, the one of 4 March may not.
8. Shares -1.0%. Yield 4% before and after, 30 days: the bond earns $1.02^{60/365.25} - 1 = +0.33\%$, not a joint fall. Yield from 4.0% to 4.1%, 30 days: price 0.99186, return -0.48%, a joint fall.
9. A book with gross positions of 1.2, 1.8 and 1.5 times capital: mean 1.5, which holds.

## 4. P7 predictive looks (counted; at most 3)

P7-1 and P7-2 read pysystemtrade only, to 2010-05. They run together, once, on the lead's written release and the owner's yes. P7-3 reads CME only and runs only as section 6 says, on its own written release. It can end the card, so it stands in the ledger as a look.

- P7-1: in the months in which shares and Treasuries both fall, does the book of the four parts earn more than zero after cost, horizon 21 sessions, time_series
- P7-2: do at least two of the four parts earn something the other three do not, read as the second-highest t of the four intercepts, horizon 21 sessions, time_series
- P7-3: on 2010-06 to 2021-12, does the same book earn more than zero after cost over all months and in the joint falls, horizon 21 sessions, time_series

Line 6 of section 5, better than IDEA-105's trend plus curve, is read in the run of P7-1. It is a hurdle and gives no extra chance to pass, so it is not a look of its own.

With the six looks of the parent cards the question then stands at **nine**. A later spec declares at least nine tries, plus the re-reads named in [known.md](known.md).

## 5. The lines of the first test, 1993-01 to 2010-05

The first months go into the signals and the two scalings, so the book itself runs from about 1995-02, some 184 months. All numbers after one time the cost and at 10% volatility unless said.

| line | holds | stops the card |
|---|---|---|
| 1. joint falls | mean of the book above zero with $t \ge 1.65$, and above the simple portfolio | mean at or below zero |
| 2. without 1998, without 2008, without both | in each of the three, the mean in the joint falls is above zero and at least half of the full one, and the mean of all months is above zero | either mean at or below zero in any of the three |
| 3. each part beside the others | at least two of the four intercepts have $t \ge 1.65$ | none has |
| 4. capital | mean gross position at most 1.5 times capital at 10% volatility | above 2 times |
| 5. twice the cost | the mean of all months and the mean in the joint falls both above zero | either at or below zero |
| 6. against IDEA-105's rule | the book earns more over all months **and** in the joint falls | less in both |
| 7. against the simple portfolio | the book earns more over all months | the simple portfolio earns more over all months **and** in the joint falls |

**Why these numbers.** Line 1 uses the usual 5% line, one-sided, because the thesis names the direction before the run. It is a strict line: at 10% volatility and about 35 joint falls, $t = 1.65$ needs roughly 0.8% in an average such month ($1.65 \cdot 2.9\% / \sqrt{35}$). Line 3: if none of four independent parts paid, two or more would still pass in 1.4% of cases ($1 - 0.95^4 - 4\cdot0.05\cdot0.95^3$). Line 4 is the capital the base book may use. Half of the effect in line 2 is the point at which one year would be the larger part of it.

**One of three ends.**
- **On to the second test:** all seven hold.
- **Stop:** any one of the seven stops the card.
- **Not decided:** anything else. The lead reads it. No line moves, no part is dropped to make the rest pass, and no second version is run. A book of the parts that did well would be a new card, and it would count all of this.

**Shown and deciding nothing:** drawdown, Calmar ratio, worst month, skew, beta to the S&P 500 (itself and at 10% volatility) and to 60/40, results by class, by year and by part, the sum of the four parts' positions over time, the three worst stretches with the event-study tool, and Holm-adjusted p-values for line 3.

## 6. The second test, 2010-06 to 2021-12

A separate test on CME settles from end to end, never joined to the first. Same code, same definitions, no line refitted.

**It is not fresh.** IDEA-105 has read trend and curve on these years and found nothing on average, and IDEA-058 has read skew. Only the hedger part and the joint falls are new. So it can stop the card and cannot save it.

- **It is look P7-3**, counted when it runs.
- **Runs only if** the first test ends in *on to the second test*, and only on its own written release.
- **Stops the card if** the book's mean over all months, or its mean in the joint falls, is at or below zero after cost, or it needs more than 1.5 times capital.
- **Shown beside it:** skew from daily returns, the producers alone in place of all commercials, and IDEA-117's pair (all four classes, chosen now) as a small line of its own. None of them enters the book or changes the end.
- All numbers of this part stay on the owner's Mac. The repo gets the words.

2022 onward stays closed: it is the only stretch left for a last run of this card or of IDEA-105, and 2022 is the year with the most joint falls.

## 7. Standard panels

- **P1 signal and input audit:** required. Stage 1: coverage per market and part, repeated prices, months without a session, the four scores for one market and month rebuilt by hand.
- **P4 events, regimes and change over time:** required. Stage 1: how the four orders change over the years. Stage 2: the book by year and in the states above.
- **P8 redundancy:** required. Stage 1: rank correlations of the four with each other and with trailing volatility.
- **P2, P3:** used in stage 2: slope on shares, on Treasuries and on the simple portfolio, and the worst tenth of months.
- **P5:** used, by class.
- **P6 futures curve:** used in stage 1 for the curve part's own input.

## 8. Physical stocks: on paper only

"Own what is scarce" would be the most direct form of the curve part: a market pays its holder when stocks are low (Gorton, Hayashi & Rouwenhorst, 2013). It is **not** a fifth part here. Nothing was downloaded.

| what | where | from | first prints kept? | size | how sure |
|---|---|---|---|---|---|
| US crude, gasoline and distillate stocks, weekly | EIA, Weekly Petroleum Status Report | 1982 for the oldest series, 1990 for others | the [history table](https://www.eia.gov/dnav/pet/pet_stoc_wstk_dcu_NUS_W.htm) is revised; old weekly reports are archived page by page; one change of definition in 2005 | a few MB | start years and errata seen on EIA's pages; the archive not opened |
| US grain and oilseed ending stocks, monthly forecasts | USDA, WASDE | data files from 2010-04 | **yes**: the [files](https://usda.gov/historical-wasde-report-data-3) hold each number as published that day, without later revisions | a few MB | read on USDA's page |
| the same, before 2010 | scanned WASDE reports at Cornell's library | said to be 1973 | yes, as documents, to be typed or parsed | thousands of pages | not confirmed |
| US natural gas in storage, weekly | EIA | said to be the 1990s | revised; first prints not found | under 1 MB | not confirmed |
| metals in exchange warehouses, daily | LME, COMEX | - | no free history found | - | not confirmed |

**What follows.** First prints exist from 2010 for grains only. Before that a test would use revised numbers, which nobody had at the time. So it fits the second window and four or five markets at best, and it is too thin for a card today. If it is wanted, the first question is the WASDE files: free, small, first prints. A download is the owner's decision.

## 9. Order of work

1. The two stand-in rows and the calendar of joint falls (released and run 2026-12-28).
2. The rest of stage 1 (released by the lead 2026-12-28, no returns), with the nine known answers as tests.
3. The lead's written release for stage 2, and the owner's yes for the hedger part.
4. Stage 2 once, with a second program written apart. Then one page for the owner.
5. Stage 3, look P7-3, only as section 6 says.

**Not in this work, dropped 2026-12-28:** how funds or hedgers stood *before* a joint fall. Even during these months the funds took no common side, and 12 to 14 months cannot tell.

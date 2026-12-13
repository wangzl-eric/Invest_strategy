<!-- 2026-12-13: created by researcher event-flows (lead goal G119, theme rate-shock). Tables are filled by report.py; edit the prose here. -->
# Rate shocks and the base book

**A re-read of two recorded runs. No new backtest, no trial.** The same text with hover, zoom and the daily charts: [`report/index.html`](report/index.html) (download it and open it in a browser).

## In short

The base book splits its risk into five sleeves, but it really holds about two bets: stocks, and the 10-year real yield (what Treasuries pay after inflation). When that yield jumps, Treasuries, TIPS and corporate bonds fall together, and they hold 72% of the money. In the 17 jumps of 0.4 points or more since 2012, the book without its trend gate lost in 16, by 3.1% on average.

The recorded book has the gate and lost 0.6% on average: in the long jumps of 2022 and 2023 the gate had already moved it to cash. In sudden jumps, or right after a rally, the gate is too late: May to June 2013 cost 2.1%, March 2020 7.3%. The new design `base_book_v1` drops this gate and has not been run.

How sure: the exposure is measured on every day since 2012, not read off a few bad weeks. A warning is another matter. None of the six signs we checked warns reliably. Five were on at the start of a jump about as often as on any other day, or less; the sixth, VIX above its three-month value, stands out only in the crisis of 2008 and 2009. The most useful one, the real yield up 0.25 points in a month, is on for only 12% of days and caught 25 of 29 jumps, but a month after the low, with half of the jump gone.

| what | kind | made on | data to |
|---|---|---|---|
| **recorded book**: `rp_trend_book_v1`, run `d8cba4eb` | re-read of a recorded run's saved daily frames, no new backtest | run 2026-11-04, re-read 2026-12-13 | 2025-03-25 |
| **plain book**: the same sleeves without the trend gate, the ungated arm of the recorded condition test `cond_thresh_disp_gate_track_a_rp` | re-read of a recorded run's saved daily frames, no new backtest | run 2026-11-05, re-read 2026-12-13 | 2025-03-25 |
| 60/40 and SPY, with the books' costs | computed from the runs' saved prices | 2026-12-13 | 2025-03-25 |
| yields, VIX, dollar (FRED); Treasury option volatility (IDEA-080's saved series) | read from signed-off data | 2026-12-13 | 2025-09-30 |
| `base_book_v1` | design only, not run | not run | not run |

## The numbers that carry it

- **One yield explains 53% of the plain book's daily moves.** Stocks explain 23% and breakeven inflation 2%. In a 60/40 it is the other way round: stocks 93%, the real yield 4%.
- **All ten of its deepest falls came with a higher real yield.** Random stretches of the same lengths: five of ten.
- **TIPS are its largest real-yield position, not its inflation hedge.** They are 21% of the money and 44% of the exposure, and the largest losing holding in each of the five shocks below.
- **January to October 2022:** plain book −13.1%, recorded book +0.5%, 60/40 −18.5%.
- **2014 to 2016:** recorded book −0.5%, plain book +3.9%, 60/40 +22.4%.

![What the books returned in each of the 17 jumps of the real yield since 2012](report/shocks.png)

Each row is one jump: the 10-year real yield rose at least 0.4 points before falling back by as much. The number after the dates is its rise in points. The dates are only known afterwards, so the chart shows exposure, not something one could have traded.

## What we learned

1. **Equal risk per label is not equal risk per cause.** Three of the five sleeves are bonds and carry 71% of the book's variance. Their daily returns correlate 0.59 on average. A limit on each sleeve does not see this; a limit on the group would.
2. **The gate is what saved the recorded book in slow shocks.** It sells what has been falling for weeks. `base_book_v1` replaces it with a trend sleeve that can also go short. Whether that makes up for the core's loss is for its own run to show.
3. **Right after a rally the gate is wide open.** On 1 May 2013 it raised bonds from 37% to 65% of the book; two sessions later yields began their jump.
4. **No sign warns reliably before a jump, so a rule has to react to one.** It then earns only if a jump that has run for a month goes on. Published evidence cuts both ways: slow holders keep selling for weeks (mortgage hedgers, bond funds), yet since 2000 long yields have given back, within a year, most of what they gained together with short-term rates. That question is card IDEA-092.
5. **2014 to 2016 was the design, not a fault.** US stocks and long Treasuries paid best; commodities, gold and most foreign stocks lost. The book is built not to lean on one asset, and the two largest trends on offer, falling commodities and a rising dollar, were out of its reach.

## Other patterns, observed and not tested

- **March 2020 ran through the same channel.** The real yield rose 1.12 points in eight sessions and the plain book lost 10.5%. The dash for cash and the rate shock differ in speed and cause, not in what they hit.
- **The exposure grew fourfold.** A one-point rise of the real yield cost the plain book 1.3% in December 2012 and 5.5% in April 2023. It is also larger when yields are volatile (correlation 0.33), the opposite of what sizing on volatility is for.
- **A gate that knows nothing can look good in bad months.** Random gates that sit out half the time pass our crisis-month test 10% of the time, against 1.7% for a fair test, because at matched volatility they simply hold less. On the Sharpe difference they pass 0.3%. So IDEA-092 is to be judged on the Sharpe difference, and a crisis-month pass should be read beside its Sharpe (`metric_null.py`).

## What I would do next

1. **IDEA-092: step out of bonds while a jump of the real yield is under way.** The [card](../../reports/IDEAS.md#idea-092) and its [test plan](../2026-12-13_eda_real_yield_gate/eda_plan.md) are written. *Added later on 2026-12-13:* the plan has been run on the owner's go, and the [result](../2026-12-13_eda_real_yield_gate/eda.md) is to close the card. From 2012 to 2021 stepping out paid on 4 of 26 alarms and cost 0.41% of the book on average. The lead decides.
2. **Two design questions for `base_book_v1`, on economic grounds, before it is run.** Cap the four bond sleeves (Treasuries, TIPS, credit, carry) as one group, since they hold four of its seven equal votes. And hold short TIPS instead of `TIP`: they keep the inflation protection with far less of the real yield. Short TIPS funds are not in the lake.

## How the two books work

Both hold 18 ETFs in five sleeves: stocks (SPY, IWM, EFA, EEM, EWJ), Treasuries (SHY, IEF, TLT), TIPS (TIP), credit (LQD, HYG, EMB) and commodities (GLD, SLV, USO, CPER, DBA, GSG).

- **Inside a sleeve**, an ETF's weight is one over its volatility: $w_i \propto 1/\sigma_i$, with $\sigma_i$ from the last 63 sessions. A calm ETF gets more money, so each brings the same risk. In a crash the calm ones are the surprise: they were large because they had been calm.
- **Across sleeves**, each brings the same share of the book's risk: $w_s(\Sigma w)_s$ is equal for all five, with $\Sigma$ from 252 sessions. The idea is that no single kind of crisis dominates.
- **Size.** The target is 10% volatility, with at most 25% in one ETF. The plain book holds at most its own capital, the recorded book up to 1.5 times. These caps bind: the plain book ran at 4.0% volatility with 86% invested, and the 25% cap holds short Treasuries back on 92% of days and TIPS on 27%.
- **Trend gate, recorded book only.** Each weight is multiplied by $\mathrm{clip}(z_i, 0, 2)/2$, where $z_i$ averages trend signals over 8 to 320 sessions. A falling ETF goes to zero and its money to Treasury bills. That earns in slow falls and is too late in sudden ones.
- **Trading.** Once a month, decided at the close, filled at the next open, net of IBKR commissions and 5 hundredths of a percent slippage.

**Exposure.** An ETF's sensitivity to the real yield is the slope $\beta_i$ of its daily return on the daily change of the yield over the last 252 sessions. The book's exposure is $D = -\sum_i w_i \beta_i$: the percent it loses when the real yield rises one point. The plain book averages 3.4.

![The plain book's exposure to the 10-year real yield, by sleeve: percent lost if the yield rises one point](report/exposure.png)

## The same volatility: 10% a year

The idea of IDEA-092 has no return curve: one comes only with a recorded test. These are the books it would be judged against. Each return over cash is multiplied by one number for the whole history, so that everyday risk is equal. The plain book would need 2.2 times its capital on average, the recorded book 1.9 times on average and 4.5 at the peak, far above their limits: this is a comparison after the fact, not a sizing.

![Growth of 1 and fall from the last high, every stream at 10% volatility, March 2012 to March 2025](report/growth_vol10.png)

<!-- table:vol_10 -->

|  | plain book | recorded book | 60/40 | SPY |
|---|---|---|---|---|
| return over cash times | 2.53 | 4.23 | 1.04 | 0.61 |
| volatility | 10.0% | 10.0% | 10.0% | 10.0% |
| Sharpe | 0.14 | 0.26 | 0.78 | 0.77 |
| return over cash, a year | 1.35% | 2.60% | 7.76% | 7.73% |
| deepest fall | −33.9% | −28.0% | −22.1% | −21.5% |
| return over cash / deepest fall | 0.04 | 0.09 | 0.35 | 0.36 |
| 2022 | −27.1% | −2.1% | −17.4% | −10.1% |
| skew, monthly | −0.70 | −0.02 | −0.39 | −0.42 |

<!-- /table -->

## The same deepest fall: 10%, the owner's line

![Growth of 1 and fall from the last high, every stream at a 10% deepest fall, March 2012 to March 2025](report/growth_maxdd10.png)

<!-- table:maxdd_10 -->

|  | plain book | recorded book | 60/40 | SPY |
|---|---|---|---|---|
| return over cash times | 0.71 | 1.39 | 0.48 | 0.27 |
| volatility | 2.8% | 3.3% | 4.6% | 4.5% |
| return over cash, a year | 0.38% | 0.85% | 3.55% | 3.47% |
| deepest fall | −10.0% | −10.0% | −10.0% | −10.0% |
| return over cash / deepest fall | 0.04 | 0.08 | 0.35 | 0.35 |
| 2022 | −6.9% | +0.7% | −7.0% | −3.4% |
| skew, monthly | −0.49 | +0.07 | −0.35 | −0.38 |

<!-- /table -->

All four are net of the same costs. This window holds one long bull market in US stocks and the worst bond market in decades, so it is hard on a bond-heavy book: up to 8 November 2021 the plain book's Sharpe was 0.53, over the whole window 0.14. The dotted line, the end of 2021, is where IDEA-092's test plan stops reading.

## The five shocks

<!-- table:episodes -->

| stretch | 10-year yield / real / breakeven, points | plain book | recorded book | 60/40 | SPY | plain book by sleeve, points |
|---|---|---|---|---|---|---|
| 2 May 2013 to 25 Jun 2013 (37 sessions) | +0.94 / +1.26 / −0.32 | −3.0% | −2.1% | −2.8% | −0.2% | TIPS −1.13, credit −1.04, Treasuries −0.53, stocks −0.17, commodities −0.13 |
| 26 Jan 2018 to 8 Feb 2018 (9 sessions) | +0.19 / +0.19 / +0.00 | −1.9% | −2.6% | −6.6% | −10.1% | stocks −0.77, credit −0.48, TIPS −0.31, commodities −0.21, Treasuries −0.16 |
| 10 Feb 2021 to 31 Mar 2021 (34 sessions) | +0.59 / +0.43 / +0.16 | −1.1% | −0.5% | −0.6% | +1.9% | Treasuries −0.41, TIPS −0.38, credit −0.26, stocks −0.03, commodities −0.02 |
| 3 Jan 2022 to 24 Oct 2022 (203 sessions) | +2.62 / +2.63 / −0.01 | −13.1% | +0.5% | −18.5% | −19.8% | credit −3.82, Treasuries −3.76, TIPS −2.89, stocks −2.26, commodities −0.34 |
| 31 Jul 2023 to 19 Oct 2023 (57 sessions) | +1.01 / +0.89 / +0.12 | −4.0% | +0.2% | −6.5% | −6.5% | credit −1.18, stocks −1.07, TIPS −0.90, Treasuries −0.88, commodities +0.00 |
| 31 Dec 2013 to 30 Dec 2016 (756 sessions) | −0.59 / −0.30 / −0.29 | +3.9% | −0.5% | +22.4% | +28.7% | commodities −1.62, stocks +0.51, TIPS +1.44, Treasuries +1.75, credit +2.18 |

<!-- /table -->

Yields are in percentage points. Losses by sleeve are weight times return, summed over the days. In each shock the largest losing ETF of the plain book was TIP. Goal G114 reviews the recorded book's eleven worst stretches day by day (`alpha_research/research/strategies/base_book_v1/episodes/`); its dates differ by a day or two, because here a stretch runs with the real yield.

### May and June 2013: the Fed hints at buying fewer bonds

**What happened.** On 22 May the Fed's chair said purchases could slow at one of the next meetings, and the 19 June meeting confirmed it. The real yield rose 1.26 points while breakeven inflation fell 0.32. Money got dearer; inflation did not. Yields of five years and longer rose 0.8 to 0.9 points, the 2-year 0.2.

**What it cost.** The plain book lost 3.0%: TIPS 1.13 points, credit and emerging-market debt 1.04, Treasuries 0.53. Stocks barely moved (SPY −0.2%). The recorded book lost 2.1%. Its gate had just raised bonds to 65% of the book on 1 May; on 3 June it sold almost everything and went to 89% cash.

**Could it have known?** Not on 2 May, when every bond trend pointed up. The monthly rise of the real yield passed a quarter point on 14 May, with 20% of the move gone. VIX closed above VIX3M once, when the move was almost over.

<!-- charts:2013 -->

### January and February 2018: yields set off a fall in stocks

**What happened.** The real yield had been climbing since September. A jobs report with fast wage growth on 2 February pushed it up again, and on 5 February funds that were short volatility had to buy it back: SPY lost 4.2% that day and 10.1% in nine sessions. The real yield itself rose only 0.19 points.

**What it cost.** The plain book lost 1.9%, of which stocks 0.77 and credit 0.48. The recorded book lost more, 2.6%: after a strong year its gate had stocks at 19%, twice the plain book's 9%.

**Could it have known?** This one belongs half to the sister theme, stress in stocks: VIX closed above VIX3M on 2 February, one session before the crash; our data show it a session later, on 5 February. The sign from yields came on only on the last day of the stretch.

<!-- charts:2018 -->

### February and March 2021: growth returns

**What happened.** Vaccines and spending plans raised growth and inflation hopes together: the 10-year yield rose 0.59 points, 0.43 of it real. Stocks gained 1.9%. On 25 February alone, the day of a poorly received 7-year auction, the real yield rose 0.19 points.

**What it cost.** The plain book lost 1.1%, spread over Treasuries 0.41, TIPS 0.38 and credit 0.26. The recorded book lost 0.5%, most of it in TIPS, which it held at 23% until 1 March.

**Could it have known?** The sign came on the day after the auction, with 81% of the move gone. A shock this short is over before any monthly sign sees it.

<!-- charts:2021 -->

### January to October 2022: the Fed raises rates

**What happened.** The Fed went from near zero to above 3% by September. The real yield rose 2.63 points; breakeven inflation ended where it began. The year of high inflation was, for bond holders, a year of higher real yields.

**What it cost.** The plain book lost 13.1% and hardly traded: after every monthly trade bonds were again 74% to 78% of the book, because sizing looks at volatility and correlation, and neither says "falling". Credit cost 3.82 points, Treasuries 3.76, TIPS 2.89, stocks 2.26. The recorded book was 70% in cash on 3 January and 95% from 1 February; it made 0.5%.

**Could it have known?** Yes, and it is the only large one: the sign came on on 7 January with 10% of the move gone, and was on for 59% of the days. This is why 2022 alone can make any such rule look good.

<!-- charts:2022 -->

### August to October 2023: higher for longer

**What happened.** Growth held up, the Treasury borrowed more, and on 20 September the Fed signalled that rates would stay high. This time the long end led: the 30-year rose 1.09 points, the 2-year 0.26.

**What it cost.** The plain book lost 4.0%, evenly: credit 1.18, stocks 1.07, TIPS 0.90, Treasuries 0.88. The recorded book, 66% to 83% in cash, made 0.2%.

**Could it have known?** The sign came on on 14 August, with 26% of the move gone.

<!-- charts:2023 -->

## 2014 to 2016: why the book stood still

**What drove markets.** Oil collapsed (USO −67%, the commodity index fund GSG −51%), the dollar rose 26.5%, and money went to the United States: SPY +28.7%, against EFA −5.9% and EEM −10.7%. Long yields fell (TLT +26.5%) while the 2-year rose 0.8 points ahead of the Fed's first increase.

**What the recorded book held.** On average 58% cash, 17% Treasuries, 12% credit, 7% TIPS, 5% stocks (of which SPY 2%) and 1% commodities. It ended at −0.5% while cash earned 0.4%.

**Why it did not earn.**

- **US stocks paid most, and the book does not lean on one asset.** The plain book, nearly always invested, made only 3.9% against the 60/40's 22.4%: credit +2.2 points, Treasuries +1.8, TIPS +1.4, stocks +0.5, commodities −1.6.
- **The gate's timing cost 2.8 points** against holding its own average weights, 1.3 of them in stocks: markets fell and came back within months, so it sold low and bought back higher.
- **The two big trends were out of reach.** A long-only book without currencies can avoid falling commodities and cannot own a rising dollar.
- **Four jumps of the real yield cost 1.1, 1.0, 1.4 and 1.5%.** On the 335 days inside them the recorded book lost 5.2 points against cash; on the other 421 it made 4.3.
- **Costs less interest took 1.1 points** in three years when bills paid almost nothing.

**What would have helped.** A position that earns from falling prices. `base_book_v1` adds a trend sleeve that can be short commodities; it still has no currencies. Whether the sleeve would have earned here is not known: the design has not been run.

<!-- charts:2014_16 -->

## What could be seen at the time

Each sign uses only what was known at that day's close: ETF prices of the day; yields, VIX and option volatilities of the day before. All are round numbers and none was tuned.

- **Real yield up 0.25 points in a month** (21 sessions): the jump itself, once it is larger than an ordinary month's move.
- **Real yield or breakeven inflation higher than three months ago** (63 sessions): the trend.
- **Treasury option volatility in the top fifth of its year**: the price of protection on the 30-year bond, our stand-in for the MOVE index.
- **Stocks and Treasuries moving together**: the 60-session correlation of SPY and IEF above zero, when the book's main offset is gone.
- **VIX above VIX3M**: protection for one month dearer than for three, the sign of a dash for cash.

![How much of each jump was gone when the sign came on, 29 jumps since 2005](report/signals.png)

<!-- table:signals -->

| sign | share of all days on | already on at the low | came on later | sessions late, median | share of the rise gone by then, median | never came on |
|---|---|---|---|---|---|---|
| real yield up 0.25 points in a month | 12% | 1 of 29 | 24 | 22 | 49% | 4 |
| real yield higher than three months ago | 47% | 5 of 29 | 21 | 29 | 35% | 3 |
| Treasury option volatility in the top fifth of its year | 22% | 5 of 19 | 11 | 24 | 39% | 3 |
| breakeven inflation higher than three months ago | 52% | 14 of 29 | 9 | 26 | 39% | 6 |
| stocks and Treasuries moving together | 21% | 6 of 29 | 8 | 66 | 58% | 15 |
| VIX above VIX3M | 10% | 8 of 27 | 11 | 40 | 33% | 8 |

<!-- /table -->

How to read it: a good warning would sit at the left of the chart on most jumps and be off on most other days. Breakeven inflation was already up at 14 of 29 lows, but it is up on half of all days. VIX above VIX3M was on at 8 of 27 lows against 10% of all days; five of those eight are from 2008 and 2009, and outside these two years it was on at 3 of 20. The stock-bond correlation, the favourite explanation of 2022, missed 15 of 29. The same signs in the five stretches above, counted from the first day of each stretch:

<!-- table:signs_in_episodes -->

| sign | May and June 2013 | January and February 2018 | February and March 2021 | January to October 2022 | August to October 2023 |
|---|---|---|---|---|---|
| real yield up 0.25 points in a month | 14 May, 20% gone | 8 Feb, 100% gone | 26 Feb, 81% gone | 7 Jan, 10% gone | 14 Aug, 26% gone |
| real yield higher than three months ago | 6 May, 9% gone | on from the start | 22 Feb, 63% gone | 6 Jan, 9% gone | on from the start |
| Treasury option volatility in the top fifth of its year | 29 May, 41% gone | 31 Jan, 21% gone | 26 Feb, 81% gone | 4 Jan, 2% gone | 28 Sep, 67% gone |
| breakeven inflation higher than three months ago | never | on from the start | on from the start | on from the start | on from the start |
| stocks and Treasuries moving together | never | never | 25 Feb, 100% gone | 13 Jun, 63% gone | on from the start |
| VIX above VIX3M | 21 Jun, 96% gone | 5 Feb, 53% gone | never | 27 Jan, 14% gone | never |

<!-- /table -->

The quarter-point sign worked in the long shocks (2013, 2022, 2023) and was useless in the short ones (2018, 2021). It is the only one worth a card, and these five stretches are where the idea comes from, so they cannot also be its test.

## The plain book's ten deepest falls

<!-- table:worst -->

| high to low | plain book | real yield, points | 10-year yield | breakeven | new high |
|---|---|---|---|---|---|
| 9 Nov 2021 to 20 Oct 2022 | −14.2% | +2.90 | +2.78 | −0.12 | 13 Aug 2024 |
| 6 Mar 2020 to 18 Mar 2020 | −10.5% | +1.12 | +0.44 | −0.68 | 4 Aug 2020 |
| 27 Apr 2015 to 21 Jan 2016 | −5.0% | +0.71 | +0.08 | −0.63 | 8 Jun 2016 |
| 2 May 2013 to 24 Jun 2013 | −3.2% | +1.26 | +0.91 | −0.35 | 3 Mar 2014 |
| 28 Sep 2016 to 15 Dec 2016 | −2.9% | +0.69 | +1.03 | +0.34 | 17 May 2017 |
| 26 Jan 2018 to 27 Nov 2018 | −2.7% | +0.58 | +0.40 | −0.18 | 31 Jan 2019 |
| 24 Sep 2024 to 19 Dec 2024 | −2.5% | +0.73 | +0.83 | +0.10 | 25 Feb 2025 |
| 29 Aug 2014 to 15 Dec 2014 | −2.3% | +0.27 | −0.23 | −0.50 | 6 Apr 2015 |
| 10 Feb 2021 to 8 Mar 2021 | −1.4% | +0.44 | +0.44 | +0.00 | 5 May 2021 |
| 4 Sep 2019 to 13 Sep 2019 | −1.3% | +0.27 | +0.43 | +0.16 | 1 Nov 2019 |

<!-- /table -->

The recorded book shows the same over its longer history: the real yield rose in all 15 of its deepest falls since 2005, against 7 for random stretches of the same lengths.

## Method and assumptions

- **Window.** Comparisons of the two books use 1 March 2012 to 25 March 2025, the plain book's recorded span. The recorded book starts in September 2005.
- **Benchmarks.** 60/40 is SPY 60% and IEF 40%, reset at each month's first session; SPY is bought once. Both reinvest dividends and bear the books' costs.
- **Jumps.** A jump is a rise of the 10-year real yield by at least 0.40 points from a low, before any fall of that size, ended at its high. There are 34 from 2003 to September 2025, 29 inside the recorded book's run and 17 inside the plain book's.
- **Random stretches.** 20,000 draws of stretches with the same lengths as the deepest falls, placed anywhere in the same run; the figure is how many end with a higher real yield.
- **Which returns.** Both books are the vectorized daily streams, the only ones saved with daily weights. The recorded book's official integer-share replay gives −7.0% instead of −7.3% for March 2020.
- **Size of the plain book.** It may not borrow. Goal G120 ran a plain variant with up to 1.5 times its capital: its fall from November 2021 to October 2022 is −19.9% against −14.2% here.
- **Episodes are discovery data.** They suggest a mechanism; they cannot confirm one.
- **Re-run.** `episodes.py` (numbers), `metric_null.py`, then `report.py` (tables, page, pictures). The first and last import goal G116's event-study module ([PR #281](https://github.com/wangzl-eric/Invest_strategy/pull/281)), which is not on main yet; the saved outputs do not need it. Descriptions of meetings, auctions and data releases come from the public record; their dates were checked against the official calendar in the lake where it has them.

## Observations

Loose patterns met on the way, for the daily file. Each is observed, not tested. IDEA-092's plan uses the first one, to mark jumps in which the idea should fail; it does not use the others.

- **The state of VIX at the low separates two kinds of jump.** Eight of 27 jumps began while VIX was above VIX3M: SPY lost 14.5% on average during those and gained 4.6% during the other 19. Five of the eight are from 2008 and 2009, so this is closer to one crisis than to eight. (`signals_by_shock.csv`, `shocks.csv`)
- **Breakeven inflation was the wrong sign to watch in 2022.** It ended the stretch where it began, and TIP still fell 12.8% against 17.3% for IEF. Holding TIPS against inflation was mostly a bet on the real yield. (`loss_by_holding.csv`)
- **The correlation of stocks and Treasuries turned late.** It went above zero on 13 June 2022, with 63% of the rise gone. It describes the damage better than it foretells it. (`signals_seen.csv`)
- **The plain book earned all its return outside the jumps.** Over cash it lost 64 points on the 1,630 days inside them and made 71 on the other 1,656. The days are only known afterwards: this says where the risk sits, not how to trade it. (`results.json`, `split`)

## References

- Brooks, J., Katz, M., & Lustig, H. (2018). Post-FOMC announcement drift in U.S. bond markets. NBER Working Paper 25127. (Abstract read.)
- Hanson, S. G. (2014). Mortgage convexity. *Journal of Financial Economics*, 113(2), 270-299. (Abstract read.)
- Hanson, S. G., Lucca, D. O., & Wright, J. H. (2019). [The sensitivity of long-term interest rates: a tale of two frequencies](https://libertystreeteconomics.newyorkfed.org/2019/03/the-sensitivity-of-long-term-interest-rates-a-tale-of-two-frequencies/). *Liberty Street Economics*, 4 March 2019.
- Malkhozov, A., Mueller, P., Vedolin, A., & Venter, G. (2016). Mortgage risk and the yield curve. BIS Working Paper 532. (Abstract read.)

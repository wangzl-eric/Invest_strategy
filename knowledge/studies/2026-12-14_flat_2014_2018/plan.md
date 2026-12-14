# Plan: why was the base book flat from 2014 to 2018? (attribution, training period only)

*Written 2026-12-14 by researcher base-book-components, before any split was computed.*

**Owner, by voice, 2026-12-14,** on the G134 page: the book beats SPY overall, "只不过在一四年到一八年之间一直都在横盘",
and "我们在稳步上升的时候反而赚的比较少". Asked whether to split the stretch by asset class and by layer: "是的".

**Status.** Sandbox (DX136): no trial, no ledger row, no pool entry. Data to **2021-12-31** only, through the G134 bench's
locked loader. Every curve built has a line in `sandbox_log.jsonl`. Nothing here picks a rule. I had already seen the G134
curves, so the flat stretch itself is known; no split of it was.

## Periods

2005-09 to 2013-12, **2014-01 to 2018-12** (the owner's, picked by eye from the chart), 2019-01 to 2021-12. Because it was
picked by eye: how often would a book with this Sharpe show a five-year stretch this poor *somewhere* in sixteen years?
2,000 paths from blocks of three months.

## The ladder: each step changes one thing, steps add up exactly

| step | book | what the step to it shows |
|---|---|---|
| 0 | 60/40 | start |
| 1 | `equal`: the ETFs that trade, same money in each, monthly, fully invested | these 18 ETFs instead of SPY and IEF |
| 2 | `rp1`: risk parity, weights sum to 1 | sharing risk instead of money |
| 3 | `core`: the naive core, scaled towards 10% volatility (gross up to 1.5, 25% cap) | borrowing |
| 4 | `shrunk`: the core times one constant, the trend book's average size over the core's | holding less: money in cash |
| 5 | `timed`: trend score on, drawdown cut off | *when* and *what* is held: timing alone |
| 6 | `trend`: the recorded book d8cba4eb | the drawdown cut |

The constant of step 4 is read from the whole training period (hindsight, a description). `class20`, 20% in each class, is run
beside `equal`, because "same money" can mean either. All net of the same costs, next open. Numbers are mean return over
cash a year, which adds up; compounding is shown in the curves.

## By asset class and by ETF

Weight times (return minus cash), a day, as the engine earns it: yesterday's weight over the gap, today's from the open. It adds
up to the book's return over cash before costs, with the cash ETF, the borrowing spread and the costs as lines of their own.

## The trend score

State of an ETF at a month-end: in (score above 0) or out (score 0). A flip is a change of state. A **spell** is the time between
two flips. The timing gain of a spell = (timed weight minus shrunk weight) times return over cash, summed over it. **Whipsaw** =
the spells of three month-ends or fewer. Trading cost = the same book at zero cost minus at cost.

## The claims on the table, and what would count

Shortfall = the trend book's return over cash a year in the other years minus 2014-2018. A claim is **supported** only when
it passes its line, otherwise **not supported**:

1. *Commodities fell.* The commodity class carries at least a quarter of the shortfall.
2. *The dollar rose.* The book's monthly beta to the dollar index (DTWEXBGS, from 2006) has a 95% interval off 0, and beta times
   the difference in the dollar's drift is at least a quarter of the shortfall.
3. *The Fed hiked.* The rates class carries at least a quarter of the shortfall, and did worse in 2015-12 to 2018-12 than in
   2014-01 to 2015-11.
4. *Whipsaw.* Step 5 carries at least a quarter of the shortfall, and whipsaw spells cost more a year than in the other years.

## Limits known now

Five years are one case. Splits describe; they do not prove a cause. ETFs join over time (18 only from 2011-2012), so the first
period holds fewer of them.

## Added 2026-12-14, after the page: the five deepest falls (the owner's question, sent by the lead)

Written before the list was made; the deepest fall of each book at 10% volatility was already known from G134.

- Trend book, core, 60/40, SPY, each scaled once to 10% volatility over the whole training period. A **fall** runs from a high to the
  day that high is passed again; its depth is at its low. Five deepest of each. A fall that has not recovered by 2021-12-31 says so.
- **Who lost it:** each day's contribution times that day's level over the level at the high, summed from high to low. This adds
  up exactly to the depth.
- **Two ways to leave the big events out**, side by side. (1) G134's: calendar 2020 and September to November 2008. (2) The falls'
  own dates: the same days for every book, from SPY's high to its low, 2007-2009 and 2020. Both ways: the days are cut from all
  curves, the rest is joined, and the volatility is set to 10% again on what is left. As a check on (2), each book's own
  high-to-recovery dates.
- The owner's new wording, deepest fall of at most 20% to 25% at 10% volatility, was said by voice and is not confirmed in
  writing. It is a reference on the page, not a line.

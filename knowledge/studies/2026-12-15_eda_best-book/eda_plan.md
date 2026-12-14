# EDA plan — IDEA-095 the best book from recorded results, and the futures table as a risk forecast

*Written 2026-12-15 by researcher base-book-components (lead goal G137, on the owner's words of the same night). Committed
and pushed before any of these runs (DX42). Anything added after the first run goes into `eda.md` marked post hoc, never
back into this plan.*
*Data: lake only, and **nothing after 2021-12-31 for any purpose** (training sandbox, DX136). Runs on later returns are
neither looks nor trials; every one is logged in `sandbox_log.jsonl`. The card says `confirmation: holdout_only`: only one
run on 2022 and later can confirm anything, and that run needs the owner's word. This plan does not make it.*

Two questions. How much of the book should be in stocks? And is the new futures table good at what it seems to be about,
the **size** of coming moves, after goal G136 found it no help on their **direction**?

## 1. Economic chain

- **Who:** holders who cannot sit through a crash pay the others to hold stocks. Separately, large orders are worked over
  days, and funds that size by volatility, margin borrowers and option dealers trade after a move, not before it.
- **Pressure:** that trading keeps markets loud for weeks after a shock and quiet for months without one. Volatility
  comes in clusters; direction does not.
- **Trace:** one closing price a day shows the cluster badly: a market can swing all day and close flat. The sum of its
  5-minute moves shows it the same day. So the futures table should tell tomorrow's risk better than closes do.
- **Returns:** a larger stock sleeve collects the premium. A better reading of risk does not raise what stocks pay; it
  keeps the sleeve from being largest just before the loud weeks, which should show as a smaller deepest fall at the same
  average volatility.

## 2. Implications

Definitions are in §5. *Sandbox* marks a row that reads later returns of the training years: logged, not counted (DX136).

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `who_bad_times` | who | Stocks lose when credit is tight, so their holders bear a risk others pay to shed | The five stock ETFs' mean monthly return over cash in the tenth of months when corporate bonds (LQD) lose most against Treasuries (IEF), 2005 to 2021 | about -5% a month | above -1% | descriptive |
| `pressure_clusters` | pressure | A loud month is followed by a loud month | Rank correlation at month-ends, 2011 to 2021: volatility of ES inside the day over the last 22 rows, and SPY's volatility over the next 21 sessions. Volatility only | 0.5 to 0.7 | under 0.3 | descriptive |
| `trace_stocks` | trace | The table improves the volatility forecast of the stock ETFs | The race of §5B: the model with closes and table against the model with closes only, every year forecast by a model that has not seen it | the loss 3% to 10% lower at 5 sessions, 0% to 5% at 21 | not lower at either 5 or 21 sessions | descriptive |
| `trace_others` | trace | The same holds for Treasuries, gold and oil | The same race for IEF, TLT (ZN), GLD (GC), USO (CL) | smaller gains than for stocks | not lower in any of the three groups | descriptive |
| `returns_size` | returns | More in stocks raises the return for the risk taken and does not deepen the fall at the same volatility | *Sandbox.* Three fixed sizes on the bench of G134 (§5A) | Sharpe up by about 0.1; the deepest fall about the same | no size beats the recorded book on both Sharpe and Calmar over 2005 to 2021 | descriptive |
| `returns_sizing` | returns | Sizing by a forecast lowers the deepest fall at the same average volatility, and the better forecast lowers it more | *Sandbox.* §5B in the book, five forecasts, the stock sleeve and the whole book | fall 2 to 5 points smaller than with fixed sizes; table against closes: under 1 point | the fall is not smaller with any forecast | descriptive |
| `fail_bear` | failure:`equity_bear` | In a long bear market the larger sleeve loses more than the book can make up | Candidate, recorded book and 60/40 from SPY's high of 2007-10-09 to its low of 2009-03-09, at 10% volatility | candidate loses more than the recorded book, less than 60/40 | — (reported) | descriptive |
| `fail_rebound` | failure:`bear_rebound` | The market turns within days and a sleeve cut for volatility misses it | Size of the volatility-sized sleeve against the fixed one on `bear_rebound` days, and the return that cost | under two thirds of the fixed size | — (reported) | descriptive |
| `fail_qe` | failure:`qe_expanding` | A central bank ends the selling and the forecast stays too high for weeks | Realized over forecast volatility at 21 sessions inside and outside `qe_expanding` | lower inside | — (reported) | descriptive |
| `fail_calm` | failure:`low_vol` | A shock out of a calm market finds the sleeve at its largest | Size of the volatility-sized sleeve at the close before SPY's ten worst days since 2005 that came with VIX under 20, against its average | 1.3 times the average or more | — (reported) | descriptive |
| `fail_no_hedge` | failure:`stock_bond_corr_positive` | Stocks and bonds fall together, so the rest of the book does not cushion the sleeve | Correlation of the sleeve and the rest, and the book's volatility, inside and outside the state | correlation higher inside by 0.2 or more | — (reported) | descriptive |

**Points the card must settle** (descriptive):

| check | question | what decides |
|---|---|---|
| `coverage` | Do the inputs cover the years? | first and last date, missing rows per root and fund |
| `faster_lag` | What would a table row one session fresher be worth? | the race again with row *s* instead of row *s-1* |
| `known_vix` | Does the table still add once VIX is known? | SPY only: the same race with VIX among the inputs |
| `limits_at_size` | Can the book reach 10% volatility inside the limits in force? | borrowed money needed, months over 1.5 times, ETFs over 25%, the stock sleeve's share of risk |
| `power` | What can 2022 to September 2025 show? | §6 |

## 3. Standard panels

- **P1 signal and input audit** — required. Coverage, share of missing rows, the futures' volatility beside the fund's.
- **P4 events, regimes and change over time** — required. Forecast against what came, around the five named falls; the size
  of the sleeve over time; results in 2005 to 2010 and in 2011 to 2021.
- **P8 redundancy** — required. Correlation of the table's forecast with the two closes-only forecasts and with VIX.
- **P2 linear relation (beta ± NW SE)** — used: the coefficients of the volatility model, with Newey-West errors.
- **P3 tails** — used: how often the volatility that came was more than twice the forecast, by model.
- **P5 multi-asset rotation** — not used: nothing is ranked against anything else.
- **P6 futures curve** — not used: only the front contract's moves inside the day are read, no second contract.

## 4. P7 predictive looks (counted; at most 3)

- none

A look is one score against later returns. Nothing here claims that a score forecasts a return: the race forecasts a
volatility, and the book runs belong to the sandbox. A look would add to `n_trials` and settle nothing.

## 5. Fixed definitions (before any data)

**Days.** A decision is made at the close of session *s* and filled at the next open, as in the recorded book. The newest
table row used is that of *s-1*: a row is complete at 17:00 New York, one hour after the close it would have to serve.
Row *s* would be known before the fill, so the fastest honest lag is one session shorter (`faster_lag`).

**Costs.** The bench's: IBKR Tiered on $100,000 plus 5 bp a side, 1.5% a year over bills on borrowed money.

### A. How much in stocks

- *The rest:* the recorded book's own month-end targets in its 13 other ETFs, trend score included, built with the
  allocator as it is today (a fund without enough history waits outside; the recorded run skipped the whole rebalance).
- *The stock sleeve:* SPY, IWM, EFA, EEM, EWJ in proportion to one over their 63-session volatility, as in the recorded
  book, and no trend score. SPY alone would look better on these years; picking it now would be hindsight.
- *Three sizes:* **10%, 20% and 40% of value**, next to the rest at its own size. The recorded book held 5.4% on average.
- *Shown beside:* the recorded book, 60/40, SPY, the rest alone, and for each size **SPY and cash with the same beta**.
- *Yardsticks:* every curve's return over cash times one number, to 10% volatility a year and to a 10% deepest fall
  (DX107). The owner's spoken target, 10% volatility with a deepest fall of 20% to 25%, is shown beside it and marked as
  not confirmed in writing. Extra lines: borrowing cost at 10% volatility, August 2011, August 2015, the last quarter of
  2018, March 2020 and autumn 2008 as calendar periods.

### B. The futures table as a risk forecast

*What is forecast:* the volatility of nine ETFs over the next $h$ = 5, 10 and 21 sessions,
$$V_{s,h} = \frac{252}{h} \sum_{j=1}^{h} r_{s+j}^2 ,\qquad y = \tfrac12 \log V_{s,h},$$
$r$ the ETF's daily total return. Stocks (SPY, IWM, EFA, EEM, EWJ) read ES, IEF and TLT read ZN, GLD reads GC, USO reads CL.

*From the table:* one day's variance is $v_t = (\text{realized\_vol}_t)^2 + 252\,(\text{overnight\_return}_t)^2$: the
5-minute moves of the day session plus the overnight jump. Its means over the last 1, 5 and 22 rows are the three inputs
of Corsi (2009); the fourth is the overnight part's share of the last 22 rows. At least 4 of 5 and 15 of 22 rows must be
there and the newest one must be; nothing is filled in.

| forecast | what it reads | fitted |
|---|---|---|
| `std63` | 63-session standard deviation of the ETF's daily returns: the recorded book's own estimate | its level only |
| `ewma20` | squared daily returns, half-life 20 sessions (Harvey et al. 2018) | its level only |
| `closes` | log volatility of the last 5, 21 and 63 sessions, from closes | yes |
| `table` | the four inputs above | yes |
| `both` | all seven | yes |
| `ewma20_ratio` | `ewma20` and the log of `realized_vol_ratio` | yes |

Fitted = least squares on $y$, one ETF and one horizon at a time. **One year is left out at a time** (2011 to 2021, eleven
years): the model is fitted on the other ten, without the days whose outcome reaches into the year left out and without the
63 sessions after it. In-sample numbers (fitted on all eleven) stand beside.

Two scores. *R-squared out of year:* one minus the squared error of $y$ over that of the training years' mean. *QLIKE:*
with the variance forecast $F = c\,e^{2\hat y}$, $c$ set on the training years so that $F$ is right on average,
$$L = \frac{V}{F} - \log\frac{V}{F} - 1 .$$
In plain words: risk that turns out twice the forecast costs 1.61, risk that turns out half of it costs 0.64, so being
caught too large costs two and a half times as much as being too careful.

**The table helps** (for a group of ETFs and a horizon) if `both` has a lower mean QLIKE than `closes`, and all three hold:
the difference in monthly means has $t \ge 1.645$ (Newey-West, 3 lags); it is lower in at least 7 of the 11 years; it is
lower without 2020. One or two of the three: "in part". The horizon that counts for the book is 21 sessions.

*In the book,* 2011 to 2021, with 20% in stocks, the trend score on the rest and no VIX line. Two things are sized: the
stock sleeve, or the whole book. The forecast of a group of holdings $w$ is $\sqrt{w' D R D\, w}$: $D$ the ETFs' forecasts,
$R$ their correlation over 252 sessions. The nine ETFs without a future always use the closes forecast. Size is one over the
forecast, times a constant that gives the same volatility as fixed sizes over the years shown. Month-ends (21-session
forecast), and weekly with trading only when the new size is more than 25% away from the one held (5-session forecast).
That is 5 forecasts (without `ewma20_ratio`) x 2 x 2 = 20 rows and the fixed one.

### C and the grid

Four switches, every combination run, **54 books**, September 2005 to 2021:

| switch | positions |
|---|---|
| stocks | 10%, 20%, 40% |
| sizing | fixed · the stock sleeve by its own 63-session volatility · the whole book by its 63-session volatility |
| trend score (as recorded) | on the rest only · on everything · nowhere |
| VIX line (as recorded: VIX over VIX3M at 1.10, credit into Treasuries for 20 sessions) | off · on |

Positions are compared **at the same average size**: a sleeve the score cuts is multiplied by one constant so that its
average weight is the uncut one's, and the uncut rest is shrunk to the cut one's average. So a switch shows what its timing
is worth, not what holding less is worth. The factory's drawdown limits (half at -10%, out at -20%) are off in the grid,
because they mean nothing on a curve rescaled afterwards; they are on in the candidate.

The worth of a switch is the average over all pairs of books that differ in nothing else, with its 95% range.

### D. How the candidate is picked

1. Each book gets four ranks at 10% volatility over 2005 to 2021: Sharpe, deepest fall, Calmar, worst month. Its score is
   the mean rank. A switch position's score is the mean over all books that have it, not the best book's.
2. **Stocks:** the size with the best score.
3. **The other three switches** stay at their default (fixed; the rest only; off) unless another position has the better
   score over all years **and** without autumn 2008 and 2020.
4. **The forecast** stays `std63`. The table's model replaces it only if the candidate is sized by volatility, the table
   helps for stocks at 21 sessions, and in the book it has the better mean rank than `closes` with and without 2020.
5. **The limits in force win** over the choice: at most 25% per ETF, at most 1.5 times the capital, at most 40% of the risk
   in the stock sleeve (measured as the recorded book does, before the trend score cuts the rest), half the book at a 10%
   fall and none at 20%. If the rule picks a size that breaks one, the candidate takes what the limit allows and the page
   shows what the limit costs. Changing a limit is the owner's decision.
6. The candidate is then run at its real size, 10% volatility, with borrowing paid for.

*Out of year:* steps 1 to 3 are done again sixteen times, each time without one year (2005 goes with 2006), and that year's
return comes from the book picked without it, at the size found without it. The chained curve is what the picking is worth.

**Not in the candidate,** all tested and failed: the day-three stop, the six direction features, the model of IDEA-094 and
the pairs alarms of IDEA-093.

### E. Two descriptive tables

ES overnight against day-session returns, all days and by `low_vol`, `high_vol` and `equity_bear` known the day before. USO
after a sharp fall and after a sharp rise (three-day move of 1.5 normal ones, G136), next 5, 10 and 21 sessions, in both
halves. Marked "observed, not tested".

## 6. Power at the unit of analysis

- **The race:** about 2,700 sessions, 132 months, eleven years. Losses a month apart still move together, so the unit is
  the month. A 5% lower loss, steady over the years, should show.
- **The books:** two curves that share 90% of their moves have Sharpe ratios that differ by chance by 0.11 over 16 years,
  at 70% by 0.19 and at 50% by 0.25. So a gain under about 0.2 cannot be told from luck here, and the picking rule leans on
  averages over many books rather than on the best one.
- **2022 to September 2025:** 45 months. The candidate's chance to pass is worked out in step D and written down before
  anyone decides on the run. My guess now is under 0.10, the line of DX130.

## 7. What was known before this plan

- The saved curves of G134, 2005 to 2021: Sharpe 0.60 recorded book, 0.54 without the trend score, 0.73 60/40, 0.56 SPY,
  0.70 recorded book with the VIX line. At 10% volatility the deepest falls are 25.9%, 38.6%, 29.1%, 31.4% and 16.8%. From
  2011 on: 0.48, 0.61, 1.09 and 0.88 for the first four.
- The recorded book's weights: 5.4% stocks, 49% invested, so 10% volatility would take 3.9 times its size and nearly twice
  the capital (weights only, read 2026-12-15).
- G136: of the table's features only the jump in realized volatility went with the size of later moves (+0.064 after the
  fund's own volatility, luck 0 of 126). IDEA-087: SPY's volatility ranks next month's with 0.65; sizing SPY by it was late
  in three crashes out of calm markets.
- Published, opened 2026-12-15. Harvey et al. (2018, exhibit 8, read): S&P 500 futures 1988 to 2017 have a Sharpe ratio of
  0.50 at a fixed size, 0.59 sized by daily closes (half-life 20 days), 0.62 sized by 5-minute moves; the worst 5% of
  months average -6.9%, -6.1% and -6.1%. Bollerslev, Hood, Huss and Pedersen (2018, page 2732, read): their best model with
  data inside the day is worth 0.48% a year against a fixed risk estimate, 0.19% against a simple one from daily closes.
  Andersen, Bollerslev, Diebold and Labys (2003), Corsi (2009) and Cederburg et al. (2020), abstracts only: intraday data
  forecast volatility well; of 103 stock strategies, sizing by volatility did not help on average out of sample.

So I expect a better forecast, and a small effect on the book.

# Plan: cut less, or buy VIX, when the VIX curve inverts (training sandbox on IDEA-089)

*Written 2026-12-13 by researcher drawdown-leaders, on the lead's brief of the same day. Committed before any return of
a VIX product, or of any variant below, was computed.*

**Owner's question (by voice, 2026-12-13):** "如果我们等权减仓，或者减仓，但是把这个钱放到 VIX 里面，会不会变好？"

**Status.** A training-period sandbox (DX136): data to 2021-12-31 only, no trial, no predictive look, no ledger row.
Every run is a line in [sandbox_log.jsonl](sandbox_log.jsonl). Nothing dated 2022 or later is read. IDEA-089 stays closed
and its three recorded looks stay as they are. Any card that comes out of this is `confirmation: holdout_only`.

## 1. Why it could work, and why not

- **The parent idea failed on the second link.** An inverted curve (VIX above the three-month VIX) is early but not
  specific: outside March 2020 the four bond funds (LQD, HYG, EMB, TIP) did not fall after it, so selling them gave up
  their return (33 alarms, −0.32% each).
- **Why VIX might do better.** The alarm is a statement about the VIX, so the hedge can be put where the signal is. The
  funds stay invested and keep their return. The VIX future is said to trade under the VIX at such times, so time no
  longer works against the holder.
- **Who pays.** Cheng (2019): when risk rises, buyers of volatility insurance cash out and do not buy again, so the
  price of VIX futures lags and the premium falls.
- **When it fails.** The VIX falls back quickly. After a false alarm the hedge loses a tenth to a fifth of its value in
  days, and by the second inverted close the jump has often happened.

**Literature, read in full text unless marked:**

| source | data | finding that matters here |
|---|---|---|
| Simon and Campasano, "The VIX Futures Basis" (Journal of Derivatives, 2014; read: the authors' version of April 2013) | 2007 to 2011 | Long VIX futures when the future is under the VIX by more than 0.10 points per business day to expiry, out when that is under 0.05 or after 9 days: 40 trades, $1,406 a contract without a stock hedge, 19 winners and 21 losers with it, 4.3 days on average. Profits lean on 2007 to mid-2009 ($1,864 against $785). The basis does not forecast the VIX; it forecasts the future's price |
| Cheng, "Volatility markets underreacted to the early stages of the COVID-19 pandemic" (April 2020) | 2004 to March 2020 | On 2 March 2020 the VIX was 33 and the March future 26. The basis predicts futures returns over the full sample, but not significantly once 2020 is left out |
| Cheng, "The VIX Premium" (Review of Financial Studies, 2019; abstract only) | not in the abstract | Premiums fall or stay flat when risk rises |
| Alexander and Korovilas, "The Hazards of Volatility Diversification" (2011; abstract and first slides of a copy) | 2004 to 2010 | The cost of holding VIX futures eats the benefit unless trades are well timed |

## 2. What the data can and cannot say (before any number)

1. **No daily tradable VIX price before 2011.** VIXY starts on 2011-01-04, our VIX futures on 2012-12-19. Of the 34
   alarms to 2021, VIXY covers 24 and the futures 20. September 2008, the other large run, is missing.
2. **One real event.** With "real" meaning that the four funds fell 5% or more after the alarm, the training period has
   three (September 2008, February 2009, February 2020) and the VIX part has one: February 2020. That episode also gave
   the owner the idea. Nothing here can prove that a VIX hedge pays.
3. **Side evidence for 2008.** pysystemtrade's VIX futures start in January 2006. They are signed off for weekly and
   monthly returns only, and have no second source before 2012. I use Friday closes, for the 2008 to 2010 alarms only,
   in their own table, never mixed with the rest.
4. Cboe's settles may not be published. Values made from them stay out of the repo, apart from averages.

## 3. Fixed definitions

- **Alarm and all clear:** IDEA-089's rule unchanged. On at row *t* when the closes of *t*−1 and *t*−2 both have VIX above
  VIX3M; off at the first row *u* after five closes in a row below. The trade is done at the close of *t* and of *u*.
  Control: the 34 alarm dates and the 34 payoffs must equal the ones IDEA-089 saved.
- **Basket:** LQD, HYG, EMB, TIP in equal weight, return over cash, 100 at every alarm. **Book:** the recorded base book
  `d8cba4eb`, its saved weights and returns, as a second reading in % of its NAV.
- **Payoff of a variant at one alarm**, in % of the basket (or NAV) at the alarm, against doing nothing:
  $(a-1)R + wH - \text{cost}$, where $R$ is the basket's return over cash while the alarm is on, $a$ the share kept, $H$ the
  hedge's return over cash while held, $w$ its size at purchase. Nothing is rebalanced inside an alarm.
- **Hedges:** VIXY (main: one to two months of VIX futures, rolled daily). Cross-checks: the same
  mix built from futures settles (`vix_term.index_returns`, which never takes a change across two contracts), and VIXM
  (four to seven months). Not used: VXZ (excluded), UVXY (VIXY with leverage), VXX (starts in 2018).
- **Costs, one way:** funds 2 bp (measured, as in IDEA-089); VIXY 10 bp and VIXM 20 bp (assumed, no measured value);
  futures 0.05 points a contract, also on the daily roll. Everything also at three times that.
- **Kinds of alarm**, by the funds and not by the VIX, so that the label does not contain the hedge's own payoff.
  *Timely:* the basket falls 2% or more below its alarm close before the all clear. *Late:* not timely, and the basket was
  already 2% or more under its 21-session high. *False:* the rest. *Real event:* a fall of 5% or more after the alarm.
  Shown beside it: the same with SPY at 5%, because the VIX insures stocks.

## 4. Runs, fixed now

| id | keeps | buys | out of the hedge |
|---|---|---|---|
| A1 full | 0% | – | – |
| A2 half | 50% | – | – |
| A3 two steps, time | 50%, then 0% at the 5th session still out (also 3, 10) | – | – |
| A4 two steps, depth | 50%, then 0% once the visible ratio reaches 1.10 (also 1.05, 1.15) | – | – |
| A5 two steps, either | 50%, then 0% at the first of the two | – | – |
| B1 | 0% | VIXY 1%, 2%, 5% | all clear; or 5 or 10 sessions if earlier |
| B2 | 50% | VIXY 1%, 2%, 5% | the same three |
| B3 | 0% or 50% | VIXY with all the money freed | all clear |
| C | 100% | VIXY 1%, 2%, 5%, financed at the cash rate | the same three |
| I | as C, 2% | futures mix; VIXM | the same three |
| N | 100% | VIXY 2% on every day, reset monthly | never |
| E1 | 100% | futures 2% by Simon and Campasano's published long rule, on data after their sample | their rule |
| E2 | 100% | as C, 2%, but only when the front future is under the VIX at the last visible close | all clear |

The 1.10 in A4 is the threshold of the recorded IDEA-047 gate. **D (TLT, GLD) is not run here:** etf-pairs-rv has it.
Payoffs are proportional to size, so 1%, 2% and 5% are one result and not three. Anything tried after the first results
goes into the log as `after_results: true`.

## 5. How I will read it, fixed now

- **Against doing nothing:** mean payoff per alarm with its standard error, with and without February 2020; wins and
  losses; worst single alarm; worst fall of the hedge inside an alarm; the three kinds apart.
- **Insurance account:** cost in an average year without a real event (2011 to 2021 without 2020), payoff in 2020, and
  the quotient: one real event every how many years breaks even? The yardstick is the sample's own rate, three in 14
  years, about one in five years.
- **Offset:** in the real event, what share of the basket's loss the hedge covers at the low and at the all clear.
- **Against holding less all the time:** the whole 2011 to 2021 path (Sharpe, deepest fall, Calmar) beside the plain
  basket, also at 10% volatility and at a 10% deepest fall, with SPY and 60/40.
- **Is the timing worth anything?** The alarm windows are slid along the calendar; the share of placements where the
  same VIXY position does at least as well.
- **Roll:** hedge return = change of the 30-day futures price + roll. Reported per alarm and for days without one, with
  the share of alarm days on which the front future is really under the second and under the VIX.
- **"Better" needs all of:** a mean payoff without February 2020 no worse than half-selling's; break-even at one event in
  five years or rarer; and a deepest fall and Calmar no worse than the basket held smaller. If only some hold, I say
  which. Whatever comes out, one event cannot confirm it.

## 6. What I know already

IDEA-089's results in full (34 payoffs, dates, the three large falls); the base book's worst stretches; from general
knowledge, that the VIX closed above 80 in March 2020, that VIXY multiplied then, that VIX products lose most of their
value over years, and that VIXY jumped on 5 February 2018 *before* the alarm of 6 February. My expectation: without
2020 the hedge loses 5% to 15% of its own value per alarm, so 0.1% to 0.3% of the basket at 2%, and 2020 pays for
many of those.

## 7. Added at 22:35 the same day, AFTER every result above was read: which variant goes to the base-book bench

**Why.** The owner wants the chosen action run inside the whole base book on the training years and compared with the old
book on one yardstick (the bench of goal G134). If that is better, one frozen design runs once on 2022 to 2025. The lead
asked for the choice rule to be written before any return is read. That message came at 22:25 and I had read the returns
from 21:29 on. **So this rule is not blind.** I know every number it uses. Below: what was fixed before, what is new, and
what the new part changes.

**Fixed before the results** (commit `07247ada`, 21:26):

1. Only runs of section 4 can be picked. Everything marked `after_results` is out. That includes waiting for a ratio of
   1.10, which looks best of all: its line comes from IDEA-047, whose study read data to March 2025, so 2022 to 2025 is
   not unseen for it.
2. The variant meets all three lines of section 5 on the four funds.
3. The hedge is VIXY. The futures mix and VIXM are cross-checks (section 3).

**New, written now**, in % of the whole book's NAV:

4. A year without a real event costs at most **0.105%**: a tenth of the 1.05% a year the base book is expected to earn over
   cash (prior Sharpe 0.50 times its 2.1% volatility target, both in `base_book_v1` since 2026-12-12).
5. The worst single alarm costs at most **0.61%**: one ordinary month of the same book (2.1% / √12).
6. Of what is left, the largest payoff in February 2020 at the all clear; a tie goes to the variant with fewer steps.

"A tenth" and "one month" are my round numbers.

**What it gives.** Lines 1 to 3 leave VIXY at 1%, 2% or 5% held to the all clear, and at 2% or 5% held ten sessions. Lines 4
and 5 leave one: **keep the book as it is, buy VIXY for 1% of NAV at the alarm, sell it at the all clear.** At 2% a quiet
year costs 0.17% and the worst alarm 0.63%. The pick is not the best-looking row: in the recorded book both 2% VIXY and
half-selling give a higher return at a 10% deepest fall.

**What I show beside it.** The pick under other limits, and the pick when line 2 is dropped. I know that this changes it:
inside the recorded trend book the two-step sale (A4) pays 1.74% in February 2020 for 0.06% to 0.09% in a quiet year. On the
four funds held flat it missed the first line of section 5 (−0.29% to −0.31% an alarm against −0.26%). My explanation, to be
checked in run d: the trend gate had cut the four funds before most alarms, so there was little left to sell.

**Runs this adds**, training years only, each a line in the log marked `after_results`:

- a. the rule applied to the saved table, with other limits (no new return);
- b. the candidate written as a module of its own and checked against the saved numbers;
- c. the same trades at the bench's clock: decided at the close of *t*, done at the open of *t*+1 (here they were done at the
  close of *t*), and one session later still;
- d. the book's weight in the four funds at each alarm;
- e. what one run over the seven later alarms could show, drawn from the training alarms only.

**Status.** `confirmation: holdout_only`. Nothing dated 2022 or later is read. The bench run and the one later run are not
mine to start.

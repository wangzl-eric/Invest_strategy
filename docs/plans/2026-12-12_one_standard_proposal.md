# One standard for signals, switches and books (G121)

2026-12-13 · researcher afml-etf-meta · theme one-standard

**PROPOSAL. This page changes nothing: no gate, no config, no recorded verdict. The decision is the owner's.**

A *switch* here is a conditioner: it turns part of a book on or off. A *check* is a pass/fail line. An idea is
*documented* when at least two independent out-of-sample studies found the same mechanism, with notes in
`knowledge/papers/`. Every other idea is *novel*.

## The decision

Decided already, and built into this page:

- one standard, for the base book too (DX126, 2026-12-12);
- a written chance to pass of at least 10% before any new trial (DX130, 2026-12-13);
- the minimum-length check follows the evidence tier: 80% for a documented book, 95% for a novel one (DX131, 2026-12-13,
  in force when the G124 pull request merges).

**Still open: use one standard for every new idea, and withdraw rule A?**

| answer | what it means |
|---|---|
| **Adopt** (recommended) | Every new idea answers the same four questions. The luck limit is 6.7% for a novel idea and 20% for a documented one, whether it is a signal, a switch or a book. Rule A (DX117) is withdrawn as a separate rule. Its four lines stay on display. |
| **Keep today's rules** | DX130 and DX131 stand. A switch can still pass by sitting out half of the time, and a base book is judged by rule A or by today's book checks. |

Two smaller points are open too. I would settle them like this:

| question | recommended | why |
|---|---|---|
| Which trials count for a book? | Everything that was tested or looked at, each once, and the count never falls. That is 29 for `base_book_v1`. | Honest, and it costs something: the book then needs a true Sharpe of 0.45 for the 10% line. With 13 it would need 0.37. |
| Longer history? | Build it, from the free sources the owner approved on 2026-12-12 (DX114). | Under one standard more data helps a real book and gives a worthless one nothing. A lower bar helps both. |

After "adopt", a separate config PR follows and the owner approves that one too. It covers new trials only. A recorded
FAIL is never run again, and promotion stays the owner's.

## Conclusion

**The two decisions already give the base book a fair chance, if it earns the documented tier.** A book that behaves like
the old one and has a true Sharpe of 0.5 passes every check of today's review 22% of the time with 13 trials counted and
14% with 29. As a novel idea it is 7% and 3%, under the 10% line. So it does not need a rule of its own.

**Three double standards are left.**

1. **A switch can pass without skill.** One that is on or off by coin flip passes 28% to 61% of the time at one trial.
   Real data agree: move the two recorded trend switches in time by at least a year, so that their timing is gone, and
   they still clear today's line 36% and 26% of the time. That line is meant to let 7% through.
2. The documented tier exists for books only.
3. A signal, a switch and a book still face different questions at different bars.

**One standard removes them.** Ideas of the same skill get the same chance.

- A novel coin-flip switch passes at most 7% of the time at one trial. The moved copies of the two real
  switches pass 9% and 4% of the time (400 moves each, so give or take 3 points).
- On simulated markets with 13 trials counted, a worthless novel book passes about as often as today
  (0.8% against 0.7%) and a real one twice as often (41% against 19%).

**It is looser in three places, all on purpose.**

- At one trial a worthless novel book passes 5.9% of the time, 2.2% today.
- A documented signal gets the 20% limit that only books have now. At 13 trials a worthless one passes 0.7% of the time,
  0.2% today.
- A documented switch that claims smaller losses passes by coin flip 18% of the time at its first trial, and 2% at 13. That is
  still far below today's 61%, but it is the place where a false "documented" label would cost the most.

**It does not rescue the old base book.** That book fails under today's rules in either tier, rule A and the one standard.

How sure: the pass rates come from simulated markets, the base-book odds from one recorded run reshuffled, and I wrote
the standard after seeing the recorded results. See "Limits".

## Where the numbers come from

| what | kind | made on | data to |
|---|---|---|---|
| rules and dates | read from code, config and git history | 2026-12-13 | - |
| pass rates of simulated ideas | SIMULATED markets: studies UP-8, UP-26 and UP-29 read again; the switches are new | studies 2026-11-17 to 2026-12-07, switches 2026-12-13 | not real data |
| the recorded trials under one standard | re-read of saved returns, no new backtest | 2026-12-13 | 2025-03 to 2025-09 |
| the base book's odds | re-read of run `d8cba4eb`: 4,000 reshuffles of its recorded days | run 2026-11-04, read 2026-12-13 | 2025-03-25 |
| the new base book (`base_book_v1`) | design only, not run | not run | not run |

Row-by-row tables, with every recorded verdict and the rules it was judged under:
[G121_one_standard.md](../calibration/G121_one_standard.md). They come from `scripts/g121_one_standard.py evidence`, which
rebuilds every saved number it uses and stops on a mismatch.

## The same skill, the same chance

![Chance to pass against skill, today and under one standard](../calibration/G121_one_standard_skill.png)

Skill is the yearly return per unit of risk that the simple alternative does not explain. Each dot is a group of
simulated novel ideas of about the same skill. On the left the three lines are three standards. On the right they are
one.

## The standard

**The steps are the same for all.** Thesis, then EDA, then a written prior with a chance to pass of at least 10%, worked
out against the checks that will judge it. Then one run and four questions. Before the run the idea declares one claim:
"earns more" or "loses less".

| question | the line, the same for all | why |
|---|---|---|
| 1. Is it luck? | p of the claim × trials counted is at most 6.7%; documented 20% | Toss 13 coins and one of them looks gifted. Each extra try raises the bar. 6.7% is in force for signals, 20% for documented books. |
| 2. Does it add anything? | alpha over the simple alternative after costs, t at least 1.645 | Would mixing it in improve what I can already hold? |
| 3. Does it survive its costs? | still ahead at twice the cost | Real trading costs more than a model says. |
| 4. Are its losses bearable? | max drawdown at equal volatility at most 1.25 times the alternative's | A good average is no use if the owner has to sell at the bottom. |

**What differs by object is a parameter, not another rule.**

| parameter | signal | switch | book |
|---|---|---|---|
| what carries the claim | its forecast skill (mean IC) | the gain over the same book without the switch | its alpha |
| the simple alternative | equal weight, inverse volatility and momentum on the same ETFs | the same book without the switch | SPY, IEF and equal weight of its own ETFs, plus what the pool holds |
| losses are compared with | shown only, a signal is not held alone | the book without the switch | the 60/40 for a multi-asset book |
| the written prior comes from | the simulated tables, as today | the formula below | the formula below |

SPY and IEF together cover every stock/bond mix, the 60/40 included. A book that is only a hidden 60/40 therefore shows
no alpha.

**"Loses less" is a claim of its own.** Question 1 then reads the alternative's worst tenth of months. The comparison is
held at the same average exposure, because any switch that is off half of the time loses less in bad months just by
holding less. Question 2 then asks only that no return is clearly given up (alpha t at least −1).

**Counting trials.** Every recorded test, every counted look and every variant shown in a study adds one. A book carries
the count of its earlier versions and of its parts. The count never falls.

**One formula for the written prior.** Chance to pass = the normal probability above (the bar minus skill × √years).
The bar is the larger of 1.645 and the normal value with (luck limit / trials) above it. It matches the simulated
switches and books within about 2 points on average. Signals keep their simulated tables.

**Shown in every report, deciding nothing:** PSR, DSR, the minimum length, Sharpe 0.3, three times the cost, the
after/before-2022 ratio, half-life, the non-overlapping t, correlation, and rule A's four lines. The limits of −10%
(halve) and −20% (flatten) and the owner's 10% drawdown line (DX108) set the size of a position. They are not part of
the test.

Why they stop deciding: in 2,337 simulated reviews at one trial, PSR, DSR, the length, Sharpe 0.3 and the cost checks never
stopped a book that the others let through. The after/before-2022 ratio did 202 times, but it hits real books as often as
worthless ones. With many trials DSR and the length do stop books; question 1 takes over that job. Correlation is
covered by question 2, because what the pool holds is part of the alternative.

## The last ten trials, with both lines

| date | idea | chance to pass | line at 20% | line at 10% | recorded | one standard reads |
|---|---|---|---|---|---|---|
| 2026-11-08 | a falling dollar, then buy non-US stocks and EM debt | 40% (computed now) | runs | runs | FAIL | FAIL |
| 2026-11-08 | buy stocks after a jump in VIX | 40% (computed now) | runs | runs | FAIL | FAIL |
| 2026-11-08 | hold the commodities with the best futures carry | 18% (computed now) | **stopped** | runs | FAIL | FAIL |
| 2026-11-09 | a falling oil price, then buy stocks | 40% (computed now) | runs | runs | FAIL | FAIL |
| 2026-11-09 | credit against stocks when one looks cheap | 18% (computed now) | **stopped** | runs | FAIL | FAIL |
| 2026-11-09 | stock markets react late to oil | 18% (computed now) | **stopped** | runs | FAIL | FAIL |
| 2026-11-10 | the same calendar month tends to repeat | 18% (computed now) | **stopped** | runs | FAIL | FAIL |
| 2026-11-18 | buy the country markets that lost for five years | 25% (written before the run) | runs | runs | FAIL | FAIL |
| 2026-12-08 | Treasury ETFs around government bond auctions | 28% (written before the run) | runs | runs | FAIL | FAIL |
| 2026-12-11 | trend switch on the stock part of the 60/40 | 35% (written before the run) | runs | runs | FAIL | FAIL |

The line at 20% would have stopped 4 of the ten, the line at 10% none. All ten failed, so in these ten the 20% line
would have saved 4 trials and missed nothing. Where no probability was written before the run, I computed it now from the
screen table at an IC of 0.03. The answer leans on that choice: at an IC of 0.02 the 20% line stops 7 and the 10% line
4, at 0.05 neither stops any.

Of all 29 recorded trials, 28 read the same under one standard.

- `duration_carry_ts_idea049` (recorded PASS) misses question 2: alpha t 1.55, and 1.645 is asked. It would also miss the
  rules in force since 2026-12-01. The recorded verdict stays.
- `cond_trend_gate_6040_equity_leg` (recorded FAIL) depends on two choices. With the 4 trials it declared,
  question 1 holds: 0.008 × 4 = 0.031. With a count that never falls it is 0.008 × 13 = 0.10, and it fails. Had it been declared
  documented, the limit would be 0.20 and it would pass. It was declared novel, and a recorded FAIL is not run again.
- Two recorded signals were declared documented, `seasonality_xs_idea056` and `lt_reversal_country_idea062`. Both fail
  question 1 by a wide margin, so the tier changes no recorded reading.

## The base book

![Chance to pass against the true Sharpe, by rule](../calibration/G121_one_standard_base_book.png)

The chart reshuffles the recorded book's own days and sets its true Sharpe to each value on the axis. All checks are
included. The true Sharpe of a book is never known; the old one measured 0.52.

With 13 trials counted, the chance to pass at each true Sharpe:

| rule | 0.4 | 0.5 | 0.6 | 0.7 | needed for 20% | needed for 10% |
|---|---|---|---|---|---|---|
| today, novel | 2.4% | 6.9% | 15.1% | 26.3% | 0.64 | 0.54 |
| today, documented (DX131) | 12.0% | 22.3% | 36.8% | 52.0% | 0.48 | 0.37 |
| rule A (DX117, not in force) | 1.1% | 1.7% | 2.5% | 3.3% | not reached | not reached |
| **one standard**, novel | 5.5% | 14.7% | 28.5% | 45.8% | 0.54 | 0.45 |
| **one standard**, documented | 10.8% | 23.1% | 39.9% | 55.2% | 0.47 | 0.39 |

At a true Sharpe of 0.5, by the number of trials counted:

| trials counted | today, novel | today, documented | one standard, novel | one standard, documented |
|---|---|---|---|---|
| 10, declared by the old book | 9.1% | 25.2% | 16.6% | 25.4% |
| 13, the new book's draft | 6.9% | 22.3% | 14.7% | 23.1% |
| 21, the config's written rule | 4.3% | 16.9% | 11.7% | 19.1% |
| **29**, with the variants looked at in G120 | 2.9% | 14.1% | 10.2% | 16.9% |

- **The tier matters more than the count.** At a true Sharpe of 0.5 a documented book clears the 10% line at every count.
  A novel one never does under today's rules, and only just under one standard. So the paper notes (G125) decide whether
  the base book can be run.
- **The count still matters when the book is weaker.** With 29 trials a documented book needs a true Sharpe of 0.45 for the
  10% line today and 0.43 under one standard. The old book measured 0.52, and a measured Sharpe flatters.
- **For the base book itself the two systems are close** once it is documented: 22% against 23% at 13 trials, 14% against 17% at
  29. The case for one standard is the switches, the signals and one way of counting, not the base book.
- **The lead's 30.8% and this 22.3% are the same book.** 30.8% counts PSR, DSR and length (28.9% in my check, G124). Here the
  alpha, cost, drawdown and after/before-2022 checks are in as well.
- **Rule A cannot be met by a book like this.** It asks for no average loss in the 60/40's worst months. The recorded
  book lost 0.41% a month there, after cash. A higher Sharpe does not change that habit.
- **The result depends on counting bonds as a simple alternative.** Against SPY and equal weight only, as the review
  recorded it, the old book clears question 1 (p × 10 = 0.040). With IEF added it does not (0.36). I added IEF
  because the owner's benchmark is the 60/40. It is the stricter choice.

## Noise: what it does at each step, and what helps

The owner's reason for the 10% line is that returns are mostly noise. The numbers agree. The case here is a book with a
true Sharpe of 0.5 and 13 trials counted.

| step | what noise does there | number |
|---|---|---|
| a look in the EDA | a real effect often does not show in the training years | 44% chance of a t of 1.645 in 16 years |
| the pre-trial line | it reads the chance to pass, and noise keeps that low even for a real book | today 22% documented, 7% novel |
| the one run | the measured Sharpe is the true one plus or minus luck | 0.11 to 0.93 on 19 of 20 paths |
| the checks | a high bar keeps real books out, a low bar lets luck in | one standard, documented: real 23.1%, worthless 0.7% |
| after a pass | the books that pass are the lucky draws | they measured 0.70 on average and are worth 0.5 |

**Lowering the pre-trial line does not help a real book pass.** It decides which ideas get a run. This is what moves the
chance itself, one change at a time, under one standard:

| change | documented: real book | worthless | novel: real book | worthless |
|---|---|---|---|---|
| nothing: 20 years, 13 trials | 23.1% | 0.7% | 14.7% | 0.4% |
| 29 trials counted | 16.9% | 0.4% | 10.2% | 0.1% |
| 4 trials counted | 36.6% | 3.2% | 23.8% | 0.8% |
| 1 trial counted | 36.6% | 3.2% | 36.6% | 3.2% |
| twice the history, or a second independent market | 41.9% | 0.9% | 30.9% | 0.3% |
| 43 years of history | 44.2% | 0.8% | 34.2% | 0.2% |
| 43 years of history and 29 trials | 37.1% | 0.3% | 27.0% | 0.1% |
| 1 more year, traded on paper | 24.1% | 0.8% | 15.4% | 0.3% |
| 5 more years, traded on paper | 27.6% | 0.8% | 17.3% | 0.2% |
| a better book: true Sharpe 0.6 | 39.9% | 0.7% | 28.5% | 0.4% |

- **More information lifts the real book only.** Twice the history, or the same idea in a second independent market,
  takes a documented book from 23% to 42%. The worthless one stays near 1%. Under today's rules the worthless one
  rises too, from 1.5% to 4.1%, because DSR counts plain market return as skill.
- **A lower bar lifts both.** That is what the documented tier and fewer trials do. The tier pays for it with outside
  evidence. Fewer trials is honest only when fewer were run: settle the design before the first run.
- **A better book helps about as much.** One more independent source of return that lifts the true Sharpe from 0.5 to
  0.6 moves a documented book from 23% to 40%.
- **Paper trading is clean but slow.** After one year a real book with a Sharpe of 0.5 is down 31% of the time, and a
  book with no return is up half of the time. Judged alone it passes 10% of the time after 1 year and 32% after 10.

**What longer history needs.** The ETFs start around 2006. Before that the book has to be rebuilt from index returns for
stocks, Treasuries, credit and commodities. Which of the approved free sources cover them is not checked yet. An index is
not the ETF, so one rule has to come first: when may an index stand in. Until then the long history is a second reading
beside the ETF result, not a replacement for it.

## What applies today, and since when

Read from `factory_config.yaml`, the code and the git history on 2026-12-13.

| step | signal | switch | book |
|---|---|---|---|
| EDA first (2026-11-30, DX42) | yes, cards from IDEA-063 | yes | not asked |
| written prior (2026-12-01, DX44) | `prior.json`, at least 10% since 2026-12-13 (DX130), 20% before | the same | the same line since DX126, but `lead prior` cannot write one |
| luck (2026-10-01) | adjusted p of the IC at most 6.7% | adjusted p of its own measure at most 6.7% | DSR at least 0.95 (documented 0.80); the length check at 95% for all, from DX131 at the tier's level |
| adds (2026-12-01) | time series: alpha t at least 1.645 over three baselines. Cross-section: a higher IC than each | not asked | alpha t at least 1.96 over SPY, equal weight and the pool (since 2026-06) |
| costs | measured cost per ETF, twice the cost shown (2026-12-08, DX95) | not asked | Sharpe above 0 at twice the cost, not below 0 at three times |
| losses | not asked | not asked | max drawdown −30%; a long-only book may exceed it if it lost at most 10 points more than its benchmark (2026-12-01, DX51) |
| other checks | half-life, non-overlapping t 1.282 | none | PSR 0.90, Sharpe 0.3, after/before-2022 ratio 0.5, correlation 0.4 |

- **Screen sets.** Set 1 until 2026-12-01, set 2 until 2026-12-08 (DX50, DX51), set 3 since (DX95). Of the 22 recorded
  screens, 21 ran under set 1 and one under set 3. Switches have no rule sets.
- **Review sets.** All recorded reviews ran under set 1. Nothing has run under set 2. Set 4 (DX131) is for new books.
- **Book rule A** (DX117, 2026-12-12) was chosen by the owner and is not in force; its config PR is not merged.
- **"Not Sharpe only"** (2026-12-04) is a rule for reports. It decides nothing.

## Where today's rules disagree

1. **Luck.** One aim, three sizes: 6.7% for signals and switches, and for a novel book 5% at one trial that shrinks to
   0.3% at 13. The code's formula for "the best of 13 tries" is also 0.22 too high, which asks a book for about
   0.05 more Sharpe.
2. **The documented tier had no effect until DX131.** The owner approved DSR 0.80 for documented ideas on 2026-10-01, and
   the length check beside it stayed at 95%. A book like the old one passed the luck checks 8.4% of the time as
   documented and 8.1% as novel (G124, [PR 287](https://github.com/wangzl-eric/Invest_strategy/pull/287)). DX131 fixes this for new books. Signals
   and switches still have no tier.
3. **Switches.** Five of the seven recorded tests read the worst months at equal volatility. That measure rewards being
   out of the market, not timing.
4. **The bar for adding something** is 0, 1.645, 1.96 or not asked, depending on the object and the date.
5. **Twice the cost** is a check for a book, a display line for a signal and absent for a switch.
6. **Trial counts fall as well as rise.** `macro_regime` was judged at 12, 12, 16, 12, 8 and 24 trials, `balanced_6040`
   at 12 and then 4. The counting rule in the config is read by no code.
7. **One book has four counts.** The old base book declared 10. The new book's draft adds its own run and two recorded
   screens: 13. G120 looked at 16 variants of the parts, and the lead counts them: 29. The config's rule gives 21, its own
   tests plus all those of its parts' families, and counts six of them twice.
8. **Looks can lower the bar.** A look that came out well moves a later screen up the ranking. `auction_cycle_ts_idea074_rs3` was
   recorded at an adjusted p of 0.035; with its looks counted as plain trials it would be 0.212. It failed on other checks, so
   no verdict moved.
9. **The book's alternative leaves out bonds**, though the owner's benchmark is the 60/40.
10. **20% meant three things:** a metric (DX44), a note in the pre-check and a condition for a trial slot (the lead's
    charter). DX130 makes it one line at 10%.
11. **10% still means five things:** target volatility, the halve-risk limit, the owner's drawdown line, the report scale,
    and the extra drawdown allowed by review set 2. The drawdown limits are −30%, −20%, −15% and −10%.
12. **The written prior and the spec can disagree.** For IDEA-075 the table gives 0.37 and the spec's own simulation with
    costs 0.00. For IDEA-074 under set 2 it was 0.33 against 0.01.
13. **The after/before-2022 kill is close to a coin toss.** It fires on 29% of worthless simulated books and 30% to 38% of real
    ones. It would also kill the 60/40, SPY and IEF.
14. **No rule says whether a failed part may sit in a book.** The old base book uses a trend rule that failed its own
    screens three times.

## Limits

- I wrote the standard after seeing every recorded result. The choices that matter are shown both ways: the tier, the
  trial count, and the book without IEF.
- The pass rates rest on simulated ETF markets. Real markets have fatter tails and change over time.
- The studies saved no second cost level for signals, so question 3 is tested on books and switches only.
- The 1.25 in question 4 is a judgment. In the simulations it stops 8% of worthless books and 2% to 7% of real ones. At 1.0
  it would stop 39% and 16% to 28%.
- The base-book odds assume that the new book behaves like the old one. `base_book_v1` has seven sleeves and may not.
- A book's luck limit becomes looser than today's: 1 worthless novel family in 15 gets past question 1, where today it is
  about 1 in 370 at 13 trials. Questions 2 to 4, the paper stage, the risk limits and the owner's promotion remain behind it.

## If the answer is "adopt"

1. A config PR for the owner: one `standard` block with the four lines, the two luck limits and the parameters by object,
   as a new rule set. Recorded runs keep theirs.
2. Code: one judge used by the screen, the condition test and the review; `lead prior` for reviews; the counting rule
   enforced from the ledger; a claim field in every spec.
3. Rule A's PR (279) is closed, and its four lines move to the report.
4. `base_book_v1` gets its paper notes (G125), then its tier, then its written prior. It is run only if that reaches 10%.
   This step needs DX131 only, so it does not wait for the one standard.

## Observations (seen, not tested)

- **Much of the old base book's edge is Treasuries.** Over SPY and equal weight its alpha t is 2.55 (2.66 as the review
  computed it). With IEF added it is 1.80.
- **The two trend switches do time bad months.** Their recorded paths beat 97.8% and 99.8% of 400 copies moved in time.
  They lose less and earn nothing extra.
- **The falling-dollar signal** has a negative IC but an alpha t of 2.12. With 17 trials counted that is within luck.
- **Equal weight of 104 ETFs is a weak alternative.** Random long-only books on that set show a skill of up to 0.18 with no
  forecast at all.

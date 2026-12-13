# Cut half, or buy VIX, when the VIX curve inverts? (training sandbox on IDEA-089)

`confirmation: holdout_only` · 2026-12-13 · researcher drawdown-leaders · data to 2021-12-31 · no trial, no predictive look

**Owner's question (by voice, 2026-12-13):** "如果我们等权减仓，或者减仓，但是把这个钱放到 VIX 里面，会不会变好？"

## Answer

**Not better, on what this data can show.**

- **Selling half is half of selling everything, on both sides:** −0.26% instead of −0.52% per ordinary alarm, +2.49%
  instead of +4.98% in February 2020.
- **Putting the freed money into VIX is much worse:** −2.82% per ordinary alarm, and the deepest fall of the four funds
  goes from −18% to −50%.
- **Keeping the funds and adding a little VIX is the cheapest kind (2% VIXY: −0.10%), and it passes the three lines
  written before the run.** I still do not believe it. Its gap to half-selling could be luck (t = 1.28, and 0.36 once both protect the same
  at the March 2020 low). With VIX futures instead of VIXY it fails one of the three lines. In the base book it costs
  more than half-selling (t = −0.33).
- This is "no evidence that it is better", not "proved useless". The daily VIX products hold one real event, February
  2020, and that event is where the idea came from.

IDEA-089 should stay closed. I recommend no trial and no new card now.

## Where each number comes from

| number | kind | made on | data to |
|---|---|---|---|
| 34 alarm dates and the four funds' payoffs | recomputed with IDEA-089's rule; equal to its saved values within 1e-10 | 2026-12-13 | 2021-12-31 |
| every variant and curve below | new sandbox runs, 169 log lines, not trials | 2026-12-13, last run 22:42 | 2021-12-31 |
| base book `rp_trend_book_v1`, run `d8cba4eb` | saved weights and net returns re-read, no new backtest | recorded 2026-11-04 | read here to 2021-12-31 |
| VIX futures, 2008 to 2010 | pysystemtrade, Friday closes, one source: side evidence only | 2026-12-13 | 2010-06 |

Rules, sizes and the way to read them were committed in [plan.md](plan.md) (`07247ada`, 21:26) before any return of a
VIX product was computed. Numbers: [results.json](results.json). The Chinese page with 15 charts (all 24 alarms day by
day) is built by `page.py` into the git-ignored `data/event_studies/2026-12-13_vix_hedge_sandbox/index.html`.

## What the data can test

- VIXY starts on 2011-01-04 and covers 24 of the 34 alarms. Our VIX futures start on 2012-12-19 and cover 20.
- A *real event* is a fall of 5% or more in the four funds after the alarm. There are three to 2021 (September 2008,
  February 2009, February 2020), about one in 4.7 years. The daily VIX products see only the last.
- Nothing dated 2022 or later was read. I had seen IDEA-089's recorded list of later alarms (seven dates with event
  names, no return); it was not used beyond the count of seven.

## The rule

Alarm: two closes in a row with VIX above VIX3M, trade at the next close. All clear: five closes in a row below, trade at
the next close. Payoff of one alarm against doing nothing, in % of the basket:

$$(a-1)R + wH - \text{cost}$$

$R$ is the basket's return over cash while the alarm is on (LQD, HYG, EMB, TIP in equal weight), $a$ the share kept, $H$
the hedge's return over cash while held, $w$ its size at purchase. February 2020 worked out: $R$ = −5.02%, so half-selling
pays 0.5 × 5.02% − 0.02% = +2.49%; VIXY made +117.2%, so 2% of it pays +2.34%.

## Results

Net of costs, % of the basket. "Ordinary" = the 23 alarms from 2011 without February 2020 (19 for the futures). One
standard error in brackets. "Break-even" = the whole of 2020 (February's gain and October's loss) divided by the cost of
an ordinary year. `*` = added after the first results.

| variant | ordinary alarm | won / lost | Feb 2020, at the all clear | at the low | ordinary year | break-even, years | worst alarm |
|---|---|---|---|---|---|---|---|
| Sell all (IDEA-089) | −0.52% (0.21) | 5 / 18 | +4.98% | +17.11% | −1.03% | 3.3 | −1.81% (2011-10) |
| **Sell half** | −0.26% (0.10) | 5 / 18 | +2.49% | +8.56% | −0.52% | 3.3 | −0.90% (2011-10) |
| Half, the rest after 5 sessions | −0.42% (0.13) | 4 / 19 | +5.64% | +17.78% | −0.89% | 5.4 | −1.49% (2018-12) |
| Half, the rest at ratio 1.10 | −0.29% (0.15) | 5 / 18 | +4.98% | +17.11% | −0.58% | 7.2 | −1.89% (2018-12) |
| Half + 2% VIXY | −0.36% (0.16) | 5 / 18 | +4.83% | +13.12% | −0.69% | 4.9 | −1.44% (2020-10) |
| Half, all the freed money into VIXY | −2.82% (2.47) | 7 / 16 | +60.93% | +122.59% | −4.83% | 9.2 | −16.51% (2020-10) |
| Keep all + 1% VIXY | −0.05% (0.05) | 7 / 16 | +1.17% | +2.28% | −0.09% | 9.9 | −0.31% (2020-10) |
| **Keep all + 2% VIXY** | −0.10% (0.10) | 7 / 16 | +2.34% | +4.56% | −0.17% | 9.9 | −0.63% (2020-10) |
| Keep all + 5% VIXY | −0.26% (0.24) | 7 / 16 | +5.84% | +11.40% | −0.43% | 9.9 | −1.57% (2020-10) |
| Keep all + 2% VIXM | −0.04% (0.05) | 7 / 16 | +1.73% | +1.95% | −0.06% | 23.9 | −0.33% (2020-10) |
| Keep all + 2% VIX futures | −0.21% (0.04) | 4 / 15 | not shown | not shown | −0.43% | 4.0 | not shown |
| Sell half only from 1.10 `*` | −0.03% (0.07) | 3 / 3 | +2.49% | +8.56% | −0.06% | 40.0 | −1.12% (2018-12) |
| 2% VIXY only from 1.10 `*` | +0.07% (0.09) | 4 / 2 | +2.34% | +4.56% | +0.17% | no cost to earn back | −0.34% (2018-12) |

Single values from Cboe's settles may not be published, so the futures row shows averages only.

**By kind of alarm** (from the four funds, not from the VIX; wins in brackets): false, 20 alarms: half −0.34% (3), 2% VIXY
−0.17% (6). Late, 1: −0.32% (0), −0.30% (0). Timely, 2: +0.56% (2), +0.71% (1); VIXY's win is July 2011, its loss
November 2016, when bonds fell and stocks rose.

**Does the roll stop hurting? Yes, and it does not help enough.** With the alarm on (without February 2020) the roll pays
+7 bp a day, against −33 bp on other days. The futures price falls 107 bp a day at the same time. The front future is
really above the second on only 57% of alarm days.

**The whole path, 2011 to 2021:**

| | Sharpe | Sharpe to 2019 | deepest fall | Calmar | return over cash at a 10% deepest fall |
|---|---|---|---|---|---|
| Four funds, nothing done | 0.81 | 1.04 | −18.2% | 0.25 | +2.4% a year |
| Sell half | 0.95 | 0.98 | −9.8% | 0.42 | +4.2% |
| Keep all + 2% VIXY | 0.88 | 1.01 | −14.2% | 0.31 | +3.1% |
| 2% VIXY only from 1.10 `*` | 0.95 | 1.09 | −14.2% | 0.34 | +3.3% |
| SPY | 0.88 | 0.89 | −33.7% | 0.44 | +4.0% |
| 60/40 | 1.10 | 1.16 | −18.9% | 0.53 | +5.2% |

Up to 2019 doing nothing beats both half-selling and VIXY: their gain is the one event. In the base book (Sharpe 0.48,
fall −7.3%) half-selling the four funds gives 0.55 and −4.3%, 2% VIXY 0.48 and −4.4%, half of the whole book 0.47 and
−3.9%.

## Where it failed

The chain: the alarm is early → the VIX still rises after the purchase → no roll is paid → so it beats selling → it helps
the book. **It breaks at the second link.**

| link | what had to show | what showed | |
|---|---|---|---|
| 1 the alarm is early | it rings before the fall | bought 2020-02-26, the funds peaked on 2020-03-04 | holds, once |
| 2 the VIX rises after the purchase | a positive mean; fewer than 5% of other dates as good | mean −4.9%, 7 of 23 up; 78% of other dates at least as good (19% with February 2020 in) | **fails** |
| 3 no roll is paid | roll at or above zero | +7.3 bp a day against −32.6 | holds |
| 4 it beats half-selling | t near 2 | 1.28 at 2%; 0.36 with equal protection | fails |
| 5 it helps the book | cheaper than half-selling with equal protection | −0.05% against −0.03%, t = −0.33 | fails |

**The three lines of the plan** (no worse than half-selling on ordinary alarms; break-even at one event in five years or
rarer; deepest fall and Calmar no worse than the basket held smaller, −17.2% and 0.24): 1%, 2% and 5% VIXY and 2% VIXM
pass all three. Futures fail the second (4.0 years). Sell all, sell half, both two-step sales and half + VIXY fail at
least one.

**The account that favours the hedge most:** with the Friday closes of 2008 to 2010 joined on, 2% VIX earns +0.15% a year
over 14 years and half-selling loses 0.25%. All of it is September 2008 and February 2020; without either one, almost
nothing is left. At this mean and spread it would take 181 years of data to tell it from zero.

## Why, in the data

1. **The purchase is late.** VIXY makes +9.0% on the first inverted day and +4.1% in the two days the rule waits, then
   loses 4.9% on average (median −11.7%) until the all clear. In 15 of 24 alarms the VIX had its highest close on or
   before the day of the purchase. Buying after the first inverted close does not help: 43 alarms, −0.11% each.
2. **Some inversions are only a calendar.** Elections, referendums and the debt ceiling make near insurance dear until
   the date has passed. VIXY lost in all 6 of these, −18.8% on average. The labels come from IDEA-089, made before any
   VIX product was read.
3. **Shallow inversions say little.** In 17 alarms VIX / VIX3M never reached 1.10: 3 wins, −11.9% (the 11 without a known
   date: −8.1%). In the 6 that did: 4 wins, +14.8%, of which July 2011 is most (without it −0.7%).
4. **The wrong thing is insured.** The VIX insures stocks, these are bonds. Where SPY fell 5% or more after the alarm
   (3 times) VIXY made +69%; in the other 21 it lost 9.7%.

The depth and the date can be seen when the trade is made. What SPY does next cannot. Only the first two can change a
rule.

## Scope: the same events with something else held

VIXY is sized so that it protects as much as half-selling at the March 2020 low. Net, % of the holding.

| held | VIXY size | half, ordinary alarm | VIXY, ordinary alarm | gap, t | t without July 2011 | t with futures |
|---|---|---|---|---|---|---|
| four bond funds | 3.8% | −0.26% | −0.19% | 0.36 | −0.67 | −0.94 |
| the same funds inside the base book | 1.1% | −0.03% | −0.05% | −0.33 | −2.32 | −2.45 |
| the whole base book | 1.2% | −0.12% | −0.06% | 0.80 | −0.17 | −0.39 |
| 60/40 | 4.5% | −0.62% | −0.23% | 2.76 | 2.90 | 1.32 |
| SPY | 8.2% | −0.96% | −0.42% | 2.57 | 2.28 | 0.56 |

The third row answers the other reading of "等权减仓", cutting the whole book pro rata.

**Observed, not tested:** for stocks the VIX looks cheaper than selling, because stocks bounce after these alarms. SPY
made 16.6 bp a day with the alarm on (without February 2020) and 5.0 bp otherwise; the four funds 4.1 and 1.7. Three
cautions: it was seen after the results, among 20 comparisons; with futures t falls to 0.56 and 1.32; and in the two
other falls of stocks (July 2011, December 2018) the same VIXY covered only 34% to 65% of what half-selling covered.

## What to add

Ranked. All three were found in this data, so they are hypotheses. The priors are rough guesses, not computed.

| | change | mechanism | seen here | prior, and chance that the seven later alarms prove it | data it needs |
|---|---|---|---|---|---|
| 1 | VIX for stocks, nothing for bonds: at the alarm keep the stocks and buy VIXY | the VIX insures stocks; selling gives the rebound away | SPY −0.42% against −0.96%, 60/40 −0.23% against −0.62% | 50%; 9% to 37% (60/40) | daily VIX futures 2004 to 2012; before that S&P options from 1996 |
| 2 | act only from VIX / VIX3M = 1.10 | shallow inversions are calendar and small scares | VIXY −0.10% → +0.07%, half-selling −0.26% → −0.03%, February 2020 unchanged | 35%; 2% | the same. The line comes from IDEA-047, whose study read data to March 2025, so 2022 onward is not blind for it |
| 3 | sell the hedge after two calm closes, before the funds are bought back | the VIX falls first and fastest | −0.10% → −0.004%, February 2020 +2.34% → +2.12% | 40%; too small to test alone | none of its own |

Moving the depth line does not change the sign of the improvement: from 1.05, 1.10, 1.15 and 1.20 the ordinary alarm is
−0.01%, +0.07%, +0.04% and +0.03% with VIXY, and −0.05%, −0.03%, −0.05% and −0.08% with half-selling. They are mostly
the same few alarms.

**Why no trial now.** Seven alarms lie after 2021. On the 60/40, the strongest row above, they prove the gap with a
chance of 37% if it is as large as it looks here, and of 9% if it is half as large. What is missing is more crises. Daily VIX futures from 2004 to 2012 would add
September 2008 and February 2009. Cboe's archive page has headings for those years, but I saw no files before 2013 there
(page text read 2026-12-13, not settled).

**Tried, no use:** VIXM (8.8% of it is needed for the same protection, then t = 0.43); out when the futures curve is back
to normal, or after a 10% loss (−0.06% both); only with the front future under the VIX (19 of 20 alarms qualify); only
when SPY already swings as much as the VIX says (one purchase left, and not February 2020); Simon and Campasano's
published long rule after their sample (26 trades without 2020, −$565 a contract, 10 won).

## The candidate for the base-book bench (goal G134), added after the results

**Pick: keep the book as it is, buy VIXY for 1% of NAV at the alarm, sell it at the all clear** (median 10 sessions, longest
46; 10 bp one way, assumed). The rule is in [plan.md](plan.md) section 7, committed at 22:35 (`45f2a847`), after I had read
every return. The form comes from lines written before the results. The size comes from two limits written after them: a
quiet year costs at most 0.105% of NAV, the worst alarm at most 0.61%.

| in the recorded trend book, 2011 to 2021 | quiet year | worst alarm | Feb 2020 | Sharpe | deepest fall | return over cash at a 10% fall |
|---|---|---|---|---|---|---|
| book alone | – | – | – | 0.48 | −7.3% | +1.6% |
| pick, traded at the close of the alarm (this study) | −0.09% | −0.31% | +1.17% | 0.49 | −5.4% | +2.2% |
| pick, traded at the next open (the bench) | −0.02% | −0.29% | +1.06% | 0.52 | −5.5% | +2.2% |
| pick, one open later still | −0.03% | −0.27% | +0.58% | 0.49 | −5.8% | +2.0% |
| not picked: half, the rest at ratio 1.10 (close of the alarm) | −0.08% | −0.27% | +1.74% | 0.64 | −3.2% | +3.8% |

- **All of the gain is 2020.** To 2019 the book alone has Sharpe 0.44 and a deepest fall of −3.0%; with the pick (next open)
  0.43 and −3.4%.
- **The two-step sale looks better in this book.** It is not picked because it missed the first line on the four funds
  (−0.29% against −0.26%). It is cheap here because the trend gate had already cut them: 16% of NAV on the average ordinary
  alarm, 46% in February 2020. I expect it to cost more on a book without that gate (not run).
- **The size is a budget choice.** Looser limits give 2% or 5%. At the next open 2% also fits both limits (worst −0.58%).
- **The cheaper quiet year at the next open is not a finding.** VIXY was 3.2 points cheaper a night later (t = 2.19), 2.1
  without July 2011.
- **One run on the seven later alarms cannot confirm it:** a significant gain has a chance of 0.4%, and the seven hold no
  crash with 74%. Without a crash the sum is about −0.40% of NAV, and worse than −0.91% one time in 20.

[candidate.py](candidate.py) has the alarm, the share of the funds kept and the hedge's trade days;
[candidate_alarms.csv](candidate_alarms.csv) has the 34 alarms and VIXY's return from open to open, to test a loop against.
The alarm equals the G120 stress gate on all 3,533 training sessions. Size the hedge to the book: the one without timing
moves about 2.2 times as much, so there it is about 2.2% of NAV. VIXY's opens are not covered by the signed-off check; their
overnight moves correlate 0.91 with VIXM's. The Chinese page does not have this section yet.

## Other things seen, not tested

- VIXY held all the time at 2% costs 1.16% in an ordinary year and paid 1.12% in 2020. Holding it only during alarms
  costs 85% less, because the alarm is on for 11% of the days and not because the days are well chosen.
- Until October 2020 the futures settled a quarter of an hour after the stock close. On 2018-02-05 that quarter of an
  hour held a large part of the move, so VIXY and futures versions of one rule differ on such days.
- Stocks rise on average while the alarm is on. Selling them on it loses money on average.

## Guards

- [sandbox_log.jsonl](sandbox_log.jsonl) has 169 lines, 140 different runs: 52 from the plan, 88 added after the first
  results (marked `after_results`). Three lines are notes: one wrong line explained, 31 lines stripped of what would give
  single values from Cboe settles away (before the first commit), one variant renamed.
- Any card that comes out of this is `confirmation: holdout_only`: one run on data from 2022, with the power estimate
  written first.
- Assumed costs, not measured: VIXY 10 bp one way, VIXM 20 bp. Measured: 2 bp for the funds. At three times the costs the
  variants keep their order, except that 1% VIXY and 2% VIXM tie.
- TLT and GLD as replacements belong to etf-pairs-rv and were not run here.

**Literature** (what was read is in [plan.md](plan.md)): Simon and Campasano (2014), Cheng (2020), Cheng (2019, abstract),
Alexander and Korovilas (2011, abstract and first slides). The closest result is Cheng's: the basis predicts VIX futures
returns over 2004 to 2020, and no longer significantly once 2020 is left out. The same one event carries our numbers.

## Run it again

```bash
PYTHONPATH=. python knowledge/studies/2026-12-13_vix_hedge_sandbox/sandbox.py selftest
PYTHONPATH=. python knowledge/studies/2026-12-13_vix_hedge_sandbox/sandbox.py run    # adds lines to the log
PYTHONPATH=. python knowledge/studies/2026-12-13_vix_hedge_sandbox/page.py           # the page, from the saved numbers
```

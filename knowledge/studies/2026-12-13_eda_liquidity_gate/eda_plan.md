# EDA plan — IDEA-093 the whole base book steps out when everyone needs dollars at once

*Written 2026-12-13 by researcher etf-pairs-rv (lead goal G131, theme liquidity-gate, on the owner's direction of the
same day). Commit this file **before** running any data (DX42, design §3a step 3). Anything added after the first data
run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only, plus the saved stages of two recorded runs. The seen years are 2008 to 2021. From January 2022 to
September 2025 this EDA reads one thing: how many squeezes each definition of §5.2 counts. No alarm, return, size or
date from those years is computed, printed or drawn. The same holds for 1993 to 2007, which may serve as further unseen
years (§6). A P7 predictive look reads the training period only, to 2021-12-31 (DX52).*
*Amended on 2026-12-13 at 15:30 SGT, still before any data run: the owner's decision quoted (§5.1), the start of every
history and of the moving windows fixed (§5.2, §5.4), 1993 to 2007 limited to a count.*

**In one paragraph.** When many holders need dollars on the same day, they sell stocks, Treasuries, inflation-linked
bonds, gold and good credit together, and the base book's spread over five kinds of assets stops helping. The VIX curve
alone did not time this: outside March 2020 it raised 33 alarms from 2008 to 2021 and lost 0.32% on each (IDEA-089). The
owner's idea is that a real squeeze also lifts the dollar, so several signs should be read together. This plan fixes
what a squeeze is, counts how many there were, and works out whether the unseen years can tell skill from luck. Only
then does it ask whether three gates see a squeeze in time more often than chance: the owner's pair, a plain average of
five signs, and a small tree model.

**Order of work.** Each step ends in a file. Nothing later is run before the step above it is done.

| step | what | stop |
|---|---|---|
| 1 | Count the squeezes in the seen years, the unseen years and 1993 to 2007; pass probability (§6) | **Stop 1:** if the final run stays under 0.10 even with 1993 to 2007 added, no look is spent and the lead gets the numbers |
| 2 | The descriptive checks and panels (§2, §3). No return after an alarm | |
| 3 | The tree model on fake labels only: `eda_ml.md` (stage A) and `controls.md` (stage B) (§5.6, §5.7) | **Stop 2:** the lead reads both files |
| 4 | The three looks (§4), on the lead's word | the recommendation (§6) |

## 1. Economic chain

- **Who:** holders who must raise dollars now: funds whose investors leave, leveraged holders with margin calls,
  borrowers outside the US with dollar debts.
- **Pressure:** they sell what has a bid, not what they would like to sell. Treasuries, gold and good credit go first,
  because they can be sold at all. Dealers have little room left, so the bonds that are harder to sell fall furthest.
- **Trace:** the need shows within hours where cash can be raised or protection bought in minutes (index options,
  currencies, bills), and within days in the bond funds (volume, price impact, wide daily ranges). In an ordinary fall
  some of these move. In a squeeze they move together.
- **Returns:** all sleeves of the book lose against cash for about two weeks while the dollar rises. Stepping out pays
  if those losses are larger than the rebounds missed on false alarms.

**Published basis** (abstracts read, not the full papers):
- Bond funds met redemptions in March 2020 by selling their most liquid bonds first, Treasuries and good corporates (Ma,
  Xiao and Zeng 2022).
- The safer end of the credit market lost far more than default risk explains, as investors tried to raise cash (Haddad,
  Moreira and Muir 2021). Outflows from corporate bond funds lasted weeks (Falato, Goldstein and Hortaçsu 2021).
- It was a run for dollars, not for cash in general: the dollar bonds of an issuer fell more than its other bonds
  (Cesa-Bianchi, Czech and Eguren-Martin 2021). A stronger dollar goes with less dollar lending across borders (Avdjiev,
  Du, Koch and Shin 2019).
- Reading markets together: the ECB's stress index gives more weight to days when several markets are under stress at
  once (Holló, Kremer and Lo Duca 2012). Turbulence lasts for weeks, and risk pays less while it does (Kritzman and Li
  2010).
- Against the idea: in 2007 to 2009 Treasuries were the safe place, in March 2020 they were sold as well (He, Nagel and
  Song 2022), so two squeezes need not look alike. The Fed ended the last one within days.

## 2. Implications

"Squeeze", "reading", "out" and "in time" are defined in §5. Unless a row says otherwise: 2008 to 2021, medians over
squeezes.

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `who_funds_cut` | who | Asset managers cut stocks and Treasuries in the same weeks | CFTC weekly report by type of trader. Their net long in the E-mini S&P 500 and in Treasury futures (contracts weighted by durations 4, 6, 8.5, 12 and 17 for the 5-year, 10-year, ultra 10-year, bond and ultra bond), each over open interest. Change from the last report on or before the first squeeze day to the report two weeks later, in standard deviations of all two-week changes | both ≤ −0.25 | either ≥ 0 | descriptive |
| `who_fund_volume` | who | The bond funds change hands far more than usual | Dollar volume of LQD, HYG, EMB and TIP in the ten sessions after the first squeeze day over the median of the 63 sessions before it; median over the funds. The same ratio on all days beside it. Every sale has a buyer, so this is weak evidence of forced selling | ≥ 1.5 | ≤ 1.1 | descriptive |
| `pressure_slow_bonds_fall_most` | pressure | Bonds that are harder to sell lose more than Treasuries of the same duration | Same ten sessions: excess return of LQD, HYG, EMB and TIP minus that of IEF times 8.5, 4, 7 and 6.5 over 7.5. Share of squeezes in which at least three of the four lose more. For corporate credit this is partly built into the label (condition 4); for EMB and TIP it is not, so those two are also shown alone | ≥ 75% | ≤ 50% | descriptive |
| `pressure_dealers_step_back` | pressure | Trading the funds costs more: more price move per dollar traded, wider ranges | Price impact and range-based spread of the four funds (§5.4) in the ten sessions over the 63 sessions before | both up, impact ≥ 1.5 times | either not up | descriptive |
| `trace_separate_signs` | trace | The five readings are separate signs, not one sign measured five times | Mean rank correlation between the five readings, all sessions. Signal only | ≤ 0.5 | ≥ 0.8 | descriptive |
| `trace_rare` | trace | Signs read together are rarely all high | For the VIX curve alone, the owner's pair and the five signs: alarms a year, length of the out spells, share of sessions out, 2008-06 to 2021. Signal only | pair and five signs: ≤ 2 a year, out ≤ 8% of sessions | > 4 a year, or out > 15% | descriptive |
| `trace_vix_alone` | trace | Most alarms of the VIX curve stand alone | Share of the VIX curve's alarms during which the pair, and the five signs, also turn on. Signal only | ≤ 50% | ≥ 80%: the other signs add nothing | descriptive |
| P7-1 | returns | The mix loses on the days the owner's pair is out | §4 | slope > 0 | slope ≤ 0 | predictive |
| P7-2 | returns | The same for the average of five signs | §4 | slope > 0 | slope ≤ 0 | predictive |
| P7-3 | returns | The same for the tree model, out of fold | §4; only if its controls pass | slope > 0 | slope ≤ 0 | predictive |
| `fail_rate_shock` | failure:`rates_rising` | When yields jump, nobody has to sell, so the readings stay low | Mean of the five-sign average on `rates_rising` days against all others; share of squeezes that begin on such a day. Signal and label apart, never paired | lower | — (reported) | descriptive |
| `fail_rescue` | failure:`qe_expanding` | The central bank supplies the cash while the gate is still out | Sessions from each alarm of the five signs to the buy-back; share of buy-backs inside `qe_expanding`. Signal only | about two weeks | — (reported) | descriptive |
| `fail_from_calm` | failure:`low_vol` | Some squeezes start in a calm market, before any sign can rise | Share of squeezes whose first day is in `low_vol`. Label only | under a third | — (reported) | descriptive |
| `fail_dollar_falls` | failure:dollar falls | A shock that starts in the US takes the dollar down with stocks and bonds | Number of episodes that meet conditions 1, 2 and 4 of the label while the dollar falls. Label only | fewer than squeezes | — (reported) | descriptive |

**Points the card must settle first** (descriptive):

| check | question | method | what decides |
|---|---|---|---|
| `coverage` | Do the inputs cover the window? | First and last date and gaps of every series; one check that row $t$ shows the FRED value of $t-1$ | reported |
| `label_is_the_book` | Is the loss measured on the right thing? | Correlation of the mix's daily return (§5.1) with the plain core and with the recorded trend book, 2008 to 2021 | plain core ≥ 0.85 expected; below 0.70 the work stops and goes to the lead |
| `episode_counts` | How many separate squeezes are there? | Both definitions of §5.2: 2008 to 2021; 2022-01 to 2025-09, the count alone; the older label 1993-07 to 2007-11 | §6 |
| `more_than_bad_luck` | Would calm markets give as many? | The simulation of §5.2 with the correlations and tails measured in each window, 1,000 runs | a count at or below the simulated mean says the label mostly catches bad luck |
| `older_years_usable` | Can the years 1993 to 2007 serve in a final run? | The older version of the five signs (§5.5) against the full one, 2008-06 to 2021: share of alarms that have one of the other within ten sessions, both ways. Signal only | ≥ 70% both ways |
| `dollar_as_traded` | Can a live gate see the dollar in time? | Rank correlation of the index's ten-session change with that of a basket of CME currency futures (from 2010); alarms that vanish or move by more than five sessions if the Fed's publication days are used (§5.10) | ≥ 0.9, and at most one alarm in ten changes |
| `cost_per_round_trip` | What does stepping out of the whole book cost? | Measured cost per ETF of screen rule set 3 (2 bp floor) at the books' weights on each alarm, at 1x and 3x | reported |
| `power_measured` | Pass probability with the real counts | §6 | §6 |

## 3. Standard panels

- **P1 signal and input audit** — required. Coverage, gaps, holidays; each indicator and reading on a daily calendar
  axis with closed days blank; share of sessions out by year, to 2021.
- **P4 events, regimes and change over time** — required. Every squeeze of 2008 to 2021 with its dates, depth and a
  named event where one can be named (checked against `knowledge/shared/eda/events.yaml`); alarms by year. Squeezes and
  alarms are in two tables that are not joined before step 4.
- **P8 redundancy** — required. Overlap and rank correlation of the out states of the pair and the five signs with: the
  VIX curve alone, VIX above 30, `vol_spike`, the recorded trend gate of the book, and the real-yield gate of IDEA-092.
  States only, no return.
- **P2 linear relation** — not used. The relation of the gates to later returns is the subject of the looks.
- **P3 tails** — not used. The base-book reviews already measured how the sleeves fall together.
- **P5 multi-asset rotation, P6 futures curve** — not used. One state for a whole book, and no curve.

## 4. P7 predictive looks (counted; at most 3)

Family `defensive_vol`, evidence tier `novel`: the question is the one IDEA-089 asked with one sign, so the looks count
with its three. Each look is one signal-ledger row (verdict `EDA_LOOK`) and counts in a later spec's `n_trials`. If a
gate ever enters the base book, its looks and its run count toward the book's trials as well.

- P7-1: does the mix earn less over cash on the sessions the owner's pair is out than on the sessions it is in, horizon 1 sessions, time_series
- P7-2: does the mix earn less over cash on the sessions the average of five signs is out than on the sessions it is in, horizon 1 sessions, time_series
- P7-3: does the mix earn less over cash on the sessions the tree model is out, out of fold, than on the sessions it is in, horizon 1 sessions, time_series

**What the ledger records.** Score −1 while a gate is out, 0 while it is in; next-session return of the mix over cash,
bought at the next open. The owner's sentence describes autumn 2008 and March 2020, and I know both day by day (§7). So
the score is missing on 2 September to 31 December 2008 and on 20 February to 29 May 2020, and the recorded statistic is
the one without them. The number with them is shown beside it.

**Three readings of each look; the conclusion uses the weakest.**
1. The $t$ of `run_look` (recorded).
2. Squeezes caught in time (§5.8) against the same alarms moved to random dates: the share of 2,000 random shifts that
   catch at least as many.
3. One number per alarm: the mean payoff of stepping out of the mix after 3x cost.

Words: *holds* = slope above zero, one-sided p of at most 0.10 in readings 1 and 2, and a mean payoff above zero.
*Refuted* = slope at or below zero, or no more squeezes caught than the random dates catch on average. *Undecided* =
anything else.

**Shown with every look, no claim attached:** the VIX curve alone (the rule of IDEA-089, now acting on the whole book),
always in, and for the tree model its in-sample numbers next to the out-of-fold ones (DX97).

**What a look can tell.** Outside the two known squeezes the seen years may hold about five. A gate that catches 40% of
them in time would then read *holds* at most one time in three, and one that knows nothing about one time in forty.

## 5. Fixed definitions (before any data)

### 5.1 The mix: what the gate protects

The owner's decision of 2026-12-13 (typed): **“门控保护整本底仓”**, the gate protects the whole base book. So a squeeze is
defined by the loss of the whole book when its safe sleeves fail together, and the gate moves the whole book to T-bills,
not only its four credit and inflation-linked funds. The rebuilt book has not been run, so the loss is measured on a
plain stand-in for its core: the five sleeves at equal risk.

- Stocks SPY, IWM, EFA, EEM, EWJ; Treasuries SHY, IEF, TLT; inflation TIP; credit LQD, HYG, EMB; commodities GLD, SLV,
  USO, DBA, GSG. CPER is left out (it starts in 2011 and has known bad prints). An ETF enters after 63 sessions.
- At the close of session $t$, each ETF is weighted by one over its volatility of the last 63 sessions, each sleeve is
  scaled to the same volatility, and the whole is scaled to 10% a year on the last 63 sessions. Returns are over cash.
- No trend gate, no caps and no trading costs: it is a yardstick, not a strategy. The recorded books enter in §5.9.

Intuition: at 10% a year an ordinary ten-session move is 2%. The mix puts every loss on that scale, so a loss in 2017 and
one in 2009 can be compared.

### 5.2 Squeeze day: two definitions, one pick

**D1 (the pick).** Session $t$ is a squeeze day if, over the ten sessions after it, all four hold:
1. the mix, sized at $t$ and held, loses at least 4%;
2. at least four of its five sleeves lose;
3. the broad dollar rises by at least one ordinary ten-session move;
4. the Baa corporate spread over Treasuries widens by at least one ordinary ten-session move.

An ordinary ten-session move is the standard deviation of the last 252 daily changes (at least 126) times $\sqrt{10}$. The
label reads the dollar and the spread on the days they describe; on a session without a Fed value the last one stands.

**D2 (the lead's proposal).** SPY, IEF, GLD and the average of LQD, HYG and EMB all earn less than cash over the next
ten sessions, and the broad dollar rises.

**Why D1.** A definition must not be met by ordinary bad luck. I simulated calm markets (independent days, ordinary
correlations, fat tails, no squeeze anywhere) and counted:

| definition (`chance.py`, no market data) | episodes by chance in 14 years | in 3.75 years |
|---|---|---|
| D2 as proposed, no size | 51 | 14 |
| D1 with a 3% loss and only the signs of the dollar and the spread | 28 | 7.5 |
| D1 with a 5% loss and only the signs | 8 | 2.1 |
| **D1 as written** | **4.6** (80% range 2 to 7) | **1.3** (0 to 3) |

- D2 would mostly count coincidences, and no gate can foresee a coincidence.
- D1 measures the loss the owner wants to avoid: 4% is two ordinary fortnights, and 40% of the 10% the owner accepts as
  the deepest fall.
- It lets one sleeve hold. In autumn 2008 Treasuries still rose in some weeks while the other four fell.
- Condition 4 separates a need for cash from a plain rise in yields, where the spread hardly moves (§7).

Both definitions are counted and printed. The pick does not change whatever the counts show.

**Older label, 1993-07 to 2007-11.** Same four conditions on four sleeves, at least three losing: stocks (S&P 500
futures), Treasuries (5-, 10- and 30-year futures), credit (a 20-year par bond priced from the Baa yield, BAA10Y plus
DGS10), commodities (gold, copper, crude oil futures); the dollar is the dollar-index future. Futures are the signed-off
pysystemtrade chains. Only the count is printed.

**No series in this EDA is read before January 1993.** The years 1970 to 1992 are reserved for the base book's own run
(goal G127).

### 5.3 Squeeze

Squeeze days at most 21 sessions apart are one squeeze. Its **fall** runs from the close of the first squeeze day to the
lowest value of the mix bought on that day and held until ten sessions after the last squeeze day.

### 5.4 Five signs

Each indicator is written so that a higher number means more stress, and uses only what is visible at the close of $t$:
ETF bars to $t$, FRED values to $t-1$. Changes are over ten sessions, the horizon of the label.

| sign | indicator | how it is built |
|---|---|---|
| 1 protection | VIX curve | VIXCLS over VXVCLS |
| 2 dollars and cash | broad dollar | log change of DTWEXBGS |
| | bills | change of the fed funds rate minus the three-month bill rate (DFF − DTB3) |
| 3 credit | Baa spread | change of BAA10Y |
| | credit funds | minus the mean excess return of LQD, HYG, EMB over IEF times 8.5, 4 and 7 over 7.5 |
| 4 the funds' own liquidity (LQD, HYG, EMB, TIP) | price impact | ten-session mean of absolute return over dollar volume (Amihud 2002), over its median of the 63 sessions before |
| | range-based spread | ten-session mean of the high-low spread estimate (Corwin and Schultz 2012, negative values set to zero), minus its mean of the 63 sessions before |
| | volume | ten-session mean of dollar volume over its median of the 63 sessions before |
| 5 safe assets fail too | breadth | share of the 17 ETFs that lost against cash |
| | failed hedges | on the S&P 500's down days of the last 21 sessions: minus the mean excess return of IEF and GLD, each in units of its own 63-session volatility |
| | TIPS | change of the 10-year real yield minus change of the 10-year breakeven (DFII10, T10YIE) |

- **Indicator to reading.** Each indicator becomes its percentile among all its own earlier values since January 1993 (at
  least 126): 0.9 means higher than on nine days out of ten so far. For sign 4 this is done per fund and averaged.
- A sign's reading is the mean of its indicators. The **five-sign average** $S_t$ is the mean of the five readings, from
  the first day all eleven indicators exist (about June 2008). A fund that starts later joins the averages of signs 3, 4
  and 5 once it has the history they need.
- **A missing input.** The rate on weak commercial paper over strong paper is the most direct sign of a shortage of
  dollars, and it is not in the lake. If the lead has it ingested and signed off before step 4, it joins sign 2 as its
  third indicator: ten-session change of the 30-day A2/P2 rate minus the 30-day AA rate (FRED RIFSPPNA2P2D30NB,
  RIFSPPNAAD30NB). Nothing else changes. Without it the five signs run as listed.

Intuition: one thermometer can be high for its own reasons. If the five were unrelated, their average would pass 0.80 on
0.8% of days; with a correlation of 0.3 between them, on 6%; if they were one sign in five costumes, on 20%.

### 5.5 Gates

Each gate moves the whole book to T-bills and back. None of the numbers is searched.

| gate | out | back in |
|---|---|---|
| VIX curve alone (reference, the rule of IDEA-089) | two closes in a row with VIX above VIX3M | five closes in a row below |
| **the owner's pair** | VIX at or above VIX3M, and the dollar's reading at or above 0.80 | the mean of the two readings is below 0.50 |
| **five signs** | $S_t$ at or above 0.80 | $S_t$ below 0.50 |
| **tree model** | its score is above its alarm line (§5.6) | its score is below its own median |

- **Why 0.80 and 0.50.** 0.80 is "in the top fifth"; 0.50 is an ordinary day.
- **Why the buy-back reads the same signs.** In March 2020 five calm VIX closes brought IDEA-089's funds back 5.0%
  better off, when at the worst point it had been 17.1%. Ten of the eleven indicators here look back ten to 21 sessions,
  so they turn soon after the market does. This choice comes from what IDEA-089 showed, not from a search.
- **Older version, for 1993 to 2007.** VIX3M starts in December 2007 and the bond funds in 2007. So sign 1 is
  the VIX over its own 63-session mean, the dollar is the dollar-index future, sign 3 keeps the Baa spread, sign 4 is
  missing, and sign 5 keeps breadth and failed hedges on the futures of §5.2. The five-sign gate then averages four
  readings with the same 0.80 and 0.50. The pair asks for a sign-1 reading of at least 0.90 in place of the inverted
  curve, because the curve is inverted on 10% of days. The tree model has no older version.

### 5.6 The tree model

- **Target:** D1 squeeze day or not, 2008-06 to 2021. **Inputs:** the eleven indicators as percentiles, plus four that
  describe the setting and have no fixed direction: the 13-week change of bank reserves (WRESBAL), the size the mix
  needs to reach 10% (high after a calm spell), the 21-session change of the 10-year yield in ordinary moves, and the
  63-session correlation of SPY and IEF.
- **Model:** gradient-boosted trees (scikit-learn `HistGradientBoostingClassifier`), learning rate 0.05, at least 100
  sessions in a leaf, L2 penalty 1. For the eleven signs a higher input may never lower the score.
- **Weights:** every squeeze weighs the same however many days it has; all other days together weigh as much as all
  squeezes.
- **Validation:** seven blocks of two years (the first from June 2008). Each block is scored by a model trained on the
  other six, without the ten sessions before and the 21 sessions after the block. Depth (1 or 2) and number of trees (50
  or 150) are chosen inside the six by the same scheme on log loss, the simpler one in a tie.
- **Alarm line:** from inner out-of-fold scores of the training blocks: the level passed on the same share of sessions
  on which the five-sign average passes 0.80 there. So both gates have the same alarm budget.
- **Linear partner (DX80, B6):** a logistic regression on the five readings with the same blocks, weights and alarm
  budget. The tree model counts only if this one points the same way.

Intuition: the trees can learn "the dollar matters only when the VIX curve is inverted". The average cannot. The price is
that they must learn it from a handful of squeezes.

### 5.7 Controls of the tree model (stage B, written before the run)

| control | what is done | line |
|---|---|---|
| leaks | every input recomputed with the data cut at 20 random dates must equal the full-history value; no training label may reach into a scored block | exact |
| noise inputs | 100 worlds: inputs replaced by random series with the same persistence | mean out-of-fold AUC 0.45 to 0.55 |
| moved labels | 100 worlds: the squeezes moved to other dates by one random circular shift, real inputs | mean AUC 0.45 to 0.55; catches more than luck at the 10% level in at most 15 worlds |
| planted squeezes | 100 worlds: as many made-up squeezes as the real ones; 60% begin on a day when the VIX curve reads at least 0.90 and the dollar at least 0.80, the rest anywhere | catches more than luck at the 10% level in at least 50 worlds |

- A failed control stops the tree model, and P7-3 is not run. No retuning.
- The in-sample AUC on the same noise is printed beside each, to show how well trees can fit nothing.
- DX87's random-price reference flips the sign of returns. A VIX curve, a spread or a volume has no sign to flip, so the
  moved labels take its place. I flag this departure to the lead.

### 5.8 Score on the label

- **In time:** the gate is out at a close inside the fall with at least half of the fall still ahead.
- Every alarm is *in time*, *late* (inside a fall, less than half ahead) or *false*.
- Reported for each gate: squeezes caught in time, false alarms a year, sessions from the alarm to the low.
- **Luck:** the out state is shifted in a circle against the squeezes, 2,000 random shifts of at least 63 sessions. This
  keeps the number and length of the alarms and breaks only their timing.

### 5.9 Score on the book

- **Books:** the mix; the plain core, the recorded book nearest to the rebuilt one (the ungated arm of the recorded test
  `cond_thresh_disp_gate_track_a_rp`, saved weights from 2004); the recorded trend book (`rp_trend_book_v1`, run
  `d8cba4eb`).
- **Payoff of an alarm:** minus the compounded return over cash of the book from the next open after the alarm to the
  next open after the buy-back, less the cost of the round trip.
- **Premium and payout.** *Premium* = the yearly result of stepping out, after 3x cost, outside the two known squeezes.
  *Payout* = the mean gain in the two. **Break-even** = payout over premium: how many years apart squeezes may be before
  the gate costs more than it saves. The seen years had two in 14.

### 5.10 Timing, cost, dates

- **Timing:** decided at the close of $t$, traded at the next open.
- **Cost:** two one-way trades in every ETF held: the measured cost of screen rule set 3 with its 2 bp floor at 1x, three
  times that as the cost under stress.
- **The dollar index.** The Fed publishes each week's daily values on the following Monday at 16:15 New York time. The
  lake dates them one day after the session. The index is an average of exchange rates that trade all day, with
  published weights, so a live gate would compute it. `dollar_as_traded` measures what that assumption is worth.
- **Dates.** Label days need ten later sessions inside their window: 2008-01-02 to 2021-12-31, and 2022-01-03 to
  2025-09-30 for the count. Looks: from the first day of $S_t$ to 2021-12-31.

## 6. Power, the final run and the recommendation (written before any count)

**The final run, if there is one:** one gate, fixed in this plan, read once on years nobody has looked at. It passes if
the squeezes caught in time have a chance of at most 0.067/4 under random dates (three looks and the run itself), and the
mean payoff after 3x cost is above zero.

**Prior.** The gate catches **40%** of squeezes in time, range 20% to 60% (a Beta distribution with mean 0.40 and
standard deviation 0.12). Random dates catch about 15%: two alarms a year of about 12 sessions each, and about six
sessions in which an alarm would still be in time. It is my judgment from these numbers:
- in five of the book's ten worst stretches since 2008 the VIX curve inverted before the fall or within seven sessions
  of its start, and the dollar rose in all five; the other five came from rising yields;
- five signs that must agree come later than one;
- from what is generally known, the falls of 2022 and 2023 came mostly from rising yields, with few panics.

**Pass probability** (binomial, 15% by luck):

| squeezes in the unseen years | caught in time, needed | true rate 20% | 40% | 60% | averaged over the prior |
|---|---|---|---|---|---|
| 2 | cannot pass | 0 | 0 | 0 | 0 |
| **3** | 3 | 0.01 | **0.06** | 0.22 | **0.08** |
| 4 | 3 | 0.03 | 0.18 | 0.48 | 0.21 |
| 5 | 4 | 0.01 | 0.09 | 0.34 | 0.12 |
| 6 | 4 | 0.02 | 0.18 | 0.54 | 0.22 |
| 8 | 5 | 0.01 | 0.17 | 0.59 | 0.22 |
| 10 | 5 | 0.03 | 0.37 | 0.83 | 0.39 |
| 15 | 7 | 0.02 | 0.39 | 0.91 | 0.41 |
| 20 | 8 | 0.03 | 0.58 | 0.98 | 0.55 |

The numbers jump because squeezes come in whole numbers. Intuition: with three squeezes, only three out of three is
better than luck, and a gate that is right 40% of the time does that once in 16 tries.

**So 2022 to 2025 alone is expected to stay under the line of 0.10** (DX130). I expect one to four squeezes there, of
which calm markets would give 1.3, and 5 to 12 in 2008 to 2021. The standing crisis-month test is no way out: these 45
months hold four or five crisis months, which gives 0.04 to 0.05 at a standardised effect of 0.3.

**What could raise it: the years 1993 to 2007.** The VIX, the Baa spread and the futures all reach back that far. I know
of no work here that looked for squeezes in them, and neither the definition nor the gates were formed on them. If the
older version agrees with the full one (`older_years_usable`), the final run can read 1993 to 2007 together with 2022 to
2025. That changes the rule that only 2022 to 2025 is the holdout, so the lead decides.

**Measured read** (`power_measured`): the same formula with the counts from the data and the luck rate from the shifts,
for the unseen years alone and with the older years. Averaged over the prior.

**Recommendation rule, fixed now.**
- *Best gate:* start from the owner's pair. The five signs replace it if they catch at least as many squeezes in time
  with at least a quarter fewer false alarms a year, or more squeezes with no more false alarms. The tree model replaces
  the winner by the same rule, out of fold, if its controls passed and its linear partner agrees.
1. `close` if every gate is *refuted*, or if one squeeze in ten years would not pay the best gate's premium (break-even
   under ten years).
2. `spec` if the best gate *holds* and the pass probability of the final run is at least 0.10.
3. `conditioner` otherwise: a warning light with its record beside it, no trial and no automatic trade.

## 7. What was known before this plan (prior looks)

- **March 2020, day by day** (the lead's notes): the recorded book lost 7.3% from 9 to 18 March and regained 5.0% by 31
  March. Dollar index 116.7 to 124.2, Baa spread 2.55 to 3.81, real yield −0.57 to 0.55, breakeven 1.31 to 0.63. The VIX
  curve had been inverted since 24 February.
- **Autumn 2008:** TIP −11.4% and LQD −12.0% from 15 September to 31 October, the recorded book −1.0% because its trend
  gate was already out. Dollar index 91.5 to 99.8, Baa spread 3.43 to 5.53.
- **The other worst stretches of the recorded book** (goal G114), from the start to the end of each fall. The Baa spread
  moved +0.05 points in May and June 2013, −0.09 in November 2010, −0.08 in September 2019 and −0.25 in October and
  November 2024, against +0.24 in August 2015, +0.19 in October 2018 and +0.08 in January 2022. The dollar rose in ten of
  the eleven. Condition 4 was written with this table in view, and two of its rows lie in the unseen years.
- **Counts by the lead:** 33 five-session windows since 2005 in which SPY, TLT and GLD each lost over 2%, clustered in
  October 2008, June 2013, March 2020 and four times in 2022. On the book's worst 5% of days 77% of six assets fall,
  against 45% on other days.
- **IDEA-089, read in full (same researcher):** 41 alarms of the VIX curve, 34 of them to 2021, with their dates and
  payoffs; 18 came after the VIX had peaked; none in the bank run of March 2023.
- **IDEA-092 (real-yield gate):** ledger rows 55 and 56 ($t$ 3.78 on the 10-year Treasury 1963 to 2002, −1.98 on the plain
  core's bond funds to 2021).
- **Recorded neighbours, all FAIL:** ledger rows 5 and 6 (VIX-curve and volatility gates on an equity book), 9 and 16
  (gates on the stock-bond correlation and on trigger dispersion), 18 (reserve drain, $t$ 2.30 before counting trials)
  and 20 (dollar trend).
- **Generally known about the unseen years:** 2022 was led by rising yields with a strong dollar; bonds rallied in the
  bank run of March 2023 and in August 2024; the dollar fell in April 2025.
- **Not known to me:** any value of the readings of §5.4, any alarm of the pair, the five signs or the trees, any count
  of §5.2, and anything about squeezes from 1993 to 2007 beyond the named events of that time.

## 8. Not in this EDA

- **A return curve of any gate.** The page shows the recorded books, the 60/40 and SPY. A gated curve comes only with a
  recorded test.
- **Any other threshold, horizon or buy-back rule**, and a second try at IDEA-089's rule.
- **Being short, or holding VIX futures or puts, while the gate is out.** Other instruments, other cards.
- **Indicators whose data are missing:** fund flows (ETF Global), the funds' discounts to net asset value, corporate
  option-adjusted spreads before November 2023, repo rates against the policy rate, and Cboe's own indices (downloaded,
  not signed off). They stand on the card's `blocked by:` line. Adding one later makes a new version and a new look.

# EDA plan — IDEA-120 a market state read at every close, from many assets

*Written 2026-12-28 (goal G317). Committed before any data run. Anything added after the first data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only, nothing after 2025-09-30. A P7 look reads to 2021-12-31 at the latest. No row before 1993 is loaded.*

**In one paragraph.** 60/40 loses most in falls that last weeks. A trend tells such a fall from noise, but only after some days, and a trend read once a month tells it later still. This card reads two trends at every New York close, a fast one and a slow one, first of SPY and IEF alone, then averaged over several assets. Each leg is cut by half per bad reading and bought back when the reading recovers. The question is whether this avoids more of the falls than holding the same smaller amount all the time, and more than holding less whenever prices are noisy.

**What is released by this file: nothing on returns.** First comes one table without returns (section 8, part 3). Looks 1 and 2 wait for a written release, and the reading of IDEA-086's saved book runs together with them under the same release. Look 3 waits for its own.

## 0. What was known when this was written

- **The years are not fresh.** The 37 falls below, IDEA-086's monthly trend gate, IDEA-103's Treasury trend and IDEA-001's correlation state were all read on them. The witnesses and their signs were chosen knowing falls up to 2025.
- **IDEA-086 failed its one recorded test** (+0.49% in a crisis month, $t$ 1.47). It read one blended score at month ends, for the share leg only. Its own EDA read the bond gate and found no timing ($t$ −0.87): evidence against the Treasury half of this card.
- **IDEA-103 read Treasury trend daily** on 60/40 with 12-month and 1-month votes and found no clear gain (Calmar 0.121 against 0.112; 2008 worse, −22.3% against −18.6%).
- **Arithmetic, no signal computed.** It was done with 38 falls (221 points); the last one has its low in January 2022 and is not used here, and the arithmetic was not redone. If the falls were straight lines in even noise, own trends would avoid about 56 points read daily (53.9 of 215.0 without that last fall), about 20 read at month ends. With all witnesses confirming 68, with half the signal 46, with none 23. Being out 15% of days avoids about 33 on a price without any trend. Falls of 6 to 20 sessions give 22 of their 122 points, so this is a tool for falls of a month or more. If shares fall alone, the average hears 0.17 of what SPY alone says. Being out 15% of days costs about 0.75 points a year at a yearly Sharpe ratio of 0.5. Real results should be worse.
- **These falls are no more numerous than noise would give** (66 swings of 3% in 60/40 of all lengths, 2002 to 2025, about 80 expected). If they are noise, the switch saves only its share of days out. This is the weakest point of the card.
- **A switch can win without knowing any direction.** With the same drift every day and noise 1.5 times higher on days with a cut, the switch beats its fixed mix by about 6% in Sharpe ratio (arithmetic). The noise-matched mix in section 4 is there for this.
- **The falls, counted on the 37 of 60/40 (215.0 points):** SPY fell in 37, HYG in 36, GSG in 29, all three together in 29; GSG rose in 8 and HYG in 1, inside the same 8. 8 falls last 6 to 10 sessions; 23 last 6 to 20 (122.0 points), 14 longer (93.0). The four that begin in 2008 hold 39.3. **On the 42 of IEF:** gold fell in 25 and rose in 17, GSG rose in 33. 25 of 42 is little more than a coin would give.

## 1. Economic chain

- **Who:** holders who must sell after a loss. Funds that aim at a fixed volatility hold less when prices swing more. Borrowers must meet lenders. Trend followers sell what has fallen.
- **Pressure:** they sell in steps over days and weeks, because their rules look back over weeks and large positions cannot be sold in a day.
- **Trace:** the same sellers hold shares, credit and commodities, so these lose together. A rise of real rates hits Treasuries and gold together, and dearer commodities feed the inflation behind it.
- **Returns:** the fall that has begun goes on for a while. Leaving early loses less. Its price is false alarms.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `volatility_rules_must_sell` | who | in a fall, a rule that holds 10% divided by volatility (36-session span, no upper limit) has to sell shares | SPY's volatility at the low against the high, 37 falls of 60/40 | higher at the low in at least 30 of 37 | in fewer than 26 | descriptive |
| `selling_takes_weeks` | pressure | that rule sells in steps | same falls: sessions from the high until half of its cut from high to low is made; a fall without a cut counts as 0 | median above 5 | median 5 or less | descriptive |
| `share_witnesses_lose_together` | trace | SPY, HYG and GSG fall together | 37 falls, high to low | **known: all three together in 29 of 37** | all three together in half or fewer | descriptive |
| `treasury_witnesses_agree` | trace | in falls of IEF gold falls and commodities rise | the 42 falls of IEF of the same years, same rule | **known: gold fell in 25 of 42, GSG rose in 33 of 42** | either in half or fewer | descriptive |
| `own_trend_daily` | returns | own trend, read daily, avoids more of the falls than its two mixes | P7-1 | some | section 7, lines 3 to 7 | predictive |
| `many_assets` | returns | the average of the witnesses avoids more than own trend | P7-2 | a little | section 7, step 3 | predictive |
| `own_trend_earlier_years` | returns | the same rule in 1994-02 to 2006-07 | P7-3 | some | section 7, look 3 | predictive |
| `fast_crash` | failure:bear_rebound | in falls of 6 to 10 sessions it sells late and buys back late | part of P7-1 and P7-2: points minus those of the fixed mix, summed over these 8 falls and over the 21 sessions after each low | about nothing avoided, some given up | shown, decides nothing | predictive |
| `sideways` | failure:sideways | without a trend each switch turns bad about once a year | part 3: bad turns a year, per switch | 0.5 to 1.5 a year | above 2 a year: stop (section 7, line 2) | descriptive |
| `commodities_hold` | failure:high_inflation | shares fall while commodities rise (credit rose in one of the same falls), and the average hears too little | part of P7-2: the 8 falls in which GSG rose, steps 2 and 3 side by side | step 3 avoids less than step 2 there | shown, decides nothing | predictive |
| `gold_hides_it` | failure:stock_bond_corr_positive | gold rises with inflation and hides a fall of Treasuries | part of P7-2: the 17 falls of IEF in which GLD rose; first bad session counted from the high, each clock by itself, never turning counts as later | the average turns bad later than IEF's own trend | shown, decides nothing | predictive |

**If a row on who, pressure or trace is refuted, the card stops,** like a failed line of section 7.

## 3. The state, fixed now

**Two hidden things:** the drift of shares and the drift of Treasuries. Both bad at once is a joint fall, as in 2022.

| State | Witnesses | Why |
|---|---|---|
| Shares | SPY +, HYG +, GSG + | forced sellers leave shares, credit and commodities together |
| Treasuries | IEF +, GLD +, GSG − | rising real rates hurt bonds and gold; dearer commodities feed inflation |

The dollar is left out: the broad index exists since 2019 with a rebuilt history, comes out weekly, and moved against Treasuries, not with shares, from 2022. The older index is reserved (RES-003).

**Data.** `yfinance/bars/etf_us/1d`: `open`, `close`, `tr_index`. Sessions are those of SPY. If a witness lacks a price on a session after its first one, the program stops and names it. Bill rate: DTB3, the last value dated strictly before the session, divided by 100 and by 252.

**Step A, each asset in units of its own noise:**

$$y_{i,t} = \frac{r_{i,t} - c_t}{\sigma_{i,t-1}}$$

$r$ is the day's return of `tr_index`, $c$ the bill rate for a day. $\sigma$ is the exponentially weighted standard deviation of $r$ with a span of 36 sessions, in pandas `ewm(span=36, min_periods=36).std()`, taken from the session before. The first reading $y$ of an asset therefore stands on its 37th return.

**Step B, two clocks.** For half-life $H$ = 15 (fast) and 87 (slow):

$$k = 1 - 2^{-1/H}, \qquad m_{i,t} = (1-k)\, m_{i,t-1} + k\, y_{i,t}, \qquad m_i = 0 \text{ before the first reading}$$

**Step C, the state,** with signs $s_i$ and $n$ witnesses:

$$a_t = \frac1n \sum_i s_i m_{i,t}, \qquad Z_t = \frac{a_t}{\sqrt{\frac{k}{2-k} \cdot \frac{1}{n^2} \sum_{i,j} s_i s_j \rho_{ij}}}$$

- $\rho_{ij}$ is the plain correlation of $y_i$ and $y_j$ over the 250 sessions that end the session before $t$. At least 120 common readings; $\rho_{ii} = 1$.
- An asset is a witness from the session after its 120th reading. Before that it is left out and $n$ is smaller. First session with a vote: IEF 2003-03-14, GLD 2005-07-06, GSG 2007-03-08, HYG 2007-11-21. Two of the 37 falls begin before HYG joins.
- Own trend is the same formula with $n = 1$: $Z_t = m_t / \sqrt{k/(2-k)}$.

**Step D, the switch.** It turns bad when $Z_t \le -c$ and good again when $Z_t \ge 0$; $c$ is 1.79 for the fast clock and 0.60 for the slow one. Four switches: shares fast and slow, Treasuries fast and slow. Every switch, own trend too, starts good on the session after its leg's own asset (SPY, IEF, or the par bond) has its 120th reading, reads that session's $Z$, and runs on into each period.

**This is a Kalman filter in its simplest form.** With one hidden drift, and every witness trusted and correlated equally, the filter is the plain average. Unequal trust is not built. It adds almost nothing if every witness confirms in full (calculated evidence 1.56 against 1.54 for shares, 2.89 against 2.68 for Treasuries). If they confirm at half strength it would add more (1.08 against 0.68 for shares; at a quarter 1.36 against 0.38), but only by betting against HYG, and that is why it is left out. It returns only on a new list of witnesses with at least 1.5 times the evidence at full strength; then its weights are printed first and tested on a crash in which Treasuries rise.

| Choice | Value | Fixed by |
|---|---|---|
| Half-lives | 15, 87 sessions | same average age as a 2-month and a 12-month trend (21 and 125 sessions) |
| $c$ | 1.79, 0.60 | calculated: one false alarm a year per switch if there is no trend |
| Volatility memory | 36-session span | the signal library's habit |
| Correlation window | 250, at least 120 | about a year |
| Witnesses, signs | table above | economics, but chosen knowing the falls |
| Equal trust, exit at zero, half the money per clock | yes | the plainest rules |
| Sold leg into bills, limit 1.5 | yes | section 4; the account's rule |

Nothing is fitted to returns.

## 4. From state to holdings, fixed now

**Target.** $L$ is 10% divided by the volatility of plain 60/40 (daily returns of 60% SPY and 40% IEF set back every day, standard deviation of the last 252 sessions times $\sqrt{252}$), read at each month's last close (month ends by the exchange calendar), at most 1.5, held for the next month. 1.5 limits $L$ only. Target of SPY: $0.6\,L\,f_S$; of IEF: $0.4\,L\,f_T$. $f$ is 1 with both switches of the leg good, 0.5 with one bad, 0 with both bad. All steps use the same $L$, and a cut leg is not scaled back up.

**Why bills.** Moving shares into Treasuries would be a second bet, in years when bonds rose. That version is shown beside and decides nothing.

**Trading.** Decide at the close of $t$, trade at the open of $t+1$, mark every day at the close. Buy only.
- The open is put on the total-return scale: `open` × `tr_index` / `close`.
- When $L$ is read, every leg of every book trades to its target in full, with the new $L$.
- In between, a leg whose $f$ changed at the close trades to its target in full.
- Any other leg trades to its target in full if its weight at the close is more than 12.5 points of the book away from the target, otherwise not at all. This is checked at every close.
- A target of $x$ means $x$ of the book's value at the open, before cost.
- Cost: 2 basis points of the traded value. Shown at two and three times as well. Rule set 4 trades only to the band's edge; a later recorded test must settle this difference.
- Cash earns the bill rate for the session; a loan costs the bill rate plus 1.5% a year. Both on the amount held at the close before.
- Every book is in cash at the last close before the period and buys at the first open (look 3: at the first close), cost included.

**The books.**

| Step | Book |
|---|---|
| 1 | 60/40 held all the time: $f_S = f_T = 1$ |
| 2 | own trend, fast and slow, daily |
| 2m | the daily switches as they stand at each month's last close, held for the month |
| 3 | average of the witnesses, daily |
| fixed mix | for each of 2, 2m and 3: $f_S$ and $f_T$ held all the time at the plain mean of the step's $f$ at the period's closes |
| noise-matched mix | for each of 2, 2m and 3, each leg has two fixed targets: the plain mean of the step's $f$ over the period's noisy closes, and over its calm closes. Noisy: the asset's own 36-session $\sigma$ at the close is above its median of the last 250 sessions, that close included (at least 120) |

The fixed mix takes out "just holding less", the noise-matched mix "just holding less on noisy days". A change between its two targets trades like a turned switch. Trading, cost and scaling are those of the steps. Their averages are known only afterwards; they are yardsticks, no books to hold and no tries. The average held weights of every book are printed side by side.

**At 10% volatility.** For ratios, falls of the whole book and betas: scaled return = bills + $k$ (return − bills), one $k$ per book and period, so that the return above bills has 10% volatility over that period. If $k L$ is ever above 1.5, it is said.

## 5. What "caught" means, fixed now

The 37 falls of 60/40 (215.0 points) are in [falls.csv](falls.csv) with the 42 of IEF. Closes only: a fall runs from a high to the lowest close before a 3% rise, at least 3% deep at 10% volatility, longer than five sessions, beginning in 2006-08 or later and with its low on or before 2021-12-31. 60/40 is set back at month ends there, and the constant that gives it 10% volatility rests on the returns of 2002-08 to 2025-09; one number of the later years is therefore in the ruler, none in the state.

**Falls for look 3:** the same walk on 60% SPY and 40% par bond set back at month ends, with the constant from 1994-02 to 2006-07 only and the low inside that window. Both programs make the list, and it is committed before look 3.

| Word | Meaning |
|---|---|
| Year | 252 sessions |
| Sharpe ratio | mean over standard deviation (n − 1) of the daily return less bills, times $\sqrt{252}$ |
| Deepest fall | largest drawdown of the scaled book over the whole period, closes |
| Out | $f_S \le 0.5$ |
| A trade | one leg filled at one open, month-end and band trades too; a leg with nothing to trade does not count |

- **Points of a book in a fall:** the sum of its daily returns from the session after the high to the low, on the common size $L$, before $k$.
- **Points avoided:** points of the book minus points of step 1. **Share avoided:** the sum over the 37 falls, divided by what step 1 lost in them.
- **Share still ahead:** (value of step 1 at our trade − value at the low) / (value at the high − value at the low), at the open of our trade.
- **Caught:** at least half the shares sold with at least half the fall ahead. Few are expected. The arithmetic counted something else, falls with half the loss avoided: one of 38 by own trend, three if all witnesses confirm.
- **Already out** at the high: listed apart.
- **All days:** points avoided in falls plus points won or lost on all other days must equal the gap between the two books to $10^{-10}$. Costs are inside the daily returns and are also shown alone.

## 6. P7 predictive looks (counted; at most 3)

- P7-1: does 60/40 with each leg cut on its own fast and slow trend, read daily, avoid more of the falls than its fixed mix, 2006-08 to 2021-12, horizon 1 sessions, time_series
- P7-2: does the average of several assets avoid more than own trend, same years, horizon 1 sessions, time_series
- P7-3: does P7-1 hold in 1994-02 to 2006-07, horizon 1 sessions, time_series

**What the ledger gets.** Statistic: the mean of the daily gap between the step (P7-2: step 3) and its own fixed mix, both at 10% volatility. If the tool asks for a score and a return: $0.6 f_S + 0.4 f_T$ on the next session's return of 60/40, close to close. The lines of section 7 decide, not this p-value.

P7-1 and P7-2 run together, once. P7-2 cannot rescue a failed P7-1. P7-3 runs only if P7-1 is not stopped: SPY and a 10-year par bond from DGS10 (`par_bond_return` of `base_book_1970_1992/book.py`, with the actual days between sessions), both legs filled at the next close because the bond has no open. DGS10 is read by its own date; on the 28 SPY sessions without a value the last yield is kept, the bond earns its carry and SPY's return stays. This is no look-ahead: the Treasury publishes the yield of day $t$ that evening, and the trade is at the close of $t+1$. It holds the long fall of 2000 to 2002, and it is not blind: IDEA-103 read its Treasury half. Before it runs, the par bond is compared with IEF day by day where both exist; shown, decides nothing.

**2022-01 to 2025-09 is spent** by IDEA-095 and IDEA-086 and is not opened by any look. **No year confirms.** Only days after 2025-09-30 are fresh, and they stay closed. RES-001 to RES-004 stay closed.

**Count of tries: at least 16.** Three looks at three pairs of speeds (9), the version into Treasuries in looks 1 and 2 (2), one look and one test of IDEA-086, three looks of IDEA-103. The family's ledger count is used if larger. IDEA-103's 28 sandbox versions are named beside it. The reading of IDEA-086's saved book (section 8) is disclosed and is no try.

**The looks print numbers and the table of falls.** A growth curve waits for a recorded test.

## 7. The lines, fixed now

**Before any look, stop if**
1. a known answer of section 9 fails, or two separately written programs differ: the same switch days, daily returns within $10^{-8}$, points within 0.01. Anything larger stops the run until it is explained;
2. any of the eight switches (four of step 2, four of step 3) turns bad more than twice a year on average, 2006-08 to 2021-12. $c$ is not moved. A noisy switch of step 2 stops the card, one of step 3 stops step 3 only.

**Look 1 is a no if any of these fails** (step 2, after costs):

3. it avoids more points in the falls than its fixed mix, and more than its noise-matched mix;
4. its Sharpe ratio is above its fixed mix's, not below its noise-matched mix's and not below step 2m's;
5. its deepest fall is not deeper than its fixed mix's;
6. lines 3 and 4 still hold without its best single fall. That is the fall in which it gained most against its own fixed mix, in the points of section 5; its sessions are taken out of all books. The averages of the mixes are not taken again, which leans slightly against the step;
7. the Sharpe gap to the fixed mix, each pair of speeds against its own, keeps its sign at half-lives 10 and 63 ($c$ 2.00, 0.80) and at 21 and 126 ($c$ 1.58, 0.42).

If only the noise-matched mix is missed, the finding is "holding less on noisy days is enough". A no stops the card, many-asset part included, with a failure review. No new speeds, no new witnesses.

**Step 3 replaces step 2 only if** their switches differ on at least one session in at least 15 of the falls, step 3 avoids more in at least two thirds of those, it is out no more (the average over all sessions of $1 - (0.6 f_S + 0.4 f_T)$ is not larger), its Sharpe ratio and deepest fall are no worse, and it passes lines 3 to 7 itself, against its own two mixes and the same 2m. Otherwise own trend stays.

**If step 2 is a no and step 3 would pass lines 3 to 7 by itself, the card still stops.** It is reported as a hint. HYG, GSG and GLD have no earlier years, so only days after 2025-09-30 could test it.

**Look 3 is a no if** any one of lines 3 to 6 fails there. The card stops.

**After look 3:** $t$ of the daily gap between the step that stands at the end and its fixed mix, both at 10% volatility, both periods together, with Newey-West errors over 21 sessions. Before 2006-08 step 3 is taken as step 2, and the spec then says that the many-asset part has no second period. At 1.65 or more a spec is written. 1.65 is not corrected for the 16 tries; the best of 16 unrelated empty tries shows about 1.77. Below, the result is "not shown", which is not "does not work", and nothing enters a book. A place in the book is the owner's word.

**Luck.** For two books correlated at 0.9, luck alone moves the Sharpe gap by about 0.11 over 15.4 years. A pass is a description, not a proof.

**In every results table** step 1 at 10% volatility stands beside.

**Shown and deciding nothing:** Calmar ratio, worst months, beta to the S&P 500 itself and to the S&P at 10% volatility, the three worst stretches, cost at two and three times, cut shares into Treasuries.

## 8. Order of work

**Part 2, two programs** for steps 2 and 3, the second by somebody who sees only this plan.

**Part 3, one table,** 2006-08 to 2021-12: bad turns a year and share of days bad for each of the eight switches; sessions on which $f_S$ or $f_T$ of steps 2 and 3 differ; trades a year of books 2, 2m and 3. No fall dates and no returns beside it. Lines 1 and 2 are read. Then stop.

**Standard panels**
- **P1 signal and input audit:** required, with part 3. First and last session of each input, missing sessions, repeated prices, daily returns beyond 8 of their own $\sigma$, one $Z$ rebuilt by hand.
- The two open checks on who and pressure run with the looks, not with part 3.
- **P4 events, regimes and change over time:** required, with the looks. Share of days bad by calendar year and by regime: `bear_rebound`, `high_inflation`, `stock_bond_corr_positive`, loaded with start 1993-01-01 (the loader's own start of 1990 lies in RES-001).
- **P8 redundancy:** required, with the looks. State against state: $f_S$ of steps 2 and 3 with IDEA-086's saved gate, on the same sessions: share of sessions on which both or neither are cut.
- **P2 linear relation:** not used, a switch has no slope.
- **P3 tails:** not used, the falls are the tail.
- **P5 multi-asset rotation:** not used, no asset is ranked against another.
- **P6 futures curve:** not used, no futures.

**Where IDEA-086's lead comes from.** Its saved book (recorded run `b536673e126e`, no new run) is held against the same 37 falls, together with looks 1 and 2 and not before.
- Two books: the saved positions marked at the close, in the series the repo keeps for that; and the fixed mix from its own average saved weights, marked the same way. Points on the saved weights, before any constant; only ratios at 10% volatility, 2006-08 to 2021-12.
- For each fall: points of both, points avoided, when SPY's weight went below half its full weight and when it came back above. The sum over all falls, and without those that begin in 2008.
- It changes nothing in this plan, whatever it shows.

## 9. Known answers, to become tests before any data is read

1. **Step B.** $H$ = 15, readings 1, 0, 0: $m$ = 0.045158, 0.043119, 0.041172.
2. **One witness.** $H$ = 15, $m$ = −0.30: the unit is 0.151989, $Z$ = −1.9738, bad. $H$ = 87: the unit is 0.063116.
3. **Shares, three witnesses.** $H$ = 15, all $m$ = −0.30, correlations 0.68 (SPY, HYG), 0.41 (SPY, GSG), 0.34 (HYG, GSG): $Z$ = −2.4461.
4. **Treasuries with a sign.** $H$ = 15, $m$ of IEF −0.2, GLD −0.1, GSG +0.3, correlations 0.23 (IEF, GLD), −0.21 (IEF, GSG), 0.26 (GLD, GSG): $a$ = −0.2, $Z$ = −2.1536.
5. **Switch.** $c$ = 1.79, $Z$ = −1.5, −1.8, −0.5, 0.0, −1.0: good, bad, bad, good, good.
6. **Target.** $L$ = 1.2, shares fast bad and slow good, Treasuries both good: SPY 0.36, IEF 0.48, bills 0.16.
7. **One trade.** SPY is 0.60 of the book at the close at 100, the rest in cash without interest. A switch sets the target to 0.30. Open 98, close 99, cost 2 basis points: 0.29514 of the book at the open, before cost, is sold, and the book ends the day at 0.990966.
8. **Band.** Target 0.45, no switch turned: a weight of 0.57 is left alone, a weight of 0.58 trades to 0.45.
9. **One asset** in step C gives step B divided by its unit, exactly.
10. **Kalman.** One hidden drift, three witnesses with equal loadings and equal noise, all correlated at 0.4767: the drift is a random walk, and the filter's settled weights are equal and sum to $k$, for both half-lives, when the drift's variance per session is $v k^2/(1-k)$ and $v$ is the noise variance of the average.
11. **No look-ahead.** Cutting all sessions after a day changes no $Z$, switch or target up to that day.
12. **No early row.** The loader refuses a start before 1993-01-01 and an end after 2025-09-30.

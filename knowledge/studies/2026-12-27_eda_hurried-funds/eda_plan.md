# EDA plan: IDEA-117, do hurried funds pay commodity hedgers?

*Written 2026-12-27 (goal G304), before any position change, price or picture was computed for this card. Repaired the same day after a second
person attacked it (section 9), still before any data run. Commit and push this file **before** any data is run (DX42). Nothing in it changes
after the first run, except a release line in section 8, which only the research lead writes on the owner's word. Whatever is added after a run
goes into `eda.md`, marked post hoc.*
*Data: lake only, plus the public release dates of the reports. Positions are read to 2025-09-30. Everything made from a price, the VIX included,
stops at 2021-12-31. No price move after a report could be used is read, in any form.*

## 1. Economic chain

- **Who:** funds that follow a price rule or a risk limit. When the price or the limit tells them to, they must change a position
  this week. They pay. On the other side stand producers and merchants, who did not need the trade that week. They are paid.
- **Pressure:** the funds want more contracts than anyone offers at the old price. The price has to move their way until producers
  and merchants are tempted.
- **Trace:** in the weekly trader report, a large change in the funds' net position, an equal and opposite change mostly at the
  producers, and a price that moved with the funds in the same week. After that the funds stop.
- **Returns:** part of the price move is given back over the next one to two weeks. Whoever stands with the producers earns it.
  **This study does not look at that.** It asks only whether the first three links hold, whether the data suffice, and whether the
  published payment could cover a round trip.

**When it fails** (the six conditions of the card, each with a row in section 4): the funds traded on real news; the market is
violent and the move runs on; the pay-back is over before the report is public; more money supplies the other side since 2021; the
position change is only last week's price move; the payment exists only beside a heavy slow lean, which is IDEA-061's question.

## 2. What was known before this plan was written

A line drawn after seeing the answer proves nothing. So this is the full list of what we already knew.

- **Who takes the other side, from IDEA-061's exploration** (positions 2006 to 2025, same 20 markets). The funds' weekly change *was* computed there, against the producers'.
  Median correlation -0.76; by class: energy -0.49, metals -0.71, grains -0.87, livestock -0.76. Producers against swap dealers: -0.14. Funds and swap dealers
  together take a median 94% of the producers' weekly changes, in Brent less than half. Producers are net short in 19 of 20 markets. So `who_takes_the_other_side`
  is a **confirmation**. New in it: only clear weeks, funds apart from swap dealers, buying apart from selling, before and after 2018. Energy is where it may fail.
- **The slow lean, same source.** The weekly lean's own correlation with itself 52 weeks later is 0.20 (median market). The order within class of the yearly lean correlates
  0.71 with the order a year later (0.85 across all markets). Taking off a three-year mean removes most of what is left. So "is it a new order after a year?" has its
  answer already, and is not asked as a test (5.2).
- **The published payment belongs to a neighbour of our trade.** Kang, Rouwenhorst and Tang sort by the old report's *commercials*, who are producers **and** swap dealers together. We
  look at producers alone. In crude oil and natural gas the two are different people: the weekly leans correlate -0.26 and 0.24 (IDEA-061). Their trade buys five and sells five of 26 markets
  ranked all together, equal money. Ours is one pair per class, by funds, equal risk. **0.30% is a borrowed upper figure, before cost, from 1994 to 2014. It is not what we expect to earn.**
  Sorted by speculators, days 5 to 20, their 2013 draft finds 0.35% instead of 0.43%, and 0.10% with halves instead of fifths.
- **Their other numbers:** 0.51% on days 5 to 20 beside a heavy slow lean and -0.07% elsewhere; hedgers went on trading the same way for a week (2.9% of open interest) and hardly in the second (0.3%).
- **Price explains much of what funds do.** Boos and Grob: over 40% of speculators' position changes. This was known when the line of `not_only_last_weeks_price` was set.
- **Release dates, already collected** (`release_dates.csv` in this folder). Of the 626 reports of 2010 to 2021, 56 were not public before the Monday session after, and one is unknown. With the
  rule of section 3, late reports take away 2.8% of all holding days in the 604 reports from 2010-06-08 to 2021. Speaking weeks would have to fall on late reports many times more often than chance
  to change that. So the release calendar is a table here, not a test.
- **Weeks in hand** (inventory of this goal, dates only): 18 of the 20 markets have a report every week since 2006, Brent starts in 2011-10 and lacks 11, oats lack 115. `data_suffice` is therefore partly known.
- **Cost, two guesses from memory, before the line was set.** The author guessed a pair near 0.15%. The reviewer guessed about 0.08% at half a tick as a mean of the classes, grains well above the line at one tick, metals and energy below. Neither
  was computed. The line comes from the draft card ("two round trips inside the payment"), but it was fixed knowing these guesses.
- **What pure noise would give** (arithmetic on a bell curve, no data): with "clear" at 1, four classes would speak in 63 class-weeks a year, in 41 separate episodes; at 1.5, 14 episodes; at 2, 2.
- For this card nobody has computed a clear week, a price move or a cost, as far as the notes of this goal say.

## 3. Definitions, fixed here

**Markets and classes** (20 CME roots, as in IDEA-061). Energy: CL, NG, HO, RB, BZ. Metals: GC, SI, HG, PL, PA. Grains: ZC, ZS, ZW, ZM, ZL, ZO, ZR.
Livestock: LE, HE, GF. A class counts in a week only with at least three usable markets.

**Trader classes** (disaggregated report, futures only): PM producers and merchants, SD swap dealers, MM managed money ("the funds"), OR other
reporters, NR small traders. The five net positions add up to zero. *Limit:* this report first came out in September 2009. Its earlier weeks were sorted into these classes later, and any week can hold a later correction. Until late 2010
the scale below rests partly on those weeks. The slow lean leans on them most, so its rows for 2010 and 2011 are shown apart.

**Weekly change.** With $N^{k}$ the net position of class $k$ in contracts and $OI$ the open interest, for market $i$ and report $w$:

$$x^{k}_{i,w} = \frac{N^{k}_{i,w} - N^{k}_{i,w-1}}{OI_{i,w-1}}$$

It exists only if the two reports are 6 to 8 days apart. *Why divide by last week's open interest:* then it counts contracts that changed hands.
The change of the ratio $N/OI$ also moves when nobody in the class trades and open interest shrinks. That other version is shown beside it (rank correlation
only) and decides nothing.

**Scaled change.** Divided by the usual size of the market's own past changes, this week left out, with at least 46 of the 52 present:

$$z_{i,w} = \frac{x^{MM}_{i,w}}{s_{i,w}}, \qquad s_{i,w} = \sqrt{\frac{1}{52}\sum_{j=1}^{52} \left(x^{MM}_{i,w-j}\right)^{2}}$$

(with missing weeks, the mean is over those present). *Intuition:* $z=2$ says the funds moved twice as much as in a usual week of the past year.
**In usual weeks:** every class's change is also divided by the same $s_{i,w}$, written $\hat x^{k}_{i,w}$. Then a small market with jumpy positions counts no more than a large one.

**Clear** is $z$ at least $+1$ or at most $-1$: more than the market's own usual week. *Why 1:* it is the lowest value that deserves the word "hurry";
1.5 and 2 are shown beside it and decide nothing.

**A class speaks** in a week when it holds at least one market with $z \ge 1$ **and** one with $z \le -1$. Then the **pair** is: buy the market with the
lowest $z$, sell the one with the highest. One pair per class; its two markets are the **legs**. **Episode:** a speaking week whose class did not speak in the week before.

**Which weeks decide.** The rows are decided on the **legs of the pairs that could have been entered** (below), because that is the trade. All clear market-weeks are shown beside them. The one exception is the price row (5.5 says why).
**Each class weighs the same:** a number is computed per class, and the four are averaged. Otherwise grains, with seven markets, would decide. A class with fewer than 20 pairs in a period is named and left out of the mean of that period. Every deciding number is also shown without grains.

**Main version: within classes, funds as the signal.** The paper ranks all 26 markets together and sorts by hedgers. Both other versions (all 20
together; producers' change with the sign turned) are shown in the table of 5.2. They cannot rescue or sink the card.

**Slow lean, as in IDEA-061.** $HP=(PM\ short - PM\ long)/(PM\ short + PM\ long)$; $H_{i,w}$ its mean over the last 52 reports (at least 46).
**Against its own past:**

$$q_{i,w} = \frac{H_{i,w} - \mathrm{mean}(H_{i,w-1},\dots,H_{i,w-156})}{\mathrm{sd}(H_{i,w-1},\dots,H_{i,w-156})}$$

with at least 138 of the 156 values. *Why three years:* it is the longest past that still lets the table begin in 2010. Clear, speaking and episodes as above, with $q$ in place of $z$; the pair buys the highest $q$ (producers short beyond their habit) and sells the lowest.

**First usable session and entry.** Sessions are counted from the positions day (day 0) on **the repo's CME holiday calendar** (`CME_HOLIDAYS`), for all years. $u(w)$ is the first session dated after the day the report was published. The report comes out at 15:30 New York, after these
markets settle, so the same day is too late. Normally Friday is day 3 and Monday is day 4. **Entry is the settle of day $e(w)=\max(u(w),4)$, exit always the settle of day 10.** In a week with a market holiday $u$ can be day 3; the entry waits for day 4, because the paper counts days 1 to 4 apart. A report can be
entered only if $e(w) \le 5$; a later one is not traded, and nothing is moved back. For the 13 weeks whose day rests on a second source, that
Monday is taken as the publication day and the week is marked. The week of 2010-02-09 has no day; it lies before our first week.
A session that the calendar has and the price files lack (for example 2014-06-12, or livestock from 2012-02-03 to 02-13) is a **hole in the files**. It is listed apart and never counted as days lost to the CFTC.

**Weekly price move, same week or earlier only.** $R_{i,w}$ compounds the daily returns of the held contract (`build_continuous`,
`continuous_returns(..., dated="session")`) from the session after the positions day of $w-1$ to the positions day of $w$. If the positions day has no settle, the last settle before it closes the
week. $\rho_{i,w}=R_{i,w}/\sigma_{i,w}$, with $\sigma$ the standard deviation of the 52 weekly returns before $w$ (at least 46). A week with a hole in the sessions of that market is missing.
**Crude in April 2020:** if the held contract has a settle at or below zero inside the week, that week is missing for crude. No price around it is looked at by hand.

**Likeness of two orders,** $L(a,b)$: rank both within class and week, subtract the class mean of the ranks, and take the ordinary correlation over all class-weeks together. 1 is the
same order, 0 none.

**Periods.** First report: 2010-06-08, the first the price files cover. Positions run to 2025-09-30, cut at 2018-01-01. Prices: from the first week with 46 past returns (2011) to 2021-12-31, same cut.
The past needed for scaling reaches back to 2006-06-13 (positions).

**Three answers.** Each row ends *holds*, *refuted* or *undecided*. A row for which section 5 names no undecided zone holds whenever it is not refuted. No row uses statistical power or an expected pass chance as a line (DX165). Ranges are shown by period and by class, never by resampling.

## 4. Implications

Role: **decides** = can stop the look; **condition** = must not fail if the word is to be "worth a return"; **named** = stands beside the word and never changes it.

| check | link | role | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|---|
| `data_suffice` | trace | condition | positions, scale, price move and release day are there together in nearly every week | all inputs, dates and presence only; share of reports of 2012 to 2021 in which a class has at least three complete markets (5.1) | above 0.95; livestock lowest | below 0.80 over the ten years in two or more classes | descriptive |
| `who_takes_the_other_side` | who | decides | in clear weeks producers and merchants take most of what funds trade | positions; share $a_k$ of each class, funds buying and selling, by class, before and from 2018 (5.3) | 0.5 to 0.8 for PM; energy lowest, perhaps below 0.5 | PM share below 0.5 over the whole period | descriptive |
| `hurry_is_over` | trace | decides | the funds have mostly finished when we would hold | positions; continuation $C_h$, $h=1$ to 4; $C_2$ decides (5.4) | $C_1$ clearly positive, $C_2$ about 0.1 | $C_2$ above 0.25 over the whole period | descriptive |
| `can_pay_cost` | returns | decides | the published 0.30% is at least twice the cost of one round trip of the pair | contract facts and price level on the positions day; cost at one tick plus fee (5.7) | near the line; grains above it | cost above 0.30% in 2018 to 2021 | descriptive |
| `not_only_last_weeks_price` | failure:price_only | decides | the position change says something the last five weeks of price do not | positions and prices; share $V$ of the position change explained by price (5.5) | 0.3 to 0.5 | $V$ above 0.8 over the whole period | descriptive |
| `price_moves_with_funds` | pressure | named | the price moved the funds' way in the same week, so there is something to give back | positions and prices; share of pairs in which the market funds bought most rose more than the one they sold most (5.5) | 85% or more | at most 50% | descriptive |
| `funds_keep_adding` | failure:news | named | if the change carried news, funds would still be adding after our exit | positions; share of legs whose changes of weeks 3 and 4 add up to the same direction (5.4) | near 50% | at least 60% | descriptive |
| `hurry_in_violent_weeks` | failure:high_vol | named | the hurry is also over in violent weeks | positions to 2021-12-31, VIX of the positions day above 25; $C_2$ there and elsewhere (5.4) | a little higher when violent | $C_2$ above 0.25 in violent weeks | descriptive |
| `funds_do_not_undo_in_week_1` | failure:over_early | named | funds are not already undoing the trade in the first week | positions; $C_1$ (5.4) | positive, so it almost surely holds | $C_1$ below -0.25 | descriptive |
| `takers_since_2021` | failure:post_2021 | named | producers still take most of it from 2021 on | positions from 2021-01-01; $a_k$ (5.3) | lower than before, above 0.5 | PM share below 0.5 | descriptive |
| `enough_pairs_beside_a_heavy_lean` | failure:slow_lean | named | the part of the trade for which a payment was published happens often enough to be a habit | positions; pairs a year with both legs in the half of the 20 markets where the slow lean is heavier (5.6) | about 16 if the lean did not matter | fewer than 12 a year, four classes together | descriptive |

**Shown as tables, without holds or refuted,** because the answer is known or pure noise would pass any line we could defend: late reports (5.1), how often the fast form speaks and how the slow form behaves (5.2), overlap with what we hold (5.6).
IDEA-061 gets its own closing line (section 6).

## 5. The seven questions, one by one

Each says what is computed, why the line sits there, and what each answer means for the decision. The hand-worked examples are the known answers of DX204: they
become tests in the study's folder, and the tests pass before the first data run.

### 5.1 When could one have known, and do the data suffice? (`data_suffice`, table of late reports)

- **Reads:** `release_dates.csv` with its build script and `release_dates.md`, the source pages (all three in this folder, public CFTC facts; the links to second sources are marked as such); which weeks have positions, scale and price. No price value.
- **`data_suffice`:** a class-week is complete when at least three of its markets have $x$, $z$ and $\rho$ in that week and the report has a publication day. The share is taken per class and year over all reports of 2012 to 2021 (from 2012, because scaling a price needs a year of prices before it).
  **Holds** if every class has at least 0.90 over the ten years and at least 0.80 in every year. **Refuted** if two or more classes are below 0.80 over the ten years. **Undecided** otherwise; the class is named. *Why:* at 0.90 a class misses five weeks a year, about as many as there are late reports. With two classes below 0.80, half the trade is a patchwork.
- **Limits that are certain today and go to the owner whatever the row says.** No softs (coffee, sugar, cocoa, cotton: the files allow no returns). Livestock has only three markets, so one hole silences the class. Oats lack 115 reports. No bid-ask spread is measured for all 20 markets. There is no live source for the futures prices. The first two make the look narrower, the last two block a real trade.
- **Table of late reports:** $u(w)$ and $e(w)$; by year and cause the reports that lose a day or cannot be entered; the list of those weeks. A normal week holds six daily returns, days 5 to 10. With $e=4$ none is lost, with $e=5$ one, a report that cannot be entered loses all six:

$$D = \frac{\sum \ell}{6 n}$$

  over $n$ speaking class-weeks, with $\ell$ the days lost: 0, 1 or 6. The list is the useful part: in those weeks nobody may pretend to have traded.
- **Known answers.** Positions of Tuesday 2019-03-12, published Friday 03-15: $u$ is Monday 03-18, day 4; day 10 is Tuesday 03-26; $\ell=0$. Positions of 2019-04-16, week of Good Friday, published on that Friday 04-19 when the markets were shut: Wednesday (1), Thursday (2), Monday (3), Tuesday (4), so $u$ is Monday, day 3, but the entry is Tuesday 04-23, day 4; $\ell=0$.
  Positions of 2019-11-26, Thanksgiving week, published Monday 12-02: Wednesday (1), Friday (2), Monday (3), Tuesday (4), so $u$ is 12-03, day 4, $\ell=0$, although the Monday could not be used. Positions of 2015-11-10, published Monday 11-16 (second source): $u$ is Tuesday 11-17, day 5, $\ell=1$. Positions of 2013-10-01, published 10-25 after the shutdown: $u$ is 10-28, day 19, $\ell=6$. The five together: $D=7/30=0.23$.
- **Not covered:** 693 normal weeks rest on the CFTC's standing rule, of which 36 were sampled; whether the CFTC later corrected positions is not checked.

### 5.2 How often does the signal speak? (tables, no line)

- **Reads:** CFTC positions only.
- **Fast form,** per class, year and period: markets per week with a clear $z$; speaking class-weeks; **pairs a year that could be entered**; episodes a year; the likeness $L(z_w,z_{w-1})$ of one week's order to the next. All at 1, 1.5 and 2, for all 20 markets together, and
  with producers' change turned round, plus $L$ between the funds' and the producers' order.
- **Beside each number stands what pure noise would give** (41, 14 and 2 episodes a year at 1, 1.5 and 2). *Why no line:* noise alone speaks more than three times as often as any "once a month" line we could defend. "The signal comes often" therefore says nothing about funds being in a hurry. What the table answers is the owner's question: how many trades a year would there be?
- **Slow form,** the same table with $q$, for 2010 and 2011 apart, plus the median length of an episode in weeks and $F$: the share of a class's speaking weeks in which it is the class's most frequent pair (same buy, same sell), averaged over the classes. $F$ and the episodes a year of 2010-06 to 2021 choose the closing line of IDEA-061 (section 6).
- **Known answers.** Open interest 1,000, funds net $+100$; a week later open interest 1,200, net $+160$. Then $x=60/1000=0.06$ (the ratio version would give 0.0333). If all 52 past changes were $+0.03$ or $-0.03$, $z=0.06/0.03=2$. A class with $z=(1.2,-0.3,-1.1)$ speaks: buy the third, sell the first.
  $(1.2, 0.1, 0.9)$ does not. Speaking weeks yes, yes, no, yes are two episodes. With $H=0.50$, past mean 0.40 and past sd 0.05, $q=2$. Orders $(1,2,3)$ and $(1,3,2)$ in one class give $L=0.5$. Four speaking weeks with the pairs (buy A, sell B), (A, B), (A, C), (B, A): $F=2/4=0.5$.

### 5.3 Who takes the other side? (`who_takes_the_other_side`, `takers_since_2021`)

- **Reads:** CFTC positions only. **Computes,** per class over the legs and for each $k$ other than MM, then the mean of the classes:

$$a_k = -\frac{\sum_{i,w} \mathrm{sign}(z_{i,w}) \hat x^{k}_{i,w}}{\sum_{i,w} \left|z_{i,w}\right|}$$

  The four shares add up to 1, which is itself a test. Shown for funds buying and funds selling, per class, before and from 2018, and from 2021; and once more for the old report's hedgers, PM and SD together.
- **Holds** if PM has at least 0.5 over the whole period and in each of four cuts (before 2018, from 2018, funds buying, funds selling). **Refuted** if below 0.5 over the whole period. **Undecided** otherwise. *Why one half:* the card says the
  hedger is paid. Below one half, most of the pay goes to somebody else, and standing with the producers is standing with the smaller part.
- **Meaning:** refuted ends the look, because the named receiver is wrong. A class in which PM has less than half is named; it is not dropped from anything.
- **Limit:** positions add to zero, so this shows who stood on the other side, not who asked for the trade. `price_moves_with_funds` is the check on that.
- **Known answer.** One class, two legs. First: funds $+0.06$, usual week 0.03; PM $-0.04$, SD $-0.01$, OR $-0.01$, NR 0. Second: funds $-0.04$, usual week 0.02; PM $+0.01$, SD $+0.03$, OR 0, NR 0. So $z=2$ and $-2$. $a_{PM}=(0.04/0.03+0.01/0.02)/4=0.4583$, $a_{SD}=(0.01/0.03+0.03/0.02)/4=0.4583$, $a_{OR}=0.0833$, $a_{NR}=0$; sum 1. With a second class at $a_{PM}=0.70$ the mean is 0.579.

### 5.4 Is the hurry over? (`hurry_is_over`; named: `funds_keep_adding`, `hurry_in_violent_weeks`, `funds_do_not_undo_in_week_1`)

- **Reads:** CFTC positions; for violent weeks also the VIX close (FRED `VIXCLS`), and that row stops at 2021-12-31 because the VIX is made from option prices. **Computes,** per class over legs whose next reports follow without a gap, then the mean of the classes:

$$C_h = \frac{\sum_{i,w} \mathrm{sign}(z_{i,w}) x^{MM}_{i,w+h}/s_{i,w}}{\sum_{i,w} \left|z_{i,w}\right|}, \qquad h=1,2,3,4$$

  $h=1$ is days 1 to 5, mostly before we could trade. $h=2$ is days 6 to 10, the days of holding.
- **`hurry_is_over`, the one that decides:** holds if $C_2 \le 0.25$ over the whole period, before 2018 and from 2018; refuted if above 0.25 over the whole period; else undecided. *Why a quarter:* we would be paid for taking a wave that has passed. If a quarter of it
  still arrives while we hold, the pressure is not over. In the paper the hedgers' second week was about a tenth of the first (0.3% against 2.9% of open interest), so the line leaves room for more than twice that.
- **`funds_do_not_undo_in_week_1`:** refuted if $C_1 < -0.25$. It almost surely holds, and it says nothing about prices. **Nobody will know from this look whether the pay-back comes before the report is public.** That sentence goes to the owner in any case.
- **`funds_keep_adding`:** share of legs in which $x_{w+3}+x_{w+4}$ has the sign of $z_w$ (week 2 is left to the deciding row). Holds at 50% or less, refuted at 60% or more, undecided between. *Why:* 50% is a coin; at 60%, in three cases of five funds are still adding after we are out, as they would on real news. A hint, not a proof.
- **`hurry_in_violent_weeks`:** $C_2$ in weeks with VIX above 25; refuted above 0.25. No filter on calm or violent weeks is built from it.
- **Known answer.** The two legs of 5.3. Next week the funds trade $+0.03$ and $-0.02$: $C_1=(0.03/0.03+0.02/0.02)/4=0.5$. The week after $+0.01$ and $+0.02$: $C_2=(0.01/0.03-0.02/0.02)/4=-0.1667$.

### 5.5 Is it only last week's price? (`not_only_last_weeks_price`; named: `price_moves_with_funds`)

- **Reads:** positions and CME settles to 2021-12-31. Same week and the four weeks before, nothing later.
- **Computes** one regression over all complete class-weeks, every variable less its class mean of that week, each class with the same total weight $\omega$:

$$\tilde z_{i,w} = \sum_{l=0}^{4} b_l \tilde\rho_{i,w-l} + \varepsilon_{i,w}, \qquad V = 1-\frac{\sum \omega \varepsilon^{2}}{\sum \omega \tilde z^{2}}$$

- **Holds** if $V \le 0.5$ in the whole period, before 2018 and from 2018. **Refuted** if $V > 0.8$ over the whole period. **Undecided** otherwise. *Why 0.8:* the lead's question is whether price explains "nearly all". Above four fifths the card is weekly price reversal under another name. *Why 0.5:* above it, price says more than everything else together; a later look could still sort on what is left, but only beside the other commodity questions. A result close to the published 40% will hold, and that is no surprise.
- **Why this row uses all weeks and not only the legs:** picking weeks by a large $z$ pushes $V$ up by itself. If price explained 40% of all changes, the same formula on clear weeks alone would show 54% (bell-curve arithmetic). $V$ on the legs is shown beside it, with that warning, and also without grains.
- **Described beside it:** the share of pairs that price alone (buy the lowest $\rho_w$, sell the highest) would also pick. Pure chance picks the same pair in 1 of 6 cases with three markets, 1 of 20 with five, 1 of 42 with seven.
- **`price_moves_with_funds`:** the pair is relative, so the question is too: did the market funds bought most rise more, in units of its own usual week ($\rho$), than the one they sold most? Refuted at 50% of pairs or less, holds at 60% or more, undecided between. It measures the same link as $V$ from the other side: if price explains 40%, at least 88% of pairs agree. So it is named and does not decide.
- **What the papers say:** Kang, Rouwenhorst and Tang find the position effect gets stronger when last week's return is held fixed, but their 0.30% has no such control. Zhang and Urquhart say nothing about one week (their shortest window is a month). Wang and Yu do find weekly reversal before cost: that is the rival.
- **Meaning:** refuted ends the look. Whatever it says, any later return is sorted on $\varepsilon$, not on $z$.
- **Known answers.** Only $l=0$. One class of three, one week: $\tilde z=(1,0,-1)$, $\tilde\rho=(1,1,-2)$. $b=(1+0+2)/(1+1+4)=0.5$; $\varepsilon=(0.5,-0.5,0)$; $V=1-0.5/2=0.75$. The raw order buys the third market, the cleaned order the second. Add a second class with $\tilde z=(1,0,-1)$, $\tilde\rho=(0,1,-1)$: $b=(3+1)/(6+2)=0.5$, squares left 0.5 and 1.5, $V=1-2/4=0.5$. If that second class had the same week twice, equal weights still give 0.5; counting every week alike would give 0.4167. Also: a week's return of 3% with $\sigma=2\%$ is $\rho=1.5$.

### 5.6 Is it something we already hold? (table; named: `enough_pairs_beside_a_heavy_lean`)

- **Reads:** positions; CME settles to 2021-12-31 for carry and momentum.
- **Table, no line:** within-class likeness $L$ of $z$ with $H$, with $q$, with the funds' net position $N^{MM}/OI$ (the quantity behind IDEA-073, not its exact book), with carry (IDEA-067's definition: mean carry of the last 12 month-ends over 252-session volatility, last finished month-end) and with momentum
  (sessions 252 to 21 before the positions day); then the share all five explain together, by the formula of 5.5 with ranks. *Why no line:* the change of a week is seldom the same order as a level, so any line would pass. The table is there to catch a mistake.
- **The real worry** is that the payment exists only beside a heavy slow lean. No count of ours can settle that; only a return could. What can be counted is how many trades that part would give. A market is on the heavy side when its $H$ is above the median of all markets of that week, as in the paper (all markets together, not by class). Pairs a year with both legs, one leg and no leg on the heavy side; and the same with the **old report's commercials** in place of the producers, because the published split is theirs.
- **`enough_pairs_beside_a_heavy_lean`:** refuted below 12 pairs a year with both legs on the heavy side, over the whole period, by the producers' lean. *Why 12:* one trade a month over four classes; below that the part with a published payment is a rare event and not a weekly habit.
- **Sentence for the owner in any case:** about half of the legs sit where the paper found nothing.
- **For the slow form:** the same likenesses with $q$ in place of $z$ (and $q$ left out of the right side), shown only.
- **Known answer.** Four markets with $H=(0.6,0.5,0.2,0.1)$: median 0.35, the first two are heavy. The pair (first, second) has both legs on the heavy side, (first, third) one, (third, fourth) none.

### 5.7 Can it pay the cost? (`can_pay_cost`)

- **Reads:** `contracts.yaml` (multiplier $M_i$, tick value $q_i$ in USD), the settle $P$ on the positions day, the fee estimate of `alpha_research/backtests/native/futures.py` ($f=2.25$ USD a contract a side), the contract calendar. **No return after the report.**
- **Computes,** per unit of money traded, at $m=1$ tick:

$$c_i = \frac{m Q_i + f}{P_i M_i}, \qquad K = 2(\omega_1 c_1 + \omega_2 c_2) + 2(\omega_1 c_1 r_1 + \omega_2 c_2 r_2), \qquad \omega_1+\omega_2=2, \quad \omega \propto 1/\sigma$$

  $Q_i$ is the tick value in USD. The first part is in and out on both legs, equal risk. In the second, $r=1$ if that leg has to change its contract between entry and day 10, which costs two more trades. The contract's change day is taken from the **contract calendar only** (the deadline rule), never from open interest or volume, which would be market data from the holding days. $K$ is averaged over the enterable pairs of a class, then over the classes.
- **Decided at one tick plus fee,** the repo's own default, in 2018 to 2021, the nearest years to today that may be read. **Holds** if $K \le 0.15\%$. **Refuted** if $K > 0.30\%$: the whole published payment is gone. **Undecided** between. *Why 0.15%:* the draft asked for two round trips of cost inside the payment, so half of the published 0.30% must be left for what a paper overstates, for later years and for the part without a heavy lean.
- **A mean hides classes.** The same three words are printed for each class beside the row, and every class above 0.15% is named. Shown beside it, on this Mac only: half a tick, 2011 to 2017, without rolls.
- **What it cannot say:** no quoted spread is in the lake for all 20 markets. In thin ones (palladium, platinum, oats, rice, feeder cattle, Brent at the CME) the true spread is often several ticks. So "refuted" is firm and "holds" means only "not ruled out". Before any return, the spread of the markets that are really picked has to be found.
- **Meaning:** refuted ends the look. Undecided: the word can be at most "only as part of the joint question".
- **Known answer** (round prices, invented). Crude at 70: $M=1000$, $Q=10$: $12.25/70000=1.75$ bp. Corn at 400 cents: $M=50$, $Q=12.5$: $14.75/20000=7.375$ bp. Equal weights, no roll: $K=2(1.75+7.375)=18.25$ bp, so undecided. If crude has to roll: $18.25+3.5=21.75$ bp. With $\sigma$ of 2% and 1%, $\omega=(2/3,4/3)$ and $K=22.0$ bp. Two classes at 18.25 and 8 bp: mean 13.125 bp holds, and the first class is named.

## 6. The end: one of three words, and one line for IDEA-061

**For the new card,** read in this order. The code prints the word; nobody chooses it.

1. **Stop** if any of the four deciding rows is refuted: `who_takes_the_other_side`, `hurry_is_over`, `not_only_last_weeks_price`, `can_pay_cost`. Each is a link without which the card has no payer, no time, no signal of its own or no money.
2. Otherwise **only as part of the joint question** (058, 061, 105) if `not_only_last_weeks_price` or `can_pay_cost` is undecided, or `data_suffice` is refuted.
3. Otherwise **worth a return.** It therefore needs price and cost to *hold*. The owner is then asked, with the one look of section 8 described. The word is a recommendation to ask, not a release.

- If `who_takes_the_other_side`, `hurry_is_over` or `data_suffice` is undecided, that is named beside the word and does not change it. So are all rows with the role *named*.
- A row that ends in an error or lacks its data gives no word. It is repaired by a fix of the code, not of the line.
- If the main version ends in *stop* and another version (all markets together, producers as the signal) looks better, that is written down and changes nothing.
- *Stop* here means the links do not hold or the money is not there. It is not a measured return of zero. A stop carries its failure review.

**For IDEA-061,** from the slow table of 5.2 (2010-06 to 2021). The code prints one of three lines:

1. **"Still a fixed order"** if $F > 0.5$: in more than half of its speaking weeks a class would hold one and the same pair. *Why one half:* above it, "harder than usual" is again mostly a list of markets.
2. Otherwise **"it moves, but the longer history is missing"** if there are fewer than 12 fresh episodes a year over four classes, one decision a month, the pace at which 061 would trade. Then these years are few separate decisions, and the longer daily history the card lacks is what it needs first.
3. Otherwise **"question left for the joint test".**

Each of the three ends with the same words: **the word of 2026-12-22 not to run it stands.** No line reopens the card, and none touches the word for the new card.

**Known answers.** All rows hold: worth a return. Only `can_pay_cost` undecided: joint question. Only `not_only_last_weeks_price` undecided: joint question. `who_takes_the_other_side` and `hurry_is_over` undecided, rest holds: worth a return, both named. `data_suffice` refuted, rest holds: joint question. `price_moves_with_funds` refuted, rest holds: worth a return, named. `data_suffice` and `can_pay_cost` refuted: stop.
For 061: $F=0.6$ with 30 episodes a year: still a fixed order. $F=0.3$ with 8: the longer history is missing. $F=0.3$ with 20: left for the joint test.

## 7. Standard panels, and which numbers may be shown

- **P1 signal and input audit** — used: reports per market, gaps, missing weeks, distribution of $z$, stale values, the sum-to-zero test of the five classes, `data_suffice`.
- **P4 events, regimes and change over time** — used, for positions only: clear weeks and episodes by year, in violent weeks, from 2021. The template's event cell drew prices before and after each event; it is deleted from the notebook.
- **P8 redundancy** — used: 5.6.
- **P2 linear relation (beta ± NW SE)** — not used: it would need a later return.
- **P3 tails** — not used: same reason.
- **P5 multi-asset rotation** — the return part is not used (same reason); the order across markets and how fast it changes are in 5.2.
- **P6 futures curve** — used only as the carry rank in 5.6; no roll return is shown.

| Numbers | Where they may stand |
|---|---|
| 5.1 to 5.4 and the pair counts of 5.6 (CFTC positions, release dates, weeks with VIX above or below 25) | may be committed |
| *stricter since 2026-12-28 (goal G315):* counts and dates taken from the CME files (weeks with a price, missing sessions, the shares behind `data_suffice`) | **this Mac only** |
| $L$ of $z$ or $q$ with $H$, $q$ and the funds' net position | may be committed |
| 5.5 (both rows), carry, momentum and the joint share in 5.6, all of 5.7 | **this Mac only.** In the repo: the words holds, refuted or undecided (for cost also by class), and a sentence without a digit |
| the end word and the line for IDEA-061 | may be committed |

**This covers every place, not only the results file.** The local numbers go to `data/` in this folder, which `.gitignore` names; the owner's page with these numbers stays there too. `eda_assets/` is *not* ignored, so tables and pictures made from 5.5, 5.7, carry and momentum are written to `data/` only. The notebook is committed without outputs. In `eda_results.json` those rows carry an empty number list and a result sentence without a digit.
`test_plan_guard.py` checks the notebook, the results file and `eda_assets/`.

**Never computed or shown:** a price move from day 1 after a positions day on, set beside the signal of that day, whether before or after the release; a mean, sign or picture of a pay-back; anything with a price from 2022 on; softs (not in the CME files), pysystemtrade or ICE data. The loader cuts prices at 2021-12-31. `build_context` never hands out a price panel: the checks get only a weekly frame that ends on the positions day of each week. A test puts absurd prices after a positions day and checks that no number of that week changes.
**Two harmless results are not joined into a forbidden one.** Whether funds go on in week 2 (5.4) and whether price moves with funds (5.5) are never combined into a statement about later prices, on any page or in any message.

**How many tries:** no return is read, so nothing is counted as a trial. The lines above are fixed for one definition each. The other versions named in 5.2 are shown and decide nothing.

## 8. P7 predictive looks (counted; at most 3)

- none

**At most one look is described here, not declared and not released.** It has no `P7-` line, so the tool refuses it. It needs the end word *worth a return*, the owner's word in the chat, and then a new line here plus the lead's release line, committed before it runs.

- **Question:** does the pair (buy what funds sold most, sell what they bought most, in each speaking class) earn more than its cost between the settle of day $e(w)$ and the settle of day 10?
- **Signal:** the cleaned change $\varepsilon$ of 5.5, with $b_l$ estimated only on weeks before $w$ (at least 104). One horizon, equal risk on the two legs, one tick plus fee, rolls included.
- **Years:** 2013 to 2021 (the first weeks go into the estimate). 2018 to 2021 count most, because we found no published result for days 5 to 10 after 2014. 2022 onward stays closed.
- **Shown beside it, fixed now:** the raw order $z$; price alone; pairs with both, one or no leg on the heavy side of the slow lean.
- **It would be one counted trial** in the family `flow_positioning`. The number that decides is proposed to the owner together with the question, before release.

## 9. What a second person asked (2026-12-27, before any data run)

They read the plan, the card and the release table, and computed nothing from positions or prices. They raised 25 points: 9 "must fix", 12 "should fix", 4 notes.

**Done as asked.**
- *Cost could hardly fail, and a failed cost could still end in "worth a return".* Decided at one tick plus fee, stop above 0.30%, "worth a return" needs it to hold, a word for each class, rolls inside the number (calendar only), both early guesses named in section 2.
- *No answer to "do the data suffice", none for IDEA-061.* New row `data_suffice`, the known limits as fixed sentences, a closing line for 061 with its own three wordings.
- *Frequency, slow lean, same-as-held and late reports pass on almost any data.* Now tables without a line, the first with the noise number beside it.
- *The list of what was known was incomplete.* 061's correlations, the autocorrelations, the 40% and the difference between commercials and producers are in section 2; the sentence that nobody had computed the funds' weekly change was wrong and is gone.
- *One price row, at "nearly all".* Lines at 0.5 and 0.8; the expected values no longer contradict each other.
- *VIX read to 2025.* It stops at 2021-12-31, here and in `study.yaml`.
- *The generated notebook drew prices after events.* Cells deleted, text corrected, a test forbids their return. Pictures, notebook outputs and result sentences are under the same rule as the results file.
- *Session count from the price files; holiday weeks with day 3; crude in April 2020 "by hand".* One calendar for all years and holes listed apart; entry never before day 4, with a known answer; the week is missing, nobody looks.
- *Four rows on one question.* One decides, one is renamed, one starts at week 3.
- *Seven rows could stop the look.* Four can.
- *The owner's words named only 061.* The card now says that the lead reads them as covering the fast form beside it.
- *Chinese lines, release table committed with the plan, re-sorted early weeks, no joint hint at later prices.* All done.

**Not done as asked, and why.**
- *Let the legs decide in the price row too:* no. Picking weeks by a large change raises the explained share by itself (5.5), so the line would mean something else. All weeks decide with equal class weights; the legs are shown.
- *Measure the same-sign share after taking off the class mean:* done on the pair instead. The difference of two markets of one class has no class mean left, and the pair is what would be traded. It keeps a line at 50% but only as a named row, because the chain needs a row for "pressure".
- *A plain count of pairs beside a heavy lean:* it is counted, and keeps a line at 12 a year as a named row, because every failure condition of the card needs one.
- *The lead's plan asks for a line on every question.* Questions 2 and 6 have none that data could miss. They are tables, and the lead can still ask for one before the push.

**The lead's release (2026-12-27, before any data run).** The plan is released for the data run as it stands. Questions 2 and 6 stay without a line that can stop the look: pure noise, or results already published, would pass any line there, so a line would only look like a test. The lines set by the author of this version (data suffice, IDEA-061's closing line, 12 pairs a year beside a heavy lean, 20 pairs for a class to count) are accepted and do not move after the first run. The worked examples of sections 3 and 5 become tests in this folder, and the code for the end word is written and tested, before the first data run. No price after the first usable session is read; the predictive look of section 8 stays closed until the owner says so.

**One table added on 2026-12-28 (goal G315), before any data run:** what funds and producers did *during* the months in which shares and Treasuries both fell. Definitions, reading and known answers are in [joint_falls_plan.md](joint_falls_plan.md). It reads no commodity price, changes no line above and cannot change the end word.

**After the first run (2026-12-28):** `hurry_in_violent_weeks` ended in an error, because no class has the 20 pairs of section 3 in weeks with VIX above 25. Its line did not move. The code now prints *undecided, too few pairs*. The row is a named one and cannot change the end word.

# EDA plan — IDEA-119 the dollar as the safe part when shares and Treasuries move together

> **2026-12-28, not run. The lead stopped the card before the reserved data were opened.** RES-003 stays closed, no step was computed, and nothing below this box was changed.
> - **One form is closed: a switch set at the month's end and held for a month.** With a state read once a month, joint falls are not told beforehand. In 2006 to 2021 both fell in 12.5% of the months with the state on and in 10.8% of those with it off; since 2022 in 32% and 30%.
> - **A rough sum leaves no gain.** With the dollar as in the discovery years and Treasuries as in 1993 to 2005, the money moved from Treasuries to dollars wins 53 points in the 16 joint falls and gives back 54 in the other 67 months (monthly differences added up).
> - A state updated on every close was not tested; [eda.md](eda.md), section 9, names it as the next direction.
> - Step 1 alone would have opened reserved months for a fact that changes no decision.
> - The row `money_goes_where_rates_rise` must not be reused as worded: the OECD 10-year yields of Switzerland and Japan behave like month-end readings, not monthly averages (G288, 2026-12-24).
> - July 1998 is a joint fall only by convention: Treasuries are just below zero with a twelfth of the coupon and just above with the coupon by days. Without it there are 20.
>
> Failure review: [eda.md](eda.md), section 9.

*Written 2026-12-28 (goal G316). Committed before any dollar price of the test stretch is read. Anything added after the first data run goes into `eda.md` marked post hoc, never back into this plan.*

**In one paragraph.** A 60/40 mix holds Treasuries because they usually rise when shares fall. In some years both fall together, and then the dollar often rises. The card says: when shares and Treasuries move together, hold dollars in place of Treasuries. Two steps. First the plain fact: did the dollar rise in the months in which both fell, 1993 to 2005? Only if that holds, the switch is computed once, against 60/40, against a mix that holds dollars all the time, and against the same switch into cash.

**Nothing below is released by this file.** The dollar futures of 1993 to 2005 lie in a reserved window (RES-003). They are opened once, for this card, on the lead's written release, for exactly the numbers named here.

## 0. What was known when this was written

**Used up as discovery, 2006-02 to 2025-09.** The idea comes from these years, 2022 above all.
- Shares are SPY, Treasuries IEF, the dollar is the Fed's broad index (DTWEXBGS), all by month. Both fell in 36 of 236 months. The dollar rose in 28 of the 36; the average over all 36 is +1.48%. In the other 200 months it rose in 80; the average is -0.15%. Interest is left out.
- Per 1% on shares the dollar moved -0.27% to 2021 and -0.06% since 2022. Per 1% on Treasuries it moved -0.14% to 2021 and -0.42% since 2022.

**The state misses most joint falls of those years.** This is a count of dates, made with this plan ([months.json](months.json)). By this plan's definition both fell in 35 months, and the state was on before only 11 of them. In 2022 the first one it caught was August, the fifth of seven. In 2008 it was off. So the dollar helped mostly in months the switch would have spent in Treasuries. This speaks against step 2 before it is run. The definition is not changed because of it.

**The test stretch is closed, not unknown.** What general reading tells us about the dollar index:
- It fell in 1994 and until spring 1995. Six of the 21 joint falls lie between 1993-11 and 1994-11. This speaks against the card.
- It climbed from spring 1995 to early 2002, fell to the end of 2004 and rose in 2005. Thirteen of the 21 lie in the two rising stretches. This helps the card for a wrong reason, so line B in section 5 compares each such month with its own year.
- The state was on in most months of 1993 to 1997 (54 of its 83) and in only 7 months of 2001 to 2004. So the switch holds dollars in the rise of 1995 to 1997 and hardly any in the fall of 2002 to 2004. It could win for that reason alone. Line E leaves those three years out together.
- Campbell, Serfaty-de Medeiros and Viceira ([2010](https://www.nber.org/papers/w13088)) report for 1975 to 2005 that the dollar tended to move against world shares (abstract read). Those years contain this test.

**Read before on the same contract and years:** IDEA-093 used the dollar-index future daily from 1993 to count runs for dollars. For 1993 to 2007 it wrote down one number, a count of one.

**Tries so far, all counted:** the table above, its version without 2022, the regressions, G315's rule (long the dollar while the US bill rate is above other countries' rates; dates only, dropped), the twelve declared trials of IDEA-001 on the same state with cash, and IDEA-009's reading of the dollar in nine falls.

## 1. Economic chain

- **Who:** three groups buy dollars when discount rates jump. Investors move to the currency whose short rate rises. Borrowers with dollar debt outside the US need dollars to repay. Funds with losses raise cash, and most of their loans are in dollars.
- **Pressure:** a rise in expected US rates cuts the value of shares and of Treasuries at once, and pulls money into dollars.
- **Trace:** in such months the dollar index rises. In growth scares Treasuries rise too, and nobody needs a second safe asset.
- **Returns:** the long dollar future, same month. The state (shares and Treasuries moving together) is meant to tell the evening before which kind of year it is.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `enough_months` | trace | there are enough joint falls to ask | shares and Treasuries only, done with this plan | - | fewer than 20: found 21 | descriptive |
| `money_goes_where_rates_rise` | who | in joint falls US rates rise more than abroad, so there is a reason to move into dollars | step 1: monthly change of the US 10-year rate minus the plain average of Germany, Japan, Britain, Canada, Sweden and Switzerland (OECD monthly averages, in the lake); no currency | US rises more in about 14 of 21 | in fewer than half of the 21: the card then has no buyer to name, and this is said beside the result | descriptive |
| `state_marks_the_months` | pressure | joint falls are more frequent when the state is on | same count, done | - | not more frequent: found 16 of 83 months on, 5 of 68 off | descriptive |
| `dollar_rises_in_joint_falls` | returns | the long dollar future earns when both fall | step 1, P7-1 | +1% to +1.5% a month | section 5, lines A to C | predictive |
| `switch_beats_60_40` | returns | dollars in place of Treasuries while the state is on beats 60/40 | step 2, P7-2 | a little | section 5, lines D to F | predictive |
| `switch_beats_cash` | returns | the dollar, and not only leaving Treasuries, makes the difference | step 2, P7-2 | a little | section 5, line D | predictive |
| `switch_beats_always_dollar` | returns | the switch beats the same mix with dollars held all the time | step 2, P7-3 | a little | section 5, lines D to F | predictive |
| `state_comes_late` | failure:stock_bond_corr_positive | the 63-day window turns after the damage | step 2: joint falls with the state off, one by one | 5 of 21 | shown, decides nothing | descriptive |
| `others_raise_faster` | failure:other_central_banks | the dollar falls when others raise rates more than the US | step 1: the six joint falls of 1993-11 to 1994-11 on their own | below zero | shown, decides nothing | descriptive |
| `inflation_left_to_run` | failure:high_inflation | a central bank that lets inflation run weakens the dollar as well | - | - | cannot be read here: US inflation stayed under 4% in these years apart from autumn 2005 (general knowledge) | descriptive |
| `share_crash` | failure:equity_bear | in a deep fall of shares Treasuries protect again and the switch has sold them | - | - | cannot be read here: in the one long fall of these years, 2000-09 to 2002-10, the state was almost always off, so the switch held Treasuries too | descriptive |
| `all_three_fall` | failure:trust_in_the_us | trust in the US itself is lost: all three fall | step 1: joint falls in which the dollar lost more than 1% | few | shown, decides nothing | descriptive |

## 3. Definitions, fixed now

**Months.** From last close to last close. Step 1: 1993-02 (SPY's first full month) to 2005-12, 155 months. Step 2: 1993-06 (the first month with a state) to 2005-12, 151 months. No data before 1993 is read, because shares and Treasuries of 1992 are reserved too.

**Shares:** SPY with dividends. **Treasuries:** a 10-year par bond priced from the 10-year yield (DGS10), interest included, rolled each month (`par_bond_return` of `base_book_1970_1992/book.py`). **Cash:** the three-month bill rate (DTB3) at the last month-end, over 12.

**Joint fall:** both returns below zero. The same definition as in new-strategies (G315). The list of 21 months is in [months.json](months.json), made by [count_months.py](count_months.py).

**The dollar.** The dollar-index future (pysystemtrade, instrument DX), month-end rows only: the change of the back-adjusted price over last month-end's price of the held contract. This is what a holder earns above cash. The gap between US and foreign short rates is inside it.

**State:** on when the correlation of the last 63 daily returns of shares and Treasuries is above zero. The 63 days are the repo's one definition (`stock_bond_corr_positive`), so the window is not chosen here. Two things differ from it: Treasuries are the par bond, because the fund IEF starts in 2002, and closes are used only up to the session before the month's last one. So the state is known the evening before the trade. The yield of that evening is read off the market; the Fed prints it a day later, and one more day of delay would change one month of the 151. One window, no variants.

**The mixes.** Shares are always 60% of the capital.

| mix | state off | state on |
|---|---|---|
| 60/40 | 40% Treasuries | 40% Treasuries |
| always some dollars (60/20/20) | 20% Treasuries, 20% dollars | the same |
| the switch | 40% Treasuries | 40% dollars |
| the same switch into cash (IDEA-001's question) | 40% Treasuries | 40% bills |

- "40% dollars" is a long future on 40% of the capital, with that 40% in bills.
- The state is on in 83 of 151 months, so the switch holds 22% dollars on average. The mix with 20% held all the time is therefore also the fair comparison of size: what the switch adds beyond it comes from timing.
- Weights are set back at each month's last close.
- After cost each mix is multiplied by one constant, so that it has 10% volatility over the 151 months. The Sharpe ratio does not depend on it. Everything is above cash.
- Volatility and the deepest fall are read from month-end values, not from daily closes as in the owner's rule DX218, because the sign-off of the futures file allows weekly and monthly use only. Month-end falls look smaller than daily ones, for all mixes alike.

**Cost.** 2 basis points of the traded value per side for shares, Treasuries and the dollar future, none for bills, and four rolls of the future a year (two sides each). Shown at one, two and three times. A dollar fund also charges a yearly fee. Fixed here at 0.78% of the part held in dollars, from a public listing. Line F takes it off the switch and off 60/20/20.

**Missing prices.** If one of the 21 joint falls has no usable month-end price, the work stops and goes to the lead before any average is made. Any other such month is left out of every line and every mix, and named.

**Errors.** By formula, one-sided, because the direction is stated. The line for 21 months is $t \ge 1.72$ (5% with 20 degrees of freedom). No resampling, no made-up data.
- Line A: $t = \bar x \sqrt{21} / s$ with $s$ the standard deviation of the 21 months.
- Line B: joint falls of one year share the same comparison average, so they are not independent. With $n_y$ joint falls and $m_y$ other months in year $y$, the squared error is $s^2 \left( 1/21 + \sum_y n_y^2 / (21^2 m_y) \right)$. Here $s$ is the larger of two: the standard deviation of the 21 months, and that of the other months around their own year's average.

**Known answers, to become tests before the release is used.**
1. Shares -1.0%, Treasuries -0.1%: joint fall. Shares -1.0%, Treasuries 0.0%: not.
2. Adjusted price 90 to 91.8, held contract at 100: the future earned 1.8%.
3. A joint fall with the dollar at +2.0%, the other eleven months of that year at +0.5% each: line B counts +1.5%.
4. State on, shares -3%, Treasuries -2%, dollar +1%, all above cash, no cost: 60/40 -2.6%, 60/20/20 -2.0%, switch -1.4%.
5. Correlation above zero only on the month's last session: the state stays off for the next month.
6. State from off to on with no price change: 40% sold and 40% bought, cost 0.8 times 2 basis points.

## 4. P7 predictive looks (counted; at most 3)

- P7-1: does the long dollar future earn above zero in the months in which shares and Treasuries both fall, and more than in the other months of the same year, horizon 21 sessions, time_series
- P7-2: does 60/40 with dollars in place of Treasuries while the state is on beat 60/40 and the same switch into cash, horizon 21 sessions, time_series
- P7-3: does the same switch beat 60/20/20 with dollars held all the time, horizon 21 sessions, time_series

P7-1 is a same-month fact and predicts nothing. It is counted because it opens reserved data. P7-2 and P7-3 run together, once, and only if step 1 holds.

## 5. The lines

**Step 1, the plain fact.** All three must hold. If one fails, the card goes to the failure review and closes, and the switch is not computed.

| line | must hold |
|---|---|
| A. it rises | mean of the dollar future over the 21 joint falls above zero, $t \ge 1.72$ |
| B. not just a rising year | each joint fall minus the average of the months without a joint fall in the same calendar year: mean above zero, $t \ge 1.72$ |
| C. most of the time | the dollar future rose in at least 14 of the 21 |

**Between the steps.** Step 2 is not run before a second program, written apart, gives the same numbers for step 1.

**Step 2, the switch.** All three must hold. If one fails, the card goes to the failure review and closes.

| line | must hold |
|---|---|
| D. better over all months | Sharpe ratio after cost above 60/40, above 60/20/20 and above the same switch into cash |
| E. not one stretch of years | D still holds with any one calendar year left out, and with 1995 to 1997 left out together |
| F. still there after real cost | D still holds with twice the trading cost and the fund's yearly fee |

No line moves, no second window is tried, and no version is made of the parts that worked.

**Two lines were considered and only shown.** The mean in the 21 joint falls: these months are picked because Treasuries lose, so anything held in their place looks better there. The deepest fall: in 2000 to 2002 the switch held Treasuries like 60/40, so the difference would come from the constant that sets 10% volatility.

**Can step 1 tell?** Yes, if the effect is about as large as in the discovery years. The dollar index moves about 8% a year, 2.3% a month (general knowledge, not read here). A then needs $1.72 \cdot 2.3\% / \sqrt{21} = 0.86\%$, and B about 1.00%. Discovery showed 1.48%, and 1.64% against the other months, on the broad index and without interest. An effect half as large could be real and still miss the line.

**Can step 2 tell?** Only the direction. In the 83 months the switch holds dollars for 40% of the capital where 60/40 holds Treasuries. To reach $t = 1.65$ the dollar would have to beat Treasuries by about 0.5% to 0.6% a month, more than 6% a year. So the lines of step 2 ask for sign and steadiness, the $t$ is shown beside them, and passing is weak support, not proof.

**What the switch has to earn back.** While the state was on, Treasuries earned 0.17% a month above cash: they lost 1.85% in the 16 joint falls and earned 0.65% in the other 67 months. A dollar that earned nothing above cash would leave the switch with a lower return than 60/40. That is the switch into cash. To match the return of 60/40 the dollar must earn those 0.17% over all 83 months, not only in the bad ones.

**What passing would mean.** The lead then decides whether a strategy is written, on prices that are signed off after 2010. No further step follows by itself.

**Shown and deciding nothing:** the dollar month by month in the 21 joint falls, by year and by state; the average over the 16 joint falls with the state on; the plain difference to all 134 other months; the mean of each mix in the 21 joint falls; the switch's gain split into joint falls and other months; the deepest fall, from month-end values after cost at 10% volatility; beta to the S&P 500, itself and at 10% volatility; worst month; Calmar ratio; the three worst stretches.

## 6. Standard panels

- **P1 signal and input audit:** required. Month-end rows of the future: missing months, repeated prices, contract changes, one month rebuilt by hand.
- **P4 events, regimes and change over time:** required. The dollar by calendar year and by state.
- **P8 redundancy:** required. Step 2: monthly correlation of the switch with both simple mixes.
- **P2 linear relation:** used in step 1, the dollar on shares and Treasuries together, shown only.
- **P3 tails:** not used, the joint falls are the tail.
- **P5 multi-asset rotation:** not used, one asset replaces one other.
- **P6 futures curve:** not used. Splitting off the interest would need prices the release does not name.

## 7. Order of work

1. The lead reads this plan.
2. Code and the six known answers as tests, on hand-made numbers only.
3. The lead's written release in `RESERVATIONS.yaml`: this folder, instrument DX, month-end rows 1993-01 to 2005-12.
4. Step 1 once, then the second program on the same rows.
5. Step 2 once, only if A to C hold and both programs agree. Again two programs.

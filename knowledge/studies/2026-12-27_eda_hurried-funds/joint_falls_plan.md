# IDEA-117 look, one table added: what the traders did in months when shares and Treasuries both fell (goal G315)

*Written 2026-12-28, before any data run of this folder. The goal of 2026-12-28 asks for "who is forced, in which markets, how often, on which side before joint falls".*

**What is read, and what is not.** Only what each group did **during** such a month. "Before" is not read: a fall that comes after a report could be used is a later price move, and that waits for the owner's word (question sent to the lead 2026-12-28). No commodity price is read here at all.

**Definitions, fixed now.**

- *Joint-fall month:* SPY and IEF both have a negative total return over the calendar month (the lake's total-return index, last session to last session). 2010-06 to 2021-12. SPY and IEF are read from 2010-05-28; nothing from 2022.
- *What the funds did in a month, per market:* $Z = \sum_w x_w / (s_{w_1}\sqrt{n})$ over the $n$ reports whose positions day lies in the month. $x_w$ is the week's change of managed money as a share of last week's open interest and $s_{w_1}$ the usual week known before the month's first report (both as in eda_plan.md section 3). A month needs all its reports, at least four. 1 is a month as large as the usual one; below 0 the funds sold.
- *Per class:* the mean of $Z$ over its markets with a value (at least 3). *All together:* the mean of the four classes.
- *Who took it:* producers' share $a_{PM}$ as in 5.3, over the market-months: $-\sum \mathrm{sign}(Z)\,\hat X^{PM} / \sum |Z|$, with $\hat X^{PM}$ the producers' monthly change in the funds' usual month.
- *How often forced:* the share of market-weeks with $|z| \ge 1$, inside and outside these months.

**The reading, fixed now.** It can change no end word and stops nothing; it is shown on the page.

- "Funds left commodities": the mean over all joint-fall months is at or below $-0.25$ **and** at least three of the four classes are below their own mean of the other months.
- "Funds bought": the mirror image at $+0.25$.
- Otherwise "no clear side". *Why 0.25:* a quarter of a usual month; the same quarter that eda_plan.md uses for "the hurry goes on".
- Shown beside it: the same without 2013 (one summer of rising yields could be the whole result), each class, the number of months, and the plain standard error over months.

**What it cannot say.** Whether being on one side before the fall paid; whether it holds in 2022, the year with the most such months, which stays closed; and what happened before 2010-06.

**Known answers.** Four reports with $x = -0.02$ each and a usual week of $0.02$: $Z = -0.08/(0.02 \cdot 2) = -2$. Changes $+0.02, -0.02, +0.02, -0.02$: $Z = 0$. A month with $Z=-2$ in which the producers' monthly change is $+1.5$ usual months: $a_{PM} = 0.75$. Returns SPY $-1\%$, IEF $-0.1\%$: joint fall. SPY $-1\%$, IEF $0\%$: not.

## Repair of 2026-12-28, after the first run

**What was wrong.** The changes of a month run from the last report of the month before to the last report of the month. The first run set them beside the returns of the *calendar* month. So up to a week of position changes came before the month's fall, and a week at its end had no positions beside it. The lead's word is that only the *during* half is open: the change between two report dates beside the shares and Treasuries between **the same two dates**. The first run did not keep to that.

**What changes, written before the second run.** Only the mark. A month is a joint fall when SPY and IEF both lose from the close of the last positions day of the month before to the close of the month's own last positions day (on a day without a session, the last close before it). Positions, the line of 0.25, the three readings and the months read stay as they are. The numbers of the first run are kept in eda.md beside the new ones.

**Known answers.** Positions days 27 August, 3, 10, 17 and 24 September, 1 October. September runs from the close of 27 August to the close of 24 September. SPY 100 on 27 August, 99 on 24 September and 105 on 30 September, IEF 100 and 99.5: a joint fall, although SPY gained over the calendar month. If 27 August had no session, the close of 26 August is used.

**"Before" is dropped, not postponed** (lead, 2026-12-28, after the second run). Even during these months the funds took no common side, and 12 to 14 months cannot tell. The owner is not asked for it.

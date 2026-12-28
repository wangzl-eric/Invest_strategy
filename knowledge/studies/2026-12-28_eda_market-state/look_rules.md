# IDEA-120 — how looks 1 and 2 are read where the plan leaves room

*Written 2026-12-28, before any return was read. The plan ([eda_plan.md](eda_plan.md)) is unchanged and wins over this page. Both programs follow it.*

**Common to all.** The period is 2006-08-01 to 2021-12-31, 3,883 sessions. A year is 252 sessions, so the period has 3,883 / 252 years. Standard deviations use n − 1. Returns are fractions, points are percent.

| Word | Reading |
|---|---|
| sessions of a fall | after the high, up to and including the low |
| book at 10% | bills + $k$ (return − bills), $k$ = 0.10 / (standard deviation of return less bills × $\sqrt{252}$), over the whole period |
| deepest | lowest value of the compounded book at 10% against its highest so far, the start (1) counted as a high; a negative number |
| worst stretches | book at 10%: runs of sessions below the highest value so far; first session below, session of the low, depth; the three deepest, deepest first; a run still open at the end counts |
| Calmar | yearly compound growth of the book at 10%, divided by the size of its deepest fall |
| worst month | lowest compounded calendar month of the book at 10% |
| beta to SPY | covariance of book at 10% less bills with SPY less bills, over the variance of the latter. Beta to SPY at 10%: that, divided by SPY's own $k$ |
| cost a year | sum of the costs of the period in percent of the book, divided by the years. A day's cost is 2 basis points of what was traded, with the book at 1 at the close before |
| average SPY, IEF | mean weight at the closes of the period |
| sessions with $k L$ above 1.5 | $L$ in force on the session, that is the one known at the close before |
| points avoided, other days | against step 1, unscaled; other days are the sessions of the period in no fall |
| two and three times the cost | the whole book run again at 4 and 6 basis points; only the Sharpe ratio is kept |
| step into Treasuries | target of IEF: $0.4 L f_T + 0.6 L (1 - f_S)$, also while Treasuries are bad; the leg trades in full when that share changes |

**Lines 3 to 7.** Line 3 uses points avoided, line 4 the Sharpe ratio. "More" and "above" are strict, "not below" and "not deeper" allow equality.
- Line 6: the best fall is the one with the largest gap in points between the step and its own fixed mix. Points are summed over the other 36 falls, Sharpe ratios over the remaining sessions.
- Line 7: the gap has the same sign at the main speeds and at each of the other two pairs. Each pair gets its own fixed mix.

**Step 3 for step 2.** A fall counts as different if $f_S$ or $f_T$ of the two steps differ at the close of at least one session of the fall. "Avoids more" compares the two steps' points in the fall.

**Each fall.**
- Already out: $f_S \le 0.5$ at the close before the high, so that the shares were cut at the high itself.
- Otherwise the sale: the open after the first close with $f_S \le 0.5$, from the close of the high to the last close before the low.
- Share still ahead: step 1's value at that open is its value at the close before, moved by the night on the weights it held then. Its value at the high, at the low and at the close before is the compounded daily return.
- Caught: a sale with a share still ahead of 0.5 or more.

**The checks.**
- Volatility of SPY: standard deviation of its daily return with a span of 36, at the close.
- Sessions until half the cut: counted from the high (0) to the first close at which the rule's weight has fallen by at least half of its change from high to low.
- Short falls: 10 sessions or fewer. Points of the step minus points of its fixed mix, summed over them; then the same for the 21 sessions after each low, or what the period has left.
- GSG rose, GLD rose: close at the low above close at the high.
- First bad session in a fall of IEF: counted from the high (0) up to and including the low; already bad at the high is 0; never is later than any number, and two nevers are the same.

**Ledger.** Mean of the daily gap between step and own fixed mix, both at 10%, and its $t$ with Newey-West errors, 21 lags, Bartlett weights, no small-sample factor.

**IDEA-086's saved book.** Its saved targets go through `run_weights_backtest` as the recorded test ran them (next open, closes, `ibkr_tiered` plus 5 basis points, bills DTB3 / 100 / 252 a session as last known, loan at the config's spread) and must give back the saved daily returns to $10^{-10}$, or nothing is shown. The recorded test already marks its days at the close.
- Fixed mix: the mean SPY and IEF targets in force over the period's sessions (a month-end target is in force from the next session), set at the same month ends, the rest in the bill fund the saved row held.
- Points avoided: gated minus fixed mix. Without 2008: without the falls whose high lies in 2008.
- SPY below half its full weight: held weight below 0.30. From: the first such session in the fall, high included; if it was so at the high already, the first session of that unbroken run. Back: the first later session at 0.30 or more, whether in the fall or after it.

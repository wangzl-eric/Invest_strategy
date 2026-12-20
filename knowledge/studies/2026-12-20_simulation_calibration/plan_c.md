<!-- 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177, after DX155). Committed before either script runs. -->
# Part C: what fake data loses, and what a formula gives in its place

The owner decided on 2026-12-20 (DX155) that no made-up market and no resampled return feeds a new decision. Two small runs support the rule.
**Neither decides anything.** No trial, no look, no spec. Train years only, 1993-01 to 2021-12. Nothing reserved is read.

## C1. Round trip (`roundtrip.py`): the last use of fake data

Question: run a strategy whose real result is known on fake copies of its own markets. How much of the result survives?

- **Markets:** weekly excess returns of US stocks, the 10-year Treasury and the equal-weight commodity basket, the series part B already read. They come
  from three sources, so this is not a tradable book and no result of it is a strategy result.
- **Strategy:** 12-month trend. At each month's last Friday each market gets the sign of its past 52 weeks' return, sized to 10% volatility on
  its past 26 weeks, then the mean of the three. It earns from the next week on. No cost. One setting, not tuned. Beside it: the same sizes, always long.
- **Yardstick:** a 60/40 of the same stocks and Treasury, reset monthly.
- **Four numbers:** Sharpe ratio; mean monthly return in the 60/40's down months; return during the 60/40's deepest fall, peak to trough; own maximum drawdown.
- **Fakes, 2,000 each, seed 20261220:**
  1. made-up markets: independent normal weeks with the real means, volatilities and correlations;
  2. real weeks rearranged in joint blocks of 4, 13, 26 and 52 weeks, the strategy run again on the new prices;
  3. the strategy's own realised months rearranged with the 60/40's, blocks of 6 (the kind used for IDEA-105).
- **Read:** the average over the fakes beside the real number, and the share of fakes at or above it.
- **What I expect:** (1) and the short blocks keep the long-only part and lose the trend's timing; longer blocks keep more; (3) keeps averages and
  changes the order of the months, so the fall is a different one. If the real strategy has no timing to lose, the page says that instead.

## C2. A formula where a resampled number stood (`closed_form.py`): re-reads of recorded results

No recorded verdict is reopened. Each row sets the recorded number beside a formula on the same saved data.

1. **Sharpe interval of the recorded reviews** (the final run's embargo check reads it). Formula: $\hat S \pm 1.96\,SE$, with the standard error already
   inside PSR (`sharpe_tests.py`), on the saved daily returns of every recorded run on disk.
2. **IDEA-105's rule:** mean of TC minus LO in the 60/40's down months, on the saved months, full window and without 2008. Formula: one-sided Newey-West t,
   lag 5 months (the block of 6 less one), of $D_m$ over the down months inside the full month series. Pass line unchanged, $p \le 0.10$ on both.
3. **IDEA-105's pass chance:** recorded 5.8%. Formula: $\Phi\big(\mu/(\sigma/\sqrt{n}) - z\big)$, with $\mu$ = 0.574%, $\sigma$ the standard deviation of the saved down months, $n$ = the expected
   down months in 57, $z$ for the recorded level 0.0352. One leg only, so it is an upper bound for the two-leg rule.

## What this cannot show

C1 uses one strategy on three markets. It shows what is lost here, not that every simulator loses as much. C2 says whether the swap changes these
recorded answers. It does not show that the formula is right: the Newey-West t is known to reject too often in short samples (`literature.md`).

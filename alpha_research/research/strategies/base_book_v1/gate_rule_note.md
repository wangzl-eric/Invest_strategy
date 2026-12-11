<!-- 2026-12-12: created by researcher ml-lit-basis (lead goal G101, theme base-book, DX107). Proposal text only. -->
<!-- 2026-12-12: recount — the Sharpe-difference standard error is 0.28 (t -0.30), computed in reread/reread.json; the
first draft's 0.30 (t -0.27) could not be reproduced. No reading below changes. -->
# A book-level gate rule: what it could say (for the owner; proposal only, the rule is the owner's decision)

## Why the current gates cannot judge a base book

Rule set 2 was built to stop false signals. Under it, a book of documented premia cannot pass in twenty years. The
recorded `rp_trend_book_v1` (run `d8cba4eb`) cleared three of its five promotion gates:
- PSR 0.99;
- spanning alpha t 2.66;
- cost survival.

It failed the other two:
- **DSR** 0.71 against 0.95;
- **minimum backtest length**: it needs 10,732 sessions, about 43 years, and has 4,921.

Neither failure says the book is bad. Both say that twenty years cannot confirm a Sharpe of about 0.5. A base book
answers a different question: **at the owner's 10% drawdown line, is it a better way to hold risk than 60/40?**

## The recorded numbers (re-read of a recorded run: `d8cba4eb` against 60/40, 2005-09 to 2025-03)

| measure | book | 60/40 | reading |
|---|---|---|---|
| Sharpe, excess of cash | 0.52 | 0.60 | book 0.08 lower; standard error of the difference 0.28, t -0.30 |
| excess return a year, both scaled to a 10% max drawdown | 1.86% | 1.95% | equal |
| max drawdown, book scaled to the 60/40's volatility (10.8%) | -27.6% | -32.6% | book shallower |
| Calmar on excess return | 0.18 | 0.20 | equal |
| worst SPY crash leg, both at the 10% line | -4.0% (2020) | -9.3% (2008-09) | book far better |
| 2008-09 at the 10% line | +7.7% | -9.3% | book far better |
| monthly skew | +0.24 | -0.61 | book better |
| SPY beta | 0.02 | 0.54 | book far lower |
| mean of the 60/40's worst-decile months (24) | -0.26% | -4.71% | book far better, but below the factory's crisis line of 0 |

In this window the recorded book earned the same as a de-levered 60/40 per unit of drawdown. Its edge was the shape
of its losses, not the return. The standard error of the Sharpe difference is 0.28 by Memmel (2003) on daily excess
returns, where the two books' daily correlation is 0.25; it is 0.25 on monthly returns and 0.23 over stationary-bootstrap
paths ([`reread/reread.md`](reread/reread.md) section 1). So a difference has to be about 0.55 before twenty years show
it at t = 2.

## Three ways a book rule could read

All three are read at the target volatility of the drawdown rule (proposal section 5) and against the vol-matched
60/40. The century-long published record is the prior: we do not ask twenty years to prove premia that the papers
document over a century, only to show that the combination is not clearly worse and that its tails are better.

**A. Not worse on return, better on tails (my recommendation).** The book passes if all four hold:
1. its Sharpe is lower than the 60/40's by less than one standard error of the difference;
2. its max drawdown at the 60/40's volatility is no deeper than the 60/40's;
3. its mean return in the 60/40's worst-decile months is at least 0. The factory already pre-commits this line for
   trend books: `trend_sanity.worst_decile_6040_months_min_mean_return: 0.0`;
4. its SPY beta is at most 0.3, about half the 60/40's.

The recorded book passes 1, 2 and 4 and fails 3 (-0.26%): **fail**.

**B. A posterior on the Sharpe difference.**
- Take a prior for book-minus-60/40 Sharpe from the century studies, and our twenty years as the likelihood.
- The book passes if the probability that the difference is above zero is at least 80%.
- Illustration with an *example* prior of +0.20 ± 0.15; the real prior has to be read from paper notes, still to be
  written. Our -0.08 ± 0.28 gives a posterior of +0.14 ± 0.13, about 0.85: **pass**.
- The prior carries the decision, which is the honest statement of where the evidence is.

**C. Count of wins.** The book passes if it beats the drawdown-matched 60/40 on at least three of the four measures
(Sharpe, max drawdown, Calmar, tail) and loses none by more than one standard error. The recorded book wins two (max
drawdown, tail), ties Calmar and loses Sharpe narrowly: **fail**.

## What this needs from the owner

1. Whether a base book is judged by a book rule at all, or stays under rule set 2. A new rule is a new set in
   `factory_config.yaml`, owner-only and frozen once written.
2. Which reading: A, B or C.
3. The evidence tier, `documented` or `novel`. `documented` moves the DSR gate from 0.95 to 0.80, and it needs paper
   notes for at least two independent studies of each premium. The missing ones are the risk-parity and century
   studies.
4. The confidence level of the target-volatility rule: 95% recommended, which puts the book at about 2.1% volatility.
5. The 10% line itself (DX108). At 95% confidence it allows a book of about 2-3% volatility, which earns about one to
   three points a year over cash for Sharpe ratios of 0.5 to 1.0.

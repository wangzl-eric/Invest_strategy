# G124: the length gate at the evidence tier's own level (DX131)

**A documented book with a true Sharpe of 0.5 passes the three luck gates 28.9% of the time under review rule set 4, 8.4% before.** The owner approved the change on the lead's 30.8% and 7.8% (2,500 paths). Across all 12 of the lead's figures the largest gap is 1.9 points, 1.9 standard errors, so the two simulations agree.

A true Sharpe is the one the book would show over an endless history. On 19.5 years the Sharpe a backtest shows is that number plus luck, about ± 0.45 (95% range), so a good book often misses a fixed bar and a worthless one sometimes clears it.

Share of simulated books that pass, by true Sharpe (13 trials, 4,921 sessions, 10,000 paths; the lead's figures in brackets):

| True Sharpe | 0 | 0.4 | 0.5 | 0.6 | 0.7 |
|---|---|---|---|---|---|
| novel, before and after | 0.00% | 2.9% (3.3%) | 8.1% (7.4%) | 17.9% (18.5%) | 31.8% (32.6%) |
| documented, rule sets 1 and 2 | 0.00% | 2.9% (3.6%) | 8.4% (7.8%) | 18.5% (19.0%) | 32.5% (33.3%) |
| documented, rule set 4 | 0.15% | 15.2% (15.9%) | 28.9% (30.8%) | 47.0% (48.8%) | 65.4% (64.4%) |

The bar itself: on 4,921 sessions and 13 trials the length gate needs an observed Sharpe of 0.80 at 95% confidence and 0.62 at 80%. The documented DSR gate asks for about the same 0.62, so before the change the length gate alone decided and the documented tier gave no relief.

What the change costs: the first column. A worthless book that calls itself documented gets past luck more often than before, so the tier has to be earned (at least two independent out-of-sample studies of the same mechanism, with notes in `knowledge/papers/`; that rule is unchanged).

What this leaves out: the cost, correlation and spanning-alpha gates and the kill checks. Every rate is an upper bound for the whole review.

Method: 21-day blocks of the daily returns over cash of run `d8cba4eb`, the mean moved to the true Sharpe, judged by the repo's own functions. On 120 of the cases the review's own code was asked as well and gave the same answer each time. Rebuild: `PYTHONPATH=. python scripts/g124_length_tier.py`.

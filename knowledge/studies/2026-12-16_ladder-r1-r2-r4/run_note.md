# G144 run note: how rungs R1, R2 and R4 are run (committed before any rung runs)

Research lead's goal G144 (2026-12-16 ~11:30). The owner typed "现在跑" to "R1、R2、R4 现在跑吗？".
The plan is IDEA-096's plan, `../2026-12-16_eda_modular-book/eda_plan.md` §5, with the §7 amendment
(ex-ante module streams; R4's target fixed at 10%; a common ex-ante level).
R3 and R5 are not run (lead: R3 would lean on the falling-rates tailwind of the training years; R5 comes later).

The plan leaves the points below open. They are fixed here before any rung is run and are not changed after the results.

## Inputs

- **Families.** EQ, DURATION, CREDIT, COMMOD, GOLD.
- **Module weights.** The ex-ante module weights of `../2026-12-16_module-profiles/results/module_holdings.csv.gz`. Each module is held at month-end and sized at 0.10 / its trailing 63-session volatility. DURATION is TERM and TIPS at equal risk.
- **Estimation streams.** The ex-ante daily streams in `results/streams.csv.gz` of the same folder.

## Allocator per rung (refit once a year, walk-forward)

- **Refit dates.** At the last session of year $y-1$ each rung estimates from the trailing 252 sessions of the five family streams. It holds the family weights $w_j$ (sum 1) for year $y$. Month-end targets rebalance to them.
- **R1.** $w_j \propto 1/\hat\sigma_j$.
- **R2.** Equal risk contribution on the covariance, shrunk by Ledoit-Wolf (2003) toward constant correlation, solved with `alpha_research.portfolio.allocator.erc_weights`.
- **R4.** R2's weights with the drawdown floor below.

## From family weights to the book (same for every rung, the books' order)

1. **ETF targets.** At each month-end $t$: $x_t = \sum_j w_j H_{j,t}$, where $H_{j,t}$ is module $j$'s ETF weights.
2. **Level.** $k_t = 0.10/\hat\sigma_t$, where $\hat\sigma_t$ is the annualised volatility of $x_t$ applied to the trailing 63 sessions of ETF returns, using data to that close only.
3. **Gross limit.** The factory's 1.5x gross limit, as in the books. If $\sum|k_t x_t| > 1.5$, scale to 1.5; the rest goes to cash. Every bind is counted. The books' 25% per-ETF limit is not applied (the lead named the gross limit only).
4. **Trend score.** Each ETF is multiplied by its trend score $g_{i,t}$ (the books' gate); the cut goes to cash.
5. **STRESS.** The VIX `deep` alarm moves credit to IEF for 20 sessions.
6. **Drawdown rule.**
   - R1, R2: the factory tiers (−10% halve, −20% flat).
   - R4: the continuous floor **instead of** the tiers. Exposure on day $t+1$ is
     $m_t = \mathrm{clip}\big((W_t - 0.9M_t)/(0.1\,W_t),\,0,\,1\big)$, with $W$ the R4 book's own NAV and $M$ its running peak.
     This puts the plan's "∝" on a scale where the full target sits at a new high and nothing is held at −10%.
     Its daily changes pay 6 bp per unit of gross traded.
     Because the level is common to every rung (§7.3), R4 differs from R2 only by this floor.

Steps 1-5 run through the bench's daily loop (costs as the books; leverage pays cash + 1.5%).

## Test

- **Test years.** 2010 to 2021 (twelve). Every rung starts flat on 2010-01-04, and the tiers and floor start fresh there.
- **Reading.** Excess over cash: Sharpe, maximum drawdown, Calmar.
- **2008.** A separate run of the same rules from 2008-01-02 to 2009-12-31. It is outside the test years: the 2008 weights are fitted on 2007. It is shown for the episode table only.
- **Promotion.**
  - Paired Sharpe gain ≥ 2 SE, with SE $=\sqrt{2(1-\rho)/12}$ and $\rho$ the two rungs' daily correlation. The maximum drawdown and the Calmar ratio must also be no worse.
  - R2 is tested over R1. R4 is tested over R2, the rung it is built on (R3 not run).
  - The chosen rung is R1 unless R2 passes. R4 is chosen only if it passes over the rung chosen below it.
  - R1 against R0 (the recorded book's rebuild) is shown for information. R0 is a check, not a rung.
- **Placebo (R4).**
  - Draw 200 block-bootstrap copies (blocks of 63 sessions, seed 0) of R4's exposure series $m$. Apply each copy to R2's returns with the same 6 bp.
  - R4's Sharpe gain over R2 must also exceed the copies' 95th percentile.
- **Counting.** Three trials (R1, R2, R4), each in `sandbox_log.jsonl` with `"trial": true`. The chosen rung's deflated Sharpe uses n = 3.

Nothing after 2021-12-31 is read.

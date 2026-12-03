<!-- 2026-12-03: created by researcher us-stocks-scoping, plan G44 (RF-TEAM, DX56 re-task). Committed before any recorded run. -->
# US single-stock scoping (G44): plan, fixed before any recorded run

Kind: study, non-trial. **No stock data is read, bought or downloaded.** No real return is paired with any
score. Every world is synthetic, and every parameter in [params.json](params.json) names its source or is
marked as our assumption.

Before this plan, `scope.py pilot` ran once with placeholder parameters (all five lenses 0.5% a month with a 5%
sd) to check that the code works and how long a world takes. No number from it is used.

## 1. Design defaults (they may change)

US-listed common stocks, large caps. A long-only book of 20, 30 or 50 names at $100k. Monthly rebalance on
21-session blocks, each name held at least one block. Few orders a month.

## 2. The worlds

- 500 and 1,000 names, 264 monthly blocks (22 years, like 2000–2021) after a 252-session warm-up. Shorter
  histories are the last 168 (from 2008), 120, 44 (a 2018-05 start) and 32 blocks (a 2018-05 start less the
  12-month score warm-up) of the same worlds.
- Daily return of a name = CAPM mean + beta × market + its industry (49 industries) + a firm part. Shocks are
  t(5). One GARCH(1,1) vol multiplier (α 0.08, β 0.90, as in G42) is shared by every part.
- Market, industry and firm vol come from the published variance decomposition in `params.json`. Firm vol differs
  across names and is correlated with beta.
- **Style risk.** Market, industry and firm risk alone make a sorted long-short book far calmer than the
  published ones, because real sorted books share style risk. Each lens therefore gets one extra common factor
  whose loading is the lens's own rank score at the rebalance. Its vol is set so that the strength-0 world's
  long-short spread has the published monthly sd. This is the main world. Two others are read next to it: no
  style risk ("clean", an upper bound for breadth) and half the style vol.

## 3. Lenses (price only; thesis first)

| id | score | thesis in one line |
|---|---|---|
| mom | 12-month return skipping the last month | slow reaction to firm news keeps winners winning (mispricing), with crash risk |
| high52 | price over its 252-session high | anchoring on the high delays the reaction to news near it (mispricing) |
| lowvol | minus the 252-session vol | leverage-limited and lottery-seeking buyers overpay for volatile names (both) |
| indmom | the industry's 126-session return | industry news diffuses slowly across its members (mispricing) |
| resmom | 12-1 sum of industry-adjusted daily returns over its sd | the same under-reaction with the industry and market bet removed |

Short-term (one-month) reversal is left out: it needs turnover that a one-month minimum hold and few orders do
not allow. Value, quality and earnings signals are left out: they need fundamentals.

Each lens is ranked across all names ("raw") and within industry. Industry momentum is raw only.

## 4. Plausible IC

- Taken from the paper and table named in `params.json`: the long-short **CAPM alpha** a month where that table
  reports it, else the mean return (the null world is CAPM, so the alpha is the departure to plant), formed on
  tails of share $q$.
- Converted linearly in the normal score:
  $IC = \alpha_{LS} / \big(\sigma_{xs} \cdot 2\varphi(\Phi^{-1}(1-q))/q\big)$, where $\sigma_{xs}$ is the one-month
  cross-sectional sd implied by the variance parameters (0.092 with these).
- **Then halved**, as in G42 (McLean & Pontiff 2016).
- G42's other rule, $IC \approx SR/\sqrt{12N}$, is not used here: it counts every name as an independent bet,
  which is wrong for hundreds of stocks with shared style risk.

## 5. Test and read (as decided for G42)

1. IC test: mean rank IC over blocks (within-industry ranking: against industry-demeaned forward returns),
   Newey–West t, lag 2.
2. Book test: long-only top 20 / 30 / 50 names, equal weight, against all names equal weight; spanning-alpha HAC
   t, lag 21.
3. Bar: the 95th percentile of the same statistic in the lens's own 200 strength-0 worlds (null-centred).
4. **Calibrated reading** (the one that counts): the planted k is set so that the realised IC gain over the null
   equals the plausible IC (gain measured on 40 worlds), then 200 new worlds. Also run at twice that k, and at
   plausible IC with half the style vol.
5. Pass = both tests above their bars. Power = share of the 200 worlds, Wilson 95% interval. A lens is
   **powered** at 0.20 or more with a 30-name book; the history it needs is the shortest window where it is.

Breadth: $B = 1/\overline{\text{var}(IC_t)}$ over the strength-0 worlds, per lens and ranking, to compare with
G42's 14 (ETFs across classes) and 48 (within class).

## 6. Orders, costs, transfer

On 40 strength-0 and 40 calibrated worlds per lens, ranking and size, with books of 20, 30 and 50 names:

| rule | when a name leaves | trimming of kept names |
|---|---|---|
| rebalance_all | it drops out of the top m | every month back to equal weight |
| swap_only | it drops out of the top m | none; entries share the cash from exits |
| buffer | it drops below the top 20% of names | none |
| buffer_band | it drops below the top 20% of names | only when more than 50% off its target weight |

Reported: orders a month; one-way turnover a year; commission a year on IBKR Fixed and Tiered, from the repo's
cost model (`alpha_research/backtests/costs/ibkr.py`) with checked rates and drawn share prices; gross alpha
against the all-names book; net of commission and of a half-spread of 2, 5 and 10 bp per side; the transfer
coefficient (cross-sectional correlation of active weights with the score).

## 7. Known limits, stated before the runs

- One factor structure with constant loadings; planted effects linear in rank and constant in time; no decay, no
  momentum crash beyond t(5) style shocks.
- No delistings, mergers or index changes in the worlds.
- Style risk loads on the raw score only, so within-industry ranking removes industry risk but no style risk. Real
  neutralised sorts are probably calmer; the half-style read brackets that.
- Published spreads are older than the worlds' window and often from all stocks, not only large caps.
- Costs leave out market impact (small at $100k in large caps) and tax.

## 8. Plausible ICs these parameters give (written before any recorded run)

| lens | source universe | $q$ | published, %/month | spread sd, %/month | plausible IC (halved) |
|---|---|---|---|---|---|
| mom | US very large, VW, 1972-2011 | 1/3 | 0.50 (alpha) | 4.7 | 0.0125 |
| high52 | all US stocks, EW, 1963-2001 | 0.30 | 0.45 | 4.8 | 0.0106 |
| lowvol | US large caps, EW, 1986-2006 | 0.10 | 1.15 (alpha) | 10.1 | 0.018 |
| indmom | all US stocks, EW, 1963-2001 | 0.30 | 0.45 | 2.8 | 0.0106 |
| resmom | all US stocks above $1, 1930-2009 | 0.10 | 0.90 (alpha) | 3.6 | 0.014 |

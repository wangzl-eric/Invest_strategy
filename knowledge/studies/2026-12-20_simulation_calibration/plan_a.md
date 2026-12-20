# Plan, part A: what our three pass chances rest on (G177)

*2026-12-20, researcher session rf-team-g160-bond-state. Committed before any number of part A was made. Anything added later
is marked post hoc. Part B gets its own plan.*

## 1. The question

A pass chance is the share of made-up histories in which the test passes. It carries two errors:

- **Counting error.** 2,000 histories give 12% to within about 1.5 points. More histories shrink it.
- **Assumption error.** If the made-up world is wrong, more histories give a precise wrong answer. This part measures that one.

Already known to me, so not blind: G127 12.3% / 11.8% (`prior.json`); 14.0% / 13.05% with my seed; 11.35% / 10.35% without the
Treasury premium; 38% / 37% at the papers' full numbers, 2.3% / 1.5% at half. IDEA-105 5.8% (8.5% averaged over its error).
IDEA-100 5.6%, 4.3% to 11.9% over its own candidate priors.

## 2. G127: a generalised copy of `chances.py`

`worlds.py` makes histories. With every assumption at its base value it must return **the same numbers as `chances.py`**, history by
history. `fastbook.py` is the frozen book and judge computed for many histories at once. It must match `book.py` to 1e-9 in weekly
returns, and in every check, on histories from every kind of world used. Otherwise nothing is reported.

| assumption | base in `chances.py` | range | why this range |
|---|---|---|---|
| `share`: how much of the papers' numbers holds | 0.75 | 0.5 to 1.0 | 1.0: the window lies inside the papers' samples. 0.5: a smaller build in data that papers could pick from |
| `stocks_prem`, times the paper's number | 1 | 0.5 to 1.5 | one standard error of a Sharpe measured on 45 years is 0.15, about 0.4 of 0.38 |
| `treasury_prem`, same | 1 | 0 to 1.5 | 0: bonds lost to cash from 1950 to 1981 (plan.md section 5); same error |
| `basket_prem`, same | 1 | 0 to 1.5 | 0: Erb and Harvey (2006), the average future earns about nothing |
| `drift`: size of the slow drifts a trend follows | 1.0 | 0.75 to 1.25 | 1.25: plan.md itself cites a trend Sharpe of 1.70 and 0.96 in the 1970s and 1980s, more than the simulation gives. 0.75: the same cut |
| `half_life` of the drifts, weeks | 26 | 13 to 52 | trend rules are documented for 1 to 12 months |
| `own_drift`: do single markets trend on their own news | 1 | 0.5 to 1 | 0.5: trends come more from what markets share |
| `tail`: degrees of freedom of weekly shocks | 6 | 4 to 30 | 4: single futures; 30: near normal |
| `clustering`: standard deviation of log volatility (half-life 13 weeks, one for all markets) | 0 | 0 to 0.5 | volatility is known to cluster; 0 is the one value we know is wrong |
| `stock_bond` correlation | 0.3 | -0.3 to 0.6 | both signs occur in the literature by era |
| `stock_commodity` correlation of the shared commodity part | 0 | -0.3 to 0.5 | about zero before 2004, higher after |
| `common`: volatility of the part all futures share | 0.06 | 0.03 to 0.10 | round number in `chances.py` |
| `crisis`: share of weeks in a crisis state (mean stay 8 weeks; volatility doubled, stocks and commodities fall together, correlation 0.6) | 0 | 0 to 0.10 | correlations rise in bad times |
| `crash`: one-week falls in stocks a year (12% each, mean paid back so the premium is unchanged) | 0 | 0 to 0.3 | stocks have a negative skew; none is in `chances.py` |
| `regime`: premia switch between zero and double, mean stay 8 years | off | off or on | premia are not constant by decade |

Fixed by the design and therefore no source of error in the chance: cost (the run charges 10 bp a side whatever happens), start dates,
number of contract rolls, checks, count 1.

**A point about `share`.** It scales the drifts, and a trend earns more than in proportion to them. So "three quarters of the papers' numbers"
may mean far less than three quarters of the trend's Sharpe. I report the trend sleeve's Sharpe at each share, and one
extra row, `trend_matched`, where the drift is set so that the trend's own Sharpe is three quarters of its full-size value.

**Range check.** `measure.py` reads second moments only (volatility, tails, clustering, correlations; **no mean, no Sharpe, no trend**) of
the same series from 1993-01-01 to 2021-12-31, weekly, in three parts (1993-2001, 2002-2011, 2012-2021). If a part falls outside a
range above, the range is widened to hold it and the page says so. Nothing from 1970 to 1992 is read.

**Done 2026-12-20, before any pass chance:** [`measure.json`](results/measure.json). Three ranges were too narrow and are widened by this rule:
`stock_bond` down to -0.45 (measured -0.42 in 2002-2011), `stock_commodity` up to 0.65 (0.61 in 2012-2021), `common` up to 0.14
(0.132 in 2002-2011). Shared clustering measures 0.12 to 0.19, inside 0 to 0.5.

## 3. Runs for G127

- *One at a time:* each assumption at its low and high end, the rest at base, 4,000 histories, the same random numbers as the base, so
  the difference is far more precise than either level.
- *Together:* each assumption at the end that lowered the chance, all at once; then each at the end that raised it.
- *All uncertain:* 300 sets, each assumption drawn evenly from its range and independently (`regime` on with chance one half), 400
  histories each. The spread of the pass chance over sets, after taking out counting error, is the honest uncertainty.
- *Nothing pays:* all premia and drifts zero, in the base world and with `tail` 4, `clustering` 0.5, `crisis` 0.10, `crash` 0.3, `regime`
  has no effect; 10,000 histories each, one at a time and together.
- *Wrong reason:* premia pay and nothing trends, same worlds. The book then has no edge over its parts, so a pass is also a false one.

**How I will read it, fixed now.** From the *all uncertain* run, novel tier, count 1:

- at least 80% of the sets have a chance of 10% or more → "safely above";
- at most 20% → "below";
- otherwise → "cannot tell". The share of sets is reported whatever it is, with the mean and the 10th and 90th percentile.

## 4. IDEA-105 (block bootstrap, 5.8%) and IDEA-100 (formula, 5.6%)

IDEA-105, the simulator of `holdout_power.py` with its own rule, level 0.0352 and 57 months:

| assumption | base | range |
|---|---|---|
| shrink of the EDA's mean | 0.5 | 0.25 to 1.0 |
| error of the mean (standard error 0.457% a month) | off | off or on |
| source of the months | half and half | pysystemtrade only, CME only |
| block length, months | 6 | 1 to 12 |
| share of down months | as drawn (about a third) | 0.25 to 0.45 |
| spread of the months | 1 | 0.75 to 1.33 |
| 2022 with two thirds down months | off | off or on |

IDEA-100, $P = \Phi(S\sqrt{T} - 2)$ with $S$ 0.187 and $T$ 4.885 years. It assumes normal and independent returns and a known $S$. I replace
it by weekly simulation of the same rule, $t \ge 2$:

| assumption | base | range |
|---|---|---|
| $S$ | 0.187 | 0.13 to 0.37 (the candidates in its own `prior.json`) |
| error of $S$ (26 years behind it, so 0.20) | off | off or on |
| tails, degrees of freedom | normal | 4 to normal |
| clustering, as above | 0 | 0 to 0.7 |
| weekly autocorrelation (credit is slow to price) | 0 | 0 to 0.2 |
| negative jumps, one a year, three weekly standard deviations, mean paid back | off | off or on |

For both: one at a time, together, all uncertain (300 sets, 1,000 histories) and the false-pass rate at zero effect, read by the same 80 / 20 rule.

## 5. What this part cannot show

- It cannot say which world is true. A range is as good as the list above; an assumption nobody thought of is not in it.
- Even draws over a range are my choice, not a measurement. They show how far reasonable people can differ.
- Whether the method is right on average is part B's question.

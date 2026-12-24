# EDA plan — IDEA-115 profitable companies instead of the whole market (G289)

*Written 2026-12-24 by a workflow agent (G289). Commit this file **before** running any data (DX42, design §3a step 3).
Anything added after the first data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30; the Ken French factors end two
months earlier, because the library prints with a lag and the clock is the same. A P7 look reads the training period only,
to 2021-12-31 (DX52).*

## 0. Known before any run, disclosed

- **This is an old idea.** "Quality + Safe-Haven" was approved for research on 2026-03-17 in the frozen tracker and marked
  for revision on 2026-03-18. The audit noted QUAL's beta of 0.97 and a price-earnings ratio of 27.8. It was never run.
- **Seen here before.** The thinning-premia page (2026-12-22) read the monthly profitability factor: +3.3 points a year from
  1963-07 to 2010-12, +1.1 (t 0.4) from publication to 2016, +3.6 (t 1.4) since 2017. The equity-fund comparison
  (2026-12-23) read QUAL among 31 funds and gives it a beta of 0.84 and an R² of 0.71 against the average of those funds.
- **Known from outside, not from our data.** QUAL fell more than the S&P 500 in 2022. The profitability factor did very well
  from 2000 to 2002. Both are common knowledge, so the rows below about 2000 to 2002 and about rising rates are not blind.
- **Papers.** Novy-Marx (2013) and Harvey and others (2019) are quoted second hand (see the card). Neither was opened.
- **A sceptic's objection, taken as the first question.** Without a short side QUAL is mostly the market again.

## 1. Definitions, fixed here

- **Market** $M_t$: `Mkt-RF`, 3-factor files. **Cash**: `RF` for the factor, FRED 3-month bill for the funds.
- **Factor** $F_t$: `RMW`, profitable minus unprofitable firms, half of each side in small firms. Zero-cost, before trading costs.
- **Factor without the market**: $e_t = F_t - \hat\beta M_t$, $\hat\beta$ from one regression over the months shown (whole window,
  or the decade when the table is by decade). It uses the whole window, so it describes and cannot be traded.
- **Active return of QUAL**: $a_t = (R^{QUAL}_t - C_t) - \hat\beta_Q (R^{SPY}_t - C_t)$, $\hat\beta_Q$ over the whole window.
- **Large technology firms**: XLK minus SPY. **Story stocks**: IWO minus IWN (small growth minus small value).
- **Worst tenth of months**: the tenth of months with the lowest market return, of the window in use.
- **Months**: calendar months. Every monthly regression is repeated with months that run from the 10th session to the next
  month's 10th session, so that no loading rests on the month-end.
- **Junk rally**: a month in which the market gains 5% or more, begun with the market at least 15% below its highest
  month-end of the past twelve months. **Mania**: fixed dates, 1998-10 to 2000-02 and 2020-04 to 2021-01.
- **Bonds fell with stocks**: SPY and IEF both down in the month, from 2002-08. **Inflation above 3%**: CPI, twelve months.
  **Fed raising / cutting**: monthly average federal funds rate up / down by more than 0.25 points over three months.
- **Base book**: M-010, daily, from the saved file of the 2026-12-12 study. It is read, not run again.
- **Same volatility**: 10% a year, whole window, for display.

**Withheld on purpose.** The average return of QUAL over the market is what the declared look measures. No table, chart or
printout gives QUAL's average, yearly or cumulated return over SPY, its Sharpe ratio beside SPY's, or the constant of a
regression of QUAL. What is shown for QUAL: betas, loadings, R², volatility, named falls, and its return in named states of the
same month without the complement, so that the average cannot be put together.

## 2. Economic chain

- **Who:** buyers of story and lottery stocks overpay for firms without profits. Many funds may not sell such firms short.
- **Pressure:** in a panic this money is withdrawn first and goes to firms that can pay their own way.
- **Trace:** the factor moves against story stocks, and gains when the market falls. If a fund of profitable firms takes the
  other side, its return over the market moves with the factor, and not merely with large technology firms.
- **Returns:** after the market is taken out, the factor pays across decades and not only from 2000 to 2002; QUAL earns more
  than SPY at the same beta.

## 3. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `short_side_is_story` | who | The unprofitable side behaves like lottery stocks: it swings more than the market and moves with small growth firms | Factor's market beta, 1993-01 on; correlation of factor and IWO minus IWN, monthly, 2000-08 on | beta below 0; correlation below −0.3 | beta zero or above, or correlation zero or above | descriptive |
| `gains_in_a_panic` | pressure | Money goes to earning firms when the market falls | Factor in the worst tenth of months, raw and after its beta; mean, median, share of months above zero | mean and median above zero, also after the beta | mean or median after the beta at or below zero | descriptive |
| `fund_holds_the_factor` | trace | QUAL is on the other side of the overpriced firms | QUAL's excess return on market, factor, SMB, HML; loading, its t, and what the factor adds to the R² of the active return | loading 0.15 or more, factor adds 5 points of R² or more | loading below 0.15, or the factor adds less than 5 points: QUAL barely holds the factor | descriptive |
| `not_just_technology` | trace | What moves QUAL against the market is profitability, not large technology firms | R² of the active return on XLK minus SPY alone, on the factor alone, and on both; before and after the index rule changed (2015-09) | the factor explains more than technology | technology explains more than the factor and the factor adds less than 5 points to it | descriptive |
| `pays_beyond_2000_02` | returns | The factor pays after the market is taken out, across decades | $e_t$ by decade, by year, and without 2000-01 to 2002-12; mean, t, at equal volatility | above zero in at least three of the four stretches 1993–99, 2000–09, 2010–19, 2020–25 | without 2000 to 2002 the mean is at or below 1% a year | descriptive |
| `softens_the_base_book` | returns | It changes what the base book fears | In the base book's worst tenth of months from 2014-01: QUAL, SPY and a SPY position of QUAL's beta; same in months when bonds fell with stocks | QUAL loses less than SPY of the same beta in most of them | QUAL loses as much or more in at least half of them | descriptive |
| `qual_against_same_beta` | returns | QUAL earns more than SPY of the same beta | P7-1, §4; not run by this agent | above zero | mean at or below zero | predictive |
| `junk_rally` | failure: `bear_rebound` | After a deep fall the weakest firms jump most | Factor in junk-rally months (rule in §1), all listed with dates; and by the `bear_rebound` proxy at month-end, same month | negative, 2009-03 to 2009-05 among the worst | zero or above: the feared failure does not show | descriptive |
| `mania` | failure: not measurable (no sentiment series) | Firms without profits lead for a year or more | Factor over the two fixed stretches, cumulated, and its worst fall | negative in both | above zero in both | descriptive |
| `dear_quality` | failure: not measurable (no valuation in the lake) | The holder pays for quality in advance | Nothing is computed. The gap is named; HML's loading of QUAL says only whether it leans to dear firms | loading below zero | nothing refutes it here: reported as undecided | descriptive |
| `rates_up` | failure: `rates_rising` | Dear, large, profitable firms are marked down when long rates jump | QUAL's active return in months with the proxy on at month-end, listed for 2022; the factor in the same months | QUAL negative, factor not | QUAL above zero | descriptive |
| `after_publication` | failure: `post_2021` | Known and bought, the gap closes | $e_t$ from 2013-07 on and from 2021 on, beside before | smaller | larger than before | descriptive |

**One calculation that uses no return of QUAL:** the fund's loading times the factor's average, in points a year, is what the
factor would hand to the fund if the loading were all there is. It sizes the prize without reading what QUAL earned.

## 4. P7 predictive looks (counted; one of at most three)

- P7-1: Does QUAL earn more than a SPY position of the same beta, month by month, from the fund's first full year to 2021-12, horizon 21 sessions, time_series

**Exactly.** At the last session of month $m-1$, $\beta_m$ is the slope of QUAL's daily excess return on SPY's over the 252
sessions that end one session before. The month's difference is
$d_m = (R^{QUAL}_m - C_m) - \beta_m (R^{SPY}_m - C_m)$, with monthly returns compounded from daily total returns and $C_m$ the
bill rate. QUAL's first bar is 2013-07, so the first month with 252 past sessions is about 2014-08; the last is 2021-12. The
statistic is the mean of $d_m$ and its t (months are treated as independent; a Newey-West t with three lags is shown beside
it). Before costs; QUAL's fee is already inside its price. Reported with it, under the same count: the volatility of $d_m$, the
yearly sums, the mean without its best year, the largest fall of the cumulated difference, and the mean in SPY's worst tenth
of months.

It counts as a look because it reads what the candidate earned. It is written in `run_looks.py`, which refuses to run without
`--record`. **This agent does not run it.**

## 5. Recommendation rules (economic sense, not power)

1. `fund_holds_the_factor` refuted → **close**: the fund is the market with another name. With the failure review.
2. `pays_beyond_2000_02` refuted → **close**: the gain is one episode.
3. Fund and factor stand, but the fund's share of the factor is worth less than half a point a year, or it does not soften the
   base book → **narrow**: say in which use it could still matter, or name the missing short side.
4. Fund and factor stand and the base book's fear changes → **proceed**: the look may be released.
5. The factor says something about the market's state but the fund adds nothing → **conditioner**.
6. If the look is run later: mean at or below zero refutes the statement. A mean above zero with a t below 1 supports nothing.

## 6. Standard panels

- **P1 signal and input audit** — used: coverage, blanks and zero-return days of every fund and factor.
- **P4 events, regimes and change over time** — used: falls and recoveries, states of the same month, rolling beta and loading.
- **P8 redundancy** — used: correlation of the factor with market, size, value, investment, momentum; of QUAL's active return
  with those of USMV, SCHD, XLK.
- **P2 linear relation** — used: the regressions are the core of the page.
- **P3 tails** — used: worst days and months, and the factor in the market's worst tenth.
- **P5 multi-asset rotation** — not used: nothing is ranked, one fund replaces another.
- **P6 futures curve** — not used: no futures.

## 7. Not done here

No backtest, no timing rule, no stock-level data, no other quality measure, no search over funds. USMV and SCHD are read for
their loadings only. No return after a state is computed.

# EDA plan — IDEA-102 managed futures: volatility-scaled trend plus carry, long and short

*Written 2026-12-16 by researcher session spare-4 (lead goal G151; the owner by voice the same day: "CTA 可以怎么开始？",
"期货我们数据已经有了"). Commit this file **before** running any data (DX42). Anything added after the first data run goes
into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only, and **nothing after 2021-12-31 for any purpose** (training sandbox, DX136), stricter than the template's
2025-09-30. Every run is logged in `sandbox_log.jsonl`. The card says `confirmation: holdout_only`. Book-level reads on the
training years are logged and uncounted (DX136); a P7 look reads the training period only (DX52) and is counted in the
signal ledger, family `ts_momentum`.*

2022 is a known event, trend followers' best year in a decade. It is outside the training years, and every parameter below
is the textbook's (Carver 2015; pysystemtrade defaults), fixed here before any price is read. Data:
[the inventory](../2026-12-16_cta_start/data_inventory.md).

> **Amendment, 2026-12-16 evening, before any data was read** (lead goal G151 add-on 1). Owner decisions:
> - DX146 (by voice): one data vendor per test, no splicing of vendors across periods, so that data quality is never
>   confused with signal quality. A second vendor appears only in a separate data-quality check on overlapping
>   instruments and dates, never counted.
> - DX147 (typed, "用 CME"): the CTA line uses CME settles (Databento) only.
>
> What changes:
> - The looks, the book-level checks and the frozen design for 2022 onward read CME settles only.
> - pysystemtrade moves to a data-quality section (§2b), reported apart and never counted.
> - The 2008 window goes (no CME data).
> - The power estimate is redone (§6).
>
> The first version of this plan (9ad83b9c) is in git history. No data had been read under either version.

## 0. Objects and definitions

**Universe (the only one, DX147):** CME settle chains `databento/futures_chain/cme/1d` and `cme_ext/1d`, signed off WARN.

| class | roots |
|---|---|
| equity | ES, NQ, RTY (from 2017-07), YM, EMD, NKD |
| bonds and short rates | ZT, ZF, ZN, TN (from 2010-10), ZB, UB, ZQ, SR3 (from 2018-05) |
| FX | 6A, 6B, 6C, 6E, 6J, 6M, 6N, 6S |
| energy | CL, NG, HO, RB, BZ |
| metals | GC, SI, HG, PL, PA |
| agriculture | ZC, ZS, ZW, KE (from 2013-12), ZM, ZL, ZO, ZR, LE, HE, GF |

- That is **43 roots**. SDA (S&P dividends) is not a price-trend market and is out. The inventory and the card said 45;
  the count is 43.
- A root enters the book once it has 256 sessions of history.
- **Book start:** the first month-end at which every class has at least two roots with 256 sessions, expected in
  2011-06. Scores and book returns run from there to 2021-12-31, about 127 months.

**Returns:** `alpha_research.quant_data.futures.continuous` on the CME chain, which is the return of the contract held
overnight, dated on its session.
- `futures_returns` is **not** used for CL, NG, HO and RB, because before 2010-06 it splices EIA history (a second
  vendor). The CME-only continuous series is read instead.
- Back-adjusted levels for the trend forecasts: the Panama-adjusted CME continuous price.

**Volatility:**
- $\sigma_i$ = EW standard deviation of daily returns, span 35 sessions, annualised by $\sqrt{256}$ (Carver).
- Price volatility = $P_t\,\sigma_i/16$ a day.

**Trend:**
- $\text{EWMAC}(f,s) = (\text{EMA}_f(P) - \text{EMA}_s(P)) / (P_t\,\sigma_i/16)$, for $(f,s)$ = (16, 64), (32, 128),
  (64, 256).
- Times the fixed scalars 7.5, 5.3 and 3.75, each capped at ±20.
- Trend forecast = their mean.

**Carry:**
- Annualised roll yield $c = (P_{1} - P_{2})/P_{2}$ ÷ (years between their expiries), from chain ranks 1 and 2 (the
  liquid months of `contracts.yaml`), over $\sigma_i$.
- Smoothed EW span 90, times 30, capped at ±20.
- Positive means backwardation (a long position is paid).

**Combined forecast:** $F = 1.2 \times (0.6 \times \text{trend} + 0.4 \times \text{carry})$, capped at ±20.

**Positions:**
- Notional weight $w_i = (F_i/10) \times b_i / \sigma_i$, where $b_i = 0.10$ × (1/live classes) × (1/live roots in
  the class).
- Signals at the close of $t$, held from $t+1$.
- Trade only when the target differs from the current weight by more than 10% of the weight at $F = 10$.

**Costs (CME only, written plainly):**
- Per unit of notional traded: one tick over the price, plus the IBKR per-contract fee over the contract value
  (`contracts.yaml`, `backtests.native.futures.FuturesTerms`).
- Each roll trades the position twice.
- No exchange or regulatory fees beyond the IBKR fee, no market impact, and margin interest at the default rate.

**Comparison scale:** every book is also shown scaled ex ante to 10% volatility ($0.10/\hat\sigma_{63}$ at each
month-end, held the next month), as the base book's modules are.

**Variants read beside the book** (same rules, logged, uncounted): trend only, carry only.

**Crisis windows inside the data** (IDEA-100's set without 2008, which has no CME data):

| # | window |
|---|---|
| 1 | 2011-07-22 to 2011-10-03 |
| 2 | 2015-08-17 to 2016-02-11 |
| 3 | 2018-10-01 to 2018-12-24 |
| 4 | 2020-02-19 to 2020-03-23 |

**What dropping 2008 costs.**
- 2008 is the year that made trend following's name as crisis alpha: in the published record it was the strongest year
  of the last three decades for trend followers.
- Without it, the claim that the book pays in equity crashes rests on four windows. In those windows trend followers'
  published results were mixed (2018-Q4 and early 2020 were hard for many).
- So the data cannot show the property that matters most for a base-book diversifier. A positive result here is weaker
  evidence of crisis alpha than the literature's, and a negative one does not refute it.

## 1. Economic chain

- **Who:** investors who react slowly to news, and hedgers who pay to shed price risk (producers short commodities,
  pension funds long bonds).
- **Pressure:** slow reaction makes price moves continue for months. Hedging demand keeps futures away from expected
  spot by the premium paid.
- **Trace:** returns are positively autocorrelated at 1-12 months (variance ratios above 1) in every class. The roll
  yield is persistent and lines up with hedgers' net positions.
- **Returns:** a long/short book on the trend and carry forecasts earns a positive return after costs, and diversifies
  a long-only book in its down months.

## 2. Implications

All descriptive except §4. Monthly statistics use Newey-West (3 lags). Every count carries its denominator. All rows read
CME settles only, 2010-06 to 2021-12 (book rows from the book start).

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `slow_reaction` | who | prices continue over months in every class | variance ratios VR(3), VR(6), VR(12) of monthly returns per root (Lo-MacKinlay robust z), median per class | median above 1 in at least 4 of 6 classes | median ≤ 1 in 4 or more classes | descriptive |
| `hedgers_pay_carry` | pressure | hedgers' positions line up with the roll yield | monthly correlation of CFTC commercial net positions (% of open interest, `official/positions/cftc_cot`) with the carry forecast, per root with a COT match | negative for commodities, median below 0 | median ≥ 0 | descriptive |
| `carry_persists` | trace | the roll yield is a slow state | first-order autocorrelation of the monthly carry forecast per root; share above 0.5 | most roots above 0.5 | most below 0.5 | descriptive |
| `costs_and_turnover` | trace | the book is tradable at our costs | turnover (notional a year) and cost (% of capital a year) per class | cost below 1% a year | cost above 2% a year | descriptive |
| `book_vs_r1_down_months` | returns | the book diversifies the base book when it falls | monthly correlation and beta of the scaled book with R1 (M-070, G144's saved daily, 2010-2021), in R1's down months and in all months | ≤ 0 in R1's down months | above +0.3 in R1's down months | descriptive |
| `crisis_windows` | returns | the book earns in equity falls | the scaled book's return and drawdown in the four windows of §0 | positive in at least 2 of 4 | negative in 3 or more of 4 | descriptive |
| `short_bonds_in_bond_bears` | returns | unlike the base book, it can be short bonds | share of the bond class's risk held short, and the class's return, in the training bond sell-offs 2013-05 to 2013-09, 2016-07 to 2016-12, 2017-09 to 2018-10 | mostly short within 2 months of each start | long through all three | descriptive |
| `trendless_years` | failure:trendless | ranges weaken the forecasts and the book | mean absolute trend forecast by year, and the scaled book's return by year; 2011-2013 and 2016-2019 against 2014-2015 and 2020-2021 | lower in those years | not lower | descriptive |
| `reversals` | failure:vol_spike | sharp reversals hurt before the signals flip | the scaled book's return over the 10 sessions after each `vol_spike` onset, against all 10-session windows | lower | not lower | descriptive |
| `crowding` | failure:crowding | crowded positions exit together | correlation of CFTC non-commercial net positions with the book's position per root; the book's return in months when that position fell most (bottom decile of changes) | lower when the crowd exits | not lower | descriptive |
| `carry_crash` | failure:high_vol | carry unwinds in risk-off | the carry-only variant's return on `high_vol` days against others, annualised | negative | not lower | descriptive |
| `bear_rebound` | failure:bear_rebound | the trend is still short when stocks rebound | the equity class's return on `bear_rebound` days against others | negative | not lower | descriptive |

## 2b. Data quality: a second vendor on the same roots and dates (DX146; reported apart, never counted, never spliced)

pysystemtrade (`pysystemtrade/futures_chain/pst/native`, WARN, DX120) against the CME settles on the same roots and the
same dates, 2010-06 to 2021-12. Pairs:

| pysystemtrade | CME |
|---|---|
| US2 | ZT |
| US5 | ZF |
| US10 | ZN |
| US20 | ZB |
| SP500 | ES |
| NASDAQ | NQ |
| GOLD | GC |
| SILVER | SI |
| COPPER | HG |
| CRUDE_W | CL |
| GAS_US | NG |
| EUR | 6E |
| JPY | 6J |
| CORN | ZC |
| SOYBEAN | ZS |
| WHEAT | ZW |

P1 lists which pairs exist under these codes. For each pair:
- daily return correlation at lags −1, 0 and +1;
- mean absolute difference of daily returns;
- roll-date mismatches (days where one vendor rolls and the other does not);
- bad prints (a daily return beyond 10 standard deviations in one vendor and not the other).

This section feeds no look, no book and no recommendation. It says whether pysystemtrade could later serve a separate
test of its own, as a whole vendor, never spliced.

## 3. Standard panels

- **P1 signal and input audit** — required:
  - the 43 roots with first and last dates, and the book start;
  - the share of days without a rank-2 contract;
  - forecast distributions (share at the ±20 cap);
  - the realised volatility of the unscaled book;
  - §2b's results, reported apart.
- **P4 events, regimes and change over time** — required:
  - the scaled book's growth curve from the book start to 2021-12-31, with trend only, carry only, R1 and SPY;
  - the four crisis windows;
  - returns by year and by class;
  - the failure rows.
- **P8 redundancy** — required:
  - correlation of the book with R1, SPY and G143's TREND timing module (M-065);
  - correlation with [IDEA-067](../../reports/IDEAS.md#idea-067)'s carry ranking where it was recorded.
- **P2 linear relation** — used: betas on SPY and IEF of the scaled book, monthly, NW.
- **P3 tails** — used: the book's mean return in SPY's worst 10% months.
- **P5 multi-asset rotation** — not used: the forecasts are per root, not ranks.
- **P6 futures curve** — used: the carry definition and `carry_persists`.

## 4. P7 predictive looks (counted; at most 3)

Family `ts_momentum`, evidence `documented`. All three looks read CME settles only. Each is time series, pooled within
roots (`pooling: pooled_within`): the score at each month-end against each root's return over the next 21 sessions
divided by its annualised volatility. Scores from the book start (about 2011-06) to 2021-12-31.

- **P7-1:** does the trend forecast (mean of the three EWMACs) predict the next month's risk-adjusted return? CME, 43
  roots. Horizon 21 sessions, time_series, pooled_within.
- **P7-2:** does the carry forecast (ranks 1 and 2) predict it? CME, 43 roots. Horizon 21 sessions, time_series,
  pooled_within.
- **P7-3:** does the combined forecast predict it? CME, 43 roots. Horizon 21 sessions, time_series, pooled_within.

The book-level checks of §2 run after the three looks are recorded. They read the same forecasts' returns as a book, and
are descriptions, not further tests.

## 5. What the EDA will recommend (fixed now; the lead decides)

- **`spec`** (a book design for the single run on 2022 onward, on CME settles) if all of these hold:
  1. P7-1 has a positive slope with t ≥ 2.0;
  2. P7-3 has a positive slope with t ≥ 1.0;
  3. `costs_and_turnover` holds;
  4. `book_vs_r1_down_months` holds;
  5. `crisis_windows` holds.

  The spec is the card's sketch, unchanged, and keeps the carry leg only if P7-2 has a positive slope. A live CME settle
  source stays a blocker before the run.
- **`narrow`** if P7-1 holds but P7-2 does not: trend only. Or, if the book holds in some classes and not in others, the
  classes where it holds, named from the class table, with the cost of that choice stated.
- **`close`** if P7-1's slope is ≤ 0 or its t is below 1.0. A close goes through the failure review (G132) first.
- **Not a reason for any recommendation:** §2b's data-quality results.
- Whatever the outcome, `eda.md` states how many months and roots stand behind each number, that 2008 is not in the
  data, and that 2022 was not read.

## 6. Prior and power (redone for CME, 43 roots, about 2011-06 to 2021-12)

A pooled-within slope across correlated roots behaves roughly like the t-statistic of the equal-risk book, so
$t \approx SR_{book} \times \sqrt{\text{years}}$, with about 10.5 years from the book start.

**Prior for this window:** a diversified trend book's Sharpe ratio of about 0.2 to 0.3 before our costs.
- Published trend-follower index returns for 2011-2021 average only a few percent a year at 10-15% volatility.
- This is a prior from the published record, not from our data.
- The literature's long-run Sharpe of 0.7 or more is driven by decades this window does not hold.

**CTA's weak years are most of this window.**
- 2011, 2012, 2013, 2016, 2017, 2018 and 2019 (7 of 10.5 years) were flat or losing years for trend followers in the
  published record.
- The strong ones were 2014 and parts of 2010 and 2020, and 2010 is mostly warm-up.

Probability that P7-1 reaches t ≥ 2.0 (normal approximation):

| book Sharpe | expected t | P(t ≥ 2.0) | P(t < 1.0), the close line |
|---|---|---|---|
| 0.2 | 0.65 | **9%** | 64% |
| 0.3 | 0.97 | **15%** | 51% |
| 0.5 | 1.62 | 35% | 27% |
| 0.7 | 2.27 | 61% | 10% |

**Rough power at the prior: about 10-15%,** near the 10% pre-trial line (DX130).

**Open point for the lead, before any data.** With this power, the close line (t < 1.0) is reached about half the time
even if the premium is as weak as the prior says. A close on this window would therefore mean "not visible in 2011-2021
on CME", not "absent". This plan keeps the lines of the first version unchanged. Whether the close line should stay is
the lead's decision before the run, not after it.

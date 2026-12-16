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

> **Amendment 2, 2026-12-16 ~21:10, before any data was read** (lead goal G151 add-on 2). Owner decision DX148: the
> keep-or-close call rests on hedging ("Judge on hedging"), not on the trend look's t.
> - The three looks stay and are counted.
> - The t < 1.0 close line goes.
> - The rule in §5 is now whether the CTA book earns in the base book's down months.
> - §6 gives its false-pass rate and power, computed from R1's recorded returns and simulated CTA returns, not from CTA
>   data.

> **Amendment 3, 2026-12-17 ~01:10, before any CTA data was read** (lead goal G161). The owner asked which arm of the
> base book loses most. A re-read of G120's sleeves (2005-09 to 2021) puts commodities first in the book's 74 down months
> (−27.3 pp), and the COMMOD module alone has Sharpe −0.22 and max drawdown −66%. §2c adds a descriptive, uncounted
> side-by-side of the CTA's commodity sub-book and the base book's commodity sleeve. It changes no look, no rule and no
> threshold.

> **Amendment 4, 2026-12-17 ~01:45, before any CTA return was read** (lead decision A under G161).
>
> *Erratum (added 2026-12-17T01:26:37+08:00, after the data was read): the time above was an estimate; amendment 4's commit is 9edb79ec at 2026-12-17T01:08:17+08:00, before the first return read at 01:09:15 (sandbox_log.jsonl). Nothing else in the plan changed.*
>
> Only prices'
> coverage, volatility and forecasts had been read. Under the §0 sizing, ZQ (30-day fed funds) needed up to 68×
> notional and SR3 up to 8×, and the book's median gross notional was 6.6×, almost all of it ZQ.
> **ZQ and SR3 leave the universe:** the book, the three looks and every check. **41 roots**; the bonds class is ZT,
> ZF, ZN, TN, ZB and UB. The lead's reasons:
> - front-month short-rate futures at the zero bound carry almost no risk (median volatility about 0.05% a year), so
>   inverse-volatility sizing turns them into leverage on rare jumps;
> - practitioner CTAs trade short rates further out the strip or leave them out, and a per-root cap would add a new
>   parameter for no gain;
> - SR3 only starts in 2018-05;
> - ZQ and SR3 were also left out of the DX139 flow-feature sign-off.
>
> **Report, not a rule:** the page lists each root's median and maximum notional multiple, 2011-2021, and flags any
> root above 10× (ZT is the one to watch). The sizing does not change on the strength of that list.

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

## 2c. The CTA's commodity sub-book beside the base book's commodity sleeve (amendment 3; descriptive, uncounted)

**Two books, shown side by side, never merged into one book.** They come from two vendors: CME settles for the CTA, ETF
total returns for the base book (DX146).
- **CTA commodity sub-book:**
  - the combined forecast of §0 on the energy, metals and agriculture roots only, with the same construction;
  - risk budget 0.10 × 1/3 per class × 1/live roots in the class;
  - the same costs, scaled ex ante to 10% volatility ($0.10/\hat\sigma_{63}$ at each month-end, held the next month).
- **Base book's commodity sleeve:**
  - the COMMOD module stream, `../2026-12-16_module-profiles/results/streams.csv.gz` (G143, a recorded result);
  - shown as recorded, and also scaled ex ante to 10% the same way, so the two are on one scale.
- **Cross-check of the base-book side:**
  - the `none|commodity` sleeve contribution in `../2026-12-12_base_book_components/results/sleeve_contributions.csv.gz`
    (G120), on its own scale;
  - monthly correlation with COMMOD, and the share of months with the same sign.
- **Report**, each row for both books, months from the book start to 2021-12:
  - mean monthly return in R1's down months;
  - mean monthly return, Sharpe and max drawdown over the whole window;
  - return and max drawdown over the oil collapse, 2014-06 to 2016-02;
  - the monthly correlation of the two books.
- **No recommendation rests on §2c.** It answers the owner's question: does a long/short commodity book lose where the
  long-only sleeve loses?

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

- **P7-1:** does the trend forecast (mean of the three EWMACs) predict the next month's risk-adjusted return? CME, 41
  roots (amendment 4). Horizon 21 sessions, time_series, pooled_within.
- **P7-2:** does the carry forecast (ranks 1 and 2) predict it? CME, 41 roots. Horizon 21 sessions, time_series,
  pooled_within.
- **P7-3:** does the combined forecast predict it? CME, 41 roots. Horizon 21 sessions, time_series, pooled_within.

The book-level checks of §2 run after the three looks are recorded. They read the same forecasts' returns as a book, and
are descriptions, not further tests.

## 5. What the EDA will recommend (fixed now, DX148; the lead decides)

**The rule: does the CTA book hedge the base book?**
- **Base book:** R1 of the allocator ladder (M-070, G144), from the daily returns in its saved artifact
  (`../2026-12-16_ladder-r1-r2-r4/results/ladder_daily.csv.gz`, column `R1`), compounded to calendar months.
- **CTA book:** the combined book of §0, scaled ex ante to 10% volatility, compounded to calendar months.
- **Window:** 2011-06 to 2021-12, 127 months. R1 lost money in 57 of them. This count is read from R1's recorded
  returns, a recorded result and not CTA data.
- **Statistic:** $\bar c_{down}$ = the CTA book's mean monthly return in the months R1 lost money.
- **Test:** one-sided, $H_0: \bar c_{down} \le 0$.
  - A circular moving-block bootstrap of the (R1, CTA) month pairs, block 5 months (about $n^{1/3}$ for $n = 127$),
    2,000 draws, seed 20261216.
  - Each draw recomputes R1's down months and the CTA mean in them.
  - p = the share of draws with a mean ≤ 0.
- **`spec`** if p ≤ 0.10. The spec is the card's sketch, unchanged, on CME settles. The carry leg is kept only if P7-2
  has a positive slope. A live CME settle source stays a blocker before the run.
- **`close`** if p > 0.10. A close goes through the failure review (G132) first.

**Reported, each with its own numbers; none is part of the rule:**
- **(a)** the three looks P7-1, P7-2 and P7-3, slope, t and IC each;
- **(b)** the CTA book's mean monthly return in the months the base book's DURATION module (M-061, G143's
  `streams.csv.gz`) lost money, which is when rates rose. This is the owner's first question, earning when rates rise.
  52 such months in the window, counted from that recorded stream;
- **(c)** the four crisis windows of §0;
- **(d)** the trend look's t, with its power (§6);
- **(e)** the CTA book's mean in R1's up months and the down-minus-up difference with its bootstrap interval, so a pass from a plain premium can be told apart from a hedge;
- every §2 check, and §2b apart.

The rule's block length and window were fixed from the sample size and the data's start, not from what is known about
any year's CTA returns. Whatever the outcome, `eda.md` states that 2008 is not in the data and that 2022 was not read.

## 6. Prior and power

### The hedge rule (DX148)

Simulated with `hedge_rule_power.py` → `hedge_rule_power.json`:
- R1's 127 recorded months paired with simulated CTA returns: normal, 10% annual volatility, with a chosen mean in R1's
  up and down months;
- 4,000 simulations, each through the rule's own bootstrap.

| simulated CTA book | pass rate (spec) |
|---|---|
| no premium, no hedge (the null) | **11%** (the false-pass rate) |
| a premium of Sharpe 0.15, no hedge | 19% |
| a premium of Sharpe 0.3, no hedge | 28% |
| a hedge of +0.25% a month in R1's down months, 0 otherwise | 29% |
| a hedge of +0.50% a month in R1's down months | **54%** (the power at the planning size) |
| a hedge of +0.75% a month | 75% |
| a hedge of +1.00% a month | 90% |
| a hedge of +0.50% plus a premium of Sharpe 0.3 | 75% |

**Planning hedge size, +0.5% a month in R1's down months at 10% volatility.**
- The literature finds trend books earn most in large equity falls: Moskowitz, Ooi and Pedersen (2012), the
  "smile" against the stock market; Hurst, Ooi and Pedersen (2017), positive in most of the largest 60/40 drawdowns.
- R1 is a low-volatility book. Its down months average −0.47%, most are small and few are crises, so the payoff in
  them should be a fraction of the crisis payoff.
- +0.5% a month (6% a year at 10% volatility, an effect of 0.17 standard deviations) is my reading of that, set before
  data. It is not a number read from the papers in this session.

**What the rule can and cannot tell.**
- Under a no-hedge null the rule passes about 1 time in 9.
- A CTA book with an ordinary premium and no hedging property passes up to about 3 times in 10 (28% at Sharpe 0.3),
  because a positive mean in R1's down months can come from the premium alone.
- (b) and the comparison of the down-month mean with the up-month mean, reported beside the rule, show which of the two
  it is.

### The trend look (reported, not the rule)

A pooled-within slope across correlated roots behaves roughly like the t-statistic of the equal-risk book, so
$t \approx SR_{book} \times \sqrt{\text{years}}$, with about 10.5 years from the book start.

**Prior:** a diversified trend book's Sharpe ratio of about 0.2 to 0.3 before our costs in this window.
- Published trend-follower index returns for 2011-2021 average only a few percent a year at 10-15% volatility.
- This is a prior from the published record, not from our data.

**CTA's weak years are most of this window:** 2011, 2012, 2013, 2016, 2017, 2018 and 2019 (7 of 10.5 years) were flat or
losing years for trend followers in the published record.

| book Sharpe | expected t | P(t ≥ 2.0) |
|---|---|---|
| 0.2 | 0.65 | 9% |
| 0.3 | 0.97 | 15% |
| 0.5 | 1.62 | 35% |
| 0.7 | 2.27 | 61% |

The t is reported and counted. It no longer decides the card (DX148).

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

## 0. Objects and definitions

**Universes**
- **B (history, the main universe):** pysystemtrade (`pysystemtrade/futures_chain/pst/native`, WARN, DX120).
  - Instruments of `AssetClass` Ags, Bond, Equity, FX, Metals and OilGas whose first session is on or before 2011-12-31,
    so each has at least ten training years.
  - Codes containing "mini" or "micro" (any case) are dropped. P1 lists the result.
  - Classes for risk budgets: equity, bonds and short rates, FX, energy (OilGas), metals, and agriculture (Ags,
    livestock included).
- **A (settles, the check):** the CME roots in the lake with history from 2010-06 (cme, cme_ext), SDA excluded
  (dividends), in the same six classes, 2010-06 to 2021-12.
- **Book start:** the first month in which at least three classes each have two instruments with a year of history.

**Returns**
- B: the held contract's return, the daily change of `adjusted` divided by the previous day's `multiple` price.
- A: `futures_returns` (CME settles, dated on their session).

**Volatility**
- $\sigma_i$ = EW standard deviation of daily returns, span 35 sessions, annualised by $\sqrt{256}$ (Carver).
- Price volatility = $P_t\,\sigma_i/16$ a day.

**Trend**
- $\text{EWMAC}(f,s) = (\text{EMA}_f(P) - \text{EMA}_s(P)) / (P_t\,\sigma_i/16)$ on back-adjusted prices, for
  $(f,s)$ = (16, 64), (32, 128), (64, 256).
- Times the fixed scalars 7.5, 5.3 and 3.75, each capped at ±20.
- Trend forecast = their mean.

**Carry**
- Annualised roll yield $c = (P_{near} - P_{far})/P_{far}$ ÷ (years between the two expiries), over $\sigma_i$.
- Smoothed EW span 90, times 30, capped at ±20.
- B uses `multiple`'s price and carry contracts; A uses chain ranks 1 and 2.
- Positive carry means backwardation (long pays).

**Combined forecast**
- $F = 1.2 \times (0.6 \times \text{trend} + 0.4 \times \text{carry})$, capped at ±20.

**Positions**
- Notional weight $w_i = (F_i/10) \times b_i / \sigma_i$, where $b_i = 0.10$ × (1/number of live classes) × (1/live
  instruments in the class).
- Equal risk per class and within a class; no diversification multiplier.
- Signals at the close of $t$, held from $t+1$.
- A trade happens only when the target differs from the current weight by more than 10% of the weight at $F = 10$
  (Carver's buffer).

**Costs**
- A: per unit of notional traded, one tick over the price plus the IBKR fee over the contract value (`contracts.yaml`,
  `FuturesTerms`).
- B: pysystemtrade's `spreadcosts.csv` slippage over the price, plus 0.5 bp.
- Each roll counts as trading the position twice.

**Comparison scale**
- Every book is also shown scaled ex ante to 10% volatility: $0.10/\hat\sigma_{63}$ at each month-end, held the next
  month, as the base book's modules are.

**Variants read beside the book** (same rules, logged, uncounted)
- trend only;
- carry only;
- the book on universe A.

## 1. Economic chain

- **Who:** investors who react slowly to news, and hedgers who pay to shed price risk (producers short commodities,
  pension funds long bonds).
- **Pressure:** slow reaction makes price moves continue for months. Hedging demand keeps futures away from expected
  spot by the premium paid.
- **Trace:** returns are positively autocorrelated at 1-12 months (variance ratios above 1) in every class. The roll
  yield is persistent and lines up with hedgers' net positions.
- **Returns:** a long/short book on the trend and carry forecasts earns a positive return after costs. It earns most in
  long equity falls, so it diversifies a long-only book in its down months.

## 2. Implications

All descriptive except §4. Monthly statistics use Newey-West (3 lags). Every count carries its denominator.

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `slow_reaction` | who | prices continue over months in every class | variance ratios VR(3), VR(6), VR(12) of monthly returns per instrument (Lo-MacKinlay robust z), median per class, universe B | median above 1 in at least 4 of 6 classes | median ≤ 1 in 4 or more classes | descriptive |
| `hedgers_pay_carry` | pressure | hedgers' positions line up with the roll yield | monthly correlation of CFTC commercial net positions (% of open interest, `official/positions/cftc_cot`) with the carry forecast, per commodity and per financial with a COT match | negative for commodities (short hedgers, backwardation), median below 0 | median ≥ 0 | descriptive |
| `carry_persists` | trace | the roll yield is a slow state, not noise | first-order autocorrelation of the monthly carry forecast per instrument; share of instruments above 0.5 | above 0.5 in most instruments | below 0.5 in most | descriptive |
| `pst_vs_cme` | trace | the history matches exchange settles | daily return correlation of pairs US10-ZN, US5-ZF, SP500-ES, NASDAQ-NQ, GOLD-GC, SILVER-SI, COPPER-HG, CRUDE_W-CL, GAS_US-NG, EUR-6E, JPY-6J, CORN-ZC, SOYBEAN-ZS, WHEAT-ZW, 2010-06 to 2021-12, at lags −1, 0, +1 | ≥ 0.97 at lag 0 for every pair | below 0.90 for any pair, or a higher correlation at ±1 (a date shift) | descriptive |
| `costs_and_turnover` | trace | the book is tradable at our costs | turnover (notional a year) and cost (% of capital a year) per class, universes A and B | cost below 1% a year | cost above 2% a year | descriptive |
| `book_vs_r1_down_months` | returns | the book diversifies the base book when it falls | monthly correlation and beta of the scaled book with R1 (M-070, G144's saved daily 2010-2021 and its 2008-2009 run), in R1's down months and in all months | ≤ 0 in R1's down months | above +0.3 in R1's down months | descriptive |
| `crisis_windows` | returns | the book earns in long equity falls | the scaled book's return and drawdown in 2008-09-01 to 2009-03-09 and 2020-02-19 to 2020-03-23; also 2011-07-22 to 10-03, 2015-08-17 to 2016-02-11, 2018-10-01 to 12-24 | positive in 2008; reported for the rest | negative in 2008 | descriptive |
| `short_bonds_in_bond_bears` | returns | unlike the base book, it can be short bonds | share of the bond class's risk held short in the training bond bears 1994-02 to 1994-11, 1999-01 to 2000-01, 2013-05 to 2013-09, and the class's return there | mostly short within 2 months of each start, positive return | long through all three | descriptive |
| `trendless_years` | failure:trendless | ranges weaken the forecasts and the book | the book's mean absolute trend forecast by year, and the scaled book's return by year; 2011-2013 and 2016-2019 against the other training years | lower forecasts and returns in those years | not lower | descriptive |
| `reversals` | failure:vol_spike | sharp reversals hurt before the signals flip | the scaled book's return over the 10 sessions after each `vol_spike` onset, against all 10-session windows | lower | not lower | descriptive |
| `crowding` | failure:crowding | crowded positions exit together | correlation of CFTC non-commercial (managed money where it exists) net positions with the book's position per instrument; the book's return in months when that position fell most (bottom decile of changes) | lower when the crowd exits | not lower | descriptive |
| `carry_crash` | failure:high_vol | carry unwinds in risk-off | the carry-only variant's return on `high_vol` days against others, annualised | negative on `high_vol` days | not lower | descriptive |
| `bear_rebound` | failure:bear_rebound | the trend is still short when stocks rebound | the equity class's return on `bear_rebound` days against others | negative | not lower | descriptive |

## 3. Standard panels

- **P1 signal and input audit** — required:
  - universe B after the rules, with first and last dates per class;
  - universe A;
  - the share of days without a carry contract;
  - forecast distributions (share at the ±20 cap);
  - realised volatility of the book before scaling;
  - `pst_vs_cme`.
- **P4 events, regimes and change over time** — required:
  - the scaled book's growth curve, from the book start to 2021-12-31, with trend only, carry only, R1 and SPY;
  - the crisis windows;
  - returns by decade and by class;
  - the failure rows.
- **P8 redundancy** — required:
  - correlation of the book with R1, SPY and G143's TREND timing module (M-065);
  - correlation with [IDEA-067](../../reports/IDEAS.md#idea-067)'s carry ranking where it was recorded.
- **P2 linear relation** — used: betas on SPY and IEF of the scaled book, monthly, NW.
- **P3 tails** — used: the book's mean return in SPY's worst 10% months.
- **P5 multi-asset rotation** — not used: the forecasts are per instrument, not ranks.
- **P6 futures curve** — used: the carry definition and `carry_persists`.

## 4. P7 predictive looks (counted; at most 3)

Family `ts_momentum`, evidence `documented`. Each look is time series, pooled within instruments (`pooling:
pooled_within`): the score at each month-end against each instrument's return over the next 21 sessions divided by its
annualised volatility. Training period only, to 2021-12-31.

- **P7-1:** does the trend forecast (mean of the three EWMACs) predict the next month's risk-adjusted return? Universe B.
  Horizon 21 sessions, time_series, pooled_within.
- **P7-2:** does the carry forecast predict it? Universe B. Horizon 21 sessions, time_series, pooled_within.
- **P7-3:** does the combined forecast predict it on exchange settles? Universe A (CME, 2010-06 to 2021-12). Horizon 21
  sessions, time_series, pooled_within.

The book-level checks of §2 run after the three looks are recorded. They read the same forecasts' returns as a book, and
are descriptions, not further tests.

## 5. What the EDA will recommend (fixed now; the lead decides)

- **`spec`** (a book design for the single run on 2022 onward) if all of these hold:
  1. P7-1 has a positive slope with t ≥ 2.0;
  2. P7-3 has a positive slope with t ≥ 1.0;
  3. `pst_vs_cme` holds;
  4. `costs_and_turnover` holds;
  5. `book_vs_r1_down_months` holds;
  6. `crisis_windows` holds for 2008.

  The spec is the card's sketch, unchanged, and keeps the carry leg only if P7-2 has a positive slope. The live settle
  source stays a blocker before any run.
- **`narrow`** if P7-1 holds but P7-2 does not: trend only. Or, if the book holds in some classes and not in others, the
  classes where it holds, named from the class table, with the cost of that choice stated.
- **`close`** if P7-1's slope is ≤ 0 or its t is below 1.0, or `pst_vs_cme` fails. A documented premium that does not
  show on 40 years of our history means the data or the construction is wrong. A close goes through the failure review
  (G132) first.
- Whatever the outcome, `eda.md` states how many years and instruments stand behind each number, and that 2022 was not
  read.

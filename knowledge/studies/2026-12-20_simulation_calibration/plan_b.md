# Plan, part B: when our method says 10%, does it pass 10% of the time? (G177)

*2026-12-20, researcher session rf-team-g160-bond-state. Committed before any of part B's data was read. Only names and first and last dates were
looked at. Anything added later is marked post hoc. No trial, no spec: train sandbox to 2021-12-31 (DX136).*

## 1. The idea

Our pass chance is a forecast, so it can be scored like a weather forecast. Stand at the start of a past window. Take a premium's Sharpe ratio from the
years **before** it, cut it by a shrink factor, simulate the chance that the window passes the test, then look whether it did. Over many premiums and
windows: of the cases where we said 10%, did about one in ten pass?

## 2. Data (nothing reserved)

| stream | source | first day read | note |
|---|---|---|---|
| size (SMB), value (HML) | Ken French daily | 1926-07-01 | |
| momentum (Mom) | Ken French daily | 1926-11-03 | |
| profitability (RMW), investment (CMA) | Ken French daily | 1963-07-01 | |
| US stocks (Mkt-RF) | Ken French daily | 1993-01-01 | 1926-1962 and 1970-1992 are reserved |
| 10-year Treasury | FRED DGS10 | 1993-01-01 | 1970-1992 is reserved |
| commodity basket, its 12-month trend, its carry | pysystemtrade, G127's 21 markets | 1993-01-01 | 1970-1992 and 2022-2024 are reserved |

The bill rate is not read, so the Treasury return is **not** in excess of bills and its Sharpe ratio is too high. It is shown and left out of every pooled
number. Everything stops at 2021-12-31. One vendor per stream.

- **Trend:** each market long or short by the sign of its last 52 weeks, at equal volatility (trailing 26 weeks), one week's delay, monthly change.
- **Carry:** each month-end, rank markets by the annualised gap between the held and the carry contract; long the top third, short the bottom third, equal volatility, one
  week's delay.
- All returns weekly, before costs: the question is about the forecast, not about a book.

## 3. Windows, counted from dates alone

Formation is everything from the first day to the day before the window, at least 10 years. Windows are 5 years, do not overlap, and end at 2021-12-31.

| stream | windows | how many |
|---|---|---|
| SMB, HML, Mom | 1937-2021 | 17 each, 51 |
| RMW, CMA | 1977-2021 (first window with 10 years before it) | 9 each, 18 |
| stocks, basket, trend, carry | 2007-2021 | 3 each, 12 |
| **pooled** | | **81** |
| Treasury (shown only) | 2007-2021 | 3 |

**How dependent they are.** Windows of one factor in different years share almost nothing. Factors in the same years are correlated, so there are at most 17 separate
periods. All intervals resample whole periods, never single windows.

**What 81 can show.** If 20 of them are forecast near 10%, two passes are expected and 0 to 5 would be no surprise, so a bucket can only expose a gross error. The shrink
factor is better measured: with formation Sharpe ratios around 0.4 its standard error is about $0.45 / (0.4\sqrt{81}) = 0.12$, or about 0.2 after dependence.

## 4. The forecast, as we make it today

- Sharpe ratio assumed for the window: $\lambda \times$ formation Sharpe, with $\lambda$ 0.5 (IDEA-105), 0.75 (G127) and 1.0 (IDEA-100's literature number).
- Histories: blocks of 26 weeks drawn from the formation weeks, mean moved to the assumed Sharpe ratio, 2,000 per window.
- **Rule A** (IDEA-100's): $t \ge 2$ on the window. **Rule B** (a single-stream version of the review's): PSR $\ge 0.90$ and Sharpe $\ge 0.30$.
- A second form adds our ignorance: the assumed Sharpe ratio is drawn from a normal with standard deviation $\tau$ around $\lambda \times$ formation Sharpe.

## 5. What is computed, in order

1. Table of 81 windows: formation Sharpe, window Sharpe, forecasts, passes.
2. Reliability: forecasts in bins 0-5%, 5-10%, 10-20%, 20-40%, 40% and more; passes counted beside them.
3. Is each $\lambda$ right on average: passes minus the sum of forecasts, 90% interval from resampled periods. **Reading, fixed now:** zero inside the interval is "no
   evidence of miscalibration"; outside is "too high" or "too low". Rule A is the main reading.
4. The shrink factor and the extra spread: $\hat S = \lambda S_0 + e$, $\mathrm{var}(e) = 1/T + \tau^2$, by maximum likelihood, interval from resampled periods.
   Standard errors of $S_0$ itself pull $\lambda$ down; that is wanted, because the forecaster has the same noisy $S_0$.
5. Does adding $\tau$ forecast better: log score and Brier score, with $\lambda$ and $\tau$ fitted only on periods before the window (from 1962 on).
6. Splits, descriptive only: by decade, by strength of $S_0$, before and after publication (years from memory: SMB 1981, HML 1985, Mom 1993, RMW 2013, CMA 2008).
7. 10-year windows as a second read (about half as many).

Then G127, IDEA-105 and IDEA-100 are read once more with the fitted $\lambda$ and $\tau$. That is a translation, not a new prior; the recorded ones stay.

## 6. What this cannot show

- **We know these premiums because they worked.** Nobody studies the factors that died, so the measured $\lambda$ is too kind. The read after publication is the
  fairer one and has only about 18 windows.
- It scores one stream at a time. G127 has four sleeves and seven checks; nothing here tests its correlations or its drawdown gate.
- Five-year windows resemble IDEA-100 and IDEA-105. G127's window is 23 years, where the sampling noise is smaller and $\tau$ matters more.

## Note of 2026-12-20, after the run: section 5 was not run

The owner decided the same day (DX155) that no made-up market and no resampled return feeds a new decision. The
translation of G127, IDEA-105 and IDEA-100 with the fitted shrink and spread needed new made-up markets, so it was
stopped before it started and its script was removed (it is in commit 446d50c7). Nothing was read from it.

What this leaves of part B: the 81 windows, their Sharpe ratios before and after, and the count that passed are real
returns. The chances set beside them are simulated, and the 90% intervals resample the periods. Both describe the old
method. Neither is a basis for a decision.

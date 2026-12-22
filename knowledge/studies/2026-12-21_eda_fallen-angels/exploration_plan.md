<!-- 2026-12-22: G245 plan, written by researcher session rf-team-g162-credit-hedge for the research lead, committed
before any panel is computed. Divergent by design: a panel added later is listed in §9 with its date. -->
# Plan: exploration report on US high-yield credit and fallen angels (探索分析报告, G245)

*2026-12-22 · committed before any panel below is computed · page:
`2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html` in this folder (it replaces `fallen_angels.html`)*

**What this page is.** A broad exploration that teaches the product and the data set, separate from any backtest
report (owner by voice, 2026-12-22, DX178). It is description, same-period relations, and lead-lag between macro
series and spreads. **It reads no tradable asset's later return given a state known before it**, so it holds no look
and no trial. Data are read to 2025-09-30.

**Data windows fixed now.**
- **RES-001** reserves US Treasury yields for 1970-1992 (DGS10, T10Y2Y, and by the same reasoning GS10, and BAA10Y,
  which is Baa minus DGS10). No Treasury-based spread or curve is read for those years.
- The long measure is the **Baa-Aaa** gap (Moody's monthly BAA − AAA, 1919+): two corporate yields, no Treasury in it,
  so it is not reserved. It is a quality spread inside investment grade, not a high-yield spread.
- The **Baa spread** (BAA10Y, daily) is read from 1993. Monthly Baa minus GS10 is read for 1953-1969 and from 1993.
- The ICE high-yield OAS on FRED starts 2023-11-28 (FRED-KI-1). It is neither patched nor spliced, and is shown only
  as its own short line.
- Nothing here measures the high-yield spread before 2023-11. The page says so wherever a spread appears.

**Inputs.**
- In the lake and signed off: ANGL, FALN, HYBB, HYG, LQD, IEF, SPY, SHYG (yfinance, signed off 2026-12-22; ANGL
  monthly-only before 2015 and FALN before 2018, the sign-off's limit), and from FRED BAA10Y, VIXCLS, DTB3, DFF,
  CPIAUCSL, INDPRO, PAYEMS, UNRATE, DGS10 (1993+ only), T10Y2Y (1993+ only), BAMLH0A0HYM2.
- To ingest through `ingest_fred` with PIT lags, verifier and ledger rows: USREC, BAA, AAA, GS10, FEDFUNDS, DRTSCILM.
  Sign-off is the owner's (corrected 2026-12-22: the brief first said the lead signs free WARN series; the lead withdrew
  that). The page does not go out before the owner signs off.
- JNK is not in the lake. Its first ingest would need the owner's sign-off, so only its fund facts appear, from the
  issuer's documents.

## Panels

| § | Panel | What | Reusable function (`knowledge/shared/eda/explore.py`) |
|---|---|---|---|
| 1 | product | fallen angel defined; ICE and Bloomberg entry and exit rules; forced sellers and buyers; ANGL, FALN, HYG, JNK, LQD: duration, rating mix, largest sector, fee, start; ANGL's index change of 2020-02-28. Every fact with a source and "原文 / 二手" | — |
| 2 | data | each series: source, first and last date, frequency, gaps, zero-volume days, sign-off and its limit | `coverage_table` |
| 3a | distribution | daily (ANGL 2015+, FALN 2018+, others from start) and monthly returns against a normal curve; skew, excess kurtosis, Jarque-Bera | `distribution_summary` |
| 3b | worst days and months | 10 worst days and 10 worst months of ANGL, HYG, LQD, with the event of each date | `worst_periods` |
| 3c | tails at equal vol | 1% and 5% daily and monthly loss (historical quantile and mean beyond it) of ANGL, HYG, LQD, IEF and SPY, each scaled to 10% a year | `tail_table` |
| 3d | stale prices and clustering | autocorrelation of returns lag 1-5 (daily) and 1-3 (monthly); autocorrelation of squared returns | `acf_table` |
| 3e | drawdowns | the five deepest drawdowns of each fund: start, trough, recovery, depth | `drawdown_table` |
| 4a | regressions | monthly excess return of ANGL, HYG and LQD on SPY and IEF (same month), Newey-West lag 3; R² and the share explained by SPY | `ols_nw` |
| 4b | rolling betas | 36-month rolling betas to SPY and IEF | `rolling_betas` |
| 4c | calm against stress | same regression in months with VIX ≥ 30 or `equity_bear`, against the rest | `ols_nw` by mask |
| 5a | spreads and recessions | Baa-Aaa 1919+, Baa spread 1993+, HY OAS 2023-11+, NBER recessions shaded | `recession_episodes` |
| 5b | aligned on recessions | the spread from −36 to +36 months around each start and each end | `align_on_events` |
| 5c | table per recession | month of the low before it, level at the start, widest month, level at the end, NBER announcement month of the start and of the end (nber.org, with links), for both spreads where readable | `recession_table` |
| 5d | widenings with no recession | 1998, 2011, 2015-16, 2022 (and any other Baa-spread widening of the same size found in 5a), the same columns, given equal space | `widening_episodes` |
| 5e | lead-lag | correlation of the spread's yearly change with the yearly growth of industrial production and payrolls and the yearly change of unemployment, lags −24 to +24 months | `lead_lag_corr` |
| 6a | one regression | spread level on CPI yoy, unemployment, the policy rate, the curve (10y − 2y) and VIX, 1993-2025, NW lag 12; coefficients in words | `ols_nw` |
| 6b | by decade | the same by decade (1993-99, 2000s, 2010s, 2020-25), and a long version with Baa-Aaa on CPI yoy, unemployment and the policy rate by decade from 1955 | `ols_nw` by period |
| 6c | 2022 | inflation and policy rising, spreads widening little: monthly path of each input | — |
| 6d | bank lending standards | DRTSCILM (1990+, quarterly) against the spread, same quarter and lead-lag | `lead_lag_corr` |
| 7 | the card's checks | the present IDEA-110 sections, every recorded number unchanged, moved here | — |
| 8 | what we learned | surprises; at most three hypotheses, each marked 未检验 | — |

**Reading rules.** These are descriptions, so there is no pass or fail. The text says where a number is too few
cases to read: there are about seven recessions with a Baa spread since 1953, and three since 1993.

**Also delivered.** The functions above with unit tests (`tests/unit/test_eda_explore.py`). IDEA-111's page links to
§1-6 at its top. The walkthrough notebooks are regenerated. For the Gilchrist-Zakrajšek spread, its exact file and
terms are given to the lead, and it is not downloaded.

## 9. Panels added after this plan

Listed as they were added (2026-12-22, all after the first numbers of sections 3 and 5):

| Panel | What | Why added |
|---|---|---|
| 3 extra | rolling 63-day volatility (figure 3.2), worst 10 months beside the worst 10 days, weekly and daily betas beside the monthly ones (table 4.2) | volatility clustering is easier to see than to read from autocorrelations; stale prices make daily betas too small |
| 4 extra | ANGL before and after its index change of 2020-02-28 (table 4.1) | the sign-off asks every study across that date to say so |
| 5 extra | the start of the last widening beside the lowest month of the 36 before a recession (table 5.2 text); a rule-based list of every widening (table 5.4) beside the four named ones | the lead's quick read used the first definition for 2001; a rule shows how many widenings had no recession |
| 6 extra | the regressions in 12-month changes beside the levels (tables 6.1, 6.2) | levels of slow-moving series can show a high R-squared by accident |
| 6d drawn after all (lead's second review, 2026-12-22) | DRTSCILM against both spreads by quarter: levels (figure 6.2), correlation with the spread level and its 12-month change at k = −8..+8 quarters, with and without 2007Q2..2010Q4 (table 6.3); description only | run 1 failed on our own value range, run 2 passed; the lead asked for the panel once run 2 passed; the page still goes out only after the owner signs the six series off |
| 3, 5 revised after the lead's review (2026-12-22) | tails with and without 2020-02-20..04-30 (50 days) and 5% shortfall on each fund's long monthly sample beside SPY in the same months (table 3.2, replacing the common-window 1% monthly shortfall); daily beside month-end drawdowns of 2020 and 2022 (table 3.7); widest month in each recession against NBER's start announcement as the first table of section 5 (table 5.1); the low since the previous recession ended and the start of the final widening, no fixed look-back (tables 5.2, 5.3); lead-lag without 2007-06..2010-12 (figures 5.5, 5.6 text); both spreads' widenings on one scale, each series' top 10% of 12-month rises since 1993, counted against recessions (table 5.5, replacing the two fixed cuts) | the lead found five readings resting on one event, a window edge or two different thresholds; the 10% cut was chosen after the episodes were known and the page says so |
| reading lines checked (lead's second review) | every number of the top box, the "说明什么" lines of sections 1–6 and the findings has a key in `claims.py`, checked by `check_numbers.py` (machinery `knowledge/shared/eda/number_check.py`); the build fails on a mismatch | the lead found four lines that did not match their own charts (figures 3.2, 4.1, 4.2, 6.1); the check also found table 3.1's monthly skew (−1.2, not −1.3) |
| 8 revised | three to five findings, one sentence each with a number, where on the page, the driver and the timing against stress (DX179) | the findings go to a library read across cards |

Data handling added: rows 1970-01..1992-12 of GS10, BAA10Y, T10Y2Y and DGS10 are dropped as they are read
(`RES001_SERIES` in `exploration.py`); every saved number was the same before and after this guard.

<!-- 2026-12-23: plan of the exploration page of commodity funds (G279), written by an agent of the research lead and
committed before any data was loaded. A panel added later is listed in the last section with its date. -->
# Plan: exploration of commodity funds, "why holding them loses" (商品基金：为什么拿着会亏)

*2026-12-23 · committed before any price was read · page `2026-12-23_商品基金_数据探索.html` · serves card IDEA-053*

**What this page is.** Description of a product: funds that hold commodity futures or metal, how far they fall behind the price they are
named after, and how they sit beside inflation, the dollar, recessions, stocks and Treasuries. Same-day, same-month and same-year
facts only. IDEA-053 was screened on 2026-11-08 (FAIL); its recorded numbers are quoted as history, nothing of it is run again.

**Known before the plan (so not a surprise later).** The lake holds no spot price: no FRED or EIA spot series (WTI, Henry Hub, gasoline)
and no spot metal price was ever ingested. DBC and UGA are not in the lake either. Known from earlier studies: crude and most curves were in
contango most of the time in 2010-2021 (G145), the curve explains the roll drag and does not predict the funds' returns (2026-10-16 study).

## Series
| what | dataset | from | to |
|---|---|---|---|
| USO, UNG, USL, BNO, DBO, GSG, DBA, CORN, WEAT, SOYB, CPER, GLD, SLV, PPLT, PALL, SPY, IEF: daily total return | `yfinance/bars/etf_us/1d` | first day of each fund, SPY and IEF from 2004-11 | 2025-09-30 |
| front four NYMEX contracts of crude, heating oil, gasoline, natural gas, as the EIA published them | `eia/futures_chain/nymex_energy_nearby/1d` | 1993-01 (RES-001 holds crude and heating oil of 1970-1992) | 2024-04-05 (the source stopped) |
| CPIAUCSL, DTWEXBGS, DFII10, T10YIE, DFF, DTB3, BAA10Y | `fred/macro/global/native` | 1993-01 or later | 2025-09-30 |
| NBER peaks and troughs | `knowledge/shared/eda/nber_cycles.yaml` | | |

The **reference price** is EIA's nearest contract ("近月期货价"), not a spot price; the page says so wherever it is used. It exists for USO
(crude) and UNG (natural gas) only. For every other fund no lag behind a price is computed. Metals, grains and copper have no reference.
Limits of the EIA data followed: history only, no update after 2024-04-05; heating oil and gasoline have no second source, so they appear only
in the season panel and with that remark. On the page EIA numbers appear as month or year figures plus single quoted prices, never as a daily line.

## Questions, and what would surprise me
1. **Lag behind the price, by year.** Fund's yearly return beside the yearly change of the nearest contract; log gap = fund − price − bills. Expected: USO and
   UNG behind in most years. Surprise: a gap near zero over the whole period, or one or two years making all of it.
2. **Is the gap the roll?** The year's gap beside the same year's average distance between contract 1 and 2. Same year, an accounting link, no forecast.
   Surprise: a year where the two disagree by more than ten points (a change of the fund's own rule would do that: USO in 2020).
3. **Same oil, different roll.** USO, USL, DBO, BNO on their common months. Surprise: no difference outside 2020.
4. **Worked example** of one roll with two real prices.
5. **Distribution and tails.** Daily returns of USO, UNG, GSG, GLD against a normal of the same width; skew, excess kurtosis, days beyond three
   standard deviations, five worst and best days with dates. April 2020 told by itself: contracts 1 to 4 at a few dates, fund against price from the end
   of 2019. A session without volume is joined to the next traded one (CPER prints of 2014-12-04 and 2015-02-02, ETF-KI-2 and -7).
6. **Macro.** Fund returns over twelve months against CPI inflation over the same twelve months; months grouped by the CPI rate of that same month
   (below 2, 2 to 4, above 4); energy price change against CPI change in the same and in the following three months (price first; the other
   direction, CPI first, would be a return after a state and is not computed); dollar and real yield in the same month; credit spread in the same
   month; NBER recessions; Fed hiking and easing cycles from first to last move (dates of the Treasury study).
   Surprise: a broad basket that does not move with CPI, or gold that does.
7. **Periods.** 2007-2013, 2014-2019, 2020-2025, all funds and SPY, IEF at the same 10% volatility, above cash; Sharpe, deepest fall, mean in the
   worst tenth of SPY's months.
8. **Diversification.** Monthly correlation with SPY and IEF, all months and in SPY's worst tenth; the calendar years in which both SPY and IEF fell.
9. **Season.** Price of the nearest natural gas and gasoline contract by calendar month relative to the mean of its own year, and the distance from
   contract 1 to 2 by calendar month: is the season already in the curve?
10. **The card's signal.** How often crude's and natural gas's front pair was in backwardation at month ends, by year, from the EIA series.
    For gold, silver and copper the shares already written on the card are quoted.

## Fixed rules
- Yearly gap: calendar years complete in both series, 2007 to 2023 for USO, 2008 to 2023 for UNG; the stub 2024-01 to 2024-03 is left out.
- Log parts: gap = ln(1+fund) − ln(P_end/P_start) − ln(1+bills). It holds roll, fee, the fund's own roll dates and later contracts together.
- Monthly tails at 10% (at least 20 months). Mean and median with counts. Newey-West with 3 lags where a t-value is given.
- Every tail or average is read again without 2020-02 to 2020-05.
- Equal-volatility scaling uses the whole window of a table; display only. Common window of the main table: from the first full month of the youngest fund in it.

## What I will not look at
- Any fund or futures return after a state of the curve (backwardation, slope, carry), sorted by that state: that is the card's test.
- Fund returns by calendar month (a rule in disguise), and fund returns after a CPI, dollar, credit or Fed reading.
- CME, ICE, Cboe and pysystemtrade prices. Anything before 1993-01 or after 2025-09-30. VIX by day.
- No new spec, no book, no cost model, no optimisation. No growth curve: the funds have no entry in the model registry, so years are bars or tables.
- A local page with CME curves is made only if it adds what the EIA curves and the G145 page do not show.

## Added after the commit
Written on 2026-12-23 after the first results were seen; all of it is description.
- Heating oil was read in the first run and used nowhere; the reader was removed.
- Without 2009, 2016 and 2020 (the three worst years of the USO gap) beside every "per year" gap of USO, and USL against USO the same way: the yearly table showed that three years carry most of it.
- Treasuries in the worst stock months without 2008, and the five such months of 2022 by themselves: the mean (+1.0%) and the median (+0.1%) disagreed.
- 2022 as the one calendar year with stocks and Treasuries both down, and the single months in which both fell.
- Gold against the real yield, up to 2021 and from 2022.
- The four oil funds at the same 10% volatility, and the CPI groups at the same 10% volatility: the raw means could not be compared between funds.
- CPER appears only in the product table and the distribution table.
- No local page with CME curves was made: the yearly account from the EIA contracts already explains the loss.
- Second reading of the page, same day, by another agent: no panel and no new cut. The correlation with CPI up to 2020 was already in `results/numbers.json` and is now on the page, because the Treasury's -0.55 comes from 2021 on; the recorded table of IDEA-053 now names its three books correctly (one is long and short, one long only, one the plain average). The lead then took the recorded numbers out: the curve behind them is exchange data, so the page states the outcome in words.

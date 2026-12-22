<!-- 2026-12-22: G252 plan, written by researcher session spare-1 for the research lead, committed before any panel
below is computed. Divergent by design: a panel added later is listed in §9 with its date. -->
# Plan: exploration of US Treasuries, the product, what moves it, and the cycle (探索分析报告, G252)

*2026-12-22 · committed before any panel below is computed · page: `2026-12-22_美债_数据探索.html` in this folder*

**What this page is.** A market exploration with no card behind it (DX178, DX179; owner by voice 2026-12-22: "直接看，嗯，美债的 ETF 或者是美债的期货就行了", no swap rates). It teaches the product and the data. It is description, same-period relations and the history around single events. **It sorts no tradable asset's later return by a state known before it**, so it holds no look and no trial; where an idea of that kind comes up it is written down in §8 as 未检验 and not run.

**Windows fixed now.** Descriptive data to 2025-09-30. RES-001 reserves every Treasury yield and Treasury future of 1970 to 1992: no yield, curve, future or ETF of those years is read; all panels start 1993-01 (futures) or later. The pysystemtrade history is signed off for weekly and monthly returns and for the years before our own CME data (2010-06): it is read at weekly and monthly frequency only, never daily, and only to 2010-05. After that the Treasury futures are CME data and are not read. **CME-derived numbers (Databento ZT, ZF, ZN, ZB, UB, OZB options) are not read here**: the page and its data would have to stay on this Mac until the Databento terms are on file. OZB implied volatility (item 7) and the CME daily futures are therefore left out and said so on the page.

**Inputs.** Signed off or verified in the lake: ETF bars SHY, IEI, IEF, TLT, ZROZ, BIL, TIP, AGG, SPY (yfinance; TLH has no rows); FRED DGS2, DGS5, DGS10, DGS30, DFII10, T10YIE, DFF, DTB3, CPIAUCSL, CPILFESL, UNRATE, VIXCLS (1993-01 on for Treasury series); pysystemtrade US2, US5, US10, US20 (weekly and monthly returns, 1993-01 to 2010-05 only, the limit of its sign-off; US30 starts 2010-03 and is not used); CFTC financial futures positions; Treasury auctions; SOMA summary and holdings. Recession dates are NBER's, from `knowledge/shared/eda/nber_cycles.yaml` (G245), not the FRED USREC series (its sign-off is pending). Dates typed by hand (policy moves, event dates) are each checked against a second source in the code (the FRED DFF jump, the yield's own move) before use.

**Rules kept.** Every tail or lead-lag number is shown with and without its largest episode (2020-02-20 to 2020-04-30; 2007-06 to 2010-12). A 1% tail is read only on a sample of 1,000 observations or more, else 5%. Each yield and ETF comes from one source in one comparison. A single episode is listed, never averaged away: no average over three events without the three values beside it. Real data only, no resampling.

## Panels

| § | Panel | What |
|---|---|---|
| 1 | products | ETFs against futures of the same maturity: contract facts, measured duration and value of 1 bp per $1,000, tracking of IEF with US10 and SHY with US2 (weekly), cost of holding |
| 2 | what moves returns | principal components of daily yield changes (DGS2, 5, 10, 30): level, slope, curvature and their shares by period; whether the shares are stable |
| 3 | distribution and tails | daily and monthly returns by maturity (SHY, IEI, IEF, TLT, ZROZ), 10 worst days and months with the event of each date, volatility clustering, the equity-style leverage test (does a bad day raise next month's volatility) with and without 2020 |
| 4 | the cycle | 2s10s and 10y minus 3-month: inversion, re-steepening, first cut and the NBER peak of 2001, 2008 and 2020, in months, each value listed; 1990 is outside the readable years |
| 5 | inflation and policy | yields against CPI; stock-bond correlation with CPI below 2%, 2 to 3%, above 3%; each hiking and cutting cycle since 1994, yield change and return by maturity around the first and last move (history, not a rule) |
| 6 | supply and holders | auction size, bid-to-cover and indirect share; the Fed's holdings (SOMA); asset-manager long and leveraged-fund short in the Treasury futures (CFTC); March 2020, 2022, October 2023 and April 2025 as single episodes |
| 7 | volatility | realized yield volatility by maturity; stress episodes by a fixed rule (SPY down 10% from its one-year high): did the 10-year yield or the stock market turn first, each episode listed; OZB implied left out (CME) |
| 8 | what cannot be done here | invoice spread (swap rates), cash-futures basis (single bonds), what each would add; hypotheses, at most two, 未检验 |
| 9 | what our cards already know | IDEA-049, 074, 080, 097, 098, 101, 103, 104, 109, one line each from the cards |

**Reading rules.** Descriptions, no pass or fail. There are three recessions in the readable years (2001, 2008, 2020), six hiking or cutting cycles with data on every maturity: the text says where a number rests on a handful of cases.

## Rules fixed before the run (added to the plan before any panel was computed)

- **Single episodes (§6).** 2020-03-02 to 2020-03-31 (the dash for cash); 2022-01-03 to 2022-12-30 (the inflation sell-off); 2023-07-31 to 2023-10-31 (term premium and supply); 2025-04-01 to 2025-04-30 (tariffs). Windows are fixed here, not read from the data.
- **Policy cycles (§5).** First and last move of each cycle, typed by hand and each checked against the FRED DFF series (the median effective rate of the ten sessions after the date against the ten before it, 15 bp or more in the direction of the move): hikes 1994-02-04 to 1995-02-01, 1999-06-30 to 2000-05-16, 2004-06-30 to 2006-06-29, 2015-12-16 to 2018-12-19, 2022-03-16 to 2023-07-26; cuts 1995-07-06 to 1998-11-17, 2001-01-03 to 2003-06-25, 2007-09-18 to 2008-12-16, 2019-07-31 to 2020-03-15, 2024-09-18 (the last cut of this cycle is not known inside the data). A date that fails the check is dropped and named.
- **Inversion spells (§4).** A spell is at least three months in a row with the monthly mean of 10-year minus 2-year (and of 10-year minus 3-month) below zero; re-steepening is the first month after it with the spread at or above zero. Every spell since 1993 is listed with what followed, the 2022-23 one included.
- **Stress episodes (§7).** The SPY closes 10% or more below its highest close of the past 252 sessions; one episode ends when it is back within 5% of that high. The "bond move" is the first session between 60 sessions before the equity peak and 60 after the crossing on which the 21-session change of the 10-year yield is 50 bp or more in absolute value; the days between it and the stock crossing are listed, negative meaning bonds first.
- **Tails.** Daily tails are read at 1% and 5% (the samples have more than 1,000 days); monthly tails only at 5%. Each tail number is shown with and without the 2020-02-20 to 2020-04-30 window and the 2007-06 to 2010-12 window.

## Changes made after the first run (listed here, 2026-12-22)

- **Policy-date check.** The first version checked a date by the change of the effective rate over ten calendar days (20 bp). Year-end spikes broke it (the January 2001 cut read +57 bp). It became the median of the 10 sessions after the date minus the median of the 10 before, 15 bp in the direction of the move; a date that fails is dropped with its windows and named on the page. The dates themselves were not changed.
- **Leverage test (§3).** A comparison with the best 5% of days (the volatility after good days) was added beside the worst 5%, because volatility rises after any large move and only the difference between the two is the equity-style leverage effect.
- **Stress episodes (§7).** The ones that share an equity peak were merged into one, and the IEF and TLT return from the equity peak to its low was added.
- **Face value (§6).** CFTC positions are shown in dollars of face value (2-year contract $200,000, others $100,000) so the six contracts can be added.
- **Policy cycles, corrected after the run (lead, 2026-12-22).** The typed cut cycle "1995-07-06 to 1998-11-17" had a hike inside it (1997-03-25), so it was not one cycle. It is split into 1995-07-06 to 1996-01-31 and 1998-09-29 to 1998-11-17; the other cycles are unchanged and, by the Federal Reserve's published policy-rate history, contain no move in the other direction. The 1998-09-29 first cut fails the effective-rate check (−8.5 bp) and its before and during windows are dropped.
- **CME wording.** No CME price is read, so the page needs no hold-back for the Databento terms; the line in the first section that said so is withdrawn. Sign-off lines corrected (lead, 2026-12-22, from docs/data/ledger.jsonl): every input is signed off, so nothing waits for a data sign-off; the NBER dates are a public table copied into `nber_cycles.yaml`, named by source.

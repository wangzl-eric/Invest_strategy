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

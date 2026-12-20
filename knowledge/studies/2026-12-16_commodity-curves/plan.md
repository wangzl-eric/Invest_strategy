# G145 plan: why the commodity ETFs earned about nothing in the training years

> **Note, 2026-12-21 ([G197](../2026-12-19_eda_commodity-trend-carry/signoff_reread.md)), on the results page `commodity_curves.html`.** Outside the pysystemtrade sign-off: the curves of sugar, coffee, cocoa and cotton
> (daily prices after 2010-06), and DBA's split into price (+2.8% a year) and roll (−4.0%), where these four carry 41% of the fitted weights.
> Not resting on that data: the USO, CPER and GSG splits, DBA's total of −1.1% a year, and the conclusion (contango and near-zero bills). No number was changed.
> The note is here because the page cannot be rebuilt yet (its chart is older than G154, and its curves have no model ids); the builder adds it to the page at the next rebuild.

Written 2026-12-16 before any decomposition was computed. One probe was run before this plan: it read the CL curve, the ETFs' first dates and the bill rate, to see what data exists (looks.jsonl, look 0).

**Question** (owner by voice, relayed by the lead): "你能帮我看一下商品期货的这个 curve…从零八年到二零二零年几乎就没怎么赚钱…是因为这个商品期货的 curve 是 backwardation。"
The base book's commodity module (USO crude, CPER copper, DBA agriculture, GSG broad GSCI) earned about nothing or less over the training years (G141: Sharpe −0.20 at 10% volatility). Was it the futures curve (contango costs a long holder; backwardation pays), falling prices, or both? I test which. I do not assume it.

**Kind:** descriptive study. No trial, no signal, nothing fitted for a decision. Every computation run is a line in `looks.jsonl`.

**Window:** futures from 2010-06-07, the first session in the signed-off CME chains, to 2021-12-31, the end of the training years. Nothing after 2021-12-31 is read (the bill rate and ETF prices are read with the clock at 2021-12-31). The ETFs' total returns are also shown from each fund's first day, but the decomposition starts in 2010-06, and for CPER in 2011-11.

## Data
- CME daily settlements: `databento/futures_chain/cme/1d` and `cme_ext/1d`, both signed off WARN. Roots:
  - energy: CL, BZ, HO, RB, NG
  - metals: HG, GC, SI
  - grains: ZC, ZS, ZW, KE
  - livestock: LE, GF, HE
- Softs (sugar, coffee, cocoa, cotton) are not in the CME chains, and the ICE pull starts 2018-12 with closes, not settlements. So they come from `pysystemtrade/futures_chain/pst/native` (signed off WARN, DX120): the held contract and the next contract, by pysystemtrade's roll calendar. The page says this source is mixed.
- ETF daily total returns: `yfinance/bars/etf_us/1d`, the research facade the books use.
- Bills: DTB3 from `fred/macro/global/native`, published rate / 252 per session, the review's convention.

## Method
1. **The curve per root.** carry = (ln F_front − ln F_next) × 365 / (days between their expiries), annualised. It is the same as the lead's $(F_1/F_2-1)\times 12/\Delta m$ in log form, by days. Positive means backwardation, which pays a long holder; negative means contango, which costs a long holder. The same is computed front against third. By year: the average carry and the share of sessions in contango. Code: `alpha_research.quant_data.futures.curve_features` (Koijen et al. 2018 carry). For the softs, held against next in the pysystemtrade table.
2. **One root's return, split.** Hold the front contract and roll before expiry (the platform's continuous series, roll on open interest). Daily log excess return = Δln(price of the contract held). That equals the change in the front-month price (the "spot" proxy; a true spot price is not in the data) plus the roll part: on a roll day, ln(old contract / new contract). In contango the new contract costs more, so the roll part is negative.
3. **One ETF's total return, split** into four parts, each in log form, so they add up to the total:
   - front-month price change
   - roll yield
   - bills (collateral)
   - fees and other = total − the first three
   The futures each fund holds:
   - USO: CL front month. USO rolls over about four days before the front expires, and from 2020-04 it spread across later months; the difference lands in "fees and other".
   - CPER: HG. Its index picks among the near contracts; approximated by the active-month HG series.
   - DBA and GSG: weights fitted by non-negative least squares of the fund's daily excess return on the roots' daily excess returns, 2010-06 to 2021-12. This is return-based style analysis, an approximation of the index weights, and the page says so. The fitted weights and the R² are shown.
     - DBA roots: ZC, ZS, ZW, KE, LE, GF, HE, and from pysystemtrade sugar, coffee, cocoa, cotton.
     - GSG roots: CL, BZ, HO, RB, NG, HG, GC, SI, ZC, ZS, ZW, KE, LE, GF, HE. The industrial metals traded on the LME are not in the data; they land in "fees and other".
4. **Table.** For each ETF, the total and each part as % a year (log, annualised), for:
   - all of 2010-06 to 2021-12
   - 2010-2014, 2015-2016, 2017-2019, 2020-2021
   - plus the ETF total from its first day.
5. **Charts.** One heatmap of average carry by root and year, plus a line per root. For each ETF, the cumulative parts drawn with `knowledge.shared.book_chart`, daily, Chinese names, the method explained before the curves.

## What would change the reading
- If the roll part is near zero and the front-month change carries the loss, the owner's curve story is wrong: prices fell.
- If the roll part is strongly negative (contango), the owner's instinct about the curve is right but the sign is the other way: contango, not backwardation, cost the money.

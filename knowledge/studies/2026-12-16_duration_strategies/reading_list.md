# 2026-12-16: created by researcher session spare-4 (lead goal G147, owner by voice 2026-12-16).

# Reading list: Treasury strategies that are not outright duration (G147)

Scores run 1 to 5 on three dimensions:
- **C, credibility:** author, venue, method.
- **R, relevance:** relevance to our case, which is replacing the base book's duration module with a trade that does not
  hold the level of rates; the data are ETFs, CME Treasury futures from 2010-06 and FRED yields, and the training years end
  2021-12-31.
- **A, actionability:** whether we can test or build it with the data we have.

Under CLAUDE.md, only a source with 3 or more on all three gets a deep read or a card. The others are listed so nobody
reads them again by accident.

How each source was checked:

| Mark | Meaning |
|---|---|
| **verified** | full text read on the web |
| **abstract** | the abstract or the publisher's summary read on the web (the NY Fed, the RePEc record) |
| **author summary** | the author's own column or slides |
| **own note** | read earlier, the repo note cited |
| **book** | the owner's PDF, read earlier, the note cited |
| **not opened** | search snippets or secondary summaries only; the numbers are shown as the secondary source states them |

Checked 2026-12-16. Paywalled full texts (RFS, JF, JFE, Review of Finance) were not opened. NBER conference PDFs timed out,
and the Bank of Finland site sits behind a bot check, so it was not tried again.

## Read first (in this order)

| # | Source | Why first | C | R | A | Checked |
|---|---|---|---|---|---|---|
| 1 | Durham (2013), "Momentum and the term structure of interest rates", FRBNY Staff Report 657 | The closest test of the owner's idea. It trades momentum along one Treasury curve, duration-neutral. Long-only: up to 120 bp a year, information ratio 0.79. Long-short: 207 bp, information ratio 1.01. Sample Dec 1996 to Jul 2013, with low costs assumed. Returns are positively skewed. | 4 | 5 | 4 | abstract |
| 2 | Sihvonen (2024), "Yield curve momentum", *Review of Finance* 28(3), 805-830 | Last month's Treasury return predicts next month's, and the effect is gone after one month. It comes from the **level** factor and is not spanned by today's yields. It survives costs, and futures can trade it. | 4 | 4 | 4 | author summary (VoxEU, 2024-02-24) + abstract |
| 3 | Hoffstein (2019), "Yield curve trades with trend and momentum", Newfound Research | 2y, 5y and 10y futures. Time-series momentum on a duration-neutral **slope** portfolio beats holding it, best at 4 to 8 month lookbacks. The level portfolio loses to buy-and-hold, and curvature shows no edge. Gross of costs; lookbacks from 1 to 14 months scanned. | 3 | 5 | 5 | verified |
| 4 | Koijen, Moskowitz, Pedersen & Vrugt (2018), "Carry", *JFE* 127(2), 197-225 | Carry predicts returns in global bonds, in level and in **slope (10y-2y)**. The dynamic part of the timing earns 86% (level) and 99% (slope) of the carry profits. | 5 | 4 | 4 | abstract (published-version figures as quoted in a search summary; table not opened) |
| 5 | Cieslak (2018), "Short-rate expectations and unexpected returns in Treasury bonds", *RFS* 31(9), 3265-3306 | Short-rate forecasts err most in recessions and easing cycles: investors expect rates too high, so bond returns are under-forecast. About 80% of the 1-year error is the real rate, and over half of that is the Fed easing more than expected. This is the mechanism behind "cuts flatten the inverted curve back to normal". | 5 | 5 | 3 | abstract |
| 6 | Hillenbrand (2025), "The Fed and the secular decline in interest rates", *RFS* 38(4), 981-1013 | The fall in long Treasury yields since 1989 happened in the 3-day windows around FOMC meetings; moves outside them tend to reverse. | 5 | 4 | 3 | abstract |
| 7 | Thornton & Valente (2012), "Out-of-sample predictions of bond excess returns and forward rates: an asset allocation perspective", *RFS* 25(10), 3141-3168 | Forward-rate models do not beat a no-predictability benchmark for an investor out of sample, and they do worse over time. | 5 | 5 | 4 | own note (`knowledge/papers/paper_notes_thornton_valente2012.md`) |
| 8 | Bauer & Hamilton (2018), "Robust bond risk premia", *RFS* 31(2), 399-448 | Small-sample tests flatter the macro predictors. Once corrected, the information about bond premia is mostly in the curve itself. | 5 | 4 | 3 | abstract + author summary (VoxEU) |

## Deep read (3 or more on all three)

| Source | C | R | A | Checked | One line |
|---|---|---|---|---|---|
| Brooks & Moskowitz (2017), "Yield curve premia", working paper (AQR / Yale) | 3 | 4 | 4 | abstract (text quoted in search) | Value (yield minus expected inflation) subsumes level; momentum and carry subsume slope and curvature, across countries. Unpublished as far as the search shows, hence C3. |
| Asness, Moskowitz & Pedersen (2013), "Value and momentum everywhere", *JF* 68(3) | 5 | 3 | 3 | not opened (CFA digest) | Value and momentum premia in 10 countries' government bonds, 1982-2011; the combination beats either. |
| Moskowitz, Ooi & Pedersen (2012), "Time series momentum", *JFE* 104(2) | 5 | 3 | 4 | abstract | 58 futures including bond futures; 12-month time-series momentum. Already our TREND module. |
| Cieslak & Povala (2015), "Expected returns in Treasury bonds", *RFS* 28(10) | 5 | 3 | 3 | abstract + working-paper text | Cycle factor (yields minus trend inflation): R² up to 50% in sample and 30% out of sample in a later working paper. The published table was not checked. |
| Adrian, Crump & Moench (2013), "Pricing the term structure with linear regressions", *JFE* 110(1) | 5 | 3 | 3 | abstract | The ACM term premium, which beats Cochrane-Piazzesi (2008) out of sample. Free daily series from the NY Fed, not in our lake. |
| Gliner, *Global Macro Trading* (2014), ch. 9 | 4 | 4 | 4 | book (`knowledge/books/2026-03-27_global_macro_trading_gliner/notes/ch09_notes.md`) | Size curve trades DV01-neutral; carry and roll-down matter as much as direction. |
| Darbyshire, *Pricing and Trading Interest Rate Derivatives* / FIRV map | 4 | 3 | 3 | book (`knowledge/books/2026-03-26_fixed_income_relative_value_analysis_2e/darbyshire_map.md`) | PCA-neutral butterflies; mean reversion of 2s5s10s fitted as Ornstein-Uhlenbeck (our notebook). |
| ING (2023-04-19), "Looking past the peak of Fed key rates" | 3 | 5 | 3 | not opened (investing.com copy) | Four hiking cycles, 1994-2015: 2s10s steepens only once cuts become imminent, not at the last hike. |

## Read, below 3 on one score (no follow-up)

| Source | C | R | A | Checked | Why not further |
|---|---|---|---|---|---|
| Cochrane & Piazzesi (2005), "Bond risk premia", *AER* 95(1) | 5 | 3 | 2 | own note | Tent factor, R² up to 44%, in sample only; out of sample it fails for an investor (Thornton-Valente). |
| Ludvigson & Ng (2009), "Macro factors in bond risk premia", *RFS* 22(12) | 5 | 3 | 2 | abstract | Needs about 130 macro series in real-time vintages; Bauer-Hamilton shrink it. |
| Gargano, Pettenuzzo & Timmermann (2019), "Bond return predictability", *Management Science* 65(2) | 5 | 3 | 2 | abstract | Out-of-sample gains from forward spread + CP + macro, after estimation error; same data problem as Ludvigson-Ng. |
| Fama & Bliss (1987), *AER* 77(4); Campbell & Shiller (1991), *RES* 58(3) | 5 | 3 | 3 | own note (via `paper_notes_cochrane_piazzesi_2005.md`, `paper_notes_fama1984.md`); not reopened | The forward-rate bias: a steep curve predicts excess returns on long bonds and no rise in long yields. Our IDEA-049 (carry) tests exactly this. |
| Lucca & Moench (2015), "The pre-FOMC announcement drift", *JF* 70(1) | 5 | 3 | 2 | working-paper text (FRBNY SR 512, as quoted) | Equities drift up before FOMC; Treasuries do not. A 2026 draft (Pan & Peng) claims a long-bond drift; C2 until published. |
| WisdomTree (2024), "Steeper curves ahead" | 2 | 5 | 3 | not opened | "Every cut cycle in 35 years steepened at some point": a description, not a test. |
| Mean-reverting curve trades (SMU working paper, Scribd copy) | 2 | 3 | 3 | not opened | Curvature reverts to its mean before costs; no publication found. |
| Pan & Peng (2026 draft), pre-FOMC drift in long Treasuries | 2 | 3 | 2 | not opened (slides) | Unpublished, contradicts Lucca-Moench. |

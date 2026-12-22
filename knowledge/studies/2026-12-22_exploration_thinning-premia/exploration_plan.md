# Exploration plan (G249): which premia are thinning?

2026-12-22, researcher session spare-1, on the research lead's plan (`2026-12-22_G249/plan.md`). A cross-card read: no card,
no trial, no counted look, no new screen, no verdict changes. **This file is committed before any number is computed**: nothing
below has been run, and no return of any premium has been looked at.

## Question

A premium is a price: what someone pays to be rid of a risk. For each premium we have studied or hold: is the pay lower than it
was, is the drop larger than bad luck, and did more sellers arrive? The use: which premia the base book may count on, and at what
level.

- price down, quantity up: more sellers came (变薄); likely to last.
- price down, quantity down: the buyers of protection left; may come back.
- price down, quantity flat or unknown: luck or rest (歇着); the page says which of the two cannot be told apart.

## Premia, data, quantity

| # | premium | who pays | data (all on this Mac) | quantity |
|---|---|---|---|---|
| 1 | size (SMB), value (HML), profitability (RMW), investment (CMA), momentum (Mom) | investors who want the glamorous, the safe-looking, the recent winners | Ken French monthly files in the lake (`ff3_monthly`, `ff5_monthly`, `mom_monthly`), loaded with a filter on `series` so that Mkt-RF before 1993 (RES-001, RES-002) never enters memory; the unit of `value` is checked first | none exists: written on the page, not guessed |
| 2 | equity, term, TIPS, credit, commodity, gold modules, excess of cash | holders who need the asset | the saved module series (read as `2026-12-16_eda_modular-book/explore_cells.py` reads them); SPY and Treasuries from 1993 | Treasury holders of G252 (quoted); CFTC for commodities |
| 3 | selling volatility: VIX minus the next 21 sessions' SPY volatility, from 1993 | funds that must cap losses | FRED VIXCLS, SPY (public); IDEA-079, 080, 082 by period only as recorded and **only on the page** (CME-derived) | CFTC VIX and S&P futures positions; launch dates of option-income ETFs from the issuers' own pages (read, not downloaded) |
| 4 | our recorded books: carry 049, auction cycle 074, rebalancing 006, seasonality 056, low beta 008, long-term reversal 062, the three trend books | see each card | the saved stages, with the split of G250 (fixed tilt and changes) by window; 053 and 050 on the page only | none |
| 5 | cards that already saw a fade: IDEA-077 (2000 to 2010 +2.1 points a year, 2011 to 2021 -0.4), IDEA-076, others in the findings library | see each card | `findings.yaml` files, the card's own numbers, one line each | none |

Every return is written "before costs" or "after costs" beside the number; the factor files are before costs and before short
fees, and the page says so in every table that holds them. Every table column names its unit. No number that comes from CME
settles (IDEA-053, 050, 079, 080, 082) is written in a committed file.

## Windows, fixed now

(a) the first paper's own sample; (b) from its sample end to its publication; (c) from publication to 2016-12; (d) 2017-01 to
2025-09. For each premium one named first paper, with sample end and publication date read on the paper's or journal's page, linked
on the page (if not opened, the page says so). The outside base rate quoted from the abstract of McLean and Pontiff (2016): 26%
lower out of sample, 58% lower after publication (verify on the page of the paper before quoting).

## Panels (at most six charts)

1. Table: premium, who pays, mean per year, volatility, Sharpe and t per window, change from (a) to (d) with its standard error,
   status.
2. Rolling five-year mean of each premium with a band of two standard errors, small multiples; the intuition stated with its
   number (a premium with a Sharpe of 0.4 still loses over five years in about one case in five by the normal formula).
3. Price beside quantity where a quantity exists: two panels under each other, never two axes; no regression of later returns on
   the quantity.
4. Pairwise correlation of the premia, 2007 to 2015 and 2016 to 2025-09, with and without 2008-06..2009-02 and
   2020-02-20..04-30.
5. After costs: for our own books, what is left per window.
6. Verdict table for the base book: count on it, count on less, cannot tell. A reading, not a rule; no weight is changed.

Every drop is shown with and without its largest episode. A 1% tail needs at least 1,000 observations, else 5%. A t value of a
near-zero part is starred. Real data only, no resampling, one vendor per comparison.

## Hypotheses (written down, not tested; at most two)

Written after the panels were read (see README.md): (1) other countries' government-bond futures if Treasuries are thinning; (2) non-US factor data for CMA and HML.

## Not done without the lead's word

Any split of later returns by something known earlier (a counted look), any download, any date outside these rules.

## Status when this file was written

The weekly usage was at 80% (the lead's stop line is 84%) and this session's context at 88%, so this commit holds the plan only.
The script, the page, the README and the findings are not written. Nothing was computed.

## Deviations (added 2026-12-22 after the panels were run)

- No paper's own page could be opened for the sample periods (publishers returned 403); the sample columns of windows (a) and (b) are
  the commonly cited ones and are marked "not opened" (`papers_checked.md`). Banz's sample is unresolved (1926-1975 or 1936-1975).
- Asset classes and selling volatility have no first paper: their windows are fixed calendar eras (1993-2000, 2001-2009, 2010-2016, 2017-2025-09);
  the saved modules end 2021-12, so three eras of their own.
- The "largest episode" of window (a) is its best 12 consecutive months; of window (d) the plan's two crisis spans at monthly resolution.
- Only DIVO's launch date was read of the option-income funds (other issuer pages gave none or refused).
- The status and verdict thresholds (t -1.0, -2, -1.6) were chosen after the numbers were seen.

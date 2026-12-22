# Exploration (G249): which premia are thinning?

2026-12-22, researcher session spare-1, on the research lead's plan. A cross-card read: no card, no trial, no counted look, no
new screen, no verdict changes. All of this data had been seen before, so every finding is a lead to test, not a result.
Plan (committed before any number): [exploration_plan.md](exploration_plan.md). Script: `thinning_premia.py`; page builder
`build_page.py`; page checker `check_page.py`; notebook `eda.ipynb` (built from `explore_cells.py` by `make_notebook.py`).

**Page (on the owner's computer only):** `2026-12-22_哪些溢价在变薄_数据探索.html`, in this folder's git-ignored `data/` and in
`~/PA Investment/研究报告/`. It quotes the books that read CME futures curves (IDEA-053, 050, 079, 080, 082); their numbers are
not in this repository. This file and `findings.yaml` hold public data only (Ken French, FRED, yfinance, CFTC) and the
recorded books that do not read CME curves.

## What the data says (all returns before trading costs unless it says otherwise; factors also before short fees)

Stock factors, % a year (mean, months, t of the mean), windows (a) the first paper's own sample, (b) its end to publication,
(c) publication to 2016-12, (d) 2017-01 to 2025-09; change = (d) minus (a) in points a year ± its standard error; the last
column drops the largest episode (the best 12 months of (a); 2007-06..2010-12 and 2020-02..04 from (d)). The sample periods
were **not** read on the papers' own pages (publishers refused), see `papers_checked.md`; windows (a) and (b) depend on them.

| premium | first paper | (a) | (b) | (c) | (d) | change (d)-(a), points/year | without largest episode |
|---|---|---|---|---|---|---|---|
| SMB | Banz 1936-01..1975-12, pub. 1981-03 | +1.9 (480 m, t +1.2) | +14.7 (63 m, t +3.6) | +0.9 (429 m, t +0.5) | -3.0 (105 m, t -0.9) | -4.9 ± 3.6 (t -1.34) | -3.9 ± 3.7 (t -1.07) |
| HML | Fama and French 1963-07..1990-12, pub. 1992-06 | +5.1 (330 m, t +3.0) | +8.2 (18 m, t +1.0) | +3.5 (294 m, t +1.7) | -3.0 (105 m, t -0.7) | -8.1 ± 4.9 (t -1.65) | -5.0 ± 4.7 (t -1.05) |
| Mom | Jegadeesh and Titman 1965-01..1989-12, pub. 1993-03 | +9.9 (300 m, t +4.0) | +14.0 (39 m, t +2.2) | +5.1 (285 m, t +1.4) | +2.8 (105 m, t +0.6) | -7.1 ± 5.2 (t -1.36) | -6.0 ± 5.2 (t -1.16) |
| RMW | Novy-Marx 1963-07..2010-12, pub. 2013-04 | +3.3 (570 m, t +2.9) | +2.7 (28 m, t +0.7) | +1.1 (44 m, t +0.4) | +3.6 (105 m, t +1.4) | +0.3 ± 2.8 (t +0.10) | +1.4 ± 2.8 (t +0.50) |
| CMA | Cooper, Gulen and Schill 1968-07..2003-12, pub. 2008-08 | +5.5 (426 m, t +4.4) | -2.2 (56 m, t -1.1) | +2.1 (100 m, t +1.2) | -1.4 (105 m, t -0.5) | -6.9 ± 3.2 (t -2.16) | -5.7 ± 3.2 (t -1.77) |

- Four of five fell between (a) and (d); only CMA is beyond two standard errors (t -2.16, and
  -1.77 without its largest episode). One of five beyond two standard errors is not surprising.
  RMW did not fall (+0.3 points a year).
- No quantity exists for the stock factors: the page says so and does not guess. So a fall there cannot be told apart as
  thinning or resting.
- Selling volatility (VIX at the month's first session minus the next 21 sessions' SPY volatility, volatility points): monthly mean
  3.68 (1993-2000), 3.47 (2001-2009), 4.37 (2010-2016), 3.55 (2017-2025-09).
  CFTC VIX-futures open interest: 46,423 contracts in 2006, 461,616 in 2018, 372,657 in 2025
  (to September). Price steady, quantity up: not "price down, quantity up".
- SPY excess of cash, % a year: +11.9 (1993-2000), -1.1 (2001-2009), +12.8 (2010-2016),
  +13.2 (2017-2025-09). IEF excess of cash: +3.5 (2001-2009), +4.7 (2010-2016),
  -0.8 (2017-2025-09, t -0.4, includes 2022). Ten-year note futures (CFTC, share of open interest): asset-manager
  long 21% (2006) to 56% (2025), leveraged-fund short 12% to 45%.
- Mean pairwise correlation of the eight monthly premium series: -0.02 (2007-2015),
  -0.01 (2016-2025-09), about the same without 2008-06..2009-02 and 2020-02..04.
  An average near zero hides large pairs (the page shows the matrices).
- Recorded books after costs (not the two CME-curve books): 7 of 12 have a lower net Sharpe in the second half of their
  record than in the first; auction cycle +0.47 to -0.07, rebalancing +0.04 to -0.34.
  Halves of a record are not publication dates; several of these books were negative to begin with.
- Cards that already recorded a fade (their own numbers): IDEA-077 turn-of-month, after costs: +210 basis points a year 2000 to 2010
  (t 2.39), -37 in 2011 to 2021 (t -0.39). The option-selling cards 079, 080, 082 are on the page only.
- Outside base rate (Crossref abstract of McLean and Pontiff 2016, publisher page refused): predictor portfolio returns 26% lower out
  of sample and 58% lower after publication, across 97 predictors. A premium with a Sharpe of 0.4 shows a negative five-year
  mean about 19% of the time (normal formula), so one bad stretch proves little.

## Verdict table for the base book (a reading, not a rule; no weight is changed)

Count on it: equity premium (with the risk of a lost decade) and RMW. Count on less: HML, CMA, Treasuries (the last window holds the
2022 rate shock, so a thinning cannot be told from a one-time price move). Cannot tell: SMB, Mom, TIPS, credit, gold, commodities.
The lines at t -1.6 and "last window negative" were drawn after seeing the numbers.

## Two hypotheses (written down, not tested)

1. If Treasuries are thinning, other countries' government-bond futures should show the same "price down, quantity up" pattern:
   test on those markets with data not read here (needs a new card with `inspired by:`).
2. The fall of CMA and HML is a US-stock thing: test on non-US factor data (not in the lake; a download, the lead decides).

## Checks and limits

- Second method on the key numbers (regression on a window dummy, Welch standard error, convolution for the rolling mean) equals the
  first to 1e-8 (`data/second_method.json`).
- Page checker: every tagged number in the conclusion box and the "说明什么" lines equals `data/results.json` (`check_page.py`).
- Standard errors assume months are independent; with autocorrelation they are too small.
- Sample periods of the first papers are second hand (see `papers_checked.md`); only DIVO's launch date was read of the option-income funds.
- Reserved windows: Mkt-RF and RF before 1993 were never loaded (the query filters the date; one 1993+ read of Mkt-RF 2020-03 checks the unit).

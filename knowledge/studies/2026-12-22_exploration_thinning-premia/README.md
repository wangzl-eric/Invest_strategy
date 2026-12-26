# Exploration (G249): which premia are thinning?

2026-12-22, researcher session spare-1, on the research lead's plan. A cross-card read: no card, no trial, no counted look, no
new screen, no verdict changes. All of this data had been seen before, so every finding is a lead to test, not a result.
Plan (committed before any number): [exploration_plan.md](exploration_plan.md). Script: `thinning_premia.py`; page builder
`build_page.py`; page checker `check_page.py`; notebook `eda.ipynb`, with windows to
change (built from `explore_cells.py` by `python -m knowledge.shared.eda notebook <this folder>`); the line
derived from the VIX is drawn only when someone runs the cell, Cboe's terms).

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
  -1.77 without its largest episode). One of five beyond two standard errors happens by luck about one time in five.
  When the months of a year may be related (Newey-West, 12 months) the five t values are -1.33 (SMB), -1.36 (HML),
  -1.78 (Mom), +0.10 (RMW) and -1.84 (CMA): none reaches two.
- HML's loss since 2017 sits in the 12 months to 2020-09 (sum -42%): without them it earned +2.0% a year, and without its
  best 12 months as well (to 2022-11, +31%) -2.3%.
- RMW did not fall (+0.3 points a year), but its recent evidence is weak too: t +0.4 from publication to 2016, +1.4 since 2017.
- No quantity exists for the stock factors: the page says so and does not guess. So a fall there cannot be told apart as
  thinning or resting.
- Selling volatility (VIX at the month's first session minus the next 21 sessions' SPY volatility, volatility points): monthly mean
  3.68 (1993-2000), 3.47 (2001-2009), 4.37 (2010-2016), 3.55 (2017-2025-09).
  CFTC VIX-futures open interest: 46,423 contracts in 2006, 589,613 in 2017 (the most of any year), 461,616 in 2018,
  372,657 in 2025 (to September). Many more people came, the price did not fall.
- SPY excess of cash, % a year: +11.9 (1993-2000), -1.1 (2001-2009), +12.8 (2010-2016),
  +13.2 (2017-2025-09). IEF excess of cash: +3.5 (2001-2009), +4.7 (2010-2016),
  -0.8 (2017-2025-09, t -0.4, includes 2022).
- Treasuries in two parts (added in the lead's check, after the numbers had been seen; not in the plan). Same-month regression of
  IEF's return over cash on the change of the ten-year yield, % a year:

  | window | total | pay when the yield stands still (± standard error) | from the yield's own move | ten-year yield |
  |---|---|---|---|---|
  | 2002-08 to 2009-12 | +3.4 | +2.8 ± 0.5 | +0.6 | 4.51% → 3.85% |
  | 2010-01 to 2016-12 | +4.7 | +3.2 ± 0.3 | +1.5 | 3.85% → 2.45% |
  | 2017-01 to 2025-09 | -0.8 | +0.7 ± 0.3 | -1.5 | 2.45% → 4.16% |
  | 2017-01 to 2021-12 | +2.6 | +1.2 ± 0.2 | +1.4 | 2.45% → 1.52% |
  | 2023-01 to 2025-09 | -0.9 | -0.2 ± 0.6 | -0.8 | 3.88% → 4.16% |

  The part that is a price fell from 3.2% to 0.7% a year, and to about zero from 2023, because short yields caught up with long
  ones. A flat curve also holds expected rate cuts, so not all of it is a thinner premium. The rest of the bad years is the
  rise of yields, which happens once.
- Ten-year note futures (CFTC, share of open interest): asset-manager long 21% (2006) to 56% (2025), leveraged-fund short 12%
  to 45%. The two rise together: most likely the two sides of the basis trade (funds hold cash Treasuries financed by repo
  against short futures; [Fed note, 2023-08-30](https://www.federalreserve.gov/econres/notes/feds-notes/recent-developments-in-hedge-funds-treasury-futures-and-repo-positions-20230830.html)),
  so it does not show that more people came for the premium of holding Treasuries.
- A realised return is a rough price for stocks and bonds: while a premium thins, prices rise first and returns look good. So good
  stock returns since 2010 do not prove that the premium is still as large.
- Mean pairwise correlation of the eight monthly premium series: -0.02 (2007-2015),
  -0.01 (2016-2025-09), about the same without 2008-06..2009-02 and 2020-02..04.
  An average near zero hides large pairs (the page shows the matrices).
- Recorded books after costs (the ten that do not read CME curves): 6 of 10 have a lower net Sharpe in the second half of their
  record than in the first; auction cycle +0.47 to -0.07, rebalancing +0.04 to -0.34.
  Six of ten is what a coin gives, and three of the books are trend books on the same markets. Halves of a record are not
  publication dates; several of these books were negative to begin with.
- Cards that already recorded a fade (their own numbers): IDEA-077 turn-of-month, after costs, both books at 10% volatility: +3.8% a year 2000 to 2010
  (t 1.39), -3.2% in 2011 to 2021 (t -1.14), +0.2% over all (t 0.10); corrected 2026-12-24, the first text compared books of
  unequal risk (+210 and -37 basis points). The option-selling cards 079, 080, 082 are on the page only.
- Outside base rate (Crossref abstract of McLean and Pontiff 2016, publisher page refused): predictor portfolio returns 26% lower out
  of sample and 58% lower after publication, across 97 predictors. A premium with a Sharpe of 0.4 shows a negative five-year
  mean about 19% of the time (normal formula), so one bad stretch proves little.

## Verdict table for the base book (a reading, not a rule; no weight is changed)

No fall seen: RMW (recent evidence weak), the price of selling volatility, the equity premium (this measure cannot tell). Pays
less: Treasuries when yields stand still. Perhaps thinner, not firm: CMA. Cannot tell: SMB, HML, Mom, TIPS, credit, gold,
commodities. None of it is enough to change a weight; the five stock factors are not in the base book. The readings were
written after seeing the numbers.

## Two hypotheses (written down, not tested)

1. Treasuries pay less because the curve is flat, not because more people hold them. Test on other countries' government-bond
   futures with data not read here: does each market's pay at unchanged yields follow the slope of its curve, and is there a
   fall over the years left after the slope? Only that fall would be a thinning (needs a new card with `inspired by:`).
2. The fall of CMA and HML is a US-stock thing: test on non-US factor data (not in the lake; a download, the lead decides).

## Checks and limits

- Second method on the key numbers (regression on a window dummy, Welch standard error, convolution for the rolling mean) equals the
  first to 1e-8 (`data/second_method.json`).
- The lead recomputed the factor table, SPY, IEF, the volatility gap and the CFTC shares from the raw lake files: all agree. The
  lead then corrected the reading of Treasuries, of RMW and of the open interest on the page and here (2026-12-22).
- Page checker: every tagged number in the conclusion box and the "说明什么" lines equals `data/results.json` (`check_page.py`).
- Standard errors in the table assume months are independent; the Newey-West line above drops that.
- Sample periods of the first papers are second hand (see `papers_checked.md`); only DIVO's launch date was read of the option-income funds.
- Reserved windows: Mkt-RF and RF before 1993 were never loaded (the query filters the date; one 1993+ read of Mkt-RF 2020-03 checks the unit).

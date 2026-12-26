# G281: does a second strategy help the base book, and does an optimizer beat equal volatility? (2026-12-23)

Saved daily series only, to 2025-09-30: no strategy run, no recorded screen read again, no card changed. Page (Chinese):
`2026-12-23_组合和优化器_参考资料.html`.

## Answer

1. **No second strategy at hand clearly improves the base book.** M-010 alone has Sharpe 0.59 (monthly, above cash,
   2005-10 to 2025-02, 233 months). A tenth of the risk in IDEA-070 long only gives 0.594 with its paper series and 0.574
   with its whole-share replay; at half, 0.51 and 0.40. SPY as a control gives 0.64 and 0.77: M-010 holds little stock
   risk in twenty strong US stock years. That is no advice to add SPY.
   Of 45 other saved books 8 clear the bar for a useful newcomer; after M-010 and SPY are taken out one still has t above
   2, the best of the 45 and a failed screen of its own.
2. **The default stays equal volatility.** Seven other ways of setting weights, 430 comparisons out of sample on five
   member sets (2004-03 to 2025-09 at most): 4 clearly better (t above 2), 61 clearly worse (t below −2). 57 of the 61 are
   the five methods that use correlations, nearly all on the set of 37 saved books, most of which failed their own tests.
   (Figure 5 counts 460 and 64: it adds 30 comparisons of equal volatility with itself, sized as a whole or not.)
3. **Past returns say little about the next years.** From one block of three years to the next, 2001-03 to 2025-02, the
   ranking by volatility holds (rank correlation 0.86), by correlation about half (0.61), by Sharpe ratio little: 0.27 on
   average over all 36 months the blocks can start in, 0.10 to 0.42. The optimizer that uses past returns looks best in
   hindsight and shrinks most (0.81 to 0.34 on the four members with IDEA-070). It is not the one that loses clearly:
   better than equal volatility on one of the five sets, worse on four, none of it clear.
4. **The next member** must earn something after the S&P 500 is taken out, have a correlation with M-010 below about 0.2
   and a Sharpe ratio of its own near 0.4 (0.37 at correlation 0.2 for +0.05 at a quarter of the risk).

## Correction, 2026-12-27 (G302)

IDEA-017's long-only book was booked wrong: two funds with one score tied for the one place and neither was bought. The
study now reads the repaired days (`optimizers.MENDED`, made by `2026-12-24_what_gets_in/correct_017.py`), and everything
that uses that book was computed again: its row in table 4 and its point in figure 4 (Sharpe 0.74 to 0.67, correlation
with M-010 0.22 to 0.38 and with SPY 0.48 to 0.73, t after M-010 2.6 to 2.2, after SPY too 1.8 to 0.9), and the member
sets `b` and `b1` (430 comparisons: from 6 better and 50 worse to 4 and 61). With the old book the code gives the old
`results.json` back in every number. The conclusions stand. The lead's box on the page still has the numbers of before.

## Files

| File | What it is |
|---|---|
| `study.py` | the mixes, the saved books, the bar for a newcomer; writes `results.json` |
| `optimizers.py` | eight ways of setting weights, walked forward (called by `study.py`, about 20 s) |
| `results.json` | aggregates, and the daily returns above cash of M-010, M-230, M-231 and M-001 at 10% volatility; no vendor price |
| `build_page.py` | the page; reads only `results.json` |
| `explore_cells.py`, `eda.ipynb` | the notebook: other members, shares and ways of sizing |
| `findings.yaml` | what is kept for later ideas |

```bash
export IBKR_SHARED_ROOT=<main checkout with data/ and data_lake/>
python knowledge/studies/2026-12-23_combination_and_optimizers/study.py
python knowledge/studies/2026-12-23_combination_and_optimizers/build_page.py
```

## How the numbers are made

- Two windows. 233 months: M-010's whole-share replay at $100,000, as its
  review saved it, full months both series share. 229 months (2006-09 to 2025-09): M-010's paper series,
  carried on to 2025-09-30 by `2026-12-12_base_book_components`, sizes from the volatility known a month earlier.
- With M-010's paper series over the same 233 months: alone 0.56, plus a tenth of IDEA-070 0.56 (paper), 0.54 (replay).
- Every member at 10% volatility, then risk shares. The 233-month table scales with the whole window (display only);
  with the past 36 months instead (197 months) M-010 is 0.485, plus a tenth 0.491 (paper), 0.476 (replay), 0.539 (SPY).
- Month-end drawdowns flatter: M-010 sized to 10% daily volatility is −28.4% on days (2020-03-18) and −14.0% on the month
  ends of the same series (229 months). Sized to 10% monthly volatility it is −16.4% on month ends. The page's table 11
  lists every version of the base book's Sharpe ratio and drawdown.
- Rank persistence: every one of the 36 start months once, so that the arbitrary start does not choose the number; the
  start months share most of their data and are no independent evidence.
- The replay of IDEA-070: $50,000, whole shares, next open, commissions with their minimum, 5 bp slippage. It also sells
  everything when the switch goes off; the paper book sells only to the edge of its no-trade band and keeps about a quarter
  of the position. The gap between the two series is part trading cost, part this unsold quarter.
- Optimizers: past 1, 3 or 5 years, monthly or quarterly, 5 bp of what is traded.
- t of a gap between two Sharpe ratios: Ledoit and Wolf (2008), dependent months allowed; optimizers: Newey-West.

## What was tried

751 combinations and 1,005 optimizer variants in the first pass, about 375 more in the check (nearly all repeats). The
best of so many is partly luck: the best of 45 saved books (IDEA-051 long-short, t 2.9 after M-010 and SPY) has a p-value
near 0.14 once multiplied by 45, and it failed its own screen.

## Left out

- Every book on exchange data (licence): in no number, chart, table or count here.
- Three of the 45 saved books read the VIX (IDEA-047 and both of IDEA-052): counted, not drawn. The 37-book set has these
  three and IDEA-096 as members.
- IDEA-074 (reading restriction): only in the total of 751.

## Limits

- Twenty years, one US bull market: gaps of 0.1 to 0.2 in Sharpe can mostly not be told apart (the exception: SPY beside M-010
  from 2010, t 2.2).
- "No equal-risk mix with 070 beats M-010" holds with sizes from all past years or fixed ones, not with 3 years (0.51
  against 0.49 long only, 0.55 long-short, 0.58 both) or 1 year. No gap is clear either way.
- The replay of IDEA-070 was made at one starting capital only.
- The paper series of IDEA-070 and the saved screen books take off only about 70% of the bill rate (rate / 360, trading
  days only). With all of it (the check rebuilt the paper book's daily holdings) IDEA-070 on paper is 0.22, not 0.24, and
  the mix with a tenth of it 0.592: no conclusion changes.

## Correction, 2026-12-24 (G291): cash taken off IDEA-096 twice

`optimizers.py` subtracted the bill rate from the series of IDEA-096 (`ladder_daily.csv.gz`, column R5), which
`ladder.py` had already saved above cash (`daily[rung] = tiers - rf`). Its Sharpe ratio over 2010 to 2021, on full
months, was 0.45 in this study; the saved series gives 0.66. The line is removed and the study run again from the same
saved series: no new test, no new trial. Only the optimizer results of the two sets that hold IDEA-096 (`b`, 37 books,
and `b1`, one per card) move; everything else in `results.json` is as it was.

| What | Before | After |
|---|---|---|
| IDEA-096, Sharpe 2010 to 2021 (monthly, above cash) | 0.45 | 0.66 |
| Set `b`, 3 years, monthly, Sharpe: EV / EC / ERC / MINV / MAXD | 0.59 / 0.52 / 0.31 / 0.11 / 0.13 | 0.60 / 0.53 / 0.32 / 0.11 / 0.13 |
| Set `b`, same: HRP / HRPu / MV | 0.40 / 0.44 / 0.52 | 0.41 / 0.44 / 0.52 |
| Set `b1`, same: EV / EC / ERC / MINV / MAXD | 0.62 / 0.50 / 0.68 / 0.51 / 0.71 | 0.63 / 0.50 / 0.69 / 0.51 / 0.71 |
| Set `b1`, same: HRP / HRPu / MV | 0.62 / 0.69 / 0.69 | 0.63 / 0.70 / 0.71 |
| Set `b` from 2011, ERC less EV: percent a year (t) | -1.2 (-1.0) | -1.2 (-1.1) |
| Set `b` from 2011, MINV less EV | -3.6 (-2.2) | -3.7 (-2.2) |
| Set `b` from 2011, MAXD less EV | -2.2 (-1.2) | -2.3 (-1.3) |
| Rank correlation of the Sharpe ratio, mean of 36 starts (lowest, highest) | 0.26 (0.10, 0.40) | 0.26 (0.10, 0.39) |
| Comparisons out of sample: clearly better / clearly worse, of 430 | 6 / 50 | 6 / 50 |
| The same with equal volatility sized as a whole, of 460 (figure 5) | 6 / 51 | 6 / 51 |

No conclusion changes: the default stays equal volatility. The page was rebuilt (the lead's box is kept as written) and
says at its top what was corrected. `eda.ipynb` shows set `a` and needs no change.

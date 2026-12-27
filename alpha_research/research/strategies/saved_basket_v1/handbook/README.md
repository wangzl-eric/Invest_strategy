# Handbook of the best saved basket (G307)

Made 2026-12-28 by the G307 researcher session. Plan: `docs/plans/2026-12-28_basket_handbook_plan.md`.
It re-reads saved results only: no backtest, no recorded run, no trial, no simulated or resampled number. The window
ends 2025-03-25. The basket and the strategies were picked on these years, so every number reads too good.

Page: `2026-12-28_存的篮子说明书_复核.html` (Chinese). Models: M-256 (as saved), M-257 (buy only).

## One ruler

Every book on the page is at 10% a year measured from its days, 60/40 and the S&P 500 and the two baskets alike
(`true_volatility`). Five of the six strategies trade at the open and 086 at the close: a day of the first group shares
its trading hours with the day before of the second and the night with the day of the same date, so the two groups are
set against each other on both days.

The basket page reads a basket on two clocks another way (each strategy's days, the correlations of their months:
`_volatility` in `alpha_research/portfolio/basket.py`), and 60/40 by its days. By days, with the shared half day added,
its "10%" line of the saved basket swings 10.68% and the buy-only one 9.91%. So the page's sizes are the basket page's times 0.936 and 1.009, and
its Sharpe ratios 0.88 and 0.81 where the basket page says 0.94 and 0.80. Section 1 shows both and says why.
`sizes.csv` and `exposure.csv.gz` hold the basket page's sizes; `on_one_ruler` rescales them on reading.

## One count of sizes

"How many times the capital" is counted as the 1.5 limit of the whole account counts it (`allocator.py`): bought plus
sold, one fund netted over the six strategies, cash funds (BIL, SGOV) left out. Column `held`, made by
`with_the_limits_count`; what stays sold short (`shorts_netted`) is counted the same way. The loan of section 11 is
counted strategy by strategy, longs only, not netted; the page says what netting would change (`netted` in
`numbers.json`).

## Rebuild

```bash
B=alpha_research/research/strategies/saved_basket_v1/handbook/build_basket_handbook.py
python $B data     # only where the saved runs and the price lake are (IBKR_SHARED_ROOT)
python $B numbers  # from the four data files
python $B page     # from numbers.json and the data files
pytest tests/unit/test_saved_basket_handbook.py
```

## Files

| File | What it is |
|---|---|
| `build_basket_handbook.py` | the three steps and every sum |
| `basket_handbook_page.py` | the words, tables and charts of the page |
| `daily.csv.gz`, `sizes.csv`, `exposure.csv.gz`, `sources.json` | written by `data` |
| `numbers.json` | written by `numbers`; the figures of the page's sentences |
| `second_reader.yaml` | the second reader's record: five answers in Chinese, each with a sentence of the page, and the fingerprint of the page they read; the answers are the reader's own words, never the author's |

## Provisional

- The numbers were recomputed by a second person with programs of their own, and the same person read every sentence. A
  change of a number, of the conclusions or of an explaining sentence makes `second_reader.yaml` out of date: the page
  has to be read again (`python -m knowledge.shared.guards read <page>`).
- Typed in the page module, not read from `numbers.json`: the publication lags of section 12 (`LAGS`, read from the
  runs' own stage data), "divided by 360, about 252 sessions, so about 70%", and what the cards say in words. Of these
  "a little over 20%" for 070 while its switch is off is tested from the files; "two thirds, one third" for 017 was read
  from the saved run (67.2% and 32.8% of days) and cannot be tested from the files here.
- The sentence of section 12 on what each strategy's own trades were charged (constant `COSTS`) is typed too, from
  the saved runs.
- A second person's own program gives the numbers on the one ruler: both baskets, the falls and the points by strategy,
  the basket without each strategy, the mixes, the loan, the regression on SPY and IEF, the ten worst months.
- The months in which the dollar fell too are dated by the dollar index's own days (six months). The first handbook
  dates them by the days of publication (five months, not the same ones) and says so on its page.
- Short borrow fees and the cost of re-sizing the strategies each month are not charged.
- 017 and 051 are drawn from their corrected curves (`knowledge/studies/2026-12-24_what_gets_in/`); their recorded
  verdicts stay.

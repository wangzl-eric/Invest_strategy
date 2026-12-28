# Handbook of the best saved basket (G307)

Made 2026-12-28 by the G307 researcher session. Plan: `docs/plans/2026-12-28_basket_handbook_plan.md`.
It re-reads saved results only: no backtest, no recorded run, no trial, no simulated or resampled number. The window
ends 2025-03-24. The basket and the strategies were picked on these years, so every number reads too good.

Page: `2026-12-28_存的篮子说明书_复核.html` (Chinese). Models: M-256 (as saved), M-257 (buy only).

## One ruler (replaced 2026-12-28, DX218)

Every series on the page is read close to close: a screen's book is marked at the close
(`alpha_research/portfolio/at_close.py`; the same trades at the same opens, the same costs). The volatility is the
standard deviation of the daily returns above cash times the square root of 252, for the two baskets, 60/40 and the S&P
500 alike, and the basket page computes it the same way. `sizes.csv` and `exposure.csv.gz` hold those sizes; nothing is
rescaled on reading.

Superseded: the earlier ruler for books on two clocks (`true_volatility`, `on_one_ruler`) and what it gave (Sharpe
ratios, interest on cash taken off, of 0.88 as saved and 0.81 buy-only). With the one ruler they are 0.86 and 0.78;
60/40 is 0.86.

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
| `second_reader_before_DX218.yaml` | the second reader's record of the page as it was before DX218; it does not speak for the page as it is now |

## Provisional

- Since DX218 nobody has recounted the numbers or read the page a second time. The pins in the builder (`KNOWN`,
  `KNOWN_WHOLE`) and in the tests are the builder's own measurements. A second reader writes `second_reader.yaml` (five
  answers in Chinese, each with a sentence of the page, and the fingerprint of the page they read; the reader's own
  words, never the author's) with `python -m knowledge.shared.guards read <page>`; until then guard E-10 is red, and it
  is red again after any later change of the page.
- Typed in the page module, not read from `numbers.json`: the publication lags of section 12 (`LAGS`, read from the
  runs' own stage data), "divided by 360, about 252 sessions, so about 70%", and what the cards say in words. Of these
  "a little over 20%" for 070 while its switch is off is tested from the files; "two thirds, one third" for 017 was read
  from the saved run (67.2% and 32.8% of days) and cannot be tested from the files here.
- The sentence of section 12 on what each strategy's own trades were charged (constant `COSTS`) is typed too, from
  the saved runs.
- The months in which the dollar fell too are dated by the dollar index's own days (six months). The first handbook
  dates them by the days of publication (five months, not the same ones) and says so on its page.
- Short borrow fees and the cost of re-sizing the strategies each month are not charged.
- 017 and 051 are drawn from their corrected curves (`knowledge/studies/2026-12-24_what_gets_in/`); their recorded
  verdicts stay.

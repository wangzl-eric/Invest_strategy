# Handbook of the best saved basket (G307)

Made 2026-12-28 by the G307 researcher session. Plan: `docs/plans/2026-12-28_basket_handbook_plan.md`.
It re-reads saved results only: no backtest, no recorded run, no trial, no simulated or resampled number. The window
ends 2025-03-25. The basket and the strategies were picked on these years, so every number reads too good.

Page: `2026-12-28_存的篮子说明书_复核.html` (Chinese). Models: M-256 (as saved), M-257 (buy only).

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
| `second_reader.yaml` | not there yet; written by the second reader, never by the builder's author |

## Provisional

- The numbers were recomputed by a second person; the page's words have had no second reader. The page says so until
  `second_reader.yaml` exists.
- The four publication lags of section 12 and the three figures of the second person's first remark are typed in the
  page module, not read from `numbers.json`.
- The sentence of section 12 on what each strategy's own trades were charged (constant `COSTS`) is typed too, from
  the saved runs.
- 2026-12-28: the author corrected every sentence the numbers did not carry. Not recomputed by a second person yet:
  points by strategy, the days above four times the capital, the basket without 016, half and half with the S&P 500,
  the regression on SPY and IEF, the lags and costs of section 12.
- Short borrow fees and the cost of re-sizing the strategies each month are not charged.
- 017 and 051 are drawn from their corrected curves (`knowledge/studies/2026-12-24_what_gets_in/`); their recorded
  verdicts stay.

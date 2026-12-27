### 2026-12-28 — G307: Handbook of the best saved basket (G307 researcher session)
- The owner, by voice: 「然后关于我存的那个篮子，你能看一下吗？就是那个最好的那个篮子，然后也做一个类似的说明书，可以吗？」
  and 「我觉得准确率和质量一定是最优先级的。然后，如果你把60-40这个策略当做一个策略，然后和我的这个底仓 combine 会不会更好？」
- Stage 1: data and numbers from saved results only, tested; a second person got the same numbers from the raw run files.
- Stage 2: the Chinese page (12 sections), M-256 and M-257 in the lineage registry, page tests. No backtest, no
  recorded run, no trial; four 60/40 mixes fixed before any number was seen and two with the S&P 500 added later
  (plan, section 9), after the 94 mixes the basket was picked from.
- One ruler for every book (plan, section 10): the basket tool measures a basket on two clocks by the correlations of
  months and 60/40 by its days; by days, with the shared half day added, the saved basket's "10%" line swings 10.68%. The page puts every
  book at 10% by days: Sharpe 0.88 as saved and 0.81 buy only, against 0.86 for 60/40 (the basket page says 0.94 and
  0.80; the page shows both). So the basket is level with 60/40, not a little better. Found by the second person's own
  program; two programs agree. The tool is not changed: its ruler is the owner's word.
- Corrected after a reading against the numbers: the deepest fall lies in the three months of the largest holdings, and
  no more is claimed (without 016 the 2018 fall is 14.8% instead of 20.6%, and March 2020 is then the deepest, 23.1%);
  what the basket is worth beside 60/40 rests on 2020 and 2017; 049 reads five Treasury yields, not two.
- The months in which shares, Treasuries and the dollar all fell are dated by the dollar index's own days: six, not the
  five of the first handbook, which dates them by publication and says so.
- After the second person had read every sentence (plan, section 11): sizes are counted one way on the whole page, the way
  of the 1.5 limit (1.87 times the capital on average as saved, 1.38 buy only; above 1.5 on 77% and 34% of days), so
  neither version may be held as it is; the words on 070, 016, 017, 086, whole shares and the half and half corrected.
- `knowledge/shared/book_chart.py`: `BookSpec.vol_how`, the words of the chart's note on how a mix of hours was measured
  (the default says what it said before).
- PR 506.
- Files: `alpha_research/research/strategies/saved_basket_v1/handbook/`, `tests/unit/test_saved_basket_handbook.py`,
  `alpha_research/research/lineage/models.yaml`, `docs/plans/2026-12-28_basket_handbook_plan.md`,
  `knowledge/shared/book_chart.py`, `tests/unit/test_book_chart.py`
- Status: IN PROGRESS

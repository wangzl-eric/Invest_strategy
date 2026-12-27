### 2026-12-28 — G307: Handbook of the best saved basket (G307 researcher session)
- The owner, by voice: 「然后关于我存的那个篮子，你能看一下吗？就是那个最好的那个篮子，然后也做一个类似的说明书，可以吗？」
  and 「我觉得准确率和质量一定是最优先级的。然后，如果你把60-40这个策略当做一个策略，然后和我的这个底仓 combine 会不会更好？」
- What it says: at the same 10% volatility the saved basket is level with 60/40, Sharpe above cash 0.88 against 0.86, one
  error of the gap 0.21; the buy-only version is a little below (0.81); after the interest on the borrowed money both are
  below. Being level rests mainly on 2020: without that year 0.75 against 0.89. Since 2022 nothing was earned above cash.
- How it was made: data and numbers from saved results only. No backtest, no recorded run, no trial. After the 94 mixes the
  basket was picked from, seven more were looked at: five with 60/40, to answer the owner's question, their form fixed
  before any number was seen (plan, section 9), and two with the S&P 500, added later. Models M-256 and M-257.
- One ruler for every book (plan, section 10): the basket tool measures a basket on two clocks by the correlations of
  months and 60/40 by its days. By days, with the shared half day added, the saved basket's "10%" line swings 10.68%. The
  page puts every book at 10% by days; the basket page shows 0.94 and 0.80 where this page has 0.88 and 0.81, and the page
  shows both. Found by the second person's own program. The tool is not changed: its ruler is the owner's word.
- One count of sizes (plan, section 11): the way of the 1.5 limit, bought plus sold, one fund netted, cash funds left out.
  As saved 1.87 times the capital on average, buy only 1.38; above 1.5 on 77% and 34% of days, so neither version may be
  held as it is. The deepest fall, 20.6% in ten sessions of 2018, came in the four weeks of the largest holdings.
- A second person recomputed the main numbers with programs of their own and read every sentence, in three rounds; all
  numbers agree, and what they found wrong in the words is corrected. Their five answers are in `second_reader.yaml`.
- The months in which shares, Treasuries and the dollar all fell are dated by the dollar index's own days: six, not the
  five of the first handbook, which dates them by publication and says so.
- `knowledge/shared/book_chart.py`: `BookSpec.vol_how`, the words of the chart's note on how a mix of hours was measured
  (the default says what it said before).
- PR 506.
- Files: `alpha_research/research/strategies/saved_basket_v1/handbook/`, `tests/unit/test_saved_basket_handbook.py`,
  `alpha_research/research/lineage/models.yaml`, `docs/plans/2026-12-28_basket_handbook_plan.md`,
  `knowledge/shared/book_chart.py`, `tests/unit/test_book_chart.py`
- The research lead recomputed with a program of their own, from the saved daily series: the sizes, the volatility with the half day put back, the
  Sharpe ratios of both versions, 60/40 and the S&P 500, the deepest falls, the years 2018, 2020 and 2022, the numbers without 2020, the ten worst
  months of the S&P 500 and one error of the gap to 60/40. All agree with the page, one unit of the last digit at most. The loan, the points by strategy and
  the mixes with 60/40 were checked by the second reader only. A verdict and a plan in words stand above section 1.
- Status: COMPLETE (the merge is the research lead's)

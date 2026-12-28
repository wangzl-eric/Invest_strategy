# 底仓说明书 (G307, 2026-12-27, base-book session)

A plain-Chinese page about the old base book M-010 (run `d8cba4eb`), from saved results only: no backtest, no trial.

| File | What it holds |
|---|---|
| `build_handbook.py` | the definitions, and the two steps `numbers` and `page` |
| `handbook_page.py` | the words and pictures; published-study numbers with their source file in `SOURCES` |
| `daily.csv.gz` | every daily series the page uses (books, parts of M-010, cost, weights, states) |
| `numbers.json` | every number computed for the page, full precision, with `made_on` and the window |
| `*_IDEA-037_底仓说明书_复核.html` | the page |

Which key of `numbers.json` stands behind which part of the page (for whoever recomputes it). The builder numbers the
tables in the order of the page, so they are named here by what they show:

| Page | Key |
|---|---|
| section 1: the four tiles and 表 1 | `books`, `months.M-010.both_down` |
| section 1: what is left after the loan; the fall of 2020 from end to end | `need`, `need.with_short`, `params.loan_spread`; `crashes` |
| section 2: growth chart and its two tables | drawn from `daily.csv.gz` by `knowledge/shared/book_chart`; the lines under them `books[].grew`, `paper`, `other_way.monthly` (60/40 put back once a month; `moved`: what is sold and bought a year for it, as a part of the book) |
| 图 2, what it holds | `held` |
| section 2: how the old book and 60/40 move together | `corr_months` |
| section 4: a card for each part | `parts`, `sure.minus_M-020`, `paper.minus_M-020`, `switch_years` |
| 图 3, the table of years, the mean without the best year, and without the year of the largest lead over 60/40 | `years`, `without_best`, `without_lead` |
| 图 4 to 9, the three deepest falls | `falls` |
| the two long falls cut in three pieces | `falls[].legs`, `falls[].adds`, `adds_ever`; yields from `yield10` (lake) |
| four kinds of month, and the same months by part | `months`, `month_parts` |
| falls of the stock market, recessions | `crashes`, `crash_unfinished`, `recession` |
| the falls cut after their first month and at the first rebalance; what the book held around it | `crash_cut`, `crashes[].cut`, `crashes[].held_change` |
| the lines under that table: how much hangs on where the falls are cut | `crash_lines` |
| storms by the VIX, and why the two storm rules disagree | `storm_vix`, `storm_vix.only_share`, `storm_vix.only_here`, `storm_vix.first_days` (lake, not in `daily.csv.gz`) |
| storms by SPY's own volatility; the sessions of a storm the data end in, left out | `storm`, `storm.*.cut` |
| 图 10 and the table under it | `sure` |
| 图 11 and the two tables under it, the months both fell | `joint.list`, `joint.kinds`, `joint.light`, `joint.rest`, `joint.crowded`, `joint.days` |
| the month in which stocks ended where they began and Treasuries fell; no change is not a fall | `joint.edge`, `params.no_change` |
| the rest of section 9, what it lacks | `months.M-010.both_down`, `other_months`, `falls`, `crashes` |
| section 10, borrowing; with the money for the short Treasuries SHY counted as borrowed too, as our engine does | `need`, `need.with_short`, `need.loan_cost`, `params.loan_spread`, `books` |
| section 11, how far a line of the old engine is off | `other_way.study` |

Where the four books come from: M-010 is the recorded run in whole shares. 60/40 (0.6 SPY and 0.4 IEF on every day) and
the S&P 500 (SPY) are the lake's total returns, compounded, without trading costs, as on every page (G308, G309). M-020,
the book without its trend switch, is the saved stream of `knowledge/studies/2026-12-12_base_book_components`. The engine
behind that stream and behind M-010's paper version adds the move of the night and of the day where they should be
compounded. The same study's 60/40 and S&P 500 stay in `daily.csv.gz` (`study_m001`, `study_m002`) only to show how little
that is.

The two limits of section 10 (1.5 times the capital, 1.5 points over the bill rate) are `PARAMS` of the builder; a test
holds them to `alpha_research/research/factory/factory_config.yaml`.

The falls of the stock market, the recessions and the storms by the VIX are those of `alpha_research/portfolio/bad_times.py`
(G309), the rules all books share. A stretch the book does not cover to its end is left out: the fall that began in
February 2025 is in no table and no sum, and a storm the data end in counts on neither side. The page works the
stretches out on the book's own days; the step `numbers` stops if the market's own calendar to 2025-09-30 gives other ones.

Everything about the VIX in `numbers.json` is a rounded result or a rounded share of the days: no value, no date and no
number of days, which would give a date away. Keep it so: the repo is public.

Rebuild, from the repo root with `PYTHONPATH=.`:

```bash
python alpha_research/research/strategies/base_book_v1/handbook/build_handbook.py numbers   # needs data/backtest_runs/d8cba4eb and the lake (IBKR_SHARED_ROOT)
python alpha_research/research/strategies/base_book_v1/handbook/build_handbook.py page      # the two committed files only
pytest tests/unit/test_base_book_handbook.py -q
```

# Holdout plan: the top five of G137 on 2022-01 to 2025-09, one run (goal G138)

<!-- 2026-12-15: created by researcher base-book-components (lead goal G138). Committed and pushed before any date
after 2021-12-31 is read. Nothing below is changed after the run. -->

**Why this run.** The owner, by voice on 2026-12-15 about 20:55, relayed by the lead: run the top five of G137 once on the
unseen years and draw in sample against out of sample, to see whether there is a symptom of overfitting. This is the
owner's word for the run; it overrides the 10% pre-trial line (DX130) for this one run. It is a **trial**: it uses up the
2022 to 2025-09 holdout for this family of books. The written prior is G137's
([candidate.md](candidate.md), "Written prior"): 1.2% to pass as `novel` at 14 tests. A FAIL is the expected result.

## 1. The five books

The top five of G137's 54 by the measure G137 picked with: the mean rank of Sharpe ratio, deepest fall, Calmar ratio and worst
month over 2005-09 to 2021, at 10% volatility (`results/grid.json`, `rank.all`). Ranks 4 and 5 tie at 8.75; the sixth is at
10.0, so the five are exactly these. Numbers below are G137's, saved 2026-12-15, at 10% volatility after the fact.

| rank | book (stocks % · sizing · trend score on · VIX line) | mean rank | Sharpe in sample | deepest fall | factor to 10% (train) |
|---|---|---|---|---|---|
| 1 | `10\|fixed\|all\|on` | 3.50 | 0.690 | -15.3% | 3.417 |
| 2 | `20\|fixed\|all\|on` | 4.50 | 0.642 | -15.7% | 2.377 |
| 3 | `10\|stocks\|all\|on` | 5.75 | 0.655 | -17.8% | 3.412 |
| 4 | `10\|stocks\|rest\|on` | 8.75 | 0.707 | -24.0% | 3.367 |
| 4 | `10\|book\|all\|on` | 8.75 | 0.797 | -18.6% | 3.421 |

These are G137's grid runs: no per-ETF, capital or drawdown limits, scaled to 10% volatility by the factor found on the training
years. Only the pick has a leave-one-year-out number, because leaving a year out changes which book is picked, not a fixed
book's returns.

**PRIMARY: the candidate of [candidate.md](candidate.md) exactly as written.** It is book 1 at its real size: $K = 3.66$, the
40% share of risk for stocks, 25% per ETF, 1.5 times the capital, the drawdown tiers, the VIX line. In sample: Sharpe 0.634,
4.40% a year over cash, deepest fall -12.4%. Picked again without each year: **0.582**. It is rank 1 by the measure, so no
conflict. The other four are a **diagnostic** of whether the in-sample order carries over. They are never a second chance to
pick a winner out of sample.

**References, same pass:** the recorded book (`rp_trend_book_v1` as rebuilt on the G134 bench), 60/40 (SPY 60, IEF 40,
monthly) and SPY bought and held.

## 2. The run

- **Window read:** 2005-09 to 2025-09-30. The years to 2021-12-31 are needed as warm-up and for the in-sample half of the
  picture. **Nothing after 2025-09-30 is read**: it stays untouched for a later formal final run.
- **Out of sample:** 2022-01-03 to 2025-09-30, about 3.75 years. **In sample:** 2005-09-01 to 2021-12-31.
- **Same as G137:** the G134 bench, costs (IBKR Tiered on $100,000 plus 5 bp a side, 1.5% a year over bills on borrowing),
  decision at the close, fill at the next open, monthly rebalance, VIX line read every close.
- **Frozen on the training years**, so that no later day changes a number set before 2022: the candidate's $K = 3.660399$;
  each book's factor to 10% volatility (table above; the candidate at real size 1.439; the references 3.858, 0.916 and
  0.512); the trend score's average
  scale used to set the stock sleeve's size and to match the rest with and without the score; the constants that give the
  volatility-sized books the volatility of their fixed versions. Each is computed on rows up to 2021-12-31 only.
- **Check before the run, train data only:** the same script with the clock at 2021-12-31 must give back G137's saved daily
  curves (cash, SPY, 60/40, the recorded book, `10|fixed|all|on`, the candidate) to within 1e-9 a day. Only if it does is the
  clock moved to 2025-09-30.
- **One run.** No book, parameter, window or measure is changed after it, and it is not repeated. If the program stops with an
  error before it writes any result, the error is fixed and the run started again; that is reported. Once results exist, no
  second run.

## 3. What is measured

For the five books, the candidate and the three references, in sample beside out of sample:

- Sharpe ratio over cash (three-month bills), return a year over cash, volatility, deepest fall, Calmar ratio (return a year
  over cash divided by the deepest fall) and worst month. Real size for the candidate and the recorded book; at 10% volatility
  by the frozen factor for all.
- The candidate against 60/40 at the same 10% volatility: difference in Sharpe ratio, deepest fall, Calmar ratio.
- **Both drawdown yardsticks:** DX107's deepest fall of 10% (return a year over cash once each curve is scaled so that its
  deepest fall is 10%, in sample and out of sample separately), and the owner's spoken "10% volatility, deepest fall 20 to
  25%, lower is better" (2026-12-14, **not confirmed in writing**): the deepest fall at 10% volatility.
- The worst out-of-sample stretch of the candidate, with its loss by holding, through the event-study module.

## 4. Symptoms of overfitting, fixed now

Yardstick: a Sharpe ratio measured on 3.75 years has a standard error near $1/\sqrt{3.75} = 0.52$; on the 16.3 training years
near 0.25. A change from in sample to out of sample is uncertain by about $\sqrt{0.52^2 + 0.25^2} = 0.57$ on its own. So this
picture **can** show a collapse (a drop of more than about 1.1) and **cannot** show a moderate loss of 0.3 to 0.5, which is the
size overfitting of a 54-book pick would usually have (the deflated Sharpe ratio left 52% confidence in sample).

- **(a) The primary falls more than the references.** The candidate's Sharpe ratio, out of sample less in sample, minus the
  same change of the reference, for each of 60/40 and the recorded book. Symptom if it is below $-1.96$ times its standard
  error, $\sqrt{2(1-\rho_{out})/3.75 + 2(1-\rho_{in})/16.3}$, with $\rho$ the correlation of the two books' daily returns
  over cash in each span. Both references are shown; the symptom counts if either shows it.
- **(b) The order does not carry over.** Spearman correlation between the five books' order in sample (the table above) and
  their order out of sample by the same mean rank of four numbers. Five points: **descriptive only**; no correlation of five
  points is read as evidence either way.
- **(c) Below the honest estimate.** The candidate's out-of-sample Sharpe ratio below the leave-one-year-out 0.582 by more than
  one standard error, that is below **0.07**.

**Readings.** *Symptom*: (a) or (c). *No symptom*: neither, and the out-of-sample Sharpe ratio at or above 0.582.
*Cannot tell*: neither, but the out-of-sample Sharpe ratio between 0.07 and 0.582.

## 5. The count and the verdict

- 5 looks at the holdout, on top of the 54 books of the sandbox (DX136, logged in `sandbox_log.jsonl`).
- **Verdict of record, for the candidate only:** the pass rule of G137's written prior. The Sharpe ratio over the 3.75 years
  must reach the review's bar for the number of tests (`base_book_v1/prior/prior.py`, `bar`: PSR 0.90 and the deflated
  Sharpe ratio of the tier), and at least 0.30; and its alpha over SPY and an equal-weight mix of the 18 ETFs must have t of
  1.96 or more. Tier `novel` (the card's), **18 tests**: the base book family's 13 and these 5. Shown beside it: 1, 14 and 29
  tests, and tier `documented`.
- Shown, not part of the verdict: the Sharpe ratio at three times the costs, and the deepest fall against 60/40's.
- The result goes on IDEA-095's card, in `sandbox_log.jsonl` as a line marked "holdout trial", and in the tracker.

## 6. The page

One small Chinese page: one chart, a line per book from 2005-09 to 2025-09 at 10% volatility on the frozen factors, one scale,
a vertical line at 2022-01-01; its table under it; in sample beside out of sample; three sentences on what the picture can
and cannot show, with the standard error; the reading against (a), (b) and (c); the worst out-of-sample stretch.

## Addendum before the run (2026-12-15, after the train-only check, before any later date was read)

The check of section 2 asked for "within 1e-9 a day". G137's saved curves are stored with 8 significant digits
(`variants.write_gz`, `%.8g`), so a day with a return above 10% is stored only to 1e-8. The first check gave largest gaps
of 5e-12 (cash) to 4.8e-9 (SPY, a 14% day of October 2008). The check is now: every day within half the last stored digit of
the saved value. Nothing else changes.

## Addendum after the run (2026-12-15 21:41): positions for the page

Positions exported by re-reading the recorded run for the page; no number of the run changed. The candidate was rebuilt with
the same frozen code and data path (`holdout.py --weights`), nothing after 2025-09-30 read. Before saving, its daily returns were
checked against the saved `candidate` column of `results/holdout_daily.csv.gz`: all 5,051 days equal at the stored 8 digits
(largest gap 5e-10). Saved: `results/holdout_weights.csv.gz` (the engine's held weights by ETF, daily) and
`results/holdout_sleeves.json`; one `sandbox_log.jsonl` line, kind "re-read", not a look and not a trial.

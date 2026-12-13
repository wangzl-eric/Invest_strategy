---
name: event-study
description: >
  Zoom into one stretch of a book's history and explain it: daily charts of prices, positions, loss by
  holding, macro and liquidity in the owner's fixed format, as an interactive page plus pictures for
  email. Use whenever the user says "event study", "episode review", "zoom into <period>", "what happened
  in March 2020", "why did the book lose money in <period>", "show me the worst drawdowns", "draw the
  crash", "事件研究", "放大看 <那一段>", "为什么亏", and after every backtest or re-read of a book, which owes a
  review of its three worst stretches. Runs `python -m alpha_research.backtests.reporting.event_study`;
  it reads saved runs, runs no backtest and spends no trial. What it suggests is a hypothesis, never a result.
---

# /event-study — zoom in, read, explain

The owner fixed the chart format on 2026-12-12 ("做 event study 就要这么做"). The module applies it. Never draw an
episode by hand, fill a gap, join weekly dots or drop the benchmarks. Full guide: `docs/guides/event_study.md`.

## 1. Pick the window

```bash
export PYTHONPATH=.
python -m alpha_research.backtests.reporting.event_study <run_id> --worst 3
```

Start a few days before the peak and stop a week or two after the trough; up to 62 calendar days every day is labelled.
A slide of many months is not an event: take its steepest leg and say that you did.

## 2. Draw it

```bash
python -m alpha_research.backtests.reporting.event_study <run_id> --start 2020-02-19 --end 2020-03-31 \
    --out data/event_studies/<run_id> \
    --phase "2020-03-06:2020-03-18:red:everything sold" --mark "2020-02-28:last rebalance"
```

Use phases for the legs you can name and marks for the book's own dates (its last rebalance before the fall). Open the
`.html` and look at it before you send it. The owner reads the page; the `.png` files are for an email body.

## 3. Read in this order

1. **Prices.** What fell, what held up? Did the usual hedge (Treasuries, gold) work?
2. **Positions.** What did the book hold going in? When did it next trade, and was that before or after the damage?
3. **Loss by holding.** Which holdings cost the money? The lines add up to the book, so name the largest two or three
   with their numbers. Read the table's column at the book's low first: a rebound can hide who did the damage. In March
   2020 inflation-linked bonds (TIP) cost run `d8cba4eb` the most at its low and had recovered by the end of the month.
4. **Macro.** Who was under pressure: VIX, the credit spread, yields, the dollar, jobless claims?
5. **Liquidity.** Was cash short? Daily federal debt and TGA are not in the lake; say so when the reading needs them.

## 4. Explain it

- Who was selling, and why did they have to?
- Could the rule have known at the time? The macro dots sit on the day they describe, not the day they were published.
- What did the same rule do in the other stretches of the same kind?

## 5. The guard

**An episode is discovery data.** A change it suggests is written as a mechanism on a card, tested on the *other*
episodes, and counted as a trial if it changes a spec. Say "observed, not tested" beside every pattern you report.

## 6. Report it

In the provenance table the kind is "re-read of saved returns (no new backtest)", with the run id and the day the run was
made. Give the replay's return beside the vectorized one when they differ. Commit no page unless a report cites it.

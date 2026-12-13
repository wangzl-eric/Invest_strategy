# Event study: zoom into one stretch of a book's history (G116)

<!-- 2026-12-13: created by researcher drawdown-leaders (G116; the owner fixed the chart format and the review loop on 2026-12-12). -->

One module draws every event study, so all of them look the same and can be compared:
`alpha_research/backtests/reporting/event_study/`. It reads the daily frames a pool review saved and writes one
interactive page per episode (hover for values, drag to zoom all charts, click a name to hide its line) and one
picture per panel set, for an email body. It runs no backtest and fills no gap. The skill `event-study`
(`.claude/skills/event-study/SKILL.md`) is the short version of this guide.

## Commands

```bash
python -m alpha_research.backtests.reporting.event_study <run_id> --worst 3      # the deepest drawdowns: where to zoom
python -m alpha_research.backtests.reporting.event_study <run_id> --start 2020-02-19 --end 2020-03-31 \
    --out data/event_studies/<run_id> \
    --phase "2020-03-06:2020-03-18:red:everything sold" --mark "2020-02-28:last rebalance"
```

`--phase START:END:grey|red|blue[:label]` shades a stretch and `--mark DATE:label` draws a dotted line; both repeat.
`--sections prices,loss` draws some panel sets only and `--no-pictures` writes the page only. `data/event_studies/` is
git-ignored: a page is about 2 MB, because Plotly is inside it and it opens without a network. Exit codes: 0 done, 1 the
run or the window cannot be drawn as asked (the message says why), 2 the command could not run.

In Python:

```python
from alpha_research.backtests.reporting import event_study as es

book = es.load_run("d8cba4eb")
study = es.build(book, "2020-02-19", "2020-03-31", phases=[es.Phase.parse("2020-03-06:2020-03-18:red")])
es.write(study, "data/event_studies/d8cba4eb")
```

A return series alone is enough for the last two panel sets:
`es.build(es.Book(name="My book", net=returns, costs="5 bps"), start, end, sections=["macro", "liquidity"])`.

## The format (owner, 2026-12-12: "做 event study 就要这么做")

This is the repo's copy of the rule in the research team's report style. The module applies it and
`tests/unit/test_event_study.py` checks it on known answers, so draw an episode with the module, never by hand.

- The axis is the calendar, one slot per calendar day. A dot stands only on a trading day of the run.
- A closed day (weekend, holiday) stays on the axis but is blank: a white band, a grey label, and the line is broken
  there. Nothing is filled or interpolated.
- A value missing on a trading day is left blank and counted under the charts. Example: on 13 October 2008 (Columbus
  Day) New York stocks traded and the bond market was shut, so the yields have no dot and the VIX has one.
- A weekly series is dots on its own days, not joined, and its panel says so.
- The title gives calendar days, trading days and dots per line: 19 February to 31 March 2020 is 42 calendar days, 30
  trading days, 30 dots.
- The footer gives the sources, the run and the day it was made, the costs and the draw date.
- Every return chart carries SPY buy and hold and the 60/40, a y axis in words, its scale, and the assumptions.
- The owner reads the interactive page. The pictures are for email bodies.

## The episode review (owner, 2026-12-12)

Every backtest of a book, and every re-read of one, zooms into its three worst drawdown stretches (`--worst 3`). Keep
the window tight, from a few days before the peak to a week or two after the trough. A slide that lasts many months is
not an event: zoom into its steepest leg and say so. Read the panel sets in this order:

| Order | Panel set | Question |
|---|---|---|
| 1 | Prices | What fell, what held up, and what did the book do meanwhile? |
| 2 | Positions | What did the book hold going in, and what did it change when it traded? |
| 3 | Loss by holding | Which holdings cost the money at the book's low, and which had recovered by the end? |
| 4 | Macro | Who was under pressure: fear (VIX), credit, yields, the dollar, jobs? |
| 5 | Liquidity | Was cash short: the government's account, bank reserves, reverse repo, the Fed's balance sheet? |

Then write the economic reading: who was selling and why, whether the rule could have known at the time, and what the
same rule did in the other stretches of the same kind.

**An episode is discovery data.** A change it suggests is a hypothesis. Write its mechanism on a card, test it on the
*other* episodes, and count a trial if it changes a spec. A rule that fixes March 2020 and is judged on March 2020 has
learned the answer.

## How the numbers are made

**The book** is the review's vectorized net return, saved in `stages/05_portfolio/`. It holds every weight at its target
between trades, in fractional shares. The integer-share replay, which is the number a promotion uses, is printed beside
it: from 19 February to 31 March 2020 run `d8cba4eb` made −1.60% vectorized and −1.44% in the replay.

**Loss by holding** repeats the engine's own arithmetic one holding at a time. With fills at the next open:

$$r_t = \sum_i \left( w_{i,t-1} g_{i,t} + w_{i,t} d_{i,t} \right) + c_t f_t - k_t$$

Yesterday's weight $w_{i,t-1}$ earns the overnight gap $g_{i,t}$ and today's weight $w_{i,t}$ earns open to close $d_{i,t}$.
Uninvested cash $c_t$ earns the daily rate $f_t$, and $k_t$ is the day's cost. With fills at the close, today's weight
earns close to close. Each day counts at the size the book had that morning, so the lines add up to the book exactly;
what the holdings leave over is the line "interest minus costs". If the holdings do not add up to the recorded net
return, the command refuses to draw the split.

The table under the chart gives the split twice, at the book's low and at the end of the window, because a rebound can
hide who did the damage. In the same window the book's low was −6.31% on 18 March: inflation-linked bonds (TIP) had cost
1.96% of the book, emerging-market bonds (EMB) 1.69%, corporate bonds (LQD) 1.35% and SPY 0.46%. By 31 March TIP had won
back all but 0.17%, and EMB was the largest loser at 1.03%. Someone who reads only the end blames the wrong holding.

**The 60/40** is 60% SPY and 40% IEF, reset at each month-end close, dividends reinvested, no costs. **Macro and
liquidity** series come through `quant_data.research` and sit on the day they describe, not the day they were published:
the chart shows what happened, not what a rule could have known. TGA and reserves are averages of the week ending
Wednesday; the Fed's total assets are the Wednesday level.

## Limits

- The run needs saved stages. Without them the command prints the `research_pack build` line that writes them.
- A book with futures is refused: a future ties up no cash, so the cash and the loss by holding would be wrong.
- **Not in the lake: the federal debt and the Treasury General Account, both daily.** The liquidity set says so in place
  of the charts. Both are free at fiscaldata.treasury.gov (Debt to the Penny; Daily Treasury Statement). Once they are
  ingested and signed off as the facade kind `treasury_daily`, with ids `federal_debt` and `tga_close` in US dollars,
  the two charts appear without a code change.
- Plotly 4 puts a "Share chart" button on every chart that uploads its data to Plotly's cloud. The page switches it off
  (`showSendToCloud: false`), and a test keeps it off.

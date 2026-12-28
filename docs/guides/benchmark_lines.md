# Benchmark lines on the website's growth charts (G312)

2026-12-28, base-book researcher, at the owner's request. Plan: `docs/plans/2026-12-28_benchmark_lines_plan.md`.

One list, `knowledge/shared/benchmark_lines.yaml`, names the lines that every shared growth chart of the website gets:
the S&P 500 and 60/40 when the page opens; Treasuries, the Nasdaq 100 and the Dow after a click on their name. The owner
signed off the prices of the last two on 2026-12-28 for this use only (WARN, DX221): four dividend rows of the vendor are
wrong, 0.1 to 0.24 points in one year each (`docs/data/history/2026-12-28_benchmark_etf_verification.md`). These lines are for looking. What a strategy is judged against is the
rule of DX208.

## What the reader sees

- The added lines are thin and dotted, each in a colour of its own, and the legend says 仅作对照 (for comparison only).
  Solid is a strategy, dashed is the page's own comparison.
- A `click` line is named but not drawn. A click on its name draws it and adds its row to the table.
- Two more columns at the end of the table: the beta to the real S&P 500, and the beta with both sides at 10% volatility.
  Monthly returns above cash. "—" means fewer than 12 months.
- One note under the table says which lines the site added and how they are made.
- A line whose prices do not cover the chart's first day or its last weekday is not drawn, and a note under the table
  says which and why. The same for the beta columns. No line is filled flat to the end.

## Switch a line

```bash
python -m knowledge.shared.benchmark_lines                      # the list, with the first and last price day
python -m knowledge.shared.benchmark_lines show M-253 on        # on | click | off; the comments stay
python -m knowledge.shared.benchmark_lines check                # after an edit by hand
python -m knowledge.shared.benchmark_lines page IN.html OUT.html  # a copy with the lines, for a page that is mailed
```

`show: on` draws the line when the page opens, `click` names it and draws it on a click, `off` leaves it out.
`betas: off` removes the two columns. `max_drawn` is how many lines a chart may open with, its own included; a later
line starts hidden. The website reads the list at every page, so a change shows at the next click.

## Add a line

1. Register the model in `alpha_research/research/lineage/models.yaml` (kind `benchmark`, with a `short` name).
2. Add one line to the list: model, `made_of` (fund and weight, the weights add to 1), `show`, colour. A fund is a symbol of
   the dataset `etf_us`, or `dataset/SYMBOL`, for example `benchmark_etf/QQQ`.
3. The funds' daily bars must be in the lake and the dataset signed off in the data ledger. Until then `check` and `show`
   refuse `on` and `click`.
4. Run `check`.

## How it works

A saved page carries its chart's numbers as JSON and the browser computes the rest. When the server sends a page,
`benchmark_lines.on_page` adds the lines and the S&P 500 to that JSON and writes the chart's script again with today's
drawing code. The file on disk is never changed, and `?raw=1` sends it as it is. If anything fails, the page goes out as
it was, with one line on the server's error output.

- Returns are ETF total returns (`ret_total`), a mix is set back to its weights every day, no trading cost.
- Nothing after the chart's last day goes into a page.
- The basket page writes a name where each line ends, from its `data-short` list; the added lines' names go in there.
- Basis: a chart with cash gets total returns, a chart of returns above cash gets the lines above three-month bills.
- A line is not added when the chart already has that model, or a line whose daily returns above cash move with it at a
  correlation of 0.998 or more.
- Left byte for byte: pages marked 假数据; charts older than v3; charts without the 10% switch (no contest, or returns
  not above cash: no line and no beta); charts with one line, with a line of unstated basis (`raw`), with gaps, or with
  made-up lines (示例).
- These lines judge nothing. No gate, ledger row or recorded number reads them.
- The lake is found at `IBKR_SHARED_ROOT`, else the repository root, as `same_vol` finds the bill rate. A server started
  from a checkout without the lake needs the variable.

The friends' edition (`home export`) reads the saved pages from git and never calls `on_page`, so no line made from
exchange prices reaches it (`test_home_friends.py`). The static copy of the home page (`home build`) gets none either.

# G233: the cards that nearly passed, looked at again (2026-12-22)

The owner's request of the night of 12-22: IDEA-086's curve looks better than its benchmark, so review it again, and
the other borderline fails with it, now that the way of judging has changed. Recorded results only: no new screen, no
new spec, no counted look, no card edited. Lead's plan: `~/.claude/research-lead/team/plans/2026-12-22_G233/plan.md`.

## Answer

1. **IDEA-086's lead over a 60/40 at the same volatility is 2007-10 to 2009-03.** +1.9 log points in 22.4 years:
   +17.7 in those 18 months, −15.7 in all other years together.
2. **It does help in falls; it loses on the way back.** Across the nine SPY falls of 10% or more since 2003 the gated
   book was ahead on the way down in seven (+35.1 together) and behind between the low and the gate's return in eight
   (−41.4). The small total lead comes from the fixed position (much more Treasuries than the matched 60/40), and the
   gate's timing alone is −14.0.
3. **No other recorded book is better today.** Ten other runs trail their plain alternative at the same volatility.
   The one idea worth a new spec is IDEA-075 narrowed to FOMC days: it was stopped by the pass-chance line that DX165
   abolished. That is a counted trial and is not started here.

## Files

| File | What it is |
|---|---|
| `near_miss.py` | every number, from the saved runs under `data/signal_runs/`; writes `data/results.json` (not committed) |
| `build_page.py` | the page `2026-12-22_差一点没过的卡_复核.html`, every number tagged with its path in the results |
| `check_page.py` | tags against the results, and the main numbers recounted a second way |
| `explore_cells.py`, `eda.ipynb` | the notebook: pick another run, other periods |
| `findings.yaml` | what is kept for later ideas |

```bash
python knowledge/studies/2026-12-22_near-miss-review/near_miss.py
python knowledge/studies/2026-12-22_near-miss-review/build_page.py
python knowledge/studies/2026-12-22_near-miss-review/check_page.py
```

## The yardstick

Each recorded book after its recorded costs, against its plain alternative scaled to the same daily volatility, the
rest in the bill rate. Plain alternative: the ungated 60/40 for the two gates, equal weight of the same ETFs for the
signal screens (the run's `baseline_portfolio_equal_weight`), cash for the long/short book (IDEA-056). The advantage
is `100 × [ln(1 + book) − ln(1 + matched)]`, summed over days, so periods add up to the total.

Which cards: every run under `data/signal_runs/` without a PASS and with t above 1.3 or one-sided p below 0.25, plus
the four cards closed or parked on the pass-chance line (IDEA-075, 066, 061, 065), for which only numbers already
printed on their cards or reports are used.

## Two things that could be tried (neither tested)

1. A rule that sells after a fall should report the fall and the re-entry separately. IDEA-086 wins the first and
   loses more in the second. G248 found no sign that dates a low on the day, so there is no ground yet for a faster
   re-entry.
2. An FOMC-only announcement-day spec (IDEA-075). The narrowing was chosen after three looks, and it earns tens of
   basis points a year.

## Limits

- Splitting a recorded book by calendar is a description, not a test.
- The signal screens stop at 2025-03-25 (their research clock), the two gates at 2025-09-30.
- The fixed-position book in the split of IDEA-086 pays no costs.
- The research home page draws a screen card's grey line from `portfolio_equal_weight` (equal weight only where the
  signal has a score), not from the verdict's baseline; for IDEA-006 the two differ a lot. Not changed here.

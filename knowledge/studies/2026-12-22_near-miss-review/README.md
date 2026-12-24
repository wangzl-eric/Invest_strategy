# G233: the cards that nearly passed, looked at again (2026-12-22)

The owner's request of the night of 12-22: IDEA-086's curve looks better than its benchmark, so review it again, and
the other borderline fails with it, now that the way of judging has changed. Recorded results only: no new screen, no
new spec, no counted look, no card edited. Lead's plan: `~/.claude/research-lead/team/plans/2026-12-22_G233/plan.md`.

## Answer

1. **The card's picture was wrong, and that was most of the lead the owner saw.** The home page's cover scaled the plain
   60/40 to the gated book's volatility (`k` 0.46) but left the other 54% of the money without the bill rate the
   recorded test pays on it. It showed a lead of 22 log points in 22.4 years; with the interest it is +1.9. Corrected
   with this study (`research_pack/home/curves.py`); the covers of IDEA-001, 036, 047 and 048 had the same error.
   Two covers also drew another run than the card's report: IDEA-047's the comparator of its own gate, IDEA-001's a
   later gate on the bond leg. Both now draw the reported run.
2. **What is left of IDEA-086's lead is 2007-10 to 2009-03.** +17.7 in those 18 months, −15.7 in all other years together.
3. **It does help in falls; it loses on the way back.** Across the nine SPY falls of 10% or more since 2003 the gated
   book was ahead on the way down in seven (+35.1 together) and behind between the low and the gate's return in eight
   (−41.4). The small total lead comes from the fixed position (more Treasuries than the matched 60/40, +6.5); the
   gate's timing alone is −4.6. Holding the average weights all the time has Sharpe 0.73, the gated book 0.69, the 60/40
   0.67.
4. **No other recorded book is better today.** Ten other runs trail their plain alternative at the same volatility:
   IDEA-001 by 3.8 log points, the others by more than 20. The one idea worth a new spec is IDEA-075 narrowed to FOMC
   days: it was stopped by the pass-chance line that DX165 abolished. That would be a counted trial. *Decided the same day
   (2026-12-22, the owner; kept by the lead on 2026-12-23): it is not run, and IDEA-075 stays closed.*
5. **One fail far from the line also ends ahead: IDEA-047's VIX gate, +15.9.** March 2020 alone gave +10.3; its other
   four months in cash cancel out (+0.1), the months in the market gave +5.5. The book reads the alarm at month-ends
   only, and an alarm lasts six sessions on average (21 alarms, 121 sessions), so it was out after 5 of 209 month-ends
   and the test hardly asked the card's question. The verdict stays, and the same years are not worth another run.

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
printed on their cards or reports are used. The other fails are held to the same yardstick in `outside_the_list`,
without IDEA-050 and IDEA-053, whose inputs are CME settles.

## Two things that could be tried (neither tested)

1. A rule that sells after a fall should report the fall and the re-entry separately. IDEA-086 wins the first and
   loses more in the second. G248 found no sign that dates a low on the day, so there is no ground yet for a faster
   re-entry.
2. An FOMC-only announcement-day spec (IDEA-075), with the month-end flag as a control. Considered and not run (decided 2026-12-22); it stays closed. The narrowing was chosen after
   three looks (two of them clear 5%). After costs it would earn about 1% a year on a full position (eight meetings at
   21.4 bp less 9.5 bp, the cost of the median equity ETF at a small order; one large S&P 500 fund costs less), and published work finds the premium weaker since 2015.

## Limits

- Splitting a recorded book by calendar is a description, not a test.
- Each run stops at its own research clock: 2025-03-25 for IDEA-016, 006, 052, 056 and 054, 2025-04-24 for the three
  trend screens, 2025-04-25 for IDEA-001, 2025-09-30 for IDEA-086 and 074.
- The fixed-position book in the split of IDEA-086 pays no costs.
- The research home page draws a screen card's grey line from `portfolio_equal_weight` (equal weight only where the
  signal has a score), not from the verdict's baseline; for IDEA-006 and 074 the two differ a lot. The line is
  unchanged, its note now says what it is.

# 2026-12-13, G123: VIX, VIX3M and the T-bill rate were one session old on Mondays. Every check keeps its status; the P7-3 look was not run again

A diagnostic re-read of this study's recorded input numbers. It is not a trial and not a look. `checks.py`,
`eda_results.json`, `eda.md` and `real_curve/` stay as recorded.

**What was wrong.** FRED values are kept by the day they become available, so a Friday close is dated Saturday.
`checks.build_context` (line 135) took the trading sessions first and filled after, which dropped that row. On Monday
the study read Thursday's values. They were late, never early: nothing looked ahead.

| input number | recorded | corrected |
|---|---|---|
| share of days with VIX above VIX3M | 0.105 | 0.104 |
| spells of inversion | 105 | 123 |
| length of a spell, median and 90th percentile | 2 and 8.6 sessions | 2 and 7.0 |
| median correlation of equity ETFs' realised vol with VIX | 0.812 | 0.809 |
| the same share, 2008 to 2021 and after | 11.8% and 5.8% | 11.7% and 5.4% |
| VIX bursts above 30 (21-session gap) | 20 | 21 |
| share of 10-session windows that rise, median ETF | 0.563 | 0.563 |

The count of spells moves most. Ten recorded spells were two spells with an unseen day between them, and eight one-day
spells were missed, seven of them a Friday close.

**The P7-3 look** (`real_curve/look.json`, t -2.28) scores direction times size. The direction model reads no VIX. The
size model reads `log_vix` and `vix_ratio`, which were late on 22% of the 2,517 sessions of 2012 to 2021; on those
sessions VIX was off by a median of 4.7%. So the recorded t and the curve could move. Finding out by how much means
fitting the models and reading returns again, which would be another look, so it was not done. The look was already
marked "not evidence": the pipeline found a planted edge of plausible size in 0 of 20 synthetic runs (note, 2026-12-24: made-up worlds no longer count, DX155; the look is evidence on real data). The late T-bill
rate is worth 0.02 bp a year.

Rebuild: `PYTHONPATH=. python knowledge/studies/2026-12-03_eda_etf_daily_timing/reread_g123.py` (numbers in
`reread_g123.json`; it first checks that the study's own code still gives the recorded numbers).

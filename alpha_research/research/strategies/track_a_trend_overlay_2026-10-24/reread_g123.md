# 2026-12-13, G123: the T-bill rate was one session old on Mondays. No recorded number moves at the precision reported

A diagnostic re-read of the recorded study (`results.json`, window 2005-03-01 to 2025-04-24). It is not a trial. The
recorded verdict, PASS 3/3, and its risk-matched reading stay, and `scripts/track_a_overlay_study.py` stays as run.

**What was wrong.** FRED values are kept by the day they become available, so Friday's T-bill rate is dated Saturday.
The study took the trading sessions first and filled after (`scripts/track_a_overlay_study.py`, line 70), which dropped
that row. On Monday cash still earned Thursday's rate. No signal or weight reads FRED, so only the interest on idle
cash and the rate inside the Sharpe ratio were touched.

| | core, recorded | core, corrected | overlay, recorded | overlay, corrected |
|---|---|---|---|---|
| Sharpe | 0.3704 | 0.3704 | 0.3317 | 0.3318 |
| CAGR | 3.101% | 3.101% | 2.242% | 2.242% |
| max drawdown | -14.18% | -14.18% | -6.13% | -6.13% |
| mean of the 25 worst 60/40 months (C1) | -1.833% | -1.833% | -0.171% | -0.171% |

The rate differs on 736 of 5,071 sessions, by at most 0.29 bp in a day and 0.004 bp a year on average.

Rebuild: `PYTHONPATH=. python alpha_research/research/strategies/track_a_trend_overlay_2026-10-24/reread_g123.py`
(numbers in `reread_g123.json`; it first checks that the study's own code still gives the recorded numbers).

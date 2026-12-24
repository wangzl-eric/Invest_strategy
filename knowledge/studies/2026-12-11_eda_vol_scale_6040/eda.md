# EDA — IDEA-087 vol scaling of the 60/40's equity leg for fast crashes

*2026-12-11 · researcher ml-lit-basis, goal G97, theme tail-hedge · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

> **Note 2026-12-24:** the pass chance and power numbers here were abolished on 2026-12-21 (DX165) and are history, not a reason. IDEA-087, reason in force: in the fast crashes that the trend gate misses, the scale is late too, and it is nearly an input already recorded.

## 1. Economic logic

The card's question was whether a vol scale on the SPY leg, $s=\min(1,\sigma^*/\hat\sigma_{21})$ held weekly, covers
the fast crashes the IDEA-086 trend gate misses. It does not. The scale's timing is good in general but adds nothing
where the gate is weak.

- **The mechanism is real.** SPY's volatility clusters: this month's 21-session vol ranks next month's with
  correlation 0.65 (388 month-ends). The scale averages 0.83, sits at its cap in 45% of weeks, and falls below 0.5 in
  10%.
- **The crashes the gate misses, the scale misses too.** The trend gate was not fully out before the trough of three
  fast crashes: 1997-02, 1997-10 and 2018-02. In all three, the held scale reached 0.5 only at or after the trough
  (37, 18 and 24 sessions after the peak, against troughs at 37, 14 and 9). In 2018-02 it was still 1.0 at the
  trough. These falls were short and shallow (9 to 37 sessions, 10 to 11%): volatility rises only once the first leg is done.
  Corrected 2026-12-23 (G280): the first version said all three start from calm; in 1997 volatility was already about 1.5
  times its median and the scale stood at 0.65 and 0.67 at the peak, while 1998, 2020 and 2025 started from a scale near 1
  and were caught. That is IDEA-009's
  latency, and here it binds exactly in the residual the card was meant to cover.
- **Where the scale is in time, the gate is too.** In the other three fast crashes (1998, 2020, 2025) the scale was at
  ≤ 0.5 before the trough, but the gate was already at 0 by then or at the same session (2020: both at 12 sessions).
  The combined exposure at the trough (gate × scale) differs from the gate alone only in the three missed crashes,
  and only a little: 0.02 against 0.04, 0.20 against 0.31, and 0.35 against 0.35.
- **It is close to signals already recorded.** The scale correlates 0.66 with the trend gate and −0.88 with the
  recorded `rv_stress` signal (whose gate failed on crisis months). It also trades: the SPY weight turns over about
  1.26 of the book a year one-way, four times as much outside calm markets as inside them.

The premium Moreira and Muir describe may exist over all months. As a crash hedge on top of the trend gate, this
scale buys almost no protection the gate lacks, and it costs turnover.

## 2. Implications: results

*How to read the line on failure conditions below (note, 2026-12-23): "refuted" means the row's own line was crossed, and
some rows were asked the other way round. `power_measured` was refuted because the power was under 0.20 (history: that line was abolished on 2026-12-21, DX165); it says nothing about the market.*

> Which day: `low_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. That is the right day here, because the size is set after it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** trace_scale_vs_gate (trace).
> **Failure rows refuted by their own line (read each row for which way it was asked):** power_measured (power_measured).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `who_equity_led` | who | The scale can reach the book's crisis months: most are equity-led | under half equity-led | holds — lead leg by leg, as in the IDEA-086 EDA | crisis_months 27, episodes 19, equity_led 23, equity_led_share 0.852, bond_led_months ['2004-04', '2022-08', '2023-02', '2024-04'] |
| `pressure_vol_clusters` | pressure | Last month's SPY volatility forecasts next month's | rank corr < 0.3 | holds — volatility only; the next month's realized vol is a variance forecast target, not a return | rank_corr_rv_next_rv 0.652, rank_corr_trend_gate_next_rv -0.527, month_ends 388 |
| `trace_scale_latency` | trace | In fast crashes the scale falls only near or after the trough (IDEA-009's claim) | the scale is <= 0.5 before the trough in most fast crashes | undecided — held weekly scale <= 0.5; lag in sessions from the peak; no return read. 'in most' = more than half | in_time {'fast': 0.5, 'middle': 0.0, 'slow': 1.0}, n {'fast': 6, 'slow': 4, 'middle': 2}, median_lag {'fast': 24.0, 'middle': 95.0, 'slow': 60.0}, scale_at_peak_mean {'fast': 0.885, 'middle': 1.0, 'slow': 0.81}, scale_at_trough_mean {'fast': 0.522, 'middle': 0.574, 'slow': 0.477}, episodes [{'peak': '1997-02-18', 'bucket': 'fast', 'sessions': 37, 'scale_lag': 37.0, 'scale_in_time': False, 'scale_at_trough': 0.49}, {'peak': '1997-10-07', 'bucket': 'fast', 'sessions': 14, 'scale_lag': 18.0, 'scale_in_time': False, 'scale_at_trough': 0.64}, {'peak': '1998-07-20', 'bucket': 'fast', 'sessions': 30, 'scale_lag': 24.0, 'scale_in_time': True, 'scale_at_trough': 0.42}, {'peak': '1999-07-16', 'bucket': 'middle', 'sessions': 64, 'scale_lag': 122.0, 'scale_in_time': False, 'scale_at_trough': 0.56}, {'peak': '2000-03-24', 'bucket': 'slow', 'sessions': 637, 'scale_lag': 1.0, 'scale_in_time': True, 'scale_at_trough': 0.48}, {'peak': '2007-10-09', 'bucket': 'slow', 'sessions': 355, 'scale_lag': 112.0, 'scale_in_time': True, 'scale_at_trough': 0.37}, {'peak': '2015-07-20', 'bucket': 'slow', 'sessions': 143, 'scale_lag': 34.0, 'scale_in_time': True, 'scale_at_trough': 0.59}, {'peak': '2018-01-26', 'bucket': 'fast', 'sessions': 9, 'scale_lag': 24.0, 'scale_in_time': False, 'scale_at_trough': 1.0}, {'peak': '2018-09-20', 'bucket': 'middle', 'sessions': 65, 'scale_lag': 68.0, 'scale_in_time': False, 'scale_at_trough': 0.59}, {'peak': '2020-02-19', 'bucket': 'fast', 'sessions': 23, 'scale_lag': 12.0, 'scale_in_time': True, 'scale_at_trough': 0.16}, {'peak': '2022-01-03', 'bucket': 'slow', 'sessions': 195, 'scale_lag': 86.0, 'scale_in_time': True, 'scale_at_trough': 0.47}, {'peak': '2025-02-19', 'bucket': 'fast', 'sessions': 34, 'scale_lag': 32.0, 'scale_in_time': True, 'scale_at_trough': 0.42}] |
| `trace_scale_vs_gate` | trace | The scale moves before the trend gate in fast crashes | the gate is first, or the two tie, in most fast crashes | **refuted** — a side that never reaches its line inside the window counts as last | fast_scale_first_share 0.5, fast_n 6, all_scale_first_share 0.333, episodes [{'peak': '1997-02-18', 'bucket': 'fast', 'scale_lag': 37.0, 'gate_lag': 376.0, 'gate_at_trough': 0.04, 'scale_at_trough': 0.49, 'combined_at_trough': 0.02}, {'peak': '1997-10-07', 'bucket': 'fast', 'scale_lag': 18.0, 'gate_lag': 215.0, 'gate_at_trough': 0.31, 'scale_at_trough': 0.64, 'combined_at_trough': 0.2}, {'peak': '1998-07-20', 'bucket': 'fast', 'scale_lag': 24.0, 'gate_lag': 19.0, 'gate_at_trough': 0.0, 'scale_at_trough': 0.42, 'combined_at_trough': 0.0}, {'peak': '1999-07-16', 'bucket': 'middle', 'scale_lag': 122.0, 'gate_lag': 19.0, 'gate_at_trough': 0.0, 'scale_at_trough': 0.56, 'combined_at_trough': 0.0}, {'peak': '2000-03-24', 'bucket': 'slow', 'scale_lag': 1.0, 'gate_lag': 43.0, 'gate_at_trough': 0.0, 'scale_at_trough': 0.48, 'combined_at_trough': 0.0}, {'peak': '2007-10-09', 'bucket': 'slow', 'scale_lag': 112.0, 'gate_lag': 24.0, 'gate_at_trough': 0.0, 'scale_at_trough': 0.37, 'combined_at_trough': 0.0}, {'peak': '2015-07-20', 'bucket': 'slow', 'scale_lag': 34.0, 'gate_lag': 25.0, 'gate_at_trough': 0.0, 'scale_at_trough': 0.59, 'combined_at_trough': 0.0}, {'peak': '2018-01-26', 'bucket': 'fast', 'scale_lag': 24.0, 'gate_lag': 44.0, 'gate_at_trough': 0.35, 'scale_at_trough': 1.0, 'combined_at_trough': 0.35}, {'peak': '2018-09-20', 'bucket': 'middle', 'scale_lag': 68.0, 'gate_lag': 24.0, 'gate_at_trough': 0.0, 'scale_at_trough': 0.59, 'combined_at_trough': 0.0}, {'peak': '2020-02-19', 'bucket': 'fast', 'scale_lag': 12.0, 'gate_lag': 12.0, 'gate_at_trough': 0.0, 'scale_at_trough': 0.16, 'combined_at_trough': 0.0}, {'peak': '2022-01-03', 'bucket': 'slow', 'scale_lag': 86.0, 'gate_lag': 17.0, 'gate_at_trough': 0.0, 'scale_at_trough': 0.47, 'combined_at_trough': 0.0}, {'peak': '2025-02-19', 'bucket': 'fast', 'scale_lag': 32.0, 'gate_lag': 14.0, 'gate_at_trough': 0.0, 'scale_at_trough': 0.42, 'combined_at_trough': 0.0}] |
| `trace_normal_cost` | trace | In normal times the cap binds often and the scale trades little | cap binds < 25% of weeks | undecided — turnover = mean absolute weekly change of the SPY weight (0.6 x scale), one-way | weeks 1649, cap_share_normal 0.472, cap_share_all 0.454, below_half_share_all 0.103, mean_scale_all 0.826, mean_scale_normal 0.836, weekly_turnover_spy_weight_mean 0.0242, annual_turnover_spy_weight 1.26 |
| `fail_vol_spike` | failure:vol_spike | A crash that starts from calm finds the scale at 1 at the peak | - (reported) | undecided | fast_scale_at_peak_is_1_share 0.5, all_scale_at_peak_is_1_share 0.5, share_month_ends_vol_spike 0.053 |
| `fail_bear_rebound` | failure:bear_rebound | A sharp rebound while volatility is high keeps the rule out | - (reported) | holds | median_sessions_trough_to_scale_0_9 64, median_sessions_trough_to_gate_0_5 39.5, by_bucket_scale_back {'fast': 64.0, 'middle': 32.5, 'slow': 116.0}, share_month_ends_bear_rebound 0.041 |
| `fail_low_vol` | failure:low_vol | In calm markets the cap binds and the rule only adds turnover | - (reported) | holds | weeks_in_low_vol 520, cap_share_in_low_vol 0.842, cap_share_outside 0.275, turnover_in_low_vol 0.0082, turnover_outside 0.0316 |
| `fail_stock_bond_corr` | failure:stock_bond_corr_positive | Bond-led months are out of the rule's reach | - (reported) | holds — the scale's level only; scaling the SPY leg does not touch the IEF leg's loss | bond_led_months ['2004-04', '2022-08', '2023-02', '2024-04'], inside_share 0.75, scale_at_start [1.0, 0.71, 0.82, 1.0] |
| `fail_crowding` | failure:crowding | Crowded vol-target selling (not measurable: no flow series in the lake) | - (reported) | undecided — no vol-target flow series in the lake; named as a gap | measured False |
| `coverage` | failure:coverage | The inputs cover the window | - (reported) | holds | etf_first {'SPY': '1993-02-01', 'IEF': '2002-07-31', 'SGOV': '2020-06-02', 'BIL': '2007-05-31'}, dtb3_first 1990-01-03, scale_first 1994-02-28, held_first 1994-03-04, gate_first 1993-05-26, verified ['yfinance/bars/etf_us/1d WARN', 'fred/macro/global/native WARN'] |
| `scale_audit` | failure:scale_audit | The scale is the one the card fixes | - (reported) | holds | daily_mean 0.826, daily_at_cap 0.459, daily_quantiles {'0.05': 0.423, '0.25': 0.666, '0.5': 0.956}, weekly_mean 0.826, target_first ['1994-02-28', 0.0839], target_at_cutoff 0.134, rv_max 0.937, scale_min 0.141 |
| `power_measured` | failure:power_measured | Pass probability at the unit of analysis (crisis months) | under 0.20 | **refuted** — upper reading: months in one episode are not independent | crisis_months 27, episodes 19, t_crit 2.11, power_months 0.104, power_episodes 0.082, power_combined_months 0.066, power_six_fast_crashes 0.044, prior_d 0.15, n_trials 3 |
<!-- eda-checks:end -->

Notes on the table:
- `trace_scale_latency` is undecided: 3 of 6 fast crashes in time is a tie under "in most" (the tie rule of G93).
  So IDEA-009's claim is neither confirmed nor refuted over all fast crashes. It holds in the three that matter for
  this card (§1).
- `trace_scale_vs_gate` is refuted by its own rule: the scale came first in 3 of 6 fast crashes (a tie). It came first
  only in the three where it was itself too late to help (1997-02, 1997-10, 2018-02). There "first" means the gate
  never reached 0 before the trough while the scale crossed 0.5 just after it.
- `power_measured` reads under its line, as the card predicted: 0.104 at $d$ 0.15 over 27 crisis months (0.082 over
  19 episodes; 0.066 for the combined variant at $d$ 0.10; 0.044 over the six fast crashes alone). By the plan's run
  rule, P7-1 did not run.

## 3. Standard panels

![scale and gate](figures/scale_and_gate.png)
![crash by crash](figures/crash_by_crash.png)

- **P1 signal and input audit.**
  - Coverage: SPY from 1993-02, IEF from 2002-07-31, DTB3 from 1990. Both datasets are WARN, signed off.
  - The scale is defined from 1994-02-28 (21 + 252 sessions), and the held weekly scale from 1994-03-04.
  - $\sigma^*$ (the expanding median) starts at 8.4% and reaches 13.4% at 2025-09-30.
  - The scale's daily median is 0.96; its 5% quantile is 0.42 and its minimum 0.14 (2020-04-06).
  - Years with a mean scale under 0.7: 1997–2000, 2002, 2008–2009, 2020 and 2022.
- **P4 events, regimes and change over time.**
  - `low_vol` covers most of 1993–95, 2005–06, 2013–14 and 2017, and none of 1997–2003, 2008–10 or 2020–22.
  - `vol_spike` peaks in 2018 (33% of month-ends) and 2020 (25%).
  - `stock_bond_corr_positive` covers 58–67% of month-ends in 2022–24.
- **P8 redundancy** (Spearman, daily levels to 2025-09-30, no forward return).
  - The scale correlates with the IDEA-086 SPY trend gate at 0.66, with `rv_stress` at −0.88, with the IDEA-048
    `vol_blend_ratio` at −0.34, and with VIX at −0.76.
  - It is mostly the recorded `rv_stress` input made continuous.

## 4. Failure conditions

- **`vol_spike`, a crash that starts from calm.** Holds. The scale was at 1 at the peak of 3 of 6 fast crashes (and
  of 6 of 12 crashes overall); 5.3% of month-ends sit in `vol_spike`.
- **`bear_rebound`, out of the recovery.** Holds. After the trough the scale took a median 64 sessions to get back to
  ≥ 0.9, against 39.5 sessions for the trend gate to get back above 0.5; 4.1% of month-ends sit in `bear_rebound`.
  The cost of this lag is a return grouped by the scale, which this EDA does not read.
- **`low_vol`, the cap binds.** Holds.
  - Inside `low_vol` the scale sits at the cap in 84% of weeks, outside it in 27.5%.
  - Weekly turnover of the SPY weight is 0.008 inside and 0.032 outside.
  - So the turnover cost falls outside calm markets, not inside them as the card feared.
- **`stock_bond_corr_positive`, bond-led months out of reach.** Holds. The 4 bond-led crisis months (2004-04, 2022-08,
  2023-02 and 2024-04) are 3 of 4 inside the state at the prior month-end, with the scale at 1.0, 0.71, 0.82 and 1.0
  as they began. Scaling SPY does not touch the IEF leg's loss.
- **Crowding** (not measurable). The lake has no flow series of vol-target books.

## 5. Spec choices

None recommended. If the lead nonetheless wanted a spec, it would need two changes:
- a weekly 60/40 base, because the conditional test applies a gate on the base's rebalance rows;
- for the combined variant, a new signal that multiplies the trend gate by the scale, because the test combines
  signals by z-score, not by product.

## 6. Prior and power

- **Prior.** The card's $d$ 0.15 stays. Nothing here argues for a larger effect: the scale's extra exposure cut in the
  missed crashes is at most 0.11 of the SPY leg at the trough.
- **Power.** 0.104 at the unit of analysis (27 crisis months, `n_trials` 3); 0.066 for the combined variant.
- **Under the theme rule** (two attempts under 0.20 by definition, crash rule or horizon), a second attempt would change
  the window or the target. Neither addresses why the scale is late: the three missed falls were over in 9 to 37
  sessions, before a rule that reads past prices reacts (corrected 2026-12-24).

## 7. Predictive looks

Predictive looks: 0

P7-1 (the held scale's month-end slope and IC with SPY's next 21-session excess return, train to 2021-12-31) was
declared and did not run. `power_measured` read 0.104, under the plan's 0.20 run rule (§4). No ledger row was written.

## 8. Conclusion

Recommendation: close
Reason: The who and pressure links hold: 23 of 27 crisis months are equity-led and SPY's volatility clusters (rank correlation 0.65). But the trace the card depends on is refuted. In the three fast crashes the trend gate missed (1997-02, 1997-10, 2018-02), the vol scale also reached 0.5 only at or after the trough, because those falls were short and shallow (9 to 37 sessions, 10 to 11%; the first version said "start from calm", corrected 2026-12-23). In the other three fast crashes the gate was already out. So the scale adds almost nothing to the narrowed IDEA-086 gate, it is largely the recorded rv_stress input (−0.88), and the power read is 0.104. A short fall of about 10% is over before a rule that reads past prices reacts; a hedge for it needs a forward-looking price such as options, which IDEA-085 found too expensive.
Concluded: 2026-12-11
Lead decision: close (lead, 2026-12-11). In the three fast crashes the trend gate misses, all three starting from calm (correction 2026-12-23: all three short and shallow; only 2018 started from calm), the scale reaches 0.5 only at or after the trough; on top of the gate it removes at most 0.11 of the SPY leg at the trough, it is largely the recorded rv_stress input (−0.88), and the power read is 0.104. The fast-crash leg has now failed three ways (puts too dear in IDEA-085, trend and vol scaling too late here), so the theme carries on with the narrowed IDEA-086 spec only.

The researcher writes the first three lines: exactly one recommendation (a spec as carded; the
card kept as a conditioner of a book; a narrower scope or universe; or close the card), one or
two sentences of reason, and the date. The research lead writes the decision at the next shift
(owner decision DX54), as `Lead decision: <one of the four> (lead, YYYY-MM-DD)`; a `close` or
`conditioner` decision goes in the daily digest, and the owner can overrule it.

# EDA — IDEA-087 vol scaling of the 60/40's equity leg for fast crashes

*2026-12-11 · researcher ml-lit-basis, goal G97, theme tail-hedge · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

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
  trough. These are crashes that start from calm: volatility rises only once the first leg is done. That is IDEA-009's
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

<!-- eda-checks:start -->
(filled by `python -m knowledge.shared.eda run <folder>`)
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
  the window or the target. Neither addresses why the scale is late: in a crash that starts from calm, any
  backward-looking volatility estimate rises only after the first leg.

## 7. Predictive looks

Predictive looks: 0

P7-1 (the held scale's month-end slope and IC with SPY's next 21-session excess return, train to 2021-12-31) was
declared and did not run. `power_measured` read 0.104, under the plan's 0.20 run rule (§4). No ledger row was written.

## 8. Conclusion

Recommendation: close
Reason: The who and pressure links hold: 23 of 27 crisis months are equity-led and SPY's volatility clusters (rank correlation 0.65). But the trace the card depends on is refuted. In the three fast crashes the trend gate missed (1997-02, 1997-10, 2018-02), the vol scale also reached 0.5 only at or after the trough, because those crashes start from calm. In the other three fast crashes the gate was already out. So the scale adds almost nothing to the narrowed IDEA-086 gate, it is largely the recorded rv_stress input (−0.88), and the power read is 0.104. Fast crashes from calm are not hedgeable by any backward-looking rule in this book; a hedge for them needs a forward-looking price such as options, which IDEA-085 found too expensive.
Concluded: 2026-12-11
Lead decision: close (lead, 2026-12-11). In the three fast crashes the trend gate misses, all three starting from calm, the scale reaches 0.5 only at or after the trough; on top of the gate it removes at most 0.11 of the SPY leg at the trough, it is largely the recorded rv_stress input (−0.88), and the power read is 0.104. The fast-crash leg has now failed three ways (puts too dear in IDEA-085, trend and vol scaling too late here), so the theme carries on with the narrowed IDEA-086 spec only.

The researcher writes the first three lines: exactly one recommendation (a spec as carded; the
card kept as a conditioner of a book; a narrower scope or universe; or close the card), one or
two sentences of reason, and the date. The research lead writes the decision at the next shift
(owner decision DX54), as `Lead decision: <one of the four> (lead, YYYY-MM-DD)`; a `close` or
`conditioner` decision goes in the daily digest, and the owner can overrule it.

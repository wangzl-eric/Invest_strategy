# EDA — IDEA-086 the trend gates both legs of the 60/40

*2026-12-11 · researcher ml-lit-basis, goal G95, theme tail-hedge · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

## 1. Economic logic

The card said the 60/40's worst months come from two kinds of persistent decline, slow equity bears and months when
bonds fall with stocks, and that a trend gate on each leg sees both coming. The data keeps the first half and drops
the second.

- **The book's tail is equity-led.** Of the 27 worst 10% of 60/40 months (2003-08 to 2025-09), 23 are equity-led and
  only 4 are bond-led, meaning the IEF leg lost and carried at least a third of the month: 2004-04, 2022-08, 2023-02 and
  2024-04. IEF lost in 17 of the 27 months, but carried a median 21% of the loss when it did. Before 2022 the bond leg
  was a cushion over the crisis months as a whole (it offset 4.7% of their loss); from 2022 it carried 23%.
- **A correction to G93.** IDEA-085's EDA called 36% of these months "bond-led". That figure was the share of crisis
  months outside every SPY drawdown of 10% or more. Most of those months are equity losses that the all-time-high rule
  does not catalogue: 2010-05, 2011-09 and 2012-05 fall inside the recovery from 2009, and 2019-05 and 2021-09 are
  drops under 10%. Split by leg, as this plan fixes it, bond-led months are 15%, not 36%. The card was built on that
  number.
- **The equity gate sees the slow bears.** The SPY gate was fully off before the trough in all 4 slow and both middle
  equity bears (median 24.5 and 21.5 sessions after the peak), and in 3 of 6 fast ones. This is the recorded IDEA-037
  result, now shown on the 60/40's own crash catalogue.
- **The bond gate does not time bonds.** P7-1, on training data to 2021-12-31, reads IC −0.07 with $t$ −0.82 over 232
  month-ends. The gate also cut IEF at 4 of 7 SPY peaks: in 2015 and 2018-Q4 IEF then rallied (+7.4%, +3.4%), so the
  cushion was gone when it would have paid; in 2022 IEF fell 15.4%, so the cut helped. In 2007–09 and 2020, the two
  largest cushions (+20.1%, +6.4%), the gate stayed mostly on (0.56, 0.75).

The equity half earns the trend premium in this book's crash months; the bond half buys a gate the data cannot
distinguish from noise, and it costs the flight-to-quality cushion.

## 2. Implications: results

<!-- eda-checks:start -->
(filled by `python -m knowledge.shared.eda run <folder>`)
<!-- eda-checks:end -->

Notes on the table:
- `trace_gate_latency` is refuted by its own rule, but on the bond leg only and in a direction that does not hurt the
  card. The IEF gate was off before the trough in 3 of 4 fast bond drawdowns too, so speed does not sort bond
  drawdowns the way it sorts equity ones. The SPY leg is undecided: 3 of 6 fast episodes is a tie under "in most"
  (scored by the same tie rule fixed in G93).
- `trace_crisis_in_episodes` is undecided: 16 of 23 equity-led months (70%) sit inside a SPY episode, just under the
  70% line; the 7 outside are listed above.

## 3. Standard panels

![legs and gates](figures/legs_and_gates.png)
![crisis months by leg](figures/crisis_months_by_leg.png)
![gate latency](figures/gate_latency.png)

- **P1 signal and input audit.**
  - Coverage: SPY from 1993-02, IEF from 2002-07-31, DTB3 from 1990. Both datasets are WARN, signed off.
  - The gate is the conditioner of `cond_trend_gate_equity_rp` rebuilt with `gate_frame`, unchanged. Its first value
    is 1993-05-26 on SPY and 2002-08-26 on IEF: `ew_z` combines the speeds that are defined, so the gate starts before
    the slowest lookback has a full window (recorded behaviour, not changed).
  - Off (gate 0): SPY 20.3% of sessions, IEF 32.1%. Fully on: SPY 1%, IEF never.
  - Means, 2004-05 to 2025-04: SPY 0.49 (the recorded test read 0.39 on five equity ETFs), IEF 0.32.
  - The gated 60/40 holds on average 42% of the book, so de-levering is most of what it does. Only the vol-matched
    comparison can separate the two.
- **P4 events, regimes and change over time.**
  - `vol_spike` peaks in 2018 (33% of month-ends) and 2020 (25%).
  - `bear_rebound` peaks in 2009 (33%) and 2022 (25%).
  - `rates_rising` peaks in 2022 (58%) and 1994 (50%).
  - `rates_falling` peaks in 1995 (58%), then 2001 and 2008 (33%).
  - The bond-led crisis months cluster after 2021, where no P7 look reads.
- **P8 redundancy.**
  - The SPY gate is close to SPY's 126-session trend state from G93 (0.67): it is the same idea.
  - The two gates are weakly opposed (−0.16), and both are off on 4.8% of sessions.
  - The IEF gate runs mildly against IDEA-001's positive stock-bond correlation state (−0.28): the bond gate is often
    off when bonds and stocks move together, but it is not that gate.

## 4. Failure conditions

- **`vol_spike`, a crash shorter than the lookbacks.** Holds in part. In fast SPY crashes the gate averaged 0.82 at the
  peak and 0.12 at the trough, and was still above 0 at the trough in 3 of 6. 42% of SPY troughs fall inside
  `vol_spike`.
- **`bear_rebound`, the gate turns back in late.** Holds. From the trough to the gate back above 0.5 took a median of
  39.5 sessions on SPY and 62 on IEF. 4.1% of month-ends sit in `bear_rebound`. The cost of this lag is a return
  grouped by the gate, which this EDA does not read.
- **`rates_falling`, the bond gate cuts the cushion.** Holds. See §1: IEF was off at 4 of 7 SPY peaks, and IEF then
  rallied in 2015 and 2018-Q4. 12% of month-ends sit in `rates_falling`.
- **`rates_rising`, both legs fall faster than the gates turn.** Not seen. None of the 4 bond-led months followed a
  `rates_rising` month-end, and the IEF gate was in time in 9 of 10 bond drawdowns. The miss was 2008-09 to 2008-10,
  a 19-session drop in the middle of the equity crash, where the gate needed 157 sessions.
- **Choppy markets** (not measurable directly). Each gate crosses zero a median of 4 (SPY) or 5 (IEF) times a year,
  with a maximum of 12.

## 5. Spec choices

If the lead takes the narrow recommendation, the spec is a `condition.yaml` on the 60/40 base of
`cond_sbcorr_gate_6040_bond_leg` (SPY 0.6, IEF 0.4, monthly, cash SGOV/BIL, `crisis_benchmark` the same 60/40).
- **Conditioner:** the conditioner of `cond_trend_gate_equity_rp`, unchanged, with `gated_instruments: [SPY]`, so
  the bond leg is held static.
- **Test:** primary `crisis_month_mean`, `crisis_quantile` 0.10, start 2003-01-01.
- **Evidence behind each choice:**
  - The equity gate is the recorded one, which avoids a new parameter.
  - IEF stays static because P7-1 shows no bond timing and the gate was off at the peak of 2 of the 3 slow or
    middle equity bears where IEF rallied.
  - The book is the 60/40 because it is the owner's headline book (DX21).

## 6. Prior and power

- **Prior.** The card's $d$ = 0.35 (range 0.20 to 0.50) stays. The evidence behind it was the equity gate, and this
  EDA supports the equity half. Sign check: in every slow and middle SPY bear, the gate was off before the trough.
- **Power, measured.** 27 crisis months in 19 episodes. At `n_trials` 3 the read is **0.398** (0.285 on episodes).
- **Power for the narrow spec.** The narrowing was chosen after P7-1 was read, so the narrow spec counts it as one
  more trial: `n_trials` 4, BH $p \le 0.0168$, $t \ge 2.245$. Noncentral $t$ at $d$ 0.35 → **0.350** on 27 months
  (0.243 on 19 episodes). Months in one episode are not independent, so both are upper readings. Both clear 0.20.

## 7. Predictive looks

Predictive looks: 1

- **P7-1:** the time-series slope and IC of IEF's trend gate (month-ends) against IEF's next 21-session return in
  excess of cash.
  - Clock 2021-12-31, train only.
  - Result: IC −0.070, slope −0.0031, $t$ −0.82 (Newey-West, lag 21), n 232, one-sided $p$ 0.79.
  - Recorded in the signal ledger as `eda:IDEA-086:P7-1`, ledger id 47, family `ts_momentum`, BH $p$ 0.79 over 4
    family specs.
  - It ran because `power_measured` reached 0.20 (plan §4 run rule).
- No look read the equity gate; its predictive content is recorded under IDEA-037.

## 8. Conclusion

Recommendation: narrow
Reason: The equity half of the chain holds on the 60/40's own tail. 23 of its 27 crisis months are equity-led, and the recorded gate was off before the trough in every slow and middle SPY bear. The bond half does not hold: only 4 crisis months are bond-led (G93's 36% was months outside a 10% SPY drawdown, not bond losses), the bond gate shows no timing on training data (P7-1 IC −0.07, t −0.82), and it was off at the peak of two of the three slow or middle equity bears in which IEF then rallied. Narrow to the recorded gate on the equity leg only, with IEF static; power 0.350 at n_trials 4.
Concluded: 2026-12-11
Lead decision: narrow (lead, 2026-12-11). Gate only the SPY leg with the recorded IDEA-037 trend gate and hold IEF static: 23 of 27 crisis months are equity-led and the gate was fully out before the trough in every slow and middle decline, while the bond gate shows no timing (P7-1 IC −0.07, t −0.82) and twice cut the bond cushion before an equity fall (2015, 2018 Q4). Next: a spec of the narrowed gate on the 60/40 waits for a trial slot in the week of 2026-12-14 (power 0.350 at n_trials 4, as section 8 says).

The researcher writes the first three lines: exactly one recommendation (a spec as carded; the
card kept as a conditioner of a book; a narrower scope or universe; or close the card), one or
two sentences of reason, and the date. The research lead writes the decision at the next shift
(owner decision DX54), as `Lead decision: <one of the four> (lead, YYYY-MM-DD)`; a `close` or
`conditioner` decision goes in the daily digest, and the owner can overrule it.

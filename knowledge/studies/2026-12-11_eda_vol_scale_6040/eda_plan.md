# EDA plan — IDEA-087 vol scaling of the 60/40's equity leg for fast crashes

*Written 2026-12-11 by researcher ml-lit-basis (lead goal G96, theme tail-hedge, DX104/DX105). Commit this file
**before** running any data (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md`
marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7 predictive look
reads the training period only, to 2021-12-31 (DX52).*

*Read before this plan:*
- the IDEA-086 EDA (`knowledge/studies/2026-12-11_eda_trend_gate_6040/`), which supplies the crisis months, the SPY
  crash catalogue, each month's lead leg and the trend gate's timing;
- the ledger rows of `cond_rv_stress_gate_equity_rp`, `cond_vix_term_gate_equity_rp` and `cond_vol_blend_track_a_rp`;
- the code of `alpha_research/signals/condition.py` and `review/engine.py`.

No value of this card's scale was computed.

## 1. Economic chain

From the card's thesis, in four links:

- **Who:** investors who keep a fixed equity weight through high-volatility weeks hold under-priced risk; vol-target
  books sell it by rule.
- **Pressure:** volatility clusters, so SPY's realized volatility over the last 21 sessions forecasts the next 21
  sessions' volatility.
- **Trace:**
  - (a) The scale falls inside crashes. IDEA-009 says vol-targeting shares the trend rule's latency, so in fast
    crashes the scale should fall only near or after the trough. This is the claim this EDA can refute: if the
    scale falls below 0.5 before the trough in most fast crashes, IDEA-009's claim fails for this rule.
  - (b) The scale adds timing the trend gate lacks: in the fast crashes it reaches 0.5 before the trend gate
    reaches 0.
  - (c) In normal times the cap binds often and the scale's turnover is moderate.
- **Returns:** scaling the equity leg lifts the book's crisis months beyond vol-matched de-levering. This is read
  through P7-1 only, and only if the power read reaches 0.20 (§4).

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `who_equity_led` | who | The scale can reach the book's crisis months: most are equity-led | Crisis months and lead leg by leg as in the IDEA-086 EDA (worst 10% of 60/40 months 2003-08 to 2025-09; bond-led = the IEF leg lost and carried at least a third of the month). Share equity-led | ≥ 2/3 equity-led | under half equity-led | descriptive |
| `pressure_vol_clusters` | pressure | Last month's SPY volatility forecasts next month's | At each month-end to 2025-09-30: rank correlation of $\hat\sigma$ (21 sessions to $t$) with SPY realized volatility over the next 21 sessions; and the same for the trend gate's level, for contrast. Volatility only, no return | rank corr ≥ 0.5 | rank corr < 0.3 | descriptive |
| `trace_scale_latency` | trace | In fast crashes the scale falls only near or after the trough (IDEA-009's claim) | For each SPY episode (catalogue of the IDEA-086 EDA: drawdown ≤ −10% from an all-time high, fast ≤ 63 sessions, middle 64 to 126, slow > 126): the first session after the peak at which the **held** scale (sampled at the weekly rebalance, held to the next) is ≤ 0.5; whether it comes before the trough; lag in sessions. Scale level at peak and trough. By speed bucket. No return after that session is read | fast: after the trough in most; slow: before it in most | the scale is ≤ 0.5 before the trough in most fast crashes (IDEA-009's claim fails for this rule) | descriptive |
| `trace_scale_vs_gate` | trace | The scale moves before the trend gate in fast crashes | Per SPY episode: sessions from the peak to held scale ≤ 0.5, minus sessions from the peak to the IDEA-086 gate (SPY) = 0; the combined exposure (gate × scale) at the trough beside the gate alone | scale first in most fast crashes | the gate is first, or the two tie, in most fast crashes | descriptive |
| `trace_normal_cost` | trace | In normal times the cap binds often and the scale trades little | Share of weeks with held scale = 1; mean scale; mean absolute weekly change of the SPY weight (turnover); share of weeks at scale < 0.5; all outside the crisis months and over all weeks | cap binds ≥ 50% of weeks | cap binds < 25% of weeks | descriptive |
| P7-1 | returns | The scale does not cost SPY's return when it cuts | Time-series slope and IC of the held scale at month-ends with SPY's next 21-session return in excess of cash, to 2021-12-31 | ≥ 0 | < 0 | predictive |
| `fail_vol_spike` | failure:`vol_spike` | A crash that starts from calm finds the scale at 1 at the peak | For each SPY episode: the scale at the peak; share of fast episodes with scale = 1 at the peak; share of month-ends in `vol_spike` | scale 1 at the peak of most fast crashes | — (reported) | descriptive |
| `fail_bear_rebound` | failure:`bear_rebound` | A sharp rebound while volatility is high keeps the rule out | For each SPY episode: sessions from the trough until the held scale is back at ≥ 0.9; beside the trend gate's sessions to > 0.5 from the IDEA-086 EDA | weeks to months | — (reported) | descriptive |
| `fail_low_vol` | failure:`low_vol` | In calm markets the cap binds and the rule only adds turnover | Share of weeks at the cap inside `low_vol` and outside it; turnover inside and outside | cap binds almost always inside `low_vol` | — (reported) | descriptive |
| `fail_stock_bond_corr` | failure:`stock_bond_corr_positive` | Bond-led months are out of the rule's reach | Bond-led crisis months: count, and the share inside `stock_bond_corr_positive` at the prior month-end; the scale at those months' starts (level only) | few months, mostly inside | — (reported) | descriptive |
| `fail_crowding` | failure:crowding | Crowded vol-target selling (not measurable: no flow series) | Not measured; the EDA names the gap | — | — | descriptive |

**Points the card must settle** (descriptive):

| check | question | method | what decides |
|---|---|---|---|
| `coverage` | Do the inputs cover the window? | First and last date of SPY, IEF, SGOV, BIL and DTB3; the first date the scale is defined (21 + 252 sessions) | reported |
| `scale_audit` | Is the scale the one the card fixes? | Distribution of $s$ daily and held weekly: mean, share at 1, quantiles; $\sigma^*$ over time (first value, value at 2025-09-30) | reported |
| `power_measured` | Pass probability at the unit of analysis | §6 | §6 and §4's run rule |

## 3. Standard panels

- **P1 signal and input audit** — required. Coverage and scale audit; the scale's distribution and turnover.
- **P4 events, regimes and change over time** — required. The scale and the trend gate over time against the SPY
  catalogue; the failure proxies' shares of month-ends by year.
- **P8 redundancy** — required. Correlation of the scale's level with:
  - the IDEA-086 SPY trend gate;
  - the recorded `rv_stress` signal (SPY, 21 sessions, q 0.975);
  - the IDEA-048 `vol_blend_ratio` (SPY, its registered example parameters);
  - VIXCLS (PIT).

  Levels only, no forward return.
- **P2 linear relation, P3 tails** — not used. The card's claim is about timing in crashes and crisis months. Tail
  beta belongs to the spec's yardstick, not to the EDA.
- **P5 multi-asset rotation, P6 futures curve** — not used. There is one scaled leg and no curve.

## 4. P7 predictive looks (counted; at most 3)

Family `defensive_vol`. Each look is one signal-ledger row (verdict `EDA_LOOK`) and counts in the family's BH and in
a later spec's `n_trials`.

- P7-1: time-series slope and IC of SPY's held vol scale at month-ends with SPY's next 21-session excess return, horizon 21 sessions, time_series

**Run rule, fixed now:** P7-1 runs only if `power_measured` (§6) reaches 0.20. At the card's prior the read is 0.104,
so unless the count of crisis months differs from G95's 27, no look runs.

## 5. Fixed definitions (before any data)

- **Book:** 60% SPY, 40% IEF, daily total returns, rebalanced to target at each month-end; cash at DTB3 (PIT).
  - Crisis months: the worst 10% of the book's calendar months from 2003-08 to 2025-09.
  - Lead leg by leg, as in the IDEA-086 EDA: bond-led means the IEF leg (0.4 × IEF's month) lost and carried at least
    a third of the book's loss. It is never proxied by a drawdown catalogue.
- **Scale:**
  - $\hat\sigma_t$ = annualised standard deviation of SPY's daily log total returns over the 21 sessions to $t$
    (`alpha_research.signals.features.price.realized_vol`, window 21).
  - $\sigma^*_t$ = the expanding median of $\hat\sigma$ up to $t$, with at least 252 values.
  - $s_t = \min(1, \sigma^*_t/\hat\sigma_t)$, with no floor.
  - **Held scale:** $s$ at the last session of each week, held until the next. This is what a weekly book holds.
- **Trend gate:** the IDEA-086 SPY gate, the conditioner of `cond_trend_gate_equity_rp` unchanged, built with
  `gate_frame` on SPY.
- **Catalogue:** the SPY catalogue of the IDEA-086 EDA, unchanged.
  - SPY total return from its first session to 2025-09-30.
  - An episode runs from an all-time high to the first close at or above it, and enters at depth ≤ −10%.
  - Speed by sessions from peak to trough: fast ≤ 63, middle 64 to 126, slow > 126.
- **Data:**
  - `yfinance/bars/etf_us/1d` (SPY, IEF, SGOV, BIL) and FRED DTB3 and VIXCLS, through
    `alpha_research.quant_data.research.check_verified` and the PIT layer;
  - regime proxies (`vol_spike`, `bear_rebound`, `low_vol`, `stock_bond_corr_positive`) from
    `alpha_research/signals/regimes.py`.

## 6. Power at the unit of analysis

**Unit of analysis:** the 60/40's crisis months (one paired difference per month), as the conditional test reads
them. The fast crashes are described one by one and are not a test unit: with six of them, no plausible effect
reaches 0.20.

`lead power` does not cover a book-based conditional test judged on crisis months (`alpha_research/lead/prior.py`).
The read is manual, on the conditional test's one-sided paired $t$, which passes at BH $p \le 0.067$. With
`n_trials` 3 that means $p \le 0.0223$. Fixed rule: with $n$ the number of crisis months from 2003-08 to 2025-09
and $d$ = 0.15 (the card's prior),
$$P_{\text{measured}} = \Pr\left[\,t_{n-1}(\delta = d\sqrt{n}) \ge t_{n-1,\,1-0.0223}\,\right].$$
- The episode count is reported beside it, with the same formula at that count.
- The combined variant (on top of the IDEA-086 gate) is read the same way at $d$ = 0.10.
- Only the 60/40's own monthly returns are read for $n$.

**Stop rule (theme):** under 0.20 the EDA says so, no look runs, and §8 weighs it with the theme's two-attempt rule.

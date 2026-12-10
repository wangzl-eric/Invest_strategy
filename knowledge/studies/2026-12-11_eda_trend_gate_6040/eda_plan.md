# EDA plan — IDEA-086 the trend gates both legs of the 60/40

*Written 2026-12-11 by researcher ml-lit-basis (lead goal G94, theme tail-hedge, DX104/DX105). Commit this file
**before** running any data (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md`
marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7 predictive look
reads the training period only, to 2021-12-31 (DX52).*
*What was read before this plan: the IDEA-085 EDA's results (`knowledge/studies/2026-12-11_eda_tail-hedge/`: the
60/40's crisis-month split and SPY's crash catalogue, which motivate this card), the recorded results of
`cond_trend_gate_equity_rp`, `cond_sbcorr_gate_6040_bond_leg` and the Track A overlay, and the code of
`alpha_research/signals/condition.py` (`gate_frame`) and `signals/ledger.py` (`bh_adjust`). No gate value of this
card and no IEF drawdown catalogue was computed.*

## 1. Economic chain

From the card's thesis, in four links:

- **Who:** investors who sell late into persistent declines, and hedgers who trade on mandate, pay the trend
  follower in slow moves. The 60/40 holder bears two kinds of crash by mandate: slow equity bears, and months when
  bonds fall with stocks.
- **Pressure:** late selling makes declines persist. A slow equity bear runs for months, and a rate or inflation
  shock pushes bonds down for months as well, so each leg's decline lasts longer than the gate's latency.
- **Trace:**
  - (a) The 60/40's crisis months split into equity-led and bond-led months, and each kind sits inside a long
    drawdown of the leg that lost.
  - (b) Each leg's gate is off (zero) before the trough of that leg's slow drawdowns, and late in its fast ones.
  - (c) The two gates are not off together most of the time, so the book is not simply in cash.
- **Returns:** gating a leg in its own persistent decline lifts the book's crisis months beyond what de-levering
  gives at the same volatility. The equity half of that is recorded (IDEA-037). The bond half is read here only
  through the bond gate's predictive content to 2021-12-31 (P7-1), because every bond-led crisis month after that is
  outside a look.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `who_crisis_cause` | who | The 60/40's crisis months are equity-led or bond-led | Worst 10% of 60/40 months, 2003-08 to 2025-09. Each month's loss split into the SPY leg (0.6 × SPY's month) and the IEF leg (0.4 × IEF's month). Bond-led means the IEF leg lost and carried at least a third of the book's loss. Count by era (to 2021, from 2022) | equity-led most months to 2021; bond-led a material share from 2022 | no bond-led month at all | descriptive |
| `pressure_leg_drawdowns` | pressure | Each leg's declines last longer than the gate's latency | Drawdown catalogues of §5 for SPY (≥ 10%) and IEF (≥ 5%): episodes, depth, sessions from peak to trough; share of each leg's total drawdown depth that falls in episodes over 63 sessions | most of the depth in episodes over 63 sessions in both legs | under half in both legs | descriptive |
| `trace_crisis_in_episodes` | trace | Each crisis month sits inside a drawdown episode of the leg that lost | For each crisis month: is it inside a peak-to-trough window of the SPY catalogue (equity-led months) or of the IEF catalogue (bond-led months)? Share of each kind | ≥ 70% of each kind inside an episode of its own leg | under 50% for either kind | descriptive |
| `trace_gate_latency` | trace | Each gate is off before the trough in slow drawdowns and late in fast ones | For each episode of each leg: the first session after the peak at which that leg's gate is 0 (fully out); lag in sessions; whether it comes before the trough. By speed bucket. No return after that session is read | slow: before the trough in most; fast: after it in most | before the trough in most of both buckets, or in few of either | descriptive |
| `trace_gates_overlap` | trace | The two gates are not off together most of the time | Daily share of sessions with both gates 0, with only one at 0, and the mean gate of each leg; to 2025-09-30 | both at 0 under a quarter of sessions | both at 0 over half of sessions (the book is cash) | descriptive |
| P7-1 | returns | The bond gate times IEF | Time-series IC (single series) of IEF's gate value with IEF's next 21-session return in excess of cash, month-ends to 2021-12-31 | > 0 | ≤ 0 | predictive |
| `fail_vol_spike` | failure:`vol_spike` | A crash shorter than the gate's lookbacks finds the equity gate on | For each SPY episode: the equity gate's level at the peak and at the trough; share of SPY episodes inside `vol_spike` at the trough; by speed bucket | gate still > 0 at the trough of fast episodes | — (reported) | descriptive |
| `fail_bear_rebound` | failure:`bear_rebound` | After a bear market the gate turns back in late | For each SPY and IEF episode: sessions from the trough to the first session the gate is above 0.5 again; share of month-ends in `bear_rebound` | months after the trough | — (reported; the cost is a return grouped by the gate, not read here) | descriptive |
| `fail_rates_falling` | failure:`rates_falling` | The bond gate has cut IEF when an equity crash brings a flight to bonds | For each SPY episode: the IEF gate's level at the SPY peak, and separately IEF's return over the SPY peak-to-trough window, the two not aggregated by gate state; share of month-ends in `rates_falling` | IEF gate at 0 at some SPY peaks where IEF then rallied | — (reported) | descriptive |
| `fail_rates_rising` | failure:`rates_rising` | Stocks and bonds fall together faster than either gate turns | Crisis months that are bond-led: the share inside `rates_rising` at the prior month-end; for IEF episodes inside `rates_rising`, the IEF gate's lag against the episode length | — | — (reported) | descriptive |
| `fail_choppy` | failure:choppy | Choppy, trendless markets whipsaw the gate (not measurable directly) | Number of times each gate crosses 0 (in and out) per year, by leg; as a frequency only | — | — (reported) | descriptive |

**Points the card must settle** (descriptive):

| check | question | method | what decides |
|---|---|---|---|
| `coverage` | Do the inputs cover the window? | First and last date of SPY, IEF, SGOV, BIL and DTB3; the first date both gates are defined | reported; the gates need about 320 sessions of history |
| `gate_audit` | Is the gate the recorded one? | Rebuild the gate with `alpha_research.signals.condition.gate_frame` from the conditioner block of `cond_trend_gate_equity_rp/condition.yaml` (signals, combine, cap, rule) on [SPY, IEF]. Report the mean gate of SPY over 2004-05 to 2025-04 beside the recorded mean gate of that test (0.39, five equity ETFs) | reported, not matched: different universe |
| `power_measured` | Pass probability at the measured count of crisis months | §6 | §6 and §4's run rule |

## 3. Standard panels

- **P1 signal and input audit** — required. Coverage, gate audit, gate distribution by leg (share at 0, at 1, in
  between), and gate turnover.
- **P4 events, regimes and change over time** — required. Both catalogues on a timeline; each gate's level over time;
  the five failure proxies' shares of month-ends by year.
- **P8 redundancy** — required. Correlation of the two gates' levels with each other, with SPY's 126-session trend
  state from the IDEA-085 EDA, and with `stock_bond_corr_positive` (IDEA-001's state). Levels only, no forward
  return.
- **P2 linear relation (beta ± NW SE)** — not used. The card's claim is about crisis months and timing, not a
  linear exposure.
- **P3 tails (exceedance correlation, tail beta)** — not used. The tail is read through the crisis months and the
  catalogues.
- **P5 multi-asset rotation** — not used. There are two legs and no cross-section.
- **P6 futures curve** — not used. These are ETFs.

## 4. P7 predictive looks (counted; at most 3)

Family `ts_momentum`. Each look is one signal-ledger row (verdict `EDA_LOOK`) and counts in the family's BH and in a
later spec's `n_trials`.

- P7-1: time-series IC of IEF's trend gate with IEF's next 21-session excess return, horizon 21 sessions, time_series

**Run rule, fixed now:** P7-1 runs only if `power_measured` (§6) reaches 0.20. The equity gate's predictive content
is already recorded (IDEA-037's three screens and `cond_trend_gate_equity_rp`), so no look reads it again.

## 5. Fixed definitions (before any data)

- **Book:** 60% SPY, 40% IEF, daily total returns, rebalanced to target at each month-end; cash at DTB3 (PIT). The
  crisis months are the worst 10% of the book's calendar months from 2003-08 to 2025-09, as in
  `alpha_research/signals/condition.py` (`crisis_quantile` 0.10).
- **Gate:** the conditioner of `cond_trend_gate_equity_rp/condition.yaml`, unchanged:
  - signals: ewmac_multi (speeds 8, 16, 32, 64; vol span 36) and breakout_multi (lookbacks 20, 40, 80, 160, 320);
  - combine: `ew_z`, cap 2;
  - rule: `scale`, floor 0, cap 2.

  This gives gate = clip(z, 0, 2) / 2 per ETF, computed on SPY and IEF each on its own price. "Off" means gate = 0;
  "back in" means gate > 0.5.
- **Catalogues:** for each leg, its total-return index from its first session to 2025-09-30. An episode starts at a
  running all-time high and ends on the first close at or above it (or at 2025-09-30, then open). Depth = trough /
  peak − 1. A SPY episode enters at depth ≤ −10% (the IDEA-085 catalogue, unchanged); an IEF episode at depth ≤ −5%
  (IEF's volatility is about a third of SPY's). Speed is sessions from peak to trough: fast ≤ 63, middle 64 to 126,
  slow > 126. These rules are fixed now and not changed after the catalogue is seen.
- **Bond-led month:** a crisis month in which the IEF leg (0.4 × IEF's month) lost and carried at least a third of the
  book's loss. Every other crisis month is equity-led.
- **Data:** `yfinance/bars/etf_us/1d` (SPY, IEF, SGOV, BIL) and FRED DTB3 through
  `alpha_research.quant_data.research.check_verified` and the PIT layer; regime proxies (`vol_spike`, `bear_rebound`,
  `rates_falling`, `rates_rising`) from `alpha_research/signals/regimes.py`.

## 6. Power at the measured count of crisis months

`lead power` does not cover a book-based conditional test judged on crisis months (`alpha_research/lead/prior.py`).
The read is manual, on the test a spec would run: the conditional test's one-sided paired $t$, which passes at BH
$p \le 0.067$. With `n_trials` 3 that means $p \le 0.0223$. Fixed rule: with $n$ the number of the 60/40's crisis
months from 2003-08 to 2025-09 (the window a recorded test reads to the exploratory cutoff) and $d$ = 0.35 (the card's
prior),
$$P_{\text{measured}} = \Pr\left[\,t_{n-1}(\delta = d\sqrt{n}) \ge t_{n-1,\,1-0.0223}\,\right].$$
The number of episodes those months fall in is reported beside it, with the same formula at the episode count.
Months in one episode are not independent, so $P_{\text{measured}}$ is an upper reading. Only the 60/40's own monthly
returns are read for $n$.

**Stop rule (theme):** under 0.20 the EDA says so, no look runs, and §8 weighs it with the theme's two-attempt rule.

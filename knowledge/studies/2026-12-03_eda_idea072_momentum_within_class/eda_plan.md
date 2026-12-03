# EDA plan — IDEA-072 12-1 momentum within asset class

*Written 2026-12-03 by researcher ml-signal-demo (RF-TEAM G43). Commit this file **before** running any data
(DX42, design §3a step 3). Anything added after the first data run goes into `eda.md` marked post hoc, never back
into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7
predictive look reads the training period only, to 2021-12-31 (DX52).*

**Read first.** The card's own triage line says the screen's real baseline rule leaves this card a pass
probability near 0.035 (G43 diagnostic, simulated worlds). Running this EDA is the lead's decision. The plan is
written so that P7-2 answers that binding question first.

## 1. Economic chain

From the card's thesis, in four links:

- **Who:** delegated and slow-moving investors move money into last year's winning funds inside an asset class
  (a sector, a country, a bond segment, a commodity) months after the news. Asness, Moskowitz & Pedersen (2013,
  p. 933) cite Vayanos & Woolley for this flow story. AMP also find momentum loads on funding liquidity risk
  (p. 931).
- **Pressure:** money keeps flowing into a class's 12-1 winners after the 12-1 window. Prices under-react to the
  class-relative news and catch up over the next months.
- **Trace:**
  - trading activity in a class's 12-1 winners rises relative to its losers over the following months;
  - the within-class 12-1 rank persists from month to month (the pressure is slow).
- **Returns:** a class's 12-1 winners beat its losers over the next 21 sessions. They should do so beyond what the
  universe-wide 12-1 rank (the screen's `momentum_12_1` baseline) already says.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `who_flow_after_rank` | who | Investors keep buying a class's past winners after the rank is set | Month-ends to 2025-09-30. Within each class, the top third minus the bottom third by 12-1 rank. Change in log dollar volume (as-traded close × volume, 63 sessions after against 63 before the month-end), class-demeaned, averaged; NW $t$ | positive | ≤ 0, or $t$ < 1 | descriptive |
| `pressure_rank_persistence` | pressure | The pressure is slow, so the within-class rank persists | Spearman correlation of the within-class 12-1 rank at month-end $t$ and $t+1$, by class and pooled | ≥ 0.8 (a 12-1 window shares 10 of 11 months) | < 0.6 | descriptive |
| `trace_turnover_skew` | trace | Winners draw more trading than losers *within* the class, not only between classes | Share-turnover ratio (volume / 252-session mean volume) of the top third over the bottom third, within class, by year | > 1 in most years | ≤ 1 in more than half the years | descriptive |
| P7-1 | returns | Within-class 12-1 ranks the next 21 sessions | Pooled within-class rank IC (forward returns demeaned within class), month-ends to 2021-12-31 | > 0, near the written 0.0185 | ≤ 0 | predictive |
| P7-2 | returns | It adds to the screen's baseline | Rank IC of the within-class 12-1 rank after removing its linear part explained by the universe-wide 12-1 rank (month-end cross-sectional regression), against raw forward ranks, to 2021-12-31 | > 0 | ≤ 0 | predictive |
| `fail_bear_rebound_beta` | failure:`bear_rebound` | After a bear market, a class's winners are its low-beta funds, so a rebound hurts the rank | Rank correlation of within-class 12-1 with trailing 63-session beta to SPY, in `bear_rebound` month-ends against the others (no forward return) | more negative in `bear_rebound` | no difference | descriptive |
| `fail_high_vol_dispersion` | failure:`high_vol` | In a volatility shock, names inside a class move together and the rank spreads out less | Median within-class cross-sectional standard deviation of 12-1 scores, and average within-class pairwise correlation of daily returns, `high_vol` against `low_vol` month-ends | lower dispersion and higher correlation in `high_vol` | no difference | descriptive |
| `fail_post_2021_count` | failure:`post_2021` | Crowding after publication; only the count is read here | Month-ends in `post_2021` up to 2025-09-30 and names per class over time (no return) | — (count only) | — | descriptive |
| `fail_funding` | failure:`vol_spike` | A funding-liquidity shock unwinds momentum (AMP p. 931) | Share of month-ends in `vol_spike`, and the within-class 12-1 spread's own trailing volatility in those states (realised, no forward return) | higher | no difference | descriptive |

## 3. Standard panels

- **P1 signal and input audit** — required. Lake coverage of the 104 core ETFs, first prices by class, split days
  (as-traded close against total return), and 12-1 availability by month.
- **P4 events, regimes and change over time** — required. Names per class by year; the share of month-ends in each
  failure proxy.
- **P8 redundancy** — required. Rank correlation of the within-class 12-1 rank with:
  - the universe-wide 12-1 rank (the screen's baseline);
  - inverse volatility;
  - IDEA-064 nearness, in the equity classes.
- **P2 linear relation (beta ± NW SE)** — not used. There is no single driver series; the score is a rank.
- **P3 tails (exceedance correlation, tail beta)** — not used. The failure rows cover the crash channel through
  beta and regimes.
- **P5 multi-asset rotation** — used (cross-sectional card). The class composition of the top and bottom thirds
  over time, and how often the within-class top third disagrees with the universe-wide top third.
- **P6 futures curve** — not used (ETFs).

## 4. P7 predictive looks (counted; at most 3)

Family `xs_momentum`. Each look is one signal-ledger row.

- P7-1: within-class pooled rank IC of 12-1 momentum on the 104 core ETFs, horizon 21 sessions, cross_sectional
- P7-2: the same rank after removing the universe-wide 12-1 rank (the screen's `momentum_12_1` baseline), against
  raw forward ranks, horizon 21 sessions, cross_sectional

Order: P7-2 is read only if P7-1 is positive. If P7-2 ≤ 0, the EDA recommends close: the screen's baseline would
bind.

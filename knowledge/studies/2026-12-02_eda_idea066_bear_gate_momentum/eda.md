# EDA — IDEA-066 Basket momentum goes flat after a two-year loss

*2026-12-02 (researcher etf-theme-xs, plan goal G12) · descriptive data to 2025-09-30, P7 looks to
2021-12-31 (lake only; ETF bars of the theme pool's 77 equity picks, 2000-01 →; gate sample 285
month-ends from 2002-01, 240 of them in training; regime states from `regimes.py`) · plan:
[eda_plan.md](eda_plan.md), committed and pushed before any data run (G11, PR #175) · notebook:
[eda.ipynb](eda.ipynb) · two counted P7 looks (ledger rows 30 and 31).*

> **Note 2026-12-24:** the pass chance and power numbers here were abolished on 2026-12-21 (DX165) and are history, not a reason. IDEA-066, reason in force: the reversal in a bear market is weak (t -1.12 at the right lag) and rests on two bear spells, 2002-03 and 2008-10.

> **Correction, 2026-12-23 (G280; numbers from G238).** The two $t$ values of this EDA used a 21-month lag for the error
> of monthly means. On the corrected lag they are **−1.12** (was −2.15) and **+1.78** (was +2.26): the signs are as the
> card said, but neither side is significant. The table of looks and the ledger rows below stay as recorded.

**In one line.** After a two-year loss in SPY, 12-1 momentum across these ETFs turned: in the
training period its rank IC over the next month was −0.053 ($t$ −1.12, first stated −2.15, 46 month-ends) inside the
bear state and +0.043 ($t$ 1.78, first stated 2.26, 193 month-ends) outside. Switching the rank off in the bear state
adds about 0.010 of rank IC (prior 0.008). The beta channel the card names is there, but it is weak:
the winners' beta sits 0.12 below the losers', not the large gap the stock-level story needs. And
all of it rests on two bear spells, 2002–03 and 2008–10. **Recommendation: conditioner** (a
conditional test on a trial slot from the lead).

## 1. Economic logic

The card's chain: after a long fall, last year's winners are the baskets that fell least (defensive,
low beta), and its losers are the ones that fell most (high beta). A momentum book is then short the
market. When the market turns, it loses. Daniel & Moskowitz read this state ex ante from the
two-year market return.

What the data showed, link by link:

- **Who (winners defensive in the bear state): holds, weakly.** Inside the bear state the momentum
  top third's mean trailing beta is 0.95 and the bottom third's 1.07: a gap of −0.12 (negative at
  68% of the 47 off month-ends). Outside, the gap is +0.01.
- **Pressure (the bet turns): undecided.** The gap inside minus outside is −0.13, Newey-West $t$
  −1.66 (lag 6, 285 month-ends). The plan wanted −0.2 or less with $t \le -2$, and would refute it
  above −0.1. The bet turns, but by less than the plan expected. It is sharper in the faster market
  states: −0.31 inside `equity_bear` (22 month-ends) and −0.27 inside `bear_rebound` (14). The
  504-session gate also covers late months of a recovery, where the gap has closed.
- **Trace: holds.**
  - The gate is slow: 46 off month-ends in training, in three spells (2002-01 to 2003-09, 21
    months; 2003-11, 1; 2008-09 to 2010-08, 24). 98% of them sit in spells of 6 months or more,
    and the state changes at 2.1% of month-ends. 2023-10 is the only off month after 2021.
  - The base rank is slow: 1-month rank autocorrelation 0.89 (0.70 at 3 months, 0.45 at 6), and
    82% of the top third is still there a month later.
- **Returns: the sign holds on both sides, neither is significant (corrected 2026-12-23).**
  - P7-1: inside the bear state the rank IC over the next 21 sessions is −0.053 ($t$ −1.12, first stated −2.15).
  - P7-2: outside it the rank IC is +0.043 ($t$ 1.78, first stated 2.26 with BH $p$ 0.047; no longer significant).

By the plan's reading (§2), the mechanism is **neither supported nor refuted**: the who row holds,
the pressure row is undecided. The card is **not settled without a trial**: P7-1 is below zero and
P7-2 above it.

What the data change in the story: the losers' beta does not rise in the bear state (1.07 inside
against 1.04 outside). The gap comes from the winners' beta falling (0.95 against 1.05). Diversified
baskets do not lever up the way single stocks do. The turn in the IC (−0.053) is larger than a 0.12
beta gap would produce through the market alone. So part of the turn is probably something else,
such as the beaten-down countries and sectors rebounding together. With two looks it cannot be split
(plan §5).

## 2. Implications: results

> Which day: `high_vol`, `low_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. By the own day the gate is on at 18 of 20 `vol_spike` month-ends instead of 15 of 17. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Failure rows refuted by their own line (read each row for which way it was asked):** losers_beta_balloons (not measurable).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `winners_defensive_in_the_bear_state` | who | In a bear state last year's winners are the low-beta baskets and the losers the high-beta ones | the top third's beta is not below the bottom third's inside (gap >= 0) | holds — top-third beta 0.95 vs bottom-third 1.07 inside (47 month-ends; gap -0.12, outside +0.01) | top_beta_inside 0.949, bottom_beta_inside 1.07, gap_inside -0.121, gap_outside 0.00872, share_inside_gap_negative 0.681, months_inside 47, months_outside 238 |
| `bet_on_the_market_turns_in_the_bear_state` | pressure | The rank's market bet is much more negative inside the bear state than outside | the difference is above -0.1 (the bet does not turn) | undecided — gap inside minus outside -0.13 (NW t -1.66, 285 month-ends) | gap_outside 0.00872, diff_inside_minus_outside -0.13, nw_t_lag6 -1.66, n_month_ends 285 |
| `gate_is_slow_and_ex_ante` | trace | The gate is a slow state, not a flicker | under half of the off months sit in spells of 6 or more | holds — 47 off month-ends in 4 spells to the cutoff, 96% in spells of 6 or more; state changes at 2.5% of month-ends | train_month_ends 240, train_off_months 46, train_spells 3, train_share_in_spells_ge6 0.978, train_share_state_changes 0.0209, train_spell_list ['2002-01..2003-09 (21)', '2003-11..2003-11 (1)', '2008-09..2010-08 (24)'], all_month_ends 285, all_off_months 47, all_spells 4, all_share_in_spells_ge6 0.957, all_share_state_changes 0.0246, all_spell_list ['2002-01..2003-09 (21)', '2003-11..2003-11 (1)', '2008-09..2010-08 (24)', '2023-10..2023-10 (1)'] |
| `momentum_rank_persists` | trace | The base rank is slow enough for a monthly rebalance and the 30-day hold | 1-month autocorrelation below 0.4, or under half of the top third kept | holds — 1-month rank autocorrelation 0.89, 82% of the top third kept | ac_1m 0.886, ac_3m 0.695, ac_6m 0.454, top_third_kept_1m 0.822 |
| `p7_rank_ic_in_the_bear_state` (P7) | returns | Inside the bear state the momentum rank predicts the next month's return with the wrong sign (P7-1) | mean rank IC >= 0: the gate would switch off a rank that still works | holds — mean rank IC -0.0529 (t -2.15, 46 month-ends), train to 2021-12-31 | ic_mean -0.0529, t -2.15, n 46, p_value 0.984, bh_adjusted_p 0.984, n_family_specs 3, research_clock 2021-12-31, ledger_id 30 |
| `p7_rank_ic_outside` (P7) | returns | Outside the bear state the rank earns something the gate keeps (P7-2) | mean rank IC <= 0: a gate on a rank that earns nothing outside the bear state is not worth a trial | holds — mean rank IC +0.0430 (t 2.26, 193 month-ends), train to 2021-12-31 | ic_mean 0.043, t 2.26, n 193, p_value 0.0118, bh_adjusted_p 0.0471, n_family_specs 4, research_clock 2021-12-31, ledger_id 31, share_off_train 0.192, delta_ic_approx 0.0101 |
| `fast_crash_escapes_the_gate` | failure:vol_spike | A fast crash inside two years leaves the gate on | the gate is off in most vol_spike month-ends (the condition does not bite here) | holds — gate on at 15 of 17 vol_spike month-ends (88%) | vol_spike_month_ends 17, share_gate_on 0.882, dates_gate_on ['2006-05-31', '2007-02-28', '2012-12-31', '2015-06-30', '2015-08-31', '2018-01-31', '2018-03-29', '2018-10-31', '2018-12-31', '2020-02-28', '2020-03-31', '2020-10-30', '2021-11-30', '2022-01-31', '2022-04-29'], dates_gate_off ['2008-09-30', '2010-05-28'], gap_in_vol_spike 0.0113 |
| `gate_gives_up_the_down_leg` | failure:equity_drawdown | Part of the off months fall while the market is still falling, where momentum pays | under a tenth (the gate turns off only after the trough) | holds — 21 of 47 off month-ends in the down leg (45%) | off_month_ends 47, off_inside_drawdown 31, off_in_down_leg 21, share_of_off_in_down_leg 0.447, share_of_off_drawdown_in_down_leg 0.677, down_leg_dates ['2002-02-28', '2002-03-28', '2002-04-30', '2002-05-31', '2002-06-28', '2002-07-31', '2002-08-30', '2002-09-30', '2003-01-31', '2003-02-28', '2003-03-31', '2008-09-30', '2008-10-31', '2008-11-28', '2008-12-31', '2009-01-30', '2009-02-27', '2009-03-31', '2010-05-28', '2010-06-30', '2010-08-31'] |
| `losers_beta_balloons` | failure:not measurable | The losers' beta rises in a bear state (the mechanism needs it; for baskets it may not) | not higher by 0.1 (diversified baskets do not lever up) | **refuted** — bottom-third beta 1.07 inside vs 1.04 outside (+0.03) | bottom_beta_inside 1.07, bottom_beta_outside 1.04, top_beta_inside 0.949, top_beta_outside 1.05, bottom_diff 0.0269 |
| `crash_pattern_after_2021` | failure:post_2021 | After 2021 the turn may be traded away | none (with fewer than 6 off months the row is reported as undecided by construction) | undecided — 1 off month-end(s) after 2021 to the cutoff: too few to read, undecided by construction | post_2021_month_ends 57, off_month_ends 1, dates ['2023-10-31'], gap_in_them 0.167 |
<!-- eda-checks:end -->

## 3. Standard panels

- **P1 signal and input audit:**
  - Coverage: all 77 ETFs run to 2025-09-30 with no interior missing closes and no duplicate
    columns. First prices run from 2000-01-03 (SPY and the sector SPDRs) to 2016-09-13. SPY's
    total-return index runs from 2000-01-03 with no gaps, so the 504-session gate is defined from
    2002-01.
  - Breadth (names with 12-1 momentum, lowest in the year): 22 in 2001, 32 in 2002, 55 in 2008,
    59 in 2010, 74 in 2015, 77 from 2018. Mean 61.2 per month-end over training (2002–2021),
    63.7 to 2025-09. The two bear spells have fewer names: 32–36 in 2002–03, 55–59 in 2008–10.
  - The score: pooled 12-1 momentum has a median of +8.7% (1st percentile −49%, 99th +79%). Its
    cross-sectional interquartile range has a median of 15.7 pp (10th percentile 11.2, 90th 23.8),
    with a monthly ACF of 0.76 at 1 month and −0.14 at 12.
  - The gate's off month-ends are listed in the notebook (cell 4) and in `gate_is_slow_and_ex_ante`.
- **P4 events, regimes and change over time:**
  - Event anchors: 15 of 20 verified on SPY.
  - The top-minus-bottom beta gap by regime (mean inside, mean outside):

    | state | inside | outside | month-ends inside |
    |---|---|---|---|
    | gate off (bear state) | −0.12 | +0.01 | 47 |
    | `equity_bear` | −0.31 | +0.01 | 22 |
    | `bear_rebound` | −0.27 | +0.00 | 14 |
    | `equity_drawdown` | −0.21 | +0.03 | 54 |
    | `high_vol` | −0.19 | +0.03 | 51 |
    | `vol_spike` | +0.01 | −0.01 | 17 |
    | `low_vol` | +0.06 | −0.05 | 99 |
    | `post_2021` | +0.04 | −0.03 | 57 |

  - The dispersion of momentum is smaller in `equity_bear` (interquartile range 13.3 pp against
    17.0) and about the same in the gate-off state (16.7 against 16.8).
  - Change over time: the plan asked for a 252-session rolling mean of the beta gap with CUSUM.
    The gap is a month-end series, so the notebook uses a 12-month rolling mean, about 252
    sessions. The mean runs from −0.35 (2009-07) to +0.30 (2008-04, when the winners were
    commodity and emerging-market baskets). CUSUM of the monthly gap finds no break ($p$ 0.92).

  ![The gate and the beta gap](eda_assets/p4_gate_and_beta_gap.png)

- **P8 redundancy:**
  - The momentum rank's month-end rank correlation is 0.100 with 63-session inverse volatility
    ($t$ 1.4; 0.097 to 2021-12-31, as on the card) and −0.05 with 252-session beta ($t$ −1.0).
    Residual share after both: **0.78**. Momentum is its own trait here; the screen's other
    baselines explain little of it.
  - Overlap of the gate with the regime states: 66% of the off month-ends are inside
    `equity_drawdown`, 40% inside `equity_bear` and 19% inside `bear_rebound`. `equity_drawdown`
    holds 23 month-ends while the gate is on. The gate is a slower state than any of the three.
- **P5 (used):** rank persistence is in `momentum_rank_persists`. `tercile_spread` was not used,
  as the plan says.
- **P2, P3, P6:** not used (reasons in the plan).

## 4. Failure conditions

| condition | proxy | found? | evidence |
|---|---|---|---|
| a fast crash inside two years leaves the gate on | `vol_spike` | **yes** | the gate is on at 15 of 17 `vol_spike` month-ends, 2020-02 and 2020-03 among them. It is off only at 2008-09 and 2010-05. The beta gap in those months is +0.01, so the rank carried no market bet in them |
| the gate gives up the down leg, where momentum pays | `equity_drawdown` with SPY's trailing 63-session total return < 0 | **yes** | 21 of 47 off month-ends (45%) are in the down leg (2002-02 to 2002-09, 2003-01 to 2003-03, 2008-09 to 2009-03, 2010-05, 2010-06, 2010-08). The gate turns off while the market is still falling, not only after the trough |
| the losers' beta balloons (the mechanism needs it) | not measurable ex ante; bottom-third beta inside against outside | **no** | 1.07 inside against 1.04 outside (+0.03). Baskets do not lever up the way single stocks do. The beta gap comes from the winners turning defensive |
| the turn is traded away after 2021 | `post_2021` | **cannot be read** | one off month-end after 2021 (2023-10; beta gap +0.17). Undecided by construction |

Two conditions bite (the fast crash and the down leg); both cost the gate, not the base rank. The
third is not found, which weakens the beta channel and leaves part of the turn unexplained. The
fourth cannot be read, and that matters more than it looks: the data after the cutoff, the holdout
for a final run, will see a bear state only if a two-year loss happens.

## 5. Spec choices

For the conditional test, if the lead gives it a trial slot (this EDA writes no spec):

- base Y: the 12-1 momentum rank (`P.momentum_12_1` on the total-return index) across the theme
  pool's 77 equity ETFs, cross-sectional, month-end. Breadth is about 61 in training.
- X: the gate $1 - B_t$, with $B_t = 1$ when SPY's total return over the prior 504 sessions is
  below zero, read at the close of $t$. Threshold mode, `broadcast` (one value for every name).
- Metric `delta_ic`, horizon 21 sessions, monthly rebalance. The 1-month rank autocorrelation of
  0.89 means the 30-day hold does not bind.
- One variant, the one on the card. A gate on `equity_bear` shows a larger beta gap (−0.31), but
  that was seen here, after the plan. Testing it would be a new variant and a counted trial, not a
  free choice.

## 6. Prior and power

- **Written prior (G11, before any data):** in-state IC −0.04 (range −0.02 to −0.06), delta IC
  about 0.008. P7-1 came out at −0.053, inside the range. The implied delta is
  $0.192 \times 0.053 \approx 0.010$, where 0.192 is the share of off month-ends in training.
- **Power** (`python -m alpha_research.lead power --test condition --scope cross_sectional
  --n-trials 5`). The UP-8 condition table plants an in-regime IC with a delta of about half of it,
  so a delta of 0.010 maps to an in-regime IC of about 0.02. `n_trials` is 5: the family
  `xs_momentum` holds IDEA-064's two looks, this EDA's two and the test.

  | IC in the table | `theme104` | `track_a` |
  |---|---|---|
  | 0.015 (the card's reading) | 0.364 | 0.163 |
  | 0.02 (delta 0.010) | **0.475** | **0.200** |
  | 0.053 (P7-1 taken as the in-regime IC, overstated) | 1.000 | 0.770 |

  The tool warns that the table stops at `n_trials` 3, so every row overstates power at 5.
  Breadth (61) lies between `track_a` (18) and `theme104` (104).
- **By hand:** the monthly delta is $-IC_t$ in off months and 0 otherwise. P7-1's $t$ implies a
  monthly IC sd of about 0.17 (with Newey-West), so the delta's sd over 240 months is about
  $\sqrt{0.192 \times (0.17^2 + 0.053^2)} \approx 0.077$. Its standard error is about 0.005, so
  the expected $t$ is about 2.0 if the true effect equals what we saw. That gives a pass
  probability of about one half at a BH-adjusted $p$ of 0.067, before the shrinkage any measured
  effect deserves. **Read: about 0.2 to 0.45.** It is above 0.20, but the estimate comes from the
  same two episodes a test would read.
- **One-sign check:** a cross-sectional rank among equity funds, so the market's drift cancels. The
  gate is one market-wide state, though, so the test's whole effect rides on two spells.

## 7. Predictive looks

Predictive looks: 2

Both read the training period only, to 2021-12-31 (DX52). Both were run once, by
`python -m knowledge.shared.eda run` through `predictive.run_look`, in family `xs_momentum`,
evidence tier `novel`. Records are in [p7_looks.json](p7_looks.json).

| look | question | clock | statistic | ledger row |
|---|---|---|---|---|
| P7-1 | does the month-end 12-1 momentum rank across the theme pool's equity ETFs predict the next month's total return with a negative sign inside the bear state (SPY's 504-session total return below zero), mean rank IC on bear-state month-ends only, horizon 21 sessions, cross_sectional | 2021-12-31 | mean rank IC −0.0529, $t$ −2.15 (corrected −1.12), 46 month-ends. The ledger's one-sided $p$ (for a positive IC) is 0.984, so the one-sided $p$ for the negative sign the look asks about is 0.016. BH $p$ 0.984 (3 family specs) | 30 |
| P7-2 | does the same rank predict the next month's total return outside the bear state, mean rank IC on the other month-ends only, horizon 21 sessions, cross_sectional | 2021-12-31 | mean rank IC +0.0430, $t$ 2.26, $p$ 0.012, BH $p$ 0.047 (corrected $t$ 1.78, BH $p$ 0.149; 4 family specs), 193 month-ends (the last training month-end has no full 21 sessions before the cut) | 31 |

## 8. Conclusion

Recommendation: conditioner
Reason: The rank turns where the card said: in training, 12-1 momentum across the 77 equity ETFs had a rank IC of −0.053 ($t$ −1.12, corrected 2026-12-22 from −2.15) on the 46 bear-state month-ends and +0.043 ($t$ 1.78, from 2.26) on the rest. That implies a delta IC of about 0.010 for the gate (prior 0.008), with power about 0.2 to 0.45 (`lead power --test condition` 0.475 `theme104` / 0.200 `track_a` at in-regime IC 0.02, both overstated at n_trials 5). The who row holds weakly (beta gap −0.12) and the pressure row is undecided (−0.13, $t$ −1.66). Two cautions go with the recommendation. First, the evidence is two bear spells (2002–03, 2008–10), and a conditional test would read the same two. Second, the holdout after the cutoff has no bear state unless a two-year loss comes, so the final run cannot confirm the gate soon. If the lead weighs those as fatal, the alternative is close; not narrow, since the one variant is already the narrowest.
Concluded: 2026-12-02
Lead decision: close (lead, 2026-12-02)

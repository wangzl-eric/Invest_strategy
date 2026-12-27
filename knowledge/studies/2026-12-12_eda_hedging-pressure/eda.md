# EDA — IDEA-061 hedging pressure across the CME commodity futures

*2026-12-12 · research team, researcher `drawdown-leaders`, goal G103 · descriptive data to 2025-09-30 (lake only), no
P7 look · plan: [eda_plan.md](eda_plan.md), committed and pushed before any data run (d69f338) · checks:
[checks.py](checks.py) → [eda_results.json](eda_results.json) · notebook: [eda.ipynb](eda.ipynb)*

> **Note 2026-12-24:** the pass chance and power numbers here were abolished on 2026-12-21 (DX165) and are history, not a reason. IDEA-061, reason in force: only the question inside one asset class is left open (lead, 2026-12-23).

## 1. Economic logic

**The payer is real and shows in the positions; whether it pays a premium has not been tested: no return was
read.** In 19 of the 20 CME commodity roots the producers and merchants are net short in 60% or more of report weeks
(median 98% of weeks, 2006-06 to 2025-09). The side that takes their changes is mostly managed money: managed money
and the swap dealers together absorb a median 94% of the hedgers' weekly changes, and managed money's weekly changes
correlate −0.76 with the hedgers' (the swap dealers' −0.14). That is the thesis read in positions: the hedger
sells forward whatever the price, and a speculator holds the other side.

The data change the thesis in three places.

- **The lean is mostly a fixed property of each market.** The month-end ranks correlate 0.99 with themselves one month
  later and 0.85 twelve months later; two-thirds (0.665) of the rank variance lies between roots, and the four class labels alone
  explain 44% (metals and livestock lean hardest short, energy least). A sort on it is close to a standing long in
  metals and livestock against energy, so a premium measured on it could not be told from any other fixed trait of
  those markets.
- **It is not the base book's carry or trend rank read again, and it barely shows in the curve.** The carry rank and
  12-1 momentum each correlate about 0.2 with it and together explain 18% of its month-end ranks. Month by month the
  lean and the curve carry rank together only weakly (median rank correlation 0.13). Across roots the link is nil or
  turns: the mean lean correlates 0.06 with the median carry and −0.40 with the share of months in backwardation,
  because the metals, where hedgers lean shortest, sit in a shallow contango almost all the time (gold in
  backwardation at none of the month ends from 2010-07, median carry −1.6% a year). The curve follows storage more
  than hedging, which is Gorton, Hayashi and Rouwenhorst's (2013) reading.
- **The papers' hedgers are not these hedgers in energy.** The legacy commercial lean, which the published sorts use,
  correlates −0.26 with the producer-merchant lean in crude oil and 0.24 in natural gas, and month-end ranks built from
  the two agree only at 0.59 (median month). A published result on the legacy sort may not carry over to this one
  (the plan's row is undecided).

The failure condition that the premium is competed away after 2021 does not show in the positions: the leans widened
(cross-sectional spread 1.13 times its earlier level) while managed money's gross share of open interest rose only from
0.266 to 0.283.

## 2. Implications: results

> Which day: `high_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Failure rows refuted by their own line (read each row for which way it was asked):** lean_shrinks_after_2021 (post_2021).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `physical_hedgers_are_net_short` | who | Producers who sell output forward make the producer-merchant class net short in most commodities most of the time | fewer than 10 of 20 roots net short in 60% or more of weeks | holds — 19 of 20 roots have the producer-merchant class net short in 60% or more of weeks | roots_net_short_60pct 19, of 20, median_share_of_weeks 0.98, below_60pct {'BZ': 0.51}, by_class_median_share {'energy': 0.855, 'metals': 0.991, 'grains': 0.937, 'livestock': 1.0} |
| `speculators_and_swap_dealers_absorb_hedging` | pressure | The hedgers' changes are taken by managed money and swap dealers, not by small or other traders | median absorbed share under 0.5 | holds — managed money and swap dealers take a median 0.94 of the hedgers' weekly changes | median_absorbed_share 0.938, median_corr_pm_mm -0.762, median_corr_pm_sd -0.144, roots_absorbed_under_0_5 ['BZ'], by_class_absorbed {'energy': 0.85, 'metals': 0.942, 'grains': 0.824, 'livestock': 1.017}, by_class_corr_mm {'energy': -0.489, 'metals': -0.712, 'grains': -0.874, 'livestock': -0.757}, by_class_corr_sd {'energy': -0.067, 'metals': 0.3, 'grains': -0.264, 'livestock': -0.207} |
| `speculative_capital_leaves_in_crashes` | pressure | The capital that takes the long is limited and leaves in a crash | after-spike mean 4-week change of managed money long no lower than the rest | undecided — managed money long changes by -0.0010 of open interest more after a spike week than otherwise | mean_4wk_change_after_spike -0.0007, mean_4wk_change_other 0.0002, difference -0.001, spike_weeks 138, roots_lower_after_spike 12, of 20 |
| `lean_moves_across_roots` | pressure | The lean is not a fixed ordering of roots; otherwise a sort on it cannot be told from any other fixed trait of the roots | 12-month rank autocorrelation 0.9 or more, or between-root share of rank variance 0.85 or more | undecided — 12-month rank autocorrelation 0.85; 67% of the rank variance is between roots | rank_autocorr {'1m': 0.993, '3m': 0.972, '6m': 0.934, '12m': 0.849}, between_root_share 0.665, months 220 |
| `lean_goes_with_the_curve` | trace | Net-short hedging comes with backwardation, without being carry read again | median 0 or below (no link), or 0.7 or above (carry read again) | holds — median month-end rank correlation of the lean with the curve carry 0.13 | median_rank_corr 0.132, share_positive 0.689, months 183 |
| `lean_is_not_last_years_price` | trace | The lean comes from the hedgers' business, not from last year's price move | absolute median rank correlation with the last 252 sessions' return 0.5 or more | holds — median month-end rank correlation of the lean with the last year's return 0.20 | median_rank_corr 0.203, share_positive 0.733, months 172 |
| `lean_is_not_carry_or_momentum` | trace | The lean is information the base book's carry and trend ranks do not already hold | median residual share under 0.4 | holds — carry rank and 12-1 momentum leave 82% of the lean's rank variance unexplained (median month) | median_residual_share 0.822, median_residual_share_with_class_dummies 0.446, median_rank_corr {'carry_rank': 0.203, 'mom_12_1': 0.212}, months 172 |
| `twenty_roots_are_enough_bets` | returns | The returns the score must rank are independent enough | under 5 effective bets after removing the cross-sectional mean (2010-07 to 2021-12) | undecided — 7.96 effective bets in the 20 roots' monthly returns after removing the cross-sectional mean | bets_xs_train 7.96, bets_raw_train 6.98, bets_xs_to_2025_09 8.5, months_train 138, roots 20 |
| `lean_is_not_a_class_label` | returns | The sort ranks roots, not four asset classes (a class bet holds at most three bets) | median share of the rank variance explained by the class labels 0.7 or more | holds — the four class labels explain a median 44% of the lean's month-end rank variance | median_class_share 0.435, share_months_top7_one_class 0.155, mean_rank_by_class {'energy': 0.292, 'grains': 0.455, 'livestock': 0.624, 'metals': 0.779}, months 220 |
| `producers_and_legacy_commercials_agree` | failure:commercial_mix | The legacy commercial class (the papers' hedgers) measures the same lean as the producer-merchant class | median weekly correlation under 0.5, or 5 or more roots under 0.3 | undecided — weekly legacy and producer-merchant lean correlate at a median 0.78; 2 roots under 0.3 | median_weekly_corr 0.776, roots_under_0_3 {'CL': -0.26, 'NG': 0.24}, median_month_end_rank_corr 0.594, by_class_weekly_corr {'energy': 0.498, 'metals': 0.668, 'grains': 0.85, 'livestock': 0.556} |
| `lean_shrinks_after_2021` | failure:post_2021 | More index and trend capital absorbs hedging cheaply, so the leans narrow | median cross-sectional standard deviation of the lean after 2021 at least as large as before | **refuted** — the cross-sectional spread of the lean after 2021 is 1.13 times its earlier level | median_xs_sd_before 0.243, median_xs_sd_post_2021 0.274, ratio 1.13, months_after 57, mm_gross_share_of_oi_median_root {'before': 0.266, 'after': 0.283} |
| `roots_fall_together_in_bear` | failure:equity_bear | In an equity bear market commodities fall together and the cross-section has less to sort | pairwise correlation inside equity_bear months higher by less than 0.05 | holds — mean pairwise correlation 0.30 inside equity_bear months, 0.18 outside | inside 0.299, outside 0.185, diff 0.114, days_inside 49 |
| `roots_fall_together_in_dollar_rally` | failure:dollar_rally | A dollar rally pushes dollar-priced commodities together whatever the hedging | pairwise correlation inside dollar_rally months higher by 0 or less | undecided — mean pairwise correlation 0.20 inside dollar_rally months, 0.19 outside | inside 0.198, outside 0.19, diff 0.008, days_inside 514 |
<!-- eda-checks:end -->

How the plan's reading rule reads these results:

- The mechanism is **supported**: the who row and the absorption row hold, and all three trace rows hold
  (`lean_goes_with_the_curve` only weakly, median 0.13).
- The cross-section is **not too thin** by the rule (no breadth row refuted), but two of the three breadth rows are
  undecided on the thin side: `lean_moves_across_roots` (12-month rank autocorrelation 0.85 against the 0.8 line;
  between-root share 0.665) and `twenty_roots_are_enough_bets` (7.96 against the 8 line; 8.58 by G56's method, post hoc
  below).
- Whether the published evidence transfers is **undecided**: median weekly correlation 0.78, but crude oil and natural
  gas under 0.3 and month-end ranks agreeing at 0.59.
- `speculative_capital_leaves_in_crashes` is undecided: after a vol-spike week managed money's long share falls by
  0.001 of open interest more than in other weeks (lower in 12 of 20 roots), a tenth of the plan's 0.01 line. The exit
  is concentrated in a few events: over the four report weeks after the COVID peak, the UK LDI week and the first hike
  of 2022, managed money cut its net long by 0.047, 0.035 and 0.029 of open interest (P4).

## 3. Standard panels

- **P1 signal and input audit.** Breadth: 25 commodity roots have a COT market and prices in the lake (the 20 from
  2010-06, KE from 2013-12, the ICE softs CC, KC, SB and CT from 2018-12), and 22 financial roots have a TFF market and
  prices (19 from 2010-06). COT: 1,008 weekly reports per root from 2006-06-13 to 2025-09-30, except BZ (718 from
  2011-10-18, two gaps, the longest 77 days) and ZO (893, 20 gaps, the longest 294 days); no duplicate; the
  open-interest identity of the five classes holds in every row; codes keep through the exchanges' renames (CL as
  "WTI-PHYSICAL", HO from heating oil to ULSD). Prices: 3,857 to 3,937 sessions per root on a 4,084-session union
  calendar, the longest gap 6 sessions, no duplicate, no stale run.
  $HP$ is persistent week to week (autocorrelation 0.97 at one week, 0.85 at four, 0.62 at 13, 0.20 at 52, median over
  roots); $S$ is stationary by ADF at 5% in 8 of 20 roots. Mean $S$ runs from 0.73 (PL), 0.66 (HE) and 0.65 (SI) down to
  0.14 (ZR), 0.13 (CL), 0.12 (GF), 0.10 (NG) and −0.07 (BZ, the only root whose hedgers are long about half the time).
  ![HP and S per root](eda_assets/p1_hp_by_root.png)
- **P4 events, regimes and change over time.** Over the four report weeks after the 20 event anchors the mean lean
  fell after 10 and rose after 10. The five largest falls (Liberation Day −0.068, Lehman −0.061, the COVID peak −0.054,
  the UK LDI week −0.043, the first hike of 2022 −0.040) each came with managed money cutting its net long, by 0.012 to
  0.047 of open interest: hedgers buy back shorts as prices fall and speculators sell. The largest rises follow bottoms
  (the GFC bottom +0.056, the COVID bottom +0.039, the oil-crash bottom +0.035). The cross-sectional standard
  deviation of $S$ is 0.274 in `post_2021` months against 0.243 outside, and 0.236 in `high_vol` months against 0.269. Mean breaks of the weekly cross-sectional mean $HP$
  (segments of at least 104 weeks; the panel's default of 252 is for daily data): 2011-09, 2016-11, 2023-02, with
  segment means 0.48, 0.32, 0.40 and 0.28. Event anchors: 11 of the 17 from 2010-06 show on the 20-root basket; five
  moved it less than the verifier's 2 sd (taper tantrum, Volmageddon, the yen carry unwind, the 2024 election,
  Israel–Iran) and the COVID bottom is not a local low of the basket.
  ![mean S by class and the cross-sectional spread](eda_assets/p4_lean_over_time.png)
- **P5 multi-asset rotation (returns only).** Ranked by past 21-session return, the roots keep their order for days, not
  months (rank autocorrelation 0.92 at one session, 0.69 at five, −0.02 at 21, −0.05 at 63); a leader stays a median 3
  sessions in the top third; the first principal component explains 26% of daily return variance (rolling three
  years), with loadings that barely change from window to window (median similarity 0.999).
- **P6 futures curve.** Share of month ends with the front above the next leg, 2010-07 to 2025-09: RB and BZ 0.67, ZM
  0.51, HO 0.47, ZO 0.45, CL 0.41; the metals almost never (GC 0.00, SI 0.01, PL 0.04, HG 0.09, PA 0.21). Root-level rank
  correlation of the mean lean with this share: −0.40.
  ![curve against lean](eda_assets/p6_curve_vs_lean.png)
- **P2, P3:** not used (plan §3): P2's linear relation and P3's tails pair the score with returns, which the plan
  leaves to a test.
- **P8 redundancy.** Mean month-end rank correlation of $S$ with IDEA-067's carry rank 0.19 (Newey–West $t$ 4.2), 12-1
  momentum 0.17 ($t$ 2.5), 252-session volatility −0.11 ($t$ −2.1), beta to ES −0.03 ($t$ −0.8), 2011-06 to 2025-09. Residual share of
  $S$'s ranks after the four traits 0.725 (median month); after the four traits and class dummies 0.386; after class dummies alone 0.593.
  ![overlap](eda_assets/p8_overlap.png)

## 4. Failure conditions

- *Demand collapse* (`equity_bear`): **holds, on two months.** Since 2010-06 only 2020-03 and 2022-10 are equity-bear
  months (49 sessions); in them the 20 roots' mean pairwise correlation is 0.30 against 0.18 outside.
- *Dollar rally* (`dollar_rally`): **undecided.** 0.20 inside against 0.19 outside, over 23 months.
- *Competed away after 2021* (`post_2021`): **refuted.** The leans widened (1.13 times), so the positions show no
  narrowing; whether the premium shrank is a returns question this EDA does not ask.
- *Swap dealers in the commercial class* (`commercial_mix`): **undecided.** The weekly correlation of the two leans is
  lowest in energy (class median 0.50) and livestock (0.56), then metals (0.67), and highest in grains (0.85).

## 5. Spec choices

None recommended. If the lead keeps the card as a conditioner, the evidence points to: the producer-merchant class (not
the legacy commercial one); the lean ranked within its class (post hoc below: it moves more and carry and momentum
explain 12% of it); month-end values; the 20 roots; and as host, the base book's commodity carry or trend sleeve.

## 6. Prior and power

- *Prior* (card, DX23): IC 0.015, n_trials 12; the papers' in-sample size is about 0.03 (as recalled on the card).
- *Breadth:* 7.96 effective bets (the plan's method; 8.58 by G56's), between equity12's 5.14 and theme104's 10.49, so
  the plan's rule takes the smaller of their two probabilities.
- *Screen, rule set 3:* **0.059** at IC 0.015 (equity12; theme104 0.245); at IC 0.03, 0.175 (theme104 0.675). All
  overstated: n_trials 12 is past the studied 7.
- *Conditional test* (for the conditioner route, read the same way): 0.125 at IC 0.015 (equity12; track_a 0.163,
  theme104 0.364), overstated (studied up to 3 trials).
- *What it could add to a book* (arithmetic, not data): a sleeve with Sharpe ratio $SR_h$ and correlation $\rho$ with
  a book of Sharpe ratio $SR_b$ raises the book's best Sharpe ratio to
  $\sqrt{SR_b^2 + (SR_h - \rho\,SR_b)^2/(1-\rho^2)}$. With the fundamental law,
  $SR_h \approx IC\sqrt{8 \times 12} \approx 0.15$ at the prior and 0.29 at the papers' size. Taking $\rho = 0.2$ (the
  size of the lean's rank overlap with carry and momentum, as a stand-in for the return correlation) and an assumed
  $SR_b = 0.5$, the book gains about 0.002 at the prior and 0.04 at the papers' size.
- *One sign:* the lean is positive in 19 of 20 roots; the card's sort, long the most short-hedged, is on average long
  metals and livestock and short energy.

### Baselines the idea would be judged against (DX113)

Not the idea's return curve: that comes only with a recorded test, and the lead's decision plans none (first argued
from pass chances of 0.059 and 0.125 under a 0.20 line, which are history, DX165, corrected 2026-12-24; the reason in force is in section
8). Two baselines, no score used ([baseline.py](baseline.py) →
[baseline.json](baseline.json)): the 20 roots held at a fixed 1/20 each with collateral at the T-bill, standing in for
the base book's commodity sleeve (no recorded run yet), and 60/40 SPY/IEF (DX107's benchmark). Validation is shaded.

![baselines](eda_assets/baseline_curve.png)

| baseline | period | CAGR | vol | Sharpe vs cash | max drawdown | Calmar | worst leg |
|---|---|---|---|---|---|---|---|
| 20 roots, equal weight | full 2010-06 to 2025-09 | 4.1% | 13.7% | 0.26 | -49.8% | 0.08 | 2011-04-25 → 2020-04-21 -49.8% (back 2022-01-25) |
| 20 roots, equal weight | train 2010-06 to 2021-12 | 2.9% | 13.5% | 0.24 | -49.8% | 0.06 | 2011-04-25 → 2020-04-21 -49.8% (back not by 2025-09) |
| 20 roots, equal weight | validation 2022-01 to 2025-09 | 7.9% | 14.4% | 0.30 | -17.8% | 0.44 | 2022-06-08 → 2023-05-31 -17.8% (back 2025-06-15) |
| 60/40 SPY/IEF | full 2010-06 to 2025-09 | 10.0% | 9.8% | 0.88 | -21.3% | 0.47 | 2021-12-27 → 2022-10-14 -21.3% (back 2024-02-23) |
| 60/40 SPY/IEF | train 2010-06 to 2021-12 | 11.4% | 9.2% | 1.17 | -18.9% | 0.60 | 2020-02-19 → 2020-03-23 -18.9% (back 2020-06-08) |
| 60/40 SPY/IEF | validation 2022-01 to 2025-09 | 5.9% | 11.7% | 0.21 | -20.9% | 0.28 | 2022-01-03 → 2022-10-14 -20.9% (back 2024-02-22) |

Monthly correlation of the two: 0.363. Data note (observed, not tested): the futures calendar carries
796 Sunday-dated sessions and 214 Fridays (Monday 720, Thursday 770), so its daily
dates do not line up with the ETF calendar; the two are compared on calendar months, and each series is annualised on
its own sessions per year.

## 7. Predictive looks

Predictive looks: 0

None was run. Plan §4, fixed before any data: across 20 names over the 138 training month ends the mean rank
correlation has a standard error of at least 0.0195, so the card's expected IC of 0.015 gives an expected $t$ of at
most 0.77; a look could not tell it from zero, and it would add a row to family `carry`. (History: since 2026-12-21, DX165,
such a chance is no reason to skip a look.)

## 8. Conclusion

Recommendation: conditioner
Reason: The positions support the chain (producers and merchants net short in 19 of 20 roots, managed money and swap dealers taking a median 94% of their weekly changes) and the lean is not the carry or momentum rank (together 18% of its ranks), but two-thirds of its rank variance is a fixed ordering of roots, so it stays an input to the base book's commodity sleeve. (History, abolished 2026-12-21, DX165: at 7.96 effective bets the card's sort read a screen pass probability of 0.059 under rule set 3, 0.175 even at the papers' IC of 0.03, and the plan's rule allowed no test until a conditional power read reached 0.20, 0.125 then.)
Concluded: 2026-12-12
Lead decision: narrow (lead, 2026-12-23). Only the ranking within each commodity class is left to ask, inside the joint question with IDEA-058, 060 and 105. Producers are net short in 19 of 20 markets, but two thirds of the ranking is a fixed order of markets, and no return was read. Paused (lead, 2026-12-27): the owner said on 2026-12-27 that this card may be looked at (DX205), which changes the word of 2026-12-22 not to run it. A look without returns has been under way since 2026-12-27 (goal G304): on which day the reports are public, how often the signal speaks and who pays. If it holds, the owner is asked before any return is read; if it does not, the card closes. The joint commodity question with IDEA-058 and IDEA-105 is opened or dropped when that look has its answer (IDEA-060 has since closed).

Earlier decision: conditioner (lead, 2026-12-12 01:10 SGT). Verbatim: 「IDEA-061 留作条件因子（conditioner），作为底仓商品袖的研究输入，不写 spec、不占试验（筛选功效 0.059、条件检验 0.125，都低于 0.20）；卡片 blocked by 保留"约 1990 年起 25 个以上商品的日度链"。」
Remark, 2026-12-23 (G280): the detection chances quoted above are an abolished line (DX165): history. No return was read, so whether hedgers pay a premium is untested, not refuted. What still holds the card back is the fixed ordering of the roots (two-thirds of the rank variance) and the missing long history.

## Post hoc (added after the data run; not in the plan, decides nothing)

- Effective bets by G56's method (each root standardised, the cross-sectional mean removed, eigenvalues of the
  covariance), 2010-07 to 2021-12: 8.58, against 7.96 by the plan's method on the same returns. Either value falls
  between equity12 and theme104, so the power read is the same.
- The lean ranked within its class: 12-month rank autocorrelation 0.714, between-root share 0.446, and carry rank and
  12-1 momentum leave 0.876 of its ranks unexplained. Of the forms of this lean, it is the one that moves.
## Notes on the run (where the code goes past or differs from the plan)

- `roots_fall_together_in_bear`: the pairwise correlations need at least 20 shared sessions inside the state. The plan
  fixed no minimum; a computation before the recorded run used 60 and gave no estimate, because the state holds 49
  sessions (2020-03 and 2022-10).
- `lean_shrinks_after_2021`: managed money's gross share is compared before and after 2021-01, the start of
  `post_2021` (the plan names no date; the code's first draft used 2022-01). It is reported only and has no line.
- Month ends before 2010-06 (positions only) use the last weekday of the month: the plan's union price calendar starts
  with the prices.
- The notebook's breadth table reads the first ICE price date with a `fetchall` call (the installed duckdb dropped
  `fetchone` on relations); `checks.py` is otherwise as run.

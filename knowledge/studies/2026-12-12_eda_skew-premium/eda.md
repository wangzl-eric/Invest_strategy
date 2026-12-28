# EDA — IDEA-058: the skewness premium within asset class on the CME futures roots (futures form)

*2026-12-12 · researcher etf-pairs-rv, plan G104 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) (amended in §8 before any check ran) · code: [checks.py](checks.py) · panels: [panels.json](panels.json) · notebook: [eda.ipynb](eda.ipynb)*

> **Correction, 2026-12-23 (G280; numbers from G238).** The $t$ values of the three looks used a lag that was too long. On
> the corrected lag: P7-1 $t$ **1.91**, BH $p$ 0.254 (was 2.97 and 0.003); P7-2 $t$ 1.27 (was 1.32); P7-3 $t$ **1.40** (was
> 1.71). The signs hold, none of the three is significant. The table of looks and the ledger rows stay as recorded. The
> hold in section 8 was argued from the pass chance and the breadth line, both abolished on 2026-12-21 (DX165): history.

**In one paragraph.** Inside each asset class, the futures whose last year of daily returns was most negatively
skewed did earn more over the next month in our training data: the within-class rank IC is +0.037 ($t$ 1.91, first stated 2.97,
127 month-ends, 2011-05 to 2021-11), +0.026 after taking out carry and momentum, and +0.041 among the 20
commodities alone. That is the size the papers report. But the card's story for it is wrong in our data: the
lottery buyers are not where the thesis puts them, since small traders and speculators hold more of the
*negatively* skewed commodities, not the positively skewed ones. The data fit a plainer story better (observed,
not tested): whoever is long the crash-prone futures is paid for carrying that risk. On the 38 CME roots the
test that would decide it has a pass probability of only 0.059 at the prior written before any data (history:
that line was abolished on 2026-12-21, DX165). The reason is breadth: the five US equity-index and five Treasury futures move almost as one. The lever is a wider
universe, as in the papers (an owner data decision). Recommendation: **spec**, screened once the universe is
wide enough; not worth a trial on today's 38 roots.

![Pass probability of the screen against the true within-class IC: on today's 38 roots 0.059 at the written prior 0.015, with the breadth lever 0.245 (history, DX165)](figures/power.png)

*The screen's pass probability (rule set 3, $n$ = 4) against the true IC. Filled dots are the studied ICs of the power
table, lines and open dots are the tool's linear reading between them. The first picture also drew the P7-1 look's 95%
interval, with an error that was too small; it was taken out on 2026-12-24. With the corrected, larger error the interval
covers the written prior and zero, so the training data neither contradict the prior nor support it. The pass chances are history (DX165). Code: [figures.py](figures.py); numbers: [figures.json](figures.json).*

## 1. Economic logic

The card's thesis, corrected by what the data showed.

- **Who pays, as the card has it.** Lottery-seeking buyers overpay for futures that can jump up, and holders who
  cannot sit through a sudden drop shed the futures that can crash. The first half fails here. Across the 10
  commodities with CFTC positions, the more positively skewed a commodity, the *less* small traders hold of it
  net (median month-end rank correlation −0.27, $t$ −2.9), and the same holds for large speculators (−0.38,
  $t$ −4.8). Speculators are most net long the negatively skewed metals and crude (18–35% of open interest)
  and net short wheat and natural gas, the two most positively skewed (median skewness +0.35 and +0.11). With 10
  names this is largely a sector pattern, but it runs against the lottery story, not with it.
- **What the data fit better (observed, not tested).** A risk premium paid to whoever is long the negatively
  skewed futures, the way carry traders are paid for currency crash risk. In our panel the speculators are
  long those futures. And more negative skew goes with more carry: the within-class rank correlation is +0.24
  over the classes, +0.20 in commodities and +0.55 in currencies. Among currencies the high-carry Mexican peso
  is the most negatively skewed, and the low-carry havens, the Swiss franc and the yen, the most positively.
  Yet over all classes skew is not carry under another name: 84% of its within-class rank is left after carry,
  momentum and volatility.
- **Why it might persist.** The long side loses exactly when crashes come and drawdown limits bind. Realised
  skewness is a noisy estimate, set by a few days: on a typical month-end the largest single day carries 12%
  of the year's cubed deviations. In April 2020, CL's two crash sessions alone turned its skewness from +0.55
  to −1.38, for a full year.
- **When it fails.** A crash in which the long side falls together: the long side carries mildly more equity
  crash beta (rank correlation of skew with tail beta to ES −0.09, 61% of months). A volatility shock that
  resets the ranking: barely visible, persistence 0.85 inside spike months against 0.86 outside. Arbitrage
  after publication: no sign of it, the spread is unchanged (ratio 0.98) and persistence rose from 0.16 to 0.27.

## 2. Implications: results

> Which day: `vol_spike` by the known day: a session carries the state of the VIX close before it. By the own day the ratio of shares is 1.02 instead of 1.05. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** small_traders_hold_positive_skew (who).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `small_traders_hold_positive_skew` | who | If lottery buyers are behind it, small traders hold more of the positively skewed commodities | the median month-end Spearman across the 10 commodities of skewness with small traders' net long / open interest is 0 or below | **refuted** — median -0.273 (t -2.89); non-commercials -0.382 | small_traders {'median': -0.273, 'mean': -0.241, 't_nw12': -2.89, 'share_above_0': 0.231, 'months': 173, 'median_share_by_root': {'GC': 0.046, 'SI': 0.082, 'HG': 0.006, 'PL': 0.072, 'PA': 0.018, 'CL': 0.01, 'NG': 0.024, 'ZC': -0.035, 'ZS': -0.038, 'ZW': -0.021}}, non_commercials {'median': -0.382, 'mean': -0.329, 't_nw12': -4.82, 'share_above_0': 0.156, 'months': 173, 'median_share_by_root': {'GC': 0.352, 'SI': 0.196, 'HG': 0.02, 'PL': 0.343, 'PA': 0.325, 'CL': 0.176, 'NG': -0.088, 'ZC': 0.093, 'ZS': 0.102, 'ZW': -0.062}} |
| `oi_grows_after_up_jumps` | pressure | Buyers pile in after an upside jump: open interest grows more after up-jumps than after down-jumps | mean abnormal 5-session open-interest growth after up-jumps minus after down-jumps is 0 or below | holds — +1.45 pp (Welch t 2.72); 788 up-jumps, 946 down-jumps | diff_pp 1.45, welch_t 2.72, mean_up_pp -2.27, mean_down_pp -3.72, n_up 788, n_down 946, by_class {'commodity': {'diff_pp': 0.57, 'n_up': 419, 'n_down': 455}, 'equity': {'diff_pp': 2.55, 'n_up': 99, 'n_down': 198}, 'rates': {'diff_pp': -0.44, 'n_up': 122, 'n_down': 113}, 'fx': {'diff_pp': 3.52, 'n_up': 148, 'n_down': 180}} |
| `skew_is_a_lasting_trait` | trace | Skew is a lasting trait of each future, so buyers can see and pay for it | the mean 12-month within-class rank autocorrelation (non-overlapping windows) is 0.1 or below | undecided — 12-month +0.196 (t 5.54); 1-month +0.853 | by_lag {1: {'mean': 0.853, 't_nw': 74.97, 'pairs': 172}, 3: {'mean': 0.67, 't_nw': 28.69, 'pairs': 170}, 6: {'mean': 0.484, 't_nw': 15.82, 'pairs': 167}, 12: {'mean': 0.196, 't_nw': 5.54, 'pairs': 161}, 24: {'mean': 0.061, 't_nw': 1.69, 'pairs': 149}} |
| `skew_not_carry_or_momentum` | trace | The score is skew, not carry, momentum or volatility under another name (P8, P6) | any median within-class rank correlation with carry, momentum or volatility is 0.5 or more in absolute value, or the median residual share 1-R^2 is under 0.4 | holds — carry +0.24, momentum +0.01, volatility +0.13; residual share 0.84 | rank_corr {'carry': {'median': 0.236, 'mean': 0.235, 'months': 173}, 'momentum_12m': {'median': 0.015, 'mean': 0.022, 'months': 173}, 'vol_252': {'median': 0.128, 'mean': 0.132, 'months': 173}}, residual_share_median 0.842, r2_months 173 |
| `within_class_bets` | returns | The 38 roots hold enough separate bets inside their classes for a rank to work | weekly within-class bets (G56's count, 2010-07 to 2021-12) are under 5 | holds — 14.35 weekly within-class bets; B_eq 9.66 -> equity12, power at IC 0.015 = 0.059 | bets 14.3, weeks 601, first 2010-07-07, last 2022-01-05, power {'bets_within_class': 14.35, 'months_T_w': 173, 'table_periods': 257, 'bets_equivalent': 9.66, 'table': 'equity12', 'below_smallest': False, 'gate_rules': 3, 'n_trials': 4, 'power_ic_0.01': 0.043, 'method': 'UP-29 rule set 3 screen table, equity12, cross_sectional: power_n7 at IC 0.03 = 0.175 (linear between studied ICs)', 'power_ic_0.015': 0.059, 'power_ic_0.02': 0.075, 'power_ic_0.03': 0.175} |
| `p7_within_class_ic` (P7) | returns | Inside each class, the most negatively skewed futures earn more over the next month (P7-1) | mean rank IC <= 0 | holds — mean rank IC +0.0371 (t 2.97, 127 month-ends), train to 2021-12-31 | ic_mean 0.0371, t 2.97, n 127, p_value 0.0015, bh_adjusted_p 0.003, n_family_specs 2, research_clock 2021-12-31, ledger_id 49 |
| `p7_beyond_carry_momentum` (P7) | returns | Part of it is not in carry or momentum, so it adds to the base book (P7-2) | mean rank IC <= 0 | holds — mean rank IC +0.0261 (t 1.32, 127 month-ends), train to 2021-12-31 | ic_mean 0.0261, t 1.32, n 127, p_value 0.0932, bh_adjusted_p 0.14, n_family_specs 3, research_clock 2021-12-31, ledger_id 50, half_of_p7_1 0.0186 |
| `p7_commodities` (P7) | returns | Among commodities alone, where the published evidence is strongest, the most negatively skewed earn more (P7-3) | mean rank IC <= 0 | holds — mean rank IC +0.0409 (t 1.71, 127 month-ends), train to 2021-12-31 | ic_mean 0.0409, t 1.71, n 127, p_value 0.0439, bh_adjusted_p 0.0879, n_family_specs 4, research_clock 2021-12-31, ledger_id 51 |
| `negative_skew_is_crash_exposure` | failure:equity_bear | The negatively skewed futures are the ones that fall with an equity crash, so the long side loses together in a bear market (P3) | the median month-end within-class Spearman of skewness with tail beta to ES is 0 or above | undecided — median -0.089 over 173 month-ends | median -0.089, mean -0.095, share_below_0 0.607, months 173, median_tail_beta_by_class {'commodity': 0.2, 'equity': 0.987, 'fx': 0.121, 'rates': -0.065}, rank_autocorr_1m {'equity_bear_months': 0.469, 'other_months': 0.858, 'months_inside': 2} |
| `one_day_sets_the_skew` | failure:vol_spike | In a volatility shock one day sets the trailing skew, so the ranking is noise | the largest-day share, months with a vol_spike day over others, is under 1.1 and the 1-month within-class rank autocorrelation is not lower in those months | undecided — share ratio 1.05; persistence 0.84 inside vs 0.86 outside | share_ratio 1.05, share_inside 0.124, share_outside 0.118, share_median_all 0.116, months_inside 61, rank_autocorr_1m_inside 0.845, rank_autocorr_1m_outside 0.858, difference -0.013 |
| `dispersion_after_2021` | failure:post_2021 | After publication the effect is traded away: the within-class spread of skew or its persistence falls | the within-class IQR ratio, post_2021 over earlier months, is 1 or more and the later 12-month persistence is not lower | holds — IQR ratio 0.98; 12-month persistence 0.27 after vs 0.16 before | iqr_ratio_median_over_classes 0.98, iqr_ratio_by_class {'commodity': 1.206, 'equity': 0.879, 'rates': 0.888, 'fx': 1.071}, rank_autocorr_12m_after 0.269, rank_autocorr_12m_before 0.156, months_post 57, pairs_after 57 |
| `not_a_fixed_ordering` | failure:static_allocation | The within-class ranking is not a fixed ordering, so a return would not be a static allocation (thesis condition 4, checked on the signal alone) | each root's own mean rank explains 50% or more of the variance of the month-end within-class rank | holds — fixed per-root share 0.17; commodity sectors 0.11 | fixed_root_share 0.168, by_class {'commodity': 0.198, 'equity': 0.039, 'fx': 0.16, 'rates': 0.222}, commodity_sector_share 0.106, root_months 6574 |
<!-- eda-checks:end -->

**Reading the rows.**

- *who* — refuted, with the opposite sign (§1).
- *pressure* — holds as written: after a 3-sigma up-day, open interest grows 1.45 pp more over five sessions
  than after a down-day (Welch $t$ 2.7; 788 and 946 jumps). Both are negative against each root's normal
  change (−2.3% and −3.7%). So the gap is as much forced selling after drops as buyers piling in after spikes.
  By class: currencies +3.5 pp, equity +2.6, commodities +0.6, rates −0.4.
- *trace* — undecided by a hair. The within-class rank keeps 0.85 of its order after a month (mechanical
  overlap), 0.48 after six months, 0.20 after a year on non-overlapping windows ($t$ 5.5), and 0.06 after two.
  A root stays in its class's top third for a median 3–4 months. Skew is a trait that changes year to year,
  not a fixed label.
- *P8* — holds. Median within-class rank correlation with IDEA-067's carry score +0.24 (commodities +0.20,
  equity +0.10, currencies +0.55: inside currencies the skew rank is half the carry rank), with 12-month
  momentum +0.01, with volatility +0.13; residual share after all three 0.84.
- *returns* — the three counted looks are all positive (§7). Breadth: 14.35 weekly within-class bets on the 38
  roots, the bet-equivalent 9.66, just under the 10.49 of the theme104 power table, so the rule reads the
  equity12 table (§6).
- *failure rows* — §4.

## 3. Standard panels

Numbers in [panels.json](panels.json) (written by `python checks.py`).

- **P1 signal and input audit.** All 38 roots are scored on every month-end from 2011-05 to 2025-09 (173
  month-ends; first score 2011-05-02 to 05-09). PL and PA miss 67–68 sessions inside their span, every other
  root at most 12. Of the 190 largest daily moves (five per root), 7 fall on a roll session or the one after;
  the rest are real events: the Swiss franc on 2015-01-15 (+17%), Brexit, March 2020, NG in November 2018. CL
  held the June 2020 contract from 2020-04-14 (the continuous series rolls on open interest), so the −$37.63
  settle of the May contract is not in it; its 04-20 and 04-21 returns are −18.4% and −43.4%. Without those two
  days CL's 252-session skewness in April 2020 would be +0.55 instead of −1.38, and in March 2021 +1.54 instead
  of −1.85. **Data note:** on its own date index (when a settle became available) the lake's continuous return
  repeats 1,375 sessions over the 38 roots with a return of exactly zero, and dates most Friday settles on the
  Sunday. This EDA indexes by session (plan §8.1). Any daily statistic on the other index (volatility,
  skewness) reads those false zeros: a follow-up for the data layer, below.
- **P3 tails** (used): the tail beta to ES in row `negative_skew_is_crash_exposure`. Median tail beta by class:
  equity 0.99, commodity 0.20, currency 0.12, rates −0.07.
- **P4 events, regimes and change over time.** The within-class spread of the score is widest in commodities
  (interquartile range 0.26–0.80 by year, highest 2020), narrowest in equity (0.05–0.42). Around the events:
  in 2014-11 Brent was the most negatively skewed commodity; in 2020-03/04, RB and then CL; EMD is the most
  negatively skewed equity future through 2020; the Swiss franc (6S) is the most positively skewed currency
  in every event month from 2020 (a haven's up-jumps); in 2022 heating oil leads the commodities.
- **P5 multi-asset rotation** (cross-sectional card). Leader tenure: median 4 months in the top third for
  commodities and currencies, 3 for equity and rates. The commodity top third (most negative skew) holds energy
  36% and metals 33% of the time against 25% of names each; the bottom third is 52% agriculture against 35% of
  names. Sector means explain 11% of the within-commodity rank variance and each root's own mean 20%: a sector
  lean, not a fixed sector bet.
- **P6 futures curve** (futures card). Inside commodities, the skew score's rank correlation with carry is
  +0.20 (median over 173 month-ends): backwardated commodities are the more negatively skewed. The theory of
  storage would predict the opposite, low inventories giving both backwardation and upside spikes (observed, not
  tested).
- **P8 redundancy:** row `skew_not_carry_or_momentum` (§2).
- **P2** is not used: a cross-sectional card has no single target series.
- **How the looks read the classes (observed).** In the pooled rank of P7-1 every root carries the same total
  risk. But the part of an equity or rates future's risk-scaled return that differs from its class is small:
  0.38 and 0.35 of a daily standard deviation, against 0.89 for commodities and 0.71 for currencies, because
  those names move almost together. So P7-1 reads mostly commodities and currencies. P7-2 has no rates class at all: IDEA-067's
  carry score never forms for the five Treasury futures, PL and PA, whose month-end carry misses about a third
  of months (the carry EDA's 31 roots).

## 4. Failure conditions

| condition | proxy | read | status |
|---|---|---|---|
| the drop risk is realised: the long side falls together in a crash | `equity_bear` (SPY more than 20% below its 252-day high) | the more negatively skewed roots carry slightly more tail beta to ES (median within-class rank correlation of skew with tail beta −0.09; below zero in 61% of months); only 2 months are in the state from 2011-05 to 2025-09, so a persistence comparison cannot be read | undecided (mild crash exposure) |
| a volatility shock, when one day sets the trailing skew | `vol_spike` (VIX at least 1.5 times its 21-day low) | the largest day's share of the cubed deviations is 0.124 in the 61 months with a spike day against 0.118 in the others (ratio 1.05); 1-month rank persistence 0.845 against 0.858 | undecided (barely visible) |
| published and traded away | `post_2021` | within-class spread of the score after 2021 against before: 0.98 (commodity 1.21, currency 1.07, equity 0.88, rates 0.89); 12-month persistence rose from 0.16 to 0.27 | the row reads "holds" only through the 0.98; read as no sign of arbitrage |
| the ranking only re-sorts by a fixed trait | not measurable by a regime; checked on the signal | each root's own mean explains 17% of the within-class rank variance (commodity 20%, rates 22%, currency 16%, equity 4%) | not a fixed ordering |

## 5. Spec choices

- **Scope and score:** cross-sectional, within each of four classes (commodity, equity, rates, currency); minus
  the skewness of 252 sessions of daily simple returns (at least 230), indexed by session; the centred
  within-class rank. These are the definitions the looks read; the 252-session window is the papers'.
- **Horizon and rebalance:** 21 sessions, monthly. The rank keeps 0.85 of its order month to month and leaders
  hold the top third for a median 3–4 months, so turnover is moderate.
- **Universe:** the 38 CME roots of this EDA, plus anything that widens the within-class breadth (§6). KC wheat,
  the Ultra 10-year and the Russell 2000 add nothing: their breadth multiplier is 1.002 (post hoc, below).
  Positions at equal risk per root, as in the looks.
- **Honest `n_trials`:** at least 4 (the three looks + the screen). Family `defensive_vol` now holds 4 specs
  (the three looks, ledger rows 49–51, and IDEA-008's screen, row 14).
- **Before a spec:**
  - Check that the screen's `futures_returns` input drops the repeated zero-return sessions (§3 P1).
    Otherwise the 252-session skewness reads false zeros.
  - Check the commodity and currency futures against the trading constraints. The card's `tradable via` line
    says `etf`; a futures spec sets `asset_class: futures`.

## 6. Prior and power

- **Written prior (plan §6, before any data):** pooled within-class rank IC 0.010–0.020, central **0.015**.
  Commodities alone 0.015–0.030; full published strength about 0.03.
- **Power, by the rule written in the plan** (the carry EDA's, so the two cards compare):

  | | value |
  |---|---|
  | weekly within-class bets $b$ | 14.35 |
  | scored month-ends $T_w$ | 173 |
  | $B_{eq} = b \times T_w / 257$ | **9.66** |
  | table read | equity12 (theme104 needs 10.49) |
  | pass probability, rule set 3, $n$ = 4, IC 0.010 / 0.015 / 0.02 / 0.03 | 0.043 / **0.059** / 0.075 / 0.175 |

  This is below the 0.20 line at the written prior, and still below it at the published strength.
- **What could raise it.** On the theme104 table the same prior reads 0.245 (0.325 at 0.02, 0.675 at 0.03).
  Getting there needs $B_{eq} \ge 10.49$, i.e. 15.6 weekly within-class bets on the same 173 months.
  - *Post hoc, descriptive:* adding KC wheat, the Ultra 10-year and the Russell 2000 (signed off in `cme_ext`
    and `cme`, from 2013–2017) multiplies the bets by 1.002 on their common weeks, so $B_{eq}$ stays 9.67.
    They are near-copies of ZW, ZN and ES.
  - The breadth the papers had comes from non-US equity-index and government-bond futures and more
    commodities: Baltas & Salinas (2019) sort 19 equity-index, 9 bond, 9 currency and 24 commodity series, as
    the card's triage line reports from secondary summaries (the paper itself was not read here), against our
    5, 5, 8 and 20. That needs a futures dataset with settlement prices fit for returns. The ICE bars in the lake are last trades, signed off for carry only. This is an
    owner data decision (DX30).
- **Second read, from P7-1's own standard error** (0.0125; history: this is the error of the old lag, the corrected one is
  larger, so the chances below are too high, and pass chances were abolished on 2026-12-21, DX165). At the written prior the expected $t$ is 1.20 over
  the 127 training months, 1.40 over the screen's 172. A one-sided 5% test would pass about 0.33 and 0.40 of the
  time, before costs and the screen's other gates. The table read includes those gates and is the plan's rule.
- **One-sign check:** within-class ranks cancel each class's shared drift. The looks' forward return is taken
  relative to the class mean after risk scaling.
- **As an addition to the base book (DX107).** The baseline it would be judged against is the base book as
  recorded today and 60/40. The curve below is a re-read of a recorded run (pool run `d8cba4eb`,
  rp_trend_book_v1, net of costs) beside a lake 60/40. **The skew idea's own curve comes with its recorded test:**
  drawing one now would be an unrecorded trial.

  ![The base book (recorded run d8cba4eb) and 60/40 from 2005-09 to 2025-03: growth of 1 and drawdowns, with the skew looks' training window shaded](figures/baseline_curve.png)

  | 2005-09-01 to 2025-03-25 (4,921 sessions) | base book (recorded run) | 60/40 |
  |---|---|---|
  | volatility | 2.5% | 10.8% |
  | Sharpe (excess of cash) | 0.52 | 0.60 |
  | CAGR | 2.9% | 7.8% |
  | max drawdown | −7.0% (2020-03) | −32.6% (2009-03) |
  | Calmar (CAGR / max drawdown) | 0.41 | 0.24 |
  | SPY beta (daily) | 0.02 | 0.54 |
  | Sharpe to 2021-12-31 / from 2022-01 | 0.64 / −0.12 | 0.73 / −0.00 |

  | SPY fall of 10% or more, peak to trough | SPY | 60/40 | base book |
  |---|---|---|---|
  | 2007-10-09 to 2009-03-09 | −55.2% | −32.6% | +6.0% |
  | 2015-07-20 to 2016-02-11 | −13.0% | −5.0% | −0.3% |
  | 2018-01-26 to 2018-02-08 | −10.1% | −6.6% | −2.4% |
  | 2018-09-20 to 2018-12-24 | −19.3% | −10.5% | −0.2% |
  | 2020-02-19 to 2020-03-23 | −33.7% | −18.9% | −2.7% |
  | 2022-01-03 to 2022-10-12 | −24.5% | −20.8% | +0.3% |
  | 2025-02-19 to 2025-03-13 | −10.0% | −5.2% | −0.4% |

  What a skew addition could do to it (derived, not measured):
  - By $SR \approx IC\sqrt{12\,b}$ the within-class book's gross Sharpe would be about 0.20 at the written
    prior and 0.49 at the training IC (0.34 for the part beyond carry and momentum).
  - Its signal overlaps carry by +0.24 (+0.55 inside currencies) and 12-month trend by +0.01. Added to the
    recorded base book (Sharpe 0.52) at an assumed return correlation of 0.15, the best mix would reach a Sharpe
    of 0.53 at the prior and 0.67 at the training IC (0.56 and 0.71 at zero correlation). These are upper bounds:
    optimal weights, before costs.
  - Max drawdown, Calmar and the tail of the mix need the skew book's own return series, which is a fourth
    predictive look; they wait for the recorded test. The tail hint from §4: the long side carries mildly more
    equity-crash beta, and the base book's own crash legs are small (worst −2.7% in March 2020).

## 7. Predictive looks

Predictive looks: 3

Each reads the training period only, to 2021-12-31 (DX52). Score: month-end rows from 2011-05. Return: the next
21 sessions of each root's risk-scaled return relative to its class (plan §8.2). Statistic: mean cross-sectional
rank IC with a Newey-West $t$ (lag 21 on the monthly series, conservative). One ledger row each, verdict
`EDA_LOOK`, family `defensive_vol`, tier `novel`, research clock 2021-12-31.

| look | question | IC | $t$ | month-ends | p | BH p | ledger row |
|---|---|---|---|---|---|---|---|
| P7-1 | minus 252-session skewness ranked within the four classes, 38 roots | +0.0371 | 2.97 | 127 | 0.0015 | 0.003 | 49 |
| P7-2 | the part of that rank not explained by within-class carry and momentum ranks (31 roots) | +0.0261 | 1.32 | 127 | 0.093 | 0.140 | 50 |
| P7-3 | minus 252-session skewness ranked within the 20 commodities | +0.0409 | 1.71 | 127 | 0.044 | 0.088 | 51 |

The questions are quoted in full in the plan (§4) and in [p7_looks.json](p7_looks.json). Before the looks ran,
the look inputs were checked without any score-against-return statistic. That covered names per row, class
means of the return, the forward window at the cut, and a shuffled placebo score (IC −0.02, $t$ −1.05). The code
was committed before the looks (d6a16f5).

## 8. Conclusion

Recommendation: spec
Reason: The returns link holds in the training data (within-class IC +0.037, t 1.91, BH 0.254, corrected 2026-12-22 from t 2.97, BH 0.003; +0.026 beyond carry and momentum; +0.041 in commodities) and the score is its own variable (84% of it left after carry, momentum and volatility; not a fixed ordering), though the lottery "who" is refuted (speculators and small traders hold the negatively skewed commodities) and a year on, the rank keeps only 0.20 of its order. By plan rule 1 the spec stands only with the lever the card names: on the 38 CME roots the power at the written prior is 0.059 (equity12, B_eq 9.66; 0.175 even at IC 0.03), so it should be screened once breadth reaches B_eq 10.49 (a line abolished on 2026-12-21, DX165; theme104, 0.245 at the prior) from the papers' non-US index and bond futures — an owner data decision — and is not worth a trial on today's roots.
Concluded: 2026-12-12
Lead decision: narrow (lead, 2026-12-23). No test of its own: beyond carry and momentum the skew rank adds little ($t$ 1.27), and the lottery buyers who were to pay for it are not there. It stays as one measure inside the joint commodity question with IDEA-060, 061 and 105. The ETF form stays closed. Paused (lead, 2026-12-27): it opens again only as one joint commodity question with IDEA-061 and IDEA-105 (IDEA-060 has since closed). That question is opened or dropped when the look without returns on IDEA-061, under way since 2026-12-27, has its answer.

Earlier decision: narrow (lead, 2026-12-12)

The lead's decision, 2026-12-12 01:10 SGT, in the lead's words: 「IDEA-058 收窄并等待广度（narrow）：现在不写 spec、不跑试验（先验下通过概率 0.059，低于 0.20）；卡片的经济逻辑按 EDA 改为"承担崩盘风险者拿补偿"；blocked by 写明需要非美股指和国债期货把有效广度提到 B_eq ≥ 10.5。主管的假设（未核实）：G106 正在下载的 pysystemtrade 期货长历史（DX114，免费）可能含这些品种；验证签收后请你先核对广度，够了再写 spec 并申请试验。」

In short: the card is narrowed to the within-class futures form and waits for breadth. No spec and no trial now
(pass probability 0.059 at the prior, below 0.20). The card's economic logic now reads "whoever bears the crash
risk is paid". It is blocked by non-US equity-index and government-bond futures that lift the effective breadth to
$B_{eq} \ge 10.5$. The lead's hypothesis, not verified: the pysystemtrade long futures histories that G106 is
downloading (DX114, free) may hold these markets. Once they are verified and signed off, check the breadth first;
only if it is enough, write the spec and ask for a trial.

## Follow-ups (outside this EDA)

- **Data layer:** `continuous_returns` on the availability index repeats 1,375 sessions over the 38 roots with
  a zero return (§3 P1). Whoever owns `quant_data/futures` should decide whether `build_continuous` should drop
  a re-published session, and check what `futures_returns` (UP-6) does with it.
- **Shared lever with IDEA-067:** the carry card closed on the same breadth line ($B_{eq}$ 9.05 on 31 of these
  roots). One returns-fit dataset of non-US index and bond futures would serve both.

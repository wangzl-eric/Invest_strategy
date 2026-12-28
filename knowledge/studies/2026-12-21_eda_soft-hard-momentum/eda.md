# EDA — IDEA-106 soft-hard-momentum

*2026-12-21 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) · owner page (Chinese): [2026-12-21_IDEA-106_问卷动能落后减仓_数据探索.html](2026-12-21_IDEA-106_问卷动能落后减仓_数据探索.html) · code: [state.py](state.py), [checks.py](checks.py), [p7_looks.py](p7_looks.py), [run_panels.py](run_panels.py)*

> **Corrected 2026-12-24:** the error of the recorded t counted the overlapping rows as if they were sessions (G238). At the right lag P7-1, P7-2 and P7-3 read t −0.17, 0.33 and 1.64 (recorded −0.26, 0.41 and 1.97); P7-3 has p .050 and BH .227. The recorded tables keep the values as first read.

*Run 2026-12-21 09:30-10:10 SGT by the G206/G208 researcher session, after the owner's spoken go-ahead for the EDA
(09:27 SGT, relayed by the lead, recorded as the data sign-off of `fred/macro/alfred_us/native`, WARN). Order: code
committed (`24b51326`); descriptive checks run (no return read); the three looks recorded once (09:36 SGT, ledger rows
80-82); checks re-run so the two rows that describe returns after the looks fill in; two post-hoc rows. No change to the
plan after any data run.*

## 1. Economic logic

The card: surveys (purchasing managers, households) see a slowdown before the activity data; investors wait for the
activity data; so stocks and credit stay priced on activity while surveys already turn down, and they earn less in the
months after surveys lose momentum against activity.

What the data say, link by link (train and descriptive windows as above):

- **Who / trace: holds, strongly.** The gap $G_t = S_t - H_t$ predicts the change in activity momentum 3 and 6 months
  ahead (t 4.85 and 6.18 at the base cell, positive in all 8 cells; part of that is activity returning to its own
  average, and with its level held fixed the t is 2.92 and 3.30), in first-published data (the coefficient is the
  same as with revised data: 0.36 against 0.35 at 3 months), and beyond activity's own mean reversion (post hoc, with
  $H_t$ as a control). Surveys are public first in 91% of months since 2015.
- **Pressure / returns: refuted for stocks.** In the month after the state is on, SPY earned no less over bills than in
  months it was off (P7-1 slope -0.0005, t -0.17 (recorded -0.26; G238), 246 month ends 2001-06 to 2021-11). The credit sleeve shows a small,
  insignificant gap of the expected sign (P7-2 slope +0.0008, t 0.33; recorded 0.41). Only inside months where SPY's 10-month trend
  still says hold do cut months earn less (P7-3 slope +0.0040, t 1.64, one-sided p 0.050, BH within `macro_regime` 0.227; recorded 1.97, 0.025 and 0.11).
  These are the recorded values; their error used 21 lags on monthly data. With the right lag (G238,
  [re-read](../../../alpha_research/research/framework_audit/2026-12-22_g238_look_lag.md)) the t are -0.17, 0.33 and 1.64
  (P7-3: p 0.050, BH 0.227), so the third is borderline and not a finding.
- **Corrected thesis.** Surveys do carry news about activity that the activity data reveal later. The market does not
  wait for the activity data to price it: the state is unrelated to past stock returns (post hoc, corr -0.01), and the
  stock leg is not paid for the cut on average. Most months in the state are mid-cycle soft patches in which activity
  momentum barely fell (15 of the 21 spells that started by 2021, 109 of their 145 months; the last spell, 2021-05, runs to 2023-05, so 17 of the 145 months fall after 2021; inside the training years the state is on 128 of 247 month ends), not the run-up to a recession.

## 2. Implications: results

<!-- eda-checks:start -->
> **Chain links refuted:** p7_1_stocks (returns).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `surveys_lead_activity` | who | the gap today predicts the change in hard momentum one to six months ahead, beyond hard momentum's own past (surveys see the turn first) | coefficient on G <= 0 at 3 or 6 months, or activity leads: -G predicts S_{t+k}-S_t more strongly than G predicts H_{t+k}-H_t | holds — base cell: t 4.85 at 3 months, 6.18 at 6; 8/8 | base {'k1': {'b': 0.2716, 't': 3.35, 'n': 288}, 'k1_reverse': {'b': -0.0958, 't': -2.17, 'n': 288}, 'k3': {'b': 0.3615, 't': 4.85, 'n': 286}, 'k3_reverse': {'b': -0.0785, 't': -1.39, 'n': 286}, 'k6': {'b': 0.5482, 't': 6.18, 'n': 283}, 'k6_reverse': {'b': -0.0683, 't': -0.58, 'n': 283}}, cells_positive_at_3_and_6 8/8, all_cells {'w12_t0_mich': {'k1': {'b': 0.2716, 't': 3.35, 'n': 288}, 'k1_reverse': {'b': -0.0958, 't': -2.17, 'n': 288}, 'k3': {'b': 0.3615, 't': 4.85, 'n': 286}, 'k3_reverse': {'b': -0.0785, 't': -1.39, 'n': 286}, 'k6': {'b': 0.5482, 't': 6.18, 'n': 283}, 'k6_reverse': {'b': -0.0683, 't': -0.58, 'n': 283}}, 'w12_t0_regional': {'k1': {'b': 0.2646, 't': 3.25, 'n': 288}, 'k1_reverse': {'b': -0.0986, 't': -1.84, 'n': 288}, 'k3': {'b': 0.3265, 't': 5.0, 'n': 286}, 'k3_reverse': {'b': -0.0513, 't': -0.83, 'n': 286}, 'k6': {'b': 0.4778, 't': 5.92, 'n': 283}, 'k6_reverse': {'b': -0.0195, 't': -0.16, 'n': 283}}, 'w12_tm05_mich': {'k1': {'b': 0.2716, 't': 3.35, 'n': 288}, 'k1_reverse': {'b': -0.0958, 't': -2.17, 'n': 288}, 'k3': {'b': 0.3615, 't': 4.85, 'n': 286}, 'k3_reverse': {'b': -0.0785, 't': -1.39, 'n': 286}, 'k6': {'b': 0.5482, 't': 6.18, 'n': 283}, 'k6_reverse': {'b': -0.0683, 't': -0.58, 'n': 283}}, 'w12_tm05_regional': {'k1': {'b': 0.2646, 't': 3.25, 'n': 288}, 'k1_reverse': {'b': -0.0986, 't': -1.84, 'n': 288}, 'k3': {'b': 0.3265, 't': 5.0, 'n': 286}, 'k3_reverse': {'b': -0.0513, 't': -0.83, 'n': 286}, 'k6': {'b': 0.4778, 't': 5.92, 'n': 283}, 'k6_reverse': {'b': -0.0195, 't': -0.16, 'n': 283}}, 'w6_t0_mich': {'k1': {'b': 0.4477, 't': 3.39, 'n': 288}, 'k1_reverse': {'b': -0.0131, 't': -0.36, 'n': 288}, 'k3': {'b': 0.6835, 't': 3.45, 'n': 286}, 'k3_reverse': {'b': 0.074, 't': 1.05, 'n': 286}, 'k6': {'b': 0.8849, 't': 4.31, 'n': 283}, 'k6_reverse': {'b': 0.0392, 't': 0.46, 'n': 283}}, 'w6_t0_regional': {'k1': {'b': 0.4407, 't': 3.38, 'n': 288}, 'k1_reverse': {'b': -0.0125, 't': -0.27, 'n': 288}, 'k3': {'b': 0.617, 't': 3.4, 'n': 286}, 'k3_reverse': {'b': 0.1147, 't': 1.22, 'n': 286}, 'k6': {'b': 0.7891, 't': 4.09, 'n': 283}, 'k6_reverse': {'b': 0.0747, 't': 0.7, 'n': 283}}, 'w6_tm05_mich': {'k1': {'b': 0.4477, 't': 3.39, 'n': 288}, 'k1_reverse': {'b': -0.0131, 't': -0.36, 'n': 288}, 'k3': {'b': 0.6835, 't': 3.45, 'n': 286}, 'k3_reverse': {'b': 0.074, 't': 1.05, 'n': 286}, 'k6': {'b': 0.8849, 't': 4.31, 'n': 283}, 'k6_reverse': {'b': 0.0392, 't': 0.46, 'n': 283}}, 'w6_tm05_regional': {'k1': {'b': 0.4407, 't': 3.38, 'n': 288}, 'k1_reverse': {'b': -0.0125, 't': -0.27, 'n': 288}, 'k3': {'b': 0.617, 't': 3.4, 'n': 286}, 'k3_reverse': {'b': 0.1147, 't': 1.22, 'n': 286}, 'k6': {'b': 0.7891, 't': 4.09, 'n': 283}, 'k6_reverse': {'b': 0.0747, 't': 0.7, 'n': 283}}}, sample month ends 2001-06 to 2025-09 (t+k inside) |
| `lead_in_real_time` | trace | the lead is not an artefact of revisions: built from first-published hard data it stays | the lead with first-published data is under half the revised one, or its sign flips | holds — real-time coefficient at least half the revised one at 3 and 6 months | k1 {'real_time': {'b': 0.2716, 't': 3.35, 'n': 288}, 'revised': {'b': 0.2636, 't': 3.33, 'n': 288}}, k3 {'real_time': {'b': 0.3615, 't': 4.85, 'n': 286}, 'revised': {'b': 0.3497, 't': 4.81, 'n': 286}}, k6 {'real_time': {'b': 0.5482, 't': 6.18, 'n': 283}, 'revised': {'b': 0.5312, 't': 6.03, 'n': 283}}, revised_values hard side read from the vintage of 2025-09-30, same months as the real-time read |
| `release_order` | trace | surveys are public before the same month's activity data | an activity series is out before the surveys in most months | holds — surveys first in 91% of 126 months | months 126, from 2015-02-01, to 2025-08-01, share_surveys_first 0.913, share_regional_first 0.976, share_surveys_first_michigan_at_fred_posting 0, median_days_after_month_start {'UMCSENT': 26.0, 'GACDFNA066MNFRBPHI': 17.0, 'NOCDFNA066MNFRBPHI': 17.0, 'GACDINA066MNFRBNY': 14.0, 'NOCDINA066MNFRBNY': 14.0, 'PAYEMS': 34.0, 'INDPRO': 45.0, 'RSAFS': 45.0, 'HOUST': 47.0, 'DGORDER': 55.0}, michigan_fred_posting_median_days 61 |
| `state_persistence` | pressure | slow repricing needs a state that lasts: the gap opens for several months, not flipping | median spell 1 month: the state is noise | holds — on 53% of months, median spell 3.0 | base {'share_on': 0.527, 'median_spell': 3.0, 'longest_spell': 25, 'spells': 23, 'flips_per_year': 1.85, 'months': 292}, all_cells {'w12_t0_mich': {'share_on': 0.527, 'median_spell': 3.0, 'longest_spell': 25, 'spells': 23, 'flips_per_year': 1.85, 'months': 292}, 'w12_t0_regional': {'share_on': 0.5, 'median_spell': 2.0, 'longest_spell': 35, 'spells': 26, 'flips_per_year': 2.14, 'months': 292}, 'w12_tm05_mich': {'share_on': 0.329, 'median_spell': 2.0, 'longest_spell': 16, 'spells': 21, 'flips_per_year': 1.73, 'months': 292}, 'w12_tm05_regional': {'share_on': 0.346, 'median_spell': 1.0, 'longest_spell': 16, 'spells': 23, 'flips_per_year': 1.89, 'months': 292}, 'w6_t0_mich': {'share_on': 0.503, 'median_spell': 2.5, 'longest_spell': 18, 'spells': 40, 'flips_per_year': 3.25, 'months': 292}, 'w6_t0_regional': {'share_on': 0.493, 'median_spell': 2.0, 'longest_spell': 18, 'spells': 38, 'flips_per_year': 3.08, 'months': 292}, 'w6_tm05_mich': {'share_on': 0.305, 'median_spell': 2.0, 'longest_spell': 16, 'spells': 30, 'flips_per_year': 2.47, 'months': 292}, 'w6_tm05_regional': {'share_on': 0.342, 'median_spell': 2.0, 'longest_spell': 18, 'spells': 32, 'flips_per_year': 2.63, 'months': 292}}, sample month ends 2001-06 to 2025-09 |
| `gap_vs_both_weak` | trace | surveys weak with activity firm is followed by a larger fall in activity than both weak | both weak is followed by the larger fall: plain weak growth is the signal and the gap is noise | holds — soft weak, hard firm: H moves -0.24 in 6 months; both weak: +0.08 | soft_weak_hard_firm {'mean_dH6': -0.242, 'median_dH6': -0.149, 'n': 76}, both_weak {'mean_dH6': 0.085, 'median_dH6': 0.141, 'n': 74}, soft_firm_hard_weak {'mean_dH6': 0.776, 'median_dH6': 0.391, 'n': 48}, both_firm {'mean_dH6': -0.138, 'median_dH6': -0.046, 'n': 88} |
| `p7_1_stocks` (P7) | returns | P7-1: stocks earn less over bills in the month after the state is on | slope <= 0 | **refuted** — slope -0.0005, t -0.26, n 246 (train to 2021-12-31) | slope -0.000475, t -0.262, p_value 0.603, bh_adjusted_p 0.739, n 246, ic_mean 0.00143, ledger_id 80, research_clock 2021-12-31, n_family_specs 7 |
| `p7_2_credit` (P7) | returns | P7-2: the credit sleeve earns less over bills in the month after the state is on | slope <= 0 | holds — slope +0.0008, t 0.41, n 167 (train to 2021-12-31) | slope 0.000756, t 0.406, p_value 0.342, bh_adjusted_p 0.739, n 167, ic_mean 0.0831, ledger_id 81, research_clock 2021-12-31, n_family_specs 8 |
| `p7_3_trend_on` (P7) | failure:old price news | P7-3: the result holds in months where the 10-month price trend still says hold | slope <= 0 | holds — slope +0.0040, t 1.97, n 183 (train to 2021-12-31) | slope 0.00405, t 1.97, p_value 0.0246, bh_adjusted_p 0.111, n 183, ic_mean 0.0855, ledger_id 82, research_clock 2021-12-31, n_family_specs 9 |
| `onset_after_price_fall` | failure:equity_drawdown | surveys do not fall merely because stocks fell: under half of state onsets follow a 10% drawdown | most onsets follow a drawdown: the state repeats an old price move | holds — 8 of 23 onsets follow a 10% drawdown | onsets 23, after_drawdown 8, share 0.348, onset_dates_after_drawdown ['2001-08-31', '2001-11-30', '2003-04-30', '2008-06-30', '2008-10-31', '2010-07-30', '2020-03-31', '2025-03-31'] |
| `state_in_rebounds` | failure:bear_rebound | the cut does not miss most rebounds from a bear market: state on in under half of rebound months | state on in most rebound months | holds — state on in 2 of 11 rebound months | rebound_months_to_2021 11, state_on 2, share_on 0.182, months ['2001-11-30', '2002-10-31', '2002-11-29', '2003-04-30', '2003-05-30', '2008-12-31', '2009-03-31', '2009-04-30', '2009-05-29', '2009-07-31', '2019-01-31'], spy_excess_in_rebound_months {'state_on_mean': 0.0659, 'state_off_mean': 0.0696, 'note': 'described after the three looks; to 2021-12-31 only'} |
| `state_in_inflation` | failure:high_inflation | in inflation surges the state turns on mainly through Michigan (households hit by prices) | the business surveys alone turn the state on as often as with Michigan | holds — on 95% with Michigan, 88% without | inflation_months 40, share_on_with_michigan 0.95, share_on_regional_only 0.875, share_on_all_months_with_michigan 0.527, share_on_all_months_regional_only 0.5, years [2005, 2006, 2007, 2008, 2021, 2022, 2023] |
| `state_in_qe` | failure:qe_expanding | central-bank buying lifts stocks whatever the data say (a description of the state in QE months) | n/a: a description, not a test | undecided — state on in 50% of 94 QE months (description) | qe_months_to_2025_09 94, share_on 0.5, share_on_outside_qe 0.593, spy_excess_next_month_in_qe {'state_on_mean': 0.0119, 'state_off_mean': 0.0092, 'n_on': 45, 'n_off': 47, 'note': 'described after the three looks; month ends to 2021-11, returns to 2021-12-31 only'} |
| `false_alarms` | failure:surveys fall for other reasons | in 2022-2025 surveys were weak and activity steady: in most state months hard momentum did not fall six months later (the false alarm the card expects); no return after 2021 is read | a description of the state and of activity, not of returns | undecided — 25% of 20 state months: no fall in activity 6 months on | state_months_2022_2025_09 26, of_months 45, with_6m_outcome 20, share_no_fall 0.25, mean_dH6 -0.324, for_reference_2001_2021_share_no_fall 0.344, for_reference_2001_2021_mean_dH6 -0.389 |

*Post hoc (added after the plan; not primary evidence):*

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `lead_beyond_mean_reversion` | who | post hoc: the lead survives hard momentum's own level (mean reversion), not only its 3-month change | the coefficient on G loses its sign or most of its size once H_t is a control | holds — the survey's own part predicts activity beyond mean reversion | k3 {'b_G': 0.2398, 't_G': 2.92, 'b_H_level': -0.1901, 't_H_level': -1.31, 'b_S_given_H': 0.2398, 't_S_given_H': 2.92, 'n': 286}, k6 {'b_G': 0.3855, 't_G': 3.3, 'b_H_level': -0.2537, 't_H_level': -1.32, 'b_S_given_H': 0.3855, 't_S_given_H': 3.3, 'n': 283}, why G = S - H contains -H; if H mean-reverts, G predicts a rise in H with no survey information. With H_t as a control the coefficient on G is the survey's own part (= coefficient on S). |
| `state_follows_prices` | pressure | post hoc, after the looks: the survey score moves with stock prices that already moved, so the state is priced when it turns on (reads returns before each month end only, to 2021-12) | the gap is unrelated to past stock returns (|corr| < 0.1) and past returns differ by under 1 point between state and no-state months | **refuted** — past 6-month SPY excess: corr with G -0.009, with S 0.476; state on +4.19%, off +4.06% | past_3m {'corr_S': 0.318, 'corr_H': 0.144, 'corr_G': 0.084, 'mean_past_spy_excess_state_on': 0.0191, 'mean_past_spy_excess_state_off': 0.0228, 'months': 247}, past_6m {'corr_S': 0.476, 'corr_H': 0.346, 'corr_G': -0.009, 'mean_past_spy_excess_state_on': 0.0419, 'mean_past_spy_excess_state_off': 0.0406, 'months': 247}, spells [{'onset': '2001-08-31', 'last_month_on': '2001-08-31', 'months': 1, 'spy_drawdown_at_onset': -0.251, 'H_at_onset': -1.709, 'dH6_after_onset': -0.077, 'spy_excess_6m_before_onset': -0.091}, {'onset': '2001-11-30', 'last_month_on': '2001-11-30', 'months': 1, 'spy_drawdown_at_onset': -0.177, 'H_at_onset': -1.551, 'dH6_after_onset': 0.099, 'spy_excess_6m_before_onset': -0.101}, {'onset': '2003-04-30', 'last_month_on': '2003-04-30', 'months': 1, 'spy_drawdown_at_onset': -0.171, 'H_at_onset': -0.538, 'dH6_after_onset': 0.301, 'spy_excess_6m_before_onset': 0.041}, {'onset': '2004-08-31', 'last_month_on': '2005-03-31', 'months': 8, 'spy_drawdown_at_onset': -0.045, 'H_at_onset': 0.387, 'dH6_after_onset': 0.286, 'spy_excess_6m_before_onset': -0.033}, {'onset': '2005-05-31', 'last_month_on': '2006-02-28', 'months': 10, 'spy_drawdown_at_onset': -0.027, 'H_at_onset': 0.38, 'dH6_after_onset': -0.346, 'spy_excess_6m_before_onset': 0.009}, {'onset': '2006-04-28', 'last_month_on': '2006-04-28', 'months': 1, 'spy_drawdown_at_onset': 0.0, 'H_at_onset': 0.75, 'dH6_after_onset': -0.819, 'spy_excess_6m_before_onset': 0.082}, {'onset': '2006-07-31', 'last_month_on': '2006-10-31', 'months': 4, 'spy_drawdown_at_onset': -0.036, 'H_at_onset': -0.164, 'dH6_after_onset': -0.272, 'spy_excess_6m_before_onset': -0.012}, {'onset': '2007-12-31', 'last_month_on': '2008-03-31', 'months': 4, 'spy_drawdown_at_onset': -0.066, 'H_at_onset': -0.423, 'dH6_after_onset': -0.693, 'spy_excess_6m_before_onset': -0.037}, {'onset': '2008-06-30', 'last_month_on': '2008-08-29', 'months': 3, 'spy_drawdown_at_onset': -0.182, 'H_at_onset': -1.115, 'dH6_after_onset': -1.973, 'spy_excess_6m_before_onset': -0.124}, {'onset': '2008-10-31', 'last_month_on': '2008-10-31', 'months': 1, 'spy_drawdown_at_onset': -0.363, 'H_at_onset': -1.837, 'dH6_after_onset': -1.764, 'spy_excess_6m_before_onset': -0.297}, {'onset': '2010-07-30', 'last_month_on': '2012-07-31', 'months': 25, 'spy_drawdown_at_onset': -0.095, 'H_at_onset': 0.706, 'dH6_after_onset': -0.029, 'spy_excess_6m_before_onset': 0.035}, {'onset': '2012-09-28', 'last_month_on': '2013-05-31', 'months': 9, 'spy_drawdown_at_onset': -0.022, 'H_at_onset': 0.401, 'dH6_after_onset': 0.088, 'spy_excess_6m_before_onset': 0.033}, {'onset': '2013-11-29', 'last_month_on': '2013-12-31', 'months': 2, 'spy_drawdown_at_onset': -0.001, 'H_at_onset': 0.44, 'dH6_after_onset': 0.085, 'spy_excess_6m_before_onset': 0.118}, {'onset': '2014-02-28', 'last_month_on': '2014-02-28', 'months': 1, 'spy_drawdown_at_onset': 0.0, 'H_at_onset': 0.217, 'dH6_after_onset': 0.62, 'spy_excess_6m_before_onset': 0.15}, {'onset': '2014-08-29', 'last_month_on': '2014-10-31', 'months': 3, 'spy_drawdown_at_onset': 0.0, 'H_at_onset': 0.837, 'dH6_after_onset': -0.315, 'spy_excess_6m_before_onset': 0.087}, {'onset': '2015-01-30', 'last_month_on': '2016-06-30', 'months': 18, 'spy_drawdown_at_onset': -0.044, 'H_at_onset': 0.349, 'dH6_after_onset': -0.086, 'spy_excess_6m_before_onset': 0.043}, {'onset': '2017-12-29', 'last_month_on': '2018-04-30', 'months': 5, 'spy_drawdown_at_onset': -0.005, 'H_at_onset': 0.543, 'dH6_after_onset': 0.062, 'spy_excess_6m_before_onset': 0.109}, {'onset': '2018-06-29', 'last_month_on': '2020-01-31', 'months': 20, 'spy_drawdown_at_onset': -0.053, 'H_at_onset': 0.605, 'dH6_after_onset': -0.337, 'spy_excess_6m_before_onset': 0.017}, {'onset': '2020-03-31', 'last_month_on': '2020-04-30', 'months': 2, 'spy_drawdown_at_onset': -0.238, 'H_at_onset': 0.149, 'dH6_after_onset': -1.675, 'spy_excess_6m_before_onset': -0.128}, {'onset': '2021-02-26', 'last_month_on': '2021-02-26', 'months': 1, 'spy_drawdown_at_onset': -0.031, 'H_at_onset': -0.509, 'dH6_after_onset': 1.553, 'spy_excess_6m_before_onset': 0.098}, {'onset': '2021-05-28', 'last_month_on': '2023-05-31', 'months': 25, 'spy_drawdown_at_onset': -0.005, 'H_at_onset': 4.984, 'dH6_after_onset': -4.183, 'spy_excess_6m_before_onset': 0.169}, {'onset': '2023-12-29', 'last_month_on': '2024-01-31', 'months': 2, 'spy_drawdown_at_onset': -0.003, 'H_at_onset': 0.16, 'dH6_after_onset': -0.681, 'spy_excess_6m_before_onset': None}, {'onset': '2025-03-31', 'last_month_on': '2025-09-30', 'months': 7, 'spy_drawdown_at_onset': -0.087, 'H_at_onset': -0.05, 'dH6_after_onset': 0.034, 'spy_excess_6m_before_onset': None}], window month ends 2001-06 to 2021-12 for the return part; spells to 2025-09 without returns after 2021, rule_note post hoc twice: written after the looks, and its first rule (survey score S against activity score H) was replaced after the first output by this one, which tests the state itself, as the implication says |
<!-- eda-checks:end -->

## 3. Standard panels

All in `results/panels.json` (from `run_panels.py`); pictures on the owner page.

- **P1 signal and input audit:** 16 ALFRED series, verification WARN (FAIL 0). Each rule series has a z-score from
  2001-06 (Empire from 2005-07, Dallas from 2008-07). First-published against revised z-scores of the hard series
  correlate 0.96-0.998 (DGORDER lowest; sign differs in 4.5-13% of months); the hard side as a whole 0.993. The
  seasonally adjusted surveys move with the unadjusted ones (12-month change, corr 0.998-1.000) but their revisions are
  8-32% of spread against 0% for the unadjusted ones. Publication days after the start of the reference month (median,
  ALFRED): Empire 14, Philadelphia 17, Michigan 26 (FRED's posting under plan §2d: 61), payrolls 34, industrial
  production 45, retail sales 45, housing starts 47, durable goods 55.
- **P4 events, regimes and change over time:** the state was in force before Lehman (decided 2008-08-29), the 2011
  downgrade, the taper tantrum, the 2015 devaluation, Volmageddon, the start and bottom of Q4 2018, the COVID peak
  (decided 2020-01-31), the first hike of 2022, the LDI crisis, SVB and Liberation Day; it was off before the GFC start
  (2007-10), the GFC bottom, the oil-crash start, the COVID bottom and the 2024 yen unwind. Overlap with proxies at the
  same month end: `high_inflation` corr +0.34 (state on in 95% of the 40 inflation months), `equity_drawdown` -0.10,
  `qe_expanding` -0.09, `curve_inverted` 0.00; `bear_rebound` (state in force, to 2021-12) -0.15, state on in 2 of 11
  rebound months. Share of months in the state by period (base cell): 2001-06-2007 34%, 2008-2013 60%, 2014-2019 64%,
  2020-2021 50%, 2022-2025-09 58%.
- **P8 redundancy:** the state is nearly independent of what we already hold or tested: SPY 10-month trend off corr
  +0.01 (both on 14% of months), VIX/VIX3M at or above 1 in the month corr +0.06 (from 2008), curve inverted 0.00.
  Adding Dallas to the soft side changes almost nothing (corr 0.96, same state in 97-99% of months). Grid cells agree with
  the base cell in 64-93% of months; the threshold does not move the lead regressions (they use $G_t$ itself).

## 4. Failure conditions

From the card, with what the data showed:

- `equity_drawdown` (surveys fall because stocks fell): 8 of 23 onsets came within 3 months of a 10% drawdown; the gap
  is unrelated to the past 6 months of SPY returns (corr -0.01). Not the failure.
- `bear_rebound` (the cut misses rebounds): state on in 2 of 11 rebound months to 2021; SPY's excess return in those
  months 6.6% on and 7.0% off (described after the looks). Not the failure, few cases.
- `high_inflation` (households depressed by prices): the state was on in 95% of inflation months, and 88% without
  Michigan. Business surveys turn it on almost as often: the plan's expectation (mainly through Michigan) is weak; the
  coded line (strictly more with Michigan) reads "holds", the plan's words read closer to "refuted".
- `qe_expanding` (central-bank buying lifts stocks whatever the data say): state on in 50% of 94 QE months; next-month SPY
  excess 1.19% with the state on against 0.92% off (45 and 47 months, to 2021): the cut cost money in QE months.
- false alarms 2022-2025 (not measurable as a proxy): the state was on in 26 of 45 months; in 15 of the 20 with a
  6-month outcome, activity momentum did fall afterwards, by any amount; by the 0.5 or more that the page calls a clear
  fall, in 10. So in activity terms the answer depends on the line taken; their cost in returns is the holdout's to say.
- New, from the data (observed, not tested): the state is mostly on in mid-cycle soft patches (2010-07 to 2012-07,
  2015-01 to 2016-06, 2018-06 to 2020-01) in which activity momentum fell little, if at all, six months later.

## 5. Spec choices

None proposed for the card as written: the return link failed at the base cell. A derived card (section 9) would fix:
SPY only, month-end decisions, state at the base cell, cut only in months where the 10-month trend says hold; compared
with the constant fraction at equal volatility (DX162) and with the 10-month trend alone.

## 6. Prior and power

No pass chance or power number (DX165). Economic judgement: the survey lead over activity is strong and survives real
time, but the market prices surveys without waiting for activity data, so a standalone stock cut has little to earn.

## 7. Predictive looks

Predictive looks: 3

Each reads the training period only, to 2021-12-31 (DX52); base cell; horizon 21 sessions; time series; family
`macro_regime`, tier `novel`. Score +1 state off, -1 state on, at month ends; return over bills (DTB3). The slope is half
the difference between months held and months cut.

| look | question | n | slope | t | p (one-sided) | BH (family) | ledger |
|---|---|---|---|---|---|---|---|
| P7-1 | SPY, month ends 2001-06 to 2021-11 | 246 | -0.00047 | -0.26 | 0.603 | 0.739 | 80 |
| P7-2 | LQD HYG EMB equal weight, 2008-01 to 2021-11 | 167 | +0.00076 | +0.41 | 0.342 | 0.739 | 81 |
| P7-3 | P7-1 in months where SPY's 10-month trend says hold | 183 | +0.00405 | +1.97 | 0.025 | 0.111 | 82 |

Recorded 2026-12-21 09:36 SGT (`p7_looks.json`, signal ledger).

*Correction, 2026-12-24: the table keeps the recorded values. Their error used 21 lags on monthly data; with the right lag
of 1 (G238) the t are -0.17, +0.33 and +1.64, p 0.567, 0.372 and 0.050, BH 0.728, 0.728 and 0.227. The slopes do not
change. The third look is therefore borderline.*

## 8. Conclusion

Recommendation: narrow
Reason: the survey lead over activity holds in real time (links who and trace), but stocks were not paid for the cut
(P7-1 slope -0.0005, t -0.17 with the right error lag) and credit only weakly (t 0.33); the one positive read is inside
months where the 10-month trend still says hold (P7-3 t 1.64, p 0.050, BH 0.227; recorded as 1.97 and 0.11), so the narrower test is the gap as a cut inside uptrends, as a new card in the
same family, not the card's spec as written.
Concluded: 2026-12-21
Lead decision: close (lead, 2026-12-27). Surveys do turn before the economy, but shares had usually fallen already: of
the five times the rule came on before a real slowdown (2021-05, a fall from the post-COVID boom, is not counted), the
US stock fund was already 6.6% to 36.3% below its high in four. Over all months stocks were not paid for the cut (t -0.17). One version is left and is not carried forward: act
only in an uptrend. It was a check written before the data, became an idea only after its result was seen, and reads the
same months; the evidence is weak once the tries are counted (t 1.64, p 0.050, 0.227 after counting). The research
direction (`docs/plans/2026-12-24_research_direction/`) stops new switches for the base book. The idea can come back as
a new card with data nobody has used.

The version not carried forward, in detail (2026-12-27): the recommendation above names the gap as a cut inside
uptrends, and section 9 ranks it first. The one derived card accepted on 2026-12-21 was IDEA-107, which took the
second-ranked split, so the uptrend version was never carded. It was the plan's failure check, written before any
data and counted as one of the three looks (P7-3: the sign the plan asked for, t 1.64, p 0.050, BH 0.227). Making
it the idea came after seeing the result, so a later try would be a new card that counts these looks. It names
nobody who must trade, and the returns not yet read, 2022-01 to 2025-09, are 45 months without a recession.

Earlier decision: narrow, accepted as a derived card only (lead, 2026-12-21). IDEA-106 stops at the EDA and gets no spec as carded. The derived card, IDEA-107, takes the split section 9 found: surveys below their own average and below activity ($S < 0$ and $G < 0$; 5 of 6 large-fall spells against 7 of 15 soft patches). It was chosen after these looks, counts as a new trial in family macro_regime, can only be judged once on 2022 onward and joined the queue then. IDEA-107 was closed on 2026-12-23 without an EDA plan or a data run: it would be one more switch for the base book, resting on 45 months without a recession.

## 9. Failure review

*Written after the looks: first on 2026-12-21, deepened on 2026-12-27 from saved files only (no new look, no run, no stock
or credit return after 2021-12-31). The t values are the corrected ones (G238); the first recorded ones stand beside them.*

The idea holds on the economy and fails on prices: surveys do see the turn before jobs and output, but stocks were not
paid for the cut. The payer was meant to be an investor who holds full risk until jobs and output confirm. Nobody forces
that investor to wait: surveys are free and public. That is our reading; no saved file tests it.

### Where it failed

The returns link, at the stock leg: P7-1 slope -0.00047 (t -0.17; recorded -0.26) against the plan's line "slope > 0",
246 month ends, 2001-06 to 2021-11. Months cut earned about 0.09 points more over 21 sessions than months held. Credit
(P7-2, 167 month ends from 2008) has the expected sign but is a third of a standard error from zero. The links before it
held: the gap leads activity (t 4.85 and 6.18 at 3 and 6 months; 2.92 and 3.30 with activity's own level held fixed), on
data as first published, and surveys were out first in 91% of 126 months.

### Why, in the data

Case by case, the 21 spells of the state that started by 2021 (145 months, of which 17 fall in 2022-23 because the last
spell runs to 2023-05; within 2001-06 to 2021-12 the state is on 128 of 247 month ends), read on activity and on prices
before onset, no return after each onset (that would be a fourth look):

| | spells | months | surveys below their own average at the start |
|---|---|---|---|
| activity momentum fell clearly within six months (by 0.5 or more) | 6 | 36 | 5 of 6 |
| it did not | 15 | 109 | 7 of 15 |

- **Most of the time there was nothing to be warned of.** The 6 spells with a large fall are 2006-04, 2007-12 to 2008-03,
  2008-06 to 2008-08, 2008-10, 2020-03 to 2020-04 and 2021-05 to 2023-05 (post-COVID normalisation, $H$ at onset +4.98).
  In the other 15, activity momentum moved between -0.35 and +1.55 in the next six months. 83 of the 145 months fall in
  eight spells between 2010-07 and 2020-01, none followed by a clear fall; the long ones are 2010-07 to 2012-07
  (25 months, -0.03), 2015-01 to 2016-06 (18 months, -0.09) and 2018-06 to 2020-01 (20 months, -0.34), all bull markets.
- **In 8 of the 15 spells without a fall, surveys were above their own average** ($S > 0$) when the rule came on: the gap
  opened because activity was even stronger, not because surveys fell. That is not a warning.
- **In the real downturns the rule was often late.** The US stock fund was below its high at onset by 0% (2006-04), 6.6%
  (2007-12), 18.2% (2008-06), 36.3% (2008-10) and 23.8% (2020-03); 2021-05 (0.5%) was a fall from the post-COVID boom,
  not a downturn. The state was off when stocks peaked in October 2007, on at the peak of 19 February 2020 as the last
  month of a long soft patch, and off again at the bottom of 23 March (`results/panels.json`, P4). Our reading: only
  2007-12 and the single month of 2006-04 came early enough in a weakening economy to help.
- **Not old price news:** the gap's correlation with SPY's past 6-month excess return is -0.01 and past returns are the
  same in state and no-state months (4.2% and 4.1%). The survey score alone does track past stocks (0.48): by the time
  surveys are weak in their own right, shares have often moved.
- **Central-bank buying:** in those months stocks earned 1.19% in the next month with the state on and 0.92% with it off
  (45 and 47 months, to 2021). A description, no test.
- What tells the cases apart, in the data: 5 of the 6 large-fall spells started with surveys below their own average
  ($S$ from -0.24 to -2.08; the sixth, 2021-05, is the post-COVID base effect with $S$ = +2.69 and $H$ = +4.98), against
  7 of the 15 soft patches. The looks cannot be split further without a new look. The one split pre-declared,
  P7-3 (trend still up), is where the cut paid: 0.81 points per 21 sessions between months held and months cut. Since
  P7-1 over all 246 months is about zero, the 63 months where the trend was already down very likely go the other way (the
  share of state months is nearly the same in the two groups); it is inferred from recorded looks, not measured.
- `/event-study` needs a saved run; an EDA has none (no backtest is allowed before the spec), so no episode chart.

### Scope comparison

Choices the hypothesis fixed, the same month ends and the same yardstick (half the 21-session excess-return difference
between months held and months cut, train to 2021-11; recorded looks only, t as recorded; with the right lag -0.17, +0.33
and +1.64):

| choice | alternative | n | slope | t |
|---|---|---|---|---|
| carrier: SPY (chosen) | all months | 246 | -0.00047 | -0.26 |
| carrier: credit sleeve | LQD HYG EMB equal weight, from 2008 | 167 | +0.00076 | +0.41 |
| when to act: every month (chosen) | only where SPY's 10-month trend says hold | 183 | +0.00405 | +1.97 |
| soft set: with Michigan (chosen) | regional surveys only | links 1-3 only: lead t 5.00 / 5.92 at 3 / 6 months against 4.85 / 6.18 | n/a | n/a |
| action: half (chosen) | none, a hedge | not compared: the comparison with the constant fraction at equal volatility is the spec's test | n/a | n/a |

Two rows sit above the chosen one: credit (t 0.33 on the right lag) and inside uptrends (t 1.64). The third is the
larger: p 0.050, and BH 0.227 after counting the other looks of the family. It was written into the plan as a check
against failure, not as the idea. These are averages of single months, not portfolios: no
portfolio was built, so no comparison at equal volatility is claimed.

### What to add

1. **The gap as a cut inside uptrends** (ranked first). Mechanism: when the trend still says hold, the price has not taken
   in the slowdown the surveys report; when the trend is already down, the trend rule has cut and the survey state adds
   only the rebound risk. Changes: the state acts only in months where SPY's 10-month trend is on; it is compared with the
   trend rule alone and with the constant fraction at equal volatility. Against it: P7-3 is one look, the plan's failure
   test, so it is derived after results; it names nobody who must trade; the only unread returns are 2022-01 to 2025-09,
   45 months without a recession; and 74% of the state's months have the trend up (`results/panels.json`, P8), so it
   would keep most of the soft patches. It was never carded and is not carried forward (lead, 2026-12-27).
2. **Recession-type gaps only** (ranked second). The state needs $S_t < 0$ as well as $G_t < 0$. This became IDEA-107,
   closed on 2026-12-23 without a data run. Correction, 2026-12-27: the 71 months this section named are the full length
   of the eight spells that began with $S > 0$; month by month the condition drops 36 of the 128 months to 2021 and leaves
   92.
3. **Michigan from its own release** (ranked third). Michigan's own release (day 26) beats payrolls; FRED's posting
   (day 61) never does. A second vendor with its own check; the grid's regional-only cell shows the lead without Michigan
   is as strong, so the gain is likely small. Michigan's release archive is not in the lake.

A better idea needs somebody who must cut risk when activity turns, for example lenders bound by loan terms, and more than
three recessions to learn from. Worth keeping: surveys lead activity by three to six months in first-published US data.
It can serve a description of the economy; it says nothing about returns.

### What the saved files cannot answer

- Which spells cost money and which saved it. Returns after each start were left unread on purpose.
- Whether the effect inside uptrends comes from a few months or from many. Only the total is saved.
- Whether anyone really waited for the activity data: there are no flows or positions.
- Whether 2022 to 2025 were false alarms for stocks. In activity terms it depends on the line: activity momentum was lower six
  months later in 15 of the 20 state months that can be checked, and lower by 0.5 or more in 10. No return after 2021 was read.

# EDA — IDEA-104 inflation-state-insurance

*2026-12-19 · G168 · train sandbox to 2021-12-31 (DX136), lake only · plan: [eda_plan.md](eda_plan.md) (pushed 02:59 SGT, before any data run) · page: [2026-12-19_IDEA-104_通胀状态买保险_数据探索.html](2026-12-19_IDEA-104_通胀状态买保险_数据探索.html) · new-market data: [data_validation.md](data_validation.md)*

**Read first.** US, DE, UK and JP were seen in G160, and IDEA-104 was written after those results. Every number in sections 2-6
is description on those markets, not evidence. The evidence is the two P7 looks on unseen markets (section 7), run once each
on 2026-12-19 22:54 SGT after the owner's data sign-off (DX152). Section 9 was written after them and reads the seen markets only.

## 1. Economic logic

- **Who.** Holders of long duration as a hedge (balanced funds, liability-driven investors). In the inflation state their bonds fall with their stocks.
- **Pressure.** Inflation and policy surprises come in runs, so yields reprice in steps.
- **Trace.** The sleeve trends in state 1, not in state 0.
- **Returns.** Insurance switched on only in state 1 should keep the inflation-bear protection and skip the premium in state 0.

**Corrected by the data (description, seen markets).**
- *Who* and *returns* point the expected way in US, DE and UK.
- *Pressure* is mixed: state-1 sell-offs go further (2.49 vs 1.27 pp) but do not last longer (mean 15.9 vs 15.4 months, median 12 vs 15; in the US 14.3 vs 19.3). Part of the size is the higher yield level before 2000. The pre-set rule reads "holds" on the mean.
- *Trace* is mixed: VR12 is higher in state 1 in US and DE, lower in the UK (1.41 vs 1.53).
- `trend_by_state` reads the sleeve's next three months after the vote. The plan declared it descriptive because these markets were already seen; it is not a counted look and not evidence.
- What the state adds over the 12-month vote alone (`D_12_A`, M-118) is only the state-0 premium not paid:
  - 1.0 pp (US), 7.7 pp (DE), 4.9 pp (UK) and 1.8 pp (JP), summed over the whole sample, net of H1-12's own state-0 cost (1.0 pp in the US: months where the state switched midway);
  - H1-12's gain over plain correlates 0.86-0.97 with `D_12_A`'s.
- The open risk is a bond bear in state 0. Of the 9 persistent bears from 1999 on, 5 came with the state off the whole
  time (US 2009-10, 2012-13, 2016-18; DE 2005-07; UK 2012-13). H1 took the full loss there; `D_12_A` cut 0.2-3.2 pp of it.

## 2. Implications: results

<!-- eda-checks:start -->
| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `both_legs_lose` | who | In state 1 a 60/40's bad months are bad on both legs | the shares are within 10 points of each other in 2 of 3 markets with state-1 data | undecided — share of the 60/40's worst 10% of months with the sleeve's excess return also < 0, by the state in force; markets with state-1 data: US, DE, GB | US {'state0': {'months': 25, 'share_bond_down': 0.44}, 'state1': {'months': 46, 'share_bond_down': 0.783}}, DE {'state0': {'months': 32, 'share_bond_down': 0.312}, 'state1': {'months': 39, 'share_bond_down': 0.667}}, GB {'state0': {'months': 10, 'share_bond_down': 0.5}, 'state1': {'months': 61, 'share_bond_down': 0.803}}, JP {'state0': {'months': 20, 'share_bond_down': 0.2}, 'state1': {'months': 0, 'share_bond_down': None}}, within_10_points [], as_expected ['DE'] |
| `bond_bear_persistence` | pressure | Bond sell-offs started in state 1 last longer and go further | state-1 legs no longer than state-0 legs | holds — rising-yield legs of G157's 0.75 pp zigzag, by the state in force in the leg's first month, pooled over US, DE, UK, JP (UK and JP on monthly average yields) | pooled {'state0': {'legs': 21, 'mean_months': 15.4, 'median_months': 15.0, 'mean_rise_pp': 1.27, 'persistent_share': 0.48}, 'state1': {'legs': 42, 'mean_months': 15.9, 'median_months': 12.0, 'mean_rise_pp': 2.49, 'persistent_share': 0.5}}, by_market {'US': {'state0': {'legs': 9, 'mean_months': 19.3}, 'state1': {'legs': 16, 'mean_months': 14.3}}, 'DE': {'state0': {'legs': 3, 'mean_months': 13.3}, 'state1': {'legs': 9, 'mean_months': 24.1}}, 'GB': {'state0': {'legs': 8, 'mean_months': 12.4}, 'state1': {'legs': 17, 'mean_months': 13.0}}, 'JP': {'state0': {'legs': 1, 'mean_months': 10.0}, 'state1': {'legs': 0, 'mean_months': None}}}, legs [{'market': 'US', 'start': '1963-02', 'months': 43, 'rise_pp': 1.62, 'state': 0, 'persistent': True}, {'market': 'US', 'start': '1967-02', 'months': 35, 'rise_pp': 3.49, 'state': 1, 'persistent': True}, {'market': 'US', 'start': '1970-03', 'months': 3, 'rise_pp': 1.05, 'state': 1, 'persistent': False}, {'market': 'US', 'start': '1971-04', 'months': 4, 'rise_pp': 1.35, 'state': 1, 'persistent': False}, {'market': 'US', 'start': '1971-11', 'months': 47, 'rise_pp': 2.59, 'state': 1, 'persistent': True}, {'market': 'US', 'start': '1977-01', 'months': 38, 'rise_pp': 6.12, 'state': 1, 'persistent': True}, {'market': 'US', 'start': '1980-07', 'months': 15, 'rise_pp': 5.72, 'state': 1, 'persistent': True}, {'market': 'US', 'start': '1981-12', 'months': 7, 'rise_pp': 1.69, 'state': 1, 'persistent': False}, {'market': 'US', 'start': '1983-03', 'months': 15, 'rise_pp': 3.73, 'state': 1, 'persistent': True}, {'market': 'US', 'start': '1985-02', 'months': 1, 'rise_pp': 0.81, 'state': 1, 'persistent': False}, {'market': 'US', 'start': '1986-09', 'months': 13, 'rise_pp': 2.69, 'state': 1, 'persistent': True}, {'market': 'US', 'start': '1988-03', 'months': 12, 'rise_pp': 1.18, 'state': 1, 'persistent': False}, {'market': 'US', 'start': '1989-08', 'months': 9, 'rise_pp': 1.19, 'state': 1, 'persistent': False}, {'market': 'US', 'start': '1992-01', 'months': 4, 'rise_pp': 0.84, 'state': 1, 'persistent': False}, {'market': 'US', 'start': '1993-10', 'months': 14, 'rise_pp': 2.6, 'state': 1, 'persistent': True}, {'market': 'US', 'start': '1996-01', 'months': 8, 'rise_pp': 1.38, 'state': 1, 'persistent': False}, {'market': 'US', 'start': '1996-12', 'months': 4, 'rise_pp': 0.84, 'state': 1, 'persistent': False}, {'market': 'US', 'start': '1998-10', 'months': 16, 'rise_pp': 2.07, 'state': 0, 'persistent': True}, {'market': 'US', 'start': '2001-11', 'months': 5, 'rise_pp': 0.98, 'state': 0, 'persistent': False}, {'market': 'US', 'start': '2003-06', 'months': 37, 'rise_pp': 1.85, 'state': 0, 'persistent': True}, {'market': 'US', 'start': '2009-01', 'months': 15, 'rise_pp': 1.77, 'state': 0, 'persistent': True}, {'market': 'US', 'start': '2010-10', 'months': 6, 'rise_pp': 0.95, 'state': 0, 'persistent': False}, {'market': 'US', 'start': '2012-08', 'months': 17, 'rise_pp': 1.46, 'state': 0, 'persistent': True}, {'market': 'US', 'start': '2016-08', 'months': 27, 'rise_pp': 1.66, 'state': 0, 'persistent': True}, {'market': 'US', 'start': '2020-08', 'months': 8, 'rise_pp': 1.18, 'state': 0, 'persistent': False}, {'market': 'DE', 'start': '1963-04', 'months': 40, 'rise_pp': 2.6, 'state': 1, 'persistent': True}, {'market': 'DE', 'start': '1968-09', 'months': 22, 'rise_pp': 2.4, 'state': 1, 'persistent': True}, {'market': 'DE', 'start': '1972-03', 'months': 29, 'rise_pp': 3.5, 'state': 1, 'persistent': True}, {'market': 'DE', 'start': '1978-04', 'months': 24, 'rise_pp': 3.7, 'state': 1, 'persistent': True}, {'market': 'DE', 'start': '1980-09', 'months': 12, 'rise_pp': 2.9, 'state': 1, 'persistent': True}, {'market': 'DE', 'start': '1983-04', 'months': 6, 'rise_pp': 0.9, 'state': 1, 'persistent': False}, {'market': 'DE', 'start': '1986-05', 'months': 53, 'rise_pp': 3.41, 'state': 1, 'persistent': True}, {'market': 'DE', 'start': '1994-02', 'months': 12, 'rise_pp': 1.78, 'state': 1, 'persistent': True}, {'market': 'DE', 'start': '1999-02', 'months': 12, 'rise_pp': 1.84, 'state': 0, 'persistent': True}, {'market': 'DE', 'start': '2005-10', 'months': 21, 'rise_pp': 1.49, 'state': 0, 'persistent': True}, {'market': 'DE', 'start': '2010-10', 'months': 7, 'rise_pp': 1.04, 'state': 0, 'persistent': False}, {'market': 'DE', 'start': '2016-08', 'months': 19, 'rise_pp': 0.81, 'state': 1, 'persistent': False}, {'market': 'GB', 'start': '1963-04', 'months': 41, 'rise_pp': 2.04, 'state': 1, 'persistent': True}, {'market': 'GB', 'start': '1967-05', 'months': 26, 'rise_pp': 2.92, 'state': 1, 'persistent': True}, {'market': 'GB', 'start': '1972-02', 'months': 35, 'rise_pp': 9.29, 'state': 1, 'persistent': True}, {'market': 'GB', 'start': '1975-04', 'months': 8, 'rise_pp': 1.42, 'state': 1, 'persistent': False}, {'market': 'GB', 'start': '1976-03', 'months': 8, 'rise_pp': 3.54, 'state': 1, 'persistent': False}, {'market': 'GB', 'start': '1977-06', 'months': 2, 'rise_pp': 1.01, 'state': 1, 'persistent': False}, {'market': 'GB', 'start': '1977-11', 'months': 16, 'rise_pp': 3.68, 'state': 1, 'persistent': True}, {'market': 'GB', 'start': '1979-05', 'months': 8, 'rise_pp': 3.63, 'state': 1, 'persistent': False}, {'market': 'GB', 'start': '1980-08', 'months': 15, 'rise_pp': 3.26, 'state': 1, 'persistent': True}, {'market': 'GB', 'start': '1982-11', 'months': 3, 'rise_pp': 1.18, 'state': 1, 'persistent': False}, {'market': 'GB', 'start': '1984-04', 'months': 4, 'rise_pp': 1.41, 'state': 1, 'persistent': False}, {'market': 'GB', 'start': '1984-12', 'months': 3, 'rise_pp': 0.76, 'state': 1, 'persistent': False}, {'market': 'GB', 'start': '1986-05', 'months': 7, 'rise_pp': 2.14, 'state': 1, 'persistent': False}, {'market': 'GB', 'start': '1987-06', 'months': 4, 'rise_pp': 1.41, 'state': 1, 'persistent': False}, {'market': 'GB', 'start': '1988-05', 'months': 24, 'rise_pp': 3.54, 'state': 1, 'persistent': True}, {'market': 'GB', 'start': '1994-02', 'months': 8, 'rise_pp': 2.52, 'state': 1, 'persistent': False}, {'market': 'GB', 'start': '1999-02', 'months': 9, 'rise_pp': 1.59, 'state': 1, 'persistent': True}, {'market': 'GB', 'start': '2003-07', 'months': 12, 'rise_pp': 1.09, 'state': 0, 'persistent': False}, {'market': 'GB', 'start': '2006-02', 'months': 17, 'rise_pp': 1.36, 'state': 0, 'persistent': True}, {'market': 'GB', 'start': '2008-04', 'months': 3, 'rise_pp': 0.77, 'state': 0, 'persistent': False}, {'market': 'GB', 'start': '2009-04', 'months': 13, 'rise_pp': 0.85, 'state': 0, 'persistent': False}, {'market': 'GB', 'start': '2010-11', 'months': 4, 'rise_pp': 0.81, 'state': 0, 'persistent': False}, {'market': 'GB', 'start': '2012-08', 'months': 17, 'rise_pp': 1.29, 'state': 0, 'persistent': True}, {'market': 'GB', 'start': '2016-09', 'months': 18, 'rise_pp': 0.86, 'state': 0, 'persistent': False}, {'market': 'GB', 'start': '2020-08', 'months': 15, 'rise_pp': 0.87, 'state': 0, 'persistent': False}, {'market': 'JP', 'start': '2005-07', 'months': 10, 'rise_pp': 0.81, 'state': 0, 'persistent': False}] |
| `trend_by_state` | trace | The sleeve trends in state 1, not in state 0 | VR12 in state 1 <= VR12 in state 0 in 2 of 3 markets | holds — description on markets seen in G160, not a P7 look: VR12 of 12 consecutive months in one state; next-3-month sleeve return after a down vote minus after an up vote | US {'state0': {'months': 303, 'vr12': 0.83, 'next3_after_down_minus_up_pct': -0.23, 'months_L_down': 95}, 'state1': {'months': 404, 'vr12': 1.39, 'next3_after_down_minus_up_pct': -1.25, 'months_L_down': 226}}, DE {'state0': {'months': 265, 'vr12': 1.52, 'next3_after_down_minus_up_pct': 0.24, 'months_L_down': 86}, 'state1': {'months': 440, 'vr12': 2.47, 'next3_after_down_minus_up_pct': -1.34, 'months_L_down': 163}}, GB {'state0': {'months': 189, 'vr12': 1.53, 'next3_after_down_minus_up_pct': 0.4, 'months_L_down': 57}, 'state1': {'months': 516, 'vr12': 1.41, 'next3_after_down_minus_up_pct': -0.16, 'months_L_down': 235}}, JP {'state0': {'months': 195, 'vr12': 0.52, 'next3_after_down_minus_up_pct': -0.02, 'months_L_down': 49}, 'state1': {'months': 1, 'vr12': None, 'next3_after_down_minus_up_pct': None, 'months_L_down': 1}}, vr_state1_not_above_state0 ['GB'], as_expected ['US', 'DE', 'GB'] |
| `book_by_state` | returns | Insurance in state 1 pays, and in state 0 it only costs | H1's state-1 gain <= 0 in 2 of 3 markets with state-1 data | holds — 60/40 net of costs; gain = book minus plain, summed over the months in each state (percent of the 60/40, simple sum); US Calmar from the daily books | US {'monthly': {'plain': {'ann': 0.0462, 'max_dd': -0.4024, 'calmar': 0.115, 'sharpe': 0.507}, 'h1_12_A': {'ann': 0.0486, 'max_dd': -0.3571, 'calmar': 0.136, 'sharpe': 0.552}, 'h1_2v_A': {'ann': 0.048, 'max_dd': -0.3571, 'calmar': 0.134, 'sharpe': 0.552}, 'd12_A': {'ann': 0.0483, 'max_dd': -0.3571, 'calmar': 0.135, 'sharpe': 0.549}, 'both_A': {'ann': 0.0452, 'max_dd': -0.3571, 'calmar': 0.127, 'sharpe': 0.523}, 'h1_12_B': {'ann': 0.0504, 'max_dd': -0.329, 'calmar': 0.153, 'sharpe': 0.577}, 'h1_2v_B': {'ann': 0.0528, 'max_dd': -0.3275, 'calmar': 0.161, 'sharpe': 0.603}}, 'daily': {'plain': {'calmar': 0.112, 'max_dd': -0.4106}, 'h1_12_A': {'calmar': 0.131, 'max_dd': -0.3698}, 'h1_2v_A': {'calmar': 0.13, 'max_dd': -0.3698}, 'd12_A': {'calmar': 0.131, 'max_dd': -0.3698}, 'both_A': {'calmar': 0.121, 'max_dd': -0.3726}}, 'gain_by_state_pct': {'h1_12_A': {'state0': -1.0, 'state1': 13.6}, 'h1_2v_A': {'state0': -1.7, 'state1': 9.9}, 'd12_A': {'state0': -2.0, 'state1': 13.1}, 'both_A': {'state0': -17.0, 'state1': 9.5}, 'h1_12_B': {'state0': -2.1, 'state1': 24.5}, 'h1_2v_B': {'state0': -1.7, 'state1': 37.1}}}, DE {'monthly': {'plain': {'ann': 0.0123, 'max_dd': -0.5321, 'calmar': 0.023, 'sharpe': 0.179}, 'h1_12_A': {'ann': 0.0145, 'max_dd': -0.4983, 'calmar': 0.029, 'sharpe': 0.204}, 'h1_2v_A': {'ann': 0.013, 'max_dd': -0.4983, 'calmar': 0.026, 'sharpe': 0.189}, 'd12_A': {'ann': 0.0131, 'max_dd': -0.5021, 'calmar': 0.026, 'sharpe': 0.189}, 'both_A': {'ann': 0.0113, 'max_dd': -0.508, 'calmar': 0.022, 'sharpe': 0.17}, 'h1_12_B': {'ann': 0.016, 'max_dd': -0.4983, 'calmar': 0.032, 'sharpe': 0.222}, 'h1_2v_B': {'ann': 0.0156, 'max_dd': -0.4983, 'calmar': 0.031, 'sharpe': 0.217}}, 'gain_by_state_pct': {'h1_12_A': {'state0': -0.0, 'state1': 11.2}, 'h1_2v_A': {'state0': -0.0, 'state1': 2.6}, 'd12_A': {'state0': -7.7, 'state1': 11.2}, 'both_A': {'state0': -10.0, 'state1': 2.6}, 'h1_12_B': {'state0': -0.1, 'state1': 19.7}, 'h1_2v_B': {'state0': -0.1, 'state1': 17.3}}}, GB {'monthly': {'plain': {'ann': 0.0032, 'max_dd': -0.667, 'calmar': 0.005, 'sharpe': 0.082}, 'h1_12_A': {'ann': 0.0041, 'max_dd': -0.599, 'calmar': 0.007, 'sharpe': 0.09}, 'h1_2v_A': {'ann': 0.0031, 'max_dd': -0.5902, 'calmar': 0.005, 'sharpe': 0.079}, 'd12_A': {'ann': 0.0032, 'max_dd': -0.599, 'calmar': 0.005, 'sharpe': 0.081}, 'both_A': {'ann': 0.0012, 'max_dd': -0.5902, 'calmar': 0.002, 'sharpe': 0.059}, 'h1_12_B': {'ann': 0.0041, 'max_dd': -0.5259, 'calmar': 0.008, 'sharpe': 0.09}, 'h1_2v_B': {'ann': 0.0027, 'max_dd': -0.5469, 'calmar': 0.005, 'sharpe': 0.075}}, 'gain_by_state_pct': {'h1_12_A': {'state0': -0.0, 'state1': 1.6}, 'h1_2v_A': {'state0': -0.1, 'state1': -5.4}, 'd12_A': {'state0': -4.9, 'state1': 1.6}, 'both_A': {'state0': -11.4, 'state1': -5.3}, 'h1_12_B': {'state0': -0.1, 'state1': -0.8}, 'h1_2v_B': {'state0': -0.1, 'state1': -9.5}}}, JP {'monthly': {'plain': {'ann': 0.0244, 'max_dd': -0.3843, 'calmar': 0.064, 'sharpe': 0.299}, 'h1_12_A': {'ann': 0.0237, 'max_dd': -0.3843, 'calmar': 0.062, 'sharpe': 0.291}, 'h1_2v_A': {'ann': 0.0237, 'max_dd': -0.3843, 'calmar': 0.062, 'sharpe': 0.291}, 'd12_A': {'ann': 0.0225, 'max_dd': -0.3838, 'calmar': 0.059, 'sharpe': 0.279}, 'both_A': {'ann': 0.0199, 'max_dd': -0.4012, 'calmar': 0.05, 'sharpe': 0.251}, 'h1_12_B': {'ann': 0.0239, 'max_dd': -0.3843, 'calmar': 0.062, 'sharpe': 0.293}, 'h1_2v_B': {'ann': 0.0237, 'max_dd': -0.3843, 'calmar': 0.062, 'sharpe': 0.291}}, 'gain_by_state_pct': {'h1_12_A': {'state0': -0.0, 'state1': 0.4}, 'h1_2v_A': {'state0': -0.0, 'state1': 0.4}, 'd12_A': {'state0': -1.8, 'state1': 0.4}, 'both_A': {'state0': -5.9, 'state1': 0.4}, 'h1_12_B': {'state0': -0.0, 'state1': 0.7}, 'h1_2v_B': {'state0': -0.0, 'state1': 0.4}}}, state1_gain_not_positive [], as_expected ['US', 'DE', 'GB'] |
| `vote_choice_state1` | returns | Inside state 1, the 12-month vote alone is enough | H1-2v better in 2 of 3 markets | holds — rule A, net; switches a year over the whole sample (in state 0 H1 holds the sleeve) | US {'h1_12_A': {'state1_gain_pct': 13.6, 'switches_a_year': 2.2}, 'h1_2v_A': {'state1_gain_pct': 9.9, 'switches_a_year': 6.0}}, DE {'h1_12_A': {'state1_gain_pct': 11.2, 'switches_a_year': 0.5}, 'h1_2v_A': {'state1_gain_pct': 2.6, 'switches_a_year': 1.6}}, GB {'h1_12_A': {'state1_gain_pct': 1.6, 'switches_a_year': 1.1}, 'h1_2v_A': {'state1_gain_pct': -5.4, 'switches_a_year': 2.5}}, JP {'h1_12_A': {'state1_gain_pct': 0.4, 'switches_a_year': 0.1}, 'h1_2v_A': {'state1_gain_pct': 0.4, 'switches_a_year': 0.1}}, h1_2v_better [] |
| `switch_lag` | failure:stock_bond_corr_positive | The state turns on before most of a bear's loss | two thirds or more of the loss before the switch in most bears | holds — persistent bond bears (G157's rule: >= 9 months and >= 1.25 pp); share of the sleeve's summed log loss over the bear taken before the first month with the state on; a share > 1 means gains after | bears [{'market': 'US', 'bear': '1963-02..1966-08', 'months': 43, 'sleeve_loss_pct': -10.1, 'state_on_from': '1963-07', 'share_before_switch': 0.07}, {'market': 'US', 'bear': '1967-02..1969-12', 'months': 35, 'sleeve_loss_pct': -24.1, 'state_on_from': '1967-02', 'share_before_switch': -0.0}, {'market': 'US', 'bear': '1971-11..1975-09', 'months': 47, 'sleeve_loss_pct': -15.4, 'state_on_from': '1971-11', 'share_before_switch': -0.0}, {'market': 'US', 'bear': '1977-01..1980-02', 'months': 38, 'sleeve_loss_pct': -35.9, 'state_on_from': '1977-01', 'share_before_switch': -0.0}, {'market': 'US', 'bear': '1980-07..1981-09', 'months': 15, 'sleeve_loss_pct': -34.4, 'state_on_from': '1980-07', 'share_before_switch': -0.0}, {'market': 'US', 'bear': '1983-03..1984-05', 'months': 15, 'sleeve_loss_pct': -18.1, 'state_on_from': '1983-03', 'share_before_switch': -0.0}, {'market': 'US', 'bear': '1986-09..1987-09', 'months': 13, 'sleeve_loss_pct': -16.1, 'state_on_from': '1986-09', 'share_before_switch': -0.0}, {'market': 'US', 'bear': '1993-10..1994-11', 'months': 14, 'sleeve_loss_pct': -15.5, 'state_on_from': '1993-10', 'share_before_switch': -0.0}, {'market': 'US', 'bear': '1998-10..2000-01', 'months': 16, 'sleeve_loss_pct': -16.4, 'state_on_from': '1999-10', 'share_before_switch': 0.67}, {'market': 'US', 'bear': '2003-06..2006-06', 'months': 37, 'sleeve_loss_pct': -9.6, 'state_on_from': '2005-11', 'share_before_switch': 0.53}, {'market': 'US', 'bear': '2009-01..2010-03', 'months': 15, 'sleeve_loss_pct': -10.8, 'state_on_from': None, 'share_before_switch': 1.0}, {'market': 'US', 'bear': '2012-08..2013-12', 'months': 17, 'sleeve_loss_pct': -11.2, 'state_on_from': None, 'share_before_switch': 1.0}, {'market': 'US', 'bear': '2016-08..2018-10', 'months': 27, 'sleeve_loss_pct': -12.6, 'state_on_from': None, 'share_before_switch': 1.0}, {'market': 'DE', 'bear': '1963-04..1966-07', 'months': 40, 'sleeve_loss_pct': -11.8, 'state_on_from': '1963-04', 'share_before_switch': -0.0}, {'market': 'DE', 'bear': '1968-09..1970-06', 'months': 22, 'sleeve_loss_pct': -15.7, 'state_on_from': '1968-09', 'share_before_switch': -0.0}, {'market': 'DE', 'bear': '1972-03..1974-07', 'months': 29, 'sleeve_loss_pct': -24.2, 'state_on_from': '1972-03', 'share_before_switch': -0.0}, {'market': 'DE', 'bear': '1978-04..1980-03', 'months': 24, 'sleeve_loss_pct': -23.7, 'state_on_from': '1978-04', 'share_before_switch': -0.0}, {'market': 'DE', 'bear': '1980-09..1981-08', 'months': 12, 'sleeve_loss_pct': -20.9, 'state_on_from': '1980-09', 'share_before_switch': -0.0}, {'market': 'DE', 'bear': '1986-05..1990-09', 'months': 53, 'sleeve_loss_pct': -19.4, 'state_on_from': '1986-05', 'share_before_switch': -0.0}, {'market': 'DE', 'bear': '1994-02..1995-01', 'months': 12, 'sleeve_loss_pct': -11.6, 'state_on_from': '1994-02', 'share_before_switch': -0.0}, {'market': 'DE', 'bear': '1999-02..2000-01', 'months': 12, 'sleeve_loss_pct': -13.4, 'state_on_from': '1999-10', 'share_before_switch': 0.75}, {'market': 'DE', 'bear': '2005-10..2007-06', 'months': 21, 'sleeve_loss_pct': -11.5, 'state_on_from': None, 'share_before_switch': 1.0}, {'market': 'GB', 'bear': '1963-04..1966-08', 'months': 41, 'sleeve_loss_pct': -12.5, 'state_on_from': '1963-04', 'share_before_switch': -0.0}, {'market': 'GB', 'bear': '1967-05..1969-06', 'months': 26, 'sleeve_loss_pct': -19.3, 'state_on_from': '1967-05', 'share_before_switch': -0.0}, {'market': 'GB', 'bear': '1972-02..1974-12', 'months': 35, 'sleeve_loss_pct': -53.3, 'state_on_from': '1972-02', 'share_before_switch': -0.0}, {'market': 'GB', 'bear': '1977-11..1979-02', 'months': 16, 'sleeve_loss_pct': -17.1, 'state_on_from': '1977-11', 'share_before_switch': -0.0}, {'market': 'GB', 'bear': '1980-08..1981-10', 'months': 15, 'sleeve_loss_pct': -16.8, 'state_on_from': '1980-08', 'share_before_switch': -0.0}, {'market': 'GB', 'bear': '1988-05..1990-04', 'months': 24, 'sleeve_loss_pct': -27.6, 'state_on_from': '1988-05', 'share_before_switch': -0.0}, {'market': 'GB', 'bear': '1999-02..1999-10', 'months': 9, 'sleeve_loss_pct': -12.9, 'state_on_from': '1999-02', 'share_before_switch': -0.0}, {'market': 'GB', 'bear': '2006-02..2007-06', 'months': 17, 'sleeve_loss_pct': -11.5, 'state_on_from': '2006-03', 'share_before_switch': 0.06}, {'market': 'GB', 'bear': '2012-08..2013-12', 'months': 17, 'sleeve_loss_pct': -9.6, 'state_on_from': None, 'share_before_switch': 1.0}], mean_share_clipped 0.23, bears_two_thirds_late 7, n 31 |
| `whipsaw_state1` | failure:rates_falling | The cost of insurance in state-1 bull years | over 1% a year | undecided — H1-12 A minus plain in state-1 months whose yield is below its level 12 months before; cost in percent of the 60/40 a year (positive = cost) | US {'months': 168, 'cost_pct_a_year': 0.43}, DE {'months': 242, 'cost_pct_a_year': 0.33}, GB {'months': 265, 'cost_pct_a_year': 0.92}, JP {'months': 0, 'cost_pct_a_year': None}, over_1pct [] |
| `crash_while_flat` | failure:equity_drawdown | An equity crash while the sleeve is flat in state 1 | H1 loses more than 2% of the 60/40 summed over those months | holds — worst 5% equity months of each market that fall in state 1; H1-12 A minus plain summed; 'flat_in' = months whose position at month end was 0 | US {'crash_months_in_state1': 15, 'flat_in': ['1969-06', '1970-01', '1970-04', '1973-11', '1974-07', '1974-08', '1974-09', '1978-10', '1979-10', '1980-03', '1987-10', '1987-11', '1990-08'], 'h1_minus_plain_pct': 6.62}, DE {'crash_months_in_state1': 16, 'flat_in': ['1970-05', '1973-05', '1973-07', '1973-12', '1987-10', '1987-11', '1991-01'], 'h1_minus_plain_pct': 1.96}, GB {'crash_months_in_state1': 29, 'flat_in': ['1966-08', '1969-06', '1973-02', '1973-12', '1974-03', '1974-06', '1974-07', '1974-08', '1974-09', '1974-11', '1974-12', '1976-10', '1979-11', '1981-09', '1981-10', '1987-10', '1987-11', '1989-10', '1990-08', '2001-09', '2002-06', '2002-07'], 'h1_minus_plain_pct': 15.05}, JP {'crash_months_in_state1': 0, 'flat_in': [], 'h1_minus_plain_pct': 0.0}, over_2pct [] |
| `short_bears_missed` | failure:rates_rising | Short bears pass before the 12-month vote turns | none avoided in any short sell-off | holds — rising-yield legs below G157's persistent-bear bar; share of the 60/40's bond-side loss in the leg that H1-12 A avoided (book minus plain over the leg) | legs [{'market': 'US', 'leg': '1970-02..1970-05', 'months': 3, 'state1_months': 3, 'bond_side_loss_pct': -2.83, 'avoided_share': 1.0}, {'market': 'US', 'leg': '1971-03..1971-07', 'months': 4, 'state1_months': 4, 'bond_side_loss_pct': -3.64, 'avoided_share': 0.0}, {'market': 'US', 'leg': '1981-11..1982-06', 'months': 7, 'state1_months': 7, 'bond_side_loss_pct': -2.57, 'avoided_share': 1.08}, {'market': 'US', 'leg': '1985-01..1985-02', 'months': 1, 'state1_months': 1, 'bond_side_loss_pct': -1.62, 'avoided_share': 0.0}, {'market': 'US', 'leg': '1988-02..1989-02', 'months': 12, 'state1_months': 12, 'bond_side_loss_pct': -2.34, 'avoided_share': 0.95}, {'market': 'US', 'leg': '1989-07..1990-04', 'months': 9, 'state1_months': 9, 'bond_side_loss_pct': -3.13, 'avoided_share': 0.0}, {'market': 'US', 'leg': '1991-12..1992-04', 'months': 4, 'state1_months': 4, 'bond_side_loss_pct': -2.09, 'avoided_share': 0.0}, {'market': 'US', 'leg': '1995-12..1996-08', 'months': 8, 'state1_months': 8, 'bond_side_loss_pct': -3.77, 'avoided_share': -0.17}, {'market': 'US', 'leg': '1996-11..1997-03', 'months': 4, 'state1_months': 4, 'bond_side_loss_pct': -2.33, 'avoided_share': 0.84}, {'market': 'US', 'leg': '2001-10..2002-03', 'months': 5, 'state1_months': 0, 'bond_side_loss_pct': -3.05, 'avoided_share': 0.0}, {'market': 'US', 'leg': '2010-09..2011-03', 'months': 6, 'state1_months': 0, 'bond_side_loss_pct': -2.73, 'avoided_share': 0.0}, {'market': 'US', 'leg': '2020-07..2021-03', 'months': 8, 'state1_months': 0, 'bond_side_loss_pct': -4.27, 'avoided_share': 0.0}, {'market': 'DE', 'leg': '1983-03..1983-09', 'months': 6, 'state1_months': 6, 'bond_side_loss_pct': -1.95, 'avoided_share': 0.0}, {'market': 'DE', 'leg': '2010-09..2011-04', 'months': 7, 'state1_months': 0, 'bond_side_loss_pct': -3.21, 'avoided_share': 0.0}, {'market': 'DE', 'leg': '2016-07..2018-02', 'months': 19, 'state1_months': 19, 'bond_side_loss_pct': -2.88, 'avoided_share': 0.09}, {'market': 'GB', 'leg': '1975-03..1975-11', 'months': 8, 'state1_months': 8, 'bond_side_loss_pct': -2.5, 'avoided_share': -0.0}, {'market': 'GB', 'leg': '1976-02..1976-10', 'months': 8, 'state1_months': 8, 'bond_side_loss_pct': -6.95, 'avoided_share': 0.61}, {'market': 'GB', 'leg': '1977-05..1977-07', 'months': 2, 'state1_months': 2, 'bond_side_loss_pct': -2.01, 'avoided_share': 0.0}, {'market': 'GB', 'leg': '1979-04..1979-12', 'months': 8, 'state1_months': 8, 'bond_side_loss_pct': -8.35, 'avoided_share': 0.74}, {'market': 'GB', 'leg': '1982-10..1983-01', 'months': 3, 'state1_months': 3, 'bond_side_loss_pct': -2.67, 'avoided_share': 0.0}, {'market': 'GB', 'leg': '1984-03..1984-07', 'months': 4, 'state1_months': 4, 'bond_side_loss_pct': -3.03, 'avoided_share': 0.0}, {'market': 'GB', 'leg': '1984-11..1985-02', 'months': 3, 'state1_months': 3, 'bond_side_loss_pct': -1.71, 'avoided_share': 0.0}, {'market': 'GB', 'leg': '1986-04..1986-11', 'months': 7, 'state1_months': 7, 'bond_side_loss_pct': -5.52, 'avoided_share': 0.0}, {'market': 'GB', 'leg': '1987-05..1987-09', 'months': 4, 'state1_months': 4, 'bond_side_loss_pct': -3.64, 'avoided_share': 0.09}, {'market': 'GB', 'leg': '1994-01..1994-09', 'months': 8, 'state1_months': 8, 'bond_side_loss_pct': -6.36, 'avoided_share': 0.02}, {'market': 'GB', 'leg': '2003-06..2004-06', 'months': 12, 'state1_months': 0, 'bond_side_loss_pct': -3.16, 'avoided_share': 0.0}, {'market': 'GB', 'leg': '2008-03..2008-06', 'months': 3, 'state1_months': 0, 'bond_side_loss_pct': -2.54, 'avoided_share': 0.0}, {'market': 'GB', 'leg': '2009-03..2010-04', 'months': 13, 'state1_months': 0, 'bond_side_loss_pct': -1.62, 'avoided_share': 0.0}, {'market': 'GB', 'leg': '2010-10..2011-02', 'months': 4, 'state1_months': 0, 'bond_side_loss_pct': -2.38, 'avoided_share': 0.0}, {'market': 'GB', 'leg': '2016-08..2018-02', 'months': 18, 'state1_months': 8, 'bond_side_loss_pct': -2.78, 'avoided_share': 0.01}, {'market': 'GB', 'leg': '2020-07..2021-10', 'months': 15, 'state1_months': 0, 'bond_side_loss_pct': -3.16, 'avoided_share': 0.0}, {'market': 'JP', 'leg': '2005-06..2006-04', 'months': 10, 'state1_months': 0, 'bond_side_loss_pct': -2.56, 'avoided_share': 0.0}], n 32, any_avoided 10, median_share 0 |
<!-- eda-checks:end -->

## 3. Standard panels

- **P1 signal and input audit** (`results/panels.json`, page table 12):
  - G160's returns reproduce to 8 decimals in all four markets.
  - Share of time in state 1: US 57%, DE 62%, UK 73%, JP 0.5% (2005-21).
  - State switches: 18, 11, 21, 2.
  - New markets: levels only, in `data_validation.md` (page table 15).
- **P4 events, regimes and change over time** (page table 13):
  - US mean rho by decade: 1970s +0.25, 1980s +0.37, 1990s +0.32, 2000s −0.23, 2010s −0.42.
  - In US windows 1973-74, 1977-81, 1987 and 1994 the state was on all the time; H1-12 equals `D_12_A` there.
  - In 2008 and 2020-03, H1-12 equals plain.
  - In 2000-02, H1-12 lost −22.5% vs plain −21.1%, `D_12_A` −23.2%, both votes −25.8%.
- **P8 redundancy** (page table 14): correlation of H1-12's monthly gain over plain with:

  | | US | DE | UK |
  |---|---|---|---|
  | `D_12_A`'s gain | 0.92 | 0.86 | 0.97 |
  | M-110's gain (both votes always) | 0.78 | 0.76 | 0.80 |
  | equity excess return | −0.16 | −0.12 | −0.38 |

  H1-12 is close to `D_12_A`; it differs only in state 0.

## 4. Failure conditions

- `stock_bond_corr_positive` (`switch_lag`):
  - On average 23% of a persistent bear's loss came before the state switched on (31 bears).
  - But 5 of the 9 bears from 1999 on never switched it on. This is the condition the 2022+ run must watch (card, "The 2022 caveat").
- `rates_falling` (`whipsaw_state1`): cost in state-1 months with falling yields is 0.43% (US), 0.33% (DE) and 0.92% (UK) a year. The UK is between the plan's lines of 0.5% and 1%: undecided.
- `equity_drawdown` (`crash_while_flat`): in the worst 5% equity months that fall in state 1, H1-12 gained +6.6, +2.0 and +15.1 pp. Bonds fell too in those crashes.
- `rates_rising` (`short_bears_missed`): some of the loss was avoided in 10 of 32 short sell-offs; the median avoided is 0. A cost, as carded.

## 5. Spec choices

No spec follows (section 8). What the seen markets say, for the record:
- the 12-month vote alone did better in state 1 than two votes in all three markets: +13.6 vs +9.9 pp (US), +11.2 vs +2.6 (DE), +1.6 vs −5.4 (UK);
- with fewer than half the switches.

## 6. Prior and power

No spec, so no spec prior. The power of P7-1, worked out after the run from its recorded standard error (0.219 pp per vote; normal approximation):

| true slope | size, pp per vote over 3 months | chance of t ≥ 1.65 |
|---|---|---|
| as large as on US, DE, UK (same code) | 0.38 | 54% |
| half of that | 0.19 | 22% |
| the size found | 0.23 | 27% |
| zero | 0.00 | 5% |

- With no effect at all, t still passes 1.0 (the plan's close line) 16% of the time.
- For an even chance of t ≥ 1.65 at the size found, the looks would need 2.6 times the data.

## 7. Predictive looks

Predictive looks: 2

Both ran once through `run_look` on Canada, Australia, France and Sweden, pooled, train data to 2021-12-31, horizon 3 months,
family `ts_momentum`, tier `novel`. AU 1969-11 and FR 1982-03 count as missing (owner, DX152). The Netherlands and
Switzerland dropped out by the plan's rule, so four markets, not six.

| look | question | slope, pp per vote | t | one-sided p | BH p | mean rank IC | market-months | ledger |
|---|---|---|---|---|---|---|---|---|
| P7-1 | state 1: does the 12-month trend sign predict the next 3 months? | +0.225 | 1.03 | 0.15 | 0.26 | +0.036 | 1,499 | 77 |
| P7-2 | state 0: the same | −0.179 | −0.87 | 0.81 | 0.93 | −0.059 | 762 | 78 |

- Both signs are as the card says. Neither is distinguishable from zero.
- The two slopes differ by 0.40 pp, t about 1.34 if the looks are independent. This is arithmetic on the two recorded rows, not a third look.

## 8. Conclusion

Recommendation: narrow
Reason: the plan's fixed rule (§5) gives narrow for 1.0 ≤ t < 1.65, and P7-1 has t 1.03, only 0.03 above the close line, with P7-2 weaker than P7-1; so no spec. The failure review (section 9) adds that on the seen markets the state-1 effect appears only before 1982, so I would not spend another trial on this card as written.
Concluded: 2026-12-19
Lead decision: close (lead, 2026-12-27). The effect is weak on four markets not seen before (P7-1 t 1.03, where a spec
needs 1.65); on the markets where the idea was found it shows only before 1982, in the US and Germany, a split year
chosen after the results. The plan's own rule (§5) gave narrow; the close is the lead's ranking on top of it. The
failure review is section 9.

Earlier decision: narrow (lead, 2026-12-19)

- No spec and no further trial on IDEA-104; the card stays, with the result on it.
- The state-rule line of the duration insurance stops here: in the lead's reading G160 (fixed rule), G165 (ML filter) and G168 (this card) each added nothing over the 12-month vote alone. That vote stays the descriptive baseline, with no spec.
- The rising-policy-rate or inflation state (section 9) gets no card of its own now. It is an untested lead on IDEA-104, with a pointer on IDEA-099; both need the start of the state fixed before any data.
- The two failure conditions found here are on the card, marked as added after the looks.

## 9. Failure review

*Written after the looks: first on 2026-12-19, deepened on 2026-12-27 from saved files only (no new look, no run, nothing
after 2021-12-31). The cases are US, DE and UK only (JP has no state-1 months in this construction). The four look markets
enter only through their two recorded rows; cutting them again would be another look. Sandbox, description,
`failure_review.py`, `results/failure_review.json`; page tables 17-21.*

The payer was meant to be an investor who keeps long bonds as a hedge after the hedge has stopped working, and who sells
late. The switch did not find those moments: it measures whether stocks and bonds move together, not whether yields are
rising.

### Where it failed

The *returns* link. In state 1 the 12-month vote should predict the sleeve.

- **On four markets not seen before** (CA, AU, FR, SE, to 2021): +0.225 pp per vote over three months, t 1.03, 1,499
  market-months, against the 1.65 a spec needs (`p7_looks.json`, P7-1). That is 59% of the +0.383 (t 1.88) that the same
  code gives on US, DE and UK.
- **With the state off:** -0.179, t -0.87 (P7-2), the expected contrast, also inside the noise. The two slopes differ by
  0.40 pp, t about 1.34 if independent.
- **What held:** in the worst tenth of a 60/40's months, bonds fell too in 78% (US), 67% (DE) and 80% (UK) of the months
  with the state on, against 44%, 31% and 50% with it off. The state does say when bonds stop hedging
  (`eda_results.json`, `both_legs_lose`).
- **What did not hold cleanly:** more trend in bonds in this state. The UK variance ratio is lower with the state on
  (1.41) than off (1.53).

### Why, in the data

- **The state is on in decades of falling yields too.** In months with the state on, the yield was lower than a year
  before in 168 of 404 (US), 242 of 440 (DE) and 265 of 516 (UK). In the US the state was on in every month of the
  1980s and in 88% of the 1990s, decades in which yields came down (`eda_results.json`, `trend_by_state` and
  `whipsaw_state1`; `results/panels.json`, P4).
- **The effect may only stand for the decades of rising yields.** State-1 slope, pp per vote (t), split where yields
  peaked:

  | | to 1981-12 | from 1982 |
  |---|---|---|
  | US, DE, UK pooled | +0.51 (1.81) | −0.09 (−0.35) |
  | US | +0.73 (1.87) | −0.25 (−0.57) |
  | DE | +0.89 (2.53) | +0.07 (0.25) |
  | UK | −0.04 (−0.07) | −0.04 (−0.13) |

  The split year was chosen after the results, and the two eras differ by t about 1.6 if independent. It is a lead, not a
  proof. The UK shows no effect in either era.
- **Case by case: 70 stretches out of bonds in state 1, 30 right and 40 wrong.** Right means the sleeve lost money while
  the rule was out.

  | started | US | DE | UK | together | sleeve's return while out, summed |
  |---|---|---|---|---|---|
  | to 1981 | 8 of 13 right | 5 of 5 | 5 of 11 | 18 of 29 | −102 pp (loss avoided) |
  | from 1982 | 0 of 9 | 4 of 11 | 8 of 21 | 12 of 41 | +47 pp (gain missed) |

  The four biggest wins carry half of all the loss avoided: US 1978-82 (−32.7%), UK 1989-90 (−18.9%), UK 1972-75
  (−18.6%), DE 1979-82 (−17.4%). Right stretches last longer (median 8 against 3.5 months), which is known only
  afterwards. The 12-month loss at the start does not separate them (median −1.5% against −1.9%).
- **When bonds fell later, the state was mostly off.** Of the 9 long bond falls from 1999 on in US, DE and UK, 5 never
  switched it on (US 2009-10, 2012-13 and 2016-18, DE 2005-07, UK 2012-13). In 3 it came on after 53% to 75% of the loss
  (US 2003-06, DE 1999-2000) or almost at once (UK 2006-07, 6%). Only UK 1999 had it on from the first month. In 21 of the
  22 falls that began before 1999 it was on before a tenth of the loss; the exception is US 1998-2000 (67%)
  (`eda_results.json`, `switch_lag`). Our reading, which no saved file tests: once central banks were trusted on
  inflation, bonds hedged stocks, and yields rose because growth was better. Such a fall hurts a holder too, but this
  switch cannot see it, by construction.
- **A positive slope is not a payout.** After a down vote in state 1 the sleeve's next three months averaged −0.08% (US),
  −0.34% (DE) and +0.04% (UK). Most of the gap comes from good returns after up votes.
- **From 1993 the insurance added nothing to a whole portfolio.** US 60/40, 1993 to 2021, daily, at the same
  volatility: Sharpe 0.64 with the insurance as carded and 0.66 for the plain 60/40 with none (t of the difference
  -0.72), deepest fall 33.6% against 33.4% (`docs/plans/2026-12-20_risk_target_and_overlay_lines.json`, `part2`: an
  illustration made after the results, which decides nothing). Over the whole sample from 1963 the same two books
  read 0.55 and 0.51 (table below). What the state adds to the same vote without it is 0.003 (same table).

### Scope comparison

The same months and costs. Sharpe of the whole 60/40 to 2021; in brackets the points gained over the plain 60/40 while
the state was on / off, a simple sum (`eda_results.json`, `book_by_state`):

| choice | US | DE | UK |
|---|---|---|---|
| plain 60/40 | 0.507 | 0.179 | 0.082 |
| **as carded: 12-month vote in state 1, flat** | 0.552 (+13.6 / −1.0) | 0.204 (+11.2 / −0.0) | 0.090 (+1.6 / −0.0) |
| the same, short instead of flat | 0.577 (+24.5 / −2.1) | 0.222 (+19.7 / −0.1) | 0.090 (−0.8 / −0.1) |
| two votes in state 1, flat | 0.552 (+9.9 / −1.7) | 0.189 (+2.6 / −0.0) | 0.079 (−5.4 / −0.1) |
| two votes in state 1, short | 0.603 (+37.1 / −1.7) | 0.217 (+17.3 / −0.1) | 0.075 (−9.5 / −0.1) |
| no state, 12-month vote, flat | 0.549 (+13.1 / −2.0) | 0.189 (+11.2 / −7.7) | 0.081 (+1.6 / −4.9) |
| no state, two votes, flat | 0.523 (+9.5 / −17.0) | 0.170 (+2.6 / −10.0) | 0.059 (−5.3 / −11.4) |

- The state adds 0.003 (US), 0.015 (DE) and 0.009 (UK) of Sharpe over the same vote with no state. All three are tiny and
  come from markets where the idea was found.
- No choice is clearly better in all three markets: two votes, short, is best in the US and near the bottom in the UK.
- Parameter neighbourhood (correlation window, trend window, horizon, sign or strength; 10 settings, the same three
  markets): the state-1 slope is positive in all 10, t from 0.44 to 2.28, the plan's setting 1.88. The weakness is not a
  badly chosen parameter.
- DE and UK rest on monthly series that are not signed off (`study.yaml`): description only.

### What to add

1. **Another state.** Switch on when the policy rate or inflation is rising, not when the stock-bond correlation is
   positive. The correlation says whether bonds hedge; rising rates say why bonds keep falling. It could also catch the
   falls that came with the state off. Any test counts in the same family, its start must be fixed before any data and its
   inputs checked first. The difficulty is the number of cases: 9 long bond falls from 1999 on. It would be a new card.
2. **No state.** The 12-month vote alone (`D_12_A`, IDEA-103) is nearly the same book on the seen markets and needs no
   state. This is not a new hypothesis.

Both were written after the results, and neither is tested. No next hypothesis is ready.

### What the saved files cannot answer

- Whether the four unseen markets also worked only before 1982. Only their two pooled results are saved.
- Who sold, and when. No file holds flows or positions, so the payer is a story, not a finding.
- What happened from 2022 on. The study stopped at 2021-12-31 and the card's one run on 2022 onward was never made: 2022
  was not tested.

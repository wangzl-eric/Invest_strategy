# EDA — IDEA-088 option structure

*2026-12-12 · researcher afml-etf-meta, goal G102, theme option-structure · descriptive data to 2025-09-30, no P7 look (lake only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

> **Note 2026-12-24:** the pass chance and power numbers here were abolished on 2026-12-21 (DX165) and are history, not a reason. IDEA-088, reason in force: the best measure led 4 of 10 falls, and alarms on shifted dates led 3.5 to 5.2.

**Verdict: close.** The option chain does not move before the spot fall and before VIX.
- In the ten SPY falls of 10% or more since 2010 (six independent clusters), no chain measure alarmed before both the −5% spot alarm and the VIX alarm in most falls.
- The best were the ES skew and the 30/90-day vol ratio, each first on both in 4 of 10. On IEF's ten falls, OZB put/call volume was first in 5 of 10, a tie, which is not "most".
- Alarms that fire as often, shifted at random, are first about as often: 3.5 to 5.2 of 10 (a baseline added after the plan).
- The premise that VIX is late does not hold on these definitions either. By the same rule, the VIX alarm (VIX or the ES 30-day at-the-money vol) came before the −5% spot alarm in 10 of 10 falls, by a median of 43.5 sessions (`data/leads.csv`). The rule's 63-session window flatters any alarm that fires a few times a year. So this says VIX is no later than the chain, not that VIX predicts falls.

The chain does carry hedging demand that VIX does not: ES skew correlates −0.04 with VIX. That demand moves skew (correlation 0.23, Newey-West $t$ 5.8). But it is not early. Around the falls, normalized skew and put/call open interest fall after the peak rather than rise before it. The CME history is frozen, and a live run would need a paid feed. (Corrected 2026-12-24: the power at the written prior, 0.023, is history only and no reason; that line was abolished with DX165.)

## 1. Economic logic

The card's chain: hedgers who see a fall coming buy puts first, dealers mark puts up, the chain moves before spot and VIX, and a conditioner sells equity in that window. Link by link:
- **Who holds.** ES put open interest exceeds call open interest in 16 of 16 years (median ratio 1.4 to 2.9). Index option users are standing put buyers.
- **Pressure holds.** In weeks when put/call volume rises, skew rises too: the correlation of 5-session changes is 0.23 (Newey-West $t$ 5.8, 744 steps). Demand moves the price of puts.
- **Trace fails.** The demand is not early. No measure leads both spot and VIX in most falls, and every lead count sits where randomly shifted alarms of the same frequency land.
  - In the average fall (figure below), no measure's mean z passes 0.8 before the peak; the alarm line is 1.5.
  - After the peak, the 30/90 ratio rises with VIX. Its correlation with VIX/VIX3M is 0.87, and VIX/VIX3M is the input of the recorded IDEA-047 gate.
  - Skew and put/call open interest fall after the peak. When at-the-money vol jumps, the wings rise less, so the normalized skew flattens.
- **Returns: the read cannot tell.** The share of the fall still ahead at the alarm looks good for skew and the 30/90 ratio (median 0.98 and 1.00), but the VIX alarm reads 1.00 too. The alarm window opens 63 sessions before the peak, so any measure that alarms a few times a year has an alarm somewhere before the fall. That read cannot tell a warning from noise. The comparison with VIX and the shifted baseline can, and both say no.

Who pays, and why it would last: no one here. Index put buyers are standing hedgers paying a premium (the who and pressure links), not informed traders whose demand comes early. The channel that would make the chain lead is informed option buying ahead of a fall (Pan and Poteshman 2006, single stocks). It needs signed opening-buy volume, which the lake does not hold. On cleared volume and open interest, it is not visible in the index.

The shifted baseline is post hoc: it was added after the plan, and the plan's rule decides each row.

![Mean z of the ES measures and VIX around the 10 SPY falls, aligned on the peak](eda_assets/event_study.png)

![Sessions each measure's alarm came before the VIX alarm (bond vol alarm for OZB), fall by fall](eda_assets/leads.png)

## 2. Implications: results

> Which day: `high_vol`, `low_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** lead_es_skew (trace), lead_es_term (trace), lead_es_pc_oi (trace), lead_es_pc_vol (trace), lead_es_otm_put (trace), lead_ozb_pc_oi (trace), lead_ozb_pc_vol (trace), lead_ozb_skew (trace).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `put_side_dominates` | who | Standing hedgers are net long index puts: ES put open interest exceeds call open interest | the put/call open-interest ratio is at or below 1 in most years | holds — ES put/call open interest above 1 in 16 of 16 years | median_by_year {2010: 1.37, 2011: 1.64, 2012: 1.7, 2013: 1.63, 2014: 1.82, 2015: 1.95, 2016: 1.72, 2017: 2.85, 2018: 2.34, 2019: 2.4, 2020: 1.83, 2021: 2.62, 2022: 2.07, 2023: 2.21, 2024: 2.46, 2025: 2.63}, years_above_1 16 of 16 |
| `demand_moves_price` | pressure | Put buying raises put prices: when put/call volume rises, skew rises with it | the correlation of 5-session changes in es_pc_vol z and es_skew z is at or below 0 | holds — corr 0.226 (NW t 5.78) over 744 5-session steps | corr 0.226, t_nw 5.78, n 744 |
| `lead_es_skew` | trace | es_skew alarms before the spot alarm and before the VIX alarm | not first on both in most falls | **refuted** — first on both spot and VIX in 4 of 10 falls (3 missed); by chance (shifted alarms, post hoc) 3.96 of 10 | falls_with_data 10, first_on_both 4, first_on_spot 6, first_on_vol 4, missed 3, median_lead_spot 64, median_lead_vol 4, by_fall {'2011-04-29': 'spot +87, vol +31', '2015-07-20': 'spot -1, vol -39', '2015-11-03': 'spot +93, vol -2', '2018-01-26': 'spot +69, vol +64', '2018-09-20': 'spot +5, vol +4', '2020-02-19': 'spot +64, vol +49', '2022-01-03': 'missed', '2022-03-29': 'missed', '2022-08-16': 'missed', '2025-02-19': 'spot +49, vol +0'}, shift_baseline_post_hoc {'null_mean': 3.96, 'p_shift': 0.626} |
| `lead_es_term` | trace | es_term alarms before the spot alarm and before the VIX alarm | not first on both in most falls | **refuted** — first on both spot and VIX in 4 of 10 falls (0 missed); by chance (shifted alarms, post hoc) 4.53 of 10 | falls_with_data 10, first_on_both 4, first_on_spot 10, first_on_vol 4, missed 0, median_lead_spot 48, median_lead_vol 0, by_fall {'2011-04-29': 'spot +71, vol +15', '2015-07-20': 'spot +38, vol +0', '2015-11-03': 'spot +95, vol +0', '2018-01-26': 'spot +44, vol +39', '2018-09-20': 'spot +1, vol +0', '2020-02-19': 'spot +20, vol +5', '2022-01-03': 'spot +74, vol +39', '2022-03-29': 'spot +59, vol +0', '2022-08-16': 'spot +52, vol -19', '2025-02-19': 'spot +3, vol -46'}, shift_baseline_post_hoc {'null_mean': 4.53, 'p_shift': 0.755} |
| `lead_es_pc_oi` | trace | es_pc_oi alarms before the spot alarm and before the VIX alarm | not first on both in most falls | **refuted** — first on both spot and VIX in 1 of 10 falls (7 missed); by chance (shifted alarms, post hoc) 4.12 of 10 | falls_with_data 10, first_on_both 1, first_on_spot 2, first_on_vol 1, missed 7, median_lead_spot 88, median_lead_vol -1, by_fall {'2011-04-29': 'spot +88, vol +32', '2015-07-20': 'spot +0, vol -38', '2015-11-03': 'spot +94, vol -1', '2018-01-26': 'missed', '2018-09-20': 'missed', '2020-02-19': 'missed', '2022-01-03': 'missed', '2022-03-29': 'missed', '2022-08-16': 'missed', '2025-02-19': 'missed'}, shift_baseline_post_hoc {'null_mean': 4.12, 'p_shift': 1.0} |
| `lead_es_pc_vol` | trace | es_pc_vol alarms before the spot alarm and before the VIX alarm | not first on both in most falls | **refuted** — first on both spot and VIX in 2 of 10 falls (5 missed); by chance (shifted alarms, post hoc) 4.78 of 10 | falls_with_data 10, first_on_both 2, first_on_spot 5, first_on_vol 2, missed 5, median_lead_spot 37, median_lead_vol -1, by_fall {'2011-04-29': 'spot +88, vol +32', '2015-07-20': 'spot +37, vol -1', '2015-11-03': 'spot +93, vol -2', '2018-01-26': 'spot +23, vol +18', '2018-09-20': 'missed', '2020-02-19': 'missed', '2022-01-03': 'missed', '2022-03-29': 'missed', '2022-08-16': 'spot +15, vol -56', '2025-02-19': 'missed'}, shift_baseline_post_hoc {'null_mean': 4.78, 'p_shift': 0.997} |
| `lead_es_otm_put` | trace | es_otm_put alarms before the spot alarm and before the VIX alarm | not first on both in most falls | **refuted** — first on both spot and VIX in 3 of 10 falls (1 missed); by chance (shifted alarms, post hoc) 5.24 of 10 | falls_with_data 10, first_on_both 3, first_on_spot 9, first_on_vol 3, missed 1, median_lead_spot 34, median_lead_vol -5, by_fall {'2011-04-29': 'spot +88, vol +32', '2015-07-20': 'spot +34, vol -4', '2015-11-03': 'spot +90, vol -5', '2018-01-26': 'spot +23, vol +18', '2018-09-20': 'missed', '2020-02-19': 'spot +1, vol -14', '2022-01-03': 'spot +65, vol +30', '2022-03-29': 'spot +52, vol -7', '2022-08-16': 'spot +34, vol -37', '2025-02-19': 'spot +10, vol -39'}, shift_baseline_post_hoc {'null_mean': 5.24, 'p_shift': 0.974} |
| `lead_ozb_pc_oi` | trace | ozb_pc_oi alarms before IEF's spot alarm and before the bond vol alarm | not first on both in most falls | **refuted** — first on both spot and bond vol in 4 of 10 falls (1 missed); by chance (shifted alarms, post hoc) 3.49 of 10 | falls_with_data 10, first_on_both 4, first_on_spot 7, first_on_vol 4, missed 1, median_lead_spot 32, median_lead_vol -21, by_fall {'2013-05-01': 'missed', '2015-01-30': 'spot -10, vol -48', '2016-07-08': 'spot +115, vol +35', '2017-09-07': 'spot +85, vol +155', '2020-08-04': 'spot -174, vol -21', '2022-08-01': 'spot +31, vol -46', '2023-01-18': 'spot +32, vol -48', '2023-05-03': 'spot +58, vol +11', '2024-02-01': 'spot +42, vol -29', '2024-09-16': 'spot +13, vol +24'}, shift_baseline_post_hoc {'null_mean': 3.49, 'p_shift': 0.466} |
| `lead_ozb_pc_vol` | trace | ozb_pc_vol alarms before IEF's spot alarm and before the bond vol alarm | not first on both in most falls | **refuted** — first on both spot and bond vol in 5 of 10 falls (0 missed); by chance (shifted alarms, post hoc) 5.19 of 10 | falls_with_data 10, first_on_both 5, first_on_spot 9, first_on_vol 6, missed 0, median_lead_spot 57.5, median_lead_vol 8.5, by_fall {'2013-05-01': 'spot +53, vol +56', '2015-01-30': 'spot +5, vol -33', '2016-07-08': 'spot +121, vol +41', '2017-09-07': 'spot +85, vol +155', '2020-08-04': 'spot +118, vol +271', '2022-08-01': 'spot +77, vol +0', '2023-01-18': 'spot +32, vol -48', '2023-05-03': 'spot +62, vol +15', '2024-02-01': 'spot +47, vol -24', '2024-09-16': 'spot -9, vol +2'}, shift_baseline_post_hoc {'null_mean': 5.19, 'p_shift': 0.735} |
| `lead_ozb_skew` | trace | ozb_skew alarms before IEF's spot alarm and before the bond vol alarm | not first on both in most falls | **refuted** — first on both spot and bond vol in 3 of 10 falls (0 missed); by chance (shifted alarms, post hoc) 4.36 of 10 | falls_with_data 10, first_on_both 3, first_on_spot 5, first_on_vol 5, missed 0, median_lead_spot 22, median_lead_vol -7.5, by_fall {'2013-05-01': 'spot +78, vol +81', '2015-01-30': 'spot -46, vol -84', '2016-07-08': 'spot +58, vol -22', '2017-09-07': 'spot -55, vol +15', '2020-08-04': 'spot +109, vol +262', '2022-08-01': 'spot +47, vol -30', '2023-01-18': 'spot -3, vol -83', '2023-05-03': 'spot +65, vol +18', '2024-02-01': 'spot -40, vol -111', '2024-09-16': 'spot -4, vol +7'}, shift_baseline_post_hoc {'null_mean': 4.36, 'p_shift': 0.884} |
| `beyond_vix_rv` | trace | The chain carries something VIX and realized vol do not | the larger absolute correlation with the vol yardsticks is at or above 0.8 for most measures | holds — 0 of 8 measures at or above |0.8| with a vol yardstick | by_measure {'es_skew': {'corr': {'vix': -0.043, 'spy_rv21': -0.158}, 'max_abs': 0.158, 'r2': 0.041}, 'es_term': {'corr': {'vix': 0.784, 'spy_rv21': 0.597}, 'max_abs': 0.784, 'r2': 0.615}, 'es_pc_oi': {'corr': {'vix': -0.331, 'spy_rv21': -0.375}, 'max_abs': 0.375, 'r2': 0.145}, 'es_pc_vol': {'corr': {'vix': -0.003, 'spy_rv21': -0.143}, 'max_abs': 0.143, 'r2': 0.05}, 'es_otm_put': {'corr': {'vix': 0.254, 'spy_rv21': 0.29}, 'max_abs': 0.29, 'r2': 0.086}, 'ozb_pc_oi': {'corr': {'ozb_iv': -0.091, 'ief_rv21': -0.016}, 'max_abs': 0.091, 'r2': 0.011}, 'ozb_pc_vol': {'corr': {'ozb_iv': -0.014, 'ief_rv21': -0.012}, 'max_abs': 0.014, 'r2': 0.0}, 'ozb_skew': {'corr': {'ozb_iv': -0.069, 'ief_rv21': -0.111}, 'max_abs': 0.111, 'r2': 0.012}}, at_or_above_0.8 0 of 8 |
| `fall_ahead_at_alarm` | returns | When a measure alarms, most of the fall is still ahead, so a conditioner could avoid it | the median share of the fall still ahead is below 0.5 for every ES measure | holds — largest median share ahead 1.00 (es_term); VIX alarm 1.00 | median_share_ahead {'es_skew': 0.975, 'es_term': 1.0, 'es_pc_oi': 0.0, 'es_pc_vol': 0.5, 'es_otm_put': 1.0}, vix_alarm 1 |
| `false_alarms` | returns | The chain is quiet outside falls: no more alarm onsets a year than the VIX alarm | more than twice the VIX alarm's rate for most measures | undecided — 0 of 8 measures above twice their yardstick's rate, 1 at or below it | onsets_per_year {'es_skew': 1.77, 'es_term': 2.27, 'es_pc_oi': 1.77, 'es_pc_vol': 2.37, 'es_otm_put': 2.67, 'ozb_pc_oi': 1.21, 'ozb_pc_vol': 2.87, 'ozb_skew': 2.11}, vix_alarm 1.38, bond_vol_alarm 1.51, ratio_to_yardstick {'es_skew': 1.28, 'es_term': 1.65, 'es_pc_oi': 1.28, 'es_pc_vol': 1.72, 'es_otm_put': 1.94, 'ozb_pc_oi': 0.8, 'ozb_pc_vol': 1.9, 'ozb_skew': 1.4} |
| `episode_count` | returns | The sample holds enough independent falls and crisis months to test a conditioner | — (reported) | undecided — reported: 10 SPY falls in 6 clusters, 11 IEF falls, 18 crisis months; power at the written prior 0.023 | spy_falls 10, spy_falls_with_data 10, spy_clusters 6, spy_falls_to_2021 6, spy_falls_list ['2011-04-29 to 2011-10-03 (-18.6%)', '2015-07-20 to 2015-08-25 (-11.9%)', '2015-11-03 to 2016-02-11 (-12.8%)', '2018-01-26 to 2018-02-08 (-10.1%)', '2018-09-20 to 2018-12-24 (-19.3%)', '2020-02-19 to 2020-03-23 (-33.7%)', '2022-01-03 to 2022-03-08 (-12.9%)', '2022-03-29 to 2022-06-16 (-20.6%)', '2022-08-16 to 2022-10-12 (-16.7%)', '2025-02-19 to 2025-04-08 (-18.8%)'], ief_falls 11, ief_clusters 5, ief_falls_list ['2010-10-11 to 2011-02-08 (-8.0%)', '2013-05-01 to 2013-09-05 (-9.1%)', '2015-01-30 to 2015-06-10 (-5.4%)', '2016-07-08 to 2016-12-15 (-8.4%)', '2017-09-07 to 2018-05-17 (-6.5%)', '2020-08-04 to 2022-06-14 (-18.9%)', '2022-08-01 to 2022-10-20 (-11.7%)', '2023-01-18 to 2023-03-02 (-5.2%)', '2023-05-03 to 2023-10-19 (-10.2%)', '2024-02-01 to 2024-04-25 (-5.2%)', '2024-09-16 to 2025-01-13 (-6.9%)'], crisis_months_6040 18, crisis_month_list ['2011-09', '2015-08', '2018-10', '2018-12', '2019-05', '2020-02', '2020-03', '2021-09', '2022-01', '2022-04', '2022-06', '2022-08', '2022-09', '2022-12', '2023-02', '2023-09', '2024-04', '2025-03'], power_at_prior 0.023 |
| `fail_fear_premium` | failure:bear_rebound | The alarm stays on into the rebound, so a conditioner misses the recovery | in alarm for most of the rebound in most falls (the failure holds) | holds — 0 of 5 ES measures stay in alarm for most of the rebound in most falls | by_measure {'es_skew': {'falls_mostly_on': '0 of 10', 'median_share_on': 0.0}, 'es_term': {'falls_mostly_on': '0 of 10', 'median_share_on': 0.05}, 'es_pc_oi': {'falls_mostly_on': '0 of 10', 'median_share_on': 0.0}, 'es_pc_vol': {'falls_mostly_on': '0 of 10', 'median_share_on': 0.0}, 'es_otm_put': {'falls_mostly_on': '0 of 10', 'median_share_on': 0.14}}, median_spy_return_63_after_trough 0.129 |
| `fail_fast_crash` | failure:vol_spike | In fast crashes from calm the chain is late too | every ES measure late or missing in at least 2 of 3 fast crashes (the failure holds) | holds — some ES measure first on spot in at least 2 of 3 fast crashes | found {'2018-02': True, '2020-02': True, '2025-02': True}, lead_over_spot {'es_skew': {'2018-02': 'spot +69', '2020-02': 'spot +64', '2025-02': 'spot +49'}, 'es_term': {'2018-02': 'spot +44', '2020-02': 'spot +20', '2025-02': 'spot +3'}, 'es_pc_oi': {'2018-02': 'missed', '2020-02': 'missed', '2025-02': 'missed'}, 'es_pc_vol': {'2018-02': 'spot +23', '2020-02': 'missed', '2025-02': 'missed'}, 'es_otm_put': {'2018-02': 'spot +23', '2020-02': 'spot +1', '2025-02': 'spot +10'}, 'vix_alarm': {'2018-02': 'spot +5', '2020-02': 'spot +15', '2025-02': 'spot +49'}} |
| `fail_calm_noise` | failure:low_vol | Alarms in calm markets are noise | — (reported) | holds — reported: alarm onsets a year in low_vol sessions and in the other sessions | onsets_per_year {'es_skew': {'calm': 1.95, 'other': 2.08}, 'es_term': {'calm': 1.95, 'other': 2.84}, 'es_pc_oi': {'calm': 1.59, 'other': 1.42}, 'es_pc_vol': {'calm': 2.3, 'other': 2.08}, 'es_otm_put': {'calm': 2.83, 'other': 2.85}, 'ozb_pc_oi': {'calm': 2.3, 'other': 1.2}, 'ozb_pc_vol': {'calm': 3.89, 'other': 2.41}, 'ozb_skew': {'calm': 2.3, 'other': 2.65}, 'vix_alarm': {'calm': 0.71, 'other': 2.62}} |
| `fail_option_mix` | failure:post_2021 | After 2021 the volume measures mean something else (weekly and zero-day options took volume) | the lead turns from first to last after 2021 for most measures (the failure holds) | undecided — 3 of 8 measures turn from first to not first after 2021 | by_measure {'es_skew': {'first_on_spot_to_2021': '5 of 6', 'first_on_spot_after': '1 of 4'}, 'es_term': {'first_on_spot_to_2021': '6 of 6', 'first_on_spot_after': '4 of 4'}, 'es_pc_oi': {'first_on_spot_to_2021': '2 of 6', 'first_on_spot_after': '0 of 4'}, 'es_pc_vol': {'first_on_spot_to_2021': '4 of 6', 'first_on_spot_after': '1 of 4'}, 'es_otm_put': {'first_on_spot_to_2021': '5 of 6', 'first_on_spot_after': '4 of 4'}, 'ozb_pc_oi': {'first_on_spot_to_2021': '2 of 5', 'first_on_spot_after': '5 of 5'}, 'ozb_pc_vol': {'first_on_spot_to_2021': '5 of 5', 'first_on_spot_after': '4 of 5'}, 'ozb_skew': {'first_on_spot_to_2021': '3 of 5', 'first_on_spot_after': '2 of 5'}}, left_out_volume_share_by_year {2016: 0.211, 2017: 0.377, 2018: 0.375, 2019: 0.369, 2020: 0.418, 2021: 0.47, 2022: 0.532, 2023: 0.625, 2024: 0.611, 2025: 0.655} |

*Post hoc (added after the plan; not primary evidence):*

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `fail_dealer_hedging` | failure:dealer_hedging | Dealers hedge their short puts in the futures at once, so the chain cannot lead | — (not measurable) | undecided — not measurable: the lake holds no dealer positions and no signed (buy or sell) option volume |  |
<!-- eda-checks:end -->

## 3. Standard panels

- **P1 signal and input audit.**
  - Every measure covers 2010-06 to 2025-09-30 with under 1% of sessions missing.
  - Of the near-expiry ES rows, 0.6% (51,695 of 8.2 million) had no forward and were left out of the out-of-the-money put share.
  - Alarm shares ($z \ge 1.5$) run from 7% (OZB skew) to 17% (ES put/call open interest).
  - The left-out ES parents (EW3 and the Monday to Thursday weeklies) rose from 21% of ES-complex volume in 2016 to 66% in 2025. The volume ratios therefore read a shrinking part of the market.
  - Put/call open interest has a few one-session jumps, visible in its z ([z paths](eda_assets/z_paths.png)). The largest fall in September to December 2014 and in the August 2015 sell-off. They are not tied to quarterly expiries: 1 of the 20 largest falls within a week after one. They were not traced further, since the measure is refuted either way.
- **P4 events, regimes and change over time.**
  - In `vol_spike` sessions, the 30/90 ratio's mean z is 1.98 (VIX 2.73) and ES skew's is 0.28.
  - In `high_vol` sessions skew's mean z is −0.49, and in `bear_rebound` −0.62: skew is low when stress is high.
  - By period, skew's mean z is 0.13 (2010–2016), 0.19 (2017–2021) and −0.15 (2022–2025-09).
  - In the event study, no measure's mean z rises above 0.8 before the peak.
- **P8 redundancy.**
  - The 30/90 ratio is the recorded VIX term gate in another form: correlation 0.87 with VIX/VIX3M and 0.86 with the ES 30-day at-the-money vol.
  - Skew, put/call open interest and put/call volume form their own group (skew 0.41 with put/call open interest, 0.47 with put/call volume).
    - Skew and put/call volume share almost nothing with VIX (−0.04 and 0.00) or SPY realized vol (−0.16 and −0.14).
    - Put/call open interest is lower when vol is high (−0.33 with VIX, −0.38 with realized vol).
  - The OZB measures are unrelated to bond vol ($|\rho| \le 0.11$).
  - So the chain is not the earlier gates' correlation trap: it carries information VIX does not. That information simply does not lead falls.

## 4. Failure conditions

- **`bear_rebound`: does not hold.** The failure was a fear premium that keeps the alarm on into the rebound. No ES measure was in alarm for most of the 63 sessions after any trough (median share in alarm 0 to 0.14), while SPY rose a median 12.9% over those sessions. The chain switches off quickly, but it was not on before the fall either.
- **`vol_spike` (fast crashes): holds in form only.**
  - ES skew alarmed 69, 64 and 49 sessions before the spot alarm in the three fast crashes (peaks 2018-01-26, 2020-02-19 and 2025-02-19).
  - Those alarms came in the calm months before each crash. Skew here is scaled by at-the-money vol, and it reads high when that vol is low (its mean z is −0.49 in `high_vol` sessions).
  - The VIX alarm also came before the spot alarm in all three, by 5, 15 and 49 sessions. Skew was first on VIX in the first two crashes (+64 and +49) and tied in the third.
  - Two of three, at skew's alarm rate of 1.8 onsets a year outside falls, is within chance.
- **`low_vol`: the chain's alarms do not track stress the way VIX's do.** Seven of the eight chain measures alarm about as often in calm sessions as in others, or more often (ES skew 1.95 against 2.08 onsets a year; OZB put/call volume 3.89 against 2.41). The 30/90 ratio, the measure closest to VIX, fires less in calm sessions (1.95 against 2.84). The VIX alarm fires 0.71 a year in calm sessions and 2.62 in the rest.
- **`post_2021`: undecided.**
  - 3 of 8 measures were first on spot in most falls up to 2021 and not after: ES skew (5 of 6, then 1 of 4), ES put/call volume (4 of 6, then 1 of 4) and OZB skew (3 of 5, then 2 of 5).
  - The share of volume the measures leave out tripled. A volume read would need the weekly parents, whose listing dates step the ratios.
- **Dealers hedging at once: not measurable.** The lake holds no signed volume and no dealer positions. The plan's table row for this condition (`fail_dealer_hedging`) was added after the data run. The condition itself was stated in the plan before any data, and the row adds no test.

## 5. Spec choices

None: the recommendation is close. Only one candidate is not ruled out by the data: ES skew as a calm-before-the-crash read in fast crashes. That would be a different card (a calm-market skew read, near IDEA-058), with three crashes in the sample.

## 6. Prior and power

The card's written prior was a crisis-month effect $d$ 0.10 (range −0.05 to 0.30) over the 60/40's worst 18 months from 2010-07 to 2025-09; the EDA confirms the count of 18. With `n_trials` 8, power is 0.023 (0.111 at $d$ 0.30; power 0.20 needs $d$ 0.40).

The EDA lowers the prior rather than raising it. No measure leads the VIX alarm beyond chance, so a conditioner would act at the same time as the recorded VIX term gate ($t$ 0.48, FAIL).

The sample holds 10 SPY falls in 6 clusters (6 falls up to 2021) and 11 IEF falls in 5 clusters. The free Cboe history (SKEW from 1990, the put/call ratios) is what could raise the power. It would add crises, but it would test the same mechanism that fails here on all eight measures, so it is a new card, not this one.

## 7. Predictive looks

Predictive looks: 0

None was declared (plan §4): no candidate look reached power 0.20 at the written prior. There is no ledger row.

## 8. Conclusion

Recommendation: close
Reason: The who and pressure links hold: index option users are standing put buyers, and their demand moves skew. The trace link fails on all eight measures: none alarms before both the spot fall and the vol alarm in most of the ten SPY falls (best 4 of 10) or the ten IEF falls (best 5 of 10), each about where randomly shifted alarms land, while the VIX alarm itself comes before a 5% fall in 10 of 10. With power 0.023 at the written prior (history: the line was abolished on 2026-12-21, DX165) and a frozen CME history, there is nothing to spec.
Concluded: 2026-12-12
Lead decision: close (lead, 2026-12-12)

The lead's words, 2026-12-12 01:10 SGT: "IDEA-088 关闭（close）。理由：8 个测度最好 4/10 次领先，随机平移的报警也有 3.5–5.2/10；功效 0.023，远低于 0.20；不写 spec、不占试验。"

## 9. The curves it would have been judged against

Added 2026-12-13, after the decision above, which it does not change. The report style asks every result for a return
curve (DX113). **IDEA-088 has none.** It never reached a recorded test, and drawing its curve outside one would be an
uncounted trial. It was meant as a switch for the 60/40 and for the base book, so these are the curves it would have had
to improve.

| What | Kind | Made on | Data to |
|---|---|---|---|
| base book `rp_trend_book_v1`, run `d8cba4eb` | re-read of saved daily returns, no new backtest | run 2026-11-04, read 2026-12-13 | 2025-03-25 |
| 60/40 and SPY | built for this page from the lake's prices with dividends | 2026-12-13 | the same days |

**What the base book holds.** 18 ETFs in five groups: stocks, Treasuries, inflation-linked bonds, credit and commodities.
The weight of ETF $i$ in group $c$ is

$$w_i = L \cdot s_c \cdot \frac{1/\sigma_i}{\sum_{j \in c} 1/\sigma_j} \cdot g_i, \qquad g_i = \tfrac{1}{2}\min(\max(z_i, 0), 2)$$

- $\sigma_i$ is the ETF's volatility over 63 days, and $s_c$ gives each group the same share of the book's risk. Each group
  has its own bad days, so none of them is bet on.
- $L$ sizes the book to 10% volatility with total weights of at most 1.5, so it can borrow up to half of its capital.
- $g_i$ is the trend switch: 0 when the ETF's own price trend is down, 1 when it is strongly up. What it cuts goes to
  cash. It helps in a long fall and is too slow for a crash that takes days.

The book trades monthly at the next open, on data up to the day before. The 60/40 holds 60% SPY and 40% IEF and goes
back to those weights each month. On both scales a book is held at a constant multiple k and the rest sits in T-bills. A k
above 1 borrows. The scales are for comparing after the fact; they are not a sizing rule. The dashed line marks the end
of the training period.

<!-- baselines:start -->

**Each book sized to 10% volatility**

![Growth of 1 and fall from the peak, sized to 10% volatility](eda_assets/baseline_vol10.png)

| Book | Sharpe | Excess a year | to 2021 | after 2021 | Worst fall | Calmar | k |
| --- | --- | --- | --- | --- | --- | --- | --- |
| base book | 0.50 | +4.6% | +6.4% | −1.7% | −27.3% | 0.22 | 4.27 |
| 60/40 | 0.86 | +8.5% | +11.1% | −0.7% | −21.9% | 0.45 | 1.03 |
| SPY | 0.79 | +7.8% | +9.2% | +2.5% | −20.9% | 0.43 | 0.59 |

The three deepest falls at this scale:

| Book | Deepest | Second | Third |
| --- | --- | --- | --- |
| base book | −27.3%, 2020-03-06 to 2020-03-18 | −11.5%, 2013-05-02 to 2016-03-15 | −11.1%, 2018-01-26 to 2018-10-29 |
| 60/40 | −21.9%, 2021-12-27 to 2022-10-14 | −19.4%, 2020-02-19 to 2020-03-23 | −10.9%, 2018-08-29 to 2018-12-24 |
| SPY | −20.9%, 2020-02-19 to 2020-03-23 | −14.4%, 2022-01-03 to 2022-10-12 | −11.6%, 2018-09-20 to 2018-12-24 |

**Each book sized to a 10% maximum drawdown**

![Growth of 1 and fall from the peak, sized to a 10% maximum drawdown](eda_assets/baseline_dd10.png)

| Book | Excess a year | to 2021 | after 2021 | Its 10% fall | k |
| --- | --- | --- | --- | --- | --- |
| base book | +1.6% | +2.2% | −0.5% | 2020-03-06 to 2020-03-18 | 1.44 |
| 60/40 | +4.0% | +5.1% | −0.2% | 2021-12-27 to 2022-10-14 | 0.48 |
| SPY | +3.6% | +4.3% | +1.3% | 2020-02-19 to 2020-03-23 | 0.27 |

<!-- baselines:end -->

How to read it:

- **The two books fell for different reasons.** The base book's deep fall is one crash: eight sessions from its high on
  2020-03-06 to 2020-03-18. The 60/40's is the slow fall of 2022, when stocks and bonds fell together for nine months. A
  stress switch built on index options speaks to the first kind at best.
- **Since 2010 the base book was the weaker of the two,** with a Sharpe of 0.50 against 0.86. From 2005, with 2008 in the
  window, the gap is 0.52 against 0.60 (two-scales page, G109). The window decides much of this comparison.
- **The curves add no evidence about the idea.** (The power number of section 6 is history, DX165.)

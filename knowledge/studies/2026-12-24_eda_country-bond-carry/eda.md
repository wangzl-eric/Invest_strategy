# EDA — IDEA-098 各国国债互相比较（久期中性，只看利差）

*2026-12-24 · 计划 [eda_plan.md](eda_plan.md)，先于任何数据提交（663c0dfd）· 页面 [2026-12-24_IDEA-098_各国国债互比_数据探索.html](2026-12-24_IDEA-098_各国国债互比_数据探索.html) · 可以自己改参数的笔记本 [eda.ipynb](eda.ipynb) · 没有运行预测检验*

**单位。** 斜率 = 10 年期利率减 3 个月利率，百分点。“剩下的部分”= 一国每单位久期的当月收益减去各国平均，再乘 8 年久期，百分比，没有放大杠杆。都扣了短期利率，没有扣交易成本，除非写明。

**哪些年份、哪些数据是干净的。**

| 范围 | 状态 |
|---|---|
| 1986-12 至 2021-12 | 本次使用。名次、差距、规模、同月的比较都在这一段。没有把后来的收益按当时的斜率排过 |
| 2022-01 至 2025-08 | 只看了斜率、名次、共同部分、规模和各国平均的分散程度；没有列出任何单一国家的收益 |
| 美国 1970–1992 年收益率 | 保留（RES-001），没有打开；1955–1969 年也没有打开 |
| 期货 | 只到 2010-05-31（SL-001），每周最后一个价格 |
| 汇率 | 没有读（RES-003） |

**以前看过什么。** 台账第 77 行：加拿大、澳大利亚、法国、瑞典，股债相关为正的月份，12 个月趋势的方向对后三个月收益，到 2021 年 12 月，1,499 个国家月，t 1.03。第 78 行：同四国、相关为负的月份，762 个国家月，t −0.87。2026-12-19 的 sandbox_bond-state：德国、英国 1963-03 至 2021-11，日本 2005-06 至 2021-11，用同样的算法推出国债收益，看了 36 个月股债相关、12 个月和 1 个月趋势、以及 60/40 组合。都是一国和自己比，没有一次把国家放在一起，也没有一次拿斜率排名。完整的表在计划第 0 节。

## 1. Economic logic

付钱的是本国的养老金、保险公司和银行：负债是本币，外国的债给得再多也不换。各国央行走在周期的不同位置，刚降过息的国家短端便宜、长端没跟上，曲线就陡，长债最没人要。买这种长债、卖曲线平的国家的长债，两边久期相同，赚的是两边利差的差。

数据支持前三环。差距存在（中位数 1.63 个百分点），名次由本国短期利率决定（相对变动的相关 −0.89），名次能用几个月又会换人（一个月后 0.95，十二个月后 0.63）。最后一环，陡的国家后来是不是真的赚得多，这里没有看。

两处要改写原来的说法：

- **陡有两种来源。** 一种是央行周期，一种是违约风险。法国和德国用同一个短期利率，2011-11 法国多付 1.54 个百分点，当月买法国卖德国亏 4.26%。
- **差距在缩小。** 1994-05 以前平均 3.16，到 2014 年 1.68，2015–2021 年 0.83。各国通胀和央行越来越像，同样的风险要用更大的杠杆。

## 2. Implications: results

<!-- eda-checks:start -->
> **Chain links refuted:** approximation_matches_futures (returns), slope_is_futures_carry (returns).
> **Failure rows refuted by their own line (read each row for which way it was asked):** dollar_rally_hits_foreign (dollar_rally), vol_spike_synchronises (vol_spike).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `slopes_differ` | who | local money does not close the gaps between the curves | the median gap between the steepest and the flattest third is below 0.75 points | holds — points of yield | median_to_2021 1.63, mean_to_2021 1.83, months 421, share_above_1 0.86, low 0.35, low_month 2020-02, high 8.34, high_month 1992-09, median_2022_25 1.24 |
| `own_central_bank` | pressure | a country moves up the ranking because its own short rate fell | the short rate explains less than half of the 12-month change in relative slopes | holds — relative to the mean of the countries | share_short_rate 1.11, share_ten_year -0.11, corr_slope_own_short_rate -0.89, by_country {'AU': 1.26, 'CA': 1.08, 'CH': 0.8, 'DE': 1.26, 'FR': 1.12, 'GB': 1.07, 'JP': 0.81, 'SE': 0.98, 'US': 1.19}, country_months 3333 |
| `ranks_last_and_turn` | trace | a ranking lasts for months and still turns over | rank correlation below 0.8 after 1 month or above 0.8 after 12, or fixed averages explain over half | holds | rank_corr {'1m': 0.95, '3m': 0.87, '6m': 0.78, '12m': 0.63, '24m': 0.37, '36m': 0.23}, fixed_average_share 0.24 |
| `not_one_country` | trace | the steep end is not one or two countries | two or more countries spend over 70% of their months at the same end | holds | share_steep {'AU': 0.16, 'CA': 0.44, 'CH': 0.34, 'DE': 0.2, 'FR': 0.31, 'GB': 0.19, 'JP': 0.14, 'SE': 0.46, 'US': 0.62}, share_flat {'AU': 0.52, 'CA': 0.12, 'CH': 0.26, 'DE': 0.34, 'FR': 0.08, 'GB': 0.52, 'JP': 0.77, 'SE': 0.19, 'US': 0.23}, longest_steep_months {'AU': 30, 'CA': 33, 'CH': 40, 'DE': 37, 'FR': 33, 'GB': 44, 'JP': 31, 'SE': 51, 'US': 126} |
| `not_2011_12` | trace | the gap is not a euro-crisis event | median gap outside 2011-12 below 0.75, or the 2011-12 gap more than twice the rest | holds | median_by_period {'1986-12..1992': 3.12, '1993..1998': 1.94, '1999..2007': 1.63, '2008..2010': 1.92, '2011..2012': 1.59, '2013..2021': 1.0, '2022..2025-08': 1.24}, outside 1.63, in_2011_12 1.59, france_place_of_nine [1.0, 4.0] |
| `remainder_is_big_enough` | returns | after duration is out enough is left for a position | a neutral book needs a gross size above 10 times capital for 10% volatility | holds — bond notional of 8 years' duration, both sides | common_share_nine_2002_21 0.7, common_share_six_1987_2021 0.65, splits 1680, vol_pct_averages 2.08, smoothing_ratio 1.18, vol_pct_corrected 2.44, vol_pct_six_1987_2021 4.72, gross_for_10pct 8.2, gross_range [5.0, 12.2] |
| `approximation_matches_futures` | returns | the return built from yields is the return of the futures | correlation of the country differences below 0.7, or size off by more than 30% | **refuted** — verdict on pairs with 60 months or more, each future per unit of its own duration | corr_single {'US': 0.96, 'GB': 0.97, 'CA': 0.98, 'JP': 0.68, 'DE': 0.96}, us_corr_same_week_ends 0.98, corr_differences {'US-GB': 0.94, 'US-CA': 0.93, 'US-JP': 0.76, 'US-DE': 0.92, 'GB-CA': 0.95, 'GB-JP': 0.68, 'GB-DE': 0.87, 'CA-JP': 0.68, 'CA-DE': 0.9, 'JP-DE': 0.53}, months {'US-GB': 207, 'US-CA': 203, 'US-JP': 97, 'US-DE': 40, 'GB-CA': 203, 'GB-JP': 97, 'GB-DE': 40, 'CA-JP': 97, 'CA-DE': 40, 'JP-DE': 40}, size_ratio_single {'US': 0.84, 'GB': 1.01, 'CA': 0.91, 'JP': 0.7, 'DE': 0.97}, size_ratio_differences {'US-GB': 1.05, 'US-CA': 1.06, 'US-JP': 1.09, 'US-DE': 1.25, 'GB-CA': 0.99, 'GB-JP': 1.04, 'GB-DE': 1.15, 'CA-JP': 1.19, 'CA-DE': 1.13, 'JP-DE': 0.95} |
| `slope_is_futures_carry` | returns | the slope says what the futures curve says | correlation below 0.6 in two or more countries with five years of data | **refuted** — below 0.6: US, GB, CA, JP | US {'corr': 0.29, 'months': 209, 'median_futures': 2.34, 'median_slope': 1.53, 'corr_year_medians_post_hoc': 0.96, 'weeks_second_price_unchanged_post_hoc': 0.01}, GB {'corr': 0.11, 'months': 209, 'median_futures': 1.24, 'median_slope': 0.4, 'corr_year_medians_post_hoc': 0.92, 'weeks_second_price_unchanged_post_hoc': 0.0}, CA {'corr': 0.1, 'months': 165, 'median_futures': 1.98, 'median_slope': 1.47, 'corr_year_medians_post_hoc': 0.46, 'weeks_second_price_unchanged_post_hoc': 0.01}, JP {'corr': -0.2, 'months': 98, 'median_futures': 1.22, 'median_slope': 1.05, 'corr_year_medians_post_hoc': -0.03, 'weeks_second_price_unchanged_post_hoc': 0.99}, DE {'corr': 0.72, 'months': 42, 'median_futures': 1.46, 'median_slope': 0.22, 'corr_year_medians_post_hoc': 0.89, 'weeks_second_price_unchanged_post_hoc': 0.0} |
| `carry_above_cost` | returns | carry collected at 10% volatility is well above what trading costs | cost above half of the carry | holds — percent of capital a year at 10% volatility, 2002-04 to 2021-12; the carry is what is collected if no yield moves | gross 8.2, carry_median_pct 5.31, carry_q25 3.83, carry_q75 6.71, one_way_a_year 3.59, places_changed_a_month 0.45, months_no_change 0.62, cost_low 0.6, trade_low 0.11, roll_low 0.49, cost_high 1.61, trade_high 0.29, roll_high 1.31 |
| `not_stocks_in_disguise` | returns | the remainder does not lose when stocks lose | stocks explain more than a quarter of the remainder's variance in most countries | holds — same month, no slope used | beta {'AU': -0.009, 'CA': -0.029, 'CH': 0.048, 'DE': -0.01, 'FR': 0.04, 'GB': -0.012, 'JP': 0.055, 'SE': 0.029, 'US': -0.094}, t {'AU': -0.3, 'CA': -1.4, 'CH': 2.1, 'DE': -1.2, 'FR': 3.6, 'GB': -0.7, 'JP': 3.1, 'SE': 1.6, 'US': -4.5}, r2 {'AU': 0.001, 'CA': 0.011, 'CH': 0.036, 'DE': 0.003, 'FR': 0.028, 'GB': 0.002, 'JP': 0.051, 'SE': 0.008, 'US': 0.143}, worst_tenth_months 43, mean_in_worst_tenth_pct {'AU': -0.13, 'CA': 0.26, 'CH': -0.16, 'DE': 0.06, 'FR': -0.28, 'GB': 0.23, 'JP': -0.39, 'SE': -0.31, 'US': 0.65}, both_fell_months 35, mean_when_both_fell_pct {'AU': -0.34, 'CA': -0.2, 'CH': 0.38, 'DE': 0.19, 'FR': 0.04, 'GB': 0.07, 'JP': 0.92, 'SE': 0.04, 'US': -0.6} |
| `rate_shock_splits` | failure:rates_rising | a world rate shock moves the countries apart | the spread across countries is not wider in the worst tenth of rate months | holds — percent a month at 8 years | spread_in_worst_tenth 1.34, spread_other_months 0.94, spread_in_best_tenth 1.19, months 42, spread_in_state 0.95, spread_out_of_state 0.77, beta_on_the_others {'AU': 1.11, 'CA': 1.02, 'CH': 0.51, 'DE': 0.87, 'FR': 0.93, 'GB': 1.06, 'JP': 0.4, 'SE': 1.02, 'US': 1.18} |
| `dollar_rally_hits_foreign` | failure:dollar_rally | in dollar rallies foreign bonds fall against Treasuries together | foreign minus US is not lower than in other months | **refuted** — percent a month at 8 years, same month, local currency | in_state 0.06, months 26, other -0.09, share_negative_in_state 0.42, share_negative_other 0.54 |
| `vol_spike_synchronises` | failure:vol_spike | in volatility spikes the bond markets move as one | mean correlation across pairs not higher in the state | **refuted** — a month counts when more than half of its sessions are in the state | vol_spike {'in_state': 0.48, 'other': 0.59, 'months': 13}, high_vol {'in_state': 0.53, 'other': 0.61, 'months': 58} |
| `euro_split_uncovered` | failure:euro default risk | taking duration out does not cover default risk inside the euro | France's worst three months against Germany in 2011-12 no larger than those of other years | holds — percent a month at 8 years; Italy and Spain are not in the lake | worst3_2011_12 {'2011-11': -4.26, '2012-04': -1.91, '2011-10': -1.38}, worst3_other {'2020-03': -1.6, '2010-06': -1.46, '2017-02': -1.23}, usual_month_sd 0.38, yield_gap_median_1999_2007 0.08, yield_gap_high 1.54, high_month 2011-11 |
| `p7_carry_rank` | returns | steep countries earn more than flat ones, duration out | section 4 of the plan (P7-1) | undecided — P7-1 is declared and was not run in this EDA |  |

*Post hoc (added after the plan; not primary evidence):*

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `all_series_are_averages` | returns | the nine yield series are all averages of the month, as the data notes say | a series moves with the US month-end and not with its own last month | **refuted** — month-end readings: CH, JP | AU {'own_lag': 0.38, 'us_average': 0.8, 'us_month_end': 0.56, 'us_next_minus_previous': 0.08}, CA {'own_lag': 0.26, 'us_average': 0.88, 'us_month_end': 0.61, 'us_next_minus_previous': -0.02, 'future_average': 0.98, 'future_last_week': 0.71}, CH {'own_lag': -0.03, 'us_average': 0.46, 'us_month_end': 0.67, 'us_next_minus_previous': 0.4}, DE {'own_lag': 0.32, 'us_average': 0.79, 'us_month_end': 0.62, 'us_next_minus_previous': 0.12, 'future_average': 0.96, 'future_last_week': 0.64}, FR {'own_lag': 0.31, 'us_average': 0.66, 'us_month_end': 0.51, 'us_next_minus_previous': 0.02}, GB {'own_lag': 0.34, 'us_average': 0.83, 'us_month_end': 0.69, 'us_next_minus_previous': 0.14, 'future_average': 0.97, 'future_last_week': 0.71}, JP {'own_lag': -0.0, 'us_average': 0.37, 'us_month_end': 0.53, 'us_next_minus_previous': 0.47, 'future_average': 0.68, 'future_last_week': 0.84}, SE {'own_lag': 0.31, 'us_average': 0.79, 'us_month_end': 0.6, 'us_next_minus_previous': 0.14}, US {'own_lag': 0.26, 'us_average': 1.0, 'us_month_end': 0.72, 'us_next_minus_previous': -0.01, 'future_average': 0.96, 'future_last_week': 0.71}, false_spread_vol_pct 5.08 |
| `seven_comparable` | returns | enough is left on the seven comparable series, at a cost well below the carry | gross size above 10 times capital, or cost above half of the carry | holds — AU CA DE FR GB SE US, 2002-05 to 2021-12 | common 0.82, vol 2.54, gross 7.89, gross_low 5.64, gross_high 10.3, splits 210, months 236, carry_median_pct 4.79, carry_q25 3.51, carry_q75 7.14, one_way_a_year 3.1, places_changed_a_month 0.26, months_no_change 0.77, cost_low 0.56, trade_low 0.09, roll_low 0.47, cost_high 1.51, trade_high 0.24, roll_high 1.26, stock_r2 {'AU': 0.0, 'CA': 0.006, 'DE': 0.0, 'FR': 0.041, 'GB': 0.0, 'SE': 0.014, 'US': 0.127} |
| `us_loss_is_about_both` | returns | the US loses against the others because stocks AND bonds fall, not only because Treasuries fall | the US does no worse when Treasuries and stocks fell than when Treasuries fell and stocks rose | **refuted** — percent a month at 8 years; a difference inside 0.1 counts as none | treasuries_and_stocks_fell {'months': 35, 'us': -0.48, 'us_median': -0.41}, treasuries_fell_stocks_rose {'months': 106, 'us': -0.45, 'us_median': -0.3}, mean_of_seven_and_stocks_fell {'months': 39, 'us': -0.07, 'us_median': -0.13}, mean_of_seven_fell_stocks_rose {'months': 98, 'us': -0.14, 'us_median': -0.03}, other_six_and_stocks_fell {'months': 38, 'us': 0.03, 'us_median': 0.05} |
| `seven_is_not_one_position` | trace | with the seven countries the ranking is no longer one standing position | the US steep and one same country flat, together, in over half of the months of 2002-2021 | **refuted** — states only, no return | seven_2002_21 {'us_steep': 0.76, 'us_flat': 0.04, 'most_flat': 'AU', 'most_flat_share': 0.77, 'both': 0.61}, seven_2009_18 {'us_steep': 0.9, 'us_flat': 0.0, 'most_flat': 'AU', 'most_flat_share': 0.85, 'both': 0.8}, seven_2022_25 {'us_steep': 0.16, 'us_flat': 0.41, 'most_flat': 'SE', 'most_flat_share': 0.52, 'both': 0.09}, seven_us_minus_half_2002_21 {'us_steep': 0.46, 'us_flat': 0.22, 'most_flat': 'AU', 'most_flat_share': 0.71, 'both': 0.43}, nine_2002_21 {'us_steep': 0.79, 'us_flat': 0.14, 'most_flat': 'JP', 'most_flat_share': 0.77, 'both': 0.68}, nine_australia_flat_2002_21 0.7, gap_2002_21 1.32, gap_2002_21_without_us 1.09, fixed_average_share_2002_21 0.38 |
| `failures_on_seven` | returns | the two failure rows that went the good way also do so without the month-end series | on the seven, pairs move closer in volatility spikes, or foreign bonds lose to the US in dollar rallies | holds — same month | vol_spike {'in_state': 0.66, 'other': 0.74, 'months': 13}, dollar_rally {'in_state': 0.09, 'other': -0.07, 'months': 26} |
<!-- eda-checks:end -->

**怎么读这张表。** “refuted” 有两种，要分开看。

- **两条链条上的否定都是数据和算法的问题，不是经济逻辑的。** `approximation_matches_futures` 只在日本失败（单国相关 0.68，日本与英国、加拿大之差 0.68）；美国、英国、加拿大两两之差 0.93 至 0.95，德国 40 个月 0.87 至 0.92。`slope_is_futures_carry` 失败，月度相关只有美国 0.29、英国 0.11、加拿大 0.10。日本的原因清楚：第二张合约的价格 99% 的星期没有变过，是旧价；其余国家的价格在动（不变的星期不到 2%），对不上的原因没有查清。按年取中位数（事后加的），美国 0.96、英国 0.92，加拿大只有 0.46。所以“斜率就是期货的展期收益”在美国和英国大致成立，别国没有证实。
- **两条失败情形的否定是好消息。** 美元大涨时外国国债没有一起输给美国（当月 +0.06% 对其余月份 −0.09%，26 个月）；波动率冲高时各国国债没有更同步（相关 0.48 对 0.59，13 个月）。月数都少。
- `not_one_country` 按计划的线成立，但差一点：日本 77% 的月份在最平一头，美国 62% 在最陡一头。2009–2018 年两者同时成立的月份占 90%。那十年，按名次排队等于一直买美国、卖日本。
- `not_one_country` 从 1986-12 算起，那时没有日本。九国凑齐以后（2002-04 至 2021-12），日本 77%、澳大利亚 70.5% 的月份都在最平一头：同一条线在这一段是越过的。结论“holds”靠的是前 15 年。
- `not_stocks_in_disguise` 和 `rate_shock_splits` 的表里含瑞士和日本，口径不一致（见下）；页面用的是七国的数。`vol_spike_synchronises` 和 `dollar_rally_hits_foreign` 也含这两国，用七国重算（`failures_on_seven`）方向不变：0.66 对 0.74，+0.09% 对 −0.07%。
- `own_central_bank` 的 −0.89 有一部分是恒等式：斜率里本来就减去了短期利率。有内容的是 10 年期利率跟得少：短期利率相对降 1 个百分点，10 年期利率只降约 0.29 个。

**第二位执行者复核后加的三条（事后，2026-12-24），改了结论里的一句话。**

- `us_loss_is_about_both`：第一版说“股票和美国国债都跌的月份，美国比七国平均少赚 0.48%，所以做空美国补的是股债齐跌”。这句话不成立。美国国债跌、股票涨的 106 个月，美国也少赚 0.45%：挑美国跌的月份，美国当然落后。改成按七国平均挑股债齐跌的 39 个月，美国是 −0.07%（中位数 −0.13%），没有差别。
- `seven_is_not_one_position`：缩到七国，去掉了买美国、卖日本，换来买美国、卖澳大利亚：2002–2021 年同时成立的月份 61%，2009–2018 年 80%。美国 76% 的月份在最陡一头，只有 4% 在最平一头。去掉美国，差距的中位数从 1.32 降到 1.09，还有东西可看。美国斜率扣 0.5 个百分点，76% 变成 46%。
- 信用利差也有同样的毛病：BAA10Y 是 Baa 减美国 10 年期，美国国债一涨它自己就变宽。这种月份美国多赚 0.85%；换成 Baa 减 Aaa（里面没有国债），只有 0.26%（中位数 0.18%）。

**事后发现，影响最大的一条。** 瑞士和日本的 10 年期收益率不是月平均，是月末读数。证据有三：（1）2008–2021 年，这个月变动和上个月变动的相关，瑞士 −0.03、日本 0.00，其余七国 0.26 至 0.38；（2）它们和美国月末利率的相关（0.67、0.53）高于和美国月平均的（0.46、0.37），其余七国正相反；（3）日本期货和这条序列，按月末价算 0.84，按月平均价算 0.68，美国、英国、加拿大、德国正相反。同一个国家用月末减月平均，就有一年 5.1% 的假差异（用美国日数据算），和两国之间真实的差异一样大。所以凡是用到收益的地方改用七国（澳大利亚、加拿大、德国、法国、英国、瑞典、美国），斜率和名次仍用九国：斜率之差以百分点计，月末和月平均的差别（美国，标准差 0.14）比国家之间的差距小得多；对名次的影响没有单独算过。

## 3. Standard panels

**P1 输入核查。** 名次用到的月份没有缺口。3 个月利率长期不动的月份：日本 128 个、澳大利亚 28 个、瑞典 25 个，日本是零利率所致。3 个月利率一个月跳动超过 1.5 个百分点的有 15 次，最大是瑞典 1992-09 的 +6.92，是真实的汇率保卫战。美国斜率，第十个交易日和月末读，标准差 0.18，最大 1.15。瑞典 1992-09 的斜率 −8.94 造成了差距的最高点 8.34。

**P4 事件和时期。** 差距断点在 1994-05 和 2015-01。分时期（七国，波动已按美国日数据修正平滑）：

| 时期 | 共同部分 | 陡减平 | 10% 波动要几倍国债 | 利率不动时一年收到 |
|---|---|---|---|---|
| 1987–1992（六国） | 43% | 3.13 | 2.3 | 4.8% |
| 1993–1998 | 67% | 1.94 | 3.8 | 3.9% |
| 1999–2007 | 84% | 1.73 | 8.2 | 6.9% |
| 2008–2012 | 79% | 1.81 | 6.0 | 5.2% |
| 2013–2021 | 80% | 0.92 | 8.8 | 3.5% |
| 2022–2025-08 | 81% | 1.04 | 5.6 | 2.7% |

最后一列不是预期收益，只是利差本身。各种状态下差距变化不大（加息周期 1.55 对 1.50，高通胀 1.53 对 1.50），变的是各国走散的幅度。

**P5 轮动。** 九国利率变动的第一个共同因子占 71%，第二个 10%，主要是日本和瑞士，上面那条口径问题能解释一部分。每次站在最陡位置平均 11.6 个月，中位数 3 个月：多数很短，少数很长。

**P8 是不是换了名字的别的东西。** 名次相关：短期利率低 0.49，过去一年短期利率下降 0.17，10 年期利率水平 −0.07，过去一年 10 年期利率下降 −0.01。剩下的部分和股票同月的相关：美国 −0.36，法国 0.21，其余在 ±0.12 以内。和信用利差（BAA10Y）变动：美国 0.38，法国 −0.34；美国那个数含恒等式，见第 2 节。

**资产本身（不是这张卡的做法）。** 七国各拿 8 年久期，1987–2021 年 420 个月，调到 10% 波动：一年 5.8%（扣短期利率，不扣成本），夏普 0.58（月平均使它高估一到两成），最大跌幅 −34%，股市最差的 42 个月平均 +1.2%。其中利差只占 1.6 个点，其余来自利率下降。

## 4. Failure conditions

| 情形 | 代理 | 看到了什么（同月，没有按斜率分） |
|---|---|---|
| 全球利率急升 | 七国平均利率升幅最大的十分之一，42 个月 | 找到：各国分散从 0.89% 升到 1.27%。方向没有看 |
| 美元大涨 | `dollar_rally` | 没有找到，26 个月 |
| 波动率冲高、各国同步 | `vol_spike` | 没有找到，13 个月 |
| 欧元区违约风险 | 没有现成代理；用法国减德国的收益率 | 找到：2011-11 单月 −4.26%，平常一个月 0.38%。意大利、西班牙没有数据 |
| 股市最差的十分之一，43 个月（美国 36 个） | 八国股指平均 | 美国 +0.59%，瑞典 −0.36%，法国 −0.33%：做空美国会亏 |
| 股票和七国国债平均都跌，39 个月 | 同上加七国平均 | 美国 −0.07%，德国 +0.30%，澳大利亚 −0.45%：美国没有特别。按美国国债自己挑月份得 −0.48%，那是恒等式 |

## 5. Spec choices

建议第二位执行者只改一处，其余照计划第 4 节：

- **国家：** 用口径一致的七国，去掉瑞士和日本。起点不变，仍是 1986-12（六国齐），美国 1993-01 加入。
- **不改：** 用原始斜率排名，空一个月，不算滚动收益，同样的统计量，一次。
- **一定要并列给出（计划已写）：** 逐个去掉国家，尤其是美国；去掉 2011–12 年；分年代；把收到的利差和随后的利率变动分开。七国里 2002–2021 年美国 76% 的月份最陡、澳大利亚 77% 最平，同时成立 61%；去掉美国以后还剩什么，比总数更要紧。
- **交易：** 瑞典没有活跃的 10 年期期货，只作证据，不作仓位。法国（2012 年起）和澳大利亚的期货没有核对过的历史。

## 6. Economic case

能做的理由：付钱的人和原因清楚，名次慢、晚知道一个多月也不要紧，换国家少（77% 的月份不用换）。按 10% 波动、约 7.9 倍国债算，七国利差中位数一年 4.8%，成本 0.6% 至 1.5%，大头是每季换合约。和股票基本无关。

怀疑者会说四点。（1）2009–2018 年这是一个固定仓位，一次押注不是几十次；换成七国也一样（买美国、卖澳大利亚，80% 的月份）。（2）美国的名次靠口径：扣掉 0.5 个百分点，它在最陡一头的时间从 62% 掉到 49%，在最平一头升到 41%。（3）近十年差距只剩一半，杠杆却更大。（4）公开论文里，把所有国债一直拿着（夏普 0.74）比按利差互比（0.52）更好（Koijen 等 2018，未扣成本，没有重做）。

对底仓的意义：它不替代久期，也不是保险。七国里 2002–2021 年 76% 的月份它买美国国债，和底仓已有的久期同向；只有 4% 做空美国。股灾里买美国的一边会帮忙，股债齐跌时看不出美国和别国有差别。

## 7. Predictive looks

Predictive looks: 0

计划声明了一次（P7-1），没有运行。第二位执行者有权运行一次，条件是：计划先于数据提交、定义没有变、近似和期货的月相关在 0.9 以上、检验公平。第一条满足，后三条不满足，所以没有运行：

- **定义要变。** 计划写的是从六国到九国的全部国家；建议是七国。改国家是看过数据（没有看过后来的收益）以后做的，要先把新写法定下来。
- **照原样的九国不公平。** 日本的近似和期货只有 0.68；瑞士、日本是月末读数，和月平均相减，一年有约 5% 的假差异，而且月末读数比月平均晚半个月左右，“空一个月”对它们的意思也不同。
- **七国里只有四国核对过。** 美国、英国、加拿大、德国 0.96 至 0.98（德国 40 个月）；澳大利亚、法国、瑞典没有核对过的期货。

## 8. Conclusion

Recommendation: narrow
Reason: 付钱的人、压力和痕迹三环都成立，规模和成本没有推翻它；失败的是这张卡的国家选择。瑞士和日本的收益率是月末读数，和其余七国的月平均混在一起，会造出一年约 5% 的假差异，日本期货也对不上 10 年期利率。缩小到口径一致的七国（澳大利亚、加拿大、德国、法国、英国、瑞典、美国），声明的那一次检验才有意义，但国家变了，要先改写再运行。缩小范围没有解决固定仓位：七国里 2002–2021 年六成的月份是买美国、卖澳大利亚；去掉美国后如果归零，就关闭。
Concluded: 2026-12-24

**计划之外的改动和失误。**

- 计划写了用 DGS7 核对滚动收益，数据湖里没有这条序列，改用 DGS5（5 年到 10 年那一段）。计划写之前没有核对序列名。
- 计划把九条收益率都当成月平均，运行后才发现两条不是。
- `slope_is_futures_carry` 的按年中位数、`all_series_are_averages`、`seven_comparable` 都是事后加的，不算主要证据。
- `carry_above_cost` 第一次运行时，规模取自 2002–2021 年，利差取自 1986–2021 年，口径不一，得 6.8%；改成同一段以后九国是 5.3%，七国 4.8%。结论不变。
- 合约大小和最小跳动凭所知写下，没有联网核对。
- 复核时改正：股债齐跌那句话（恒等式）、信用紧张的图（同样的毛病）、页面上 t 值的说明（它已经考虑相邻月连着动，第一版说没有）、两条失败情形改用七国、七国的固定仓位写进结论。复核用自己写的程序从原始文件重算，先看结论里的数字全部对上。

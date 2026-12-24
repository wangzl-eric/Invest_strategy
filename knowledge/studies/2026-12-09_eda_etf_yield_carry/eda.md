# EDA — IDEA-083 ETF distribution-yield carry within asset class

*2026-12-09 (researcher ml-lit-basis, goal G87; plan c514174, amended 9a93852 before any data; two runs of `eda run`, the second adding two post-hoc checks) · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

> **Note 2026-12-24:** the pass chance and power numbers here were abolished on 2026-12-21 (DX165) and are history, not a reason. IDEA-083, reason in force: inside the US share classes a high payout only marks defensive funds, and only eight credit funds fit the idea.

## 1. Economic logic

The card says a fund's distribution yield is its carry, and that inside one class the high-yield side is paid for
bearing a risk the low-yield side sheds (Koijen, Moskowitz, Pedersen & Vrugt 2018). The data split the 94 ranked
funds in two:

- **Credit (8 funds): the risk side of the chain holds.** The high-yield side (PFF, HYG, EMLC) has more downside beta to SPY (within-
  class rank correlation +0.43, NW $t$ 5.6) and is the fallen side in equity bear markets (yield against drawdown
  −0.73 in `equity_bear` month-ends, −0.19 otherwise). This is the kind of risk the paper's premium is paid for; whether it was paid here was not read (corrected 2026-12-24).
- **US equity (50 funds): the chain is refuted.** The high-yield side is the *defensive* side: utilities, real
  estate, staples, value and dividend funds against software, internet, biotech, growth and momentum (P5). Its
  downside beta is lower, not higher (−0.51 in broad and style, $t$ −9.8; −0.30 in sectors and themes, $t$ −5.3),
  and in bear markets it has fallen less. A yield rank here is a low-beta and value tilt, a different premium with a
  different payer.
- **International equity (27 funds): no link to downside beta.** The yield ranks payout cultures (Australia, UK, Singapore, Europe
  high; Japan, Korea, Switzerland low), with no relation to downside beta (+0.02, $t$ 0.4). On dollar beta the sign is
  the expected negative one (−0.16, $t$ −4.4): the high-yield countries do fall when the dollar rises, so part of their
  yield is currency carry. (Corrected 2026-12-24: the first run set each day's dollar move beside the next day's returns
  and read +0.06.)
- **Rates (9 funds):** the yield ranks duration (TLT and ZROZ high, SHY and IEI low; rank correlation with trailing
  volatility 0.48 normally), the term premium that IDEA-049's cross-sectional screen already found ranked the wrong
  way. The card set this class's expected effect to zero.

So the risk side of the chain holds in only 8 of 94 names. Whether those funds also earn more was not tested: no look
was spent. Earlier use of the same input: G55 (2026-12-04,
`knowledge/studies/2026-12-04_afml_two_model/`) used a dividend yield per unit of volatility as one feature of an
ML timing model; its carry-and-value family sat near the noise band. That was a time-series feature, not this
within-class rank, and no signal-ledger row holds it.

## 2. Implications: results

*How to read the line on failure conditions below (note, 2026-12-23): "refuted" means the row's own line was crossed, and
some rows were asked the other way round. `fail_measurement` and `split_check` were refuted because specials and jumps at splits passed the line: both measurement problems are in the data.*

> Which day: `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** who_downside_beta (who), power_measured (returns).
> **Failure rows refuted by their own line (read each row for which way it was asked):** fail_dollar_rally (dollar_rally), fail_curve_inverted (curve_inverted), fail_measurement (measurement), split_check (measurement).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `who_downside_beta` | who | The high-yield side of each class bears more market risk (trailing downside beta to SPY) | pooled within-class rank correlation of the yield score with downside beta <= 0, or NW t < 1 | **refuted** — positive in credit and the US equity classes expected; rates set by the curve | pooled {'mean': -0.1577, 't': -4.3, 'n': 297}, by_class {'equity_us_broad_style': {'mean': -0.5108, 't': -9.8, 'n': 293}, 'equity_international': {'mean': 0.021, 't': 0.38, 'n': 297}, 'rates': {'mean': -0.0623, 't': -0.85, 'n': 267}, 'credit': {'mean': 0.4259, 't': 5.57, 'n': 210}, 'equity_us_sector_theme': {'mean': -0.2967, 't': -5.32, 'n': 297}} |
| `pressure_rank_persistence` | pressure | The income gap is persistent: the within-class yield rank at t and t+1 (and t+12) agree | pooled rank correlation at one month < 0.6 | holds — expected >= 0.8 at one month, >= 0.5 at twelve | pooled_lag1 {'mean': 0.9675, 't': 321.73, 'n': 296}, by_class_lag1 {'equity_us_broad_style': 0.976, 'equity_international': 0.96, 'rates': 0.946, 'credit': 0.966, 'equity_us_sector_theme': 0.98}, pooled_lag12 {'mean': 0.741, 't': 43.35, 'n': 285}, by_class_lag12 {'equity_us_broad_style': 0.884, 'equity_international': 0.649, 'rates': 0.62, 'credit': 0.843, 'equity_us_sector_theme': 0.799} |
| `trace_gap_widens_risk_off` | trace | The within-class yield gap widens in risk-off states (vol_spike, equity_bear) | no difference or narrower in risk-off | undecided — spread = mean yield of the class's top third minus its bottom third, in yield units | mean_relative_widening {'vol_spike': -0.024, 'equity_bear': 0.375}, classes_wider {'vol_spike': 2, 'equity_bear': 5}, by_class {'equity_us_broad_style': {'vol_spike': {'in': 0.0124, 'out': 0.0122, 'n_in': 18, 'n_out': 275}, 'equity_bear': {'in': 0.0154, 'out': 0.0119, 'n_in': 25, 'n_out': 268}}, 'equity_international': {'vol_spike': {'in': 0.0331, 'out': 0.0335, 'n_in': 18, 'n_out': 279}, 'equity_bear': {'in': 0.0532, 'out': 0.0316, 'n_in': 26, 'n_out': 271}}, 'rates': {'vol_spike': {'in': 0.0144, 'out': 0.0176, 'n_in': 17, 'n_out': 250}, 'equity_bear': {'in': 0.0207, 'out': 0.0172, 'n_in': 14, 'n_out': 253}}, 'credit': {'vol_spike': {'in': 0.0348, 'out': 0.0352, 'n_in': 15, 'n_out': 195}, 'equity_bear': {'in': 0.0453, 'out': 0.0344, 'n_in': 14, 'n_out': 196}}, 'equity_us_sector_theme': {'vol_spike': {'in': 0.0312, 'out': 0.0292, 'n_in': 18, 'n_out': 279}, 'equity_bear': {'in': 0.0389, 'out': 0.0283, 'n_in': 26, 'n_out': 271}}} |
| `p7_1_within_class_ic` (P7) | returns | Inside each class, the yield ranks the next 21 sessions (P7-1, pooled within-class rank IC) | IC <= 0; not run unless power_measured >= 0.20 (plan §4) | undecided — not run: power_measured under 0.20 (plan §4); no look spent | run False, p_table 0.245, method UP-29 rule set 3 screen table, theme104, cross_sectional: power_n7 at IC 0.015 = 0.245 (linear between studied ICs); n_trials 10 is past the largest studied count (7), so power_n7 overstates power, sigma_ic_table 0.007, p_base 0.099, power_measured 0.099, median_scored_names_to_2021_12 78, months_scored_to_2021_12 252 |
| `p7_2_vs_momentum` (P7) | returns | It beats the screen's baselines (P7-2, IC minus the universe-wide 12-1 rank's IC) | difference <= 0; read only if P7-1 ran and was positive | undecided — not run: P7-1 not run (plan §4); no look spent | run False, power_measured 0.099 |
| `fail_vol_spike` | failure:vol_spike | In a volatility spike the funds of a class move together (trailing 63-session pairwise correlation) | no difference between vol_spike and other month-ends | holds — average pairwise correlation inside the class, trailing 63 sessions | share_vol_spike_month_ends 0.058, classes_higher 4, by_class {'equity_us_broad_style': {'in': 0.8983, 'out': 0.8794, 'n_in': 18, 'n_out': 284}, 'equity_international': {'in': 0.6554, 'out': 0.5982, 'n_in': 18, 'n_out': 289}, 'rates': {'in': 0.6965, 'out': 0.7486, 'n_in': 17, 'n_out': 259}, 'credit': {'in': 0.385, 'out': 0.3459, 'n_in': 15, 'n_out': 205}, 'equity_us_sector_theme': {'in': 0.5383, 'out': 0.5133, 'n_in': 18, 'n_out': 289}} |
| `fail_equity_bear` | failure:equity_bear | In a long bear market the high-yield side is the distressed side (yield vs trailing 252-session drawdown) | no difference between equity_bear and other month-ends | undecided — Spearman of yield with drawdown: negative = high yield is the fallen side | share_equity_bear_month_ends 0.084, classes_more_negative 1, by_class {'equity_us_broad_style': {'in': 0.2224, 'out': 0.2116, 'n_in': 25, 'n_out': 267}, 'credit': {'in': -0.7321, 'out': -0.1915, 'n_in': 13, 'n_out': 196}, 'equity_us_sector_theme': {'in': 0.167, 'out': 0.0585, 'n_in': 26, 'n_out': 271}} |
| `fail_dollar_rally` | failure:dollar_rally | High-yield countries and local-currency debt lose in a dollar rally (yield vs trailing beta to the broad dollar) | rank correlation >= 0 in the international class | **refuted** — negative = the high-yield funds fall when the dollar rises | international {'mean': 0.0566, 't': 1.6, 'n': 237}, credit {'mean': -0.0829, 't': -0.96, 'n': 210}, EMLC_mean_centred_yield_rank 0.294, EMLC_mean_centred_dollar_beta_rank 0.005 |
| `fail_rates_rising` | failure:rates_rising | High-dividend US equity funds trade as bond proxies (yield vs trailing beta to daily DGS10 changes) | rank correlation >= 0 in the US equity classes | holds — negative = high-yield funds fall when the ten-year yield rises | by_class {'equity_us_broad_style': {'mean': -0.0704, 't': -1.01, 'n': 293}, 'equity_us_sector_theme': {'mean': -0.0455, 't': -0.86, 'n': 297}}, share_rates_rising_month_ends 0.123 |
| `fail_curve_inverted` | failure:curve_inverted | With an inverted curve the rates rank stops being a term-premium rank (yield vs trailing volatility) | no difference between curve_inverted and other month-ends | **refuted** — positive outside expected, lower or negative inside | rates_yield_vs_vol {'in': 0.6524, 'out': 0.4839, 'n_in': 36, 'n_out': 231} |
| `fail_post_2021` | failure:post_2021 | Crowding after publication; only the count is read | — (count only) | undecided — count only (plan) | post_2021_month_ends 57, scored_names {'equity_us_broad_style': {'2021-12': 11, '2025-09': 11}, 'equity_international': {'2021-12': 27, '2025-09': 27}, 'rates': {'2021-12': 9, '2025-09': 9}, 'credit': {'2021-12': 8, '2025-09': 8}, 'equity_us_sector_theme': {'2021-12': 39, '2025-09': 39}} |
| `fail_measurement` | failure:measurement | Specials are rare enough that the yield reads the carry (share of ranked fund-months with a special in the window) | over 10% of fund-months in a class | **refuted** — a special = a payment over 3x the median of the fund's previous 8 payments | share_with_special {'equity_us_broad_style': 0.0092, 'equity_international': 0.1208, 'rates': 0.072, 'credit': 0.119, 'equity_us_sector_theme': 0.111}, classes_over_10pct ['equity_international', 'credit', 'equity_us_sector_theme'] |
| `coverage_by_year_class` | failure:coverage | The distribution data cover the theme pool (theme stop condition: at least half of the 104 with 12 months of history in the train window) | under half of the 104 at 2021-12-31 | holds — a fund counts once it has 12 months of price history; no payment gives a yield of 0 | share_of_104_at_2021_12 1, funds_with_no_action_rows ['CPER', 'GLD', 'GSG', 'PALL', 'PPLT', 'WEAT'], by_year_end {'2000-12-29': {'equity_us_broad_style': 0, 'equity_international': 0, 'rates': 0, 'credit': 0, 'commodities': 0, 'equity_us_sector_theme': 0, 'ranked_94': 0, 'all_104': 0}, '2001-12-31': {'equity_us_broad_style': 6, 'equity_international': 15, 'rates': 0, 'credit': 0, 'commodities': 0, 'equity_us_sector_theme': 11, 'ranked_94': 32, 'all_104': 32}, '2002-12-31': {'equity_us_broad_style': 6, 'equity_international': 17, 'rates': 0, 'credit': 0, 'commodities': 0, 'equity_us_sector_theme': 13, 'ranked_94': 36, 'all_104': 36}, '2003-12-31': {'equity_us_broad_style': 6, 'equity_international': 17, 'rates': 3, 'credit': 1, 'commodities': 0, 'equity_us_sector_theme': 13, 'ranked_94': 39, 'all_104': 40}, '2004-12-31': {'equity_us_broad_style': 7, 'equity_international': 19, 'rates': 5, 'credit': 1, 'commodities': 0, 'equity_us_sector_theme': 13, 'ranked_94': 44, 'all_104': 45}, '2005-12-30': {'equity_us_broad_style': 7, 'equity_international': 20, 'rates': 5, 'credit': 1, 'commodities': 1, 'equity_us_sector_theme': 15, 'ranked_94': 47, 'all_104': 49}, '2006-12-29': {'equity_us_broad_style': 7, 'equity_international': 21, 'rates': 5, 'credit': 1, 'commodities': 1, 'equity_us_sector_theme': 17, 'ranked_94': 50, 'all_104': 52}, '2007-12-31': {'equity_us_broad_style': 7, 'equity_international': 21, 'rates': 5, 'credit': 1, 'commodities': 4, 'equity_us_sector_theme': 27, 'ranked_94': 60, 'all_104': 65}, '2008-12-31': {'equity_us_broad_style': 7, 'equity_international': 21, 'rates': 8, 'credit': 4, 'commodities': 6, 'equity_us_sector_theme': 29, 'ranked_94': 69, 'all_104': 75}, '2009-12-31': {'equity_us_broad_style': 7, 'equity_international': 22, 'rates': 8, 'credit': 4, 'commodities': 6, 'equity_us_sector_theme': 30, 'ranked_94': 71, 'all_104': 77}, '2010-12-31': {'equity_us_broad_style': 7, 'equity_international': 23, 'rates': 9, 'credit': 5, 'commodities': 6, 'equity_us_sector_theme': 31, 'ranked_94': 75, 'all_104': 81}, '2011-12-30': {'equity_us_broad_style': 7, 'equity_international': 24, 'rates': 9, 'credit': 6, 'commodities': 8, 'equity_us_sector_theme': 35, 'ranked_94': 81, 'all_104': 89}, '2012-12-31': {'equity_us_broad_style': 9, 'equity_international': 24, 'rates': 9, 'credit': 8, 'commodities': 10, 'equity_us_sector_theme': 36, 'ranked_94': 86, 'all_104': 96}, '2013-12-31': {'equity_us_broad_style': 9, 'equity_international': 25, 'rates': 9, 'credit': 8, 'commodities': 10, 'equity_us_sector_theme': 37, 'ranked_94': 88, 'all_104': 98}, '2014-12-31': {'equity_us_broad_style': 11, 'equity_international': 26, 'rates': 9, 'credit': 8, 'commodities': 10, 'equity_us_sector_theme': 37, 'ranked_94': 91, 'all_104': 101}, '2015-12-31': {'equity_us_broad_style': 11, 'equity_international': 26, 'rates': 9, 'credit': 8, 'commodities': 10, 'equity_us_sector_theme': 37, 'ranked_94': 91, 'all_104': 101}, '2016-12-30': {'equity_us_broad_style': 11, 'equity_international': 27, 'rates': 9, 'credit': 8, 'commodities': 10, 'equity_us_sector_theme': 38, 'ranked_94': 93, 'all_104': 103}, '2017-12-29': {'equity_us_broad_style': 11, 'equity_international': 27, 'rates': 9, 'credit': 8, 'commodities': 10, 'equity_us_sector_theme': 39, 'ranked_94': 94, 'all_104': 104}, '2018-12-31': {'equity_us_broad_style': 11, 'equity_international': 27, 'rates': 9, 'credit': 8, 'commodities': 10, 'equity_us_sector_theme': 39, 'ranked_94': 94, 'all_104': 104}, '2019-12-31': {'equity_us_broad_style': 11, 'equity_international': 27, 'rates': 9, 'credit': 8, 'commodities': 10, 'equity_us_sector_theme': 39, 'ranked_94': 94, 'all_104': 104}, '2020-12-31': {'equity_us_broad_style': 11, 'equity_international': 27, 'rates': 9, 'credit': 8, 'commodities': 10, 'equity_us_sector_theme': 39, 'ranked_94': 94, 'all_104': 104}, '2021-12-31': {'equity_us_broad_style': 11, 'equity_international': 27, 'rates': 9, 'credit': 8, 'commodities': 10, 'equity_us_sector_theme': 39, 'ranked_94': 94, 'all_104': 104}, '2022-12-30': {'equity_us_broad_style': 11, 'equity_international': 27, 'rates': 9, 'credit': 8, 'commodities': 10, 'equity_us_sector_theme': 39, 'ranked_94': 94, 'all_104': 104}, '2023-12-29': {'equity_us_broad_style': 11, 'equity_international': 27, 'rates': 9, 'credit': 8, 'commodities': 10, 'equity_us_sector_theme': 39, 'ranked_94': 94, 'all_104': 104}, '2024-12-31': {'equity_us_broad_style': 11, 'equity_international': 27, 'rates': 9, 'credit': 8, 'commodities': 10, 'equity_us_sector_theme': 39, 'ranked_94': 94, 'all_104': 104}, '2025-09-30': {'equity_us_broad_style': 11, 'equity_international': 27, 'rates': 9, 'credit': 8, 'commodities': 10, 'equity_us_sector_theme': 39, 'ranked_94': 94, 'all_104': 104}} |
| `pit_ex_date` | failure:pit | The action dates are ex-dates: the as-traded close falls by about the payment on the date, not the day before | pooled slope on the date outside [-1.5, -0.5], or the day before outside [-0.3, 0.3] | holds — slope of the close-to-close return on the payment over the prior close (through the origin) | payments 8242, slope_on_date -0.97, slope_day_before -0.031, median_payment_over_prior_close 0.00364 |
| `noise_capital_gains` | failure:measurement | Capital-gains distributions are a small share of the window's distributions (they are excluded from the score) | — (reported; the score excludes them) | undecided — reported | mean_share_by_class {'equity_us_broad_style': 0.0, 'equity_international': 0.0, 'rates': 0.0, 'credit': 0.0, 'equity_us_sector_theme': 0.0}, by_year {2000: nan, 2001: 0.0, 2002: 0.0, 2003: 0.0, 2004: 0.0, 2005: 0.0, 2006: 0.0, 2007: 0.0, 2008: 0.0, 2009: 0.0, 2010: 0.0, 2011: 0.0, 2012: 0.0, 2013: 0.0, 2014: 0.0, 2015: 0.0, 2016: 0.0, 2017: 0.0, 2018: 0.0, 2019: 0.0, 2020: 0.0, 2021: 0.0, 2022: 0.0, 2023: 0.0, 2024: 0.0, 2025: 0.0} |
| `noise_specials` | failure:measurement | Specials by class and year | — (reported; over 10% of fund-months in a class is a warning, see fail_measurement) | undecided — reported | specials_by_class {'equity_us_sector_theme': 121, 'credit': 19, 'equity_international': 89, 'rates': 18, 'equity_us_broad_style': 2}, by_class_year {'equity_us_sector_theme': {2020: 11, 2021: 10, 2018: 6, 2019: 4, 2022: 6, 2023: 3, 2017: 3, 2012: 7, 2024: 5, 2013: 2, 2016: 3, 2015: 5, 2011: 4, 2006: 3, 2014: 7, 2001: 5, 2004: 2, 2005: 2, 2007: 4, 2008: 10, 2009: 8, 2010: 7, 2000: 1, 2002: 2, 2003: 1}, 'credit': {2011: 1, 2012: 1, 2013: 2, 2014: 1, 2015: 1, 2016: 1, 2017: 1, 2018: 1, 2019: 1, 2020: 1, 2021: 1, 2022: 6, 2007: 1}, 'equity_international': {2003: 3, 2004: 4, 2012: 2, 2013: 3, 2024: 3, 2006: 5, 2007: 6, 1998: 3, 1999: 7, 2000: 10, 2008: 5, 2014: 2, 2018: 5, 2019: 4, 2016: 4, 2017: 4, 2021: 5, 2022: 5, 2023: 2, 2002: 1, 2015: 1, 2005: 2, 2009: 1, 2010: 1, 2011: 1}, 'rates': {2009: 2, 2010: 1, 2014: 4, 2015: 1, 2003: 1, 2021: 1, 2011: 2, 2019: 2, 2020: 1, 2022: 1, 2025: 2}, 'equity_us_broad_style': {2012: 1, 2022: 1}} |
| `noise_frequency` | failure:measurement | Payment frequency per fund (monthly, quarterly, semiannual, annual, none) | — (reported) | undecided — reported | modal_frequency_by_class {'equity_us_broad_style': {'quarterly': 11}, 'equity_international': {'semiannual': 20, 'annual': 6, 'quarterly': 1}, 'rates': {'monthly': 8, 'quarterly': 1}, 'credit': {'monthly': 8}, 'equity_us_sector_theme': {'quarterly': 24, 'annual': 11, 'none': 2, 'semiannual': 2}}, share_zero_yield {'equity_us_broad_style': 0.0, 'equity_international': 0.0176, 'rates': 0.0, 'credit': 0.0, 'equity_us_sector_theme': 0.0507} |
| `noise_tips_accrual` | failure:measurement | TIP's inflation accrual makes its yield swing against the rates class | — (reported; TIP stays in) | undecided — reported | year_end {'2004': {'TIP': 0.0392, 'rates_median': 0.0374}, '2005': {'TIP': 0.0598, 'rates_median': 0.0437}, '2006': {'TIP': 0.0432, 'rates_median': 0.0432}, '2007': {'TIP': 0.0425, 'rates_median': 0.0429}, '2008': {'TIP': 0.0694, 'rates_median': 0.0362}, '2009': {'TIP': 0.0389, 'rates_median': 0.0375}, '2010': {'TIP': 0.025, 'rates_median': 0.0374}, '2011': {'TIP': 0.041, 'rates_median': 0.0317}, '2012': {'TIP': 0.0222, 'rates_median': 0.0222}, '2013': {'TIP': 0.0115, 'rates_median': 0.0178}, '2014': {'TIP': 0.0167, 'rates_median': 0.02}, '2015': {'TIP': 0.0034, 'rates_median': 0.0245}, '2016': {'TIP': 0.0148, 'rates_median': 0.0221}, '2017': {'TIP': 0.0207, 'rates_median': 0.0223}, '2018': {'TIP': 0.0271, 'rates_median': 0.0263}, '2019': {'TIP': 0.0175, 'rates_median': 0.0222}, '2020': {'TIP': 0.0117, 'rates_median': 0.015}, '2021': {'TIP': 0.0428, 'rates_median': 0.015}, '2022': {'TIP': 0.0696, 'rates_median': 0.0231}, '2023': {'TIP': 0.0273, 'rates_median': 0.0299}, '2024': {'TIP': 0.0252, 'rates_median': 0.0374}} |
| `split_check` | failure:measurement | Per-share amounts are continuous across splits once restated | a jump over 50% at a split (median of 4 payments after over 4 before, restated) | **refuted** — restated = each payment before the split divided by the split ratio | splits_checked 36, jumps_over_50pct ['COPX', 'EEM', 'EFA', 'EWT', 'GDXJ', 'IHI', 'LIT', 'OIH', 'OIH', 'URA', 'XBI'], rows [{'symbol': 'AMLP', 'date': '2020-05-18', 'ratio': 0.2, 'after_over_before': 0.73}, {'symbol': 'COPX', 'date': '2015-11-18', 'ratio': 0.3333333333333333, 'after_over_before': 0.32}, {'symbol': 'EEM', 'date': '2005-06-09', 'ratio': 3.0, 'after_over_before': 6.76}, {'symbol': 'EEM', 'date': '2008-07-24', 'ratio': 3.0, 'after_over_before': 0.55}, {'symbol': 'EFA', 'date': '2005-06-09', 'ratio': 3.0, 'after_over_before': 2.47}, {'symbol': 'EMLC', 'date': '2018-10-26', 'ratio': 0.5, 'after_over_before': 1.03}, {'symbol': 'EWI', 'date': '2016-11-07', 'ratio': 0.5, 'after_over_before': 0.97}, {'symbol': 'EWJ', 'date': '2016-11-07', 'ratio': 0.25, 'after_over_before': 1.39}, {'symbol': 'EWS', 'date': '2016-11-07', 'ratio': 0.5, 'after_over_before': 1.32}, {'symbol': 'EWT', 'date': '2016-11-07', 'ratio': 0.5, 'after_over_before': 1.79}, {'symbol': 'EWU', 'date': '2016-11-07', 'ratio': 0.5, 'after_over_before': 1.01}, {'symbol': 'EZA', 'date': '2008-07-24', 'ratio': 2.0, 'after_over_before': 0.74}, {'symbol': 'FXI', 'date': '2008-07-24', 'ratio': 3.0, 'after_over_before': 0.55}, {'symbol': 'GDXJ', 'date': '2013-07-01', 'ratio': 0.25, 'after_over_before': 0.02}, {'symbol': 'IHI', 'date': '2021-07-19', 'ratio': 6.0, 'after_over_before': 0.42}, {'symbol': 'IJH', 'date': '2005-06-09', 'ratio': 2.0, 'after_over_before': 1.23}, {'symbol': 'IJH', 'date': '2024-02-22', 'ratio': 5.0, 'after_over_before': 0.96}, {'symbol': 'ILF', 'date': '2008-07-24', 'ratio': 5.0, 'after_over_before': 0.61}, {'symbol': 'ITA', 'date': '2020-12-07', 'ratio': 2.0, 'after_over_before': 0.79}, {'symbol': 'IWM', 'date': '2005-06-09', 'ratio': 2.0, 'after_over_before': 1.03}, {'symbol': 'IWN', 'date': '2005-06-09', 'ratio': 3.0, 'after_over_before': 0.99}, {'symbol': 'IYR', 'date': '2005-06-09', 'ratio': 2.0, 'after_over_before': 1.01}, {'symbol': 'IYT', 'date': '2024-03-07', 'ratio': 4.0, 'after_over_before': 0.88}, {'symbol': 'KIE', 'date': '2017-11-30', 'ratio': 3.0, 'after_over_before': 1.24}, {'symbol': 'LIT', 'date': '2015-11-18', 'ratio': 0.5, 'after_over_before': 3.74}, {'symbol': 'OIH', 'date': '2012-02-14', 'ratio': 3.0, 'after_over_before': 24.48}, {'symbol': 'OIH', 'date': '2020-04-15', 'ratio': 0.05, 'after_over_before': 0.31}, {'symbol': 'RSP', 'date': '2006-04-27', 'ratio': 4.0, 'after_over_before': 1.16}, {'symbol': 'SCHD', 'date': '2024-10-11', 'ratio': 3.0, 'after_over_before': 1.04}, {'symbol': 'SMH', 'date': '2023-05-05', 'ratio': 2.0, 'after_over_before': 1.14}, {'symbol': 'URA', 'date': '2013-05-16', 'ratio': 0.3333333333333333, 'after_over_before': 0.49}, {'symbol': 'URA', 'date': '2015-11-18', 'ratio': 0.5, 'after_over_before': 0.57}, {'symbol': 'XBI', 'date': '2015-09-11', 'ratio': 3.0, 'after_over_before': 0.35}, {'symbol': 'XLF', 'date': '2016-09-19', 'ratio': 1.231, 'after_over_before': 1.03}, {'symbol': 'XOP', 'date': '2020-03-30', 'ratio': 0.25, 'after_over_before': 0.9}, {'symbol': 'XRT', 'date': '2015-09-11', 'ratio': 2.0, 'after_over_before': 1.27}] |
| `power_measured` | returns | Pass probability at the measured breadth, against the screen's baselines (plan §6) | power_measured < 0.20 | **refuted** — P_measured = min(P_table, Phi((IC_prior - 0.024) / sigma)); descriptive, no forward return read | p_table 0.245, method UP-29 rule set 3 screen table, theme104, cross_sectional: power_n7 at IC 0.015 = 0.245 (linear between studied ICs); n_trials 10 is past the largest studied count (7), so power_n7 overstates power, sigma_ic_table 0.007, p_base 0.099, power_measured 0.099, median_scored_names_to_2021_12 78, months_scored_to_2021_12 252 |

*Post hoc (added after the plan; not primary evidence):*

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `posthoc_split_basis` | failure:measurement | POST HOC: the jumps split_check found are real changes in payments, not amounts in the wrong per-share basis (the close falls by about the recorded payment both before and after each split) | the pooled close-drop slope on the payments in the two years before a split is outside [-1.5, -0.5] | **refuted** — one fund's slope over a few payments is noisy (a day's return is several times a payment); read the count | splits 37, before_outside_band ['EEM', 'EEM', 'EFA', 'EZA', 'FXI', 'IGV', 'IHI', 'IJH', 'ITA', 'IWM', 'IWN', 'IYT', 'KIE', 'OIH', 'RSP', 'SMH', 'XBI', 'XLF', 'XOP'], rows [{'symbol': 'AMLP', 'date': '2020-05-18', 'before': -1.0, 'n_before': 8, 'after': -1.16, 'n_after': 8}, {'symbol': 'COPX', 'date': '2015-11-18', 'before': -0.71, 'n_before': 2, 'after': -0.8, 'n_after': 2}, {'symbol': 'EEM', 'date': '2005-06-09', 'before': -0.08, 'n_before': 3, 'after': -0.32, 'n_after': 2}, {'symbol': 'EEM', 'date': '2008-07-24', 'before': 0.21, 'n_before': 3, 'after': -0.91, 'n_after': 5}, {'symbol': 'EFA', 'date': '2005-06-09', 'before': -0.42, 'n_before': 3, 'after': -1.03, 'n_after': 2}, {'symbol': 'EMLC', 'date': '2018-10-26', 'before': -1.18, 'n_before': 24, 'after': -0.84, 'n_after': 24}, {'symbol': 'EWI', 'date': '2016-11-07', 'before': -0.93, 'n_before': 4, 'after': -1.11, 'n_after': 4}, {'symbol': 'EWJ', 'date': '2016-11-07', 'before': -0.66, 'n_before': 4, 'after': -1.75, 'n_after': 4}, {'symbol': 'EWS', 'date': '2016-11-07', 'before': -0.65, 'n_before': 4, 'after': -1.18, 'n_after': 4}, {'symbol': 'EWT', 'date': '2016-11-07', 'before': -0.72, 'n_before': 2, 'after': -1.3, 'n_after': 2}, {'symbol': 'EWU', 'date': '2016-11-07', 'before': -0.68, 'n_before': 4, 'after': -1.35, 'n_after': 4}, {'symbol': 'EZA', 'date': '2008-07-24', 'before': -0.23, 'n_before': 3, 'after': -0.23, 'n_after': 4}, {'symbol': 'FXI', 'date': '2008-07-24', 'before': -0.01, 'n_before': 3, 'after': -1.47, 'n_after': 4}, {'symbol': 'GDXJ', 'date': '2013-07-01', 'before': -0.88, 'n_before': 2, 'after': -10.79, 'n_after': 1}, {'symbol': 'IGV', 'date': '2024-03-07', 'before': -359.4, 'n_before': 2, 'after': None, 'n_after': 0}, {'symbol': 'IHI', 'date': '2021-07-19', 'before': 2.34, 'n_before': 9, 'after': -3.45, 'n_after': 9}, {'symbol': 'IJH', 'date': '2005-06-09', 'before': -0.95, 'n_before': 10, 'after': -0.79, 'n_after': 8}, {'symbol': 'IJH', 'date': '2024-02-22', 'before': -2.48, 'n_before': 8, 'after': -1.92, 'n_after': 7}, {'symbol': 'ILF', 'date': '2008-07-24', 'before': -0.53, 'n_before': 3, 'after': -2.32, 'n_after': 6}, {'symbol': 'ITA', 'date': '2020-12-07', 'before': 3.8, 'n_before': 9, 'after': -2.73, 'n_after': 8}, {'symbol': 'IWM', 'date': '2005-06-09', 'before': 0.26, 'n_before': 9, 'after': 0.31, 'n_after': 8}, {'symbol': 'IWN', 'date': '2005-06-09', 'before': -0.28, 'n_before': 9, 'after': -0.05, 'n_after': 8}, {'symbol': 'IYR', 'date': '2005-06-09', 'before': -1.23, 'n_before': 8, 'after': -0.89, 'n_after': 8}, {'symbol': 'IYT', 'date': '2024-03-07', 'before': -3.17, 'n_before': 8, 'after': -1.02, 'n_after': 7}, {'symbol': 'KIE', 'date': '2017-11-30', 'before': -1.82, 'n_before': 8, 'after': -0.97, 'n_after': 8}, {'symbol': 'LIT', 'date': '2015-11-18', 'before': -1.31, 'n_before': 2, 'after': -0.86, 'n_after': 2}, {'symbol': 'OIH', 'date': '2012-02-14', 'before': -3.03, 'n_before': 51, 'after': -1.48, 'n_after': 2}, {'symbol': 'OIH', 'date': '2020-04-15', 'before': -0.98, 'n_before': 2, 'after': -3.12, 'n_after': 2}, {'symbol': 'RSP', 'date': '2006-04-27', 'before': -0.39, 'n_before': 8, 'after': 0.61, 'n_after': 8}, {'symbol': 'SCHD', 'date': '2024-10-11', 'before': -1.46, 'n_before': 8, 'after': -1.23, 'n_after': 4}, {'symbol': 'SMH', 'date': '2023-05-05', 'before': -2.11, 'n_before': 2, 'after': 1.68, 'n_after': 2}, {'symbol': 'URA', 'date': '2013-05-16', 'before': -0.97, 'n_before': 1, 'after': -1.12, 'n_after': 2}, {'symbol': 'URA', 'date': '2015-11-18', 'before': -1.12, 'n_before': 2, 'after': -1.04, 'n_after': 2}, {'symbol': 'XBI', 'date': '2015-09-11', 'before': -2.61, 'n_before': 8, 'after': 0.91, 'n_after': 8}, {'symbol': 'XLF', 'date': '2016-09-19', 'before': -2.5, 'n_before': 8, 'after': -1.18, 'n_after': 7}, {'symbol': 'XOP', 'date': '2020-03-30', 'before': -5.96, 'n_before': 8, 'after': -3.06, 'n_after': 8}, {'symbol': 'XRT', 'date': '2015-09-11', 'before': -0.94, 'n_before': 8, 'after': -2.48, 'n_after': 8}] |
| `posthoc_capital_gains_in_dividends` | failure:measurement | POST HOC: the vendor folds capital-gains distributions into dividends (no capital_gain rows), so specials are mostly year-end gains distributions | capital_gain rows exist for the ranked funds, or under half of the specials are in December | holds — a year-end special in an equity fund is usually a capital-gains distribution | capital_gain_rows_ranked 0, specials 249, share_of_specials_in_december 0.546 |
<!-- eda-checks:end -->

> **Corrected 2026-12-24 (the table above is the first run):** it dated the dollar index and the ten-year yield one day late. On their own days `fail_dollar_rally` holds instead of being refuted (rank correlation −0.16 in international equity, −0.44 in credit) and `fail_rates_rising` holds more clearly (−0.36 and −0.14). The close does not rest on these two rows.

## 3. Standard panels

Numbers from `data/panels.json` (computed after run 2 by `checks.py panels`, the same code, descriptive only; no
check was run again) and `eda_results.json`. Figures: [coverage by class](figures/coverage_by_class.png),
[median yield by class](figures/median_yield_by_class.png), [yield gap by class](figures/yield_gap_by_class.png).

- **P1 signal and input audit:**
  - Coverage holds: all 104 theme ETFs have 12 months of history at 2021-12-31, so the theme's stop condition
    (under half) does not bind. Scored funds rise from 32 (2001) to 94 (2017-12 on); the median month to 2021-12
    has 78.
  - The nine commodity funds that pay no cash are not ranked (CPER, GLD, GSG, PALL, PPLT, SLV, UNG, USO, WEAT).
  - The dates are ex-dates (`pit_ex_date`). On 8,242 payments the as-traded close falls by 0.97 times the payment
    on the date and moves 0.03 times it the day before.
    *Intuition:* if a fund pays 0.36% of its price (the median payment), its close should drop about 0.36% that
    morning. A slope near −1 on the date and near 0 the day before says the dates are when the payment leaves the
    price, so the yield at $t$ uses only what was known at $t$.
  - The lake's total-return index is built from these same payments (implied over recorded = 1.000 on every
    payment), so it cannot check them. The close drop above is the independent check.
  - Median 12-month yield: credit 4.87%, rates 2.55%, international 2.34%, US broad and style 1.54%, US sectors
    and themes 1.44%.
  - Payment frequency: rates and credit monthly; US equity quarterly (11 sector and theme funds annual, 2 none);
    international mostly semiannual (20) or annual (6). Zero-yield fund-months: 5.1% of sectors and themes, 1.8%
    of international.
  - Splits: dividends are per as-traded share (SCHD 0.755 before its 3-for-1 split, 0.265 after), so the score
    restates each payment by the splits after it. `split_check` finds 11 of 36 splits with a jump over 50% across
    the split. The post-hoc basis test could not separate a data issue from real changes:
    - 19 of 37 pre-split windows have a close-drop slope outside [−1.5, −0.5];
    - each window holds only 2 to 8 payments, and a day's return is several times a payment;
    - most of these splits are before 2009.
    So the yield of the 12 months after those splits is uncertain for those funds.
- **P4 events, regimes and change over time:**
  - Share of month-ends from 2000 to 2025-09 in each proxy: `vol_spike` 5.8%, `equity_bear` 8.4%, `dollar_rally`
    10.7%, `rates_rising` 12.3%, `curve_inverted` 15.2%, `post_2021` 18.4%.
  - Mean yield gap, top third minus bottom third inside the class: credit 3.52 points, international 3.35,
    sectors and themes 2.93, rates 1.74, broad and style 1.22.
  - The gap widens in every class in `equity_bear` (+38% on average) but not in `vol_spike` (−2%).
  - International's gap of about 20 points in 2001 comes from the year-2000 specials (10 that year), which are
    most likely capital-gains distributions (§4, measurement).
- **P5 multi-asset rotation:** the score holds the same funds for years. Mean month-to-month change of the centred
  rank is 0.025 to 0.045, and the one-month rank correlation is 0.97.
  - Top thirds: SCHD and IWD; XLU and IYR; EWA and EWU; PFF, EMLC and HYG; ZROZ and TLT.
  - Bottom thirds: IWO and MTUM; FDN, IGV and XBI; EWJ and EWY; LQD and FLOT; IEI and SHY.
  - A within-class yield book would be long value, defensive, high-payout countries, credit risk and duration,
    and short growth, low-payout countries and short bonds.
- **P8 redundancy** (mean per-date rank correlation with the score, NW $t$):
  - universe-wide 12-1 momentum −0.07 ($t$ −1.8);
  - universe-wide inverse volatility +0.14 ($t$ 3.5);
  - within-class 12-1 momentum (IDEA-072) −0.08 ($t$ −1.7);
  - within-class five-year past return (IDEA-062) −0.10 ($t$ −2.2).

  The residual share is 0.81: 81% of the score's cross-sectional variation is not explained by these four and the
  class dummies.
  *Intuition:* a residual share of 1 would be a new score and 0 a relabelled old one. At 0.81 the yield rank is
  mostly its own thing, with a lean toward the low-volatility side that the inverse-volatility baseline already
  holds.
- **P3 tails (on trailing data):** the downside beta in `who_downside_beta`. *Intuition:* the beta to SPY measured
  only on days SPY falls, over the past 252 sessions. It asks who loses when the market loses, which is the risk
  a carry premium should pay for.

## 4. Failure conditions

Each failure condition, with its proxy from `alpha_research/signals/regimes.py`:

- `vol_spike` (5.8% of month-ends): funds inside a class move together more in a spike in 4 of 5 classes.
  - Trailing 63-session average pairwise correlation: international 0.66 against 0.60; credit 0.39 against 0.35;
    rates lower, 0.70 against 0.75.
  - The yield gap does not widen in spikes, so the spike hits the whole class, not its high-yield side.
  - **Found** (co-movement), but it does not single out the carry side.
- `equity_bear` (8.4%):
  - In credit the high-yield side is the fallen side (yield against drawdown −0.73 inside, −0.19 outside).
  - In the two US equity classes the high-yield side has fallen *less* (+0.22 against +0.21; +0.17 against +0.06).
  - **Found in credit, reversed in US equity.**
- `dollar_rally` (10.7%): in international equity the high-yield countries have more negative dollar beta (−0.16, $t$
  −4.4, in both halves), and so do the high-yield credit funds (−0.44, $t$ −6.8). EMLC sits high in credit's yield rank
  (mean centred rank +0.29) and low on dollar beta (−0.47). **Found.** (Corrected 2026-12-24: the first run dated the
  dollar one day late and read +0.06, not found.)
- `rates_rising` (12.3%): high-yield US equity funds lean toward falling when the ten-year yield rises (−0.36, $t$ −4.3
  in broad and style; −0.14, $t$ −1.9 in sectors and themes). **Found.** (Corrected 2026-12-24: the first run dated the
  yield one day late and read −0.07 and −0.05, found weak.)
- `curve_inverted` (15.2%): in rates the yield ranks duration more tightly when the curve is inverted (rank
  correlation with trailing volatility 0.65 against 0.48), not less. The trailing 12-month yield lags the curve.
  **Not found.**
- `post_2021`: 57 month-ends to 2025-09, 94 funds scored throughout. Count only.
- Measurement (not measurable by a regimes.py proxy):
  - The vendor folds capital-gains distributions into dividends: 0 capital-gains rows for the 94 funds (post
    hoc).
  - 249 payments are over 3 times the fund's recent median, 55% of them in December.
  - A fund-month whose 12-month window holds such a payment is 12.1% of international, 11.9% of credit and 11.1%
    of sectors and themes: **over the plan's 10% warning line in three classes**.
  - TIP's yield swings with inflation accruals: 4.28% at 2021 year-end and 6.96% at 2022 year-end, against rates
    medians of 1.50% and 2.31%. Its 2015 yield was 0.34%.
  - Return of capital is not marked and stays unmeasured.

## 5. Spec choices

No spec is recommended (section 8). If the lead orders one anyway, the carded choices stand:
- 94 funds in five classes, commodities not ranked;
- trailing 12-month cash distributions over the as-traded close;
- centred rank inside class, 21 sessions, monthly rebalance;
- `gate_rules: 3`, `n_trials` 10 (no look was spent).

The measurement warning above would need a decision first. With capital gains folded in, the score counts
year-end gains as yield in three classes.

## 6. Prior and power

- Written prior: pooled within-class rank IC 0.015 (range 0.008 to 0.025), on the card.
- `power_measured` (plan §6):
  - $P_{\text{table}}$ = 0.245 (`lead power --test screen --universe theme104 --scope cross_sectional --ic 0.015
    --n-trials 10 --gate-rules 3`). It is an upper reading: 10 trials is past the table's 7. The median training
    month scores 78 funds in five classes, against the table's 104 in one cross-section.
  - $P_{\text{base}} = \Phi((0.015 - 0.024)/0.007)$ = 0.099. The 0.007 is the table's run-to-run standard
    deviation of the mean IC at theme104.
  - $P_{\text{measured}} = \min$ = **0.099**, under 0.20.
- *Intuition:* the screen asks this score's average IC to beat what 12-1 momentum and inverse volatility already
  score on the same funds, about 0.024. A true 0.015 measured with a noise of about 0.007 lands above 0.024 about
  one time in ten.
- One-sign check: the score is long and short inside each class by construction (centred rank, no net class bet),
  so a positive read could not come from the market's drift.

## 7. Predictive looks

Predictive looks: 0

The plan's run rule (§4) held both looks: `power_measured` is 0.099, under 0.20. No signal-ledger row was written;
the family `carry` still holds 9 rows.

## 8. Conclusion

Recommendation: close
Reason: The pass probability at the written prior is 0.099 against the screen's baselines (0.245 on the table
alone), under the 0.20 line, so no look was spent. The data refute the chain where most of the names are: in the
two US equity classes (50 of 94 funds) the high-yield side is the defensive, low-downside-beta side (rank
correlation −0.51 and −0.30), a low-beta and value tilt rather than a paid risk, and in international equity it
has no link to downside beta. The carry chain holds only in credit (8 funds, +0.43), which is too narrow
to power a screen; capital-gains distributions folded into dividends also push three classes over the
measurement warning line. What could reopen it: published fund-level evidence for a prior of 0.03 or more, or the
owner's rule on the baseline comparison for within-class specs (PP-049, PP-090).
Concluded: 2026-12-09
Lead decision: close (lead, 2026-12-09)

*Note, 2026-12-23 (G280):* the 0.20 pass-probability line in the reason is history (abolished, DX165, 2026-12-21). What carries the close is the
second sentence: in the US equity classes (50 of 94 funds) high yield is the defensive side. No return after the score was read in any class, credit
included, where +0.43 is the rank correlation with downside beta and not with later returns.

The researcher writes the first three lines: exactly one recommendation (a spec as carded; the
card kept as a conditioner of a book; a narrower scope or universe; or close the card), one or
two sentences of reason, and the date. The research lead writes the decision at the next shift
(owner decision DX54), as `Lead decision: <one of the four> (lead, YYYY-MM-DD)`; a `close` or
`conditioner` decision goes in the daily digest, and the owner can overrule it.

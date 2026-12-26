# EDA — IDEA-102 managed-futures

*2026-12-16, run 2026-12-17 (G161) · CME settles only; nothing after 2021-12-31 read (DX136); P7 looks to 2021-12-31 · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

> **Corrected 2026-12-24:** the error of the recorded t counted the overlapping rows as if they were sessions (G238). At the right lag P7-1, P7-2 and P7-3 read t −1.13, −0.77 and −1.21 (recorded −0.94, −0.91 and −1.11). The recorded tables keep the values as first read.

## 1. Economic logic

The card's thesis: a trend-plus-carry book on 41 CME futures earns two documented premia (slow reaction to news, and
hedgers paying for insurance through the roll yield), and because it can go short it should earn when the base book
(R1) loses. The owner's question, fixed before data as the DX148 rule: **does the CTA book hedge the base book?**

What the data showed, 2011-08 to 2021-12 on CME settles:
- **It does not hedge R1.** In R1's 56 down months the CTA book lost on average −1.22% a month (p = 1.00 against a
  positive mean). In R1's up months it made +1.34%. Monthly correlation with R1: +0.45.
- **The book still earned a small premium:** Sharpe 0.22 net of costs, inside the prior of 0.2 to 0.3. The source was
  the **average position**, not the timing. On average the book was long bonds (2.3× notional) and long equities
  (0.37×). Those average holdings earned +0.75% a month. The moves around them (the timing) lost −0.42% a month.
  The pooled looks, which remove each root's average position, are all negative (t −1.13, −0.77, −1.21; recorded −0.94, −0.91, −1.11, corrected 2026-12-24, G238).
- **Why it fails as a hedge:** R1's down months in this decade were mostly short, sharp reversals: the 2013 taper,
  February 2018, Q4 2018, September 2019. In those months the trend book was long the same bonds and equities that had
  just been rising, the assets R1 holds. Timing lost 66.5 pp of the 68.2 pp lost in R1's down months.
- **The one piece that does protect:** the commodity sub-book, against the base book's commodity sleeve (§2c of the
  plan). In the oil collapse (2014-06..2016-02) it made +34.1% while the base book's commodity module lost −34.1%,
  both scaled to 10% volatility. Their monthly correlation is −0.21.

What this EDA cannot see: **2008 is not in the data** (the CME settles start 2010-06). **2022 was not read** (DX136).
Those are the two years trend followers are best known for.

## 2. Implications: results

> Which day: `high_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** slow_reaction (who).
> **Failure rows refuted by their own line (read each row for which way it was asked):** reversals (vol_spike), carry_crash (high_vol).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `slow_reaction` | who | prices continue over months in every class | median VR <= 1 in 4 or more classes | **refuted** — median over roots and q = 3, 6, 12 of monthly variance ratios, book start to 2021-12 | median_vr_by_class {'equity': 0.754, 'bonds': 1.167, 'fx': 0.781, 'energy': 1.053, 'metals': 0.803, 'agriculture': 0.909}, classes_above_1 2 of 6, per_root_vr_z {'ES': {'VR3': [0.757, -0.11], 'VR6': [0.514, -0.15], 'VR12': [0.544, -0.1]}, 'NQ': {'VR3': [0.751, -0.14], 'VR6': [0.564, -0.15], 'VR12': [0.629, -0.09]}, 'RTY': {'VR3': [1.071, 0.02], 'VR6': [1.031, 0.01], 'VR12': [1.207, 0.03]}, 'YM': {'VR3': [0.771, -0.1], 'VR6': [0.559, -0.14], 'VR12': [0.539, -0.11]}, 'EMD': {'VR3': [0.882, -0.05], 'VR6': [0.725, -0.08], 'VR12': [0.751, -0.05]}, 'NKD': {'VR3': [1.006, 0.0], 'VR6': [0.949, -0.02], 'VR12': [0.919, -0.02]}, 'ZT': {'VR3': [1.059, 0.03], 'VR6': [1.215, 0.07], 'VR12': [1.479, 0.11]}, 'ZF': {'VR3': [1.011, 0.01], 'VR6': [1.027, 0.01], 'VR12': [1.151, 0.04]}, 'ZN': {'VR3': [1.077, 0.05], 'VR6': [1.039, 0.02], 'VR12': [1.133, 0.04]}, 'TN': {'VR3': [1.345, 0.17], 'VR6': [1.471, 0.15], 'VR12': [1.566, 0.12]}, 'ZB': {'VR3': [1.217, 0.13], 'VR6': [1.183, 0.07], 'VR12': [1.183, 0.05]}, 'UB': {'VR3': [1.193, 0.11], 'VR6': [1.14, 0.05], 'VR12': [1.131, 0.03]}, '6A': {'VR3': [0.827, -0.1], 'VR6': [0.651, -0.13], 'VR12': [0.719, -0.07]}, '6B': {'VR3': [0.918, -0.07], 'VR6': [0.921, -0.04], 'VR12': [0.93, -0.02]}, '6C': {'VR3': [0.864, -0.09], 'VR6': [0.624, -0.15], 'VR12': [0.662, -0.09]}, '6E': {'VR3': [0.981, -0.01], 'VR6': [1.062, 0.02], 'VR12': [1.246, 0.06]}, '6J': {'VR3': [1.192, 0.12], 'VR6': [1.306, 0.11], 'VR12': [1.336, 0.08]}, '6M': {'VR3': [0.874, -0.08], 'VR6': [0.689, -0.12], 'VR12': [0.668, -0.09]}, '6N': {'VR3': [0.735, -0.17], 'VR6': [0.522, -0.19], 'VR12': [0.545, -0.12]}, '6S': {'VR3': [0.628, -0.21], 'VR6': [0.479, -0.18], 'VR12': [0.383, -0.15]}, 'CL': {'VR3': [1.082, 0.03], 'VR6': [0.88, -0.03], 'VR12': [0.962, -0.01]}, 'NG': {'VR3': [0.991, -0.01], 'VR6': [1.025, 0.01], 'VR12': [0.758, -0.06]}, 'HO': {'VR3': [1.189, 0.1], 'VR6': [1.131, 0.04], 'VR12': [1.231, 0.05]}, 'RB': {'VR3': [1.063, 0.03], 'VR6': [0.869, -0.03], 'VR12': [0.945, -0.01]}, 'BZ': {'VR3': [1.207, 0.1], 'VR6': [1.053, 0.02], 'VR12': [1.238, 0.05]}, 'GC': {'VR3': [0.845, -0.09], 'VR6': [0.737, -0.09], 'VR12': [0.731, -0.06]}, 'SI': {'VR3': [0.876, -0.07], 'VR6': [0.699, -0.09], 'VR12': [0.695, -0.07]}, 'HG': {'VR3': [0.87, -0.08], 'VR6': [0.861, -0.05], 'VR12': [1.117, 0.03]}, 'PL': {'VR3': [0.77, -0.14], 'VR6': [0.628, -0.14], 'VR12': [0.542, -0.12]}, 'PA': {'VR3': [0.875, -0.08], 'VR6': [0.803, -0.07], 'VR12': [0.842, -0.04]}, 'ZC': {'VR3': [1.027, 0.01], 'VR6': [0.998, -0.0], 'VR12': [1.063, 0.01]}, 'ZS': {'VR3': [0.992, -0.0], 'VR6': [0.995, -0.0], 'VR12': [0.924, -0.02]}, 'ZW': {'VR3': [0.694, -0.18], 'VR6': [0.52, -0.18], 'VR12': [0.487, -0.14]}, 'KE': {'VR3': [0.715, -0.15], 'VR6': [0.643, -0.12], 'VR12': [0.722, -0.07]}, 'ZM': {'VR3': [1.067, 0.04], 'VR6': [0.927, -0.03], 'VR12': [0.665, -0.08]}, 'ZL': {'VR3': [1.219, 0.14], 'VR6': [1.56, 0.21], 'VR12': [2.071, 0.27]}, 'ZO': {'VR3': [0.943, -0.03], 'VR6': [0.899, -0.04], 'VR12': [0.897, -0.03]}, 'ZR': {'VR3': [0.904, -0.05], 'VR6': [0.895, -0.04], 'VR12': [1.012, 0.0]}, 'LE': {'VR3': [0.98, -0.01], 'VR6': [0.807, -0.07], 'VR12': [0.726, -0.07]}, 'HE': {'VR3': [0.955, -0.03], 'VR6': [0.903, -0.04], 'VR12': [0.953, -0.01]}, 'GF': {'VR3': [0.839, -0.1], 'VR6': [0.836, -0.07], 'VR12': [0.909, -0.02]}} |
| `hedgers_pay_carry` | pressure | hedgers' positions line up with the roll yield | median correlation >= 0 for commodities | holds — monthly: commercial net % of open interest (legacy COT, used 7 days after the report date) vs the carry forecast | median_corr -0.19, n_roots 21, per_root {'CL': -0.377, 'NG': -0.094, 'HO': 0.034, 'RB': 0.103, 'BZ': -0.642, 'GC': 0.026, 'SI': -0.11, 'HG': 0.254, 'PL': -0.324, 'PA': -0.08, 'ZC': -0.303, 'ZS': -0.399, 'ZW': -0.389, 'KE': -0.103, 'ZM': -0.509, 'ZL': -0.252, 'ZO': -0.456, 'ZR': -0.216, 'LE': -0.19, 'HE': -0.096, 'GF': -0.124} |
| `carry_persists` | trace | the roll yield is a slow state | most roots below 0.5 | holds — first-order autocorrelation of the month-end carry forecast | share_above_0.5 1, n_roots 41, ar1 {'ES': 0.989, 'NQ': 0.99, 'RTY': 0.978, 'YM': 0.984, 'EMD': 0.974, 'NKD': 0.911, 'ZT': 0.972, 'ZF': 0.959, 'ZN': 0.972, 'TN': 0.919, 'ZB': 0.886, 'UB': 0.949, '6A': 0.993, '6B': 0.995, '6C': 0.995, '6E': 0.991, '6J': 0.991, '6M': 0.968, '6N': 0.992, '6S': 0.992, 'CL': 0.954, 'NG': 0.824, 'HO': 0.881, 'RB': 0.826, 'BZ': 0.953, 'GC': 0.989, 'SI': 0.987, 'HG': 0.94, 'PL': 0.97, 'PA': 0.968, 'ZC': 0.962, 'ZS': 0.964, 'ZW': 0.973, 'KE': 0.984, 'ZM': 0.971, 'ZL': 0.971, 'ZO': 0.938, 'ZR': 0.923, 'LE': 0.842, 'HE': 0.756, 'GF': 0.941} |
| `costs_and_turnover` | trace | the book is tradable at our costs | cost above 2% a year | holds — scaled book (10% vol ex ante); tick + IBKR fee per trade, rolls traded twice | cost_pct_a_year 0.967, turnover_notional_a_year 79.1, turnover_by_class {'agriculture': 5.84, 'bonds': 46.02, 'energy': 6.03, 'equity': 6.8, 'fx': 10.27, 'metals': 4.13}, cost_pct_by_class {'agriculture': 0.251, 'bonds': 0.329, 'energy': 0.107, 'equity': 0.084, 'fx': 0.101, 'metals': 0.095} |
| `book_vs_r1_down_months` | returns | the book diversifies the base book when it falls | correlation above +0.3 in R1's down months | undecided — monthly, scaled CTA book vs R1 (M-070, G144 saved daily) | months 125, r1_down_months 56, corr_all 0.448, beta_all 1.9, corr_down 0.273, beta_down 1.37 |
| `crisis_windows` | returns | the book earns in equity falls | negative in 3 or more of 4 | holds — scaled book; window 1 starts on the first day with an ex-ante scale | return_and_maxdd_pct {'2011-08': [1.82, -3.0], '2015-16': [7.24, -6.25], '2018-Q4': [-4.62, -9.26], '2020-03': [11.99, -1.68]}, positive 3 of 4, first_scaled_day 2011-08-01 |
| `short_bonds_in_bond_bears` | returns | unlike the base book, it can be short bonds | long through all three | undecided — share of the bond class's risk held short; class contribution to the scaled book | windows {'2013': {'short_share_at_start_plus_42': 0.694, 'mean_short_share': 0.481, 'bond_class_return_pct': -6.05}, '2016-H2': {'short_share_at_start_plus_42': 0.0, 'mean_short_share': 0.238, 'bond_class_return_pct': -4.35}, '2017-18': {'short_share_at_start_plus_42': 0.438, 'mean_short_share': 0.706, 'bond_class_return_pct': -1.66}}, mostly_short 1 of 3 |
| `trendless_years` | failure:trendless | ranges weaken the forecasts and the book | not lower | holds — weak 2011-13, 2016-19; strong 2014-15, 2020-21 (2011 from the first scaled day) | abs_trend_forecast_by_year {2011: 10.5, 2012: 10.67, 2013: 11.46, 2014: 12.73, 2015: 12.91, 2016: 11.43, 2017: 10.99, 2018: 11.83, 2019: 10.87, 2020: 12.12, 2021: 12.22}, book_return_by_year_pct {2011: -0.58, 2012: -8.84, 2013: 4.93, 2014: 12.73, 2015: 6.82, 2016: -7.3, 2017: 6.34, 2018: -2.23, 2019: -4.76, 2020: 17.79, 2021: -2.72}, weak_vs_strong_forecast [np.float64(11.11), np.float64(12.5)], weak_vs_strong_return_pct [np.float64(-1.78), np.float64(8.65)] |
| `reversals` | failure:vol_spike | sharp reversals hurt before the signals flip | not lower | **refuted** — scaled book, sum of the next 10 sessions | onsets 60, mean_10d_after_onset_pct 1, mean_10d_all_pct 0.098 |
| `crowding` | failure:crowding | crowded positions exit together | not lower | holds — legacy COT non-commercial net % OI; exits = bottom decile of monthly changes, pooled over roots | median_corr_noncomm_vs_book_weight 0.551, n_roots 41, mean_root_month_contrib_bp_when_crowd_exits -0.37, mean_root_month_contrib_bp_other 0.59, root_months 5066 |
| `carry_crash` | failure:high_vol | carry unwinds in risk-off | not lower | **refuted** — carry-only variant, scaled | annualised_on_pct 3.74, annualised_off_pct -2.12, days_on 317 |
| `bear_rebound` | failure:bear_rebound | the trend is still short when stocks rebound | not lower | holds — equity class contribution to the scaled book | annualised_on_pct -2.87, annualised_off_pct 2.24, days_on 36 |
<!-- eda-checks:end -->

## 3. Standard panels

**Times.**
- Plan, first version: 9ad83b9c.
- Amendments 1 and 2: #331 and #332.
- Amendment 3 (the commodity side by side): 44a3a67a, 2026-12-17 01:04:07 +08:00.
- Amendment 4 (ZQ and SR3 out, lead decision A): 9edb79ec, 01:08:17. It came after the price, volatility and forecast
  audit and before any return was read.
- The three looks were recorded first, at 01:09:16 (ledger rows 68-70). The checks and the book reads came after them
  (`sandbox_log.jsonl`).

- **P1 signal and input audit:**
  - **Universe.** 41 roots (ZQ and SR3 out, amendment 4). Every root runs 2010-06-08 to 2021-12-31, except RTY (from
    2017-07-11), TN (from 2016-01-12) and KE (from 2013-12-17).
  - **Book start.** 2011-06-30 (the first month-end with two roots of 256 sessions in every class). The first scaled
    day is 2011-08-01.
  - **Rank-2 contract.** On live days a rank-2 contract exists almost always. The shares without one (RTY 0.59, TN
    0.45, KE 0.25) are the days before those roots start.
  - **Forecast cap.** 7.1% of root-days sit at the ±20 cap, mostly short-rate and grain carry (ZT 15%, ZC 18%, ZR 21%).
  - **Volatility.** The unscaled book's realised volatility is 3.9%. After ex-ante scaling to 10% it is 10.8%.
  - **Engine checks.** Returns equal the held contract's price change (correlation 1.000 off roll days on ES, ZN, CL,
    GC, 6E and ZC). The trend forecast correlates 0.68 to 0.75 with the past 64-session move.
  - **Notional per root, 2011-08..2021-12, scaled book** (a report, not a rule; the sizing is unchanged):
    - gross notional: median 3.6×, maximum 16.7×;
    - **ZT is the only root above 10×:** median 1.2×, maximum 12.0×;
    - next are ZF (median 0.33×, maximum 1.8×) and ZN (0.20×, 0.8×);
    - every other root's maximum is below 0.5×;
    - the full list is in `results/rest.json` under `leverage`.
  - **§2b data quality, pysystemtrade against CME on the same dates** (reported apart, never spliced, DX146):

| pair | days | corr lag −1 / 0 / +1 | mean abs diff (bp) | rolls pst / CME / same day | bad prints pst / CME |
|---|---|---|---|---|---|
| US2 / ZT | 2899 | 0.07 / 0.78 / 0.00 | 1.5 | 46 / 46 / 3 | 0 / 0 |
| US5 / ZF | 2878 | −0.01 / 0.90 / −0.01 | 3.7 | 46 / 46 / 9 | 0 / 0 |
| US10 / ZN | 2870 | 0.00 / 0.90 / −0.01 | 5.9 | 46 / 46 / 10 | 0 / 0 |
| US20 / ZB | 2873 | 0.02 / 0.89 / −0.03 | 12.6 | 46 / 46 / 9 | 0 / 0 |
| SP500 / ES | 2865 | 0.18 / 0.70 / 0.01 | 29.2 | 47 / 47 / 10 | 0 / 0 |
| NASDAQ / NQ | 2858 | 0.09 / 0.81 / 0.02 | 23.5 | 47 / 47 / 7 | 0 / 0 |
| GOLD / GC | 2868 | 0.02 / 0.87 / 0.02 | 24.3 | 69 / 69 / 5 | 0 / 0 |
| SILVER / SI | 2907 | **0.60 / 0.32** / −0.01 | 148.9 | 58 / 58 / 0 | 0 / 0 |
| COPPER / HG | 2905 | 0.13 / 0.78 / 0.00 | 53.6 | 47 / 58 / 1 | 0 / 0 |
| CRUDE_W / CL | 2851 | 0.04 / 0.72 / −0.04 | 86.7 | 12 / 139 / 0 | 0 / 1 |
| GAS_US / NG | 2855 | −0.06 / 0.92 / −0.02 | 56.2 | 123 / 140 / 0 | 0 / 0 |
| EUR / 6E | 2780 | 0.02 / 0.97 / 0.02 | 6.2 | 47 / 47 / 9 | 0 / 0 |
| JPY / 6J | 2851 | 0.02 / 0.94 / 0.01 | 8.6 | 47 / 47 / 9 | 0 / 0 |
| CORN / ZC | 2836 | 0.07 / 0.86 / 0.03 | 47.7 | 12 / 58 / 0 | 0 / 0 |
| SOYBEAN / ZS | 2888 | 0.05 / 0.86 / −0.02 | 41.4 | 12 / 58 / 0 | 0 / 0 |
| WHEAT / ZW | 2899 | 0.23 / 0.75 / 0.01 | 79.1 | 12 / 58 / 0 | 0 / 0 |

  **Reading the data-quality table:**
  - The two vendors agree on direction (same-day correlation 0.70 to 0.97) but are not the same price.
  - pysystemtrade's daily rows are intraday snapshots (the last of several a day, often 23:00 UTC), not the CME settle.
    So equities show a lag −1 correlation (0.18 for ES).
  - Silver is shifted by a day (lag −1: 0.60, lag 0: 0.32).
  - pysystemtrade holds a different contract cycle on crude and the grains: 12 rolls against 139 (crude) or 58
    (grains), one contract a year.
  - Roll days rarely coincide.
  - Neither vendor shows bad prints except one day on CL. This supports DX146: the two series cannot be spliced.
- **P4 events, regimes and change over time:**
  - **Scaled book by year (%):** 2011 (from August) −0.6, 2012 −8.8, 2013 +4.9, 2014 +12.7, 2015 +6.8, 2016 −7.3,
    2017 +6.3, 2018 −2.2, 2019 −4.8, 2020 +17.8, 2021 −2.7.
  - **Variants** (monthly, 125 months, each scaled ex ante to 10%):

| book | mean % a month | Sharpe | max drawdown % |
|---|---|---|---|
| combined (the plan) | 0.19 | 0.22 | −14.1 |
| trend only | 0.20 | 0.22 | −18.6 |
| carry only | −0.11 | −0.12 | −43.7 |
| commodity sub-book | 0.00 | 0.00 | −28.2 |

  - **Return by class.** Equity carried 2013 (+13.4%) and 2017 (+15.5%). Bonds carried 2011 (+5.2%), 2014 (+6.5%),
    2019 (+7.0%) and 2020 (+5.7%). FX lost in 7 of 11 years.
  - The crisis windows and failure rows are in section 2 and below.
- **P8 redundancy:**
  - **Monthly correlation of the scaled book:** R1 +0.45, SPY +0.04, IEF +0.32, G143's TREND timing module (M-065)
    +0.50.
  - The CTA book is close to what the base book already holds through its TREND module and its duration.
  - No saved 2011-2021 series of IDEA-067's carry ranking was found, so that comparison is not made.
- **P2 linear relation:**
  - Monthly betas of the scaled book, with a Newey-West t (3 lags): SPY 0.14 (t 1.4), IEF 0.72 (t 4.0), over 125 months.
  - The book is mostly a duration exposure.
- **P3 tails:** in SPY's worst 13 months (SPY −6.5% on average) the book made −0.37% on average.

## 4. Failure conditions

| condition | proxy | result |
|---|---|---|
| trendless years | the plan's weak years (2011-13, 2016-19) against strong years (2014-15, 2020-21) | the book averaged −1.8% a year in the weak years and +8.7% in the strong years. The mean absolute trend forecast was 11.1 against 12.5. **Holds** |
| sharp reversals | `vol_spike` onsets, the next 10 sessions | **Not found**: +1.0% after the 60 onsets against +0.1% on an average 10 days. The losses came in R1's slow-falling months, not at volatility spikes (section 9) |
| crowding | COT non-commercial net % OI | crowd positions and the book's positions correlate (median 0.55). When the crowd exits (bottom decile of monthly changes) a root made −0.4 bp a month against +0.6 bp otherwise. **Holds, but small** |
| carry crash in risk-off | `high_vol` | **Not found**: the carry-only book made +3.7% a year in `high_vol` (317 days) against −2.1% otherwise |
| bear rebound | `bear_rebound` | **Holds**: the equity class made −2.9% a year in 36 rebound days against +2.2% otherwise |

## 5. Spec choices

No spec: the rule says close (section 8). If a spec were written, these choices would stand:
- the universe of 41 roots (amendment 4);
- the three EWMAC speeds of the plan (the neighbours in section 9 do not beat them on the hedge rule);
- the carry leg dropped, since P7-2's slope is negative.

## 6. Prior and power

From the plan (`hedge_rule_power.json`):
- the rule's false-pass rate under no premium and no hedge is **11%**;
- its power at the planning size (+0.5% a month in R1's down months) is **54%** (29% at +0.25%, 75% at +0.75%, 90% at
  +1.0%);
- a book with only a Sharpe-0.3 premium passes 28% of the time.

The observed mean in R1's down months is −1.22%. That is 1.7 percentage points below the planning size, and below
zero in every bootstrap draw. The test was not too weak to see a hedge: the hedge has the wrong sign.

The trend look's expected t was 0.65 to 1.0 (P(t ≥ 2) 9-15% at a book Sharpe of 0.2-0.3). The observed t is −1.13 (recorded −0.94; G238).

## 7. Predictive looks

Predictive looks: 3

All three read 2011-06-30 to 2021-12-31 only (training, DX52).
- **Setup.** 41 roots, 126 month-ends with a forward return, 4,776 root-months. Family `ts_momentum`, evidence
  `documented`.
- **Statistic.** A pooled-within slope (Driscoll-Kraay t, 21 lags) of the month-end forecast on the next 21 sessions'
  return.
- **Return measure (deviation from the plan's wording).** The plan's measure is the 21-session return divided by the
  root's annualised volatility at the month-end. The look instead compounds daily returns, each scaled by $0.10 /
  \hat\sigma$ at the month-end. This is proportional to the plan's measure, and keeps `predictive.forward_returns`
  unchanged.

| look | question | slope | t | IC (mean Spearman) | p | ledger |
|---|---|---|---|---|---|---|
| P7-1 | trend forecast | −9.1e-05 | −0.94 | −0.056 | 0.83 | 68 |
| P7-2 | carry forecast | −6.1e-05 | −0.91 | +0.002 | 0.82 | 69 |
| P7-3 | combined forecast | −1.1e-04 | −1.11 | −0.057 | 0.87 | 70 |

The looks remove each root's average forecast and average return (within-root demeaning). So they measure timing
only, and the book's premium from its average long positions is not in them (section 9).

## 8. Conclusion

Recommendation: close
Reason: The DX148 hedge rule fails. In R1's 56 down months (2011-08 to 2021-12) the CTA book's mean was −1.22% a month (p = 1.00; it needed p ≤ 0.10); the book made +1.34% in R1's up months, and every speed in the neighbourhood fails the same way. Its small premium (Sharpe 0.22) comes from average long bond and equity positions the base book already holds, while its timing lost money, most of it in R1's down months.
Concluded: 2026-12-17
Lead decision: close (lead, 2026-12-22; the lead's box on the page of 2026-12-17 said so already, this record had not followed). The book was meant to earn in the months the base book falls, and in those months it lost money, because its timing still stood with what had just been rising when the market turned; it earned when the base book rose (reason corrected 2026-12-24: the loss came from the timing part, not from its average bond and share positions). The sign decides, so the bootstrap is not needed (DX155), and leaving out spring 2020 does not change it. Recomputed on 2026-12-22 from `results/daily.csv.gz`: the deciding mean, the up-month mean, the correlation with R1 and the Sharpe agree. Not shown here: a slow bear market (2000-02, 2008), where trend books are documented to pay, because these futures data start in 2010. Of the failure review's two proposals, the commodity sleeve is card IDEA-105; the same frozen design on pre-2010 futures of one vendor stays in section 9 and has no card.

**The DX148 rule and the reported rows:**

| row | number |
|---|---|
| **Rule:** CTA mean in R1's down months | **−1.218% a month**, 56 of 125 months, one-sided block-bootstrap p = **1.000** (block 5, 2,000 draws, seed 20261216). **FAIL** (needs p ≤ 0.10) |
| Rule's false-pass rate / power (plan) | 11% / 54% at +0.5% a month |
| (a) looks | P7-1 t −1.13, P7-2 t −0.77, P7-3 t −1.21 (section 7 has the recorded −0.94, −0.91, −1.11; G238) |
| (b) DURATION-down months (rates rising) | −0.68% a month in 52 months, against +0.82% in the others |
| (c) crisis windows, return / max drawdown | 2011-08: +1.8% / −3.0% (from 2011-08-01) · 2015-16: +7.2% / −6.3% · 2018-Q4: −4.6% / −9.3% · 2020-03: +12.0% / −1.7% |
| (d) trend look t | −1.13 (recorded −0.94; G238), against an expected 0.65-1.0 |
| (e) R1's up months / down minus up | +1.337% / −2.554% (90% bootstrap interval −3.37% to −1.78%) |

**Window, a deviation.** The plan's window was 2011-06 to 2021-12 (127 months, 57 down). The book's first position is
set at the 2011-06-30 close, and the ex-ante scale needs 21 sessions, so the first scaled month is 2011-08 (125 months,
56 down). One more down month cannot change the sign: even a +5% month would leave the mean at −1.11%.

**Other deviations from the plan, each disclosed:**
- **Carry.** The carry is the log form of `curve_features` (ln F₁ − ln F₂, annualised over the days between expiries),
  not the plan's simple ratio. They differ only to second order.
- **Livestock.** LE, HE and GF sit in agriculture as the plan says, although `spec` labels them livestock.
- **Missing rank-2 contract.** Where there is none, the forecast is trend alone.
- **Ex-ante scale.** It uses at least 21 sessions in the book's first two months, then 63.

**The commodity sub-book beside the base book's commodity sleeve** (§2c, descriptive; two vendors, never merged):

| 2011-08..2021-12 | CTA commodity sub-book (CME, 10%) | base book COMMOD module (ETF, scaled to 10%) | COMMOD as recorded |
|---|---|---|---|
| mean % a month in R1's 56 down months | **−0.52** | −1.77 | −1.53 |
| mean % a month, whole window | 0.00 | −0.44 | −0.44 |
| Sharpe | 0.00 | −0.39 | −0.42 |
| max drawdown % | −28.2 | −61.3 | −61.3 |
| oil collapse 2014-06..2016-02, return % | **+34.1** | −34.1 | −37.4 |
| oil collapse, max drawdown % | −7.5 | −35.3 | −38.7 |

- The monthly correlation of the two books is −0.21.
- Cross-check: G120's `none|commodity` sleeve contribution against the COMMOD module correlates 0.84 and has the same
  sign in 81% of 183 months, so the module is the base book's commodity sleeve.

## 9. Failure review

### Where it failed

- **The broken link: returns.** The book must earn in R1's down months, and it lost −1.22% a month there (p = 1.00
  against the p ≤ 0.10 line).
- **The link that decided it: who.** Prices continued over months (variance ratio above 1) in only 2 of 6 classes,
  bonds and energy (median VR 1.17 and 1.05). Equities (0.75), FX (0.78) and metals (0.80) mean-reverted. The look
  slopes, which measure timing, are all negative.

### Why, in the data

**Loss by class in R1's 56 down months** (sum of the scaled book's monthly contributions):
- bonds −23.2 pp;
- equity −19.8 pp;
- energy −7.5 pp;
- FX −6.5 pp;
- metals −5.5 pp;
- agriculture −4.9 pp.

Costs were 4.6 pp of the total.

**Split into average position and timing.** Each root's held weight = its average over the window + the deviation from
that average.

| part | all months, % a month | R1's down months, total pp |
|---|---|---|
| average position | +0.75 (equity +0.46, bonds +0.15) | +3.7 |
| timing | −0.42 (equity −0.27) | **−66.5** |

The book's premium is its average long equity and bond holding, which earned in R1's up months. The timing, the part
a CTA is held for, lost money in R1's down months.

**Case by case, R1's ten worst months** (R1 %, CTA %, the class that decided it):

| month | R1 | CTA | what happened |
|---|---|---|---|
| 2011-09 | −2.7 | **+1.4** | long bonds in a flight to quality (bonds +1.1) |
| 2013-05 | −2.0 | −4.6 | taper: long bonds after a long rally (bonds −5.3) |
| 2019-09 | −1.7 | −6.1 | momentum crash: agriculture −2.3, bonds −1.7, energy −1.1 |
| 2014-09 | −1.4 | **+2.3** | short commodities and long USD (metals +1.9, FX +1.3) |
| 2014-07 | −1.2 | −6.5 | energy reversal (−3.6) |
| 2018-02 | −1.2 | −6.2 | long equities into the volatility shock (equity −3.2) |
| 2018-10 | −1.1 | −4.5 | long equities and energy (−3.3, −2.6) |
| 2016-10 | −0.9 | −4.3 | broad small losses |
| 2020-02 | −0.8 | **+3.1** | long bonds (+3.3) |
| 2016-05 | −0.8 | −1.5 | broad small losses |

The CTA book was positive in 20 of the 56 down months.
- **When it worked** (3 of the 10 cases above), the shock was a flight to quality that lifted bonds the book already
  held long (2011-09, 2020-02), or a commodity and dollar trend that was already running (2014-09).
- **When it failed** (7 of 10), R1 fell because a rising market turned: bonds in 2013, equities in 2018, energy in
  2014-07 and 2018-10. The trend book was long that same market, since it had been rising.

**The deciding feature.** Did R1's loss come from a turn in something that had been trending up (the CTA loses with
it), or from a flight to quality (the CTA's long bonds pay)?
- The decade had no slow, months-long bear market of the 2008 kind, where trend books earn.
- Ten worst months are too few to say more. The data that would decide it are pre-2010 futures (2000-02, 2008), from a
  single vendor end to end.

### Scope comparison

The choice fixed by assumption is which classes the book trades. The rows below use the same R1 down months, the same
costs and the same 10% scaling. They are logged in the sandbox and uncounted. This is a description, not a search.

| scope | Sharpe | mean in R1 down months % | mean in R1 up months % | rule p | corr with R1 |
|---|---|---|---|---|---|
| **six classes (the plan)** | 0.22 | −1.22 | +1.34 | 1.00 | +0.45 |
| without bonds | 0.07 | −0.91 | +0.86 | 1.00 | +0.20 |
| without bonds and equity | −0.16 | −0.68 | +0.30 | 0.95 | +0.12 |
| commodities only | 0.00 | −0.52 | +0.42 | 0.90 | +0.11 |

Dropping the classes R1 also holds lowers the correlation but does not turn the down-month mean positive. In every
scope the CTA loses with R1.

Parameter neighbourhood (RESEARCHER.md, sandbox, uncounted). Each row is the combined book with that trend speed:

| trend speed | trend look t (sandbox) | Sharpe | mean in R1 down months % | rule p |
|---|---|---|---|---|
| (16,64) alone | −0.70 | 0.12 | −1.14 | 1.00 |
| (32,128) alone | −0.81 | 0.18 | −1.25 | 1.00 |
| (64,256) alone | −1.31 | 0.26 | −1.05 | 0.99 |
| faster (8,32) | −1.09 | 0.10 | −0.66 | 0.94 |
| slower (128,512) | −2.89 | 0.21 | −0.80 | 0.92 |
| **the plan's three speeds** | −0.94 (P7-1) | 0.22 | −1.22 | 1.00 |

No speed passes. The negative result is not a parameter edge.

### What to add

1. **The same frozen design on pre-2010 futures, one vendor end to end.**
   - **Mechanism.** Trend books are documented to pay in slow bear markets (2000-02, 2008), and this window has none.
   - **What changes.** Only the window and the vendor, with the design frozen as in this plan.
   - **Data.** pysystemtrade alone, signed off WARN (DX120). It has the vendor issues in section 3 (intraday snapshots,
     a different roll cycle on crude and the grains), so it must be run alone, never spliced (DX146).
   - **Prior.** Moderate: the literature's crisis payoff is in exactly those years.
   - **Status.** A new card in the `ts_momentum` family, derived after results.
2. **Commodity trend in place of the base book's long-only commodity sleeve, not beside the book.**
   - **Mechanism.** The base book's commodity sleeve is its worst piece in down months (−27.3 pp in the book's 74 down
     months, G143). A trend sleeve gets out of a falling commodity market: oil collapse +34.1% against −34.1%,
     R1-down-month mean −0.52% against −1.77%, correlation −0.21.
   - **What changes.** A sleeve of the base book, which is a base-book design question.
   - **Data.** It needs one vendor for the whole book (DX146): either the base book on futures, or commodity trend on
     ETFs.
   - **Prior.** Low to moderate. §2c is descriptive and not a test.
   - **Status.** A new card in the `ts_momentum` family, derived after results.
3. **No timing refinement is proposed.** Faster and slower speeds and narrower scopes all keep a negative down-month
   mean (tables above). A rule repaired for 2013-05 or 2018-02 would describe those months, not a mechanism.

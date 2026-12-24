# EDA — IDEA-100 duration-hedged credit spread premium

*2026-12-19 · data to 2021-12-31 only (DX136 sandbox; nothing later is read) · yfinance ETF bars (LQD, HYG, IEF, SPY), FRED DTB3 and BAA10Y point in time, CME ZN settles (Databento) for the hedge check only; one vendor per series (DX146) · plan: [eda_plan.md](eda_plan.md), committed 2026-12-16 13:33:17 (220d90fa) before any data · run under goal G162 by a researcher session · code: [checks.py](checks.py), [swap.py](swap.py), [run_rest.py](run_rest.py), post hoc [neighbourhood.py](neighbourhood.py) · log: [sandbox_log.jsonl](sandbox_log.jsonl)*

> **Corrected 2026-12-24:** the error of the recorded t counted the overlapping rows as if they were sessions (G238). At the right lag P7-1, P7-2 and P7-3 read t 0.62, −0.09 and 0.34 (recorded 0.68, −0.11 and 0.43). The recorded tables keep the values as first read.

**Spread series (plan §0 coverage rule, applied before any look).** The ICE BofA option-adjusted spreads (BAMLC0A0CM, BAMLH0A0HYM2) are not in the lake, and FRED itself now serves them only from 2023-12-18 (checked 2026-12-19: the CSV's first row is 2023-12-18). They cannot cover 2003-2021, so both spread looks use Moody's BAA10Y (Baa yield minus the 10-year Treasury, FRED, daily from 1986), as the plan fixes. BAA10Y is a yield spread, not option-adjusted, and it is an investment-grade index only.

## 1. Economic logic

Holders of corporate bonds are paid a spread over Treasuries for default and liquidity risk that arrive together with equity crashes. Holding LQD and HYG and selling IEF by each fund's trailing rate beta keeps that spread and drops the level of rates (the owner's wish: no outright Treasury risk).

What the data said (2003-08 to 2021-12):
- **The premium is there but small and noisy.** Module HC (both hedged legs at equal risk, the pair at a 10% ex-ante target) earned +2.5% a year over cash, Sharpe 0.15, Newey-West t 0.65 over 221 months. The hedged legs alone did better: LQD hedged Sharpe 0.31 (t 1.68), HYG hedged 0.57 (t 2.43, from 2008-05).
- **It is paid for crash risk, as the card says.** In SPY's worst 23 of 221 months HC lost 5.2% a month, against +0.8% otherwise; it lost in all five crash windows, and 46% in the Covid window (2020-02-19 to 03-23).
- **The hedge removes the level of rates.** HC's monthly beta on IEF is -0.07 (SE 0.21), against 0.66 for LQD unhedged. HYG's own rate beta is negative (median hedge ratio -0.35), so "hedging" HYG means holding IEF beside it.
- **It is not the CREDIT module again, but close:** daily correlation 0.86 with CREDIT (M-062), 0.05 with DURATION (M-061), -0.67 with STRESS (M-066).
- **In the book it helps, against the card's worry.** R1 with HC in place of DURATION (arm B) has Sharpe 0.67 against 0.56 (2010-2021), max drawdown -4.4% against -5.8%, and a shallower drawdown in 4 of the 5 crash windows. The trend score cuts HC's long legs (and their hedge) in falls, and R1's inverse-volatility weights give HC a smaller share than DURATION had. The swapped book does co-move more with stocks: monthly beta on SPY 0.10 against 0.05, and 0.013 against -0.017 in SPY's down months.

## 2. Implications: results

*How to read the line on failure conditions below (note, 2026-12-23): "refuted" means the row's own line was crossed, and
some rows were asked the other way round. `level_leaks_when_rising` was refuted because the gap did pass the line, but the gap is spread tightening and not a rate leak (reading notes under the table). `book_crash_windows` is a real no: the swapped book kept its crash hedge in 4 of 5 windows.*

> Which day: `high_vol` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Failure rows refuted by their own line (read each row for which way it was asked):** level_leaks_when_rising (rates_rising), book_crash_windows (book_crash_hedge).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `spread_premium_exists` | who | the hedged legs earn a premium | HC's mean <= 0 | holds — HC 2003-08-01..2021: +2.47%/yr, Sharpe 0.15, NW t 0.65 (221 months) | LQD hedged {'start': '2003-08-01', 'ann_mean': 0.0227, 'ann_vol': 0.0722, 'sharpe': 0.3149, 'nw_t_monthly': 1.68, 'months': 221}, HYG hedged {'start': '2008-05-01', 'ann_mean': 0.0657, 'ann_vol': 0.1161, 'sharpe': 0.5659, 'nw_t_monthly': 2.43, 'months': 164}, HC {'start': '2003-08-01', 'ann_mean': 0.0247, 'ann_vol': 0.1671, 'sharpe': 0.1478, 'nw_t_monthly': 0.65, 'months': 221} |
| `spread_widens_in_falls` | pressure | the premium is paid for crash risk | not negative in SPY's worst 10% months | holds — HC in SPY's worst 23 of 221 months: -5.20%/month vs +0.82% otherwise; tail beta 0.99 | worst_months 23, months 221, hc_mean_worst -0.052, hc_mean_rest 0.0082, tail_beta_on_spy_worst 0.989, spy_cut -0.0375 |
| `hedge_removes_level` | trace | the hedge takes out the level of rates | HC's |beta| on IEF > 0.4 | holds — monthly beta on IEF: LQD 0.66, HYG -0.18, HC -0.07 (SE 0.21) | LQD unhedged {'beta': 0.662, 'se': 0.089, 'months': 234}, HYG unhedged {'beta': -0.177, 'se': 0.18, 'months': 177}, HC {'beta': -0.066, 'se': 0.214, 'months': 221} |
| `hedge_ratio_path` | failure:hedge_beta_moves | HYG's rate beta moves in stress | none (a description) | holds — h_LQD 0.11..1.15 (median 0.76); h_HYG -0.99..0.42 (median -0.35) | range {'LQD': [0.108, 1.151, 0.762], 'HYG': [-0.987, 0.42, -0.354]}, windows {'2008 金融危机': {'LQD': [0.712, 0.125], 'HYG': [-0.183, -0.62]}, '2011 降级与欧债': {'LQD': [0.636, 0.626], 'HYG': [-0.272, -0.474]}, '2015-16 人民币与油价': {'LQD': [0.798, 0.842], 'HYG': [-0.155, -0.195]}, '2018 Q4': {'LQD': [0.805, 0.751], 'HYG': [-0.101, -0.145]}, '2020 新冠': {'LQD': [0.741, 0.721], 'HYG': [-0.234, -0.281]}} |
| `overlap_with_credit` | returns | HC is not just the CREDIT module again | >= 0.9 with CREDIT | holds — HC vs CREDIT daily 0.86 (monthly 0.88); vs DURATION 0.05; vs SPY 0.45 | CREDIT (M-062) {'daily': 0.856, 'monthly': 0.884, 'days': 3883}, DURATION (M-061) {'daily': 0.054, 'monthly': 0.156, 'days': 3860}, EQ {'daily': 0.534, 'monthly': 0.656, 'days': 3883}, SPY {'daily': 0.446, 'monthly': 0.576, 'days': 4638}, STRESS (M-066) {'daily': -0.669, 'monthly': -0.383, 'days': 3883} |
| `crash_both_legs` | failure:equity_drawdown | both legs lose together in crashes | HC not lower in drawdowns | holds — HC -30.8%/yr on 611 drawdown days vs +7.5% otherwise; IEF short -9.5% vs -3.6% | HC {'on_ann': -0.3077, 'off_ann': 0.0751, 'days_on': 611, 'days': 4638}, LQD {'on_ann': -0.0774, 'off_ann': 0.0704, 'days_on': 611, 'days': 4638}, HYG {'on_ann': -0.1351, 'off_ann': 0.053, 'days_on': 611, 'days': 3709}, IEF short {'on_ann': -0.0953, 'off_ann': -0.036, 'days_on': 611, 'days': 4638}, windows {'2008 金融危机': {'HC': -0.3361, 'LQD': -0.2014, 'HYG': -0.1401, 'IEF short': 0.0052}, '2011 降级与欧债': {'HC': -0.0967, 'LQD': 0.0371, 'HYG': -0.0519, 'IEF short': -0.0826}, '2015-16 人民币与油价': {'HC': -0.1468, 'LQD': 0.006, 'HYG': -0.0748, 'IEF short': -0.0866}, '2018 Q4': {'HC': -0.1867, 'LQD': -0.0528, 'HYG': -0.1102, 'IEF short': -0.0343}, '2020 新冠': {'HC': -0.46, 'LQD': -0.2088, 'HYG': -0.2553, 'IEF short': -0.0709}} |
| `etf_basis_stress` | failure:high_vol | the fund price overshoots in a run | no rebound | holds — LQD hedged -14.7% then +12.1%; HYG hedged -19.2% then +18.3% | LQD {'fall_0309_0323': -0.1469, 'rebound_0324_0430': 0.1207}, HYG {'fall_0309_0323': -0.1921, 'rebound_0324_0430': 0.1827}, HC_high_vol {'on_ann': -0.1105, 'off_ann': 0.0491, 'days_on': 709, 'days': 4638} |
| `futures_vs_etf_hedge` | failure:funding | the futures hedge gives the same module | < 0.85 | holds — daily corr 0.979 over 2640 days (2011-06..2021); Sharpe IEF-hedged 0.34, ZN-hedged 0.38 | corr 0.979, days 2640, sharpe_ief 0.341, sharpe_zn 0.384 |
| `level_leaks_when_rising` | failure:rates_rising | a correct hedge leaves no level in | gap >= 4% a year | **refuted** — HC +13.2%/yr on 462 rising-rate days vs +1.3%; gap +11.9% | on_ann 0.132, off_ann 0.0128, days_on 462, days 4638, gap 0.119 |
| `book_crash_windows` | failure:book_crash_hedge | removing duration removes the crash hedge | B no worse in 4 or more of 5 | **refuted** — B's drawdown deeper than A's in 1 of 5 windows | windows {'2008 金融危机': {'A_ret': -0.0198, 'B_ret': -0.0176, 'A_dd': -0.0208, 'B_dd': -0.0173, 'B_worse': False}, '2011 降级与欧债': {'A_ret': 0.0072, 'B_ret': -0.0002, 'A_dd': -0.0357, 'B_dd': -0.0276, 'B_worse': False}, '2015-16 人民币与油价': {'A_ret': -0.0052, 'B_ret': -0.0054, 'A_dd': -0.0086, 'B_dd': -0.006, 'B_worse': False}, '2018 Q4': {'A_ret': -0.0098, 'B_ret': -0.015, 'A_dd': -0.0125, 'B_dd': -0.017, 'B_worse': True}, '2020 新冠': {'A_ret': -0.0042, 'B_ret': -0.0235, 'A_dd': -0.0505, 'B_dd': -0.0374, 'B_worse': False}}, B_worse_count 1, of 5 |
| `book_down_months` | returns | the swapped book co-moves with stocks when stocks fall | B's down-month beta not higher | holds — down-month beta on SPY: A -0.017, B 0.013 (44 of 144 months) | A {'beta_all': 0.053, 'corr_all': 0.27, 'beta_down': -0.017, 'corr_down': -0.052, 'mean_down': -0.0019, 'down_months': 44, 'months': 144}, B {'beta_all': 0.104, 'corr_all': 0.435, 'beta_down': 0.013, 'corr_down': 0.039, 'mean_down': -0.0045, 'down_months': 44, 'months': 144} |
| `book_whole` | returns | what the swap does to the book | none (a description) | holds — 2010-2021 Sharpe A 0.56 vs B 0.67; maxDD A -5.8% vs B -4.4%; corr 0.86 | A {'2010-2021': {'excess': 0.0172, 'vol': 0.0306, 'sharpe': 0.562, 'max_dd': -0.0578, 'calmar': 0.297, 'skew': 0.092}, '2008-2021 (two runs joined)': {'excess': 0.016, 'vol': 0.0319, 'sharpe': 0.503, 'max_dd': -0.0789, 'calmar': 0.203, 'skew': 0.183}}, B {'2010-2021': {'excess': 0.0234, 'vol': 0.0348, 'sharpe': 0.673, 'max_dd': -0.0444, 'calmar': 0.527, 'skew': -0.17}, '2008-2021 (two runs joined)': {'excess': 0.0211, 'vol': 0.0349, 'sharpe': 0.607, 'max_dd': -0.0631, 'calmar': 0.335, 'skew': -0.068}}, corr_daily_A_B 0.858 |
<!-- eda-checks:end -->

Reading notes:
- `level_leaks_when_rising` is refuted by its line (gap +11.9% a year) but the gap is not a rate-level leak. On the 462 `rates_rising` days IEF itself rose (the IEF short lost 15.6% a year), while the LQD leg gained 23.6% a year: the fund leg outran its hedge, so spreads tightened on those days. SPY earned 16.4% a year on them against 10.5% otherwise. The regime marks risk-on stretches, and HC is a risk-on asset.
- `book_crash_windows` is refuted: removing duration did not deepen the book's falls (B worse in 1 of 5 windows: 2018 Q4, -1.7% against -1.3%). Five windows are a description, not a test.
- `hedge_ratio_path`: LQD's ratio fell from 0.71 to 0.13 through 2008 (its price stopped following Treasuries) and HYG's from -0.18 to -0.62. A trailing-year hedge reacts late.
- HC's realised volatility is 16.7% a year against its 10% target (14.1% without 2008-09 to 2009-06). Scaling to a trailing 63-session volatility levers the pair up in calm, just before spreads gap.

## 3. Standard panels

- **P1 signal and input audit** ([results/panels.json](results/panels.json)):
  - LQD and IEF from 2002-07-31, HYG from 2007-04-12, SPY from 1993; no missing session after each start. BAA10Y 1986-01-03 to 2021-12-31. ICE OAS: not available for these years (above).
  - ZN-hedged HC from 2011-07-01 (CME settles from 2010-06 plus one year of betas).
  - **Arm A reproduces G144's saved R1 to 5.0e-9 a day** over 3,021 sessions, 2010-2021 (plan: 1e-8). The swap is read.
  - HC starts 2003-08 and is LQD alone for 57 of its 222 month-ends (to 2008-04).
  - Hedge ratios: LQD 0.11 to 1.15 (median 0.76), HYG -0.99 to 0.42 (median -0.35).
- **P4 events, regimes and change over time:**
  - HC was positive in 11 of 19 calendar years. Worst: 2008 -34.9%, 2007 -20.3%, 2020 -19.3%, 2018 -16.4%. Best: 2019 +38.0%, 2012 +23.1%, 2017 +21.3%.
  - First half against second: +1.8% a year 2003-2012, +3.1% 2013-2021. Monthly skew -2.6.
  - Crash windows: 2008 -33.6%, 2011 -9.7%, 2015-16 -14.7%, 2018 Q4 -18.7%, Covid -46.0%.
  - On `equity_drawdown` days (611) HC lost 30.8% a year against +7.5% otherwise; on `high_vol` days (709) -11.1% against +4.9%.
- **P8 redundancy** (`overlap_with_credit`): daily correlation with CREDIT 0.86, EQ 0.53, SPY 0.45, DURATION 0.05, STRESS -0.67. HC is the CREDIT premium with its rate part removed; most of what is left is the spread's equity-like risk.
- **P2 linear relation** (`hedge_removes_level`) and **P3 tails** (`spread_widens_in_falls`: tail beta on SPY 0.99 in its worst months) are in the table.

## 4. Failure conditions

| condition | proxy | reading |
|---|---|---|
| crashes in which spreads gap wider | `equity_drawdown` | **found.** HC -30.8% a year on drawdown days; the IEF short lost too (-9.5% against -3.6%), so both legs lose together, as the card says |
| the book loses its crash hedge | `equity_drawdown` (book) | **not found** at book level: arm B shallower in 4 of 5 windows, max drawdown -4.4% against -5.8% |
| ETF basis and liquidity in stress | `high_vol` | **found, and it closed.** 2020-03-09 to 03-23: LQD hedged -14.7%, HYG hedged -19.2%; 03-24 to 04-30: +12.1% and +18.3% |
| funding of the short leg | not measurable (no borrow or repo series) | the ZN hedge gives the same module: daily correlation 0.979, Sharpe 0.38 against 0.34 (2011-06 to 2021) |
| rate beta that moves in stress | hedge ratio path | **found.** LQD's ratio 0.71 to 0.13 through 2008; HYG's is negative and fell further in every window |
| rising rates | `rates_rising` | the gap is spread tightening on risk-on days, not a level leak (reading notes above) |

## 5. Spec choices

The plan's §5 fixes the spec as the card's sketch, unchanged: per fund a 252-session beta hedge on IEF, legs at equal risk, the pair at 10% (63 sessions, ex ante), monthly, inside R1 in place of DURATION.

**Parameter neighbourhood (post hoc, not in the plan, descriptive, logged; [results/neighbourhood.json](results/neighbourhood.json)).** Common start 2004-08, to 2021-12:

| hedge window | vol window 21 | vol window 63 (plan) | vol window 126 |
|---|---|---|---|
| 126 | Sharpe 0.33 (t 1.46) | 0.21 (0.90) | 0.23 (1.02) |
| 252 (plan) | 0.23 (1.00) | **0.13 (0.54)** | 0.15 (0.66) |
| 504 | 0.23 (1.00) | 0.15 (0.64) | 0.18 (0.78) |

The plan's cell is the weakest of the nine; no cell reaches t 2. The equal-notional pair with no volatility scaling (from 2008-05) has Sharpe 0.55, t 2.31, Covid -18.4% (HC: -46%). Observed, not tested: volatility targeting a spread that jumps seems to cost most of the premium. It changes no setting here.

## 6. Prior and power

- HC alone: Sharpe 0.15 over 18.4 years, t 0.65. To reach t 2 over the same years needs Sharpe about 0.47. Power of a recorded test of HC alone at a true Sharpe of 0.3 over the 12 test years: t about 1.0, P(t >= 2) about 17%.
- In the book (the ladder's rule): paired Sharpe gain must be >= 2 SE with SE = sqrt(2(1-rho)/12). With rho 0.86 (A vs B, daily) SE = 0.153, so the gain must reach 0.31. The observed gain in this descriptive swap is 0.11 (0.7 SE): a recorded run of the same design would most likely not pass the promotion line.

## 7. Predictive looks

Predictive looks: 3

All on the training period only, clock 2021-12-31, family `credit`, time series, horizon 21 sessions, target HC's next 21-session return (10% ex ante). Run once on 2026-12-19 (records as `run_look` writes them: [p7_looks.json](p7_looks.json); result summary: [results/p7_results.json](results/p7_results.json)).

| look | question | IC | t | p | BH p | ledger |
|---|---|---|---|---|---|---|
| P7-1 | BAA10Y z-score (expanding) predicts the premium (value) | 0.148 | 0.68 | 0.25 | 0.25 | 71 |
| P7-2 | BAA10Y change over 63 sessions predicts it (Asvanunt and Richardson) | -0.002 | -0.11 | 0.54 | 0.54 | 72 |
| P7-3 | HC's own 12-month sign predicts it (trend) | 0.060 | 0.43 | 0.33 | 0.50 | 73 |

None is distinguishable from noise. The value look's IC of 0.15 has the published sign; with 220 months and overlapping returns its t is 0.62 (recorded 0.68; G238).

## 8. Conclusion

Recommendation: spec
Reason: every condition of plan §5 holds: the premium is positive (+2.5% a year, though t 0.65), the hedge removes the level (beta -0.07), the overlap with CREDIT is 0.86 (< 0.9), arm B's max drawdown 2008-2021 is -6.3% (within 10%), and B's worst crash-window drawdown (-3.7%) is shallower than A's (-5.1%). The power note in §6 says a recorded R1-with-HC run would most likely not clear the ladder's paired-Sharpe line.
Concluded: 2026-12-19
Lead decision: close (lead, 2026-12-23). Stays closed. Issuers do pay for crash risk, but the book already holds that risk in its credit sleeve (daily correlation 0.86), and in the book the pair adds only 0.10 of Sharpe against a line of 0.30. The t of 0.65 is the version levered to 10% volatility; the plain pair has Sharpe 0.45, t 2.19 from 2003-08 to 2021. In the 2020 fall neither book was clearly safer: from 19 February to 23 March the swapped book lost 2.35% against 0.42%, to 18 March 3.50% against 4.26%. Sizing credit by its spread continues on IDEA-111.

Earlier decision: close (lead, 2026-12-19, G170, DX54) — premium real, too small for the holdout; book gain a third of the ladder line. Failure review: [G170 results](../2026-12-19_sandbox_credit-v0-book/results.md) section 5

*Note, 2026-12-23: "too small for the holdout" was a computed pass chance against a 10% line, abolished on 2026-12-21
(DX165); it is history. What is measured still speaks against it: the Sharpe gain in the book is 0.10 to 0.11 against a
line of about 0.30, the premium's t is 0.65 in the version levered to 10% volatility (2.19 for the plain pair from 2003-08), and in the Covid fall the swapped book lost about 2 points more (-2.35%
against -0.42%, from 19 February to 23 March 2020; to 18 March it lost less, -3.50% against -4.26%: added 2026-12-24). Every condition the plan set for a spec held, so a new decision is the lead's.*

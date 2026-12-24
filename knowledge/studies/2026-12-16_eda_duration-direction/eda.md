# EDA — IDEA-101 duration-direction

*2026-12-16 · researcher base-book-components, lead goal G156 · all data to 2021-12-31 (training sandbox, DX136; stricter than the template's
2025-09-30) · plan: [eda_plan.md](eda_plan.md), first committed 76804686 (13:34), §8 amendment e921648f (21:34:51), both before the first
data read (`eda run`, 21:36:31) · notebook: [eda.ipynb](eda.ipynb) · page: [2026-12-16_IDEA-101_久期方向可多可空_数据探索.html](2026-12-16_IDEA-101_久期方向可多可空_数据探索.html)*

> **Corrected 2026-12-24:** the error of the recorded t counted the overlapping rows as if they were sessions (G238). At the right lag P7-1, P7-2 and P7-3 read t −0.62, −1.11 and −0.71 (recorded −0.76, −1.19 and −1.18). The recorded tables keep the values as first read.

## 1. Economic logic

- **The card's thesis.** Bond excess returns trend over months, and the 2-year leads the Fed. So a score of IEF's trend, the
  2-year over fed funds and the inflation regime should set the sign of duration: long when rates fall, short when they rise.
  The owner's ask (G156, by voice) was a layer on the base book that "picks long or short smartly".
- **What the data showed, 2008-2021.**
  - The pressure link held: the 2-year did lead the hikes, and the 10-year followed the 2-year (quarterly t 2.0).
  - The trace link the trade needs did not: IEF's monthly excess returns do not trend over 12 months (VR12 0.95).
  - The window was a long bond bull broken by four short sell-offs. Each score was right inside the sell-offs but paid more
    in the bull years between them.
## 2. Implications: results

<!-- eda-checks:start -->
> **Chain links refuted:** return_autocorrelation (trace).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `instruments_agree` | trace | IEF, TLT and the futures move together, and the synthetic short mirrors its fund | IEF with ZN below 0.80 | holds — daily, 2010-06 to 2021; ZN held-contract returns | corr_ief_zn 0.945, days_zn 2910, corr_ief_tlt 0.912, corr_synthetic_tbx_ief -1 |
| `return_autocorrelation` | trace | bond excess returns trend over months (VR12 > 1) | VR12 <= 1 | **refuted** — monthly IEF excess return, 2008-01 to 2021-12 | vr3 1.04, z3 0.28, vr6 1.08, z6 0.37, vr12 0.952, z12 -0.15, months 168 |
| `two_year_leads_hikes` | pressure | a wide 2-year over fed funds comes before hikes | DFF falls on average after g > 0.50 | holds — month-ends 2008-2021; 12-month-ahead DFF read to 2021-12 | months_wide 52, months_with_12m_ahead 51, mean_dff_change_12m 0.09, share_dff_up 0.667, g_before_2015_12_hike {'2015-06-30': 0.5, '2015-07-31': 0.58, '2015-08-31': 0.58, '2015-09-30': 0.51, '2015-10-30': 0.63, '2015-11-30': 0.8} |
| `ten_year_follows_two` | trace | the 10-year keeps repricing after the 2-year has moved | correlation <= 0 | holds — non-overlapping quarters, Newey-West SE (2 lags) | corr 0.233, beta 0.429, nw_t 2, quarters 55 |
| `inflation_turns_correlation` | who | in high and rising inflation, duration stops hedging stocks | the stock-bond correlation is not higher in those months | undecided — 63-session correlation of IEF and SPY excess returns | months_on 15, corr_on -0.34, corr_off -0.409, months_on_list ['2008-01', '2008-02', '2008-03', '2008-07', '2008-08', '2008-09', '2008-10', '2021-05', '2021-06', '2021-07', '2021-08', '2021-09', '2021-10', '2021-11', '2021-12'] |
| `rising_periods_unsigned` | returns | always long loses in the four rising periods | — (context) | holds — scaled IEF (10% vol), compounded | R-1 -0.0746, R-2 -0.151, R-3 -0.146, R-4 -0.186, outside_annual 0.128, periods_negative 4 |
| `whipsaw_years` | failure: range-bound years | the trend loses in trendless years | — (a count) | holds — sign changes of S_tr a year vs |IEF's calendar-year excess return| | corr_flips_abs_return -0.175, by_year {'2008': [5, 0.163], '2009': [7, 0.067], '2010': [5, 0.092], '2011': [5, 0.156], '2012': [7, 0.036], '2013': [4, 0.061], '2014': [8, 0.09], '2015': [5, 0.015], '2016': [6, 0.007], '2017': [5, 0.016], '2018': [8, 0.009], '2019': [10, 0.058], '2020': [6, 0.096], '2021': [5, 0.034]} |
| `policy_turns` | failure: policy reversal | the trend score lags the turns | — (a count) | holds — turn = sign of the 126-session DFF change, |change| > 0.25 | turns 2, months_until_trend_turns {'2016-12': 6, '2019-08': 0} |
| `zlb_silences_policy` | failure: zero_rates | at the zero bound the policy score is mostly 0 | share below 0.5 | undecided — zero_rates months 2008-2021 | zero_rate_months 106, share_pp_zero 0.726 |
| `crash_cost_of_short` | failure: equity_drawdown | a short side loses in equity crashes | — (a cost to state) | holds — IEF excess return on equity_drawdown days, 2008-2021; score held from the last month-end | days 611, ief_mean_bp_on 5.48, ief_mean_bp_off 0.72, share_short_tr 0.002, share_short_pp 0.537, share_short_inf 0.236, share_short_D 0.34 |
| `conundrum` | failure: hiking_cycle | in a hiking cycle the 10-year may not follow | — (context) | holds — first to last hike of 2015-2018 (post hoc span) | 2008-10-08..2008-10-08 {'d10y': 0.0, 'dff': 0.0, 'ratio': None}, hikes_2015-12-16..2018-12-19 (post hoc) {'d10y': 0.54, 'dff': 2.25, 'ratio': 0.24} |
<!-- eda-checks:end -->


Deviations from the plan, each stated here and in `sandbox_log.jsonl`:
- **`conundrum` span (post hoc).** `hiking_cycle` (a 126-session DFF rise above 0.75) never fires in 2015-2018 at 25 bp a
  quarter. The plan's 2016-2018 reading is therefore shown on the first-to-last-hike span, 2015-12-16 to 2018-12-19: the
  10-year rose 0.54 against 2.25 for DFF (ratio 0.24).
- **Identity tolerance (§8).** `ladder_daily.csv.gz` is saved to 8 decimals, so the plan's 1e-10 tolerance was finer than the
  file. The rebuild rounded to 8 decimals matches exactly (difference 0.0). The unrounded difference, 5.0e-9, is the file's
  rounding and is logged.
- **P6 (ZN calendar spread) not run.** Weekly usage was at 88%. The bill-financed carry of IEF is in the stream already.

## 3. Standard panels

- **P1 signal and input audit**, 168 months, 2008-01 to 2021-12:

  | score | long | flat | short | sign changes a year | longest run (months) |
  |---|---|---|---|---|---|
  | trend | 39% | 47% | 14% | 6.1 | 8 |
  | policy path | 5% | 64% | 31% | 1.9 | 43 |
  | inflation | 0% | 91% | 9% | 0.3 | 150 |
  | combined $D$ | 29% | 38% | 33% | 5.9 | 11 |

  - **The trend score is flat half the time:** the 12-month and 1-month signs disagree.
  - **The policy score is short in 2009 (all year), 2010 (42%) and 2018 (92%).** At the zero bound the 2-year sat 0.5 to
    1.0 above fed funds while the bond rallied.
  - **Inputs:** IEF, TLT, SHY, TIP and SPY total-return bars; DGS2, DGS10, DTB3, DFF and CPIAUCSL point in time; ZN
    held-contract returns from 2010-06 (2,910 days with IEF).
- **P4 events, regimes and change over time.**
  - Always long (IEF at 10% vol) had a Sharpe of 0.51 over 2008-2021 and +12.8% a year outside the four rising periods (high by construction: the rising periods were picked afterwards).
  - It lost in all four rising periods: −7.5%, −15.1%, −14.6% and −18.6%.
  - Per-period table (§4a): each score's return in each period, with always long's return beside it.

    | score | R-1 2009 | R-2 2013 | R-3 2016-H2 | R-4 2017-18 | outside (a year) | whole Sharpe |
    |---|---|---|---|---|---|---|
    | always long | −7.5% | −15.1% | −14.6% | −18.6% | +12.8% | 0.51 |
    | trend | −10.7% | +0.6% | −4.7% | −6.9% | +2.9% | 0.11 |
    | policy path | +7.1% | 0.0% | +0.2% | +7.0% | −4.8% | −0.38 |
    | inflation | 0.0% | 0.0% | 0.0% | 0.0% | −1.5% | −0.31 |
    | combined $D$ | −1.3% | +0.3% | −1.5% | 0.0% | −1.0% | −0.24 |

  - Every score passes the guard on its own (it beats always long in 3 or 4 of the 4 periods, and still does with its best
    period left out). But a score that is flat in a sell-off also beats always long, so the guard cannot tell a good
    direction from staying out. The looks and the book test decide.
- **P8 redundancy.**
  - The scores are close to independent of each other: the trend's correlation is 0.16 with the policy score and 0.08 with
    inflation.
  - Monthly correlation of each stream with SPY: trend −0.25, policy path +0.06, inflation +0.11, $D$ −0.12, always long
    −0.29.
- **P3 tails** (17 worst equity months): always long earned +2.8% a month in them, trend +1.6%, $D$ +0.3%, policy
  path −0.2%. A short side gives up most of the bond's crash hedge.
- **§4b, before 2008, descriptive only** (FRED-built 10-year bond, 1962-05 to 2007):
  - The trend score had a Sharpe of 0.68 against −0.05 for always long, and gained +71% in 1977-01..1981-09.
  - $D$ had a Sharpe of 0.16.
  - The trend worked in the one long bear market and is weak elsewhere. Not counted, not used to choose.

## 4. Failure conditions

| condition | proxy | what the data showed |
|---|---|---|
| range-bound years | flips a year (`whipsaw_years`) | more flips in years with small moves (corr −0.18); 2019 had 10 flips |
| policy reversal | 126-session DFF turns | 2 turns in the window; the trend took 6 months to follow the 2016-12 turn and 0 for 2019-08 |
| zero rates | `zero_rates` | 106 months; the policy score is 0 in 73% of them (line 0.8: undecided), short in most of the rest |
| equity crash | `equity_drawdown` | IEF earned +5.5 bp a day on those days against +0.7 bp otherwise; $D$ was short on 34% of them |
| hiking cycle | first to last hike, 2015-18 | the 10-year rose 0.24 of DFF's rise (the conundrum) |
| high inflation | `high_inflation` (score −1) | 15 months: 2008 and 2021-05 onward; the stock-bond correlation was −0.34 against −0.41 otherwise (undecided) |

## 5. Spec choices

None: the recommendation is close (§8). The scores, lookbacks and thresholds stay as the plan fixed them; none was tuned.

## 6. Prior and power

- **Looks.** One bond over 168 months gives an expected t of about 0.65 at a true IC of 0.05 (plan §4). All three ICs came
  out negative, so the power question does not arise: the signs were wrong.
- **Book.** The overlay touches one module of five. The paired SE of a Sharpe change against R1 is 0.063 (A) and 0.077
  (B). The losses were 2.7 and 3.2 SE.

## 7. Predictive looks

Predictive looks: 3

Each look reads 2008-01 to 2021-11 scores and returns to 2021-12-31 (DX52), on 10%-vol IEF excess returns over 21 sessions,
family `ts_momentum`.

| look | score | IC | NW t | p | BH-adjusted p | months | ledger row |
|---|---|---|---|---|---|---|---|
| P7-1 | trend (12-month + 1-month signs) | −0.067 | −0.76 | 0.78 | 0.93 | 167 | 62 |
| P7-2 | policy path (2-year minus fed funds) | −0.116 | −1.19 | 0.88 | 0.98 | 167 | 63 |
| P7-3 | inflation (CPI > 4% and rising) | −0.042 | −1.18 | 0.88 | 0.98 | 167 | 64 |

The policy-path look reads the same forecast error as IDEA-050's recorded FAIL (rates_curve). This look is the 8th spec of
`ts_momentum`.

### §8 book test (sandbox, not counted): R1 against the overlay, 2010-2021

All runs are on G144's code path. The R1 rebuild matches `ladder_daily` at its 8 decimals.

| book | Sharpe | t | a year | vol | max DD | Calmar | worst month | monthly skew | worst 1% of days |
|---|---|---|---|---|---|---|---|---|---|
| R1 (M-070) | 0.56 | 1.94 | +1.68% | 3.06% | −5.78% | 0.29 | −2.73% | +0.09 | −0.86% |
| A long/flat (M-098) | 0.39 | 1.36 | +1.17% | 3.10% | −7.49% | 0.16 | −2.65% | +0.04 | −0.88% |
| B long/short (M-099) | 0.32 | 1.09 | +0.95% | 3.14% | −8.99% | 0.11 | −2.65% | +0.04 | −0.89% |
| B, fee +0.50% | 0.31 | 1.08 | +0.93% | 3.14% | −9.10% | 0.10 | −2.65% | +0.04 | −0.89% |

- **Leverage is not the reason.** The overlaid books run at the same volatility as R1 (3.10-3.14% against 3.06%). Scaled to
  R1's volatility, A has a max DD of −7.38% and a Calmar of 0.16, B −8.77% and 0.11.
- **Paired Sharpe change:**
  - A −0.17 (SE 0.063, ρ 0.976);
  - B −0.25 (SE 0.077, ρ 0.965).
- **Rising periods (book return):**

  | book | R-1 2009* | R-2 2013 | R-3 2016-H2 | R-4 2017-18 |
  |---|---|---|---|---|
  | R1 | +2.1% | −1.9% | −1.1% | −0.8% |
  | A | +2.5% | −2.1% | −1.6% | −0.5% |
  | B | +2.0% | −1.8% | −1.7% | −0.2% |

  \* R-1 is read from the 2008-09 run of the same rules.

  A and B are each ahead of R1 in 2 of 4 periods, and behind in sum with the best period left out (A −0.30%, B −0.63%).
  The guard fails.
- **Months R1's duration lost money** (55 of 144; the module's own loss summed to −7.3%): the book lost −12.3% in R1, −11.8%
  in A and −10.4% in B. B cuts the losing months by 1.8 points.
- **Bond-bull stretches**, what the overlay gives up (book return):

  | book | 2010-04..08 | 2011-04..2012-07 | 2014-01..2016-07 | 2018-11..2020-07 |
  |---|---|---|---|---|
  | R1 | +3.4% | +3.2% | +1.1% | +5.7% |
  | A | +3.0% | +1.8% | −0.3% | +3.5% |
  | B | +2.8% | +1.6% | −1.8% | +3.0% |

- **Neighbourhood of the trend lookback** (full book, sandbox):

  | lookback (months) | 6 | 9 | 12 | 15 | 18 |
  |---|---|---|---|---|---|
  | A Sharpe | 0.40 | 0.40 | 0.39 | 0.41 | 0.41 |
  | B Sharpe | 0.30 | 0.33 | 0.32 | 0.31 | 0.33 |

  R1 is 0.56. Every setting is worse, and flat across the grid.
- **Luck line** (fast path, 500 draws of random directions with each lookback's flip rate, best of five):
  - The 95th percentile of the best Sharpe gain is +0.14 (A) and +0.11 (B).
  - The median is +0.05 and +0.01.
  - The real gains are −0.09 to −0.11 (A) and −0.16 to −0.18 (B), below even the median of random directions.
  - This reads as nothing, not a spike.

## 8. Conclusion

Recommendation: close
Reason: The trace link fails: IEF's excess returns do not trend over 12 months in 2008-2021 (VR12 0.95), and all three counted looks have a negative IC (P7-1 −0.067, P7-2 −0.116, P7-3 −0.042). As an overlay on R1's duration module, long/flat and long/short both lower Sharpe by 2.7 and 3.2 SE and deepen the max drawdown, at every trend lookback from 6 to 18 months, below the median of random directions; the guard fails (2 of 4 periods).
Concluded: 2026-12-16
Lead decision: close (lead, 2026-12-16, DX54)

## 9. Failure review

### Where it failed

- **The link that decided it: trace.** The score has to see a move that continues.
  - IEF's monthly excess returns have VR12 0.95 (z −0.15), and the trend look's IC is −0.067 (line: IC > 0 with t ≥ 1).
  - The pressure link held: after a wide 2-year (g > 0.50), DFF rose in 67% of months.
  - The 10-year did follow the 2-year (quarterly t 2.0). But the bond's excess return did not follow the score's sign.
- **In the book:** R1 already holds a trend gate on its duration ETFs. Replacing it with $D$ cost 0.17 of Sharpe even
  without shorts (A).

### Why, in the data

- **The bull between the sell-offs.** Always long earned +12.8% a year outside the four rising periods, which make up
  about 3.3 of the 14 years (40 months; true by construction, the rising periods were picked afterwards). Each score was short or flat in part of those bull years:
  - the policy score in 2009 to 2011 and 2015 to 2016: at the zero bound the 2-year priced hikes that came years later;
  - the trend score after each sell-off (2014: −7.0% against +18.8% for always long; 2019: −4.8% against +15.2%).
- **Whipsaw.** $D$ changes sign 5.9 times a year: the 1-month half of the trend score flips with month-to-month noise.
- **When it worked:** inside the sell-offs (2013, 2016-18) and in the 1977-81 bear market before the window. That stretch
  had a sustained rise in yields; the window's sell-offs lasted 6 to 14 months and were followed by full reversals.
- **What tells the two apart:** the length of the rise. A sign rule pays when rate rises last longer than its lookback.
  Here they did not, except in R-4.

### Scope comparison

The same window and costs, one row per alternative to each choice the plan fixed by assumption:

| choice | alternative | result |
|---|---|---|
| scope: standalone IEF vs R1's module | the book test | standalone $D$: Sharpe −0.24 vs always long 0.51; in the book A 0.39, B 0.32 vs R1 0.56 |
| action: short vs flat | A vs B | flat (A) loses less than short (B) in every row; the short side cost another 0.08 of Sharpe |
| lookback 12 months | 6, 9, 15, 18 | A 0.39-0.41, B 0.30-0.33: no setting near R1 |
| the score | trend only vs $D$ (standalone) | trend 0.11, $D$ −0.24, policy −0.38: adding the policy and inflation scores made it worse |
| window 2008-2021 | 1962-2007 (descriptive) | trend 0.68 vs always long −0.05: the effect lives in the 1977-81 bear market |

### What to add

1. **A rule for sustained rises only** (prior low, about 10%). Change the direction only when a rise outlasts the
   lookback, for example a 12-month rise in the 10-year above 1 point with the policy rate rising. It would fire rarely in
   2008-2021 (not checked), so the window cannot test it; 1962-2007 is discovery data (descriptive) and 2022 is the holdout.
   Data: none new.
2. **Keep R1's gate as the long/flat layer.** It already beat $D$ in this window. A comparison of R1 against R1 without the
   gate on duration would say what the gate earns. One sandbox run, the lead's call.
3. **No short side for now.** The short side lost the crash hedge (+2.8% a month in the worst equity months) and cost Sharpe in
   every setting. A short would need evidence from a sustained rise that this window does not contain.

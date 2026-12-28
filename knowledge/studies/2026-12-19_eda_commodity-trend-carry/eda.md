# EDA — IDEA-105 commodity-trend-carry

*2026-12-19 · G163 · researcher session spare-4 · pysystemtrade only (DX146), 19 commodity futures, data read
1993-01-01..2011-05-31 (1970-1992 reserved for G127; CME 2011-06..2021-12 only as the seen window) · plan:
[eda_plan.md](eda_plan.md), committed before any data at 9fe20f3e 2026-12-19T03:06:00+08:00 · page:
[2026-12-19_IDEA-105_商品趋势加展期_数据探索.html](2026-12-19_IDEA-105_商品趋势加展期_数据探索.html) · notebook: [eda.ipynb](eda.ipynb)*

> **Corrected 2026-12-24:** the error of the recorded t counted the overlapping rows as if they were sessions (G238). At the right lag P7-1 reads t 2.07 (p .019, BH .051), P7-2 t 1.61 (p .053, BH .124) and P7-3 t 2.36 (p .009, BH .038); recorded 2.48, 2.14 and 3.15. The recorded tables keep the values as first read.

> **Note 2026-12-21 (G197, [signoff_reread.md](signoff_reread.md)).** The numbers below use daily pysystemtrade prices and data to 2011-05. The sign-off (DX120) allows weekly and
> monthly returns before 2010-06 only. Read again inside it, the rule still passes with less margin (p 0.033; 0.061 without 2008; trend alone 0.038 and 0.089). The base-book proxy's
> gain mostly goes away. The text below is unchanged.

**Verdict first.** The pre-registered rule passes on both legs. In the 82 months (of 207, 1994-03..2011-05) in
which the same-vendor 60/40 futures proxy lost money, trend plus carry (TC) beat long-only (LO) by **+1.15% a month**
(p 0.006). Without 2008 the gap is +0.94% (p 0.019), on 1993-2005 alone +1.35% (p 0.010), and leaving out any one
year gives p ≤ 0.037. Recommendation: **spec**.

> **Corrected 2026-12-20 (G178, [less_exposure.md](less_exposure.md)).** The reading "a hedge shape, not a premium: LO's equity beta
> removed" below does not hold on this window. In the down months LO made +0.27% a month and TC +1.42%, so bills instead of LO would
> have lost. TC won through its own return; no extra protection beyond its beta was seen, which is not proof that there is none.
> The recorded numbers stand.

*First reading, superseded on 2026-12-20 (G178, the note above): in the down months TC won through its own return.* The gain was first read as a **hedge shape, not a premium**:
- In the other months TC trails LO by 0.50% a month, and over the whole window D averages only +0.15% a month.
- LO carries equity beta (correlation with SP500 +0.24); TC does not (−0.13). D's monthly beta on SP500 is −0.27
  (t −3.2).
- What TC buys is a smaller drawdown: −12.5% against −31.7%, Calmar 0.81 against 0.26, Sharpe 0.89 against 0.76.

## 1. Economic logic

The chain held where it could be measured:
- **Who.** Commercial net positions and the curve line up: COT commercial net % OI against the carry forecast, median
  correlation −0.12 over 18 roots.
- **Pressure.** Long-only pays the roll: −3.3% a year in the 15 contango years, −1.8% a year over the whole window
  (scaled LO arm).
- **Trace.** Roll yield is a slow state (month-end carry AR1 0.64-0.99, all 19 roots above 0.5). Commodity returns
  continue over months (median monthly variance ratios 1.30 energy, 1.26 metals, 1.14 agriculture).

What the data corrects in the thesis:
- **Trend is the reliable leg in stress months.** Trend alone against LO gains +1.03% a month (p 0.0075; page, table
  6a). Carry alone gains +0.81% but is too noisy to pass (p 0.137); its counted look is positive but, with the right error lag,
  not clear of zero (P7-2, t 1.61; recorded as 2.14).
- **TC's gain in the down months is its own return** (corrected by G178, see the note at the top; this line first said it was
  mostly the removal of LO's equity beta). The down months sit where stocks and commodities fell together (1997-98, 2000-02,
  2008 H2), and the up-months give part of the gain back, most visibly in the 2003-07 boom (LO +145%, TC +75%).

## 2. Implications: results

> Which day: `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Failure rows refuted by their own line (read each row for which way it was asked):** reversals (vol_spike), inflation_boom (high_inflation), risk_off_crash (equity_drawdown), dollar_rally (dollar_rally).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `hedgers_short_backwardation` | who | where commercials are more net short, the curve is more backwardated | median correlation >= 0 | holds — monthly: legacy COT commercial net % OI (7 days after the report) vs the carry forecast, 1994-2011 | median_corr -0.119, n_roots 18, per_root {'CRUDE_W': -0.044, 'GAS_US': -0.423, 'HEATOIL': -0.129, 'GASOILINE': 0.134, 'GOLD': -0.624, 'SILVER': -0.423, 'COPPER': -0.16, 'PLAT': -0.021, 'PALLAD': 0.122, 'CORN': -0.575, 'SOYBEAN': -0.304, 'WHEAT': 0.195, 'SOYMEAL': -0.126, 'SOYOIL': -0.171, 'RICE': 0.212, 'LIVECOW': -0.089, 'LEANHOG': -0.113, 'FEEDCOW': 0.249} |
| `roll_cost_of_long_only` | pressure | LO pays the roll in contango | roll share >= 0 in contango years | holds — scaled LO arm; roll = held weight x carry / 252; contango year = median carry < 0 | roll_pct_a_year_in_contango_years -3.29, contango_years [1994, 1995, 1997, 1998, 1999, 2000, 2001, 2002, 2005, 2006, 2007, 2008, 2009, 2010, 2011], roll_pct_a_year_all -1.83, total_pct_a_year_all 8.1, roll_pct_a_year_by_class {'agriculture': -1.04, 'energy': -0.12, 'metals': -0.66} |
| `carry_persists` | trace | the roll yield is a slow state | most roots below 0.5 | holds — AR1 of the month-end carry forecast | share_above_0.5 1, ar1 {'CRUDE_W': 0.971, 'BRENT_W': 0.967, 'GAS_US': 0.884, 'HEATOIL': 0.94, 'GASOILINE': 0.868, 'GOLD': 0.987, 'SILVER': 0.939, 'COPPER': 0.98, 'PLAT': 0.985, 'PALLAD': 0.908, 'CORN': 0.971, 'SOYBEAN': 0.974, 'WHEAT': 0.957, 'SOYMEAL': 0.952, 'SOYOIL': 0.976, 'RICE': 0.865, 'LIVECOW': 0.636, 'LEANHOG': 0.919, 'FEEDCOW': 0.892} |
| `slow_reaction` | trace | commodity returns continue over months | median VR <= 1 in 2 or more classes | holds — monthly variance ratios, median over roots and q = 3, 6, 12 | median_vr_by_class {'energy': 1.299, 'metals': 1.258, 'agriculture': 1.135}, classes_above_1 3 of 3, per_root {'CRUDE_W': {'VR3': 1.299, 'VR6': 1.555, 'VR12': 1.618}, 'BRENT_W': {'VR3': 1.291, 'VR6': 1.535, 'VR12': 1.63}, 'GAS_US': {'VR3': 1.057, 'VR6': 1.194, 'VR12': 1.313}, 'HEATOIL': {'VR3': 1.187, 'VR6': 1.451, 'VR12': 1.653}, 'GASOILINE': {'VR3': 1.053, 'VR6': 1.092, 'VR12': 1.068}, 'GOLD': {'VR3': 0.837, 'VR6': 0.859, 'VR12': 1.043}, 'SILVER': {'VR3': 0.893, 'VR6': 0.921, 'VR12': 0.838}, 'COPPER': {'VR3': 1.356, 'VR6': 1.697, 'VR12': 1.66}, 'PLAT': {'VR3': 1.305, 'VR6': 1.472, 'VR12': 1.258}, 'PALLAD': {'VR3': 1.128, 'VR6': 1.394, 'VR12': 1.615}, 'CORN': {'VR3': 1.262, 'VR6': 1.419, 'VR12': 1.267}, 'SOYBEAN': {'VR3': 1.005, 'VR6': 1.044, 'VR12': 1.061}, 'WHEAT': {'VR3': 1.106, 'VR6': 1.391, 'VR12': 1.684}, 'SOYMEAL': {'VR3': 1.048, 'VR6': 0.992, 'VR12': 0.897}, 'SOYOIL': {'VR3': 0.979, 'VR6': 1.073, 'VR12': 1.043}, 'RICE': {'VR3': 1.002, 'VR6': 1.131, 'VR12': 1.247}, 'LIVECOW': {'VR3': 1.215, 'VR6': 1.29, 'VR12': 1.476}, 'LEANHOG': {'VR3': 1.163, 'VR6': 1.201, 'VR12': 1.269}, 'FEEDCOW': {'VR3': 1.135, 'VR6': 1.126, 'VR12': 1.236}} |
| `costs_and_turnover` | trace | both arms tradable at our costs | TC cost above 2% a year | holds — scaled arms; CME tick and IBKR fee on pysystemtrade prices | LO {'cost_pct_a_year': 0.78, 'turnover_a_year': 14.7}, TC {'cost_pct_a_year': 1.324, 'turnover_a_year': 24.5} |
| `d_in_stress_months` | returns | TC beats LO when the stock-bond book loses | p > 0.10 | holds — §5 rule: spec needs p <= 0.10 on the full window and without 2008 | full {'months': 207, 'from': '1994-03', 'to': '2011-05', 'down_months': 82, 'mean_down_pct': 1.147, 'p': 0.006, 'mean_up_pct': -0.5, 'down_minus_up_pct': 1.648, 'down_minus_up_90ci_pct': [0.704, 2.648]}, without_2008 {'months': 195, 'from': '1994-03', 'to': '2011-05', 'down_months': 75, 'mean_down_pct': 0.941, 'p': 0.019, 'mean_up_pct': -0.561, 'down_minus_up_pct': 1.502, 'down_minus_up_90ci_pct': [0.6, 2.446]}, decision_pass True |
| `d_whole_window` | returns | TC beats LO over the whole window | TC Sharpe below LO's | holds — monthly, both arms scaled to 10% | LO {'mean_pct': 0.711, 'sharpe': 0.762, 'maxdd_pct': -31.68, 'calmar': 0.259, 'worst_month_pct': -7.47}, TC {'mean_pct': 0.864, 'sharpe': 0.89, 'maxdd_pct': -12.52, 'calmar': 0.81, 'worst_month_pct': -7.48}, mean_D_pct 0.152, corr_TC_LO 0.171 |
| `reversals` | failure:vol_spike | sharp reversals hurt TC against LO | not lower | **refuted** — daily D = TC - LO, next 10 sessions | onsets 58, mean_10d_D_after_onset_pct 0.538, mean_10d_D_all_pct 0.069 |
| `inflation_boom` | failure:high_inflation | LO beats TC when inflation is high | not lower | **refuted** — daily D in high_inflation (CPI > 4%) against outside | D_annualised_on_pct 29.4, D_annualised_off_pct -0.18, days_on 297 |
| `risk_off_crash` | failure:equity_drawdown | a broad sell-off with TC still long | not lower | **refuted** — daily D in equity_drawdown (SPY > 10% below its high) against outside | D_annualised_on_pct 5.41, D_annualised_off_pct 0.53, days_on 1129 |
| `trendless_years` | failure:trendless | ranges weaken TC | not lower | holds — the third of full years (1994-2010) with the weakest mean |trend forecast| | weak_years [1995, 1994, 1997, 2009, 2006], TC_return_weak_vs_rest_pct [0.74, 14.63], abs_trend_by_year {'1994': 10.55, '1995': 10.04, '1996': 13.84, '1997': 10.89, '1998': 14.16, '1999': 13.35, '2000': 13.97, '2001': 12.33, '2002': 11.51, '2003': 11.84, '2004': 13.95, '2005': 12.25, '2006': 11.42, '2007': 12.3, '2008': 14.21, '2009': 11.0, '2010': 11.77, '2011': 14.31} |
| `dollar_rally` | failure:dollar_rally | a dollar rally breaks the link | not lower | **refuted** — daily D in dollar_rally (broad dollar +5% over 126 days) against outside | D_annualised_on_pct 21.7, D_annualised_off_pct 1.02, days_on 157 |
<!-- eda-checks:end -->
Note on `costs_and_turnover`: the first run coded "holds" as TC cost < 1% a year; the plan says < 2%. Fixed to the
plan, so 1.32% a year now reads "holds". No other check changed.

## 3. Standard panels

- **P1 signal and input audit** (`results/rest.json` → `quality`; page table 10):
  - Roots: the plan's KR_WHEAT and OATS codes do not exist in the lake (their pysystemtrade names are REDWHEAT and
    OAT). Under the plan's §0 rule ("codes not present under these names are listed in P1 and left out") they are out,
    which leaves 19 roots: energy 5, metals 5, agriculture 9. They are not added after the data was read; adding them
    is a spec question.
  - Entry: every root enters 1994-01 except COPPER (1996-09, first data 1995-09). First counted month-end 1994-01-31;
    209 counted month-ends, none missing; first scaled month 1994-03.
  - Carry fill: 69% GAS_US, 71% SILVER, 76% RICE, 91% for CORN, SOYMEAL and SOYOIL, ≥ 93% for the rest. 4% of live
    root-days are trend-only.
  - Snapshots: 0.2% of sessions' last snapshot is not at 23:00 UTC. Two daily returns are above 10 sd (GOLD,
    PALLAD), kept.
  - Cost units: pysystemtrade price / CME settle ratios are 0.99-1.11, used only to put the CME tick and fee on
    pysystemtrade's unit, never as a return.
- **P4 events, regimes and change over time:**
  - Growth, drawdown and holdings are in figure 1 of the page.
  - D by year: +47.7 points in 1998, +26.0 in 2001, +28.3 in 2008.
  - TC lost to LO in 10 of the 18 years: by 12-20 points in 2002, 2003, 2005, 2007 and 2009, and by less in 1995,
    1999, 2000, 2010 and 2011 (to May).
  - Episodes, LO / TC:

    | episode | LO | TC |
    |---|---|---|
    | 1997-07..1998-12 | −25.1% | +29.4% |
    | 2000-09..2002-09 | −6.2% | +4.9% |
    | 2003-07 boom | +145.3% | +74.7% |
    | 2008 H2 | −20.7% | +8.6% |
    | 2010-01..2011-05 | +31.7% | +19.2% |
  - By class, mean D in stress months: agriculture +0.57%, energy +0.40%, metals +0.19%.
- **P8 redundancy** (monthly correlations):
  - LO with 60/40 +0.22, with SP500 +0.24, with US10 −0.05;
  - TC with 60/40 −0.13, with SP500 −0.13, with US10 0.00;
  - TC with LO +0.17.
- **P2** (D on SP500 and US10, monthly, Newey-West 3 lags): SP500 −0.27 (t −3.2), US10 0.00 (t 0.0), constant
  +0.3% a month (t 0.9).
- **P3** (the 60/40 proxy's worst 10%, 21 months, at or below −3.29%): mean D +2.56% (LO −1.12%, TC +1.44%).
- **P6** (futures curve): covered by `carry_persists` and `roll_cost_of_long_only`.
- **Base-book proxy** (SP500, US10 and the commodity arm at equal risk; reported, not a rule):

  > The books in the table below are not brought to the same volatility; compare them by Sharpe only.

  | book | Sharpe | max drawdown | Calmar |
  |---|---|---|---|
  | M-130, commodity LO | 1.09 | −21.3% | 0.58 |
  | M-131, commodity TC | 1.34 | −9.1% | 1.49 |

## 4. Failure conditions

| condition | proxy | finding |
|---|---|---|
| sharp reversals | `vol_spike` | refuted: D over the next 10 sessions after the 58 onsets +0.54%, against +0.07% on all days |
| inflation boom | `high_inflation` | refuted: D +29.4% a year annualised in the state (297 days), −0.2% outside |
| broad risk-off sell-off | `equity_drawdown` | refuted: D +5.4% a year in the state, +0.5% outside |
| trendless ranges | not measurable by a proxy; measured as the mean absolute trend forecast by year | **holds**: TC +0.7% a year in the weakest third of years (1994, 1995, 1997, 2006, 2009), +14.6% in the others |
| dollar rally | `dollar_rally` | refuted: D +21.7% a year in the state (157 days), +1.0% outside |

The one failure condition found is trendless years. It costs return but leaves most of the stress-month gap in place:
- the five weak years hold 17 of the 82 stress months;
- D in those months is +3.25% (1994, 4 months), +1.13% (1997, 3), +0.65% (2006, 5) and −1.35% (2009, 5); 1995 has
  no stress month.

## 5. Spec choices

- **Universe.** The 19 roots, with REDWHEAT and OAT as the spec's universe question.
- **Book and weights.** Three classes at equal risk, each live root at equal risk in its class; the G161 forecasts
  unchanged; 10% buffer; monthly ex-ante scaling to 10%.
- **Carry leg.** Kept at 0.4, because P7-2's slope is positive (the plan's condition).
- **What the spec is.** TC as a candidate commodity module that replaces long-only, judged against LO on the same
  roots, costs and scaling.
- **Vendor.** Using it inside the base book needs the whole book on one vendor (DX146). That is the lead's design
  question, the same one G161 raised.
- **The final run.** One run on 2022 onward (DX136), with the same label definition and rule.

## 6. Prior and power

- **Power, before data** (`rule_power.json`, 208 months): a real gap of +0.5% a month in down months passes both legs
  47.6% of the time. The false-pass rate is 8.1%.
- **Observed.** +1.15% (+0.94% without 2008), about twice the planning size. The prior was moderate (eda_plan §6).
- **One-sign check.** All three looks, all three rule windows, every leave-one-year-out p and the seen CME window have
  the same sign.
- **For the spec's `# Prior:` line.** The effect is concentrated in equity-commodity co-crash months, and those are
  rare in 2022 onward: 2022 had commodities up and stocks down. The holdout may have few informative months.

## 7. Predictive looks

Predictive looks: 3

Recorded 2026-12-19T03:08:10+08:00 through `run_look`. pysystemtrade, 19 roots, month-end scores from 1994-01-31 to
2011-05-31 (inside the training period), against the next 21 sessions' returns, each scaled by 0.10/σ at the
month-end, pooled within roots. Family `ts_momentum`, evidence `documented`.

| look | question | slope | t | IC | p | n | ledger |
|---|---|---|---|---|---|---|---|
| P7-1 | trend forecast | 2.0e-4 | 2.48 | +0.064 | 0.007 | 1,881 | 74 |
| P7-2 | carry forecast | 2.0e-4 | 2.14 | +0.081 | 0.016 | 1,881 | 75 |
| P7-3 | combined forecast | 2.0e-4 | 3.15 | +0.079 | 0.001 | 1,881 | 76 |

BH-adjusted p within the family: 0.021, 0.040, 0.005.

*Correction, 2026-12-24: the table keeps the recorded values. Their error used 21 lags on monthly data; with the right lag
of 1 (G238, `alpha_research/research/framework_audit/2026-12-22_g238_look_lag.md`) the t are 2.07, 1.61 and 2.36, p 0.019,
0.053 and 0.009, BH 0.051, 0.124 and 0.038. The slopes do not change. Carry alone is no longer significant at 5%.*

**Sample caveat, found after recording.** `forward_returns` needs 21 consecutive non-missing daily returns. On some
sessions a root has no pysystemtrade snapshot, so the looks used 1,881 of the 3,939 scored root-months. With a
missing session counted as a 0 return (a sandbox read in `posthoc.py`, not recorded), n is 3,920 and t is 3.33,
2.37 and 3.67. The recorded numbers stand.

## 8. Conclusion

Recommendation: spec
Reason: the pre-registered rule passes on the full window (p 0.006) and without 2008 (p 0.019), and on 1993-2005 alone; trend plus carry beats long-only in the months a stock-bond book loses because it drops long-only's equity beta, at the cost of part of commodity booms (whole-window D only +0.15% a month). **Corrected since:** inside the data sign-off p is 0.033, and 0.061 without 2008 (G197); long-only did not lose in those months, the gain is TC's own return (G178).
Concluded: 2026-12-19
Lead decision: narrow (lead, 2026-12-23). Producers pay to lock prices, and trend plus carry beat long-only by 1.09% a month in the months in which the 60/40 mix lost money (1994 to 2010; wording corrected 2026-12-28, it said "when stocks and bonds lost"). But it averaged zero in 2011 to 2021 and hardly changed a simplified three-part book (Sharpe 1.16 to 1.17). First ask, with IDEA-058, 060 and 061, whether these are one payment.

Earlier decision: parked (lead, 2026-12-19): not run as a screen; a source of return, unconfirmed, off the base-book v2 list (lead, 2026-12-21, G178 and G197). Taken from the card's `*spec:*` line: "Lead, 2026-12-19: not run, 2022 onward stays closed for this card; the card stays open. Off the base-book v2 list (lead, 2026-12-21, G197), unconfirmed; not for G127, whose design is frozen (86e0398e) and already holds a trend sleeve", and from its `*role:*` line of 2026-12-21: "a source of return, unconfirmed, not a hedge candidate (G178), not queued". Record fix G203 (2026-12-21): this line was left "pending" when the decision was made; written by researcher session spare-1 as the lead's edit; no result, number or ledger row changed.

### Process notes (disclosed)

- **Order of reads.** After the plan commit (03:06) and before the looks (03:08:10), the P1 input audit read
  pysystemtrade dates, carry fill, the largest daily return, cost per trade and median carry (no book return), and
  the look inputs' shapes. Book returns were read only after the looks.
- **Label fix.** The first rule read (03:10-03:11) used a faulty 60/40 label: it dropped every session on which one
  leg had no print (90 of 4,691, mostly bond holidays, e.g. 2008-10-13, SP500 +14.1%), so October 2008 read −17.4%.
  - Fixed to the plan's definition: a missing leg is a 0 return that day, as in the arms.
  - First read: full p 0.0145 (79 down months), without 2008 p 0.035, 1993-2005 p 0.0165. Both reads pass.
  - Logged in `sandbox_log.jsonl`. No look used the label.
- **Two code fixes to match the plan.** The roots that did not match their codes, and the cost threshold, both above.
- **Lineage.** M-125 to M-132 (M-122 to M-124 are G169's, #345).

Files: `pst.py` (engine; G161's `cta.py` loaded by path), `run_looks.py`, `checks.py`, `run_rest.py`, `posthoc.py`,
`rule_power.py`, `build_page.py`; results in `results/`, `eda_results.json`, `p7_looks.json`, `sandbox_log.jsonl`.

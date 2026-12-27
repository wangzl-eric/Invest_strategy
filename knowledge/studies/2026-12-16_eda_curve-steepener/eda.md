# EDA — IDEA-097 Treasury curve steepener momentum, DV01-neutral

*2026-12-16 · researcher session spare-4, goal G148 (owner "先开始吧") · every input read to 2021-12-31 only (DX136; stricter
than the template's 2025-09-30) · lake only · plan: [eda_plan.md](eda_plan.md), committed before any data (4fc9307d,
11:46:39 SGT) · code: [checks.py](checks.py) (the eleven checks), [run_rest.py](run_rest.py) (looks, panels, page series) ·
page in Chinese: [2026-12-16_IDEA-097_做陡动量替代久期_数据探索.html](2026-12-16_IDEA-097_做陡动量替代久期_数据探索.html) · run log: [sandbox_log.jsonl](sandbox_log.jsonl)*

> **Corrected 2026-12-24:** the error of the recorded t counted the overlapping rows as if they were sessions (G238). At the right lag P7-1, P7-2 and P7-3 read t 3.09, 3.42 and −0.59 (recorded 3.22, 3.43 and −0.55). The recorded tables keep the values as first read.

## 1. Economic logic

The card's chain, as the data left it:
- **Who and pressure hold.** At 6 of 7 first cuts since 1984, the 2-year had priced less easing over the next 12
  months than came (priced −0.9 to +0.9 points; realised −0.1 to −3.9). The curve steepened in the 12 months after all 7
  first cuts (+0.06 to +1.98 points). This is the forecast error of Cieslak (2018), seen in the slope.
- **The trace the card named does not hold.** The card expected the slope to trend over months. In aggregate it does
  not: the 6-month variance ratio of monthly slope changes is 0.93 (z −0.29). Persistence is short and depends on the
  state:
  - the 3-month ratio is 1.07;
  - the one-month autocorrelation of slope changes is +0.18 in easing months, +0.27 outside both cycles, and **−0.25 in
    hiking months**.
- **The returns link holds.** P7-1 (6-month slope momentum): IC 0.118, t 3.1. P7-2 (easing state): IC 0.135, t 3.4.
  P7-3 (carry): IC −0.015. The return comes from the policy cycle, not from a general trend in the slope.
- **The steepener is not level-neutral.** At 10% volatility its monthly beta on IEF is −0.65: it gains when bonds fall.
  A DV01-matched steepener still loads on the level, because rate rallies since 2002 were led by the long end.

## 2. Implications: results

<!-- eda-checks:start -->
> **Chain links refuted:** slope_trend_persistence (trace), level_neutral (returns).
> **Failure rows refuted by their own line (read each row for which way it was asked):** carry_when_inverted (curve_inverted).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `front_end_follows_policy` | who | the 2-year moves with the policy rate, the 10-year much less | the 10y's beta >= the 2y's | undecided — 6-month non-overlapping changes, 1976-2021, NW SE | beta_DGS2 0.255, se_DGS2 0.122, beta_DGS10 0.131, se_DGS10 0.074, n_6m_windows 91 |
| `easing_underpriced` | pressure | at each first cut the 2-year priced less easing than came | larger in 3 or fewer of 7 | holds — state read on the last session before the cut month; priced = DGS2 - DFF (straight-line path) | episodes [{'first_cut': '1984-09', 'dff_before': 11.65, 'priced_12m': 0.91, 'realised_12m': -3.85}, {'first_cut': '1989-06', 'dff_before': 9.77, 'priced_12m': -0.9, 'realised_12m': -2.08}, {'first_cut': '1995-07', 'dff_before': 5.96, 'priced_12m': -0.07, 'realised_12m': -0.96}, {'first_cut': '1998-09', 'dff_before': 5.51, 'priced_12m': -0.58, 'realised_12m': -0.14}, {'first_cut': '2001-01', 'dff_before': 5.41, 'priced_12m': -0.3, 'realised_12m': -3.87}, {'first_cut': '2007-09', 'dff_before': 5.0, 'priced_12m': -0.92, 'realised_12m': -3.06}, {'first_cut': '2019-07', 'dff_before': 2.4, 'priced_12m': -0.65, 'realised_12m': -2.32}], more_easing_than_priced 6, of 7 |
| `slope_trend_persistence` | trace | slope changes trend over months (VR6 > 1) | VR6 <= 1 | **refuted** — monthly slope changes 1976-2021 | VR6 0.932, z_robust -0.29, months 546 |
| `steepening_in_easing` | trace | the curve steepens in the 12 months after the first cut | positive in 3 or fewer of 7 | holds — from the last session before the cut month to 12 months later | episodes [{'first_cut': '1984-09', 'slope_before': 0.28, 'slope_12m_later': 1.32, 'change': 1.04}, {'first_cut': '1989-06', 'slope_before': -0.23, 'slope_12m_later': 0.14, 'change': 0.37}, {'first_cut': '1995-07', 'slope_before': 0.39, 'slope_12m_later': 0.62, 'change': 0.23}, {'first_cut': '1998-09', 'slope_before': 0.16, 'slope_12m_later': 0.22, 'change': 0.06}, {'first_cut': '2001-01', 'slope_before': 0.01, 'slope_12m_later': 1.99, 'change': 1.98}, {'first_cut': '2007-09', 'slope_before': 0.43, 'slope_12m_later': 1.47, 'change': 1.04}, {'first_cut': '2019-07', 'slope_before': 0.25, 'slope_12m_later': 0.48, 'change': 0.23}], steepened 7, of 7 |
| `carry_when_inverted` | failure:curve_inverted | the steepener pays carry while inverted | carry not negative when inverted | **refuted** — carry not negative when inverted: the failure condition is not active | carry_inverted 0.0192, carry_other 0.0343, days_inverted 497, unit a year, at 10% vol |
| `hiking_flattens` | failure:hiking_cycle | the slope flattens in hiking cycles | slope not falling in hiking months | holds | mean_6m_change_hiking -0.498, mean_6m_change_other 0.043, hiking_months 39, after_last_hike [{'last_hike': '1984-08', 'share_flattener_next_6m': 0.33}, {'last_hike': '1989-05', 'share_flattener_next_6m': 0.17}, {'last_hike': '1995-02', 'share_flattener_next_6m': 0.5}, {'last_hike': '1997-03', 'share_flattener_next_6m': 1.0}, {'last_hike': '2000-05', 'share_flattener_next_6m': 0.5}, {'last_hike': '2006-06', 'share_flattener_next_6m': 0.67}, {'last_hike': '2018-12', 'share_flattener_next_6m': 0.83}], mean_share_flattener 0.57 |
| `policy_turns` | failure:policy_reversal | the slope trend breaks at policy turns | none (a count) | holds — a count; nothing to refute | turns 34, turn_dates ['1977-05-28', '1979-06-30', '1979-07-31', '1980-05-31', '1980-11-29', '1981-10-31', '1982-03-31', '1982-07-31', '1983-07-30', '1983-09-30', '1983-10-29', '1984-10-31', '1985-11-30', '1986-03-28', '1986-12-31', '1987-10-31', '1988-05-28', '1989-08-31', '1994-02-26', '1995-10-31', '1996-02-29', '1996-03-30', '1996-06-29', '1996-07-31', '1996-12-31', '1997-09-30', '1997-12-31', '1998-08-29', '1999-06-30', '2000-11-30', '2004-07-31', '2007-08-31', '2017-01-31', '2019-08-31'], signal_agrees_within_3m_share 0.82, lag_months [0, 0, 2, 0, 0, 0, 1, 0, 0, 0, None, 1, 0, None, 2, 0, 0, 0, 0, 1, None, 0, 1, 2, 0, None, 0, 0, None, 0, 0, 0, None, 3] |
| `bear_steepening` | failure:high_inflation | bear steepening when inflation is high | corr not higher in high inflation | holds | corr_high_inflation 0.128, corr_other -0.184, months_high 22 |
| `zlb_pins_front` | failure:zero_rates | at the zero bound the slope moves with the 10-year only | 2y share not lower at ZLB | holds | R2_zero_rates 0.036, R2_other 0.495, months_zlb 106 |
| `fred_vs_futures` | trace | the FRED-built steepener tracks the futures steepener | daily corr below 0.80 | undecided — FRED re-dated to the reference day (PIT lag 1 calendar day) | corr_daily_futures 0.876, corr_monthly_futures 0.92, days 2889, first 2010-06-09, corr_daily_etf_shy_ief 0.796, corr_monthly_etf_shy_ief 0.942, vol_ratio_futures_over_fred 0.841 |
| `level_neutral` | returns | the scaled steepener carries little level or equity risk | a beta beyond +-0.5 | **refuted** | beta_IEF -0.65, se_IEF 0.115, beta_SPY 0.006, se_SPY 0.045, months 234 |
<!-- eda-checks:end -->

Post hoc note on `carry_when_inverted` (written after the data): the plan's carry leaves roll-down out. On that measure
the steepener earns carry relative to the 3-month bill even on an inverted curve (+1.9% a year at 10% volatility,
against +3.4% otherwise). The literature review's finding 4 ("the steepener pays carry when inverted") relied on
roll-down and is not supported by the plan's measure.

Dating of the FRED series (added 2026-12-16 at the lead's request, after the results):
- **How the series is dated.** It is dated by availability. The PIT layer moves each yield one calendar day after its
  reference date, so the FRED steepener's return on day $t$ is the yield change between the reference days before
  $t$. It lines up with the futures at a one-day lag, so `fred_vs_futures` moves FRED back one day before it compares.
- **The P7 looks are not affected.** The score and the returns sit on the same availability-dated index.
  - The month-end score uses yields up to the reference day before the month-end.
  - The forward return starts with the next session's change, which is the change from that reference day on.
  - Nothing overlaps and no day is skipped.
- **Volatility scaling.** It is set at month-end on the same index and applied from the next session.

## 3. Standard panels

- **P1 signal and input audit.**
  - Inputs: DGS2, DGS10, DGS5, DTB3 and DFF from 1976-06-02, PIT lag 1 calendar day, no gaps after the start; ZT and ZN
    held-contract returns from 2010-06-09 (2,889 sessions with both).
  - The signal over 540 month-ends: steepener 47.5% of months, 78 sign changes, longest run 31 months.
  - The futures steepener tracks the FRED form at a daily correlation of 0.876 and a monthly one of 0.92. The futures
    volatility is 0.84 of the FRED form's: the futures legs are not constant-maturity (ZN's 7-year notional maturity
    against the 10-year).
- **P4 events, regimes and change over time.**
  - The unsigned steepener at 10% volatility returned −21% (1970s, from 1976-09), +40% (1980s), +60% (1990s), +51%
    (2000s), **−44% (2010s)**, and +9% (2020-2021).
  - Its Sharpe over 1976-2021 is 0.16; with the signal, 0.45 (the curve of P7-1, shown on the page after the look was
    recorded).
  - 2010-2021: unsigned FRED −0.32, unsigned futures −0.35, signed FRED +0.27.
- **P8 redundancy.**
  - The signal's correlation with IDEA-049's carry score (proxy: (DGS10 − DTB3)/D10) is 0.23, and with the sign of
    IEF's 12-month return −0.07.
  - The unsigned steepener's daily correlation with G143's TERM module is 0.01, and with SPY −0.01 (2006-08 to 2021).
    It is a new stream, unrelated to the duration module it would replace.
- **P2 linear relation.** In `level_neutral`: beta −0.65 (SE 0.12) on IEF, 0.01 (SE 0.05) on SPY, monthly, 2002-07 to
  2021.
- **P3 tails.** In the worst 10% of SPY months (35 months) the unsigned steepener averaged +0.95% a month, against
  −0.09% in the others. A bull steepener is crash insurance.
- **P5 multi-asset rotation.** Not used (one spread).
- **P6 futures curve.** **Not run (a deviation from the plan).** The calendar-spread roll yields of ZT and ZN need the
  chain plumbing of `curve_features`, and weekly usage was at 85% (G148: keep it lean). The FRED carry $c_t$ stands in;
  it leaves roll-down out.

## 4. Failure conditions

| condition | proxy | found? | numbers |
|---|---|---|---|
| late hiking cycle: flattening, momentum still a flattener at the turn | `hiking_cycle` | **yes** | 6-month slope change −0.50 points in hiking months (39), +0.04 otherwise; in the 6 months after each last hike the signal still said flattener 57% of the time (from 17% after 1989-05 to 100% after 1997-03) |
| inverted curve, negative carry | `curve_inverted` | **no** (plan's carry measure) | carry +1.9% a year when inverted, +3.4% otherwise; roll-down left out |
| policy reversal breaks the trend | not in `regimes.py` | counted | 34 turns of the 126-session DFF change, 1977-2021; the signal pointed the right way within 3 months after 82% of them |
| bear steepening on inflation | `high_inflation` | **yes** | correlation of slope changes with 10-year changes +0.13 in high-inflation months (22), −0.18 otherwise |
| zero lower bound pins the 2-year | `zero_rates` | **yes** | the 2-year explains R² 0.04 of slope changes at the zero bound (106 months), 0.50 otherwise |

## 5. Spec choices

None. The recommendation is close (section 8). The choices a refined card would take are in section 9.

## 6. Prior and power

The card's written prior: monthly IC near 0.05, `lead power` 0.575 at n = 6. The looks came in above it: P7-1 at 0.118
and P7-2 at 0.135. With about 7 easing turns, the effective sample is far smaller than the 540 months the t-statistics
use.

## 7. Predictive looks

Predictive looks: 3

All three use the training period only (clock 2021-12-31) and are in the signal ledger, family `rates_curve`, evidence
`novel`, horizon 21 sessions, time series. The return is the FRED steepener at 10% volatility (ex ante), 1977-2021, 540
or 543 month-ends.

| look | question | IC | slope | NW t | p | BH p | family specs | ledger row |
|---|---|---|---|---|---|---|---|---|
| P7-1 | sign of the slope's 6-month change | 0.118 | 0.0042 | 3.22 | 0.0006 | 0.003 | 5 | 59 |
| P7-2 | easing state (126-session DFF change < −0.75) | 0.135 | 0.0116 | 3.43 | 0.0003 | 0.002 | 6 | 60 |
| P7-3 | sign of the steepener's carry | −0.015 | −0.0010 | −0.55 | 0.71 | 0.96 | 7 | 61 |

## 8. Conclusion

Recommendation: close
Reason: by the plan's pre-set rule (§5), `slope_trend_persistence` is refuted (VR6 0.93), so the card as written (a slope that trends over months, traded by its 6-month momentum) closes, and two other conditions for a spec fail too (FRED vs futures 0.876 < 0.90; not level-neutral, beta −0.65 on IEF). The looks themselves were strong (P7-1 t 3.1, recorded as 3.2 before the correction above, P7-2 t 3.4): the return is real, but it comes from the policy cycle, short persistence and a level loading, not from the trend the card named; section 9 turns that into a refined card for the lead.
Concluded: 2026-12-16
Lead decision: close (lead, 2026-12-16) — the policy link holds, the 6-month momentum link does not; the refined hypothesis is [IDEA-099](../../reports/IDEAS.md#idea-099) (an easing-state steepener with a 3m10y front leg), derived after results

## 9. Failure review

### Where it failed

- **The deciding link is the trace.** The card's chain needs the slope to trend over months. The 6-month variance
  ratio of monthly slope changes, 1976-2021, is 0.93 (robust z −0.29). The plan's line was VR6 > 1.
- **Two conditions for a spec also fail:**
  - the FRED form tracks the futures at 0.876 daily, against the plan's 0.90 (0.92 monthly);
  - the scaled steepener's beta on IEF is −0.65, against the plan's ±0.5 refutation line.
- **The returns did not fail.** P7-1 has t 3.1 and P7-2 t 3.4.

### Why, in the data

- **Persistence is short and state-dependent.** The ratio is 1.07 at 3 months and 0.93 at 6. The one-month
  autocorrelation of slope changes is +0.27 outside both cycles, +0.18 in easing months and −0.25 in hiking months.
  So the slope continues for a month or two after a move, except in hiking cycles, where it reverts. Over 6 months the
  reversals offset the runs.
- **The seven easing turns all steepened**, by +0.06 (1998) to +1.98 points (2001). The strong ones (1984 +1.04, 2001
  +1.98, 2007 +1.04) were the turns where the realised cut far exceeded the priced one (−3.9, −3.9 and −3.1 points
  against −0.3 to +0.9 priced). The weak ones (1998 +0.06, 1995 +0.23, 2019 +0.23) were the turns where it did not
  (1998 realised −0.14 against −0.58 priced). The size of the forecast error, not the momentum, separates the strong
  episodes from the weak.
- **The losing decade is the 2010s** (unsigned −44%, futures Sharpe −0.35 for 2010-2021). The 2-year sat at the zero
  bound (R² of the 2-year in slope changes 0.04), so the slope moved with the 10-year only and flattened as long yields
  fell. The signal held up there (signed Sharpe +0.27 for 2010-2021), because the 6-month sign followed the long end.
  That is the level loading, which is not the card's mechanism.
- **The level loading:** monthly beta −0.65 on IEF. In rallies the long end led (bull flattening), and in sell-offs it
  led too (bear steepening, the correlation of slope with 10-year changes being +0.13 under high inflation). Part of
  the signed return is a short-duration timing bet, not a pure curve bet.

### Scope comparison

The same seven turns and the same statistics on the slopes the card could have chosen. This is a description: no
returns are paired with a signal.

| slope | VR3 | VR6 (z) | steepened after the first cut | mean change, 12 months after |
|---|---|---|---|---|
| 2s10s (chosen) | 1.07 | 0.93 (−0.29) | 7 of 7 | +0.71 |
| 2s5s | 1.02 | 0.94 (−0.27) | 7 of 7 | +0.47 |
| 3m10y | 1.07 | 0.99 (−0.06) | 7 of 7 | +1.35 |

The 6-month persistence is below 1 on every slope. The steepening after first cuts is universal and largest on 3m10y,
the slope closest to the policy rate. The action the card fixed by assumption (a sign of momentum, not a state) is
compared by the looks themselves: the easing state (P7-2, IC 0.135) beat the momentum sign (P7-1, 0.118), and carry
(P7-3) did nothing.

### What to add

Ranked; each would be a new card in `rates_curve`, derived after results, counted in the family (which now holds 7
specs).

1. **Steepener in the easing state, flat otherwise, front leg at the 3-month bill** (P7-2's form, with the policy-closest
   slope).
   - Mechanism: the forecast error of easing cycles (6 of 7 turns), traded only while the Fed is cutting.
   - What changes: the trigger is the state, not the momentum, and the hiking-cycle reversion is avoided by being flat.
   - Prior: IC 0.10 to 0.13, from P7-2.
   - Data: the same lake inputs.
   - Risk: 7 turns, about 118 easing months.
2. **Short-horizon slope continuation, switched off in hiking cycles** (1-3 month lookback, `hiking_cycle` as the gate).
   - Mechanism: the one-month autocorrelation of +0.18 to +0.27 outside hiking cycles (Sihvonen's short-lived
     momentum, seen in the slope).
   - Prior: below P7-1.
   - Data: the same.
3. **Hedge the level explicitly:** size the legs by their regression beta to the 10-year level (PCA-neutral), not by
   DV01, and read whether P7-1's return survives. This is a construction change; the beta of −0.65 shows how much of
   the return may be level timing.

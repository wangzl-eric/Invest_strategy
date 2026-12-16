# EDA — IDEA-103 duration trend as insurance against persistent bond bears

*2026-12-16 · data to 2021-12-31 only (DX136 sandbox; nothing later is read) · FRED DGS10, DGS5, DTB3 point in time and Ken French daily Mkt−RF, one vendor per asset (DX146) · plan: [eda_plan.md](eda_plan.md), committed and pushed 21:57:13 before any data; first data read 21:58:30 (`date_regimes.py`) · goal G157 · researcher session base-book-components*

**Known before any run (plan, top):** 1977-81 already showed in G156's descriptive table, and 2022 is a famous bond bear. Neither is independent evidence; every reading is also shown for 1982-2021.

## 1. Economic logic

A long bond holder fears a persistent bear: yields rising for a year or more as inflation and the policy rate surprise upward. The card says the bond's own trend turns down early in such a bear and stays down, so cutting (A) or shorting (B) duration on a negative trend pays out there, at the cost of whipsaw and lost term premium in bulls.

What the data said:
- **The trace holds over 59 years.** Monthly excess returns trend inside persistent bears: VR12 1.60, z 2.36. Outside them VR12 is 1.11 (z 0.49).
- **The counted looks are positive at every horizon:** P7-1 IC 0.104 (t 3.2), P7-2 0.108 (t 2.7), P7-3 0.119 (t 2.1).
- **As insurance on the sleeve, both overlays paid out in all 9 independent bear groups.** Outside the 1965-81 regime they won back 60% of the premium they paid.
- **On the bond side of a 60/40 proxy, the rule's test failed.**
  - A cut the max drawdown (−39.9% against −41.4%) but not the Calmar ratio (0.101 against 0.102).
  - B deepened both.
- **Why:** the 60/40's deep drawdowns are led by stocks. The trend score's one-month half sets it to 0, so A goes flat, in the flight-to-quality months of 2008 and 2000-02, when the bond hedge was what the book needed.

## 2. Implications: results

<!-- eda-checks:start -->
| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `sleeve_check` | trace | the 10-year and 5-year sleeves agree | daily correlation below 0.80 | holds — daily FRED sleeves, 1963-2021 | corr_10y_5y 0.918, days 14737, first_day 1962-01-04 |
| `hedge_lost_in_bears` | who | in persistent bears, holders lose the bond's hedge of stocks | not higher inside | holds — 63-session correlation of the sleeve with Mkt-RF at month-ends | corr_in_bears 0.068, corr_outside 0.045, months_in 332 |
| `bear_episodes` | pressure | persistent bears exist in the record and are few | fewer than 3 independent groups | holds — zigzag 0.75 pp on month-end DGS10; persistent = up leg >= 9 months and >= 1.25 pp | persistent_bears [['1963-02', '1966-08', 43, 1.62], ['1967-02', '1969-12', 35, 3.49], ['1971-11', '1975-09', 47, 2.59], ['1977-01', '1980-02', 38, 6.12], ['1980-07', '1981-09', 15, 5.72], ['1983-03', '1984-05', 15, 3.73], ['1986-09', '1987-09', 13, 2.69], ['1993-10', '1994-11', 14, 2.6], ['1998-10', '2000-01', 16, 2.07], ['2003-06', '2006-06', 37, 1.85], ['2009-01', '2010-03', 15, 1.77], ['2012-08', '2013-12', 17, 1.46], ['2016-08', '2018-10', 27, 1.66]], independent_groups ['1965-81 secular', '1983', '1986', '1993', '1998', '2003', '2009', '2012', '2016'], n_groups 9 |
| `trend_in_bears` | trace | the sleeve trends in persistent bears and not in bulls | VR12 not higher inside | holds — monthly unscaled sleeve | inside {'vr12': 1.6, 'z': 2.36, 'months': 332}, outside {'vr12': 1.108, 'z': 0.49, 'months': 376}, all {'vr12': 1.123, 'z': 0.67, 'months': 708}, note inside is the bear months joined end to end (a description; the joins add a little noise) |
| `score_short_in_bears` | trace | the score turns down early in a bear and stays down | share short below 0.3 | undecided — score at the month-end before each month | share_short_all_bears 0.44, by_bear {'1963-02': {'share_short': 0.47, 'months_to_first_short': 8}, '1967-02': {'share_short': 0.6, 'months_to_first_short': 4}, '1971-11': {'share_short': 0.43, 'months_to_first_short': 5}, '1977-01': {'share_short': 0.47, 'months_to_first_short': 12}, '1980-07': {'share_short': 0.73, 'months_to_first_short': 1}, '1983-03': {'share_short': 0.33, 'months_to_first_short': 8}, '1986-09': {'share_short': 0.31, 'months_to_first_short': 8}, '1993-10': {'share_short': 0.5, 'months_to_first_short': 6}, '1998-10': {'share_short': 0.44, 'months_to_first_short': 8}, '2003-06': {'share_short': 0.35, 'months_to_first_short': 3}, '2009-01': {'share_short': 0.07, 'months_to_first_short': 12}, '2012-08': {'share_short': 0.35, 'months_to_first_short': 6}, '2016-08': {'share_short': 0.48, 'months_to_first_short': 5}} |
| `whipsaw_in_bulls` | failure: choppy bulls | the score flips in bulls and ranges | — (a count) | undecided | flips_a_year_in_bears 6.51, flips_a_year_outside 6.35 |
| `bear_end_reversal` | failure: policy reversal | the score stays short past a bear's peak | — (a count) | holds — consecutive months with S < 0 right after each bear's peak month | 1963-02 {'months_short_after_peak': 1, 'sleeve_return_over_them': 0.0381}, 1967-02 {'months_short_after_peak': 1, 'sleeve_return_over_them': 0.0149}, 1971-11 {'months_short_after_peak': 1, 'sleeve_return_over_them': 0.0388}, 1977-01 {'months_short_after_peak': 1, 'sleeve_return_over_them': 0.0073}, 1980-07 {'months_short_after_peak': 1, 'sleeve_return_over_them': 0.0584}, 1983-03 {'months_short_after_peak': 1, 'sleeve_return_over_them': 0.0105}, 1986-09 {'months_short_after_peak': 1, 'sleeve_return_over_them': 0.0502}, 1993-10 {'months_short_after_peak': 1, 'sleeve_return_over_them': 0.0093}, 1998-10 {'months_short_after_peak': 1, 'sleeve_return_over_them': 0.0217}, 2003-06 {'months_short_after_peak': 1, 'sleeve_return_over_them': 0.0172}, 2009-01 {'months_short_after_peak': 1, 'sleeve_return_over_them': 0.0129}, 2012-08 {'months_short_after_peak': 1, 'sleeve_return_over_them': 0.0258}, 2016-08 {'months_short_after_peak': 1, 'sleeve_return_over_them': 0.0083} |
| `crash_cost` | failure: equity crash | a short side loses in equity crashes | — (a cost to state) | holds — worst 10% of Mkt-RF months 1963-2021; B's position from the month-end before | worst_months 71, sleeve_mean_in_worst 0.002, sleeve_mean_other 0.0014, share_B_short_in_worst 0.352, share_B_short_other 0.268 |
| `short_bears_missed` | failure: short bears | the 12-month trend misses short sell-offs | — (context) | holds | share_short_in_persistent 0.44, share_short_in_short_selloffs 0.197, selloff_months 71 |
<!-- eda-checks:end -->

Reading notes:
- `bear_episodes`: 13 persistent bears, 9 independent groups. The 1963-02..1966-08 leg overlaps the secular regime and is counted in its group, a reading made after the dating and stated here. The plan expected no bear before 1965. 1994 is dated as 1993-10..1994-11.
- `hedge_lost_in_bears`: holds only weakly. The 63-session stock-bond correlation is +0.068 inside bears and +0.045 outside, a small difference.
- `score_short_in_bears`: undecided. The score is short in 44% of bear months, and first turns short after 1 to 12 months (median 6).
- `whipsaw_in_bulls`: the score changes state about 6.5 times a year inside bears and outside them alike, so whipsaw is not a bull-market feature.
- `bear_end_reversal`: at every peak the score stays short exactly one month into the bull (the peak month's score), costing +0.7% to +5.8% of sleeve return each time.
- `crash_cost`: in the worst 10% of stock months, B was short duration 35% of the time, against 27% in other months. The sleeve's mean return in those months was +0.20% (other months +0.14%), so over 1963-2021 bonds were a weak crash hedge on average.

Fixes made while running, logged in `sandbox_log.jsonl`:
- Two checks were wrong on the first run and were fixed before any P&L was read: the stock-bond correlation was aligned on the wrong days, and the post-peak count read the score one month late.
- The 60/40 proxy first joined bond and stock days on the yields' availability dates, which the PIT layer sets one calendar day after the close. That dropped 22% of stock days (45.5 of 59 years). The bond returns were put back on their market dates, the score kept its availability date and is used from the next trading day, and the proxy was rerun. All numbers below are from the rerun.

## 3. Standard panels

- **P1 signal and input audit:**
  - DGS10, DGS5 and DTB3 are daily from 1962-01-02, shifted one calendar day by the PIT layer. The sleeve's first return is on 1962-01-04, its first score at 1962-12, and the first month traded is 1963-02.
  - Ken French Mkt−RF is daily from 1926 (the lake copy of DX135, signed off WARN by the owner; the sign-off event is on PR #298's branch and not yet on main).
  - The 10-year and 5-year sleeves correlate 0.918 daily.
  - Score shares over 1963-2021: short 27.7%, split (0) 40.4%, long 31.9%. The state changes in 54% of months.
- **P4 events, regimes and change over time:** the tables below.
- **P8 redundancy:**
  - Daily correlation with Mkt−RF: A +0.05, B −0.00.
  - With the always-long sleeve: A 0.56, B −0.02.
- **P3 tails:** `crash_cost` above.

### The sleeve (10-year constant-maturity Treasury at 10% volatility), 1963-02 to 2021-12

| book | Sharpe | t | yearly return | max DD | Calmar | worst month | monthly skew | mean of worst 1% days |
|---|---|---|---|---|---|---|---|---|
| L always long | 0.04 | 0.31 | -0.1% | -87.4% | -0.002 | -18.6% | -0.17 | -2.5% |
| A long/flat | 0.26 | 2.00 | +1.4% | -40.6% | 0.035 | -11.1% | +0.56 | -1.7% |
| B long/short (0.50%/yr) | 0.37 | 2.83 | +2.9% | -40.5% | 0.072 | -15.5% | +0.87 | -2.2% |
| B stress (1.00%/yr) | 0.33 | 2.52 | +2.5% | -40.8% | 0.062 | -15.5% | +0.83 | -2.2% |
| A0 split vote held (sandbox) | 0.28 | 2.11 | +2.1% | -50.4% | 0.041 | -13.0% | +0.11 | -2.1% |
| B0 split vote held (sandbox) | 0.38 | 2.87 | +3.6% | -39.4% | 0.091 | -15.5% | +0.36 | -2.4% |

Over 1982-2021 (the secular bear left out):

| book | Sharpe | t | yearly return | max DD | Calmar | worst month | monthly skew | mean of worst 1% days |
|---|---|---|---|---|---|---|---|---|
| L always long | 0.49 | 3.09 | +4.7% | -30.8% | 0.154 | -10.9% | +0.03 | -2.2% |
| A long/flat | 0.45 | 2.81 | +2.9% | -19.4% | 0.148 | -7.7% | +1.04 | -1.8% |
| B long/short (0.50%/yr) | 0.32 | 2.01 | +2.3% | -27.1% | 0.086 | -7.7% | +0.71 | -2.0% |
| B stress (1.00%/yr) | 0.30 | 1.89 | +2.2% | -28.5% | 0.076 | -7.7% | +0.69 | -2.0% |
| A0 split vote held (sandbox) | 0.52 | 3.27 | +4.6% | -30.8% | 0.149 | -9.5% | +0.19 | -2.1% |
| B0 split vote held (sandbox) | 0.43 | 2.69 | +4.0% | -37.6% | 0.107 | -9.5% | +0.17 | -2.2% |

**Reading.**
- **Over 59 years always long earned nothing** (Sharpe 0.04, max drawdown −87% at 10% volatility, from 1963 to 1984).
- **A and B turned that into Sharpe 0.26 and 0.37** (t 2.0 and 2.8), with half the drawdown and positive monthly skew.
- **Over 1982-2021, in the long bull, the order reverses.** Always long earns 0.49, A 0.45 and B 0.32. A still cuts the max drawdown from −30.8% to −19.4%: that is the premium paid for the insurance.

### Premium and payout (each overlay minus always long, simple sums of daily returns at 10% volatility)

The bears are dated from yields before any P&L was read (`results/regimes.json`). The payout is the sum inside persistent bears; the premium is the sum in every other month.

| overlay | payout in bears (sum) | premium outside bears (sum) | premium a year outside bears | payout ÷ premium | same, 1965-81 left out | groups with a positive payout |
|---|---|---|---|---|---|---|
| A long/flat | +375.2% | -307.6% | -9.9% | 1.22 | 0.6 | 9 of 9 |
| B long/short (0.50%/yr) | +581.1% | -417.2% | -13.5% | 1.39 | 0.6 | 9 of 9 |
| B stress (1.00%/yr) | +563.7% | -420.6% | -13.6% | 1.34 | 0.57 | 9 of 9 |
| A0 split vote held (sandbox) | +223.3% | -106.3% | -3.4% | 2.1 | 0.73 | 7 of 9 |
| B0 split vote held (sandbox) | +429.3% | -215.9% | -7.0% | 1.99 | 0.65 | 7 of 9 |

By independent group (payout, summed over the group's bears):

| group | 1965-81 secular | 1983 | 1986 | 1993 | 1998 | 2003 | 2009 | 2012 | 2016 |
|---|---|---|---|---|---|---|---|---|---|
| A | +246.0% | +27.1% | +15.6% | +17.1% | +21.2% | +13.2% | +3.8% | +11.3% | +20.0% |
| B | +414.2% | +42.5% | +22.8% | +25.2% | +31.0% | +15.3% | +1.5% | +17.3% | +11.3% |
| A0 | +181.9% | +15.8% | +7.3% | +8.5% | +10.2% | +3.0% | -2.2% | +6.3% | -7.6% |
| B0 | +350.0% | +31.2% | +14.4% | +16.7% | +20.1% | +5.1% | -4.4% | +12.3% | -16.2% |

**Reading.**
- Both overlays paid out in all 9 groups.
- The 1965-81 regime alone paid 2.46 (A) and 4.14 (B), against 0.04 to 0.43 per group after it.
- Outside 1965-81, A and B won back 60% of their premium, so after 1981 the insurance cost a net 0.88 (A) and 1.13 (B) in sum, about 2.2% and 2.8% a year at 10% volatility.
- The split-vote variants cost less (ratio ex-secular 0.73 and 0.65) but paid out in only 7 of 9 groups.

### 60/40 proxy (60% Mkt−RF, 40% the unscaled 10-year sleeve, both in excess of bills, weights reset monthly), 1963-02 to 2021-12

| 60/40 proxy | Sharpe | t | yearly return | max DD | Calmar | worst month | monthly skew | mean of worst 1% days |
|---|---|---|---|---|---|---|---|---|
| plain | 0.47 | 3.62 | +4.2% | -41.4% | 0.102 | -15.8% | -0.51 | -2.3% |
| A on the bond side | 0.47 | 3.60 | +4.0% | -39.9% | 0.101 | -15.8% | -0.66 | -2.3% |
| B on the bond side | 0.49 | 3.76 | +4.2% | -42.5% | 0.100 | -15.8% | -0.73 | -2.4% |
| A0 (post hoc) | 0.51 | 3.91 | +4.5% | -38.6% | 0.116 | -15.8% | -0.55 | -2.3% |
| B0 (post hoc) | 0.53 | 4.07 | +4.7% | -38.6% | 0.121 | -15.8% | -0.61 | -2.3% |

| 60/40 proxy, 1982-2021 | Sharpe | t | yearly return | max DD | Calmar | worst month | monthly skew | mean of worst 1% days |
|---|---|---|---|---|---|---|---|---|
| plain | 0.66 | 4.13 | +6.5% | -36.4% | 0.178 | -15.8% | -0.70 | -2.6% |
| A | 0.59 | 3.73 | +5.7% | -39.9% | 0.142 | -15.8% | -0.87 | -2.6% |
| B | 0.57 | 3.61 | +5.5% | -42.5% | 0.129 | -15.8% | -0.99 | -2.7% |
| A0 (post hoc) | 0.65 | 4.10 | +6.3% | -36.4% | 0.174 | -15.8% | -0.79 | -2.6% |
| B0 (post hoc) | 0.63 | 3.98 | +6.2% | -38.6% | 0.159 | -15.8% | -0.91 | -2.6% |

Windows (book return over the window, excess of bills):

| window | plain | A | B | A0 (post hoc) | B0 (post hoc) | max DD plain / A / B |
|---|---|---|---|---|---|---|
| 1973-74 | -36.5% | -34.5% | -32.6% | -34.5% | -32.6% | -39.6% / -36.6% / -34.8% |
| 1977-81 | -19.4% | -1.1% | +18.1% | -2.8% | +16.1% | -22.6% / -15.4% / -12.9% |
| 1987 | -17.8% | -17.6% | -17.9% | -18.0% | -18.4% | -21.0% / -20.1% / -21.2% |
| 2000-02 | -24.0% | -24.9% | -25.8% | -24.9% | -25.7% | -29.5% / -30.3% / -31.1% |
| 2008 | -22.2% | -26.2% | -26.2% | -22.2% | -22.2% | -32.0% / -34.9% / -34.9% |
| 2020-03 | -18.7% | -18.7% | -18.7% | -18.7% | -18.7% | -18.9% / -18.9% / -18.9% |

Where the max drawdowns sit:
- Plain 60/40: 1968-11 to 1974-10, stocks and bonds falling together.
- A: 2007-10 to 2009-03.
- B: 2000-03 to 2009-03.

Over 2007-10..2009-03 the score held 0 (A flat) in 7 of 18 months. Over 2000-06..2002-12 it held 0 or −1 in 11 of 31 months.

### Lookback neighbourhood (sandbox, uncounted; the 1-month half fixed)

Sleeve gains are Sharpe over always long, fast path (monthly positions on the daily sleeve), always long 0.04.

| lookback (months) | flip rate | sleeve A gain | sleeve B gain | 60/40 A max DD | 60/40 A Calmar | 60/40 B max DD | 60/40 B Calmar |
|---|---|---|---|---|---|---|---|
| 3 | 0.59 | +0.075 | +0.239 | -41.2% | 0.094 | -46.1% | 0.087 |
| 6 | 0.56 | -0.059 | +0.127 | -42.2% | 0.086 | -47.9% | 0.077 |
| 9 | 0.53 | +0.194 | +0.391 | -41.2% | 0.095 | -46.2% | 0.090 |
| 12 | 0.54 | +0.219 | +0.327 | -39.9% | 0.101 | -42.5% | 0.100 |
| 15 | 0.52 | +0.074 | +0.227 | -40.8% | 0.093 | -42.4% | 0.094 |
| 18 | 0.53 | +0.139 | +0.194 | -41.5% | 0.092 | -42.9% | 0.092 |
| 24 | 0.53 | +0.051 | +0.053 | -41.3% | 0.089 | -43.2% | 0.084 |

**Luck line.**
- Random three-state signs with each lookback's flip rate and state shares; the best gain over the seven lookbacks; 1000 draws, seed 157.
- A: q95 +0.282, median +0.123. B: q95 +0.279, median +0.095.

**Reading.**
- **B clears the luck line at 9 and 12 months** (+0.391 and +0.327, adjacent) and is positive at every lookback: a broad hump, not a spike.
- **A clears it nowhere.** Its best gain is +0.261, at 12 months in the slow-path table.
- **The 60/40 proxy is worse than plain at every lookback,** for A and for B, on both max drawdown and Calmar, except A's max drawdown at 12 months (−39.9%).

## 4. Failure conditions

- **Choppy bulls and ranges (whipsaw)** · not measurable as a state. The score flips about 6.5 times a year everywhere. The premium outside bears is −9.9% a year for A and −13.5% for B at 10% volatility, mostly the bull return given up.
- **A policy reversal at the top** · not measurable as a state. Every bear's peak cost one month of the bull, +0.7% to +5.8% of sleeve return.
- **An equity crash while short or flat duration** · proxy `equity_drawdown`. This is the failure that decided the test:
  - in 2008 and 2000-02 the score was flat or short in many months while bonds rallied;
  - the 60/40 lost 4.0 points more in 2008 with A or B (−26.2% against −22.2%), and 0.9 to 1.8 points more in 2000-02.
- **A bear too short for the 12-month trend** · proxy `rates_rising`. In short sell-offs the score is short 20% of the time, against 44% in persistent bears.

## 5. Spec choices

None is proposed (§8). If the lead keeps the line alive, the choices would come from §9.

## 6. Prior and power

- **Independent groups:** 9 independent bear groups. One of them, 1965-81, holds about two thirds of every payout.
- **Looks:** over 702 to 707 months, an IC of 0.10 gives t of 2 to 3, as found.
- **The 60/40 comparison** rests on the handful of drawdowns that set the max drawdown, three regimes in all (1968-74, 2000-02, 2007-09). It is a description of three cases, not a test.

## 7. Predictive looks

Predictive looks: 3

Each is one row in the signal ledger, family `ts_momentum`, evidence `novel`. Score: $S_m$ at month-ends 1963-01..2021-11, on the 10-year sleeve at 10% volatility, data to 2021-12-31. Recorded at 22:00:39 SGT.

| look | IC | t | n | p | BH-adjusted p | ledger row |
|---|---|---|---|---|---|---|
| P7-1 | 0.104 | 3.21 | 707 | 0.0007 | 0.0033 | 65 |
| P7-2 | 0.108 | 2.69 | 704 | 0.0036 | 0.0131 | 66 |
| P7-3 | 0.119 | 2.06 | 702 | 0.0198 | 0.0396 | 67 |

All three are positive, and the 1977-81 months are inside them (disclosed in the plan).

## 8. Conclusion

Recommendation: close
Reason: The plan's fixed rule needs all four conditions for A or for B, and the first fails for both. On the bond side of a 60/40 proxy over 1963-2021, A's Calmar is 0.101 against plain 0.102 (max DD −39.9% against −41.4%), and B is worse on both (−42.5%, 0.100). The other three hold: payouts in 9 of 9 groups, ratio 0.60 with 1965-81 left out, and P7-3 IC 0.119. The overlay is real insurance against persistent bond bears for the bond sleeve, but in a 60/40 it gives up the bond hedge in equity-led crashes (2008, 2000-02), which is where that book's drawdowns are.
Concluded: 2026-12-16
Lead decision: pending

## 9. Failure review

### Where it failed

- **The link that broke:** the returns link at the book level, the 60/40 proxy's max drawdown and Calmar (plan §5, condition 1).
- **The line:** both better than plain.
- **The numbers:**
  - A: Calmar 0.101 against 0.102, max DD −39.9% against −41.4%.
  - B: Calmar 0.100, max DD −42.5%.
- **Over 1982-2021** both are worse on every measure (A Calmar 0.142, B 0.129, plain 0.178).
- **The sleeve-level links held:** trace VR12 1.60 in bears, looks t 3.2 / 2.7 / 2.1, payouts in all 9 groups.

### Why, in the data

**It worked where the book's loss came from bonds:**
- 1977-81: plain −19.4%, A −1.1%, B +18.1%. Not independent evidence (disclosed).
- 1973-74: plain −36.5%, A −34.6%, B −32.6%.
- Each bear group after 1981 (payouts +4% to +43% on the sleeve).

**It failed where the book's loss came from stocks and bonds were the hedge:**
- 2008: −26.2% against −22.2%, with the score flat in 7 of 18 months from 2007-10.
- 2000-02: −24.9% and −25.8% against −24.0%.
- What tells the two apart is the stock-bond correlation regime: inflationary bears (bonds and stocks fall together) against deflationary crashes (bonds rally).

**The trend score's one-month half makes it flat after any single bad bond month.** So in a flight-to-quality crash, with bonds rallying but volatile, A spent 40% of months flat.

### Scope comparison

Same events, same costs, 60/40 proxy 1963-2021.

| choice | alternative | max DD | Calmar | note |
|---|---|---|---|---|
| A: flat when the score is 0 | A0: keep the long at 0 (post hoc) | −39.9% → −38.6% | 0.101 → 0.116 | 2008 back to plain (−22.2%); found after the result, cannot count |
| B: flat at 0, short at −1 | B0: long at 0, short at −1 (post hoc) | −42.5% → −38.6% | 0.100 → 0.121 | same |
| lookback 12 months | 3 to 24 months | all worse than plain on Calmar | — | no lookback rescues the 60/40 |
| bond sleeve alone | the 60/40 proxy | sleeve Sharpe 0.04 → 0.26 / 0.37 | — | the sleeve result is real; the book is where it fails |

Over 1982-2021, A0 in the 60/40 has Sharpe 0.65 against plain 0.66, with the same max drawdown (−36.4%). The split vote's 60/40 gain comes from before 1982.

### What to add

1. **Split-vote insurance: short or flat only when both trend halves agree it is down.**
   - Mechanism: insurance that keeps the bond hedge in a crash, because one bad month no longer drops the long.
   - Change: A0 / B0 as the spec, on a new card.
   - Prior: low to moderate. The 60/40 gain shown here is post hoc and sits before 1982; it must be re-earned on a design fixed before a run.
   - Data: as here.
2. **Judge the insurance in a bond-heavy book, not a 60/40.**
   - Mechanism: in a risk-parity or base-book mix, bonds carry most of the risk, so a persistent bond bear is the drawdown to insure.
   - Change: a 1963-2021 risk-parity proxy from the same two sources.
   - Prior: moderate.
   - Data: as here.
3. **Condition the overlay on the stock-bond correlation regime** (positive, i.e. inflationary).
   - Mechanism: short or cut duration only when bonds have stopped hedging stocks, which is when a bond bear hurts a mixed book.
   - Prior: moderate.
   - Data: as here; `hedge_lost_in_bears` showed only a small difference in the average correlation, so this needs its own EDA.

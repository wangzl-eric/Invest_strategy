# Sandbox plan — G169: why is volatility-targeted HC weaker than the unscaled hedged pair? (IDEA-100)

*Written 2026-12-19 by the researcher session of G162/G169 (lead goal G169, under DX151), **before any run of this
sandbox**. Committed and pushed before the first data read; anything added later goes into the results marked post hoc.*

## 0. What is already known (disclosed, so nothing here is independent evidence)

- G162 (PR #341, merged ae37cab4) built module HC on 2003-08..2021-12: per fund (LQD, HYG) a 252-session beta hedge on
  IEF; the hedged legs at equal risk (1/σ over 63 sessions); the pair scaled to 10% a year (σ over 63 sessions). HC:
  Sharpe 0.15, NW t 0.65.
- In a post-hoc neighbourhood G162 also printed an **unscaled pair**: the plain average of the two hedged legs, from
  2008-05, Sharpe 0.55, t 2.31. The lead has not checked it; **it is recomputed first** (§3, step 0).
- The two numbers do not cover the same months: HC starts 2003-08 and is LQD alone to 2008-04; the pair starts 2008-05.
  So part of the gap may be the sample. That is diagnostic D1 below.
- The hypothesis (volatility scaling costs the premium) was formed on these data. This sandbox is uncounted (DX136):
  it explains, it does not confirm.

## 1. Data and rules (same as G162, unchanged)

- yfinance daily total returns of LQD, HYG, IEF, SPY (`yfinance/bars/etf_us/1d`), cash FRED DTB3 point in time; one
  vendor per series (DX146). **Nothing after 2021-12-31 is read for any purpose** (DX136).
- Excess returns $x_{f,t}=r_{f,t}-r^{cash}_t$. Hedge ratio $h_{f,m}$ = OLS slope of daily $x_f$ on $x_{IEF}$ over the 252
  sessions to month-end $m$, held in month $m+1$. Hedged leg $u_{f,t}=x_{f,t}-h_{f,m}x_{IEF,t}$. Every weight is set at
  a month-end from data to that close and held through the next month. Gross of costs and short-borrow fees, as in G162;
  turnover is reported for each variant.
- **Decision sample: 2008-05-01 to 2021-12-31** (both legs exist; 13.7 years, 164 months). The 2003-08..2008-04 LQD-only
  stretch is shown separately, never pooled into the decision.
- Every run appends one line to `sandbox_log.jsonl` (time, what changed, data to 2021-12-31, `trial: false`).

## 2. The variants (fixed now)

| id | name | leg weights | pair scale |
|---|---|---|---|
| V0 | none | ½ and ½ of notional (the G162 "unscaled pair") | none: $w_{LQD}+w_{HYG}=1$ |
| V1 | current estimator | $a_f\propto 1/\hat\sigma^{(63)}_f$ | $c=0.10/\hat\sigma^{(63)}_{pair}$ (this is HC) |
| V2 | slower estimator | $a_f\propto 1/\hat\sigma^{(252)}_f$ | $c=0.10/\hat\sigma^{(252)}_{pair}$ |
| V3 | leverage cap | as V1 | as V1, then the long fund notional capped: $c\cdot\sum_f a_f\le 1$ (no borrowing on the long side) |

In every variant the IEF short is $-\sum_f w_f h_{f,m}$, so the hedge always scales with the leg it hedges.

Diagnostic arm, not a candidate: **VW** = V1's equal-risk leg weights with no pair scale ($\sum_f a_f=1$). It separates
the weighting link (V0 vs VW) from the scaling link (VW vs V1).

**Neighbourhood (shown before any negative reading):**
- V1-type estimator window $\{21, 63, 126, 252, 504\}$ sessions (one window for both stages);
- V3-type cap on the long notional $\{0.5, 1.0, 1.5, 2.0, 3.0\}$;
- hedge window $\{126, 252, 504\}$ for V0 (the hedge link).

Comparisons of return and drawdown are shown after the fact at the same 10% realised volatility (display only, REPORT_STYLE);
Sharpe and t are scale-free.

## 3. What is run, in order

0. **Recompute the 2.31**: V0 on 2008-05..2021-12, monthly mean excess, NW t (3 lags). Report it beside G162's printed
   0.55 / 2.31. If it does not reproduce to the second decimal, say so first and use the recomputed number.
1. Each variant on the decision sample: annual mean, volatility, Sharpe, NW t, max drawdown, worst month, skew, average
   and maximum gross leverage, turnover a year.
2. **Diagnose the link** (each a description; five crash windows are a description, not a test):
   - **D1 sample.** V1 and V0 on the decision sample and on 2003-08..2008-04. Does the gap close on common months?
   - **D2 weighting.** V0 vs VW (equal notional vs equal risk, both unscaled).
   - **D3 the volatility estimate lags.** For V1 and V2: the ratio of realised to predicted volatility in the next month,
     by quintile of the predicted volatility; and the share of the 2008 and 2020 losses that came in the first month
     after a low-volatility month-end.
   - **D4 leverage in calm.** V1's return by quintile of its gross leverage at the month-end; leverage at the start of
     each crash window; how much of V1's total loss is in the top leverage quintile.
   - **D5 the beta hedge.** Each variant's monthly beta on IEF by half (2008-05..2014-12, 2015-01..2021-12); the hedge
     window neighbourhood of V0. If the hedge leaks, leverage multiplies the leak.
   - **D6 crash windows.** G162's five windows (2008-09-01..2009-03-09, 2011-07-22..10-03, 2015-08-17..2016-02-11,
     2018-10-01..12-24, 2020-02-19..03-23): each variant's return in and outside them, and the Sharpe with the windows
     removed. Does the gap live in the windows?

## 4. What decides the outcome (fixed now; the lead decides)

For each candidate (V0, V2, V3; V1 is the reference), from its Sharpe $S$ on the decision sample:

$$P = \Phi\big(S\sqrt{T}-2\big),\qquad T = 4.0\ \text{years}$$

the chance that one counted run on 2022 onward reaches t ≥ 2 if the true Sharpe equals the train Sharpe. $T$ is fixed now
at 4.0 years (2022-01 to 2025-12, whole years), without looking at what data exist after 2021.

- **Propose a frozen spec** for one counted 2022+ run if a candidate has $P\ge 0.10$ (DX130) **and** the diagnosis
  names the economic reason it works (which link of §3 it fixes and why that link should hold out of sample). If more
  than one qualifies, the simplest (fewest estimated quantities) with the economic reason, not the highest $P$. The
  frozen spec states the variant, its parameters at the plan's values (not the neighbourhood's best cell), the hedge
  rule, the test (NW t of the monthly mean excess return ≥ 2, one run, 2022-01 to the data end) and its power. **The lead
  decides whether it runs.**
- **Otherwise recommend closing IDEA-100**, through the failure review (where it failed, why in the data, scope
  comparison, what to add).
- A candidate whose $P\ge 0.10$ rests on the neighbourhood's best cell only, or on months outside the decision sample,
  does not qualify.

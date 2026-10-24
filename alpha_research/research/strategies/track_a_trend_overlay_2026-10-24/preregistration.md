# 2026-10-24: created by Claude — Track A re-scoped by the owner after both trend screens failed (option 1).
# Pre-registration: written and committed BEFORE the study script was run. Nothing below may change
# after the first run; a change is a new trial and gets its own tracker entry.

# Track A re-scoped — trend as a long/flat overlay on a risk-parity core

**Idea:** IDEA-037 (time-series trend) · IDEA-009 (*hedge efficacy scales with crash duration*) ·
family `ts_momentum` · tier `novel` · owner decision 2026-10-24.

## Why re-scope

The three trend screens (tsmom_12_1, EWMAC, breakout) all predict returns (IC t 1.5–2.5) but lose to
always-long baselines: the IC is mostly the assets' drift and rank IC ≈ 0. Trend's documented value
for a long-only investor is not return timing per se but **cutting exposure in long drawdowns**
(IDEA-009: a trend rule hedges drawdowns that last longer than its latency). So the right question is
not "does trend beat holding?" but "does a trend filter make a diversified long book safer without
giving up much return?" — judged on drawdowns and crisis months, which the IC screen does not see.

## Design (fixed)

- **Universe:** the Track A slice of `config/universe/core_etfs.yaml` — SPY IWM EFA EEM EWJ · SHY IEF
  TLT · TIP · LQD HYG EMB · GLD SLV USO CPER DBA GSG; cash SGOV (BIL before SGOV trades).
- **Asset classes:** equity (SPY IWM EFA EEM EWJ), rates (SHY IEF TLT), inflation (TIP), credit (LQD HYG
  EMB), commodity (GLD SLV USO CPER DBA GSG).
- **Core (the benchmark book):** `construct.risk_parity` in the composite runner — per-asset inverse-vol
  (63d), equal risk per asset class, portfolio vol target **10%** on the 252d covariance, gross ≤ 1.0,
  per-asset cap 0.25, long-only, monthly rebalance, idle budget to cash.
- **Overlay:** the core's weights × a per-asset gate, `gate = clip(forecast, 0, 2) / 2`, where
  `forecast` = equal-weight combination (`ew_z`) of the two already-screened signals
  `ewmac_multi` and `breakout_multi` at their published defaults. A down-trending asset goes to
  cash in proportion to the strength of its downtrend; nothing is re-levered into the survivors
  (so the overlay can only hold less risk than the core, never more).
- **Data:** verified ETF lake (`yfinance/bars/etf_us/1d`), total-return index; fills at the next open
  (open adjusted to the total-return basis); costs IBKR **Tiered** (preset with pass-through fees,
  PR #51) at the design capital; cash earns DTB3 (PIT).
- **Window:** first date the core holds every asset class → **2025-04-24** (the 18-month embargo
  cutoff; nothing after it is loaded).
- **Trials:** this overlay is one new spec in the `ts_momentum` family (now 4 specs: tsmom_12_1,
  ewmac_multi, breakout_multi, this overlay). No variants will be run.

## Pass criteria (all three, both books net of costs)

| # | Criterion | Why |
|---|---|---|
| C1 | Overlay mean monthly return in the **worst 10% of 60/40 months** (60% SPY / 40% IEF) **>** the core's | crisis convexity — the whole point (§3.4 trend sanity iii) |
| C2 | Overlay **max drawdown ≤ 0.8 ×** the core's | the overlay must cut deep losses materially, not marginally |
| C3 | Overlay **Sharpe ≥ core Sharpe − 0.10** (excess of cash) | the insurance must not cost most of the return |

Also reported, not gating: §3.4 (iii) absolute sign (overlay mean in those months > 0), CAGR, vol,
Calmar, turnover, time in cash, worst-month table, sub-periods 2006–2015 / 2016–2025.

**PASS →** a 1-page proposal + adversarial review, then a v2 manifest and at most two formal reviews
(the owner promotes). **FAIL →** Track A is closed; IDEA-037/009 record the result.

# 2026-10-24: created by Claude (WP-2.2c) — written and committed BEFORE the first run.

# Conditional screen — Track A trend gate on an equity risk-parity book

**Question (owner decision 2026-10-24).** The trend signals failed the IC screen against drift, and
the multi-asset overlay study showed that at matched volatility only one benefit survived: smaller
losses in the worst 60/40 months (−0.17% vs −0.75%). Does that crisis benefit carry over to the book
where it would matter most — an all-equity sleeve, the Track D shape — or was it the bond legs?

**Spec:** [`condition.yaml`](condition.yaml) (`cond_trend_gate_equity_rp`), run with
`python -m alpha_research.signals condition alpha_research/research/conditions/cond_trend_gate_equity_rp/condition.yaml`.

## Design (fixed)

- **Y (ungated):** composite `risk_parity` over SPY EFA EEM EWJ IWM — inverse 63d vol, equal risk per
  ETF, 10% vol target on the 252d covariance, gross ≤ 1.0, cap 0.40, long-only, monthly; idle budget
  to SGOV (BIL before SGOV trades).
- **X → gate:** `ew_z(ewmac_multi, breakout_multi)` at the published defaults, `gate =
  clip(x, 0, 2) / 2` per ETF on each rebalance date; the gated-out weight goes to cash. Identical to
  the overlay study's gate.
- **Sample:** both books start on the first rebalance date where Y holds all five ETFs and the gate
  is defined for all of them; end at the embargo cutoff (today − 18 months = 2025-04-24). Verified
  ETF lake, t+1 open fills, IBKR Tiered + 5 bps slippage, cash at DTB3.
- **Primary metric (gates the verdict):** mean of (gated − ungated) monthly returns over the worst
  10% of 60/40 (SPY/IEF) months, **with the riskier book de-levered into cash to the other's
  full-sample vol**; one-sided paired t over those months.
- **Pass:** BH-adjusted p ≤ 0.067 (`quick_screen.bh_adjusted_p_max`) in the `equity_risk_parity`
  family of the signal ledger, n_trials floor 3, **and** a positive delta.
- **Reported, not gating:** Sharpe, CAGR, vol, max drawdown and the crisis-month means, raw and
  vol-matched; the number of independent crisis episodes; turnover; mean gate.

## Expectations written down before the run

- Raw, the gated book will show a smaller drawdown and smaller crisis losses — that is mostly cash.
- At matched vol the crisis delta is the only number that counts. The overlay's 2008 and 2022 cuts
  came partly from the bond legs; an all-equity book has none, so a null here is plausible.
- The crisis months fall into a handful of episodes (2008–09, 2020, 2022), so even a PASS is weak
  evidence; the episode count is reported beside the t.

## IDEA-047 (VIX/VIX3M inversion depth > 1.10 as a gate on the same Y) — skipped

Checked 2026-10-24 before writing this spec: `^VIX` and `^VIX3M` have no rows in the yfinance ETF lake
(`clean/yfinance/bars/etf_us`), and FRED `VXVCLS` (VIX3M) is not in the FRED lake (VIXCLS is). Per the
rule "no unverified data in a screen", no spec was written and nothing was fetched. The runner fails
closed on a missing input (`MissingData`). Unblocking it needs a verified VIX3M series (FRED VXVCLS
ingest through the data SOP, or the WP-1.2 IV term-structure features).

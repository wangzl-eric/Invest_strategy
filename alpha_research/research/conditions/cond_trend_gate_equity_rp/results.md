# 2026-10-24: created by Claude (WP-2.2c) — results of the pre-registered run (preregistration.md, commit 77324e2).

# Conditional screen — Track A trend gate on an equity risk-parity book: results

**Pre-registered verdict: PASS.** At matched volatility the gated book loses less in the months
that hurt a 60/40 portfolio: −0.89% vs −1.59% a month (paired t 2.53, one-sided p 0.009, BH-adjusted
p 0.027 over a family of 3 in `equity_risk_parity`). Sharpe is unchanged (0.28 vs 0.28) and the
drawdown at equal risk is slightly smaller (−10.5% vs −11.9%). Numbers in [`results.json`](results.json);
run `python -m alpha_research.signals condition alpha_research/research/conditions/cond_trend_gate_equity_rp/condition.yaml`,
spec hash `1466c375f901`, research clock 2025-04-24 (embargo cutoff), window 2004-05-03 → 2025-04-24,
IBKR Tiered + 5 bps slippage, t+1 open fills, cash at DTB3.

| | Sharpe | CAGR | Vol | Max DD | mean in worst 10% of 60/40 months |
|---|---|---|---|---|---|
| ungated (raw) | 0.28 | 4.3% | 11.3% | −27.6% | −4.12% |
| gated (raw) | 0.28 | 2.8% | 4.6% | −10.5% | −0.89% |
| ungated, de-levered to the gated vol (k = 0.41) | 0.28 | 2.9% | 4.6% | −11.9% | −1.59% |
| gated | 0.28 | 2.8% | 4.6% | −10.5% | −0.89% |

Mean gate 0.39 (the gated book holds 39% of the ungated risk on average); turnover 3.0×/yr vs 0.9×.
Sharpe-difference test at matched vol: t −0.05 (no difference).

| 60/40's worst months | 60/40 | ungated, vol-matched | gated |
|---|---|---|---|
| 2008-10 | −9.8% | −2.8% | −0.3% |
| 2022-09 | −7.4% | −2.0% | +0.2% |
| 2022-04 | −6.9% | −2.1% | −0.4% |
| 2009-02 | −6.7% | −0.9% | −0.0% |
| 2009-01 | −6.3% | −0.9% | +0.2% |

## Reading

- **Raw, most of the improvement is cash** (−27.6% → −10.5% drawdown is the 41% exposure). That is the
  Track A lesson, and the mode now reports it next to the matched-vol numbers by default.
- **At matched vol the crisis benefit survives on an all-equity book**, so the multi-asset overlay's
  crisis result was not only the bond legs being cut. Here it costs nothing in Sharpe (the overlay
  paid ~0.04).
- *Note, 2026-12-23: matching volatility does not match stock exposure (beta 0.19 against 0.32); at equal beta the
  crisis-month gain is about zero (−0.04% a month, t −0.2). Read the next line with that.*
- **The benefit is insurance, not return:** equal Sharpe, slightly better drawdown, much better
  crisis months. Its value is as a crisis-convex conditioner inside a larger allocation — the Phase 5
  allocator question the owner already parked the overlay for.

## Caveats (for any proposal step)

- 26 crisis months, 18 episodes by the "≤ 1 month gap" rule, but the five largest are 2008–09 and
  2022: the t-stat treats months as independent and overstates the evidence in the tail.
- `k` is the full-sample vol ratio — an ex-post de-levering used to compare at equal risk, not a
  tradable sizing rule.
- 3× turnover; under Tiered costs it is already in the numbers, but the monthly gate re-trades all
  five ETFs.
- The crisis months are chosen on the 60/40 benchmark (pre-registered), not on the book itself.
- This does not rescue trend as a return predictor: the IC screens still FAIL against drift.

## IDEA-047 (VIX/VIX3M gate) — not run

`^VIX3M` is not in the yfinance lake and FRED `VXVCLS` is not in the FRED lake (checked 2026-10-24),
so no spec was written and nothing was fetched (see `preregistration.md`).

## Next (owner)

No formal review, pool registration or gate change was made. Options: (a) treat the trend gate as a
documented crisis conditioner for the Phase 5 allocator (as with the overlay); (b) ask for a
proposal + adversarial review of a gated equity sleeve for Track D. The conditional result is not
yet written to the IDEA-037 card: the card grammar has no conditional line type (follow-up).

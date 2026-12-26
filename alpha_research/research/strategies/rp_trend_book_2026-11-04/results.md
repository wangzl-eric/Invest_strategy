# 2026-12-24: wording repaired (G291): later sub-periods, lower stock exposure, risk shares. No recorded number changed.
# 2026-12-13: known problem added (G126): 18 of the 235 monthly rebalances were skipped. Every number below stays as recorded.
# 2026-11-04: created by Claude (WP-5.1) — results of the pre-registered run (preregistration.md, commit f9f69a7).

# rp_trend_book_v1 — results

**Run `d8cba4eb`** (primary, full bundle, pool entry `candidate`) and **`cc1feaca`** (declared gross-1.0
variant, sweep). Both use `python -m alpha_research.review run`, n_trials 10 (ledger effective 10,
versions 1 and 2), evidence `novel`. The research clock is 2025-03-25 (embargo). The book is live
from 2005-09-01. IBKR Tiered + 5 bps, t+1 open, cash at DTB3. No-trade band 0.01
(`provisional_default`, the only limit not in factory_config).

**Verdict: FORCED (gate verdict KILL).**

- *FORCED* is the QC override. CPER's two zero-volume prints (ETF-KI-1) fail `extreme_returns`. They
  move the book's Sharpe by 0.002 (CPER's mean weight is 0.3%).
- *KILL* is one breach: the ratio of later sub-periods to the full sample is 0.48 < 0.5 (the review calls it
  IS/OOS; nothing was fitted). The Sharpe of the later sub-periods averages 0.25 against 0.52 over the
  full sample.
- DSR 0.71 < 0.95 and MinBTL also fail.
- PSR 0.99, spanning alpha (t 2.66, 1.2%/yr vs SPY + EW), 2× cost survival and the other kills all
  pass.

**Portfolio criteria (pre-registered, not gating).**

- vs the ex-post vol-matched 60/40: **P1 pass, P2 pass, P3 fail by 0.3 pp** (−7.03% vs −6.76%).
- vs the ex-ante (tradable) vol-matched 60/40: all three pass.

**Known problem, found 2026-12-13 (G126): 18 of the 235 monthly rebalances were skipped.** A sleeve
wants a new ETF after 63 daily returns, and the allocator's covariance needs 126. While one ETF was
in between, the allocator skipped the rebalance of the whole book and kept every old target, the
trend gate's included. Both runs skipped the same dates. Nothing here was run again.

| no trade in | the new ETF (returns at the skipped month-ends) | what the book kept, and what the rule asked for |
|---|---|---|
| 2006-08 to 2007-01 | SLV and USO (64 to 120), then GSG (71 to 112) | 16% of NAV in risky ETFs; 52% to 95% |
| 2007-05 to 2007-10 | DBA (78 to 121), then HYG (77 to 119) | end of June: TIP 19%, LQD 13%, IEF 8%; none of the three |
| 2008-04 to 2008-06 | EMB (68 to 111) | end of May: SHY 22%, TIP 19%; 2% and 8% |
| 2012-03 to 2012-05 | CPER (71 to 113) | end of March: SHY 22%, TIP 22%; 1% and 8% |

- **What it touches:** 383 of the 4,921 sessions (7.8%), so every full-sample number in this note. It
  does not touch a single day after May 2012: the later sub-periods (from 2013-06-28), 2018,
  2020 and 2022 were held on the targets the rule asked for. In the `vol_window` row of the parameter
  sensitivity, a window of 37, 50, 63, 75 or 88 days skipped 22, 21, 18, 15 or 12 rebalances, so
  that row also compares how often the book traded.
- **What it can change** (arithmetic on the saved returns): the two gates that failed stay failed. DSR
  and the minimum length pass from a Sharpe of about 0.78, which would take 12.4% of NAV more over
  those 18 months; one standard deviation of 18 months at this volatility is 3.1%. The IS/OOS kill is
  closer: 0.48 against 0.50 would clear if the 18 months had earned 1.0% of NAV *less* in total,
  because a worse early sample raises that ratio. For `cc1feaca` it would take 5.9% less. Which way
  the 18 months would have gone is not known: the repaired book is a new spec and a counted trial,
  and it has not been run.
- **The repair:** `allocate()` now leaves such an ETF out until it has 126 returns and rebalances the
  rest. This manifest has no `short_history` key, so it keeps the old rule and still replays the
  recorded weights. The studies that re-read these two runs are listed in `STRATEGY_TRACKER.md`
  (2026-12-13, G126).

## Replay at design and first-live capital vs a vol-matched 60/40

| 2005-09 → 2025-03 | Sharpe | CAGR | Vol | Max DD | mean, worst 10% of 60/40 months (24) |
|---|---|---|---|---|---|
| **book, 100k replay** | **0.52** | 2.9% | 2.5% | −7.0% | **−0.22%** |
| book, 50k replay | 0.51 | 2.8% | 2.5% | −6.9% | — |
| 60/40 vol-matched ex post (k = 0.23), 100k | 0.58 | 3.0% | 2.5% | −6.8% | −0.93% |
| 60/40 vol-matched ex post, 50k | 0.58 | 3.0% | 2.5% | −6.8% | −0.93% |
| 60/40 vol-matched ex ante (trailing 252d, mean k 0.29), 100k | 0.54 | 3.1% | 2.9% | −7.3% | −1.00% |
| 60/40 vol-matched ex ante, 50k | 0.54 | 3.1% | 2.9% | −7.3% | −1.00% |
| 60/40 raw (SPY/IEF, monthly) | 0.61 | 8.0% | 11.0% | −31.5% | −4.66% |
| variant: gross ≤ 1.0, 100k replay | 0.48 | 2.4% | 1.8% | −5.0% | — (sweep) |

**Crisis months.** Book minus the ex-post vol-matched 60/40 is **+0.71% a month**. The one-sided
paired t is 4.8 (p 4e-5) over 24 months, but those months fall into about three episodes (2008–09,
2020, 2022), so the t overstates the evidence. *Note, 2026-12-24:* matching volatility does not match stock
exposure. At the same beta to the 60/40 the difference is about zero: −0.13 points a month (t −1.0) with the
daily beta of 0.05, +0.04 (t 0.3) with the monthly beta of 0.09.

| 60/40's worst months | 60/40 | 60/40 vol-matched | book |
|---|---|---|---|
| 2008-10 | −9.8% | −2.1% | −0.0% |
| 2022-09 | −7.4% | −1.5% | +0.2% |
| 2022-04 | −6.9% | −1.5% | −0.1% |
| 2009-02 | −6.7% | −1.5% | −0.3% |
| 2009-01 | −6.3% | −1.3% | −1.1% |
| 2008-09 | −5.5% | −0.9% | −0.9% |
| 2020-03 | −5.3% | −1.1% | −0.9% |

**Execution.** The replay vs the vectorized run differs by +0.025 Sharpe, with 0.3% tracking error
a year.

- About 82 orders a year.
- Commission: 4.6 bps/yr at 100k, 6.4 bps/yr at 50k.
- Slippage: about 21 bps/yr, from the monthly gate re-trading every ETF.
- First-live capital costs 0.009 of Sharpe.

## Allocator diagnostics (`allocator.json`, `correlation_matrix.json`)

- **Average sleeve weights (unit capital):**

  | rates | inflation | credit | commodity | equity |
  |---|---|---|---|---|
  | 0.44 | 0.20 | 0.17 | 0.09 | 0.09 |

  The ex-ante risk contribution is 0.20 per sleeve before the 25% cap per ETF. That cap acts afterwards, so
  the real shares are not equal: in the same five sleeves without the gate and the other switches (M-020)
  stocks carry 30% and Treasuries 9%. The 0.40 cap never binds with five sleeves live.
- **After the gate the risk shares are concentrated.** The largest sleeve's share averages 0.51 and
  is above 0.40 on 65% of rebalances. The cap is enforced on the ex-ante allocation. A post-gate cap
  is not possible: when only one sleeve is trending, it is all of the remaining risk.
- **The 10% vol target is never reached.**
  - Ex-ante vol averages 2.4% (max 7.1%).
  - Mean gate is 0.34; issued gross averages 0.47 (max 1.06).
  - Gross ≤ 1.5 binds on the ungated book (≈ 5.7% ex-ante vol). The gate then removes about two
    thirds of the risk.
- **Drawdown tiers never fired.** The simulated max drawdown is −7.3% against the −10% first tier.
- **Correlations, monthly:**

  | | book | equity | rates | inflation | credit | commodity |
  |---|---|---|---|---|---|---|
  | vs 60/40, all months | 0.37 | 0.89 | 0.22 | 0.53 | 0.75 | 0.37 |
  | vs 60/40, crisis months | **0.02** | 0.72 | — | — | — | — |

  The book's monthly correlation with its own sleeves ranges from 0.31 (equity) to 0.54 (inflation).
- **Parameter sensitivity is flat.** Sharpe stays at 0.45–0.51 over ±20/40% of vol_target,
  gross_max, vol_window, cov_window and max_weight. The +20/40% bumps of vol_target and gross_max
  clamp at the factory limits, so they are no-ops.

## Reading

1. **This is lower stock exposure again, now as one tradable book.** At equal volatility the book loses
   about a quarter of what a 60/40 loses in the 60/40's bad months (−0.22% vs −0.93%). That matches
   both pre-registered tests (overlay −0.17% vs −0.75%; equity gate −0.89% vs −1.59%). At the same beta
   to the 60/40 the gain is about zero (−0.13 points a month, t −1.0), so it comes from holding little
   stock, not from a payoff of its own. Its crisis-month correlation with the 60/40 is about zero.
2. **It does not beat a 60/40 at equal volatility on Sharpe** (0.52 vs 0.58 ex post, 0.54 ex ante). Its
   drawdown is the same. What it buys is less stock in falling markets, at a small Sharpe cost and about
   20 bps a year of slippage. A small share of the 60/40 with the same beta does about
   as well in those months on average.
3. **The edge is front-loaded.**
   - Sharpe by later sub-period (fixed rule), 2013–2025: 0.02, 0.32, 0.22, 0.95, −0.14, 0.12.
   - That gives the kill the review calls IS/OOS. It matches the overlay study's 2016–25 sub-period (0.19).
   - The book has no fitted parameters. This is regime dependence, not overfitting, but the kill is
     the factory's rule and stands.
4. **As a standalone allocation it is a T-bill-plus product.** It runs at 2.5% vol and earns 2.9%
   CAGR, mostly from cash. It cannot reach the 10% target with ETFs at gross ≤ 1.5. Reaching it would
   need futures (Phase 6) or a different risk budget. Both are owner decisions.

## Owner decisions this raises (nothing promoted; the pool entry is `candidate`)

- Whether a KILL on the IS/OOS ratio alone, with PSR and spanning passing, rules out paper for a
  crisis sleeve. Gates are owner-only.
- Whether the book's job is a standalone allocation (then it needs leverage via futures, Phase 6) or
  a crisis sleeve inside a larger book (then it waits for other streams).
- The no-trade band width (`execution.no_trade_band_weight`). It is still provisional at 0.01.
- ETF-KI-1: either an admission date for CPER (WP-1.1b) or zero-volume masking in the review loader,
  so that reviews holding CPER no longer need `--force`.

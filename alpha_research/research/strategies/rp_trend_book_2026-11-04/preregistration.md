# 2026-11-04: created by Claude (WP-5.1) — written and committed BEFORE the first review run.

# rp_trend_book_v1 — pre-registration

**Spec.** [`manifest.yaml`](../../pool/rp_trend_book_v1/manifest.yaml) (spec hash `d56c1900579c`) is
the primary. [`variant_gross10.yaml`](variant_gross10.yaml) (`cad1e16d1773`) is the declared
gross-1.0 variant. The design and the owner's answers to all eight questions (2026-11-04) are in
[`design.md`](design.md). Nothing below may change after the run. A change is a new trial.

## What is being tested

Does the WP-5.1 allocator book beat a 60/40 at equal risk? The book is risk-parity sleeves over the
18 tested ETFs, with ERC + Ledoit-Wolf across sleeves and the trend gate applied after leverage. The
60/40 is SPY/IEF, monthly, de-levered into cash to the book's realised vol, and replayed with the
same integer-share engine and costs. The trend gate has two pre-registered passes, and both read it
as insurance. This run asks whether that insurance survives when it is packaged as one tradable
book.

## Portfolio criteria (reported, NOT gating — the review's gates are owner-only)

They are computed in `benchmark_portfolio.json` against the **ex-post vol-matched 60/40** at design
capital (100k).

| # | Criterion | Pass if |
|---|---|---|
| P1 | mean return in the worst 10% of 60/40 months | book > vol-matched 60/40 |
| P2 | Sharpe on excess returns | book ≥ vol-matched 60/40 − 0.10 |
| P3 | max drawdown | \|book\| ≤ \|vol-matched 60/40\| |

The same three criteria are reported against the ex-ante (tradable) vol-matched 60/40, along with
the one-sided paired t of book − vol-matched 60/40 over the crisis months. These are reported, not
judged.

## Standard review gates

The run goes through `python -m alpha_research.review run` unchanged, with `n_trials = 10` and the
`novel` tier: DSR ≥ 0.95, PSR ≥ 0.90, spanning t ≥ 1.96, 2× cost survival, and the kill thresholds
(standalone Sharpe ≥ 0.3, max DD ≥ −30%, IS/OOS ratio ≥ 0.5, Sharpe at 3× cost ≥ 0).

**Expected verdict: FAIL or KILL on PSR/DSR, because those gates test for alpha.** That outcome is
written down here so it is not read as a surprise. The owner decides on promotion from P1–P3, the
replay and the review artifacts together.

## Expectations written down before the run

- The book's realised vol is about 2.5–4% (the trend gate holds ~35–40% of the ungated risk; gross
  ≤ 1.5 binds before the 10% target). Its Sharpe is about 0.3–0.37.
- P1 most likely passes. Both tests found the crisis benefit at matched vol (−0.17% vs −0.75% for
  the overlay; −0.89% vs −1.59% for the equity gate).
- P2 is uncertain. The overlay paid about 0.04 of Sharpe, and a 60/40 at 3% vol has a Sharpe of
  roughly 0.4–0.5 in 2005–2025.
- P3 is uncertain. At equal risk the overlay's drawdown equalled the core's.
- The drawdown tiers probably never fire on the gated book (its simulated max drawdown is about −7%).
- The crisis months cluster into about three episodes (2008–09, 2020, 2022), so the paired t
  overstates the evidence.

## Run plan

1. `python -m alpha_research.review run alpha_research/research/pool/rp_trend_book_v1/manifest.yaml`
   (full bundle, registered in the pool as `candidate`).
2. `python -m alpha_research.review run alpha_research/research/strategies/rp_trend_book_2026-11-04/variant_gross10.yaml --sweep`
   (a trial: no reports and no pool entry).
3. `results.md` reports both runs, and the primary's replay at design (100k) and first-live (50k)
   capital vs the vol-matched 60/40.

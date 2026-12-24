# 2026-10-24: created by Claude — results of the pre-registered study (preregistration.md, commit 2cdfdae).

# Track A re-scoped — trend overlay on a risk-parity core: results

**Pre-registered verdict: PASS (3/3).** **Reading at equal volatility: less stock exposure in
downtrends, not a better portfolio** — the crisis-month benefit is there at equal volatility and was not read at
equal stock exposure, the drawdown benefit is an exposure artefact, and the cost is a small loss of Sharpe. Produced by `scripts/track_a_overlay_study.py`; numbers in `results.json` and
`diagnostic_vol_matched.json`. Window 2005-03-01 → 2025-04-24 (embargo cutoff), verified ETF lake,
t+1 open fills, IBKR Tiered with pass-through fees + 5 bps slippage, cash at DTB3.

## Pre-registered criteria

| # | Criterion | Core | Overlay | Result |
|---|---|---|---|---|
| C1 | mean return in the worst 10% of 60/40 months (25 months) | −1.83% | **−0.17%** | pass |
| C2 | max drawdown ≤ 0.8 × core | −14.2% (limit −11.3%) | **−6.1%** | pass |
| C3 | Sharpe ≥ core − 0.10 | 0.37 | **0.33** | pass |

Not gating: §3.4 (iii) — overlay mean in those months > 0 — **fails narrowly** (−0.17%).

| | Sharpe | CAGR | Vol | Max DD | Calmar | Turnover /yr | Avg idle |
|---|---|---|---|---|---|---|---|
| core (risk parity, vol target 10%, gross ≤ 1) | 0.37 | 3.1% | 4.1% | −14.2% | 0.22 | 0.85× | 12% |
| overlay (core × trend gate) | 0.33 | 2.2% | 1.8% | −6.1% | 0.37 | 3.8× | 62% |

Sub-periods (Sharpe): 2006–15 core 0.61 / overlay 0.55; 2016–25 core 0.15 / overlay 0.19.

## Post-hoc diagnostic — NOT part of the verdict

The criteria did not control for exposure, and the overlay is 62% idle on average. Comparing it with
the core de-levered into cash to the overlay's volatility (k = 0.45):

| | worst-decile 60/40 months | max DD | Sharpe |
|---|---|---|---|
| core, vol-matched | −0.75% | −6.0% | 0.37 |
| overlay | **−0.17%** | −6.1% | 0.33 |

| 60/40's worst months | 60/40 | core vol-matched | overlay |
|---|---|---|---|
| 2008-10 | −9.8% | −2.7% | −0.0% |
| 2022-09 | −7.4% | −2.0% | +0.2% |
| 2022-04 | −6.9% | −1.4% | −0.1% |
| 2009-02 | −6.7% | −0.9% | −0.2% |
| 2009-01 | −6.4% | −0.9% | −1.0% |

- **C2 is an exposure artefact:** at equal volatility the drawdowns are the same.
- **C1 survives matching volatility (not read at equal stock exposure; in the equity-book test the gain is about
  zero at equal beta):** in the months that hurt a balanced portfolio, the overlay loses about a
  quarter of what the core at the same volatility loses (−0.17% vs −0.75%), including the 2022 stock–bond crash,
  where de-risking bonds *and* equities mattered (IDEA-001's regime).
- **The price is ~0.04 of Sharpe** and 4× the turnover. The gate steps out of assets in a long fall, and pays
  for it in choppy markets.

## Adversarial notes (for the proposal step)

- The book is tiny-risk: 1.8% vol, 2.2% CAGR — as a standalone allocation it is a cash-plus product.
  Its value, if any, is as **one part of a larger book**, which needs a portfolio-level test (Phase 5),
  not a standalone Sharpe.
- 25 crisis months, heavily clustered in 2008–09 and 2022: effectively three episodes. No
  significance test is possible at that count.
- The core's 10% vol target is never reached (gross ≤ 1 binds; realised 4.1%), so "risk parity" here
  is bond-heavy; a levered core (gross 1.5) would change both books.
- §3.4 (i)/(ii) — correlation of a naive CME trend with DBMF/KMLM — not run: DBMF/KMLM are not in the
  lake.
- The trend signals themselves failed the IC screen vs drift; this result does not rescue them as
  return predictors.

## Next (owner)

Formal review needs (a) a `trend_overlay` construct method in the composite runner (the study
composes it by hand), (b) PR #51 merged so the review defaults to Tiered, and (c) a decision on
whether a 1.8%-vol crisis sleeve is a pool candidate on its own or waits for the Phase 5 allocator.

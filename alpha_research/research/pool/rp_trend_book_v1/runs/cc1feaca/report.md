<!-- research-pack fingerprint: 41aa5743ab1c5b77 spec: cad1e16d1773 clock: 2025-03-25 -->
# rp_trend_book_v1 — formal review `cc1feaca`: **FORCED**

Gates alone: **KILL** · research end 2025-03-25 · recorded by `review-replay` · fingerprint `41aa5743ab1c5b77`

> stages rebuilt by replay; data hashes, effective weights, primary returns, stats battery, replay capitals and every gate matched the recorded run; capital(s) 50000 were not in the run (first_live added later) and are replay-only; the run's band 0.01 came from provisional_default, today's 0.01 from factory_config (same value)

Replay every number below with [`notebook.ipynb`](notebook.ipynb); the manifest as the run saw it: [`manifest_snapshot.yaml`](manifest_snapshot.yaml).

## Strategy

First book built with the WP-5.1 allocator. Five asset-class sleeves over the 18 ETFs both trend tests used (equal risk per ETF inside a sleeve), ERC across sleeves on a Ledoit-Wolf covariance with each sleeve's ex-ante risk share <= 40%, netted and vol-targeted to 10% with gross <= 1.5 (both from factory_config; gross binds), per-ETF cap 0.25. The IDEA-037 trend gate (clip(ew_z(ewmac_multi, breakout_multi), 0, 2)/2 per ETF) is applied after leverage, so gated-out weight sits in SGOV/BIL. Drawdown tiers -10% halve / -20% flatten (factory_config) with the owner's re-entry rules, checked daily. Monthly, t+1 open, IBKR Tiered + 5 bps. Insurance, not alpha: judged against a vol-matched 60/40 (P1-P3, reported, not gating).

## Thesis

As stated in the pool manifest (DX16; the thesis is outside the spec hash, so a run recorded before it was written still answers to it).

<!-- thesis: b8dd4f6eb085 -->

**Economic rationale.** Equity, duration, credit, inflation-linked and commodity sleeves each carry a risk premium; balancing their risk contributions harvests all of them at a steady 10% volatility, and a trend gate cuts a sleeve while its own trend is down, trimming the long declines.

**What it earns — Risk premium.** A diversified bundle of risk premia — equity, term, credit and inflation risk — paid to the holder of each; the trend gate adds crisis timing, paid for with whipsaws.

**When it fails.**

- Stocks and bonds fall together, so the diversification between sleeves collapses (2022) — proxy `stock_bond_corr_positive`
- An inflation shock in which rates rise across the curve — proxy `rates_rising`
- A sharp rebound after a bear market whipsaws the trend gate — proxy `bear_rebound`
- A fast crash shorter than the gate's lookback — proxy `vol_spike`

Checked against the data: [failtest.md](failtest.md).

| | |
|---|---|
| runner | `alpha_research.backtests.runners.allocator_book:build_weights` |
| universe | SPY, IWM, EFA, EEM, EWJ, SHY, IEF, TLT, TIP, LQD, HYG, EMB, GLD, SLV, USO, CPER, DBA, GSG, SGOV, BIL |
| rebalance / execution | monthly / next open (MOO) |
| costs | ibkr_tiered + 5 bps · band 1.00% (factory_config) |
| n_trials | declared 10 · effective 10 |
| spec hash | `cad1e16d1773` |

## Verdict

| gate | value | threshold | passed |
|---|---|---|---|
| psr | 0.982 | 0.900 | yes |
| dsr | 0.638 | 0.950 | no |
| minbtl | 4921 | 12814 | no |
| cost_survival | 0.329 | 0.000 | yes |
| correlation | — | 0.400 | yes |
| spanning_alpha | 2.497 | 1.960 | yes |

| kill threshold | value | threshold | breached |
|---|---|---|---|
| standalone_sharpe | 0.475 | 0.300 | no |
| max_drawdown | -0.050 | -0.300 | no |
| cost_3x_sharpe | 0.196 | 0.000 | no |
| is_oos_ratio | 0.322 | 0.500 | yes |

Compliance: all traded instruments tradable · forced: data QC FAIL overridden: CPER:extreme_returns.

## Headline numbers

Primary stream = the native replay at design capital (D7).

| | native $100,000 | native $50,000 | vectorized |
|---|---|---|---|
| Sharpe | 0.475 | 0.460 | 0.461 |
| annual return | 2.44% | 2.40% | 2.46% |
| volatility | 1.78% | 1.76% | 1.88% |
| max drawdown | -5.02% | -5.07% | -5.45% |
| annual turnover | 3.19 | 3.19 | 3.51 |
| orders per year | 67.1 | 66.5 | — |
| commission, bps/yr | 3.7 | 5.2 | — |

![books](report_assets/books.png)

![drawdown](report_assets/drawdown.png)

## Rigor battery

| PSR | DSR | Sharpe 95% CI | MinBTL (days) | days | Sharpe by later sub-period, fixed rule (mean) | positive segments |
|---|---|---|---|---|---|---|
| 0.982 | 0.638 | 0.078 – 0.884 | 12814 | 4921 | 0.153 | 3/6 |

| cost × | bps | Sharpe | annual return |
|---|---|---|---|
| 1 | 5 | 0.461 | 2.46% |
| 2 | 10 | 0.329 | 2.20% |
| 3 | 15 | 0.196 | 1.95% |

![weights](report_assets/weights.png)

## Reproduce

```bash
jupyter lab alpha_research/research/pool/rp_trend_book_v1/runs/cc1feaca/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/pool/rp_trend_book_v1/manifest.yaml --run cc1feaca
```

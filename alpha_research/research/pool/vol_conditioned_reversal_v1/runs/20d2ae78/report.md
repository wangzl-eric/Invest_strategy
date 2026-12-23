<!-- research-pack fingerprint: 0e67a69b8e27dd7a spec: cbdf91f9cf51 clock: 2025-03-25 -->
# vol_conditioned_reversal_v1 — formal review `20d2ae78`: **NON_TRADABLE**

Gates alone: **KILL** · research end 2025-03-25 · recorded by `review-replay` · fingerprint `0e67a69b8e27dd7a`

> stages rebuilt by replay; data hashes, effective weights, primary returns, stats battery, replay capitals and every gate matched the recorded run

Replay every number below with [`notebook.ipynb`](notebook.ipynb); the manifest as the run saw it: [`manifest_snapshot.yaml`](manifest_snapshot.yaml).

## Strategy

Dollar-neutral cross-sectional 5-day reversal across the 11 SPDR sector ETFs, ACTIVE ONLY when VIX > its trailing-60-day median (else flat ~half the weeks). Long the worst recent sectors, short the best; weekly clock, t+1_open, no-trade band 0.05. Mechanism: liquidity provision to vol-constrained intermediaries in stress (Nagel 2012). COST-BOUND, not alpha-bound: expected NET Sharpe ~0.3-0.5, ~35-45% chance net<=0 at 2x stressed cost. Modal kills: MinBTL on the half-length high-VIX sub-sample (K9) and the 2x cost gate (K1). The EW baseline is long-only and carries the equity premium this market-neutral book does not -> K3 is a portfolio-contribution test (|rho| + marginal Sharpe), NOT a raw Sharpe-vs-EW comparison (PM R9). cost_model bps is a placeholder pending the engine's vol-conditional/$1-floor extension (D-COST).

## Thesis

As stated in the pool manifest (DX16; the thesis is outside the spec hash, so a run recorded before it was written still answers to it).

<!-- thesis: 46391cffe68e -->

**Economic rationale.** When volatility is high, intermediaries are capital-constrained and short-term price moves overshoot; buying the sectors that just fell and selling those that just rose supplies the liquidity they cannot (Nagel 2012).

**What it earns — Risk premium.** A liquidity-provision premium paid by investors who need immediacy in stressed markets, larger when market-makers are constrained.

**When it fails.**

- A bear market in which sector losers keep losing (trends, not liquidity shocks) — proxy `equity_bear`
- A rates shock re-prices sectors on fundamentals, not order flow — proxy `rates_rising`
- Competition among liquidity providers compresses the reversal below trading costs — not measured: no market-maker capacity series in the lake

Checked against the data: [failtest.md](failtest.md).

| | |
|---|---|
| runner | `alpha_research.backtests.runners.vol_conditioned_reversal:build_weights` |
| universe | XLK, XLF, XLE, XLV, XLC, XLY, XLP, XLI, XLB, XLRE, XLU |
| rebalance / execution | weekly / next open (MOO) |
| costs | proportional + 8 bps · band 1.00% (factory_config) |
| n_trials | declared 24 · effective 24 |
| spec hash | `cbdf91f9cf51` |

## Verdict

| gate | value | threshold | passed |
|---|---|---|---|
| psr | 0.065 | 0.900 | no |
| dsr | 0.000 | 0.950 | no |
| minbtl | 6515 | 1000000 | no |
| cost_survival | -0.823 | 0.000 | no |
| correlation | 0.050 | 0.400 | yes |
| spanning_alpha | -2.133 | 1.960 | no |

| kill threshold | value | threshold | breached |
|---|---|---|---|
| standalone_sharpe | -0.299 | 0.300 | yes |
| max_drawdown | -0.221 | -0.300 | no |
| cost_3x_sharpe | -1.316 | 0.000 | yes |

Compliance: see the run.

## Headline numbers

Primary stream = the native replay at design capital (D7).

| | native $100,000 | native $50,000 | vectorized |
|---|---|---|---|
| Sharpe | -0.299 | -0.297 | -0.303 |
| annual return | 0.38% | 0.39% | 0.36% |
| volatility | 4.73% | 4.72% | 4.73% |
| max drawdown | -22.09% | -21.88% | -21.10% |
| annual turnover | 31.48 | 31.40 | 31.39 |
| orders per year | 252.7 | 252.8 | — |
| commission, bps/yr | 250.5 | 249.8 | — |

![books](report_assets/books.png)

![drawdown](report_assets/drawdown.png)

## Rigor battery

| PSR | DSR | Sharpe 95% CI | MinBTL (days) | days | Sharpe by later sub-period, fixed rule (mean) | positive segments |
|---|---|---|---|---|---|---|
| 0.065 | 0.000 | -0.667 – 0.058 | 1000000 | 6515 | -0.657 | 1/6 |

| cost × | bps | Sharpe | annual return |
|---|---|---|---|
| 1 | 8 | -0.303 | 0.36% |
| 2 | 16 | -0.823 | -2.13% |
| 3 | 24 | -1.316 | -4.56% |

![weights](report_assets/weights.png)

## Reproduce

```bash
jupyter lab alpha_research/research/pool/vol_conditioned_reversal_v1/runs/20d2ae78/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/pool/vol_conditioned_reversal_v1/manifest.yaml --run 20d2ae78
```

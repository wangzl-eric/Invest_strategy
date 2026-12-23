<!-- research-pack fingerprint: fa23a760b2fc3fbd spec: 9df026085973 clock: 2025-03-25 -->
# sector_rotation_v1 — formal review `dbc75d7c`: **NON_TRADABLE**

Gates alone: **KILL** · research end 2025-03-25 · recorded by `review-replay` · fingerprint `fa23a760b2fc3fbd`

> stages rebuilt by replay; data hashes, effective weights, primary returns, stats battery, replay capitals and every gate matched the recorded run

Replay every number below with [`notebook.ipynb`](notebook.ipynb); the manifest as the run saw it: [`manifest_snapshot.yaml`](manifest_snapshot.yaml).

## Strategy

Long-only monthly rotation across the 11 SPDR sector ETFs. Composite alpha = 0.5 z(6-1 momentum) + 0.3 pre-committed macro regime tilts (T10Y2Y steepening, CPI YoY acceleration, HY OAS widening; PIT-shifted FRED inputs) + 0.2 z(3-month return). PM expectation: 1-2% annual alpha vs SPY, Sharpe 0.4-0.6 gross.

## Thesis

As stated in the pool manifest (DX16; the thesis is outside the spec hash, so a run recorded before it was written still answers to it).

<!-- thesis: 00ecf8c76303 -->

**Economic rationale.** Investors under-react to industry news, so sector returns trend over six to twelve months; macro tilts allocate towards sectors whose cash flows benefit from the prevailing curve, inflation and credit regime.

**What it earns — Mispricing.** Slow diffusion of industry information: winning sectors are underpriced and losing ones overpriced until the news is absorbed; the macro tilts claim a further mispricing in how sectors are priced against the cycle.

**When it fails.**

- A sharp rebound after a bear market, when last year's losers lead (a momentum crash) — proxy `bear_rebound`
- A rates shock re-ranks sectors faster than six-month momentum adapts — proxy `rates_rising`
- A volatility shock in which sector correlations jump and dispersion collapses — proxy `vol_spike`

Checked against the data: [failtest.md](failtest.md).

| | |
|---|---|
| runner | `alpha_research.backtests.runners.sector_rotation:build_weights` |
| universe | XLK, XLF, XLE, XLV, XLC, XLY, XLP, XLI, XLB, XLRE, XLU |
| rebalance / execution | monthly / decision close |
| costs | proportional + 5 bps · band 1.00% (factory_config) |
| n_trials | declared 10 · effective 10 |
| spec hash | `9df026085973` |

## Verdict

| gate | value | threshold | passed |
|---|---|---|---|
| psr | 0.995 | 0.900 | yes |
| dsr | 0.813 | 0.950 | no |
| minbtl | 3180 | 5196 | no |
| cost_survival | 0.739 | 0.000 | yes |
| correlation | 0.315 | 0.400 | yes |
| spanning_alpha | 0.850 | 1.960 | no |

| kill threshold | value | threshold | breached |
|---|---|---|---|
| standalone_sharpe | 0.747 | 0.300 | no |
| max_drawdown | -0.348 | -0.300 | yes |
| cost_3x_sharpe | 0.733 | 0.000 | no |
| is_oos_ratio | 0.785 | 0.500 | no |

Compliance: see the run.

## Headline numbers

Primary stream = the native replay at design capital (D7).

| | native $100,000 | native $50,000 | vectorized |
|---|---|---|---|
| Sharpe | 0.747 | 0.747 | 0.746 |
| annual return | 12.81% | 12.79% | 12.82% |
| volatility | 15.84% | 15.80% | 15.87% |
| max drawdown | -34.83% | -34.75% | -35.13% |
| annual turnover | 1.94 | 1.93 | 2.15 |
| orders per year | 84.2 | 83.8 | — |
| commission, bps/yr | 9.9 | 9.8 | — |

![books](report_assets/books.png)

![drawdown](report_assets/drawdown.png)

## Rigor battery

| PSR | DSR | Sharpe 95% CI | MinBTL (days) | days | Sharpe by later sub-period, fixed rule (mean) | positive segments |
|---|---|---|---|---|---|---|
| 0.995 | 0.813 | 0.223 – 1.339 | 5196 | 3180 | 0.586 | 6/6 |

| cost × | bps | Sharpe | annual return |
|---|---|---|---|
| 1 | 5 | 0.746 | 12.82% |
| 2 | 10 | 0.739 | 12.70% |
| 3 | 15 | 0.733 | 12.58% |

![weights](report_assets/weights.png)

## Reproduce

```bash
jupyter lab alpha_research/research/pool/sector_rotation_v1/runs/dbc75d7c/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/pool/sector_rotation_v1/manifest.yaml --run dbc75d7c
```
